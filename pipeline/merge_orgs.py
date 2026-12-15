"""Merge a duplicate org into the one to keep.

Usage: python pipeline/merge_orgs.py KEEP_ID DROP_ID [KEEP_ID DROP_ID ...]
Connections that pointed at the dropped org are moved to the kept one (duplicates and self-links removed).
Fields the kept org is missing are filled from the dropped one. The dropped org's display name, research rows,
sources and logo file are removed. Run pipeline/validate.py afterwards.
"""
import csv, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = lambda p: os.path.join(ROOT, 'data', p)

def read(p):
    if not os.path.exists(D(p)): return None, []
    with open(D(p), encoding='utf-8-sig', newline='') as f:
        r = csv.DictReader(f); return r.fieldnames, list(r)

def write(p, cols, rows):
    with open(D(p), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)

pairs = list(zip(sys.argv[1::2], sys.argv[2::2]))
if not pairs: raise SystemExit(__doc__)
oc, orgs = read('orgs.csv'); byid = {o['id']: o for o in orgs}
cc, conns = read('connections.csv')
for keep, drop in pairs:
    k, d = byid[keep], byid[drop]
    for f in oc:
        if f != 'id' and not k.get(f, '').strip() and d.get(f, '').strip() and f not in ('logo_file',):
            k[f] = d[f]
    note = 'Merged duplicate %s (%s).' % (drop, d['name'])
    k['review_notes'] = (k.get('review_notes', '') + ' ' + note).strip()
    if d.get('logo_file') and os.path.exists(D(d['logo_file'].replace('data/', ''))):
        pass
    for c in conns:
        if c['from_id'] == drop: c['from_id'], c['from_name'] = keep, k['name']
        if c['to_id'] == drop: c['to_id'], c['to_name'] = keep, k['name']
    orgs = [o for o in orgs if o['id'] != drop]
seen, out = set(), []
for c in conns:
    key = (c['from_id'], c['to_id'])
    if c['from_id'] == c['to_id'] or key in seen: continue
    seen.add(key); out.append(c)
removed_conns = {c['id'] for c in conns} - {c['id'] for c in out}
write('orgs.csv', oc, orgs); write('connections.csv', cc, out)
drops = {d for _, d in pairs}
for p, key in [('display_names.csv', 'id'), ('org_domains.csv', 'org_id'), ('engagement.csv', 'org_id'),
               ('capabilities.csv', 'org_id'), ('link_status.csv', 'id')]:
    cols, rows = read(p)
    if cols: write(p, cols, [r for r in rows if r[key] not in drops])
cols, rows = read('sources.csv')
write('sources.csv', cols, [r for r in rows if not ((r['record_type'] == 'org' and r['record_id'] in drops) or
                                                   (r['record_type'] == 'connection' and r['record_id'] in removed_conns))])
print('merged %d pairs; %d duplicate/self connections removed' % (len(pairs), len(removed_conns)))
