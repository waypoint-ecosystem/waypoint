"""Checks every case study in data/cases.csv against its cited page.

Fetches the source page and confirms the quote appears on it word for word (same rule as the
research workflows: a quote that is not on the page fails). Report only; changes nothing.
Exit 1 if any quote is missing. No Gemini, no Claude.  Usage: python pipeline/cases_check.py
"""
import csv, html, io, os, re, sys
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def norm(t):
    t = html.unescape(re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', t, flags=re.S | re.I))
    t = re.sub(r'<[^>]+>', ' ', t)
    t = t.replace('‘', "'").replace('’', "'").replace('“', '"').replace('”', '"').replace(' ', ' ')
    return re.sub(r'\s+', ' ', t).strip().lower()


def page_text(resp):
    # PDFs are read with pypdf; web pages as HTML. Hyphenated line breaks are rejoined.
    if 'pdf' in resp.headers.get('content-type', '').lower() or resp.url.lower().split('?')[0].endswith('.pdf'):
        from pypdf import PdfReader
        t = ' '.join((pg.extract_text() or '') for pg in PdfReader(io.BytesIO(resp.content)).pages)
        return re.sub(r'(\w)-\s+(\w)', r'\1\2', t)
    return resp.text


def main():
    rows = list(csv.DictReader(open(os.path.join(ROOT, 'data', 'cases.csv'), encoding='utf-8-sig')))
    bad = 0
    for r in rows:
        try:
            hdr = {'User-Agent': 'Mozilla/5.0 (compatible; WayPoint-case-check; public project)'}
            page = requests.get(r['source_url'], timeout=30, headers=hdr)
            via = ''
            if page.status_code in (401, 403, 429):
                # Some official sites refuse cloud servers. Fall back to the Internet Archive copy of the same page.
                page = requests.get('https://web.archive.org/web/2/' + r['source_url'], timeout=60, headers=hdr)
                via = ' (Internet Archive copy)'
            ok = page.status_code == 200 and norm(r['quote']) in norm(page_text(page))
            why = '' if ok else f'HTTP {page.status_code}{via}, quote not found'
            if ok and via: print('      read via the Internet Archive copy; recheck on the live page if it matters')
        except requests.RequestException as e:
            ok, why = False, f'could not load page ({type(e).__name__})'
        print(('OK    ' if ok else 'FAIL  ') + r['id'] + ' ' + r['title'] + ('' if ok else ' -> ' + why))
        bad += not ok
    print(f'{len(rows) - bad} of {len(rows)} quotes found on their pages')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
