"""Checks the data before every build. Fails the build (exit 1) on errors.

Errors: duplicate IDs, links to records that don't exist, values outside the
allowed lists. Warnings are printed but don't fail the build.
"""
import csv, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = lambda p: os.path.join(ROOT, 'data', p)
read = lambda p: list(csv.DictReader(open(D(p), encoding='utf-8-sig'))) if os.path.exists(D(p)) else []

STATES = {'verified', 'unverified', 'stale', 'disputed', 'inferred', 'unknown'}
CONF = {'', 'high', 'medium', 'low'}
REL = {'reports to', 'partners with', 'oversees', 'runs', 'feeds into', 'funds', 'sponsors', 'administers', 'operates',
       'collaborates with', 'provides testing to', 'provides facilities to',
       'provides engineering support to', 'owns requirements for', 'technical authority for',
       'transitions to', 'acquires', 'fields', 'sustains', 'is a component of', 'is overseen by'}
ID_RE = re.compile(r'^[a-z]+-[A-Za-z0-9_-]{6,}$')

errors, warns = [], []
orgs, conns, srcs = read('orgs.csv'), read('connections.csv'), read('sources.csv')
facs = read('facilities.csv')
progs, mechs, opps = read('programs.csv'), read('mechanisms.csv'), read('opportunities.csv')
paths = read('pathways.csv')
records = {'org': {o['id'] for o in orgs}, 'connection': {c['id'] for c in conns}, 'facility': {f['id'] for f in facs},
           'program': {r['id'] for r in progs}, 'mechanism': {r['id'] for r in mechs}, 'opportunity': {r['id'] for r in opps}, 'pathway': {r['id'] for r in paths}, 'case': {r['id'] for r in read('cases.csv')}}

allids = {}
for fname, rows in [('orgs.csv', orgs), ('connections.csv', conns), ('sources.csv', srcs), ('facilities.csv', facs), ('programs.csv', progs), ('mechanisms.csv', mechs), ('opportunities.csv', opps), ('pathways.csv', paths)]:
    for r in rows:
        i = r.get('id', '')
        if not ID_RE.match(i): errors.append(f'{fname}: bad id {i!r}')
        if i in allids: errors.append(f'{fname}: id {i} also used in {allids[i]}')
        allids[i] = fname

for c in conns:
    for end in ('from_id', 'to_id'):
        if c[end] not in records['org']: errors.append(f'connections.csv {c["id"]}: {end} {c[end]} is not an org')
    if c['relationship_type'] not in REL: errors.append(f'connections.csv {c["id"]}: unknown type {c["relationship_type"]!r}')
    if c['from_id'] == c['to_id']: errors.append(f'connections.csv {c["id"]}: links an org to itself')

for s in srcs:
    if s['record_type'] not in records: warns.append(f'sources.csv {s["id"]}: record type {s["record_type"]} not checked yet')
    elif s['record_id'] not in records[s['record_type']]: errors.append(f'sources.csv {s["id"]}: {s["record_type"]} {s["record_id"]} does not exist')
    if s['state'] not in STATES: errors.append(f'sources.csv {s["id"]}: state {s["state"]!r} not in {sorted(STATES)}')
    if s['confidence'] not in CONF: errors.append(f'sources.csv {s["id"]}: confidence {s["confidence"]!r}')
    if not s['url'].startswith(('http://', 'https://')): errors.append(f'sources.csv {s["id"]}: url must be http(s)')
    if s['state'] == 'verified' and not s['checked']: errors.append(f'sources.csv {s["id"]}: verified with no checked date')

# Phase 1 files
YNCU = {'Yes', 'No', 'Conditional', 'Unknown'}
doms = {d['id'] for d in read('domains.csv')}
srcids = {x['id'] for x in srcs}
for r in read('org_domains.csv'):
    if r['org_id'] not in records['org']: errors.append(f'org_domains.csv: org {r["org_id"]} does not exist')
    if r['domain_id'] not in doms: errors.append(f'org_domains.csv: domain {r["domain_id"]} is not in domains.csv')
    if r['source_id'] and r['source_id'] not in srcids: errors.append(f'org_domains.csv: source {r["source_id"]} missing')
for fname, cols in [('engagement.csv', ['soldier_ideas', 'unsolicited', 'endorsement_required']),
                    ('capabilities.csv', ['research', 'engineering', 'prototyping', 'testing', 'funding', 'experimentation',
                                          'requirements', 'acquisition', 'integration', 'sustainment'])]:
    seen_org = set()
    for r in read(fname):
        if r['org_id'] not in records['org']: errors.append(f'{fname}: org {r["org_id"]} does not exist')
        if r['org_id'] in seen_org: errors.append(f'{fname}: org {r["org_id"]} listed twice')
        seen_org.add(r['org_id'])
        for c in cols:
            if r[c] not in YNCU: errors.append(f'{fname} {r["org_id"]}: {c} must be Yes/No/Conditional/Unknown, not {r[c]!r}')
        if r['source_id'] and r['source_id'] not in srcids: errors.append(f'{fname} {r["org_id"]}: source {r["source_id"]} missing')

# Phase 2 files
FAC_TYPES = {'lab', 'range', 'test site', 'makerspace', 'proving ground', 'other'}
TEST_TYPES = {'environmental', 'electromagnetic and RF', 'ballistic and live fire', 'cyber', 'communications and network',
              'mobility and vehicle', 'flight and UAS', 'power and energy', 'structures and materials',
              'software and integration', 'human factors and user', 'CBRN', 'other'}
ELIGIBLE = {'soldier', 'unit', 'dow civilian', 'small business', 'large business', 'university', 'nonprofit', 'individual', 'other government'}
WEB = re.compile(r'^https?://[^\s"<>]+$', re.I)
facts, fnames = {f['id'] for f in facs}, set()
for f in facs:
    if f['org_id'] not in records['org']: errors.append(f'facilities.csv {f["id"]}: org {f["org_id"]} does not exist')
    if f['facility_type'] not in FAC_TYPES: errors.append(f'facilities.csv {f["id"]}: facility_type {f["facility_type"]!r} not in {sorted(FAC_TYPES)}')
    if not f['name'].strip(): errors.append(f'facilities.csv {f["id"]}: name is empty')
    if f['website'] and not WEB.match(f['website']): errors.append(f'facilities.csv {f["id"]}: website is not a web link')
    if f['source_id'] and f['source_id'] not in srcids: errors.append(f'facilities.csv {f["id"]}: source {f["source_id"]} missing')
    k = (f['org_id'], f['name'].strip().lower())
    if k in fnames: errors.append(f'facilities.csv {f["id"]}: {f["name"]!r} listed twice for the same org')
    fnames.add(k)
seen_tests = set()
for t in read('facility_tests.csv'):
    tag = f'facility_tests.csv {t["facility_id"]}/{t["test_type"]}'
    if t['facility_id'] not in facts: errors.append(f'{tag}: facility does not exist')
    if t['test_type'] not in TEST_TYPES: errors.append(f'{tag}: test_type not in the allowed list')
    if (t['facility_id'], t['test_type']) in seen_tests: errors.append(f'{tag}: listed twice')
    seen_tests.add((t['facility_id'], t['test_type']))
    if t['access'] not in YNCU: errors.append(f'{tag}: access must be Yes/No/Conditional/Unknown, not {t["access"]!r}')
    for v in filter(None, t['who_can_use'].split(';')):
        if v not in ELIGIBLE: errors.append(f'{tag}: who_can_use value {v!r} not allowed')
    if t['request_url'] and not WEB.match(t['request_url']): errors.append(f'{tag}: request_url is not a web link')
    if t['source_id'] and t['source_id'] not in srcids: errors.append(f'{tag}: source {t["source_id"]} missing')
seen_fd = set()
for r in read('facility_domains.csv'):
    if r['facility_id'] not in facts: errors.append(f'facility_domains.csv: facility {r["facility_id"]} does not exist')
    if r['domain_id'] not in doms: errors.append(f'facility_domains.csv: domain {r["domain_id"]} is not in domains.csv')
    if r['source_id'] and r['source_id'] not in srcids: errors.append(f'facility_domains.csv: source {r["source_id"]} missing')
    seen_fd.add(r['facility_id'])
for f in seen_fd:
    if sum(1 for r in read('facility_domains.csv') if r['facility_id'] == f) > 5: errors.append(f'facility_domains.csv: facility {f} has more than 5 domains')
for r in read('facility_research.csv'):
    if r['org_id'] not in records['org']: errors.append(f'facility_research.csv: org {r["org_id"]} does not exist')

# Phase 3 files: programs, mechanisms, open-calls pages
MECHS = {'SBIR', 'STTR', 'OTA / prototype agreement', 'BAA', 'grant', 'cooperative agreement', 'CRADA', 'prize or challenge', 'contract', 'consortium membership', 'other'}
STAGES3 = {'concept', 'prototype', 'demonstration', 'technical testing', 'operational experimentation', 'integration', 'transition', 'fielding'}
pnames, pids3 = set(), {r['id']: r for r in progs}
for r in progs:
    tag = f'programs.csv {r["id"]}'
    if r['org_id'] not in records['org']: errors.append(f'{tag}: org {r["org_id"]} does not exist')
    if not r['name'].strip(): errors.append(f'{tag}: name is empty')
    if r['website'] and not WEB.match(r['website']): errors.append(f'{tag}: website is not a web link')
    if r['source_id'] and r['source_id'] not in srcids: errors.append(f'{tag}: source {r["source_id"]} missing')
    k = (r['org_id'], r['name'].strip().lower())
    if k in pnames: errors.append(f'{tag}: {r["name"]!r} listed twice for the same org')
    pnames.add(k)
seen_m = set()
for r in mechs:
    tag = f'mechanisms.csv {r["id"]}'
    if r['org_id'] not in records['org']: errors.append(f'{tag}: org {r["org_id"]} does not exist')
    if r['program_id'] and (r['program_id'] not in pids3 or pids3[r['program_id']]['org_id'] != r['org_id']): errors.append(f'{tag}: program {r["program_id"]} does not exist for this org')
    if r['mechanism_type'] not in MECHS: errors.append(f'{tag}: mechanism_type {r["mechanism_type"]!r} not allowed')
    if (r['org_id'], r['program_id'], r['mechanism_type']) in seen_m: errors.append(f'{tag}: listed twice')
    seen_m.add((r['org_id'], r['program_id'], r['mechanism_type']))
    for v in filter(None, r['who_can_apply'].split(';')):
        if v not in ELIGIBLE: errors.append(f'{tag}: who_can_apply value {v!r} not allowed')
    for v in filter(None, r['stage'].split(';')):
        if v not in STAGES3: errors.append(f'{tag}: stage value {v!r} not allowed')
    if r['apply_url'] and not WEB.match(r['apply_url']): errors.append(f'{tag}: apply_url is not a web link')
    if r['source_id'] and r['source_id'] not in srcids: errors.append(f'{tag}: source {r["source_id"]} missing')
opp_orgs = set()
for r in opps:
    tag = f'opportunities.csv {r["id"]}'
    if r['org_id'] not in records['org']: errors.append(f'{tag}: org {r["org_id"]} does not exist')
    if r['org_id'] in opp_orgs: errors.append(f'{tag}: more than one open-calls page for the org (one link per org)')
    opp_orgs.add(r['org_id'])
    if not WEB.match(r['url']): errors.append(f'{tag}: url is not a web link')
    if r['source_id'] and r['source_id'] not in srcids: errors.append(f'{tag}: source {r["source_id"]} missing')
seen_p = set()
for r in paths:
    tag = f'pathways.csv {r["id"]}'
    if r['org_id'] not in records['org']: errors.append(f'{tag}: org {r["org_id"]} does not exist')
    if not r['name'].strip(): errors.append(f'{tag}: name is empty')
    if (r['org_id'], r['name'].strip().lower()) in seen_p: errors.append(f'{tag}: {r["name"]!r} listed twice for the same org')
    seen_p.add((r['org_id'], r['name'].strip().lower()))
    for k in ('from_stage', 'to_stage'):
        if r[k] and r[k] not in STAGES3: errors.append(f'{tag}: {k} {r[k]!r} not allowed')
    if bool(r['from_stage']) != bool(r['to_stage']): errors.append(f'{tag}: from_stage and to_stage go together')
    if r['from_stage'] and r['from_stage'] == r['to_stage']: errors.append(f'{tag}: from_stage and to_stage are the same')
    if r['url'] and not WEB.match(r['url']): errors.append(f'{tag}: url is not a web link')
    if r['source_id'] and r['source_id'] not in srcids: errors.append(f'{tag}: source {r["source_id"]} missing')
for r in read('transition_research.csv'):
    if r['org_id'] not in records['org']: errors.append(f'transition_research.csv: org {r["org_id"]} does not exist')
for r in read('funding_research.csv'):
    if r['org_id'] not in records['org']: errors.append(f'funding_research.csv: org {r["org_id"]} does not exist')

# Phase 6: case studies and the anonymous "stuck" summary
CASE_STATUS = {'proposed', 'approved'}
CATEGORIES = {'Finding the right organization', 'Finding a person to contact', 'Understanding funding',
              'Finding a place to test', 'Getting from prototype to a program', 'Understanding who is eligible',
              'Getting approval to test, fly, connect or field it', 'Contracting and paperwork'}
CASE_KIND = {'journey', 'friction'}
CASE_STYPE = {'official', 'research', 'commentary'}
CASE_THEME = {'Finding the right organization or person', 'Funding and contracting', 'Testing access', 'Approval to test or field',
              'Eligibility and compliance', 'Transition to a program'}  # same list as pipeline/stuck_summary.py
for r in read('cases.csv'):
    tag = f'cases.csv {r["id"]}'
    if r['status'] not in CASE_STATUS: errors.append(f'{tag}: status {r["status"]!r} not allowed')
    for k in ('title', 'what_happened', 'quote', 'source_title'):
        if not r[k].strip(): errors.append(f'{tag}: {k} is empty')
    if r['kind'] not in CASE_KIND: errors.append(f'{tag}: kind {r["kind"]!r} not allowed')
    if r['source_type'] not in CASE_STYPE: errors.append(f'{tag}: source_type {r["source_type"]!r} not allowed')
    if r['kind'] == 'friction' and r['theme'] not in CASE_THEME: errors.append(f'{tag}: theme {r["theme"]!r} not allowed')
    if r['source_type'] == 'commentary' and not r['author_role'].strip(): errors.append(f'{tag}: commentary needs author_role (who is speaking)')
    if r['fix'] and not r['fix_url']: errors.append(f'{tag}: a fix needs fix_url')
    if r['fix_url'] and not WEB.match(r['fix_url']): errors.append(f'{tag}: fix_url is not a web link')
    if len(r['quote']) > 200: errors.append(f'{tag}: quote is over 200 characters')
    if not WEB.match(r['source_url']): errors.append(f'{tag}: source_url is not a web link')
    for v in filter(None, r['org_ids'].split(';')):
        if v not in records['org']: errors.append(f'{tag}: org {v} does not exist')
    for v in filter(None, r['stage'].split(';')):
        if v not in STAGES3: errors.append(f'{tag}: stage value {v!r} not allowed')
    if r['source_id'] not in srcids: errors.append(f'{tag}: source {r["source_id"]} missing')
sr = read('stuck_summary.csv')
for r in sr:
    tag = f'stuck_summary.csv {r["category"]!r}'
    if r['category'] not in CATEGORIES: errors.append(f'{tag}: category not allowed')
    try: n, tot = int(r['count']), int(r['responses_at_least'])
    except ValueError: errors.append(f'{tag}: count and responses_at_least must be whole numbers'); continue
    if n < 5: errors.append(f'{tag}: count {n} is under 5, which must never be published')
    if tot < 10 or tot % 10: errors.append(f'{tag}: responses_at_least must be a multiple of 10 and at least 10')

# Safety: no hidden code or script links anywhere in the published text
TAG = re.compile(r'</?[a-zA-Z!]|javascript:|vbscript:|data:text/html|\bon[a-z]+\s*=', re.I)
EMAIL = re.compile(r'^[^\s@<>"\'()]+@[^\s@<>"\'()]+\.[a-z]{2,}$', re.I)
for fname, rows in [('orgs.csv', orgs), ('connections.csv', conns), ('display_names.csv', read('display_names.csv')),
                    ('engagement.csv', read('engagement.csv')), ('domains.csv', read('domains.csv')),
                    ('facilities.csv', facs), ('facility_tests.csv', read('facility_tests.csv')),
                    ('programs.csv', progs), ('mechanisms.csv', mechs), ('opportunities.csv', opps), ('pathways.csv', paths), ('cases.csv', read('cases.csv')), ('stuck_summary.csv', read('stuck_summary.csv'))]:
    for r in rows:
        for k, v in r.items():
            if v and TAG.search(v): errors.append(f'{fname} {r.get("id") or r.get("org_id") or r.get("facility_id")}: {k} contains code or a script link')
            if k in ('description',) and v and len(v) > 2500: warns.append(f'{fname} {r.get("id")}: description is {len(v)} characters long')
for o in orgs:
    e = o.get('poc_email', '').strip()
    if e and not EMAIL.match(e): errors.append(f'orgs.csv {o["id"]}: poc_email {e!r} is not an email address')
for r in read('engagement.csv'):
    u = r.get('intake_url', '').strip()
    if u and not re.match(r'^https?://[^\s"<>]+$', u, re.I): errors.append(f'engagement.csv {r["org_id"]}: intake_url is not a web link')

GROUPS = {'Army', 'Navy / USMC', 'Air Force / Space Force', 'OSD / Joint', 'Industry & consortia', 'Academia', 'State & regional', 'Allies'}
for o in orgs:
    if o.get('branch_group') not in GROUPS: errors.append(f'orgs.csv {o["id"]}: branch_group {o.get("branch_group")!r} is not one of {sorted(GROUPS)}')

names = {}
for o in orgs:
    w = o.get('website', '').strip()
    if w and not w.lower().startswith(('http://', 'https://')): warns.append(f'orgs.csv {o["id"]}: website {w!r} is not a link')
for o in orgs:
    k = o['name'].strip().lower()
    if k in names: warns.append(f'orgs.csv: {o["id"]} and {names[k]} share the name {o["name"]!r}')
    names[k] = o['id']

for w in warns[:40]: print('warning:', w)
if len(warns) > 40: print(f'... {len(warns) - 40} more warnings')
for e in errors[:80]: print('ERROR:', e)
print(f'validate: {len(errors)} errors, {len(warns)} warnings')
sys.exit(1 if errors else 0)
