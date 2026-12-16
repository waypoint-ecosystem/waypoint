"""Phase 4 backfill: transition. For each org, ONE Gemini pull returns the routes it offers for taking work past the current stage
(for example prototype -> demonstration, or demonstration -> fielding as a program of record). A route here is "who takes it past prototype".

Runs in GitHub Actions with Google Gemini (free tier, no Claude usage) until every org is checked, then stops on its own.
Reuses the Phase 1 machinery (paced keys, page fetching, word-for-word quote check).

Plain code keeps a pathway only if its quote is on the cited page AND the page contains the pathway's name. A from/to stage is kept only
with its own quote; otherwise it stays blank (Unknown). Missing is Unknown, never No.
Writes data/pathways.csv, transition_research.csv, sources.csv (record_type pathway) and reports/backfill4-latest.md.
Env: same as Phase 1 (FAKE_GEMINI=1 for an offline test).
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phase1_backfill as p1
from ids import new_ids, used_ids
import monthly_fetch as mf

ROOT, D, TODAY = p1.ROOT, p1.D, p1.TODAY
read, write, norm = p1.read, p1.write, p1.norm
STAGES = p1.STAGES
TRANS_WORDS = re.compile(r'transition|program of record|fielding|field(ed)?\b|acquisition|production|scale|rapid|middle tier|follow.?on|'
                         r'sole.?source|phase iii|operational|deploy|adopt|handoff|hand.?off|commercial|partner|pathway', re.I)
COLS = {'pathways.csv': ['id', 'name', 'org_id', 'from_stage', 'to_stage', 'description', 'url', 'source_id', 'researched', 'review_notes'],
        'transition_research.csv': ['org_id', 'pathways_found', 'researched']}
SRC_COLS = p1.SRC_COLS
PROMPT = """You are filling in WayPoint, a public map of the US Department of War (formerly DoD) innovation ecosystem.
Task: in ONE answer, list the ROUTES this organization offers for taking an innovator's work PAST its current stage, so it can move toward
Soldiers' hands (for example a follow-on production award, a rapid fielding route, a program-of-record handoff, a Phase III, a demonstration slot
that leads to adoption). Use ONLY the saved pages below plus the record. Never use memory for facts about this org. If the pages describe no
such route, return an empty list. Do not invent any.

ORGANIZATION: {name}
RECORD: {record}

Each pathway: name (as the page prints it, or a short plain label that is words from the page); url (one of the PAGE urls) + quote (an exact
sentence copied from that page, 15-300 characters, showing the route exists); description (at most 30 plain words from the pages);
from_stage and to_stage (each one of {stages}, or "") with stage_quote (exact sentence on the page showing the move from one stage to the next).
JSON only: {{"pathways": [{{"name": "", "url": "", "quote": "", "description": "", "from_stage": "", "to_stage": "", "stage_quote": ""}}]}}

SAVED PAGES:
{pages}"""


def gather(o):
    site = (o.get('website') or '').strip()
    site = site if site.lower().startswith('http') else ''
    pages, seen = p1.saved_pages(o['id']), set()
    for p in pages: seen.add(p['url'].rstrip('/').lower())
    def add(url):
        k = url.rstrip('/').lower()
        if k in seen or len(pages) >= 12: return []
        seen.add(k); p, ls = mf.fetch_page(url)
        if p['via'] != 'failed': pages.append(p)
        return ls
    own = mf.base_domain(mf.host(site)) if site else ''
    links = add(site) if site else []
    for u, _ in [(u, t) for u, t in links if own and mf.base_domain(mf.host(u)) == own and TRANS_WORDS.search(u + ' ' + t)][:6]: add(u)
    for r in mf.search('"%s" transition OR "program of record" OR fielding OR "follow-on" OR "how to work with"' % o['name'], 6):
        if mf.OFFICIAL.search(mf.host(r['url'])) or (own and mf.base_domain(mf.host(r['url'])) == own): add(r['url']); break
    return pages, [u for u, _ in links]


def fake_answer(prompt):
    m = re.search(r'PAGE (\S+).*?\n(.{60,400}?)\n', prompt.split('SAVED PAGES:')[-1], re.S)
    url, quote = (m.group(1), m.group(2)[:120]) if m else ('', '')
    name = ' '.join(quote.split()[:3])
    return {'pathways': [{'name': name, 'url': url, 'quote': quote, 'description': 'A test route.', 'from_stage': 'prototype', 'to_stage': 'fielding', 'stage_quote': 'this sentence is not on the page'},
                         {'name': 'Invented Route', 'url': url, 'quote': quote, 'description': '', 'from_stage': 'prototype', 'to_stage': 'bogus', 'stage_quote': quote},
                         {'name': name + ' two', 'url': url, 'quote': quote, 'description': '', 'from_stage': 'demonstration', 'to_stage': 'fielding', 'stage_quote': quote}]}


def clip(s, n): return ' '.join(str(s or '').split()[:n])


def main():
    if not p1.KEYS and not p1.FAKE: sys.exit('GEMINI_API_KEY is not set.')
    import phase2_backfill as p2
    orgs = {o['id']: o for o in read(D('orgs.csv'))}
    rows = {f: read(D(f)) for f in COLS}
    srcs = read(D('sources.csv'))
    carry = os.environ.get('CARRY_DIR', '')
    if carry:
        rows['pathways.csv'] = p1.merge_rows(rows['pathways.csv'], read(os.path.join(carry, 'pathways.csv')), lambda r: r['id'])
        rows['transition_research.csv'] = p1.merge_rows(rows['transition_research.csv'], read(os.path.join(carry, 'transition_research.csv')), lambda r: r['org_id'])
        srcs = p1.merge_rows(srcs, read(os.path.join(carry, 'sources.csv')), lambda r: r['id'])
    done = {r['org_id'] for r in rows['transition_research.csv']}
    audit = [q['id'] for q in read(os.path.join(ROOT, 'reports', 'audit-queue.csv')) if q['id'] in orgs]
    audit += [i for i in orgs if i not in audit]
    # orgs that already have a transition-type connection, or whose name/description talks about transition, go first
    ttypes = {'transitions to', 'acquires', 'fields', 'sustains', 'feeds into'}
    hot = set()
    for c in read(D('connections.csv')):
        if c['relationship_type'] in ttypes: hot |= {c['from_id'], c['to_id']}
    def rank(i): return 0 if i in hot else 1 if TRANS_WORDS.search(orgs[i].get('name', '') + ' ' + orgs[i].get('description', '')) else 2
    queue = sorted(audit, key=lambda i: (rank(i), audit.index(i)))
    todo = [i for i in queue if i not in done][:p1.BATCH]
    seen = used_ids() | {s['id'] for s in srcs}
    stats = {'orgs': 0, 'no_pages': 0, 'answered': 0, 'paths': 0, 'kept': 0, 'dropped': 0, 'verified': 0}
    notes = []

    def source(rid, field, url, quote, official):
        sid = new_ids('source', 1, seen)[0]; st = 'verified' if official else 'unverified'
        srcs.append({'id': sid, 'record_type': 'pathway', 'record_id': rid, 'field': field, 'url': url, 'source_type': 'official-site', 'source_title': '',
                     'published': '', 'checked': TODAY, 'state': st, 'confidence': 'medium', 'notes': ('Quote: ' + quote) if quote else ''})
        if st == 'verified': stats['verified'] += 1
        return sid

    def make_prompt(o, pages):
        record = {k: o.get(k, '') for k in ('name', 'acronym', 'org_type', 'branch_or_owner', 'parent_org', 'website', 'description')}
        return PROMPT.format(name=o['name'], record=json.dumps(record), stages=STAGES, pages=p1.pages_block(pages) or '(no pages could be downloaded; return nothing)')

    p1.gather, p1.fake_answer, p1.ENGAGE_WORDS = gather, fake_answer, TRANS_WORDS
    results = p1.research_all(todo, orgs, make_prompt, notes)
    for oid in todo:
        if oid not in results: continue
        o = orgs[oid]; stats['orgs'] += 1
        pages, links, ans, err = results[oid]
        if err: notes.append('%s: %s' % (o['name'], err))
        if not pages: stats['no_pages'] += 1
        if not isinstance(ans, dict): notes.append('%s: no usable answer from Gemini; will retry next run' % o['name']); continue
        stats['answered'] += 1
        proof, on_page, by = p2.make_checker(pages, links, o.get('website', ''))
        known = {norm(r['name']): r['id'] for r in rows['pathways.csv'] if r['org_id'] == oid}
        rows['pathways.csv'] = [r for r in rows['pathways.csv'] if r['org_id'] != oid]
        names, found = set(), 0
        for p in (ans.get('pathways') or []):
            if not isinstance(p, dict): continue
            name = clip(p.get('name'), 14)
            pr = proof(p.get('url'), p.get('quote'), name) if name else None
            if not pr or norm(name) in names: stats['dropped'] += 1; continue
            names.add(norm(name))
            pid = known.get(norm(name)) or new_ids('pathway', 1, seen)[0]
            row = {'id': pid, 'name': name, 'org_id': oid, 'from_stage': '', 'to_stage': '', 'description': clip(p.get('description'), 30), 'url': pr[0],
                   'source_id': source(pid, 'pathway.exists', pr[0], pr[1], pr[2]), 'researched': TODAY,
                   'review_notes': 'description summarized by Gemini from the cited page' if p.get('description') else ''}
            stats['kept'] += 1
            fs, ts = p.get('from_stage'), p.get('to_stage')
            if fs in STAGES and ts in STAGES and fs != ts:
                sp = proof(p.get('url'), p.get('stage_quote'))
                if sp: row['from_stage'], row['to_stage'] = fs, ts; source(pid, 'pathway.stages', sp[0], sp[1], sp[2]); stats['kept'] += 1
                else: stats['dropped'] += 1
            elif fs or ts: stats['dropped'] += 1
            rows['pathways.csv'].append(row); found += 1; stats['paths'] += 1
        rows['transition_research.csv'] = [r for r in rows['transition_research.csv'] if r['org_id'] != oid] + [{'org_id': oid, 'pathways_found': str(found), 'researched': TODAY}]
        print('%-60s pages=%d pathways=%d' % (o['name'][:60], len(pages), found))

    pids = {r['id'] for r in rows['pathways.csv'] if r['org_id'] in orgs}
    rows['pathways.csv'] = [r for r in rows['pathways.csv'] if r['id'] in pids]
    rows['transition_research.csv'] = [r for r in rows['transition_research.csv'] if r['org_id'] in orgs]
    for f, cols in COLS.items(): write(D(f), cols, sorted(rows[f], key=lambda r: tuple(r.get(c, '') for c in cols[:2])))
    conn_ids = {c['id'] for c in read(D('connections.csv'))}; fids = {f['id'] for f in read(D('facilities.csv'))}
    prog = {r['id'] for r in read(D('programs.csv'))}; mech = {r['id'] for r in read(D('mechanisms.csv'))}; opp = {r['id'] for r in read(D('opportunities.csv'))}
    live = {'program': prog, 'mechanism': mech, 'opportunity': opp, 'pathway': pids}
    srcs = [x for x in srcs if (x['record_type'] != 'org' or x['record_id'] in orgs) and (x['record_type'] != 'connection' or x['record_id'] in conn_ids)
            and (x['record_type'] != 'facility' or x['record_id'] in fids) and (x['record_type'] not in live or x['record_id'] in live[x['record_type']])]
    write(D('sources.csv'), SRC_COLS, srcs)
    left = len([i for i in queue if i not in {r['org_id'] for r in rows['transition_research.csv']}])
    L = ['# Phase 4 backfill · %s' % TODAY, '',
         "Gemini read each org's own pages once for routes that take work past its current stage. Plain code kept an answer only if its quote is on the cited page, word for word.", '',
         '- Orgs this run: **%d** (%d with no page that would load)' % (stats['orgs'], stats['no_pages']), '- Pathways kept: **%d**' % stats['paths'],
         '- Answers kept with proof: **%d** (%d on official sites, marked verified) · dropped: **%d**' % (stats['kept'], stats['verified'], stats['dropped']),
         '- Orgs still to check: **%d**%s' % (left, ' (backfill complete, it stops running now)' if left == 0 else ''), '']
    if notes: L += ['## Notes', ''] + ['- ' + n for n in notes]
    # a pass that researched nothing (for example a rebuild after a merge conflict) must not overwrite the real run's report
    if stats['orgs'] or not os.path.exists(os.path.join(ROOT, 'reports', 'backfill4-latest.md')):
        open(os.path.join(ROOT, 'reports', 'backfill4-latest.md'), 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
