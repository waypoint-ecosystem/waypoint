"""One-off page check of 11 connections the owner flagged (2026-12-15). Runs on Gemini, never edits data.

For each pair, Gemini reads both orgs' saved pages (plus their home pages, same-site pages that mention the other org, and one web
search) and says whether any page states a relationship between them. Plain code keeps a finding only if its quote is on the cited
page word for word AND that page names both orgs. Result per row:
  confirmed  - a quoted page supports the relationship now in the data (same type, same direction)
  different  - a quoted page supports a different relationship or direction (listed, for the owner to decide)
  no proof   - no page proves any relationship (nothing changes; "Unknown" is never turned into "No")
Writes reports/connection-check-2026-12.md and .csv only. The owner decides what to change.

Env: same as Phase 1 (GEMINI_API_KEY, GEMINI_API_KEY_2, GEMINI_MODEL, PACE, RESEARCH_DIR, FAKE_GEMINI=1).
"""
import csv, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phase1_backfill as p1
import phase2_backfill as p2
import monthly_fetch as mf

ROOT, D, TODAY = p1.ROOT, p1.D, p1.TODAY
REL = ['reports to', 'partners with', 'oversees', 'runs', 'feeds into', 'funds', 'sponsors', 'administers', 'operates', 'collaborates with',
       'provides testing to', 'provides facilities to', 'provides engineering support to', 'owns requirements for', 'technical authority for',
       'transitions to', 'acquires', 'fields', 'sustains', 'is a component of', 'is overseen by']
# review row, from org, to org, relationship now in the data ('' = the link was removed), owner's note
ROWS = [
    (18, 'elem-5GuTKj9Z', 'elem-AvwZQS17', 'runs', 'ATI runs NASC (replaced the CMG link)'),
    (20, 'elem-oxU6GVtV', 'elem-K7e2OHhh', 'runs', 'SOSSEC runs SCCI'),
    (23, 'elem-v6Ek4BgL', 'elem-wmVdBTGC', 'partners with', 'kept as partners with'),
    (32, 'elem-6hOW3eZy', 'elem-JXm8Y7QA', 'partners with', 'kept as partners with'),
    (33, 'elem-6hOW3eZy', 'elem-QRP0hRyp', 'partners with', 'kept as partners with'),
    (40, 'elem-dwfq0DiX', 'elem-q9D9K7Gt', 'partners with', 'kept as partners with'),
    (44, 'elem-kcKa4uCU', 'elem-Sl8stQTc', 'sponsors', 'DASD(TRAC) sponsors the lab'),
    (45, 'elem-23EYXarb', 'elem-q9D9K7Gt', 'partners with', 'kept as partners with'),
    (50, 'elem-W6sdZ2yc', 'elem-lGNogSqJ', 'partners with', 'kept as partners with'),
    (51, 'elem-3rdD5iS3', 'elem-bPZYPUAw', '', 'link removed'),
    (60, 'elem-9Ggjtdxy', 'elem-NuP2q6hK', 'partners with', 'kept as partners with'),
]
PROMPT = """You are checking one link on WayPoint, a public map of the US Department of War (formerly DoD) innovation ecosystem.
Question: do the saved pages below state a relationship between ORG A and ORG B? Use ONLY the pages. Never use memory.
ORG A: {a}
ORG B: {b}
If a page states one, give relationship_type (one of {rel}) read as "A <type> B" (so direction matters; reverse the orgs in your head if the page says B runs A),
the url of that page (one of the PAGE urls) and quote: an exact sentence copied from that page (15-300 characters) that names the relationship.
If no page states a relationship, return {{"found": false}}. A page that only lists both orgs side by side is not a relationship.
JSON only: {{"found": true, "relationship_type": "", "url": "", "quote": ""}} or {{"found": false}}

SAVED PAGES:
{pages}"""


def words(o):
    out = [o['name']] + ([o['acronym']] if o.get('acronym') else [])
    d = {r['id']: r['display_name'] for r in p1.read(D('display_names.csv'))}.get(o['id'])
    return [w for w in out + ([d] if d else []) if len(w.strip()) >= 3]


def main():
    if not p1.KEYS and not p1.FAKE: sys.exit('GEMINI_API_KEY is not set.')
    orgs = {o['id']: o for o in p1.read(D('orgs.csv'))}
    syn = {}
    for n, a, b, cur, note in ROWS:
        syn['row%d' % n] = {'id': 'row%d' % n, 'name': '%s / %s' % (orgs[a]['name'], orgs[b]['name']), 'a': a, 'b': b, 'website': orgs[a].get('website', '')}

    def gather(o):
        A, B = orgs[o['a']], orgs[o['b']]
        pages, seen = [], set()
        for x in (A, B):
            for p in p1.saved_pages(x['id']):
                if p['url'] not in seen: seen.add(p['url']); pages.append(p)
        links = []
        def add(url):
            k = url.rstrip('/').lower()
            if k in seen or len(pages) >= 14: return []
            seen.add(k); p, ls = mf.fetch_page(url)
            if p['via'] != 'failed': pages.append(p)
            return ls
        for x, y in ((A, B), (B, A)):
            site = (x.get('website') or '').strip()
            if not site.lower().startswith('http'): continue
            ls = add(site); links += [u for u, _ in ls]
            own = mf.base_domain(mf.host(site)); key = re.compile('|'.join(re.escape(w.lower()) for w in words(y)), re.I)
            for u, t in [(u, t) for u, t in ls if mf.base_domain(mf.host(u)) == own and key.search(u + ' ' + t)][:3]: add(u)
        for r in mf.search('"%s" "%s"' % (A['name'], B['name']), 6)[:3]:
            if mf.OFFICIAL.search(mf.host(r['url'])): add(r['url'])
        return pages, links

    def fake_answer(prompt):
        m = re.search(r'PAGE (\S+).*?\n(.{60,400}?)\n', prompt.split('SAVED PAGES:')[-1], re.S)
        return {'found': True, 'relationship_type': 'runs', 'url': m.group(1), 'quote': m.group(2)[:120]} if m else {'found': False}

    def make_prompt(o, pages):
        return PROMPT.format(a=orgs[o['a']]['name'], b=orgs[o['b']]['name'], rel=REL, pages=p1.pages_block(pages) or '(no pages could be downloaded)')

    p1.gather, p1.fake_answer, p1.ENGAGE_WORDS = gather, fake_answer, re.compile('.')
    notes = []
    res = p1.research_all(list(syn), syn, make_prompt, notes)
    out = []
    for n, a, b, cur, note in ROWS:
        k = 'row%d' % n; A, B = orgs[a], orgs[b]
        verdict, rel, url, quote, official = 'no proof', '', '', '', False
        if k in res:
            pages, links, ans, err = res[k]
            if err: notes.append('row %d: %s' % (n, err))
            if not isinstance(ans, dict): verdict = 'not checked'; notes.append('row %d: Gemini gave no usable answer (daily limit on both keys?). Run again tomorrow.' % n)
            elif ans.get('found') is None and not ans: verdict = 'not checked'
            if isinstance(ans, dict) and ans.get('found') and ans.get('relationship_type') in REL:
                proof, _, by = p2.make_checker(pages, links, A.get('website', ''))
                pr = proof(ans.get('url'), ans.get('quote'))
                if pr:
                    text = p1.norm(by[pr[0].rstrip('/').lower()].get('text'))
                    if all(any(p1.norm(w) in text for w in words(x)) for x in (A, B)):
                        rel, url, quote, official = ans['relationship_type'], pr[0], pr[1], pr[2]
                        verdict = 'confirmed' if cur and rel == cur else 'different'
            elif not pages: notes.append('row %d: no page could be loaded' % n)
        else: verdict = 'not checked'; notes.append('row %d: not researched (keys out for the day?)' % n)
        out.append([n, A['name'], cur or '(removed)', B['name'], note, verdict, rel, url, quote, 'official site' if official else ''])
        print(n, A['name'], '|', cur or 'removed', '|', B['name'], '->', verdict, rel)
    os.makedirs(os.path.join(ROOT, 'reports'), exist_ok=True)
    head = ['review_row', 'from', 'in data now', 'to', 'owner decision', 'page check', 'page says', 'page', 'quote', 'source']
    with open(os.path.join(ROOT, 'reports', 'connection-check-2026-12.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f); w.writerow(head); w.writerows(out)
    c = lambda v: sum(1 for r in out if r[5] == v)
    L = ['# Connection page check · %s' % TODAY, '',
         "Gemini read both orgs' pages for each of the 11 rows. A finding counts only if its quote is on the cited page word for word and that page names both orgs. Nothing in the data was changed.", '',
         '- Confirmed by a page: **%d** · A page shows something different: **%d** · No page proves any relationship: **%d** · Not checked (Gemini limit or error): **%d**' % (c('confirmed'), c('different'), c('no proof'), c('not checked')), '',
         '"No proof" is not "No": the link stays as the owner decided.', '', '| Row | From | In data now | To | Page check | Page says | Quote |', '|---|---|---|---|---|---|---|']
    for r in out: L.append('| %d | %s | %s | %s | %s | %s | %s |' % (r[0], r[1], r[2], r[3], r[5], (r[6] + (' ([page](%s))' % r[7] if r[7] else '')) if r[6] else '', ('"' + r[8][:160] + '"') if r[8] else ''))
    if notes: L += ['', '## Notes', ''] + ['- ' + x for x in notes]
    open(os.path.join(ROOT, 'reports', 'connection-check-2026-12.md'), 'w').write('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
