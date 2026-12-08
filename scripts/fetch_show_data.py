"""Gather what a show page needs for every artist on this week's lineups: top tracks on Deezer,
plus latest releases for artists who aren't on our list yet (ours come from releases.json).

    python3 scripts/fetch_show_data.py [CACHE_DIR]

Writes src/data/shows.json. Runs after weekly_19hz.py in the Monday job.
Artists we can't match with confidence are left out (the page just shows their name).
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_releases as fr  # same Deezer client, cache and matching rules

ROOT = fr.ROOT
OUT = ROOT / 'src/data/shows.json'

def top_tracks(artist_id, n=5):
    out = []
    for t in fr.get(f'artist/{artist_id}/top?limit={n}').get('data', [])[:n]:
        out.append({'title': t.get('title', ''), 'link': t.get('link', ''), 'album': t.get('album', {}).get('title', ''),
                    'cover': t.get('album', {}).get('cover_medium', ''),
                    'with': [c['name'] for c in t.get('contributors', []) if c.get('id') != artist_id][:3]})
    return out

def main():
    people = json.loads((ROOT / 'src/data/directory.json').read_text())
    by_slug = {(p['type'], p['slug']): p for p in people}
    dir_labels = {fr.lnorm(n) for p in people if p['type'] == 'label' for n in [p['name']] + p['aliases']}
    week = json.loads((ROOT / 'src/data/this-week.json').read_text())
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    out = {}
    todo = {}
    for e in week['events']:
        for r in e.get('lineup', []):
            if r['type'] == 'artist': todo[r['slug']] = r
    for slug, r in todo.items():
        p = by_slug.get(('artist', slug))
        loose = p is None
        if loose:
            p = {'name': r['name'], 'slug': slug, 'aliases': [], 'labels': [], 'genre': ''}
        _, got, _, c = fr.match(p, dir_labels, loose=loose)
        if not got:
            if slug in old: out[slug] = old[slug]  # keep what we had
            continue
        how, rel = got
        entry = {'deezer': c.get('link', ''), 'match': how, 'top': top_tracks(c['id'])}
        if loose:
            for x in rel: x.pop('upc', None)
            entry['releases'] = rel
        out[slug] = entry
        print(f"{'ok ' if not loose else 'la '} {p['name']}: {len(entry['top'])} tracks ({how})")
    # keep older shows' data so archived show pages still have it
    for k, v in old.items(): out.setdefault(k, v)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=0))
    missing = [r['name'] for s, r in todo.items() if s not in out]
    print(f"Show pages: {len(todo) - len(missing)} of {len(todo)} lineup artists matched" + (f"; no match: {', '.join(missing)}" if missing else ''))

if __name__ == '__main__':
    main()
