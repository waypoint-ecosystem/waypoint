"""Phase 2 backfill: facilities (labs, ranges, test sites, makerspaces, proving grounds) and what they can test.

Runs in GitHub Actions with Google Gemini (free tier, no Claude usage) until every org has been checked for facilities,
then stops on its own. It reuses the Phase 1 machinery (paced Gemini keys, page fetching, word-for-word quote check).

Order: orgs whose capabilities say "testing" = Yes/Conditional first, then orgs whose name or description mentions a
facility word, then the rest in reports/audit-queue.csv order.

For each org Gemini reads the org's own pages (saved Monthly fetch pages, same-site pages that look like facility / test /
capability pages, one web search) and lists the facilities the ORG ITSELF operates. Plain code keeps:
  - a facility only if the page it cites contains the quote word for word AND contains the facility's name.
  - a test type only if its own quote is on the cited page. Access (Yes / No / Conditional) only with its own quote,
    otherwise Unknown. "Unknown" is never turned into "No".
  - who can use it and constraints only with a quote on the page; a request route only if the link is on a loaded page.
  - domains only from data/domains.csv (max 5 per facility), tagged "inferred".
Evidence goes to data/sources.csv with record_type "facility". "verified" only when the quote is on an official site.

Env: same as Phase 1 (GEMINI_API_KEY, GEMINI_API_KEY_2, GEMINI_MODEL, BATCH, MAX_MINUTES, GEMINI_PACE, RESEARCH_DIR,
CARRY_DIR, FAKE_GEMINI=1 for an offline test).
Writes data/facilities.csv, facility_tests.csv, facility_domains.csv, facility_research.csv, sources.csv and
reports/backfill2-latest.md.
"""
import datetime, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phase1_backfill as p1
from ids import new_ids, used_ids
import monthly_fetch as mf

ROOT, D, TODAY = p1.ROOT, p1.D, p1.TODAY
read, write, norm = p1.read, p1.write, p1.norm
VALS = p1.VALS

FAC_TYPES = ['lab', 'range', 'test site', 'makerspace', 'proving ground', 'other']
TEST_TYPES = ['environmental', 'electromagnetic and RF', 'ballistic and live fire', 'cyber', 'communications and network',
              'mobility and vehicle', 'flight and UAS', 'power and energy', 'structures and materials',
              'software and integration', 'human factors and user', 'CBRN', 'other']
FAC_WORDS = re.compile(r'laborator|\blab\b|range|proving.?ground|test(ing)?.?(site|center|facilit|bed|range)|testbed|'
                       r'makerspace|maker.?space|fab.?lab|prototyp|facilit|capabilit|equipment|wind.?tunnel|'
                       r'work.?with|industry|partner|services|use.?our|reserve|request|schedule', re.I)
COLS = {
    'facilities.csv': ['id', 'name', 'org_id', 'facility_type', 'location', 'website', 'description', 'source_id',
                       'researched', 'review_notes'],
    'facility_tests.csv': ['facility_id', 'test_type', 'who_can_use', 'access', 'request_label', 'request_url',
                           'constraints', 'source_id', 'researched'],
    'facility_domains.csv': ['facility_id', 'domain_id', 'source_id'],
    'facility_research.csv': ['org_id', 'facilities_found', 'researched'],
}
SRC_COLS = p1.SRC_COLS

PROMPT = """You are filling in WayPoint, a public map of the US Department of War (formerly DoD) innovation ecosystem.
Task: list the FACILITIES that this organization itself operates and that an innovator could use or ask about:
laboratories, ranges, test sites, proving grounds, makerspaces and similar. Use ONLY the saved pages below plus the record.
Never use memory for facts about this org. If the pages name no such facility, return {{"facilities": []}}. Do not invent any.

ORGANIZATION: {name}
RECORD: {record}

For each facility:
- name: the facility's name exactly as the page prints it. facility_type: one of {ftypes}.
- url + quote: one of the PAGE urls below and an exact sentence copied from that page (15-300 characters) that shows the
  facility exists and the org operates it. The quote or the page must contain the facility's name.
- location: city and state exactly as printed on a page, or "".
- description: at most 30 plain words from the pages, or "".
- domains: up to 5 technology domain ids from this list only:
{domains}
- tests: what can be tested or built there. For each test: test_type (one of {ttypes}), url + quote (exact sentence on that
  page showing it is offered), who_can_use (list from {eligible}, "who_quote" = exact sentence on the same page, or []),
  access ("Yes", "No", "Conditional" or "Unknown": can an outside innovator use it; "access_quote" = exact sentence; "access_note"
  = at most 15 words explaining a Conditional), request_label + request_url (the page or portal used to ask for time, a URL printed on
  one of the pages), constraints (at most 25 words, e.g. "government sponsor required", with "constraints_quote" = exact sentence).
  Any value without its quote on the page is treated as Unknown. Missing is Unknown, never No.

JSON only:
{{"facilities": [{{"name": "", "facility_type": "", "url": "", "quote": "", "location": "", "description": "", "domains": [],
"tests": [{{"test_type": "", "url": "", "quote": "", "who_can_use": [], "who_quote": "", "access": "", "access_quote": "",
"access_note": "", "request_label": "", "request_url": "", "constraints": "", "constraints_quote": ""}}]}}]}}

SAVED PAGES:
{pages}"""


def gather(o):
    """Same-site pages that look like facility / test / capability pages, plus one web search."""
    site = (o.get('website') or '').strip()
    site = site if site.lower().startswith('http') else ''
    pages, seen = p1.saved_pages(o['id']), set()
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
    cands = [(u, t) for u, t in links if own and mf.base_domain(mf.host(u)) == own and FAC_WORDS.search(u + ' ' + t)]
    for u, _ in cands[:6]: add(u)
    q = '"%s" laboratory OR range OR "test facility" OR makerspace OR "proving ground"' % o['name']
    for r in mf.search(q, 6):
        if mf.OFFICIAL.search(mf.host(r['url'])) or (own and mf.base_domain(mf.host(r['url'])) == own):
            add(r['url']); break
    return pages, [u for u, _ in links]


def fake_answer(prompt):
    """Offline test: builds one facility from the first saved page so the checks can be exercised without a key."""
    m = re.search(r'PAGE (\S+).*?\n(.{60,400}?)\n', prompt.split('SAVED PAGES:')[-1], re.S)
    url, quote = (m.group(1), m.group(2)[:120]) if m else ('', '')
    name = ' '.join(quote.split()[:3])
    t = {'test_type': 'cyber', 'url': url, 'quote': quote, 'who_can_use': ['small business', 'aliens'], 'who_quote': quote,
         'access': 'Conditional', 'access_quote': quote, 'access_note': 'needs a sponsor', 'request_label': 'Request time',
         'request_url': url, 'constraints': 'test only', 'constraints_quote': 'this sentence is not on the page'}
    return {'facilities': [
        {'name': name, 'facility_type': 'lab', 'url': url, 'quote': quote, 'location': 'Nowhere, XX', 'description': 'A test lab.',
         'domains': ['dom-comms', 'dom-made-up'], 'tests': [t, dict(t, test_type='made up')]},
        {'name': 'Invented Range', 'facility_type': 'range', 'url': url, 'quote': quote, 'tests': []}]}


def make_checker(pages, links, site):
    by = {}
    for p in pages:
        for k in (p.get('url'), p.get('final_url'), p.get('archive_url')):
            if k: by[k.rstrip('/').lower()] = p
    own = mf.base_domain(mf.host(site)) if site else ''
    linked = {u.rstrip('/').lower() for u in links} | set(by)

    def proof(url, quote, name=''):
        p = by.get((url or '').rstrip('/').lower())
        q = norm(quote)
        if not p or len(q) < 15 or q not in norm(p.get('text')): return None
        if name and norm(name) not in norm(p.get('text')): return None
        h = mf.host(p.get('final_url') or p['url'])
        official = bool(mf.OFFICIAL.search(h) or (own and mf.base_domain(h) == own)) and p.get('via') != 'archive.org'
        return p['url'], ' '.join(str(quote).split())[:300], official

    def on_page(u):
        u = (u or '').strip()
        return u if u.lower().startswith('http') and (u.rstrip('/').lower() in linked or any(u in p.get('text', '') for p in pages)) else ''
    return proof, on_page, by


def clip(s, n):
    return ' '.join(str(s or '').split()[:n])


def main():
    if not p1.KEYS and not p1.FAKE: sys.exit('GEMINI_API_KEY is not set.')
    orgs = {o['id']: o for o in read(D('orgs.csv'))}
    domains = {d['id']: d for d in read(D('domains.csv'))}
    rows = {f: read(D(f)) for f in COLS}
    srcs = read(D('sources.csv'))
    carry = os.environ.get('CARRY_DIR', '')
    if carry:  # keep yesterday's unmerged results
        keys = {'facilities.csv': lambda r: r['id'], 'facility_tests.csv': lambda r: (r['facility_id'], r['test_type']),
                'facility_domains.csv': lambda r: (r['facility_id'], r['domain_id']), 'facility_research.csv': lambda r: r['org_id']}
        for f, k in keys.items(): rows[f] = p1.merge_rows(rows[f], read(os.path.join(carry, f)), k)
        srcs = p1.merge_rows(srcs, read(os.path.join(carry, 'sources.csv')), lambda r: r['id'])
    done = {r['org_id'] for r in rows['facility_research.csv']}
    caps = {r['org_id']: r for r in read(D('capabilities.csv'))}
    audit = [q['id'] for q in read(os.path.join(ROOT, 'reports', 'audit-queue.csv')) if q['id'] in orgs]
    audit += [i for i in orgs if i not in audit]
    own_words = re.compile(r'laborator|\blab\b|range|proving.?ground|test.?(site|center|facilit|bed)|makerspace|maker.?space|facilit', re.I)
    def rank(i):
        o = orgs[i]
        if caps.get(i, {}).get('testing') in ('Yes', 'Conditional'): return 0
        return 1 if own_words.search(o.get('name', '') + ' ' + o.get('description', '')) else 2
    queue = sorted(audit, key=lambda i: (rank(i), audit.index(i)))
    todo = [i for i in queue if i not in done][:p1.BATCH]
    seen = used_ids() | {s['id'] for s in srcs}
    dom_list = '\n'.join('   %s: %s' % (d['id'], d['domain']) for d in domains.values())
    stats = {'orgs': 0, 'no_pages': 0, 'answered': 0, 'facilities': 0, 'tests': 0, 'kept': 0, 'dropped': 0, 'verified': 0}
    notes = []

    def source(fid, field, url, quote, official, stype='official-site', state=None, conf='medium'):
        sid = new_ids('source', 1, seen)[0]
        st = state or ('verified' if official else 'unverified')
        srcs.append({'id': sid, 'record_type': 'facility', 'record_id': fid, 'field': field, 'url': url, 'source_type': stype,
                     'source_title': '', 'published': '', 'checked': TODAY, 'state': st, 'confidence': conf,
                     'notes': ('Quote: ' + quote) if quote else ''})
        if st == 'verified': stats['verified'] += 1
        return sid

    def make_prompt(o, pages):
        record = {k: o.get(k, '') for k in ('name', 'acronym', 'org_type', 'branch_or_owner', 'parent_org', 'website', 'description')}
        return PROMPT.format(name=o['name'], record=json.dumps(record), domains=dom_list, ftypes=FAC_TYPES, ttypes=TEST_TYPES,
                             eligible=p1.ELIGIBLE, pages=p1.pages_block(pages) or '(no pages could be downloaded; return no facilities)')

    p1.gather, p1.fake_answer, p1.ENGAGE_WORDS = gather, fake_answer, FAC_WORDS   # reuse the Phase 1 runner for page fetching
    results = p1.research_all(todo, orgs, make_prompt, notes)
    for oid in todo:
        if oid not in results: continue
        o = orgs[oid]; stats['orgs'] += 1
        pages, links, ans, err = results[oid]
        if err: notes.append('%s: %s' % (o['name'], err))
        if not pages: stats['no_pages'] += 1
        if not isinstance(ans, dict) or not isinstance(ans.get('facilities'), list):
            notes.append('%s: no usable answer from Gemini; will retry next run' % o['name']); continue
        stats['answered'] += 1
        proof, on_page, by = make_checker(pages, links, o.get('website', ''))
        known = {(f['org_id'], norm(f['name'])): f['id'] for f in rows['facilities.csv']}
        found = 0
        for f in ans['facilities']:
            if not isinstance(f, dict): continue
            name = clip(f.get('name'), 14)
            pr = proof(f.get('url'), f.get('quote'), name) if name and f.get('facility_type') in FAC_TYPES else None
            if not pr: stats['dropped'] += 1; continue
            page = by[pr[0].rstrip('/').lower()]
            page_text = norm(page.get('text'))
            fid = known.get((oid, norm(name))) or new_ids('facility', 1, seen)[0]
            loc = clip(f.get('location'), 8)
            desc = clip(f.get('description'), 30)
            sid = source(fid, 'facility.exists', pr[0], pr[1], pr[2]); stats['kept'] += 1
            rows['facilities.csv'] = [r for r in rows['facilities.csv'] if r['id'] != fid] + [{
                'id': fid, 'name': name, 'org_id': oid, 'facility_type': f['facility_type'],
                'location': loc if loc and norm(loc) in page_text else '', 'website': pr[0], 'description': desc,
                'source_id': sid, 'researched': TODAY,
                'review_notes': 'description summarized by Gemini from the cited page' if desc else ''}]
            picked = [d for d in (f.get('domains') or []) if d in domains][:5]
            rows['facility_domains.csv'] = [r for r in rows['facility_domains.csv'] if r['facility_id'] != fid]
            if picked:
                dsid = source(fid, 'facility.domains', pr[0], '', False, stype='ai-classification', state='inferred')
                rows['facility_domains.csv'] += [{'facility_id': fid, 'domain_id': d, 'source_id': dsid} for d in picked]
            rows['facility_tests.csv'] = [r for r in rows['facility_tests.csv'] if r['facility_id'] != fid]
            seen_tests = set()
            for t in (f.get('tests') or []):
                if not isinstance(t, dict) or t.get('test_type') not in TEST_TYPES or t['test_type'] in seen_tests: continue
                tp = proof(t.get('url'), t.get('quote'))
                if not tp: stats['dropped'] += 1; continue
                seen_tests.add(t['test_type'])
                tid = source(fid, 'facility_test.' + t['test_type'], tp[0], tp[1], tp[2]); stats['kept'] += 1
                row = {'facility_id': fid, 'test_type': t['test_type'], 'who_can_use': '', 'access': 'Unknown', 'request_label': '',
                       'request_url': '', 'constraints': '', 'source_id': tid, 'researched': TODAY}
                who = [v for v in (t.get('who_can_use') or []) if v in p1.ELIGIBLE]
                wp = proof(t.get('url'), t.get('who_quote')) if who else None
                if wp: row['who_can_use'] = ';'.join(who); source(fid, 'facility_test.%s.who_can_use' % t['test_type'], wp[0], wp[1], wp[2]); stats['kept'] += 1
                elif who: stats['dropped'] += 1
                ap = proof(t.get('url'), t.get('access_quote')) if t.get('access') in VALS and t.get('access') != 'Unknown' else None
                if ap:
                    row['access'] = t['access']; source(fid, 'facility_test.%s.access' % t['test_type'], ap[0], ap[1], ap[2]); stats['kept'] += 1
                    note = clip(t.get('access_note'), 15)
                    if note and t['access'] == 'Conditional': row['constraints'] = note + '.'
                elif t.get('access') not in (None, '', 'Unknown'): stats['dropped'] += 1
                cp = proof(t.get('url'), t.get('constraints_quote')) if t.get('constraints') else None
                if cp:
                    c = clip(t['constraints'], 25).rstrip('.') + '.'
                    row['constraints'] = (row['constraints'] + ' ' + c).strip(); source(fid, 'facility_test.%s.constraints' % t['test_type'], cp[0], cp[1], cp[2]); stats['kept'] += 1
                elif t.get('constraints'): stats['dropped'] += 1
                ru = on_page(t.get('request_url'))
                if ru:
                    row['request_url'] = ru; row['request_label'] = clip(t.get('request_label'), 8) or 'Request page'
                    source(fid, 'facility_test.%s.request_url' % t['test_type'], ru, '', bool(mf.OFFICIAL.search(mf.host(ru)))); stats['kept'] += 1
                rows['facility_tests.csv'].append(row); stats['tests'] += 1
            found += 1; stats['facilities'] += 1
        rows['facility_research.csv'] = [r for r in rows['facility_research.csv'] if r['org_id'] != oid] + [
            {'org_id': oid, 'facilities_found': str(found), 'researched': TODAY}]
        print('%-60s pages=%d facilities=%d' % (o['name'][:60], len(pages), found))

    fids = {f['id'] for f in rows['facilities.csv'] if f['org_id'] in orgs}   # drop rows for orgs merged or removed since
    rows['facilities.csv'] = [r for r in rows['facilities.csv'] if r['id'] in fids]
    rows['facility_tests.csv'] = [r for r in rows['facility_tests.csv'] if r['facility_id'] in fids]
    rows['facility_domains.csv'] = [r for r in rows['facility_domains.csv'] if r['facility_id'] in fids]
    rows['facility_research.csv'] = [r for r in rows['facility_research.csv'] if r['org_id'] in orgs]
    for f, cols in COLS.items():
        write(D(f), cols, sorted(rows[f], key=lambda r: tuple(r.get(c, '') for c in cols[:2])))
    conn_ids = {c['id'] for c in read(D('connections.csv'))}
    srcs = [x for x in srcs if (x['record_type'] != 'org' or x['record_id'] in orgs) and (x['record_type'] != 'connection' or x['record_id'] in conn_ids)
            and (x['record_type'] != 'facility' or x['record_id'] in fids)]
    write(D('sources.csv'), SRC_COLS, srcs)
    left = len([i for i in queue if i not in {r['org_id'] for r in rows['facility_research.csv']}])
    L = ['# Phase 2 backfill · %s' % TODAY, '',
         "Gemini read each org's own pages for facilities it operates. Plain code kept an answer only if its quote is on the cited page, word for word.", '',
         '- Orgs this run: **%d** (%d with no page that would load)' % (stats['orgs'], stats['no_pages']),
         '- Facilities found: **%d**, with **%d** test capabilities' % (stats['facilities'], stats['tests']),
         '- Answers kept with proof on the page: **%d** (%d source rows on official sites, marked verified)' % (stats['kept'], stats['verified']),
         '- Answers dropped (quote missing or not on the page): **%d**' % stats['dropped'],
         '- Orgs still to check: **%d**%s' % (left, ' (backfill complete, it stops running now)' if left == 0 else ''), '']
    L += ['## Notes', ''] + ['- ' + n for n in notes] if notes else []
    os.makedirs(os.path.join(ROOT, 'reports'), exist_ok=True)
    # a pass that researched nothing (for example a rebuild after a merge conflict) must not overwrite the real run's report
    if stats['orgs'] or not os.path.exists(os.path.join(ROOT, 'reports', 'backfill2-latest.md')):
        open(os.path.join(ROOT, 'reports', 'backfill2-latest.md'), 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
