"""Builds site/data/waypoint.json from data/*.csv. Run on every deploy."""
import csv, json, datetime, os, math
import networkx as nx
D, OUT = 'data/', 'site/data/'
os.makedirs(OUT, exist_ok=True)
orgs = list(csv.DictReader(open(D + 'orgs.csv', encoding='utf-8-sig')))
conns = list(csv.DictReader(open(D + 'connections.csv', encoding='utf-8-sig')))
if os.path.exists(D + 'link_status.csv'):                       # weekly pull results live in their own file
    LS = {r['id']: r for r in csv.DictReader(open(D + 'link_status.csv', encoding='utf-8-sig'))}
    for o in orgs: o.update({k: v for k, v in LS.get(o['id'], {}).items() if k != 'id'})
today = datetime.date.today()
import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from poc_archive import aging_archive
def freshness(o):
    r = _freshness(o)
    return 'aging' if r == 'verified' and aging_archive(o, today) else r   # POC from an old archive copy is never shown as verified
def _freshness(o):
    if o.get('link_status') == 'dead': return 'stale'
    v = (o.get('verified_date') or '').strip()
    if not v: return 'unverified'
    try: age = (today - datetime.date.fromisoformat(v)).days
    except ValueError: return 'unverified'
    return 'verified' if age <= 90 else 'aging' if age <= 180 else 'stale'
G = nx.Graph()
for o in orgs: G.add_node(o['id'])
for c in conns: G.add_edge(c['from_id'], c['to_id'])
# Orgs with no connections are left out of the spring layout (it flings them to the far edges, which squeezes everyone
# else into a narrow column) and are placed in a row below the map instead.
iso_ids = {n for n in G if G.degree(n) == 0}
pos = nx.spring_layout(G.subgraph([n for n in G if n not in iso_ids]), k=1.6 / math.sqrt(len(orgs)), iterations=300, seed=7)
# --- spread the layout, then push nodes and their labels apart until nothing overlaps ---
import numpy as np
ids = [o['id'] for o in orgs]
deg = np.array([G.degree(i) for i in ids], dtype=float)
size = 14 + 46 * np.sqrt(np.where(deg == 0, deg.max(), deg) / max(deg.max(), 1))   # same formula as site/app.js; unconnected orgs are drawn at hub size so they are not overlooked
DISPLAY = {r['id']: r['display_name'].strip() for r in csv.DictReader(open(D + 'display_names.csv', encoding='utf-8-sig'))} if os.path.exists(D + 'display_names.csv') else {}
def label_of(o): return DISPLAY.get(o['id']) or o['name'].strip()
CHAR, WRAP, LINE = 7.4, 170.0, 18.0                             # px per character, label wrap width, line height
lens = np.array([len(label_of(o)) * CHAR for o in orgs])
lines = np.ceil(np.maximum(lens, 1) / WRAP)
w = np.maximum(size, np.minimum(lens, WRAP)) + 18               # box around node + label
h = size + 8 + lines * LINE + 10
core = [i for i in ids if i not in iso_ids]
Pc = np.array([pos[i] for i in core])
R = 3300.0                                                       # round map, like a globe: same scale in x and y
c = (Pc.max(0) + Pc.min(0)) / 2; Pc = (Pc - c) / np.sqrt(((Pc - c) ** 2).sum(1)).max() * R + R
P = np.zeros((len(ids), 2)); P[[ids.index(i) for i in core]] = Pc
for k, i in enumerate(sorted(iso_ids)): P[ids.index(i)] = [R + (k - (len(iso_ids) - 1) / 2) * 400, Pc[:, 1].max() + 350]
cy = P[:, 1] + (h - size) / 2                                   # label sits under the node: centre the box lower
B = np.stack([P[:, 0], cy], 1)
B += np.random.default_rng(3).normal(0, 2, B.shape)
for _ in range(12000):
    dx = B[:, None, 0] - B[None, :, 0]; dy = B[:, None, 1] - B[None, :, 1]
    ox = (w[:, None] + w[None, :]) / 2 - np.abs(dx); oy = (h[:, None] + h[None, :]) / 2 - np.abs(dy)
    np.fill_diagonal(ox, -1)
    hit = (ox > 0) & (oy > 0)
    if not hit.any(): break
    pushx = np.where(hit & (ox < oy), np.sign(dx + 1e-9) * ox / 2, 0).sum(1)
    pushy = np.where(hit & (oy <= ox), np.sign(dy + 1e-9) * oy / 2, 0).sum(1)
    B[:, 0] += np.clip(pushx, -80, 80) * 0.6 + 0.5 * np.sign(pushx); B[:, 1] += np.clip(pushy, -80, 80) * 0.6 + 0.5 * np.sign(pushy)
overlaps = int(hit.sum() // 2)
P = np.stack([B[:, 0], B[:, 1] - (h - size) / 2], 1)
pos = {i: P[k] for k, i in enumerate(ids)}
xs = [p[0] for p in pos.values()]; ys = [p[1] for p in pos.values()]
def sc(v, lo, hi, span): return round(float(v - lo), 1)
# Phase 1: domains, how to engage, capabilities (with the evidence behind each answer)
def rd(name):
    p = os.path.join('data', name)
    return list(csv.DictReader(open(p, encoding='utf-8-sig'))) if os.path.exists(p) else []
DOMAINS = rd('domains.csv')
SRC = {s['id']: s for s in rd('sources.csv')}
odom = {}
for r in rd('org_domains.csv'): odom.setdefault(r['org_id'], []).append(r['domain_id'])
ENG = {r['org_id']: r for r in rd('engagement.csv')}
CAP = {r['org_id']: r for r in rd('capabilities.csv')}
EVID = {}
for s_ in SRC.values():
    if s_['record_type'] == 'org' and s_['field'].startswith(('engagement.', 'capability.')) and s_['state'] in ('verified', 'unverified'):
        EVID.setdefault(s_['record_id'], {})[s_['field']] = {'url': s_['url'], 'checked': s_['checked'], 'state': s_['state'],
                                                             'quote': s_['notes'].replace('Quote: ', '', 1)[:300]}
CAPCOLS = ['research', 'engineering', 'prototyping', 'testing', 'funding', 'experimentation', 'requirements', 'acquisition', 'integration', 'sustainment']
def phase1(oid):
    out = {}
    if oid in odom: out['domains'] = odom[oid]
    e = ENG.get(oid)
    if e:
        out['eng'] = {k: e[k] for k in ('soldier_ideas', 'unsolicited', 'endorsement_required')}
        for k in ('eligible', 'stages'):
            if e[k]: out['eng'][k] = e[k].split(';')
        if e['intake_url']: out['eng']['intake'] = [e['intake_label'] or 'Official page', e['intake_url']]
        if e['notes']: out['eng']['notes'] = e['notes']
        out['eng']['researched'] = e['researched']
    c = CAP.get(oid)
    if c: out['caps'] = {k: c[k] for k in CAPCOLS}
    if oid in EVID: out['evidence'] = EVID[oid]
    return out

# Phase 2: facilities and test capabilities, for the Resources tab and the facilities layer
def webonly(u): return u if (u or '').strip().lower().startswith(('http://', 'https://')) else ''
FDOM = {}
for r in rd('facility_domains.csv'): FDOM.setdefault(r['facility_id'], []).append(r['domain_id'])
FTEST = {}
for r in rd('facility_tests.csv'):
    sr = SRC.get(r['source_id'], {})
    t = {'t': r['test_type'], 'acc': r['access'] or 'Unknown', 'state': sr.get('state', 'unverified'), 'checked': sr.get('checked', ''), 'src': webonly(sr.get('url'))}
    if r['who_can_use']: t['who'] = r['who_can_use'].split(';')
    if r['request_url'] and webonly(r['request_url']): t['req'] = [r['request_label'] or 'Official page', r['request_url']]
    if r['constraints']: t['cons'] = r['constraints']
    FTEST.setdefault(r['facility_id'], []).append(t)
OIDS = {o['id'] for o in orgs}
facilities = []
for f in rd('facilities.csv'):
    if f['org_id'] not in OIDS: continue
    sr = SRC.get(f['source_id'], {})
    facilities.append({k: v for k, v in {'id': f['id'], 'name': f['name'], 'org': f['org_id'], 'type': f['facility_type'], 'loc': f['location'],
        'web': webonly(f['website']), 'desc': f['description'], 'doms': FDOM.get(f['id']), 'tests': FTEST.get(f['id']),
        'state': sr.get('state', 'unverified'), 'checked': sr.get('checked', ''), 'src': webonly(sr.get('url'))}.items() if v not in ('', None, [])})
FCOUNT = {}
for f in facilities: FCOUNT[f['org']] = FCOUNT.get(f['org'], 0) + 1

# Phase 3: funding (programs, mechanisms, one open-calls page per org)
def fsrc(sid):
    x = SRC.get(sid, {}); return x.get('state', 'unverified'), x.get('checked', '')
FUND = {}
for r in rd('programs.csv'):
    if r['org_id'] not in OIDS: continue
    st, ck = fsrc(r['source_id'])
    FUND.setdefault(r['org_id'], {}).setdefault('progs', []).append({k: v for k, v in {'id': r['id'], 'name': r['name'], 'desc': r['description'], 'web': webonly(r['website']), 'state': st, 'checked': ck}.items() if v})
for r in rd('mechanisms.csv'):
    if r['org_id'] not in OIDS: continue
    st, ck = fsrc(r['source_id'])
    FUND.setdefault(r['org_id'], {}).setdefault('mechs', []).append({k: v for k, v in {'type': r['mechanism_type'], 'prog': r['program_id'], 'who': r['who_can_apply'].split(';') if r['who_can_apply'] else '', 'stage': r['stage'].split(';') if r['stage'] else '', 'amount': r['amount'], 'apply': webonly(r['apply_url']), 'state': st, 'checked': ck}.items() if v})
for r in rd('opportunities.csv'):
    if r['org_id'] not in OIDS or not webonly(r['url']): continue
    st, ck = fsrc(r['source_id'])
    FUND.setdefault(r['org_id'], {})['calls'] = {'label': r['label'], 'url': r['url'], 'state': st, 'checked': ck}

# Phase 4: transition pathways, and the hand-off links already on the map
PATHS = []
for r in rd('pathways.csv'):
    if r['org_id'] not in OIDS: continue
    st, ck = fsrc(r['source_id'])
    PATHS.append({k: v for k, v in {'id': r['id'], 'name': r['name'], 'org': r['org_id'], 'from': r['from_stage'], 'to': r['to_stage'], 'desc': r['description'],
                                    'web': webonly(r['url']), 'state': st, 'checked': ck}.items() if v})
TTYPES = {'transitions to', 'acquires', 'fields', 'sustains', 'feeds into'}
HANDOFFS = [{'id': c['id'], 'from': c['from_id'], 'to': c['to_id'], 'type': c['relationship_type']} for c in rd('connections.csv')
            if c['relationship_type'] in TTYPES and c['from_id'] in OIDS and c['to_id'] in OIDS]
PCOUNT = {}
for p_ in PATHS: PCOUNT[p_['org']] = PCOUNT.get(p_['org'], 0) + 1

nodes = []
for o in orgs:
    x, y = pos[o['id']]
    label = label_of(o)
    nodes.append({k: v for k, v in {
        'id': o['id'], 'name': o['name'].strip(), 'label': label, 'acronym': o['acronym'].strip(),
        'group': o['branch_group'], 'owner': o['branch_or_owner'], 'type': o['org_type'] or 'Other',
        'parent': o['parent_org'], 'managing': o['managing_org'], 'year': o['year_established'],
        'location': o['location'], 'website': o['website'] if o['website'].strip().lower().startswith(('http://', 'https://')) else '', 'description': o['description'],
        'logo': ('logos/' + os.path.basename(o['logo_file'])) if o['logo_file'] else '',
        'poc_name': o['poc_name'], 'poc_title': o['poc_title'], 'poc_email': o['poc_email'], 'poc_phone': o['poc_phone'],
        'verified_date': o['verified_date'], 'fresh': freshness(o), 'deg': G.degree(o['id']), 'fac': FCOUNT.get(o['id'], 0), 'fund': 1 if o['id'] in FUND else 0,
        'x': sc(x, min(xs), max(xs), 0), 'y': sc(y, min(ys), max(ys), 0), **phase1(o['id'])}.items() if v not in ('', None)})
edges = [{'id': c['id'], 'source': c['from_id'], 'target': c['to_id'], 'rel': c['relationship_type'] or 'connected to'} for c in conns]
print('label overlaps left:', overlaps)
meta = {'built': today.isoformat(), 'orgs': len(nodes), 'connections': len(edges),
        'last_pull': max([o.get('link_checked', '') for o in orgs] + ['']) or None}
meta['researched'] = len(ENG)
meta['facilities'] = len(facilities)
meta['funding'] = len(FUND)
# Phase 6: approved case studies, and the privacy-thresholded "stuck" summary
CASES = []
for r in rd('cases.csv'):
    if r['status'] != 'approved': continue
    st, ck = fsrc(r['source_id'])
    CASES.append({k: v for k, v in {'id': r['id'], 'title': r['title'], 'stage': [x for x in r['stage'].split(';') if x], 'orgs': [x for x in r['org_ids'].split(';') if x in OIDS],
                                    'what': r['what_happened'], 'lesson': r['lesson'], 'quote': r['quote'], 'src': r['source_title'], 'web': webonly(r['source_url']),
                                    'published': r['published'], 'kind': r['kind'], 'theme': r['theme'], 'stype': r['source_type'], 'role': r['author_role'], 'fix': r['fix'], 'fixweb': webonly(r['fix_url']), 'state': st, 'checked': ck}.items() if v})
STUCK = {'items': [{'cat': r['category'], 'n': int(r['count'])} for r in rd('stuck_summary.csv')]}
if STUCK['items']: STUCK['atleast'] = int(rd('stuck_summary.csv')[0]['responses_at_least']); STUCK['updated'] = rd('stuck_summary.csv')[0]['updated']

meta['pathways'] = len(PATHS)
json.dump({'meta': meta, 'domains': [{'id': d['id'], 'name': d['domain'], 'includes': d['includes']} for d in DOMAINS], 'nodes': nodes, 'edges': edges, 'facilities': facilities, 'funding': FUND, 'pathways': PATHS, 'handoffs': HANDOFFS, 'cases': CASES, 'stuck': STUCK}, open(OUT + 'waypoint.json', 'w'), separators=(',', ':'))
print(meta, os.path.getsize(OUT + 'waypoint.json'))
