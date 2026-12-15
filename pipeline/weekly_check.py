"""Weekly WayPoint pull. Runs in GitHub Actions every Sunday night and opens a pull request for review.
1. Link check: every org website. Only a page that is gone (404/410/DNS failure) on two runs in a row is marked dead;
   blocked or slow sites (403, 429, timeouts are common on .mil) are reported, never marked dead.
2. Change watch: page title and final address. A change usually means a rename, merger or move.
3. New-org watch: scans news feeds (pipeline/feeds.txt) for innovation-org terms not already on the map.
Nothing here sets an org as verified: a person does that when reviewing."""
import csv, json, re, datetime, html, os, concurrent.futures as cf, xml.etree.ElementTree as ET
import requests
D, R = 'data/', 'reports/'
TODAY = datetime.date.today().isoformat()
UA = {'User-Agent': 'WayPointBot/1.0 (+https://github.com/waypoint-ecosystem/waypoint)'}
orgs = list(csv.DictReader(open(D + 'orgs.csv', encoding='utf-8-sig')))   # read only: the monthly update owns orgs.csv
LS = D + 'link_status.csv'
LFIELDS = ['id', 'link_status', 'link_checked', 'link_fail_count', 'final_url']
try: prev = {r['id']: r for r in csv.DictReader(open(LS, encoding='utf-8-sig'))}
except FileNotFoundError: prev = {}
for o in orgs:
    for f in LFIELDS[1:]: o[f] = prev.get(o['id'], {}).get(f, '')
try: prints = json.load(open(D + 'page_fingerprints.json'))
except FileNotFoundError: prints = {}

def check(o):
    url = (o.get('website') or '').strip()
    if not url: return o['id'], 'none', None, None
    try:
        r = requests.get(url, headers=UA, timeout=20, allow_redirects=True)
        title = re.search(r'<title[^>]*>(.*?)</title>', r.text[:200000], re.S | re.I)
        title = html.unescape(' '.join(title.group(1).split()))[:200] if title else ''
        if r.status_code in (404, 410): return o['id'], 'gone', r.url, title
        if r.status_code >= 400: return o['id'], 'blocked-%d' % r.status_code, r.url, title
        return o['id'], 'ok', r.url, title
    except requests.exceptions.ConnectionError as e:
        return o['id'], 'gone' if 'Name or service not known' in str(e) or 'NameResolution' in str(e) else 'unreachable', None, None
    except requests.exceptions.RequestException:
        return o['id'], 'unreachable', None, None

with cf.ThreadPoolExecutor(16) as ex:
    results = {i: (s, u, t) for i, s, u, t in ex.map(check, orgs)}

dead_new, blocked, changed, counts = [], [], [], {}
for o in orgs:
    s, u, t = results[o['id']]
    counts[s.split('-')[0]] = counts.get(s.split('-')[0], 0) + 1
    fails = int(o.get('link_fail_count') or 0)
    fails = fails + 1 if s == 'gone' else 0
    was_dead = o.get('link_status') == 'dead'
    o['link_fail_count'] = str(fails)
    o['link_status'] = 'dead' if fails >= 2 else ('ok' if s == 'ok' else s if s != 'none' else '')
    o['link_checked'] = TODAY
    if o['link_status'] == 'dead' and not was_dead: dead_new.append(o)
    if s.startswith('blocked') or s == 'unreachable': blocked.append((o, s))
    if s == 'ok':
        old = prints.get(o['id'])
        new = {'title': t, 'final_url': u}
        if old and (old.get('title') != t or old.get('final_url', '').rstrip('/') != (u or '').rstrip('/')):
            changed.append((o, old, new))
        prints[o['id']] = new
        o['final_url'] = u or ''

# new-org watch
TERMS = re.compile(r'\b(innovation (cell|center|hub|lab|office|unit|team)|software factory|rapid (prototyping|capabilities) office|xtech|accelerator|tech bridge)\b', re.I)
known = set()
for o in orgs:
    for k in (o['name'], o['acronym']):
        k = (k or '').strip().lower()
        if len(k) > 3: known.add(k)
feed_status, candidates = [], []
for line in open('pipeline/feeds.txt'):
    url = line.strip()
    if not url or url.startswith('#'): continue
    try:
        r = requests.get(url, headers=UA, timeout=20); r.raise_for_status()
        body = r.content.lstrip()
        body = body[body.find(b'<'):] if b'<' in body else body
        root = ET.fromstring(body)
        items = root.findall('.//item') or root.findall('.//{http://www.w3.org/2005/Atom}entry')
        n = 0
        for it in items:
            title = (it.findtext('title') or it.findtext('{http://www.w3.org/2005/Atom}title') or '').strip()
            link = it.findtext('link') or ''
            if not link:
                le = it.find('{http://www.w3.org/2005/Atom}link'); link = le.get('href') if le is not None else ''
            if TERMS.search(title) and not any(k in title.lower() for k in known):
                candidates.append((title, link.strip())); n += 1
        feed_status.append((url, 'ok, %d items, %d candidates' % (len(items), n)))
    except Exception as e:
        feed_status.append((url, 'failed: %s' % type(e).__name__))

with open(LS, 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.DictWriter(fh, fieldnames=LFIELDS, extrasaction='ignore'); w.writeheader(); w.writerows(orgs)
json.dump(prints, open(D + 'page_fingerprints.json', 'w'), indent=1, sort_keys=True)

L = ['# WayPoint weekly update · %s' % TODAY, '',
     'Review the changes below, then **merge** to publish them or **close** to discard. Nothing goes live until you merge.', '',
     '## Summary', '', '| Check | Count |', '| --- | --- |']
for k in ('ok', 'blocked', 'unreachable', 'gone', 'none'):
    L.append('| %s | %d |' % ({'ok': 'Links working', 'blocked': 'Blocked bots (not marked dead)', 'unreachable': 'Timed out (not marked dead)', 'gone': 'Page gone (dead after 2 weeks)', 'none': 'No website on file'}[k], counts.get(k, 0)))
L += ['', '## Newly dead links (%d)' % len(dead_new), '']
L += ['- **%s**: %s' % (o['name'], o['website']) for o in dead_new] or ['None.']
L += ['', '## Pages that changed title or address (%d)' % len(changed), '', 'Often a rename, merger or move. Check each and update the org if needed.', '']
L += ['- **%s**: "%s" → "%s"%s' % (o['name'], old.get('title', ''), new['title'], (' (now at %s)' % new['final_url']) if old.get('final_url', '').rstrip('/') != (new['final_url'] or '').rstrip('/') else '') for o, old, new in changed] or ['None.']
L += ['', '## Possible new organizations from the news (%d)' % len(candidates), '', 'Headlines mentioning innovation units that are not on the map yet. Add any that are real orgs.', '']
L += ['- [%s](%s)' % (t.replace('[', '(').replace(']', ')'), u) for t, u in candidates[:40]] or ['None this week.']
L += ['', '<details><summary>Feed health</summary>', ''] + ['- %s: %s' % s for s in feed_status] + ['', '</details>']
L += ['', '<details><summary>Blocked or slow sites (%d)</summary>' % len(blocked), ''] + ['- %s (%s)' % (o['name'], s) for o, s in blocked] + ['', '</details>']
report = '\n'.join(L) + '\n'
os.makedirs(R, exist_ok=True)
open(R + 'latest.md', 'w').write(report); open(R + 'weekly-%s.md' % TODAY, 'w').write(report)
# Flags for the auto-merge step (not committed): a week with none of these merges itself; otherwise it waits for the owner.
json.dump({'newly_dead': len(dead_new), 'changed_pages': len(changed), 'new_org_candidates': len(candidates)}, open('weekly_flags.json', 'w'))
print(report[:1500])
