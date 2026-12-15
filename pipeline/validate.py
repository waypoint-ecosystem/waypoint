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
records = {'org': {o['id'] for o in orgs}, 'connection': {c['id'] for c in conns}}

allids = {}
for fname, rows in [('orgs.csv', orgs), ('connections.csv', conns), ('sources.csv', srcs)]:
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
