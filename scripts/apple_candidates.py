"""Apple Music previews for Will to approve (Monday run).

    python3 scripts/apple_candidates.py      # writes .cache/apple_candidates.json, prints a summary line

Tries Apple's 30 s clip for:
  - this week's artist tracks that have no play button (Deezer's clip failed the check or is blocked)
  - the newest releases of this week's labels (the remix version first: Will prefers remixes on labels)
Clips that pass scripts/preview_check.py go on the review sheet. None of them plays on the site until
Will approves it (src/data/apple_previews.json). Anything already approved or rejected is skipped.
"""
import json, re, sys, tempfile, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_releases as fr
import preview_check as pc
from fetch_show_data import remixer

ROOT = fr.ROOT
OUT = ROOT / '.cache' / 'apple_candidates.json'

def lnorm(s):  # same as findLabel in src/lib/people.ts
    s = re.sub(r'\(.*?\)', ' ', s.lower())
    s = re.sub(r'\b(records?|recordings?|music|rec|recs|rcrds|limited|ltd|llc|inc|gmbh|imprint|label|uk|us)\b', ' ', s)
    return re.sub(r'[^a-z0-9]+', '', s)

def tnorm(s):
    s = unicodedata.normalize('NFKD', s.lower())
    s = re.sub(r'\b(feat|ft|with)\b.*$', '', re.sub(r'[\(\[].*?[\)\]]', ' ', s))
    return re.sub(r'[^a-z0-9]+', '', s)

def version(s):
    return re.sub(r'[^a-z0-9]+', ' ', ' '.join(re.findall(r'[\(\[](.*?)[\)\]]', s.lower()))).strip()

_last = [0.0]
def itunes(params):
    wait = 3.2 - (time.time() - _last[0])  # Apple allows about 20 requests a minute
    if wait > 0: time.sleep(wait)
    _last[0] = time.time()
    url = 'https://itunes.apple.com/search?' + urllib.parse.urlencode(params)
    for attempt in range(3):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'selekt-site'}), timeout=20).read())
        except Exception:
            time.sleep(5 + attempt * 5)
    return {}

def find_apple(artist, title, seconds):
    bare = re.sub(r'[\(\[].*?[\)\]]', ' ', title)
    res = itunes({'term': f'{artist} {bare}', 'entity': 'song', 'limit': 25, 'country': 'us'}).get('results', [])
    a, t, v = fr.norm(artist), tnorm(title), version(title)
    best, score = None, -1
    for r in res:
        if a not in fr.norm(r.get('artistName', '')) or tnorm(r.get('trackName', '')) != t or not r.get('previewUrl'):
            continue
        s = 1
        if version(r.get('trackName', '')) == v: s += 2
        if seconds and abs(r.get('trackTimeMillis', 0) / 1000 - seconds) <= 4: s += 3
        if s > score: best, score = r, s
    return best, score

def check_url(url):
    with tempfile.NamedTemporaryFile(suffix='.m4a') as f:
        f.write(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'selekt-site'}), timeout=30).read()); f.flush()
        return pc.analyze(pc.low_band(f.name))

def main():
    load = lambda p: json.loads((ROOT / p).read_text())
    shows, week, people, releases = load('src/data/shows.json'), load('src/data/this-week.json'), load('src/data/directory.json'), load('src/data/releases.json')
    apple = load('src/data/apple_previews.json')
    decided = set(apple.get('tracks', {})) | set(apple.get('rejected', {}))
    approved_rel = {(l, t) for l, rs in apple.get('releases', {}).items() for t in rs}
    names = {p['slug']: p['name'] for p in people}
    todo, seen = [], set()
    for e in sorted(week['events'], key=lambda e: e['date']):
        for r in e.get('lineup', []):
            if r['type'] != 'artist' or r['slug'] in seen: continue
            seen.add(r['slug'])
            for t in shows.get(r['slug'], {}).get('top', []):
                if t.get('play') or not t.get('id') or str(t['id']) in decided: continue
                d = fr.get(f"track/{t['id']}")
                todo.append({'key': str(t['id']), 'kind': 'artist', 'group': r['name'], 'slug': r['slug'], 'title': t['title'],
                             'artist': r['name'], 'by': ', '.join([r['name']] + t.get('with', [])), 'seconds': d.get('duration'), 'deezer': t.get('link', '')})
    labels = {}
    for e in week['events']:
        for r in e.get('on_list', []):
            if r['type'] == 'label': labels[r['slug']] = r['name']
    for slug, lname in labels.items():
        lp = next((p for p in people if p['type'] == 'label' and p['slug'] == slug), {'name': lname, 'aliases': []})
        keys = {lnorm(n) for n in [lp['name']] + lp.get('aliases', [])}
        rel = []
        for aslug, rs in releases.items():
            for x in rs:
                if lnorm(x.get('label', '')) in keys and not any(q['title'] == x['title'] for q in rel):
                    rel.append({**x, 'by': names.get(aslug, aslug)})
        rel.sort(key=lambda x: x.get('date', ''), reverse=True)
        for x in rel[:4]:
            if (slug, x['title']) in approved_rel: continue
            m = re.search(r'/album/(\d+)', x['links'].get('deezer', ''))
            tracks = fr.get(f'album/{m.group(1)}').get('tracks', {}).get('data', []) if m else []
            if not tracks: continue
            pick = next((t for t in tracks if remixer(t.get('title', ''))), tracks[0])  # remix first
            key = f"{lname}|{pick.get('title', '')}"
            if key in decided: continue
            todo.append({'key': key, 'kind': 'label', 'group': lname, 'slug': slug, 'release': x['title'], 'title': pick.get('title', ''),
                         'artist': pick.get('artist', {}).get('name', x['by']), 'by': pick.get('artist', {}).get('name', x['by']),
                         'seconds': pick.get('duration'), 'deezer': pick.get('link', '')})
    out = []
    for x in todo:
        r, score = find_apple(x['artist'], x['title'], x['seconds'])
        if not r: continue
        try: c = check_url(r['previewUrl'])
        except Exception: continue
        if c.get('v') != 'pass': continue
        out.append({**x, 'apple': {'name': f"{r['artistName']} - {r['trackName']}", 'url': r.get('trackViewUrl', ''),
                                   'preview': r['previewUrl'], 'sure': score >= 4}})
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f'Apple: {len(out)} clips to approve ({len(todo)} tried)')

if __name__ == '__main__':
    main()
