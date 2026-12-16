"""Write the PUBLIC directory from the private thesaurus.

Run locally:  python3 scripts/export_public.py "/path/to/SLKT 2026/data/selekt_thesaurus.csv"

Crate counts and your-top-tracks never leave this script (SLKT_RULES.md, rule 6).
Tier is kept only so the weekly matcher can rank; it is never shown on the site.

Tiers (set in the private thesaurus; the method is in SCORING.md next to it):
  core      strongest: lots of saved / owned tracks, recent Apple Music Replays, or a follow plus a deep crate
  followed  anything else saved, owned or in a recent Replay
  archive   only in old Replays or old playlists. Weighted so low in scripts/weekly_19hz.py (PTS) that
            archive names alone never make a pick.

If the thesaurus would drop names that are on the site now, this stops and lists them
(the thesaurus is out of date). Pass --force to export anyway.
"""
import csv, json, re, sys, unicodedata
from pathlib import Path

src = Path(sys.argv[1])
out = Path(__file__).resolve().parent.parent / 'src' / 'data' / 'directory.json'

def slug(s):
    s = s.replace('ø', 'o').replace('Ø', 'O').replace('&', ' and ')
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-') or 'x'

def short_genre(g):
    g = g.split(',')[0].strip()
    return re.sub(r'\s*\(([^)]*)\)', lambda m: ' · ' + m.group(1).split('/')[0].strip().lower(), g).lower()

rows = []
seen = set()
for r in csv.DictReader(open(src, encoding='utf-8')):
    if r['tier'] not in ('core', 'followed', 'archive') or r['type'] not in ('artist', 'label'):
        continue
    s = slug(r['name'])
    if (r['type'], s) in seen:  # same name twice in one type (e.g. 'SOSA (UK)' and 'Sosa UK'): one entry, the other name as an alias
        first = next(x for x in rows if x['type'] == r['type'] and x['slug'] == s)
        if r['name'] not in first['aliases']: first['aliases'].append(r['name'])
        continue
    seen.add((r['type'], s))  # artists and labels have separate URL spaces
    rows.append({
        'name': r['name'],
        'slug': s,
        'type': r['type'],
        'tier': r['tier'],
        'aliases': [a for a in r['aliases'].split('; ') if a],
        'location': r['location'].split(' (')[0],
        'genre': short_genre(r['genres']) if r['genres'] else '',
        'labels': [x.strip() for x in r['labels_or_label_head'].split(',') if x.strip()][:3] if r['type'] == 'artist' else [],
        'bandcamp': r['bandcamp'],
    })
ov = json.load(open(Path(__file__).resolve().parent.parent / 'data' / 'overrides.json'))
for key, names in ov.get('aliases', {}).items():
    t, sl = key.split(':', 1)
    for x in rows:
        if x['type'] == t and x['slug'] == sl:
            x['aliases'] += [n for n in names if n not in x['aliases']]
# Names Will added from chat that aren't in the thesaurus yet ("add" in overrides.json). The thesaurus wins once they are.
for x in ov.get('add', []):
    if (x['type'], x['slug']) not in {(r['type'], r['slug']) for r in rows}: rows.append(x)
rows.sort(key=lambda x: x['name'].lower())
if out.exists() and '--force' not in sys.argv:
    now = {(x['type'], x['slug']) for x in rows}
    gone = [f"{x['type']}: {x['name']}" for x in json.load(open(out)) if (x['type'], x['slug']) not in now]
    if gone:
        sys.exit(f"Stopped: the thesaurus would drop {len(gone)} names that are on the site now, e.g. " + ', '.join(gone[:10]) +
                 ". Update the thesaurus first, or pass --force.")
out.parent.mkdir(parents=True, exist_ok=True)
json.dump(rows, open(out, 'w'), ensure_ascii=False, indent=0)
print(len(rows), 'entries ->', out)
