"""Monthly WayPoint update, done by Google Gemini inside GitHub Actions (no Claude usage).
Reads the batch that pipeline/monthly_fetch.py saved (research/<YYYY-MM>/ on the research-cache branch), asks Gemini to read
each org's saved official pages, then applies only what passes plain-code checks:
  - every POC name, email and phone must appear word for word on the saved page it cites, or it is dropped;
  - an org is verified only if Gemini confirms it from a saved page on an official domain;
  - parent_org must be an existing org name; a new website must be a page that actually loaded; a new name must appear
    on the cited page and is always listed for the owner's review.
Writes data/*.csv in one pass, appends CHANGELOG.md, and writes reports/monthly-<YYYY-MM>.md (the PR body).
Needs GEMINI_API_KEY. Optional GEMINI_MODEL; otherwise the newest Flash model the key can use is picked automatically."""
import csv, json, os, re, sys, time, datetime, urllib.parse as up
import requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import poc_archive as pa

D = 'data/'
MONTH = os.environ.get('MONTH') or datetime.date.today().strftime('%Y-%m')
RES = os.environ.get('RESEARCH_DIR', 'cache/research') + '/' + MONTH + '/'
TODAY = datetime.date.today().isoformat()
KEY = os.environ.get('GEMINI_API_KEY', '').strip()
API = 'https://generativelanguage.googleapis.com/v1beta/'
TYPES = ['reports to', 'funds', 'runs', 'partners with', 'feeds into']
OFFICIAL = re.compile(r'\.(mil|gov|edu|int)$|\.army$', re.I)
PAGE_CHARS, ORG_CHARS, PACE = 8000, 45000, 7.0

# ---------- Gemini ----------
def pick_models():
    if os.environ.get('GEMINI_MODEL'): return [os.environ['GEMINI_MODEL']]
    try:
        ms = requests.get(API + 'models', params={'pageSize': 1000}, headers={'x-goog-api-key': KEY}, timeout=30).json().get('models', [])
    except Exception: ms = []
    def ver(n, kind):
        m = re.fullmatch(r'models/gemini-(\d+(?:\.\d+)?)-' + kind, n)
        return float(m.group(1)) if m else None
    ok = [m['name'] for m in ms if 'generateContent' in m.get('supportedGenerationMethods', [])]
    flash = sorted([n for n in ok if ver(n, 'flash')], key=lambda n: -ver(n, 'flash'))
    lite = sorted([n for n in ok if ver(n, 'flash-lite')], key=lambda n: -ver(n, 'flash-lite'))
    names = [n.split('/', 1)[1] for n in flash[:2] + lite[:2]]
    return names or ['gemini-flash-latest']

MODELS, LAST = [], [0.0]
def ask(prompt):
    """One JSON answer from Gemini. Paced for the free tier; on a daily-quota error moves to the next model."""
    while MODELS:
        model = MODELS[0]
        for attempt in range(5):
            wait = PACE - (time.time() - LAST[0])
            if wait > 0: time.sleep(wait)
            LAST[0] = time.time()
            try:
                r = requests.post(API + 'models/%s:generateContent' % model, headers={'x-goog-api-key': KEY}, timeout=180,
                                  json={'contents': [{'role': 'user', 'parts': [{'text': prompt}]}],
                                        'generationConfig': {'temperature': 0.1, 'responseMimeType': 'application/json'}})
            except requests.RequestException:
                time.sleep(20); continue
            if r.status_code == 200:
                parts = r.json().get('candidates', [{}])[0].get('content', {}).get('parts', [])
                txt = ''.join(p.get('text', '') for p in parts if not p.get('thought'))
                try: return json.loads(txt[txt.find('{'):txt.rfind('}') + 1] if '{' in txt else txt)
                except ValueError: continue
            if r.status_code == 429 and ('PerDay' in r.text or 'per day' in r.text.lower()):
                print('daily quota used up on', model, '- switching model'); break
            if r.status_code in (429, 500, 503): time.sleep(30 * (attempt + 1)); continue
            print('Gemini error', r.status_code, r.text[:300]); return None
        MODELS.pop(0)
    return None

# ---------- helpers ----------
def norm(s): return ' '.join((s or '').split()).lower()
def digits(s): return re.sub(r'\D', '', s or '')
def host(u):
    try: return (up.urlparse(u).hostname or '').lower()
    except ValueError: return ''
def base(h):
    p = h.split('.')
    return '.'.join(p[-3:]) if len(p) >= 3 and p[-2] in ('army', 'navy', 'af', 'osd', 'socom') else '.'.join(p[-2:])
def page_keys(p): return {k.rstrip('/').lower() for k in (p.get('url'), p.get('final_url'), p.get('archive_url')) if k}
def find_page(rec, url):
    u = (url or '').rstrip('/').lower()
    return next((p for p in rec['pages'] if p['via'] != 'failed' and u in page_keys(p)), None) if u else None
def on_page(p, value, kind):
    if not p or not value: return False
    if kind == 'phone':
        d = digits(value)[-10:]
        return len(d) == 10 and (d in digits(p.get('text', '')) or any(digits(x).endswith(d) for x in p.get('phones', [])))
    if kind == 'email':
        return value.lower() in (p.get('text', '').lower()) or value.lower() in [e.lower() for e in p.get('emails', [])]
    return norm(value) in norm(p.get('text', ''))

def pages_block(rec, limit=ORG_CHARS, per=PAGE_CHARS):
    pri = re.compile(r'leader|director|command|contact|staff|about|bio|team|people|poc', re.I)
    ps = sorted([p for p in rec['pages'] if p['via'] != 'failed'], key=lambda p: 0 if pri.search(p['url']) else 1)
    out, n = [], 0
    for p in ps:
        t = p.get('text', '')[:per]
        head = 'PAGE %s%s | title: %s | emails on page: %s | phones on page: %s' % (
            p['url'], ' (Internet Archive copy dated %s)' % p.get('archive_date', '')[:8] if p['via'] == 'archive.org' else '',
            p.get('title', ''), ', '.join(p.get('emails', [])[:15]), ', '.join(p.get('phones', [])[:15]))
        if n + len(t) > limit: t = t[:max(0, limit - n)]
        out.append(head + '\n' + t); n += len(t)
        if n >= limit: break
    for s in rec.get('searches', []):
        out.append('SEARCH "%s":\n' % s['query'] + '\n'.join('- %s | %s | %s' % (r['url'], r['title'], r['snippet'][:200]) for r in s['results'][:6]))
    return '\n\n'.join(out) or '(no pages could be downloaded)'

ORG_PROMPT = """You are verifying one organization for WayPoint, a public map of the US Department of War (formerly DoD) innovation ecosystem.
Today is {today}. Use ONLY the saved pages below. Do not use memory for people, emails or phone numbers.

CURRENT RECORD:
{record}

EXISTING ORG NAMES you may use as parent_org (exact text only, or keep current value): see list at end.

TASKS
1. Point of contact: the leader or office POC that the org's own official page lists (director, commander, chief, president, or an office inbox/main line).
   Copy name, title, email and phone EXACTLY as written on the page. Never build an email from a pattern. If only an office inbox/main line is listed,
   leave poc_name empty and put the office name in poc_title. poc_source = the PAGE url you copied from. If nothing is listed, leave all POC fields empty.
   Prefer current leadership pages; if the page looks old (or is an archive copy), say so in review_notes.
2. Check name, acronym, website, parent_org, location, description against the pages. Change a field only if a page clearly shows the current value is wrong.
   description: 1-3 plain factual sentences on what the org does (rewrite marketing language or an empty description from the pages).
3. If the pages show the org was renamed, merged, disbanded or moved, explain in review_notes with the page url.
4. verified = true only if an OFFICIAL page (the org's own site or .mil/.gov/.edu) below confirms the name, website, parent and description. core_source = that page url.
5. display_name: the short common name people actually say, at most 45 characters, never a bare acronym, never the long official title (e.g. "Army Research Institute").

Answer with JSON only:
{{"verified": bool, "core_source": "", "name": "", "acronym": "", "website": "", "parent_org": "", "location": "", "description": "",
 "poc_name": "", "poc_title": "", "poc_email": "", "poc_phone": "", "poc_source": "", "display_name": "", "review_notes": ""}}
(name..description = final values; repeat the current value when unchanged.)

SAVED PAGES:
{pages}

EXISTING ORG NAMES:
{names}"""

CONN_PROMPT = """You are checking one link on WayPoint, a public map of the US Department of War innovation ecosystem. Use ONLY the saved pages below.
Link: FROM "{a}" -> TO "{b}". Choose the relationship that the pages support, read in the FROM -> TO direction:
"reports to" (FROM sits under TO), "funds" (FROM funds TO), "runs" (FROM manages/operates TO), "partners with", "feeds into" (FROM supplies research, tech or work into TO's programs).
If the true relationship runs the other way (e.g. TO manages FROM), set reversed=true and give the type for the TO -> FROM direction.
If the pages give no support or the link looks wrong, set questionable=true and say why.
source_url must be a PAGE url below that supports the answer.
Answer JSON only: {{"relationship_type": "", "reversed": false, "questionable": false, "source_url": "", "reason": ""}}

FROM ORG: {a_rec}
{a_pages}

TO ORG: {b_rec}
{b_pages}"""

DN_PROMPT = """For each organization below, give the short common name people actually say, for a map label: at most 45 characters,
never a bare acronym (not "ARI"), never the long official title. Example: "Army Research Institute for the Behavioral and Social Sciences" -> "Army Research Institute".
Keep well-known short forms with a word attached where needed (e.g. "DEVCOM Soldier Center"). Answer JSON only: {{"names": {{"<id>": "<display name>", ...}}}}
{items}"""

def main():
    if not KEY: sys.exit('GEMINI_API_KEY is not set: add it under Settings > Secrets and variables > Actions.')
    if not os.path.exists(RES + 'selection.json'): sys.exit('No saved batch at %s: run the Monthly fetch workflow first.' % RES)
    MODELS.extend(pick_models()); print('Models:', MODELS)
    sel = json.load(open(RES + 'selection.json'))
    of = open(D + 'orgs.csv', encoding='utf-8-sig'); orgs = list(csv.DictReader(of)); ofields = list(orgs[0].keys()); of.close()
    cf_ = open(D + 'connections.csv', encoding='utf-8-sig'); conns = list(csv.DictReader(cf_)); cfields = list(conns[0].keys()); cf_.close()
    dn_rows = list(csv.DictReader(open(D + 'display_names.csv', encoding='utf-8-sig')))
    for r in dn_rows:   # tolerate an unquoted comma inside a name (extra pieces land under the None key)
        if r.get(None): r['display_name'] = ','.join([r['display_name']] + r.pop(None))
    n_orgs, n_conns, n_dn = len(orgs), len(conns), len(dn_rows)
    byid = {o['id']: o for o in orgs}; names = sorted(o['name'] for o in orgs); nameset = set(names)
    dn = {r['id']: r['display_name'] for r in dn_rows}
    recs = {}
    def rec(i):
        if i not in recs:
            try: recs[i] = json.load(open(RES + 'orgs/%s.json' % i))
            except FileNotFoundError: recs[i] = {'id': i, 'pages': [], 'searches': []}
        return recs[i]
    rep = {'verified': [], 'pocs': [], 'fixes': [], 'judge': [], 'unverified': [], 'conn_typed': [], 'conn_q': [], 'dn': [], 'dropped': []}
    touched = []
    # ---- A. orgs ----
    for s in sel['orgs']:
        o = byid.get(s['id'])
        if not o: continue
        r = rec(o['id']); touched.append(o['id'])
        record = {k: o[k] for k in ('name', 'acronym', 'branch_or_owner', 'org_type', 'parent_org', 'location', 'website', 'description')}
        a = ask(ORG_PROMPT.format(today=TODAY, record=json.dumps(record, ensure_ascii=False), pages=pages_block(r), names='\n'.join(names)))
        if not a:
            o['review_notes'] = 'monthly-update %s: not verified, no usable answer from the AI step.' % TODAY
            rep['unverified'].append((o['name'], 'no AI answer')); continue
        notes = [a.get('review_notes', '').strip()] if a.get('review_notes', '').strip() else []
        # POC: every value must be on the cited page
        src = find_page(r, a.get('poc_source'))
        pv = {}
        for f, kind in (('poc_name', 'text'), ('poc_email', 'email'), ('poc_phone', 'phone')):
            v = (a.get(f) or '').strip()
            if not v: continue
            if on_page(src, v, kind): pv[f] = v
            else: rep['dropped'].append((o['name'], f, v)); notes.append('Dropped %s "%s": not found word for word on the cited page.' % (f, v))
        if (a.get('poc_name') or '').strip() and 'poc_name' not in pv:
            pv = {}   # the named person failed the check, so the rest of that POC can't be trusted either
        if pv:
            pv['poc_title'] = (a.get('poc_title') or '').strip()
            pv['poc_source'] = src.get('archive_url') if src['via'] == 'archive.org' else src['url']
            if src['via'] == 'archive.org': notes.append('POC taken from an Internet Archive copy dated %s; confirm it is still current.' % src.get('archive_date', '')[:8])
            for f in ('poc_name', 'poc_title', 'poc_email', 'poc_phone', 'poc_source'): o[f] = pv.get(f, '')
            rep['pocs'].append((o['name'], o['poc_name'] or o['poc_title'], o['poc_email'], o['poc_phone'], o['poc_source']))
        # core fields
        core = find_page(r, a.get('core_source'))
        core_official = bool(core) and (OFFICIAL.search(host(core['url'])) or (o['website'] and base(host(core['url'])) == base(host(o['website']))))
        for f in ('acronym', 'location', 'description'):
            v = (a.get(f) or '').strip()
            if v and v != o[f] and core:
                rep['fixes'].append((o['name'], f, o[f], v, core['url'])); o[f] = v
        v = (a.get('parent_org') or '').strip()
        if v and v != o['parent_org']:
            if v in nameset: rep['fixes'].append((o['name'], 'parent_org', o['parent_org'], v, a.get('core_source', ''))); o['parent_org'] = v
            else: notes.append('Suggested parent "%s" is not an org on the map; not changed.' % v)
        v = (a.get('website') or '').strip()
        if v and v.rstrip('/') != o['website'].rstrip('/'):
            p = find_page(r, v)
            if p and p['via'] == 'direct': rep['fixes'].append((o['name'], 'website', o['website'], v, v)); o['website'] = v
            else: notes.append('Suggested website %s did not load in the fetch; not changed.' % v)
        v = (a.get('name') or '').strip()
        if v and v != o['name']:
            if core and on_page(core, v, 'text'):
                rep['fixes'].append((o['name'], 'name', o['name'], v, core['url'])); rep['judge'].append((o['name'], 'Name changed to "%s" (%s). Check it is a rename, not a different org.' % (v, core['url'])))
                o['name'] = v
            else: notes.append('Suggested name "%s" not confirmed on the source page; not changed.' % v)
        old_archive = bool(src and src.get('via') == 'archive.org' and pv) and (lambda d: d and (datetime.date.today() - d).days > 183)(pa.archive_date(o.get('poc_source')))
        if old_archive: notes.append('POC is from an Internet Archive copy older than 6 months: shown as aging, not verified, until rechecked on the live page.')
        if a.get('verified') and core_official and not old_archive:
            o['verified_date'], o['verified_by'] = TODAY, 'monthly-update'; rep['verified'].append(o['name'])
        else:
            why = 'no official page in the saved batch confirmed the core details' if not core_official else 'the AI step could not confirm all core details'
            notes.insert(0, 'Not verified: %s.' % why); rep['unverified'].append((o['name'], why))
        if any(k in ' '.join(notes).lower() for k in ('renam', 'merg', 'disband', 'deactivat', 'redesignat', 'moved')): rep['judge'].append((o['name'], ' '.join(notes)))
        o['review_notes'] = ('monthly-update %s: ' % TODAY + ' '.join(notes)) if notes else ''
        d = (a.get('display_name') or '').strip()
        if d and o['id'] not in dn and len(d) <= 45 and d.upper() != d and d != o['acronym']: dn[o['id']] = d; rep['dn'].append((o['name'], d, 'added'))
        print('org', o['id'], 'verified' if o['verified_date'] == TODAY else 'not verified', '| POC' if pv else '', flush=True)
    # ---- B. connections ----
    cby = {c['id']: c for c in conns}
    for cid in sel['connections']:
        c = cby.get(cid)
        if not c or not c['relationship_source'].startswith('auto: default'): continue
        ra, rb = rec(c['from_id']), rec(c['to_id'])
        A, B = byid[c['from_id']], byid[c['to_id']]
        brief = lambda x: json.dumps({k: x[k] for k in ('name', 'acronym', 'parent_org', 'website', 'description')}, ensure_ascii=False)
        a = ask(CONN_PROMPT.format(a=A['name'], b=B['name'], a_rec=brief(A), b_rec=brief(B), a_pages=pages_block(ra, 15000, 5000), b_pages=pages_block(rb, 15000, 5000)))
        p = find_page(ra, (a or {}).get('source_url')) or find_page(rb, (a or {}).get('source_url'))
        t = ((a or {}).get('relationship_type') or '').strip().lower()
        if not a or not p:
            c['relationship_source'] = 'monthly-update: questionable - no official page in the saved batch supports this link'
            rep['conn_q'].append((A['name'], B['name'], 'no supporting page found'))
        elif a.get('questionable') or t not in TYPES:
            c['relationship_source'] = 'monthly-update: questionable - ' + (a.get('reason') or 'not supported by the saved pages').strip()
            rep['conn_q'].append((A['name'], B['name'], a.get('reason', '')))
        elif a.get('reversed'):
            c['relationship_source'] = 'monthly-update: questionable - direction looks reversed: %s %s %s (%s)' % (B['name'], t, A['name'], p['url'])
            rep['conn_q'].append((A['name'], B['name'], 'reversed: "%s" %s "%s"' % (B['name'], t, A['name'])))
        else:
            src = p.get('archive_url') if p['via'] == 'archive.org' else p['url']
            c['relationship_type'], c['relationship_source'] = t, 'monthly-update: ' + src
            rep['conn_typed'].append((A['name'], t, B['name'], src))
        print('conn', cid, c['relationship_source'][:60], flush=True)
    # ---- C. display names for long names ----
    need = [o for o in orgs if len(o['name']) > 40 and o['id'] not in dn]
    for i in range(0, len(need), 40):
        chunk = need[i:i + 40]
        a = ask(DN_PROMPT.format(items='\n'.join('%s | %s | acronym: %s' % (o['id'], o['name'], o['acronym']) for o in chunk))) or {}
        for o in chunk:
            d = (a.get('names', {}).get(o['id']) or '').strip()
            if d and len(d) <= 45 and d.upper() != d and d != o['acronym']: dn[o['id']] = d; rep['dn'].append((o['name'], d, 'added'))
    # ---- write + check ----
    with open(D + 'orgs.csv', 'w', newline='', encoding='utf-8-sig') as fh:
        w = csv.DictWriter(fh, fieldnames=ofields); w.writeheader(); w.writerows(orgs)
    with open(D + 'connections.csv', 'w', newline='', encoding='utf-8-sig') as fh:
        w = csv.DictWriter(fh, fieldnames=cfields); w.writeheader(); w.writerows(conns)
    order = [r['id'] for r in dn_rows] + [i for i in dn if i not in {r['id'] for r in dn_rows}]
    dn_bom = open(D + 'display_names.csv', 'rb').read(3) == b'\xef\xbb\xbf'   # keep the file's own encoding and line endings
    with open(D + 'display_names.csv', 'w', newline='', encoding='utf-8-sig' if dn_bom else 'utf-8') as fh:
        w = csv.writer(fh, lineterminator='\n'); w.writerow(['id', 'display_name']); w.writerows([(i, dn[i]) for i in order])
    o2 = list(csv.DictReader(open(D + 'orgs.csv', encoding='utf-8-sig'))); c2 = list(csv.DictReader(open(D + 'connections.csv', encoding='utf-8-sig')))
    d2 = list(csv.DictReader(open(D + 'display_names.csv', encoding='utf-8-sig')))
    ids = {o['id'] for o in o2}
    problems = [m for ok, m in [
        (len(o2) == n_orgs, 'orgs row count changed'), (len(c2) == n_conns, 'connections row count changed'), (len(d2) >= n_dn, 'display names shrank'),
        (list(o2[0].keys()) == ofields, 'orgs columns changed'), (list(c2[0].keys()) == cfields, 'connections columns changed'),
        (all(o['name'].strip() for o in o2), 'blank org name'), (all(r['id'] in ids for r in d2), 'display name for unknown id')] if not ok]
    if problems: sys.exit('Checks failed: ' + '; '.join(problems))
    # ---- report ----
    model_used = MODELS[0] if MODELS else 'none (quota used up)'
    S = [('Orgs researched', len(touched)), ('Orgs verified', len(rep['verified'])), ('POCs added', len(rep['pocs'])),
         ('Data corrections', len(rep['fixes'])), ('Connections typed', len(rep['conn_typed'])), ('Questionable connections', len(rep['conn_q'])),
         ('Display names added', len(rep['dn'])), ('POC values dropped (not on page)', len(rep['dropped'])), ('Orgs not verified', len(rep['unverified']))]
    L = ['# Monthly update · %s' % MONTH, '',
         'Done on GitHub by Google Gemini (`%s`) from the saved batch on `research-cache` (`research/%s/`). No Claude usage. '
         'Every POC name, email and phone below was checked word for word against the page it links to; anything that failed was dropped. '
         'Merge to publish, or close to discard.' % (model_used, MONTH), '', '| Item | Count |', '| --- | --- |'] + ['| %s | %d |' % x for x in S]
    L += ['', '## (a) POCs added (%d)' % len(rep['pocs']), ''] + ['- **%s**: %s%s%s ([source](%s))' % (n, p, ', ' + e if e else '', ', ' + ph if ph else '', s) for n, p, e, ph, s in rep['pocs']] or ['None.']
    L += ['', '## (b) Corrections (%d)' % len(rep['fixes']), ''] + ['- **%s** · %s: "%s" → "%s" ([source](%s))' % (n, f, (old[:80] + '…') if len(old) > 80 else old, (new[:120] + '…') if len(new) > 120 else new, s) for n, f, old, new, s in rep['fixes']] or ['None.']
    L += ['', '## Connections typed (%d)' % len(rep['conn_typed']), ''] + ['- %s **%s** %s ([source](%s))' % x for x in rep['conn_typed']] or ['None.']
    L += ['', '## Display names added (%d)' % len(rep['dn']), ''] + ['- %s → **%s**' % (n, d) for n, d, _ in rep['dn']] or ['None.']
    L += ['', '## (c) Needs the owner\'s judgment', '', '**Renames, mergers, moves:**', ''] + (['- **%s**: %s' % x for x in rep['judge']] or ['None.'])
    L += ['', '**Questionable connections:**', ''] + (['- %s → %s: %s' % x for x in rep['conn_q']] or ['None.'])
    L += ['', '**Not verified this month:**', ''] + (['- %s: %s' % x for x in rep['unverified']] or ['None.'])
    L += ['', '<details><summary>POC values dropped by the word-for-word check (%d)</summary>' % len(rep['dropped']), ''] + ['- %s · %s: %s' % x for x in rep['dropped']] + ['', '</details>']
    os.makedirs('reports', exist_ok=True)
    open('reports/monthly-%s.md' % MONTH, 'w').write('\n'.join(L) + '\n')
    open('CHANGELOG.md', 'a').write('\n## %s: Monthly update\n' % TODAY + ''.join('- %s: %d\n' % x for x in S) + '- Done by Gemini (`%s`) in GitHub Actions from the saved batch; details in `reports/monthly-%s.md`.\n' % (model_used, MONTH))
    print('\n'.join(L[:16]))

if __name__ == '__main__':
    main()
