"""Stable IDs for WayPoint records.

New records get a prefix plus 8 random letters/digits, the same shape as the
Kumu IDs we inherited (elem-XXXXXXXX, conn-XXXXXXXX). Existing IDs never change.

Usage:  python pipeline/ids.py org            -> prints one new unused org ID
        python pipeline/ids.py source 5       -> prints five new source IDs
"""
import csv, glob, os, secrets, string, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREFIX = {
    'org': 'elem', 'connection': 'conn', 'source': 'src', 'program': 'prog',
    'mechanism': 'mech', 'opportunity': 'opp', 'facility': 'fac', 'pathway': 'path',
    'domain': 'dom', 'case': 'case', 'pathway': 'path',
}
ALPHABET = string.ascii_letters + string.digits


def used_ids():
    seen = set()
    for path in glob.glob(os.path.join(ROOT, 'data', '*.csv')):
        with open(path, encoding='utf-8-sig', newline='') as f:
            r = csv.reader(f)
            head = next(r, [])
            cols = [i for i, h in enumerate(head) if h == 'id' or h.endswith('_id')]
            for row in r:
                for i in cols:
                    if i < len(row) and row[i]:
                        seen.add(row[i])
    return seen


def new_ids(kind, n=1, seen=None):
    if kind not in PREFIX:
        raise SystemExit('kind must be one of: ' + ', '.join(sorted(PREFIX)))
    seen = used_ids() if seen is None else seen
    out = []
    while len(out) < n:
        cand = PREFIX[kind] + '-' + ''.join(secrets.choice(ALPHABET) for _ in range(8))
        if cand not in seen:
            seen.add(cand); out.append(cand)
    return out


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for i in new_ids(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1):
        print(i)
