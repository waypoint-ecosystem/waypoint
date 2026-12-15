"""One-time Phase 1 enrichment: branch groups and relationship types. Safe to re-run: only fills blanks."""
import csv, sys
D = 'data/'
orgs = list(csv.DictReader(open(D + 'orgs.csv', encoding='utf-8-sig')))
conns = list(csv.DictReader(open(D + 'connections.csv', encoding='utf-8-sig')))
GROUP = {'Army': 'Army', 'Navy': 'Navy / USMC', 'Marine Corps': 'Navy / USMC', 'Air Force': 'Air Force / Space Force',
         'Space Force': 'Air Force / Space Force', 'Partner / non-DoW': 'Industry & consortia', 'NATO': 'Allies'}  # non-DoW orgs are then sorted by hand into Industry & consortia, Academia, State & regional, Allies
for o in orgs:
    if not o.get('branch_group'):
        o['branch_group'] = GROUP.get(o['branch_or_owner'], 'OSD / Joint')
by = {o['id']: o for o in orgs}
for c in conns:
    if c.get('relationship_type'):
        continue
    f, t = by[c['from_id']], by[c['to_id']]
    if f['parent_org'].strip().lower() == t['name'].strip().lower():
        c['relationship_type'], c['relationship_source'] = 'reports to', 'auto: Kumu parent field'
    else:
        c['relationship_type'], c['relationship_source'] = 'partners with', 'auto: default, needs review'
ofields = list(orgs[0].keys())
if 'branch_group' not in ofields: ofields.insert(ofields.index('branch_or_owner') + 1, 'branch_group')
for extra in ('link_status', 'link_checked'):
    if extra not in ofields: ofields.append(extra)
with open(D + 'orgs.csv', 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.DictWriter(fh, fieldnames=ofields); w.writeheader(); w.writerows(orgs)
cfields = list(conns[0].keys())
if 'relationship_source' not in cfields: cfields.insert(cfields.index('relationship_type') + 1, 'relationship_source')
with open(D + 'connections.csv', 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.DictWriter(fh, fieldnames=cfields, restval=''); w.writeheader(); w.writerows(conns)
from collections import Counter
print(Counter(o['branch_group'] for o in orgs)); print(Counter(c['relationship_type'] for c in conns))
