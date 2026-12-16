"""Phase 1 backfill: technology domains, how to engage, and what each org offers.

Runs in GitHub Actions with Google Gemini (free tier, no Claude usage) until every org has been researched, then stops
on its own. Each run goes as far as the keys' daily limits allow, in reports/audit-queue.csv order (highest priority first).

For each org it reads the org's own pages: anything already saved by the Monthly fetch, plus up to 6 more same-site
pages that look like "work with us / industry / submit / tech transfer / opportunities" pages, plus one web search.
Gemini answers in JSON, and plain code keeps an answer only if:
  - a Yes / No / Conditional answer names a saved page AND quotes it, and the quote is found word for word on that
    page. Otherwise the answer becomes Unknown. "Unknown" is never turned into "No".
  - an intake link is a page that actually loaded, or a link found on one.
  - domains come only from the controlled list in data/domains.csv (max 5 per org).
Evidence goes to data/sources.csv: "verified" only when the quote is on an official (.mil/.gov/.edu or the org's
own) site, otherwise "unverified". Domain tags are "inferred" (they are a judgement, not a quote).

Env: GEMINI_API_KEY (required), GEMINI_API_KEY_2 (optional second key; both keys run at the same time),
GEMINI_MODEL (optional), BATCH (default: every org left), MAX_MINUTES (time budget, default 320), GEMINI_PACE, RESEARCH_DIR (saved Monthly fetch pages, optional),
CARRY_DIR (yesterday's unmerged backfill files, optional), FAKE_GEMINI=1 (offline test).
Writes data/org_domains.csv, engagement.csv, capabilities.csv, sources.csv and reports/backfill-latest.md.
"""
import csv, datetime, glob, json, os, re, sys, time
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ids import new_ids, used_ids
import monthly_fetch as mf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = lambda p: os.path.join(ROOT, 'data', p)
TODAY = datetime.date.today().isoformat()
BATCH = int(os.environ.get('BATCH') or '1000')   # default: everything left
MAX_MINUTES = int(os.environ.get('MAX_MINUTES') or '320')
PACE = float(os.environ.get('GEMINI_PACE') or '6.5')   # seconds between calls, per key
API = 'https://generativelanguage.googleapis.com/v1beta/'
KEYS = [k for k in (os.environ.get('GEMINI_API_KEY', '').strip(), os.environ.get('GEMINI_API_KEY_2', '').strip()) if k]
FAKE = os.environ.get('FAKE_GEMINI') == '1'
VALS = {'Yes', 'No', 'Conditional', 'Unknown'}
ENG_Q = ['soldier_ideas', 'unsolicited', 'endorsement_required']
CAPS = ['research', 'engineering', 'prototyping', 'testing', 'funding', 'experimentation', 'requirements',
        'acquisition', 'integration', 'sustainment']
ELIGIBLE = ['soldier', 'unit', 'dow civilian', 'small business', 'large business', 'university', 'nonprofit',
            'individual', 'other government']
STAGES = ['concept', 'prototype', 'demonstration', 'technical testing', 'operational experimentation',
          'integration', 'transition', 'fielding']
ENGAGE_WORDS = re.compile(r'work.?with|partner|industry|business|submit|proposal|idea|innovat|tech(nology)?.?transfer|'
                          r'crada|baa|opportunit|solicit|challenge|accelerat|apply|engage|collaborat|services|capabilit|'
                          r'facilit|lab|contract|small.?business|sbir|faq', re.I)
COLS = {
    'org_domains.csv': ['org_id', 'domain_id', 'source_id'],
    'engagement.csv': ['org_id', *ENG_Q, 'eligible', 'stages', 'intake_label', 'intake_url', 'notes', 'source_id', 'researched'],
    'capabilities.csv': ['org_id', *CAPS, 'source_id', 'researched'],
}
SRC_COLS = ['id', 'record_type', 'record_id', 'field', 'url', 'source_type', 'source_title', 'published', 'checked',
            'state', 'confidence', 'notes']


def read(path):
    return list(csv.DictReader(open(path, encoding='utf-8-sig'))) if os.path.exists(path) else []


def write(path, cols, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, cols, extrasaction='ignore'); w.writeheader(); w.writerows(rows)


def norm(s):
    s = (s or '').lower().replace('’', "'").replace('“', '"').replace('”', '"').replace('–', '-').replace('—', '-')
    return ' '.join(re.sub(r'[^a-z0-9$%&@.\'" -]', ' ', s).split())


# ---------- Gemini (paced for the free tier, rotates keys and models on daily limits) ----------
def models_for(key):
    if os.environ.get('GEMINI_MODEL'): return [os.environ['GEMINI_MODEL']]
    try:
        ms = requests.get(API + 'models', params={'pageSize': 1000}, headers={'x-goog-api-key': key}, timeout=30).json().get('models', [])
    except Exception:
        ms = []
    def ver(n, kind):
        m = re.fullmatch(r'models/gemini-(\d+(?:\.\d+)?)-' + kind, n)
        return float(m.group(1)) if m else None
    ok = [m['name'] for m in ms if 'generateContent' in m.get('supportedGenerationMethods', [])]
    flash = sorted([n for n in ok if ver(n, 'flash')], key=lambda n: -ver(n, 'flash'))
    lite = sorted([n for n in ok if ver(n, 'flash-lite')], key=lambda n: -ver(n, 'flash-lite'))
    return [n.split('/', 1)[1] for n in flash[:2] + lite[:2]] or ['gemini-flash-latest']


class Lane:
    """One Gemini key. Each key paces itself, so two keys run side by side at full speed."""
    def __init__(self, key):
        self.key, self.models, self.last, self.dead = key, None, 0.0, False


def ask(prompt, lane):
    if FAKE: return fake_answer(prompt)
    if lane.models is None: lane.models = models_for(lane.key)
    while lane.models:
        model = lane.models[0]
        for attempt in range(5):
            wait = PACE - (time.time() - lane.last)
            if wait > 0: time.sleep(wait)
            lane.last = time.time()
            try:
                r = requests.post(API + 'models/%s:generateContent' % model, headers={'x-goog-api-key': lane.key}, timeout=180,
                                  json={'contents': [{'role': 'user', 'parts': [{'text': prompt}]}],
                                        'generationConfig': {'temperature': 0.1, 'responseMimeType': 'application/json'}})
            except requests.RequestException:
                time.sleep(20); continue
            if r.status_code == 200:
                parts = r.json().get('candidates', [{}])[0].get('content', {}).get('parts', [])
                txt = ''.join(p.get('text', '') for p in parts if not p.get('thought'))
                try: return json.loads(txt[txt.find('{'):txt.rfind('}') + 1])
                except ValueError: continue
            if r.status_code == 429 and ('PerDay' in r.text or 'per day' in r.text.lower()):
                print('daily limit reached on key %d / %s - next model' % (LANES.index(lane) + 1, model)); break
            if r.status_code in (429, 500, 503): time.sleep(30 * (attempt + 1)); continue
            print('Gemini error', r.status_code, r.text[:300]); return None
        lane.models.pop(0)
    lane.dead = True
    return None


LANES = [Lane(k) for k in KEYS] or ([Lane('fake')] if FAKE else [])


def research_all(todo, orgs, make_prompt, notes):
    """Fetch pages 8 orgs at a time while every Gemini key works through them in parallel.
    Stops when everything is done, every key is out for the day, or the time budget is used."""
    import queue, threading, concurrent.futures as cf
    ready, results, lock = queue.Queue(), {}, threading.Lock()
    deadline = time.time() + MAX_MINUTES * 60
    ex = cf.ThreadPoolExecutor(8)
    def fetch(oid):
        try: return oid, *gather(orgs[oid]), ''
        except Exception as e: return oid, [], [], 'page fetch failed (%s)' % type(e).__name__
    futs = [ex.submit(fetch, oid) for oid in todo]
    def feeder():
        for f in cf.as_completed(futs): ready.put(f.result())
    threading.Thread(target=feeder, daemon=True).start()
    left = [len(todo)]
    def worker(lane):
        while not lane.dead and time.time() < deadline:
            with lock:
                if left[0] <= 0: return
                left[0] -= 1
            try: item = ready.get(timeout=900)
            except queue.Empty: return
            oid, pages, links, err = item
            ans = ask(make_prompt(orgs[oid], pages), lane)
            if ans is None and lane.dead:
                with lock: left[0] += 1
                ready.put(item); return
            with lock: results[oid] = (pages, links, ans, err)
    threads = [threading.Thread(target=worker, args=(l,)) for l in LANES]
    for t in threads: t.start()
    for t in threads: t.join()
    ex.shutdown(wait=False, cancel_futures=True)
    if all(l.dead for l in LANES) and len(results) < len(todo):
        notes.append('Stopped early: both Gemini keys hit their daily limit. The rest continue on the next run.')
    elif time.time() >= deadline and len(results) < len(todo):
        notes.append('Stopped at the %d-minute time budget. The rest continue on the next run.' % MAX_MINUTES)
    return results


def fake_answer(prompt):
    """Offline test: answers from the first saved page so the checks can be exercised without a key."""
    m = re.search(r'PAGE (\S+).*?\n(.{60,400}?)\n', prompt.split('SAVED PAGES:')[-1], re.S)
    url, quote = (m.group(1), m.group(2)[:120]) if m else ('', '')
    good = {'value': 'Yes', 'note': 'test', 'url': url, 'quote': quote}
    return {'domains': ['dom-comms', 'dom-made-up'],
            'engagement': {'soldier_ideas': good, 'unsolicited': {'value': 'Yes', 'url': url, 'quote': 'this sentence is not on the page'},
                           'endorsement_required': {'value': 'Maybe'},
                           'eligible': {'values': ['small business', 'aliens'], 'url': url, 'quote': quote},
                           'stages': {'values': ['prototype'], 'url': url, 'quote': quote},
                           'intake': {'label': 'Work with us', 'url': url}},
            'capabilities': {c: (good if c == 'research' else {'value': 'Unknown'}) for c in CAPS}}


# ---------- pages ----------
def saved_pages(oid):
    base = os.environ.get('RESEARCH_DIR', '')
    if not base: return []
    for month in sorted(glob.glob(os.path.join(base, '*/')), reverse=True):
        p = os.path.join(month, 'orgs', oid + '.json')
        if os.path.exists(p):
            try: return [x for x in json.load(open(p)).get('pages', []) if x.get('via') != 'failed']
            except ValueError: return []
    return []


def gather(o):
    site = (o.get('website') or '').strip()
    site = site if site.lower().startswith('http') else ''
    pages, seen = saved_pages(o['id']), set()
    for p in pages: seen.add(p['url'].rstrip('/').lower())
    links = []
    def add(url):
        k = url.rstrip('/').lower()
        if k in seen or len(pages) >= 12: return []
        seen.add(k); p, ls = mf.fetch_page(url)
        if p['via'] != 'failed': pages.append(p)
        return ls
    own = mf.base_domain(mf.host(site)) if site else ''
    if site: links = add(site)
    cands = [(u, t) for u, t in links if own and mf.base_domain(mf.host(u)) == own and ENGAGE_WORDS.search(u + ' ' + t)]
    for u, _ in cands[:6]: add(u)
    q = '"%s" work with us OR submit idea OR industry partnership' % o['name']
    for r in mf.search(q, 6):
        if mf.OFFICIAL.search(mf.host(r['url'])) or (own and mf.base_domain(mf.host(r['url'])) == own):
            add(r['url'])
            break
    return pages, [u for u, _ in links]


def pages_block(pages, limit=40000, per=7000):
    pri = re.compile(ENGAGE_WORDS.pattern, re.I)
    out, n = [], 0
    for p in sorted(pages, key=lambda p: 0 if pri.search(p['url']) else 1):
        t = p.get('text', '')[:per]
        if n + len(t) > limit: t = t[:max(0, limit - n)]
        out.append('PAGE %s | title: %s\n%s' % (p['url'], p.get('title', ''), t)); n += len(t)
        if n >= limit: break
    return '\n\n'.join(out)


PROMPT = """You are filling in WayPoint, a public map of the US Department of War (formerly DoD) innovation ecosystem, for one
organization. Use ONLY the saved pages below plus the record. Never use memory for facts about this org.

ORGANIZATION: {name}
RECORD: {record}

1. domains: up to 5 technology domains this org clearly works in, by id, from this list only:
{domains}

2. engagement, from an innovator's point of view. For each question answer "Yes", "No", "Conditional" or "Unknown".
   Any answer except Unknown MUST give "url" (one of the PAGE urls below) and "quote" (an exact sentence copied from that page,
   15-300 characters, that supports the answer). If no page says it, answer "Unknown". Do not guess. Missing is Unknown, not No.
   "note": at most 15 plain words explaining a Conditional (e.g. "needs a government sponsor").
   - soldier_ideas: does it take ideas or problems directly from Soldiers / service members / units?
   - unsolicited: does it accept unsolicited proposals or submissions (BAA, open call, CRADA request, idea portal)?
   - endorsement_required: does engaging it require command endorsement, a sponsor or a validated requirement?
   - eligible: who can engage, from {eligible} (values list + url + quote; empty list if not stated)
   - stages: development stages it supports, from {stages} (values list + url + quote; empty list if not stated)
   - intake: the official page or portal an outsider uses to start ("label", "url"); url must be a PAGE below or a link printed on one.

3. capabilities: for each of {caps} answer Yes / No / Conditional / Unknown with url + quote under the same rule:
   does this org itself do or offer that function to innovators? (Conditional = only for some customers or with a sponsor.)

JSON only:
{{"domains": [], "engagement": {{"soldier_ideas": {{"value": "", "note": "", "url": "", "quote": ""}}, "unsolicited": {{...}},
"endorsement_required": {{...}}, "eligible": {{"values": [], "url": "", "quote": ""}}, "stages": {{"values": [], "url": "", "quote": ""}},
"intake": {{"label": "", "url": ""}}}}, "capabilities": {{"research": {{"value": "", "url": "", "quote": ""}}, ...}}}}

SAVED PAGES:
{pages}"""


def check(ans, pages, links, site):
    """Keep only what the pages back up. Returns (value, url, quote, official) or Unknown."""
    by = {}
    for p in pages:
        for k in (p.get('url'), p.get('final_url'), p.get('archive_url')):
            if k: by[k.rstrip('/').lower()] = p
    own = mf.base_domain(mf.host(site)) if site else ''
    def proof(a):
        if not isinstance(a, dict): return None
        p = by.get((a.get('url') or '').rstrip('/').lower())
        q = norm(a.get('quote'))
        if not p or len(q) < 15 or q not in norm(p.get('text')): return None
        h = mf.host(p.get('final_url') or p['url'])
        official = bool(mf.OFFICIAL.search(h) or (own and mf.base_domain(h) == own)) and p.get('via') != 'archive.org'
        return p['url'], ' '.join(str(a.get('quote', '')).split())[:300], official
    def yn(a):
        v = (a or {}).get('value') if isinstance(a, dict) else None
        if v not in VALS or v == 'Unknown': return ('Unknown', '', '', False, '')
        pr = proof(a)
        if not pr: return ('Unknown', '', '', False, '')
        return (v, *pr, ' '.join(str(a.get('note', '')).split()[:15]))
    def multi(a, allowed):
        vals = [v for v in (a or {}).get('values', []) if v in allowed] if isinstance(a, dict) else []
        pr = proof(a) if vals else None
        return (vals, *pr) if pr else ([], '', '', False)
    eng = ans.get('engagement') or {}
    out = {'eng': {q: yn(eng.get(q)) for q in ENG_Q},
           'eligible': multi(eng.get('eligible'), ELIGIBLE), 'stages': multi(eng.get('stages'), STAGES),
           'caps': {c: yn((ans.get('capabilities') or {}).get(c)) for c in CAPS}}
    intake = eng.get('intake') if isinstance(eng.get('intake'), dict) else {}
    iu = (intake.get('url') or '').strip()
    linked = {u.rstrip('/').lower() for u in links} | set(by)
    ok = iu.lower().startswith('http') and (iu.rstrip('/').lower() in linked or any(iu in p.get('text', '') for p in pages))
    out['intake'] = (' '.join(str(intake.get('label', '')).split())[:60] or 'Official page', iu) if ok else ('', '')
    return out


def merge_rows(cur, prev, key):
    have = {key(r) for r in cur}
    return cur + [r for r in prev if key(r) not in have]


def main():
    if not KEYS and not FAKE: sys.exit('GEMINI_API_KEY is not set.')
    orgs = {o['id']: o for o in read(D('orgs.csv'))}
    domains = {d['id']: d for d in read(D('domains.csv'))}
    rows = {f: read(D(f)) for f in COLS}
    srcs = read(D('sources.csv'))
    carry = os.environ.get('CARRY_DIR', '')
    if carry:  # keep yesterday's unmerged results
        for f, k in [('org_domains.csv', lambda r: (r['org_id'], r['domain_id'])), ('engagement.csv', lambda r: r['org_id']),
                     ('capabilities.csv', lambda r: r['org_id'])]:
            rows[f] = merge_rows(rows[f], read(os.path.join(carry, f)), k)
        srcs = merge_rows(srcs, read(os.path.join(carry, 'sources.csv')), lambda r: r['id'])
    done = {r['org_id'] for r in rows['engagement.csv']}
    queue = [q['id'] for q in read(os.path.join(ROOT, 'reports', 'audit-queue.csv')) if q['id'] in orgs]
    queue += [i for i in orgs if i not in queue]
    todo = [i for i in queue if i not in done][:BATCH]
    seen = used_ids() | {s['id'] for s in srcs}
    dom_list = '\n'.join('   %s: %s (%s)' % (d['id'], d['domain'], d['includes']) for d in domains.values())
    stats = {'orgs': 0, 'no_pages': 0, 'answered': 0, 'kept': 0, 'dropped': 0, 'verified': 0}
    notes = []

    def source(oid, field, url, quote, official, stype='official-site', state=None, conf='medium'):
        sid = new_ids('source', 1, seen)[0]
        srcs.append({'id': sid, 'record_type': 'org', 'record_id': oid, 'field': field, 'url': url, 'source_type': stype,
                     'source_title': '', 'published': '', 'checked': TODAY,
                     'state': state or ('verified' if official else 'unverified'), 'confidence': conf,
                     'notes': ('Quote: ' + quote) if quote else ''})
        if (state or ('verified' if official else 'unverified')) == 'verified': stats['verified'] += 1
        return sid

    def make_prompt(o, pages):
        record = {k: o.get(k, '') for k in ('name', 'acronym', 'org_type', 'branch_or_owner', 'parent_org', 'website', 'description')}
        return PROMPT.format(name=o['name'], record=json.dumps(record), domains=dom_list, eligible=ELIGIBLE, stages=STAGES,
                             caps=CAPS, pages=pages_block(pages) or '(no pages could be downloaded; answer Unknown for everything except domains)')
    results = research_all(todo, orgs, make_prompt, notes)
    for oid in todo:
        if oid not in results: continue
        o = orgs[oid]; stats['orgs'] += 1
        pages, links, ans, err = results[oid]
        if err: notes.append('%s: %s' % (o['name'], err))
        if not pages: stats['no_pages'] += 1
        if not isinstance(ans, dict):
            notes.append('%s: no usable answer from Gemini; will retry next run' % o['name']); continue
        stats['answered'] += 1
        site = o.get('website', '')
        # domains
        picked = [d for d in ans.get('domains', []) if d in domains][:5]
        if picked:
            sid = source(oid, 'domains', site if site.startswith('http') else 'https://github.com/waypoint-ecosystem/waypoint',
                         '', False, stype='ai-classification', state='inferred', conf='medium')
            rows['org_domains.csv'] = [r for r in rows['org_domains.csv'] if r['org_id'] != oid]
            rows['org_domains.csv'] += [{'org_id': oid, 'domain_id': d, 'source_id': sid} for d in picked]
        c = check(ans, pages, links, site)
        eng = {'org_id': oid, 'researched': TODAY, 'notes': ''}
        first = ''
        for q in ENG_Q:
            v, url, quote, off, note = c['eng'][q]
            eng[q] = v
            if v != 'Unknown':
                s = source(oid, 'engagement.' + q, url, quote, off); first = first or s; stats['kept'] += 1
                if note: eng['notes'] = (eng['notes'] + ' ' if eng['notes'] else '') + '%s: %s.' % (q.replace('_', ' '), note)
            elif (ans.get('engagement') or {}).get(q, {}).get('value') not in (None, '', 'Unknown'): stats['dropped'] += 1
        for f in ('eligible', 'stages'):
            vals, url, quote, off = c[f]
            eng[f] = ';'.join(vals)
            if vals: s = source(oid, 'engagement.' + f, url, quote, off); first = first or s; stats['kept'] += 1
        eng['intake_label'], eng['intake_url'] = c['intake']
        if eng['intake_url']: stats['kept'] += 1; s = source(oid, 'engagement.intake_url', eng['intake_url'], '', mf.OFFICIAL.search(mf.host(eng['intake_url'])) is not None); first = first or s
        eng['source_id'] = first
        rows['engagement.csv'] = [r for r in rows['engagement.csv'] if r['org_id'] != oid] + [eng]
        cap = {'org_id': oid, 'researched': TODAY}
        first = ''
        for k in CAPS:
            v, url, quote, off, _ = c['caps'][k]
            cap[k] = v
            if v != 'Unknown':
                s = source(oid, 'capability.' + k, url, quote, off); first = first or s; stats['kept'] += 1
            elif ((ans.get('capabilities') or {}).get(k) or {}).get('value') not in (None, '', 'Unknown'): stats['dropped'] += 1
        cap['source_id'] = first
        rows['capabilities.csv'] = [r for r in rows['capabilities.csv'] if r['org_id'] != oid] + [cap]
        print('%-60s pages=%d domains=%d' % (o['name'][:60], len(pages), len(picked)))

    for f, cols in COLS.items():  # drop rows for orgs that were merged or removed since they were researched
        write(D(f), cols, sorted([r for r in rows[f] if r['org_id'] in orgs], key=lambda r: (r['org_id'], r.get('domain_id', ''))))
    conn_ids = {c['id'] for c in read(D('connections.csv'))}
    srcs = [x for x in srcs if (x['record_type'] != 'org' or x['record_id'] in orgs) and (x['record_type'] != 'connection' or x['record_id'] in conn_ids)]
    write(D('sources.csv'), SRC_COLS, srcs)
    left = len([i for i in queue if i not in {r['org_id'] for r in rows['engagement.csv']}])
    L = ['# Phase 1 backfill · %s' % TODAY, '',
         'Gemini read each org\'s own pages. Plain code kept an answer only if its quote is on the cited page, word for word.', '',
         '- Orgs this run: **%d** (%d with no page that would load; those got domains only)' % (stats['orgs'], stats['no_pages']),
         '- Answers kept with proof on the page: **%d** (%d source rows on official sites, marked verified)' % (stats['kept'], stats['verified']),
         '- Answers dropped to Unknown (quote missing or not on the page): **%d**' % stats['dropped'],
         '- Orgs still to research: **%d**%s' % (left, ' (backfill complete, it stops running now)' if left == 0 else ''), '']
    L += ['## Notes', ''] + ['- ' + n for n in notes] if notes else []
    os.makedirs(os.path.join(ROOT, 'reports'), exist_ok=True)
    # a pass that researched nothing (for example a rebuild after a merge conflict) must not overwrite the real run's report
    if stats['orgs'] or not os.path.exists(os.path.join(ROOT, 'reports', 'backfill-latest.md')):
        open(os.path.join(ROOT, 'reports', 'backfill-latest.md'), 'w').write('\n'.join(L) + '\n')
    open(os.path.join(ROOT, 'reports', '.backfill-left'), 'w').write(str(left))
    print('\n'.join(L))


if __name__ == '__main__':
    main()
