"""One-time: create data/sources.csv from what we already know.

Every claim that came from the 2023 Kumu map gets a source row saying so,
marked unverified. Connections Kumu never typed get 'inferred'. Nothing is
marked verified here: only the monthly review (with a real page) or the owner can do that.
Safe to re-run: existing rows are kept and only missing seed rows are added.
"""
import csv, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from ids import new_ids, used_ids

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = lambda *p: os.path.join(ROOT, 'data', *p)
COLS = ['id', 'record_type', 'record_id', 'field', 'url', 'source_type', 'source_title',
        'published', 'checked', 'state', 'confidence', 'notes']
KUMU = 'https://embed.kumu.io/7f88755d98bce85a79766bfb5f5a92c3'
ORG_FIELDS = ['name', 'website', 'description', 'parent_org', 'branch_or_owner', 'org_type',
              'location', 'year_established']

orgs = list(csv.DictReader(open(D('orgs.csv'), encoding='utf-8-sig')))
conns = list(csv.DictReader(open(D('connections.csv'), encoding='utf-8-sig')))
keep = []
have = set()
if os.path.exists(D('sources.csv')):
    keep = list(csv.DictReader(open(D('sources.csv'), encoding='utf-8-sig')))
have = {(r['record_type'], r['record_id'], r['field']) for r in keep if r['source_type'] == 'kumu-seed-2023'}

seen = used_ids()
rows = []
def add(rt, rid, field, state, notes, checked):
    if (rt, rid, field) in have:
        return
    rows.append({'id': new_ids('source', 1, seen)[0], 'record_type': rt, 'record_id': rid,
                 'field': field, 'url': KUMU, 'source_type': 'kumu-seed-2023',
                 'source_title': 'Innovation Ecosystem (Kumu, Zoic Labs)', 'published': '',
                 'checked': checked, 'state': state, 'confidence': 'low', 'notes': notes})

for o in sorted(orgs, key=lambda x: x['id']):
    for f in ORG_FIELDS:
        if o.get(f, '').strip():
            add('org', o['id'], f, 'unverified', '', o.get('kumu_last_edit', ''))
for c in sorted(conns, key=lambda x: x['id']):
    if c['relationship_source'].startswith('auto: default'):
        add('connection', c['id'], 'relationship_type', 'inferred',
            'Kumu linked these with no type; "partners with" is a placeholder', c.get('kumu_last_edit', ''))
    else:
        add('connection', c['id'], 'relationship_type', 'unverified',
            'From the Kumu parent field', c.get('kumu_last_edit', ''))

with open(D('sources.csv'), 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows(keep + rows)
print(f'sources.csv: {len(keep)} kept, {len(rows)} seed rows')
