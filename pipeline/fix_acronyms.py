"""One-time cleanup: Kumu had mission statements typed into the acronym field for some orgs.
Moves that text into the description (kept, not lost) and sets a real acronym where one is obvious."""
import csv
P = 'data/orgs.csv'
rows = list(csv.DictReader(open(P, encoding='utf-8-sig'))); fields = list(rows[0].keys())
KNOWN = {'Combat Capabilities Development Command (DEVCOM)': 'DEVCOM'}
fixed = []
for o in rows:
    a = o['acronym'].strip()
    if len(a) > 20:
        if a != o['name'].strip():
            d = o['description'].strip()
            o['description'] = a if not d else (d if a in d else d + ' Mission: ' + a)
        o['acronym'] = KNOWN.get(o['name'].strip(), '')
        fixed.append(o['name'])
with open(P, 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.DictWriter(fh, fieldnames=fields); w.writeheader(); w.writerows(rows)
print(len(fixed), fixed)
