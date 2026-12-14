import json,sys
o=json.load(open(sys.argv[1])); C=o['elementColumns']
blank={r[0] for r in o['elements'] if not str(r[1]).strip()}
merge={'elem-9Nal6dxD':'elem-23EYXarb','elem-88rBfuQF':'elem-J6GS1mjM'}
drop=blank|set(merge)
o['elements']=[r for r in o['elements'] if r[0] not in drop]
conns=[];seen=set()
for c in o['connections']:
    if c[1] in blank or c[2] in blank: continue
    c=list(c); c[1]=merge.get(c[1],c[1]); c[2]=merge.get(c[2],c[2])
    k=(c[1],c[2])
    if k in seen or c[1]==c[2]: continue
    seen.add(k); conns.append(c)
o['connections']=conns
o['cleaning_log']=[f'Removed {len(blank)} unnamed elements and their connections',
 'Merged "Hanger 18" (elem-9Nal6dxD) into "Hangar 18" (elem-23EYXarb)',
 'Merged "Office of Small Business Programs (OSPB)" (elem-88rBfuQF) into "(OSBP)" (elem-J6GS1mjM)']
json.dump(o,open(sys.argv[2],'w'),indent=1)
print(len(o['elements']),len(o['connections']))
