"""Will's to-do list for the site: everything only he can fill in. Nothing here ever shows on a public page.

    python3 scripts/todo.py      # prints one item per line

Sources: "todo" notes, a missing take or a missing press photo in features (src/content/showcases/), [ bracketed notes ]
left in any content file, this week's dead SoundCloud links, shows with no address or closing time yet,
and hand-added items in data/todo.json. Feeds the weekly review sheet (scripts/review_sheet.py).
"""
import json, re, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
C = ROOT / 'src/content'

def sc_dead(url):
    u = re.sub(r'//(www|m)\.', '//', url.replace('http:', 'https:')).rstrip('/')
    try:
        urllib.request.urlopen('https://soundcloud.com/oembed?format=json&url=' + urllib.parse.quote(u, safe=''), timeout=8)
    except urllib.error.HTTPError as e: return e.code == 404
    except Exception: pass
    return False

def items():
    out = []
    f = ROOT / 'data/todo.json'
    if f.exists(): out += json.loads(f.read_text())['items']
    for f in sorted((C / 'showcases').glob('*.md')):
        s = f.read_text(); name = re.search(r'^title: "?(.+?)"?$', s, re.M).group(1)
        m = re.search(r'^todo: (\[.*\])$', s, re.M)
        if m: out += [f'{name} feature: {x}' for x in json.loads(m.group(1))]
        if re.search(r'^take: ""$', s, re.M): out.append(f'{name} feature: write the SLKT take (two or three lines in your voice)')
        if re.search(r'^photo: \{ src: ""', s, re.M): out.append(f'{name} feature: add a press photo from their press kit, with the photographer credit')
    for f in sorted(C.rglob('*.md')):  # a note someone left in the text itself
        body = f.read_text().split('\n---', 1)[-1]
        out += [f'{f.relative_to(C)}: {x}' for x in re.findall(r'\[ ([^\]]+) \](?!\()', body)]
    week = json.loads((ROOT / 'src/data/this-week.json').read_text()); seen = set()
    for e in week['events']:
        p = C / f"profiles/venue/{e.get('venue_slug') or '-'}.md"
        if not e.get('address') and not (p.exists() and re.search(r'^address: ".+"', p.read_text(), re.M)):
            out.append(f"{e['date'][5:].replace('-', '.')} {e['title']}: add the address once it's announced")
        if '-' not in e['time']: out.append(f"{e['date'][5:].replace('-', '.')} {e['title']}: find the closing time")
        for r in e.get('lineup', []) + e.get('promoters', []):
            p = C / f"profiles/{r['type']}/{r['slug']}.md"
            if p in seen or not p.exists(): continue
            seen.add(p); m = re.search(r'^  - \{[^}]*url: "(https?://[^"]*soundcloud\.com[^"]*)"', p.read_text().split('sources:')[0], re.M)
            if m and sc_dead(m.group(1)): out.append(f"{r['name']}: SoundCloud link is dead, find the right one")
    return out

if __name__ == '__main__':
    print('\n'.join(items()) or 'Nothing to do.')
