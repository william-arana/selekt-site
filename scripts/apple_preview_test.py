"""One-off test: would Apple Music's 30 s previews do better than Deezer's?

    python3 scripts/apple_preview_test.py

Takes this week's tracks that have no Deezer play button (failed the check or on Bill's blocklist),
plus the latest releases on this week's label cards, finds each on Apple Music (iTunes Search API),
and runs the same check (scripts/preview_check.py) on Apple's clip. Prints one APPLE {json} line per
track. Changes nothing on the site.
"""
import json, re, sys, tempfile, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_releases as fr
import preview_check as pc

ROOT = fr.ROOT

def lnorm(s):  # same as findLabel in src/lib/people.ts
    s = re.sub(r'\(.*?\)', ' ', s.lower())
    s = re.sub(r'\b(records?|recordings?|music|rec|recs|rcrds|limited|ltd|llc|inc|gmbh|imprint|label|uk|us)\b', ' ', s)
    return re.sub(r'[^a-z0-9]+', '', s)

def tnorm(s):  # title for matching: no feat., no brackets, letters only
    s = unicodedata.normalize('NFKD', s.lower())
    s = re.sub(r'\b(feat|ft|with)\b.*$', '', re.sub(r'[\(\[].*?[\)\]]', ' ', s))
    return re.sub(r'[^a-z0-9]+', '', s)

def version(s):  # what's in the brackets: "extended mix", "charles d remix"...
    return re.sub(r'[^a-z0-9]+', ' ', ' '.join(re.findall(r'[\(\[](.*?)[\)\]]', s.lower()))).strip()

_last = [0.0]
def itunes(params):
    wait = 3.2 - (time.time() - _last[0])  # Apple allows ~20 requests a minute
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
        if version(r.get('trackName', '')) == v: s += 2               # same version (extended vs radio edit...)
        if seconds and abs(r.get('trackTimeMillis', 0) / 1000 - seconds) <= 4: s += 3  # same length
        if s > score: best, score = r, s
    return best, score

def check_url(url):
    with tempfile.NamedTemporaryFile(suffix='.m4a') as f:
        f.write(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'selekt-site'}), timeout=30).read()); f.flush()
        return pc.analyze(pc.low_band(f.name))

def main():
    shows = json.loads((ROOT / 'src/data/shows.json').read_text())
    week = json.loads((ROOT / 'src/data/this-week.json').read_text())
    people = json.loads((ROOT / 'src/data/directory.json').read_text())
    releases = json.loads((ROOT / 'src/data/releases.json').read_text())
    checks = json.loads((ROOT / 'src/data/preview_checks.json').read_text())
    blocked = {str(b['id']): b for b in json.loads((ROOT / 'src/data/preview_blocklist.json').read_text())}
    names = {p['slug']: p['name'] for p in people}
    todo = []
    seen = set()
    for e in week['events']:
        for r in e.get('lineup', []):
            if r['type'] != 'artist' or r['slug'] in seen: continue
            seen.add(r['slug'])
            for t in shows.get(r['slug'], {}).get('top', []):
                if t.get('play'): continue
                k = str(t.get('id'))
                why = ('blocked: ' + blocked[k]['why']) if k in blocked else (checks.get(k, {}).get('why') or checks.get(k, {}).get('v', 'not checked'))
                d = fr.get(f"track/{t['id']}") if t.get('id') else {}
                todo.append({'group': r['name'], 'kind': 'artist', 'title': t['title'], 'artist': r['name'],
                             'by': ', '.join([r['name']] + t.get('with', [])), 'seconds': d.get('duration'), 'deezer': t.get('link', ''), 'deezer_why': why})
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
        for x in rel[:3]:
            m = re.search(r'/album/(\d+)', x['links'].get('deezer', ''))
            tracks = fr.get(f'album/{m.group(1)}').get('tracks', {}).get('data', []) if m else []
            for t in tracks[:2]:  # a single's first two tracks (original + extended / B-side)
                todo.append({'group': lname, 'kind': 'label', 'release': x['title'], 'title': t.get('title', ''),
                             'artist': t.get('artist', {}).get('name', x['by']), 'by': t.get('artist', {}).get('name', x['by']),
                             'seconds': t.get('duration'), 'deezer': t.get('link', ''), 'deezer_why': 'label release (no Deezer check yet)'})
    print(f'{len(todo)} tracks to try on Apple Music', flush=True)
    for x in todo:
        r, score = find_apple(x['artist'], x['title'], x['seconds'])
        if not r:
            x['apple'] = None
        else:
            try: c = check_url(r['previewUrl'])
            except Exception as e: c = {'v': 'error', 'why': str(e)[:100]}
            x['apple'] = {'name': f"{r['artistName']} - {r['trackName']}", 'url': r.get('trackViewUrl', ''), 'preview': r['previewUrl'],
                          'sure': score >= 4, 'seconds': round(r.get('trackTimeMillis', 0) / 1000), **c}
        print('APPLE ' + json.dumps(x, ensure_ascii=False), flush=True)

if __name__ == '__main__':
    main()
