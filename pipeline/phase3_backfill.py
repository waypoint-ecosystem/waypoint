"""Phase 3 backfill: funding. For each org, ONE Gemini pull returns everything about that org's funding:
the programs it runs, how money moves (mechanisms such as SBIR, OTA, BAA, prize), and the page where it lists its open calls.

Runs in GitHub Actions with Google Gemini (free tier, no Claude usage) until every org has been checked, then stops on its own.
It reuses the Phase 1 machinery (paced Gemini keys, page fetching, word-for-word quote check).

Open calls: WayPoint does NOT track individual calls (owner decision 2026-12-15). Each org gets at most one link to the page where
that org lists its open calls or solicitations, and only if that page is on a loaded page of the org and the quote proves it.

Plain code keeps:
  - a program only if its quote is on the cited page AND the page contains the program's name.
  - a mechanism only if its quote is on the cited page. Who can apply / stage / amount only with their own quote; otherwise blank.
  - the open-calls link only if the URL was on a loaded page and its quote is on that page. Missing is Unknown, never No.
Evidence goes to data/sources.csv (record_type program / mechanism / opportunity). "verified" only when the quote is on an official site.

Env: same as Phase 1 (GEMINI_API_KEY, GEMINI_API_KEY_2, GEMINI_MODEL, BATCH, MAX_MINUTES, GEMINI_PACE, RESEARCH_DIR, CARRY_DIR,
FAKE_GEMINI=1 for an offline test). Writes data/programs.csv, mechanisms.csv, opportunities.csv, funding_research.csv,
sources.csv and reports/backfill3-latest.md.
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phase1_backfill as p1
from ids import new_ids, used_ids
import monthly_fetch as mf

ROOT, D, TODAY = p1.ROOT, p1.D, p1.TODAY
read, write, norm = p1.read, p1.write, p1.norm

MECHS = ['SBIR', 'STTR', 'OTA / prototype agreement', 'BAA', 'grant', 'cooperative agreement', 'CRADA', 'prize or challenge',
         'contract', 'consortium membership', 'other']
STAGES = p1.STAGES
FUND_WORDS = re.compile(r'sbir|sttr|funding|fund|grant|award|baa|broad.?agency|ota\b|other.?transaction|prototype.?agreement|'
                        r'challenge|prize|solicit|open.?call|opportunit|apply|proposal|cooperative.?agreement|crada|contract|'
                        r'small.?business|how.?to.?work|work.?with|industry', re.I)
COLS = {
    'programs.csv': ['id', 'name', 'org_id', 'description', 'website', 'source_id', 'researched', 'review_notes'],
    'mechanisms.csv': ['id', 'org_id', 'program_id', 'mechanism_type', 'who_can_apply', 'stage', 'amount', 'apply_url', 'source_id', 'researched'],
    'opportunities.csv': ['id', 'org_id', 'label', 'url', 'source_id', 'researched'],
    'funding_research.csv': ['org_id', 'programs_found', 'researched'],
}
SRC_COLS = p1.SRC_COLS

PROMPT = """You are filling in WayPoint, a public map of the US Department of War (formerly DoD) innovation ecosystem.
Task: in ONE answer, report how an innovator can get FUNDING from this organization. Use ONLY the saved pages below plus the record.
Never use memory for facts about this org. If the pages say nothing, return empty lists and an empty open_calls. Do not invent any.

ORGANIZATION: {name}
RECORD: {record}

1. programs: named programs, funds or offices this organization itself runs that give money or contracts to outside innovators
   (examples: an SBIR program, a prototype fund, a challenge series). Each: name exactly as the page prints it; url + quote (an exact
   sentence copied from that page, 15-300 characters, showing the program exists); description (at most 30 plain words from the pages).
2. mechanisms: HOW money moves at this org. Each: mechanism_type (one of {mechs}); program (the program name it belongs to, or "");
   url + quote (exact sentence on that page showing the org uses it); who_can_apply (list from {eligible}) with who_quote (exact sentence);
   stage (list from {stages}) with stage_quote; amount (at most 12 words as printed, e.g. "up to $1.8 million") with amount_quote;
   apply_url (a URL printed on one of the pages where an applicant starts, or "").
3. open_calls: the ONE page where this organization lists its open calls, solicitations or "how to apply". NOT a single call. label (at most 8
   words), url (one of the PAGE urls below, or a URL printed on one), quote (exact sentence on a page that shows the page lists open calls/solicitations).
Any value without its quote on the page is treated as Unknown. Missing is Unknown, never No.

JSON only:
{{"programs": [{{"name": "", "url": "", "quote": "", "description": ""}}],
"mechanisms": [{{"mechanism_type": "", "program": "", "url": "", "quote": "", "who_can_apply": [], "who_quote": "", "stage": [],
"stage_quote": "", "amount": "", "amount_quote": "", "apply_url": ""}}],
"open_calls": {{"label": "", "url": "", "quote": ""}}}}

SAVED PAGES:
{pages}"""


def gather(o):
    """Same-site pages that look like funding / apply pages, plus one web search."""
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
    cands = [(u, t) for u, t in links if own and mf.base_domain(mf.host(u)) == own and FUND_WORDS.search(u + ' ' + t)]
    for u, _ in cands[:6]: add(u)
    q = '"%s" SBIR OR funding OR "open solicitations" OR "how to apply" OR challenge' % o['name']
    for r in mf.search(q, 6):
        if mf.OFFICIAL.search(mf.host(r['url'])) or (own and mf.base_domain(mf.host(r['url'])) == own):
            add(r['url']); break
    return pages, [u for u, _ in links]


def fake_answer(prompt):
    m = re.search(r'PAGE (\S+).*?\n(.{60,400}?)\n', prompt.split('SAVED PAGES:')[-1], re.S)
    url, quote = (m.group(1), m.group(2)[:120]) if m else ('', '')
    name = ' '.join(quote.split()[:3])
    mech = {'mechanism_type': 'SBIR', 'program': name, 'url': url, 'quote': quote, 'who_can_apply': ['small business', 'aliens'], 'who_quote': quote,
            'stage': ['prototype'], 'stage_quote': 'this sentence is not on the page', 'amount': 'up to $1 million', 'amount_quote': quote, 'apply_url': url}
    return {'programs': [{'name': name, 'url': url, 'quote': quote, 'description': 'A test program.'},
                         {'name': 'Invented Fund', 'url': url, 'quote': quote, 'description': ''}],
            'mechanisms': [mech, dict(mech, mechanism_type='made up')],
            'open_calls': {'label': 'Open solicitations', 'url': url, 'quote': quote}}


def clip(s, n):
    return ' '.join(str(s or '').split()[:n])


def main():
    if not p1.KEYS and not p1.FAKE: sys.exit('GEMINI_API_KEY is not set.')
    import phase2_backfill as p2
    orgs = {o['id']: o for o in read(D('orgs.csv'))}
    rows = {f: read(D(f)) for f in COLS}
    srcs = read(D('sources.csv'))
    carry = os.environ.get('CARRY_DIR', '')
    if carry:
        keys = {'programs.csv': lambda r: r['id'], 'mechanisms.csv': lambda r: r['id'], 'opportunities.csv': lambda r: r['id'],
                'funding_research.csv': lambda r: r['org_id']}
        for f, k in keys.items(): rows[f] = p1.merge_rows(rows[f], read(os.path.join(carry, f)), k)
        srcs = p1.merge_rows(srcs, read(os.path.join(carry, 'sources.csv')), lambda r: r['id'])
    done = {r['org_id'] for r in rows['funding_research.csv']}
    caps = {r['org_id']: r for r in read(D('capabilities.csv'))}
    audit = [q['id'] for q in read(os.path.join(ROOT, 'reports', 'audit-queue.csv')) if q['id'] in orgs]
    audit += [i for i in orgs if i not in audit]
    words = re.compile(r'sbir|sttr|fund|grant|challenge|prize|solicit|accelerat|venture|consortium|innovation (hub|center)|baa|ota\b', re.I)
    def rank(i):
        o = orgs[i]
        if caps.get(i, {}).get('funding') in ('Yes', 'Conditional'): return 0
        return 1 if words.search(o.get('name', '') + ' ' + o.get('description', '')) else 2
    queue = sorted(audit, key=lambda i: (rank(i), audit.index(i)))
    todo = [i for i in queue if i not in done][:p1.BATCH]
    seen = used_ids() | {s['id'] for s in srcs}
    stats = {'orgs': 0, 'no_pages': 0, 'answered': 0, 'programs': 0, 'mechs': 0, 'calls': 0, 'kept': 0, 'dropped': 0, 'verified': 0}
    notes = []

    def source(rtype, rid, field, url, quote, official, stype='official-site'):
        sid = new_ids('source', 1, seen)[0]
        st = 'verified' if official else 'unverified'
        srcs.append({'id': sid, 'record_type': rtype, 'record_id': rid, 'field': field, 'url': url, 'source_type': stype, 'source_title': '',
                     'published': '', 'checked': TODAY, 'state': st, 'confidence': 'medium', 'notes': ('Quote: ' + quote) if quote else ''})
        if st == 'verified': stats['verified'] += 1
        return sid

    def make_prompt(o, pages):
        record = {k: o.get(k, '') for k in ('name', 'acronym', 'org_type', 'branch_or_owner', 'parent_org', 'website', 'description')}
        return PROMPT.format(name=o['name'], record=json.dumps(record), mechs=MECHS, eligible=p1.ELIGIBLE, stages=STAGES,
                             pages=p1.pages_block(pages) or '(no pages could be downloaded; return nothing)')

    p1.gather, p1.fake_answer, p1.ENGAGE_WORDS = gather, fake_answer, FUND_WORDS
    results = p1.research_all(todo, orgs, make_prompt, notes)
    for oid in todo:
        if oid not in results: continue
        o = orgs[oid]; stats['orgs'] += 1
        pages, links, ans, err = results[oid]
        if err: notes.append('%s: %s' % (o['name'], err))
        if not pages: stats['no_pages'] += 1
        if not isinstance(ans, dict):
            notes.append('%s: no usable answer from Gemini; will retry next run' % o['name']); continue
        stats['answered'] += 1
        proof, on_page, by = p2.make_checker(pages, links, o.get('website', ''))
        # this org is re-researched in one go: its old rows are replaced
        old_prog = {r['id'] for r in rows['programs.csv'] if r['org_id'] == oid}
        known = {norm(r['name']): r['id'] for r in rows['programs.csv'] if r['org_id'] == oid}
        for f in ('programs.csv', 'mechanisms.csv', 'opportunities.csv'): rows[f] = [r for r in rows[f] if r['org_id'] != oid]
        pid_by_name, found = {}, 0
        for p in (ans.get('programs') or []):
            if not isinstance(p, dict): continue
            name = clip(p.get('name'), 14)
            pr = proof(p.get('url'), p.get('quote'), name) if name else None
            if not pr or norm(name) in pid_by_name: stats['dropped'] += 1; continue
            pid = known.get(norm(name)) or new_ids('program', 1, seen)[0]
            desc = clip(p.get('description'), 30)
            sid = source('program', pid, 'program.exists', pr[0], pr[1], pr[2]); stats['kept'] += 1
            rows['programs.csv'].append({'id': pid, 'name': name, 'org_id': oid, 'description': desc, 'website': pr[0], 'source_id': sid, 'researched': TODAY,
                                         'review_notes': 'description summarized by Gemini from the cited page' if desc else ''})
            pid_by_name[norm(name)] = pid; found += 1; stats['programs'] += 1
        seen_m = set()
        for m in (ans.get('mechanisms') or []):
            if not isinstance(m, dict) or m.get('mechanism_type') not in MECHS: continue
            mp = proof(m.get('url'), m.get('quote'))
            if not mp: stats['dropped'] += 1; continue
            pid = pid_by_name.get(norm(clip(m.get('program'), 14)), '')
            if (pid, m['mechanism_type']) in seen_m: continue
            seen_m.add((pid, m['mechanism_type']))
            mid = new_ids('mechanism', 1, seen)[0]
            row = {'id': mid, 'org_id': oid, 'program_id': pid, 'mechanism_type': m['mechanism_type'], 'who_can_apply': '', 'stage': '', 'amount': '',
                   'apply_url': '', 'source_id': source('mechanism', mid, 'mechanism.exists', mp[0], mp[1], mp[2]), 'researched': TODAY}
            stats['kept'] += 1
            who = [v for v in (m.get('who_can_apply') or []) if v in p1.ELIGIBLE]
            wp = proof(m.get('url'), m.get('who_quote')) if who else None
            if wp: row['who_can_apply'] = ';'.join(who); source('mechanism', mid, 'mechanism.who_can_apply', wp[0], wp[1], wp[2]); stats['kept'] += 1
            elif who: stats['dropped'] += 1
            st = [v for v in (m.get('stage') or []) if v in STAGES]
            sp = proof(m.get('url'), m.get('stage_quote')) if st else None
            if sp: row['stage'] = ';'.join(st); source('mechanism', mid, 'mechanism.stage', sp[0], sp[1], sp[2]); stats['kept'] += 1
            elif st: stats['dropped'] += 1
            am = clip(m.get('amount'), 12)
            ap = proof(m.get('url'), m.get('amount_quote')) if am else None
            if ap: row['amount'] = am; source('mechanism', mid, 'mechanism.amount', ap[0], ap[1], ap[2]); stats['kept'] += 1
            elif am: stats['dropped'] += 1
            au = on_page(m.get('apply_url'))
            if au: row['apply_url'] = au; source('mechanism', mid, 'mechanism.apply_url', au, '', bool(mf.OFFICIAL.search(mf.host(au)))); stats['kept'] += 1
            rows['mechanisms.csv'].append(row); stats['mechs'] += 1
        oc = ans.get('open_calls')
        if isinstance(oc, dict) and oc.get('url'):
            ou = on_page(oc.get('url')); op = proof(oc.get('url'), oc.get('quote'))
            if ou and op:
                oid_ = new_ids('opportunity', 1, seen)[0]
                rows['opportunities.csv'].append({'id': oid_, 'org_id': oid, 'label': clip(oc.get('label'), 8) or 'Open calls', 'url': ou,
                                                  'source_id': source('opportunity', oid_, 'opportunity.page', op[0], op[1], op[2]), 'researched': TODAY})
                stats['calls'] += 1; stats['kept'] += 1
            else: stats['dropped'] += 1
        rows['funding_research.csv'] = [r for r in rows['funding_research.csv'] if r['org_id'] != oid] + [{'org_id': oid, 'programs_found': str(found), 'researched': TODAY}]
        print('%-60s pages=%d programs=%d' % (o['name'][:60], len(pages), found))

    pids = {r['id'] for r in rows['programs.csv'] if r['org_id'] in orgs}
    mids = {r['id'] for r in rows['mechanisms.csv'] if r['org_id'] in orgs}
    oids = {r['id'] for r in rows['opportunities.csv'] if r['org_id'] in orgs}
    rows['programs.csv'] = [r for r in rows['programs.csv'] if r['id'] in pids]
    rows['mechanisms.csv'] = [r for r in rows['mechanisms.csv'] if r['id'] in mids]
    rows['opportunities.csv'] = [r for r in rows['opportunities.csv'] if r['id'] in oids]
    rows['funding_research.csv'] = [r for r in rows['funding_research.csv'] if r['org_id'] in orgs]
    for f, cols in COLS.items(): write(D(f), cols, sorted(rows[f], key=lambda r: tuple(r.get(c, '') for c in cols[:2])))
    conn_ids = {c['id'] for c in read(D('connections.csv'))}
    fids = {f['id'] for f in read(D('facilities.csv'))}
    live = {'program': pids, 'mechanism': mids, 'opportunity': oids}
    srcs = [x for x in srcs if (x['record_type'] != 'org' or x['record_id'] in orgs) and (x['record_type'] != 'connection' or x['record_id'] in conn_ids)
            and (x['record_type'] != 'facility' or x['record_id'] in fids) and (x['record_type'] not in live or x['record_id'] in live[x['record_type']])]
    write(D('sources.csv'), SRC_COLS, srcs)
    left = len([i for i in queue if i not in {r['org_id'] for r in rows['funding_research.csv']}])
    L = ['# Phase 3 backfill · %s' % TODAY, '',
         "Gemini read each org's own pages once for programs, funding mechanisms and the page listing its open calls. Plain code kept an answer only if its quote is on the cited page, word for word.", '',
         '- Orgs this run: **%d** (%d with no page that would load)' % (stats['orgs'], stats['no_pages']),
         '- Programs: **%d** · mechanisms: **%d** · open-calls pages: **%d**' % (stats['programs'], stats['mechs'], stats['calls']),
         '- Answers kept with proof on the page: **%d** (%d source rows on official sites, marked verified)' % (stats['kept'], stats['verified']),
         '- Answers dropped (quote missing or not on the page): **%d**' % stats['dropped'],
         '- Orgs still to check: **%d**%s' % (left, ' (backfill complete, it stops running now)' if left == 0 else ''), '']
    if notes: L += ['## Notes', ''] + ['- ' + n for n in notes]
    os.makedirs(os.path.join(ROOT, 'reports'), exist_ok=True)
    # a pass that researched nothing (for example a rebuild after a merge conflict) must not overwrite the real run's report
    if stats['orgs'] or not os.path.exists(os.path.join(ROOT, 'reports', 'backfill3-latest.md')):
        open(os.path.join(ROOT, 'reports', 'backfill3-latest.md'), 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
