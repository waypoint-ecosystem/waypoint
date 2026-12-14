import json,csv,collections,sys
o=json.load(open(sys.argv[1])); C=o['elementColumns']; E=[dict(zip(C,r)) for r in o['elements']]
ids={e['_id']:e for e in E}
deg=collections.Counter()
for c in o['connections']: deg[c[1]]+=1; deg[c[2]]+=1
labels=collections.Counter(e['label'].strip().lower() for e in E)
def issues(e):
    f=[]
    if not e['label'].strip(): f.append('blank name')
    if not e['element type']: f.append('no branch/owner')
    if not e['org type']: f.append('no org type')
    if not e['website']: f.append('no website')
    if not e['description']: f.append('no description')
    return '; '.join(f)
import os
logo={f.split('.')[0]:'logos/'+f for f in os.listdir('out/logos') if f.startswith('elem-')}
known_dupes={'hanger 18':'possible duplicate of Hangar 18','office of small business programs (ospb)':'possible duplicate of OSBP (acronym typo)'}
rows=[]
for e in sorted(E,key=lambda e:(e['element type'] or 'zz',e['label'])):
    iss=issues(e); d=known_dupes.get(e['label'].strip().lower())
    if d: iss=(iss+'; ' if iss else '')+d
    rows.append({'id':e['_id'],'name':e['label'].strip(),'acronym':e['acronym'],'branch_or_owner':e['element type'] or 'Partner / non-DoW','org_type':e['org type'],
     'parent_org':e['parent organization'],'managing_org':e['managing organization'],'year_established':e['year'],'location':e['location'],
     'latitude':e['latitude'],'longitude':e['longitude'],'website':e['website'],'description':' '.join(str(e['description']).split()),
     'connections':deg[e['_id']],'kumu_last_edit':str(e['updated_at'])[:10],'logo_file':logo.get(e['_id'],''),
     'data_issues':iss,'verified':'','verified_date':'','poc_name':'','poc_title':'','poc_email':'','poc_phone':''})
with open('out/waypoint_seed_orgs.csv','w',newline='',encoding='utf-8-sig') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
with open('out/waypoint_seed_connections.csv','w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f); w.writerow(['id','from_id','from_name','to_id','to_name','direction','relationship_type','kumu_last_edit'])
    for c in o['connections']: w.writerow([c[0],c[1],ids[c[1]]['label'].strip(),c[2],ids[c[2]]['label'].strip(),c[3],'',str(c[5])[:10]])
raw=dict(o)
raw.pop('elementColumns',None); raw['elements']=[dict(zip(C,r)) for r in o['elements']]
raw['connections']=[dict(zip(o['connectionColumns'],r)) for r in o['connections']]
json.dump(raw,open('out/kumu_innovation_ecosystem_raw.json','w'),indent=1,ensure_ascii=False)
# summary stats
cnt=collections.Counter(r['branch_or_owner'] for r in rows); ot=collections.Counter(r['org_type'] or '(blank)' for r in rows)
flag=sum(1 for r in rows if r['data_issues'])
print(cnt.most_common()); print(ot.most_common()); print('flagged',flag,'clean',len(rows)-flag)
