"""Monthly WayPoint fetch. Runs in GitHub Actions on the 1st of each month (and once whenever this file changes on main).
Downloads the source pages for this month's research batch in one pass, so the monthly update can be done from saved
pages instead of one web lookup at a time. Nothing here edits data/: it only saves raw material to the research-cache branch.

Batch (same rule as the monthly update):
  - 50 orgs, 10 per branch_group, blank verified_date first, then oldest verified_date. No branch priority.
  - 40 connections whose relationship_source starts with "auto: default".
For each org: home page, then up to 6 same-site pages that look like leadership / about / contact / staff pages,
then a web search for its leader and contact info, fetching the top official results.
Fallbacks when a site blocks bots or times out (common on .mil): the Internet Archive's latest copy of the same page,
then the search results. Search uses Google (if GOOGLE_CSE_KEY and GOOGLE_CSE_ID secrets are set), else DuckDuckGo, else Bing.
Output: research/<YYYY-MM>/ with selection.json, one JSON file per org, connections.json and summary.md."""
import sys, csv, json, re, os, threading, time, html, datetime, urllib.parse as up, concurrent.futures as cf
from html.parser import HTMLParser
import requests

D = 'data/'
MONTH = os.environ.get('MONTH') or datetime.date.today().strftime('%Y-%m')
OUT = os.environ.get('OUT_DIR', 'research') + '/' + MONTH + '/'
PER_GROUP = int(os.environ.get('ORGS_PER_GROUP') or 10)
N_CONN = int(os.environ.get('N_CONNECTIONS') or 40)
GROUPS = ['Army', 'Navy / USMC', 'Air Force / Space Force', 'OSD / Joint', 'Non-DoW']
NON_DOW = {'Industry & consortia', 'Academia', 'State & regional', 'Allies'}   # researched as one pool
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36 WayPointBot/1.0 (+https://github.com/waypoint-ecosystem/waypoint)',
      'Accept-Language': 'en-US,en;q=0.9'}
KEYWORDS = re.compile(r'leader|leadership|about|contact|staff|director|commander|command-team|team|biograph|bios?\b|people|who-we-are|org(anization)?-?chart|headquarters|points?-of-contact|poc', re.I)
OFFICIAL = re.compile(r'\.(mil|gov|edu|int)$|\.army$', re.I)
EMAIL = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.(?:mil|gov|edu|org|com|net|int|us|army)\b')
PHONE = re.compile(r'(?:\+?1[\s.-]?)?\(?\b\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b')
GKEY, GCX = os.environ.get('GOOGLE_CSE_KEY'), os.environ.get('GOOGLE_CSE_ID')

def host(u):
    try: return up.urlparse(u).hostname or ''
    except ValueError: return ''

def base_domain(h):
    p = h.lower().split('.')
    return '.'.join(p[-3:]) if len(p) >= 3 and p[-2] in ('army', 'navy', 'af', 'osd', 'socom') else '.'.join(p[-2:])

class Page(HTMLParser):
    """Collects visible text, links, mailto: and tel: targets."""
    def __init__(self):
        super().__init__(convert_charrefs=True); self.text, self.links, self.skip, self.cur, self.title, self.in_title = [], [], 0, None, '', False
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ('script', 'style', 'noscript', 'svg'): self.skip += 1
        if tag == 'title': self.in_title = True
        if tag in ('p', 'div', 'br', 'li', 'tr', 'h1', 'h2', 'h3', 'h4', 'td'): self.text.append('\n')
        if tag == 'a' and a.get('href'): self.cur = [a['href'], '']; self.links.append(self.cur)
    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'noscript', 'svg') and self.skip: self.skip -= 1
        if tag == 'title': self.in_title = False
        if tag == 'a': self.cur = None
    def handle_data(self, d):
        if self.in_title: self.title += d
        if self.skip: return
        self.text.append(d)
        if self.cur is not None: self.cur[1] += d

def parse(body, url):
    p = Page()
    try: p.feed(body); p.close()
    except Exception: pass
    text = re.sub(r'[ \t\r\f\v]+', ' ', ''.join(p.text))
    text = re.sub(r'\n\s*\n+', '\n', text).strip()
    links, emails, phones = [], set(EMAIL.findall(text)), set(PHONE.findall(text))
    for href, label in p.links:
        href = href.strip()
        if href.lower().startswith('mailto:'): emails.add(up.unquote(href[7:].split('?')[0]).strip()); continue
        if href.lower().startswith('tel:'): phones.add(up.unquote(href[4:]).strip()); continue
        u = up.urljoin(url, href).split('#')[0]
        if u.startswith('http'): links.append((u, ' '.join(label.split())[:120]))
    return ' '.join(p.title.split())[:200], text, links, sorted(emails), sorted(phones)

def get(url, timeout=25):
    try:
        r = requests.get(url, headers=UA, timeout=timeout, allow_redirects=True)
        ctype = r.headers.get('content-type', '')
        if r.status_code < 400 and ('html' in ctype or 'text' in ctype or not ctype): return r.status_code, r.url, r.text
        return r.status_code, r.url, None
    except requests.RequestException as e:
        return type(e).__name__, url, None

def wayback(url):
    try:
        r = requests.get('https://archive.org/wayback/available', params={'url': url}, headers=UA, timeout=25).json()
        snap = r.get('archived_snapshots', {}).get('closest')
        if snap and snap.get('available'):
            s, u, body = get(snap['url'].replace('http://', 'https://', 1), timeout=40)
            if body: return snap['url'], snap.get('timestamp', ''), body
    except Exception: pass
    return None, None, None

def fetch_page(url):
    """Direct first, then the Internet Archive. Returns a dict saved as-is in the org file."""
    status, final, body = get(url)
    rec = {'url': url, 'final_url': final, 'status': status, 'via': 'direct'}
    if not body:
        wurl, ts, body = wayback(url)
        if body: rec.update(via='archive.org', archive_url=wurl, archive_date=ts)
    if not body:
        rec['via'] = 'failed'; return rec, []
    title, text, links, emails, phones = parse(body, final if rec['via'] == 'direct' else url)
    rec.update(title=title, emails=emails, phones=phones, text=text[:60000])
    return rec, links

SEARCH_LOCK, SEARCH_LAST = threading.Lock(), [0.0]
def search(q, n=8):
    """Returns [{'url','title','snippet','engine'}]. One search at a time, paced to stay polite with free search pages."""
    with SEARCH_LOCK:
        wait = 2.5 - (time.time() - SEARCH_LAST[0])
        if wait > 0: time.sleep(wait)
        try: return _search(q, n)
        finally: SEARCH_LAST[0] = time.time()

def _search(q, n):
    out = []
    if GKEY and GCX:
        try:
            r = requests.get('https://www.googleapis.com/customsearch/v1', params={'key': GKEY, 'cx': GCX, 'q': q, 'num': min(n, 10)}, timeout=25).json()
            out = [{'url': i['link'], 'title': i.get('title', ''), 'snippet': i.get('snippet', ''), 'engine': 'google'} for i in r.get('items', [])]
        except Exception: out = []
    if not out:
        try:
            r = requests.post('https://html.duckduckgo.com/html/', data={'q': q}, headers=UA, timeout=25)
            for m in re.finditer(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?class="result__snippet"[^>]*>(.*?)</a>', r.text, re.S):
                u = m.group(1)
                if 'uddg=' in u: u = up.unquote(up.parse_qs(up.urlparse(u).query).get('uddg', [u])[0])
                out.append({'url': u, 'title': html.unescape(re.sub('<.*?>', '', m.group(2))), 'snippet': html.unescape(re.sub('<.*?>', '', m.group(3))), 'engine': 'duckduckgo'})
        except Exception: out = []
    if not out:
        try:
            r = requests.get('https://www.bing.com/search', params={'q': q}, headers=UA, timeout=25)
            for m in re.finditer(r'<li class="b_algo".*?<h2[^>]*><a[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?(?:<p[^>]*>(.*?)</p>|</li>)', r.text, re.S):
                out.append({'url': html.unescape(m.group(1)), 'title': html.unescape(re.sub('<.*?>', '', m.group(2))), 'snippet': html.unescape(re.sub('<.*?>', '', m.group(3) or '')), 'engine': 'bing'})
        except Exception: out = []
    return out[:n]

def research_org(o, light=False):
    site = (o.get('website') or '').strip()
    site = site if site.lower().startswith('http') else ''
    rec = {'id': o['id'], 'name': o['name'], 'acronym': o['acronym'], 'website': site, 'pages': [], 'searches': []}
    seen, own = set(), base_domain(host(site)) if site else ''
    def add(url):
        key = url.rstrip('/').lower()
        if key in seen or len(rec['pages']) >= (4 if light else 14): return []
        seen.add(key); p, links = fetch_page(url); rec['pages'].append(p); return links
    if site:
        links = add(site)
        cands = [(u, t) for u, t in links if base_domain(host(u)) == own and (KEYWORDS.search(up.urlparse(u).path) or KEYWORDS.search(t))]
        for u, _ in cands[:(2 if light else 6)]: add(u)
    name = o['name'] if not o['acronym'] or o['acronym'] in o['name'] else '%s (%s)' % (o['name'], o['acronym'])
    queries = ['"%s" official site' % o['name']] if light else [
        '"%s" director OR commander OR chief OR president' % o['name'],
        '%s contact email phone' % name]
    if not site: queries.insert(0, '"%s"' % o['name'])
    for q in queries:
        res = search(q); rec['searches'].append({'query': q, 'results': res})
        picks = [r for r in res if OFFICIAL.search(host(r['url'])) or (own and base_domain(host(r['url'])) == own)]
        if not site and not picks: picks = res[:1]
        for r in picks[:(1 if light else 3)]: add(r['url'])
    ok = sum(p['via'] != 'failed' for p in rec['pages'])
    rec['stats'] = {'pages': len(rec['pages']), 'ok': ok, 'archive': sum(p['via'] == 'archive.org' for p in rec['pages']),
                    'emails': sorted({e for p in rec['pages'] for e in p.get('emails', [])}),
                    'phones': sorted({e for p in rec['pages'] for e in p.get('phones', [])})}
    return rec

def main():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import poc_archive as pa
    orgs = list(csv.DictReader(open(D + 'orgs.csv', encoding='utf-8-sig')))
    byid = {o['id']: o for o in orgs}
    sel = []
    for g in GROUPS:
        pool = [o for o in orgs if o['branch_group'] == g or (g == 'Non-DoW' and o['branch_group'] in NON_DOW)]
        pool.sort(key=lambda o: (not pa.aging_archive(o, datetime.date.today()), o['verified_date'] != '', o['verified_date']))   # POCs from an old archive copy first, then blank, then oldest; file order breaks ties
        sel += pool[:PER_GROUP]
    conns = [c for c in csv.DictReader(open(D + 'connections.csv', encoding='utf-8-sig')) if c['relationship_source'].startswith('auto: default')][:N_CONN]
    sel_ids = [o['id'] for o in sel]
    light_ids = [i for c in conns for i in (c['from_id'], c['to_id']) if i not in sel_ids and i in byid]
    light_ids = list(dict.fromkeys(light_ids))
    os.makedirs(OUT + 'orgs', exist_ok=True)
    json.dump({'month': MONTH, 'run_date': datetime.date.today().isoformat(), 'orgs': [{'id': o['id'], 'name': o['name'], 'branch_group': o['branch_group']} for o in sel],
               'connections': [c['id'] for c in conns], 'connection_orgs': light_ids}, open(OUT + 'selection.json', 'w'), indent=1)
    jobs = [(byid[i], False) for i in sel_ids] + [(byid[i], True) for i in light_ids]
    done = []
    with cf.ThreadPoolExecutor(6) as ex:   # search calls pace themselves; page fetches run in parallel
        for rec in ex.map(lambda j: research_org(*j), jobs):
            json.dump(rec, open(OUT + 'orgs/%s.json' % rec['id'], 'w'), indent=1, ensure_ascii=False)
            done.append(rec); print(rec['id'], rec['name'][:50], rec['stats']['ok'], '/', rec['stats']['pages'], flush=True)
    json.dump([dict(c) for c in conns], open(OUT + 'connections.json', 'w'), indent=1, ensure_ascii=False)
    main_ids = set(sel_ids)
    L = ['# Monthly fetch · %s' % MONTH, '', 'Run date: %s. Search engine: %s.' % (datetime.date.today().isoformat(), 'Google' if GKEY and GCX else 'DuckDuckGo, Bing fallback'), '',
         '| Org | Group | Pages saved | From archive | Emails seen | Phones seen |', '| --- | --- | --- | --- | --- | --- |']
    for r in done:
        if r['id'] in main_ids:
            s = r['stats']; L.append('| %s | %s | %d/%d | %d | %d | %d |' % (r['name'].replace('|', '/'), byid[r['id']]['branch_group'], s['ok'], s['pages'], s['archive'], len(s['emails']), len(s['phones'])))
    nothing = [r['name'] for r in done if r['stats']['ok'] == 0]
    L += ['', '%d research orgs, %d connection-only orgs, %d connections.' % (len(sel_ids), len(light_ids), len(conns)), '',
          '**No page saved (%d):** %s' % (len(nothing), ', '.join(nothing) or 'none')]
    open(OUT + 'summary.md', 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L[-3:]))

if __name__ == '__main__':
    main()
