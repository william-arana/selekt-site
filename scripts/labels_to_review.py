"""List labels that our artists release on but that aren't in the directory yet.

    python3 scripts/labels_to_review.py OUT.xlsx

Sources: the labels in each artist's tags (directory.json) and the labels on their latest
releases (releases.json). Sorted by how many of our artists use the label.
"""
import json, re, sys
from collections import defaultdict
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'data/review/labels_to_review.xlsx'

def lnorm(s):
    s = s.lower()
    s = re.sub(r'\(.*?\)', ' ', s)
    s = re.sub(r'\b(records?|recordings?|music|rec|recs|rcrds|limited|ltd|llc|inc|gmbh|imprint|label|uk|us)\b', ' ', s)
    return re.sub(r'[^a-z0-9]+', '', s)

MAJORS = re.compile(r'universal|atlantic|columbia|sony|warner|polydor|interscope|capitol|epic|island|virgin|parlophone|ministry of sound|intercord|rca|def jam|republic|disorder artist|label services|distribution', re.I)
SKIP = {'', 'self', 'selfreleased', 'independent', 'na', 'none', 'unknown', 'various'}

def main():
    people = json.loads((ROOT / 'src/data/directory.json').read_text())
    releases = json.loads((ROOT / 'src/data/releases.json').read_text())
    known = {lnorm(n) for p in people if p['type'] == 'label' for n in [p['name']] + p.get('aliases', [])}
    known |= {lnorm(p['name']) for p in people if p['type'] == 'artist'}  # artist's own imprint named after them
    names, artists, recent, latest = {}, defaultdict(set), defaultdict(int), defaultdict(str)
    for p in people:
        if p['type'] != 'artist': continue
        for l in p.get('labels', []):
            k = lnorm(l)
            if k in SKIP or k in known: continue
            names.setdefault(k, l); artists[k].add(p['name'])
        for r in releases.get(p['slug'], []):
            k = lnorm(r.get('label', ''))
            if k in SKIP or k in known or k == lnorm(p['name']): continue
            names.setdefault(k, r['label']); artists[k].add(p['name']); recent[k] += 1
            latest[k] = max(latest[k], r.get('date', ''))
    rows = sorted(artists, key=lambda k: (-len(artists[k]), -recent[k], names[k].lower()))
    wb = Workbook(); ws = wb.active; ws.title = 'Labels to review'
    head = ['Label', 'Our artists on it', 'Recent releases seen', 'Latest release', 'Artists', 'Add? (Y/N)', 'Notes']
    ws.append(head)
    for k in rows:
        ws.append([names[k], len(artists[k]), recent[k], latest[k], ', '.join(sorted(artists[k])), '', 'Major or distributor' if MAJORS.search(names[k]) else ''])
    for c in ws[1]:
        c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='4B1013')
    for col, w in zip('ABCDEFG', [34, 16, 18, 14, 80, 11, 30]):
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2):
        row[4].alignment = Alignment(wrap_text=True, vertical='top')
        if row[1].value >= 3:
            for c in row[:4]: c.fill = PatternFill('solid', fgColor='F3E3E1')
    ws.freeze_panes = 'A2'; ws.auto_filter.ref = ws.dimensions
    OUT.parent.mkdir(parents=True, exist_ok=True); wb.save(OUT)
    print(len(rows), 'labels;', sum(1 for k in rows if len(artists[k]) >= 3), 'used by 3+ artists ->', OUT)

if __name__ == '__main__':
    main()
