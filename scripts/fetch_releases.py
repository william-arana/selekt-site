"""Find each artist's latest releases on Deezer and write src/data/releases.json.

    python3 scripts/fetch_releases.py [CACHE_DIR] [--limit N]

Matching is cautious, because names like "Isaiah" or "Push" belong to many people:
  - verified: one of the artist's recent releases is on a label we already know them for (from the tags),
              or on a label in the directory.
  - likely:   exactly one artist with that name, and their releases are filed as electronic/dance.
  - skipped:  anything else. Those go to data/review/releases_unmatched.csv for a human look.
Only verified and likely matches are published. Store links other than Deezer are search links.
"""
import json, re, sys, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else ROOT / '.cache' / 'deezer'
LIMIT = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else 0
CACHE.mkdir(parents=True, exist_ok=True)
REVIEW = ROOT / 'data' / 'review'; REVIEW.mkdir(parents=True, exist_ok=True)
ELECTRONIC = {106, 113}  # Deezer: Electro, Dance
_last = [0.0]

def get(path):
    f = CACHE / (re.sub(r'[^A-Za-z0-9]+', '_', path)[:180] + '.json')
    if f.exists():
        return json.loads(f.read_text())
    wait = 0.13 - (time.time() - _last[0])
    if wait > 0: time.sleep(wait)
    for attempt in range(4):
        try:
            req = urllib.request.Request('https://api.deezer.com/' + path, headers={'User-Agent': 'selekt-site'})
            data = json.loads(urllib.request.urlopen(req, timeout=20).read())
            _last[0] = time.time()
            if isinstance(data, dict) and data.get('error', {}).get('code') == 4:  # quota: back off
                time.sleep(5); continue
            f.write_text(json.dumps(data))
            return data
        except Exception:
            time.sleep(2 + attempt * 2)
    return {}

def norm(s):
    s = unicodedata.normalize('NFKD', s.replace('ø', 'o').replace('Ø', 'O'))
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r'\((ofc|official|[a-z]{2,3})\)', ' ', s)
    return re.sub(r'[^a-z0-9]+', '', s.replace('&', 'and'))

def lnorm(s):
    s = s.lower()
    s = re.sub(r'\(.*?\)', ' ', s)
    s = re.sub(r'\b(records?|recordings?|music|rec|recs|rcrds|limited|ltd|imprint|label)\b', ' ', s)
    return re.sub(r'[^a-z0-9]+', '', s)

def search_links(artist, title):
    q = urllib.parse.quote(f'{artist} {title}')
    return {
        'apple': f'https://music.apple.com/us/search?term={q}',
        'spotify': f'https://open.spotify.com/search/{q}',
        'beatport': f'https://www.beatport.com/search?q={q}',
        'bandcamp': f'https://bandcamp.com/search?q={q}',
    }

def main():
    people = json.loads((ROOT / 'src/data/directory.json').read_text())
    dir_labels = {lnorm(n) for p in people if p['type'] == 'label' for n in [p['name']] + p['aliases']}
    artists = [p for p in people if p['type'] == 'artist']
    if LIMIT: artists = artists[:LIMIT]
    out, unmatched, stats = {}, [], {'verified': 0, 'likely': 0, 'skipped': 0}
    for i, p in enumerate(artists, 1):
        names = {norm(n) for n in [p['name']] + p['aliases'] if norm(n)}
        res = get('search/artist?q=' + urllib.parse.quote(p['name']) + '&limit=10').get('data', [])
        cands = [c for c in res if norm(c.get('name', '')) in names]
        mine = {lnorm(l) for l in p.get('labels', [])}
        best, how = None, ''
        for c in sorted(cands, key=lambda c: -c.get('nb_fan', 0)):
            albums = get(f"artist/{c['id']}/albums?limit=50").get('data', [])
            albums.sort(key=lambda a: a.get('release_date', ''), reverse=True)
            top = albums[:5]
            details = [get(f"album/{a['id']}") for a in top]
            labels = {lnorm(d.get('label', '')) for d in details if d.get('label')}
            if labels & mine or labels & dir_labels:
                best, how = (c, details), 'verified'; break
            genres = [g['id'] for d in details for g in d.get('genres', {}).get('data', [])]
            if len(cands) == 1 and details and sum(g in ELECTRONIC for g in genres) >= max(1, len(details) // 2):
                best, how = (c, details), 'likely'
        if not best:
            stats['skipped'] += 1
            unmatched.append([p['name'], p['slug'], str(len(cands)), '; '.join(p.get('labels', []))])
            continue
        stats[how] += 1
        c, details = best
        rel = []
        for d in details:
            if not d.get('title'): continue
            links = search_links(p['name'], d['title'])
            links['deezer'] = d.get('link', '')
            rel.append({'title': d['title'], 'date': d.get('release_date', ''), 'label': d.get('label', ''),
                        'type': {'single': 'Single', 'ep': 'EP', 'album': 'Album', 'compile': 'Comp'}.get(d.get('record_type', ''), ''),
                        'cover': d.get('cover_medium', ''), 'links': links, 'match': how})
        out[p['slug']] = rel
        if i % 50 == 0:
            print(i, stats, flush=True)
    (ROOT / 'src/data/releases.json').write_text(json.dumps(out, ensure_ascii=False, indent=0))
    with open(REVIEW / 'releases_unmatched.csv', 'w', encoding='utf-8') as f:
        f.write('artist,slug,deezer_name_matches,labels_from_tags\n')
        for r in unmatched: f.write(','.join('"' + x.replace('"', "'") + '"' for x in r) + '\n')
    print('done', stats)

if __name__ == '__main__':
    main()
