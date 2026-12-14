"""Builds site/data/waypoint.json from data/*.csv. Run on every deploy."""
import csv, json, datetime, os, math
import networkx as nx
D, OUT = 'data/', 'site/data/'
os.makedirs(OUT, exist_ok=True)
orgs = list(csv.DictReader(open(D + 'orgs.csv', encoding='utf-8-sig')))
conns = list(csv.DictReader(open(D + 'connections.csv', encoding='utf-8-sig')))
today = datetime.date.today()
def freshness(o):
    if o.get('link_status') == 'dead': return 'stale'
    v = (o.get('verified_date') or '').strip()
    if not v: return 'unverified'
    try: age = (today - datetime.date.fromisoformat(v)).days
    except ValueError: return 'unverified'
    return 'verified' if age <= 90 else 'aging' if age <= 180 else 'stale'
G = nx.Graph()
for o in orgs: G.add_node(o['id'])
for c in conns: G.add_edge(c['from_id'], c['to_id'])
pos = nx.spring_layout(G, k=1.6 / math.sqrt(len(orgs)), iterations=300, seed=7)
xs = [p[0] for p in pos.values()]; ys = [p[1] for p in pos.values()]
def sc(v, lo, hi, span): return round((v - lo) / (hi - lo) * span, 1)
nodes = []
for o in orgs:
    x, y = pos[o['id']]
    label = o['acronym'].strip() if o['acronym'].strip() and len(o['name']) > 34 else o['name'].strip()
    nodes.append({k: v for k, v in {
        'id': o['id'], 'name': o['name'].strip(), 'label': label, 'acronym': o['acronym'].strip(),
        'group': o['branch_group'], 'owner': o['branch_or_owner'], 'type': o['org_type'] or 'Other',
        'parent': o['parent_org'], 'managing': o['managing_org'], 'year': o['year_established'],
        'location': o['location'], 'website': o['website'], 'description': o['description'],
        'logo': ('logos/' + os.path.basename(o['logo_file'])) if o['logo_file'] else '',
        'poc_name': o['poc_name'], 'poc_title': o['poc_title'], 'poc_email': o['poc_email'], 'poc_phone': o['poc_phone'],
        'verified_date': o['verified_date'], 'fresh': freshness(o), 'deg': G.degree(o['id']),
        'x': sc(x, min(xs), max(xs), 3200), 'y': sc(y, min(ys), max(ys), 2200)}.items() if v not in ('', None)})
edges = [{'id': c['id'], 'source': c['from_id'], 'target': c['to_id'], 'rel': c['relationship_type'] or 'connected to'} for c in conns]
meta = {'built': today.isoformat(), 'orgs': len(nodes), 'connections': len(edges),
        'last_pull': max([o.get('link_checked', '') for o in orgs] + ['']) or None}
json.dump({'meta': meta, 'nodes': nodes, 'edges': edges}, open(OUT + 'waypoint.json', 'w'), separators=(',', ':'))
print(meta, os.path.getsize(OUT + 'waypoint.json'))
