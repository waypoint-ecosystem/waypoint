"""Turns the anonymous "where did you get stuck" tally into the small public summary on the Learn tab.

Input: the CSV from the form's Summary sheet, published to the web (File > Share > Publish to web, Summary tab only,
as CSV). Its link is the repo variable STUCK_SUMMARY_URL. Columns: category,count  (counts only, never raw responses).
The form has multiple-choice questions only, so no free text exists to publish.

Privacy rules, applied here in code:
  * Nothing is shown until there are at least MIN_TOTAL (10) responses overall.
  * A category is shown only if it has at least MIN_CAT (5) responses.
  * The overall number is published only rounded down to a multiple of 10 ("at least N"), so the hidden
    categories cannot be worked out by subtraction.
  * Only categories in CATEGORIES are accepted; anything else is ignored.
Writes data/stuck_summary.csv (category,count,responses_at_least,updated). Usage: python pipeline/stuck_summary.py
"""
import csv, datetime, io, os, sys
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIN_TOTAL, MIN_CAT = 10, 5
# Keep in step with the form's answer choices and with CATEGORIES in pipeline/validate.py
CATEGORIES = ['Finding the right organization', 'Finding a person to contact', 'Understanding funding',
              'Finding a place to test', 'Getting from prototype to a program', 'Understanding who is eligible',
              'Getting approval to test, fly, connect or field it', 'Contracting and paperwork']


def summarize(rows):
    counts = {}
    for r in rows:
        c = (r.get('category') or '').strip()
        try: n = int((r.get('count') or '0').strip())
        except ValueError: continue
        if c in CATEGORIES and n > 0: counts[c] = counts.get(c, 0) + n
    total = sum(counts.values())
    if total < MIN_TOTAL: return [], 0
    shown = [(c, counts[c]) for c in CATEGORIES if counts.get(c, 0) >= MIN_CAT]
    return shown, (total // 10) * 10


def main():
    url = os.environ.get('STUCK_SUMMARY_URL', '').strip()
    if not url.startswith('https://'): sys.exit('STUCK_SUMMARY_URL is not set to an https link; nothing to do.')
    r = requests.get(url, timeout=30); r.raise_for_status()
    shown, atleast = summarize(csv.DictReader(io.StringIO(r.text)))
    today = datetime.date.today().isoformat()
    with open(os.path.join(ROOT, 'data', 'stuck_summary.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['category', 'count', 'responses_at_least', 'updated'])
        for c, n in shown: w.writerow([c, n, atleast, today])
    print(f'{len(shown)} categories shown; responses at least {atleast}' if shown else 'Not enough responses yet; nothing published.')


if __name__ == '__main__':
    main()
