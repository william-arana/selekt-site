"""Bill's weekly shopping list: the tracks featured this week that aren't in his library yet.

    python3 scripts/shopping_list.py        # prints plain text (goes in the Monday pull request)

Covers what the homepage cards and their artist and label pages show this week:
artists on the Selekt list playing this week (their top tracks + latest release) and labels on the
list (their latest 3 releases). Skips tracks Bill already has: the clips on artist bios
(src/content/bios, cut from his DJ library) and anything in his library index (scripts/library.idx, needs
the LIBRARY_SALT secret): the same version is skipped, another version is kept and marked.
Starts with the reminder to review 19hz.
"""
import base64, json, os, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import libkeys

ROOT = Path(__file__).resolve().parent.parent
HZ = 'https://19hz.info/eventlisting_LosAngeles.php'

def load(p):
    return json.loads((ROOT / p).read_text())

def base(t):
    t = re.sub(r'[\(\[].*?[\)\]]', ' ', t.lower())
    t = re.sub(r'\b(feat|ft)\b.*$', '', t)
    return re.sub(r'[^a-z0-9]+', '', t)

def lnorm(s):  # same as findLabel in src/lib/people.ts
    s = re.sub(r'\(.*?\)', ' ', s.lower())
    s = re.sub(r'\b(records?|recordings?|music|rec|recs|rcrds|limited|ltd|llc|inc|gmbh|imprint|label|uk|us)\b', ' ', s)
    return re.sub(r'[^a-z0-9]+', '', s)

def anorm(s):
    return re.sub(r'[^a-z0-9]+', '', s.lower())

def owned():
    """base title -> artist names, for every bio clip (a title alone isn't enough: Don't Cha vs Dontcha)."""
    have = {}
    for f in (ROOT / 'src/content/bios').glob('*.md'):
        text = f.read_text()
        m = re.search(r'^tracks:\s*(\[.*\])\s*$', text, re.M)
        bio = re.search(r'^name:\s*"?(.*?)"?\s*$', text, re.M)
        for t in json.loads(m.group(1)) if m else []:
            names = {anorm(x) for x in re.split(r',|&| x ', t.get('by', ''))} | ({anorm(bio.group(1))} if bio else set())
            have.setdefault(base(t['title']), set()).update(names - {''})
    return have

def library():
    """Bill's library fingerprints, or None without the key (then only bio clips count as owned)."""
    salt, f = os.environ.get('LIBRARY_SALT', '').strip(), ROOT / 'scripts' / 'library.idx'
    if not salt or not f.exists(): return None
    raw = base64.b64decode(f.read_text().strip())
    return salt, {raw[i:i + 4] for i in range(0, len(raw), 4)}

def in_library(lib, names, title):
    """'same' if he has this version, 'other' if he has another version, else None."""
    if not lib: return None
    salt, fp = lib
    toks = {libkeys.who(n) for n in names if libkeys.who(n)}
    if any(libkeys.h(salt, f'v:{t}|{libkeys.vkey(title)}') in fp for t in toks): return 'same'
    if any(libkeys.h(salt, f'a:{t}|{libkeys.base(title)}') in fp for t in toks): return 'other'
    return None

def main():
    week = load('src/data/this-week.json')
    shows = load('src/data/shows.json')
    releases = load('src/data/releases.json')
    people = load('src/data/directory.json')
    names = {p['slug']: p['name'] for p in people}
    have = owned()
    lib = library()
    artists, labels = {}, {}
    for e in sorted(week['events'], key=lambda e: e['date']):
        for r in e.get('on_list', []):
            (artists if r['type'] == 'artist' else labels if r['type'] == 'label' else {}).setdefault(r['slug'], r['name'])

    lines = [f'[ ] Review 19hz for this week: {HZ}', '', 'TO BUY: featured on the site this week, not in your library yet', '']
    listed = set()
    apple = load('src/data/apple_previews.json')['releases'] if (ROOT / 'src/data/apple_previews.json').exists() else {}
    picked = {t: v['title'] for l in apple.values() for t, v in l.items()}  # release -> the version Bill picked
    def add(who, title, extra='', also=()):
        k = (who.lower(), base(title))
        mine = have.get(k[1], set()) & {anorm(n) for n in (who, *also)}
        if not k[1] or mine or k in listed: return None
        listed.add(k)
        found = max((in_library(lib, (who, *also), t.strip()) or '' for t in title.split(' / ')), key=len) or None
        if found == 'same': return None
        if found == 'other': extra += '  (you have another version)'
        pick = picked.get(title)
        if pick and base(pick) == base(title) and pick != title: extra += f'  -> get the {pick[pick.find("(") + 1:pick.rfind(")")] or pick}'
        return f'[ ] {title}{extra}'

    for slug, name in artists.items():
        out = []
        for t in shows.get(slug, {}).get('top', []):
            w = [x for x in t.get('with', []) if x != name]
            line = add(name, t['title'], f"  (with {', '.join(w)})" if w else '', w)
            if line: out.append(line)
        own = sorted(releases.get(slug, []), key=lambda x: x.get('date', ''), reverse=True)
        if own:
            x = own[0]
            line = add(name, x['title'], f"  ({x.get('type', 'Release')}, {x.get('label', '')}, {x.get('date', '')}) latest release".replace(', ,', ','))
            if line: out.append(line)
        if out: lines += [name] + ['  ' + l for l in out] + ['']

    for slug, name in labels.items():
        lp = next((p for p in people if p['type'] == 'label' and p['slug'] == slug), {'name': name, 'aliases': []})
        keys = {lnorm(n) for n in [lp['name']] + lp.get('aliases', [])}
        rel = []
        for aslug, rs in releases.items():
            for x in rs:
                if lnorm(x.get('label', '')) in keys and not any(q['title'] == x['title'] for q in rel):
                    rel.append({**x, 'by': names.get(aslug, aslug)})
        rel.sort(key=lambda x: x.get('date', ''), reverse=True)
        out = []
        for x in rel:  # newest 3 not already listed under an artist, like the label card
            if len(out) == 3: break
            l = add(x['by'], x['title'], f"  ({x['by']}, {x.get('type', 'Release')}, {x.get('date', '')})")
            if l: out.append(l)
        if out: lines += [f'{name} (label)'] + ['  ' + l for l in out] + ['']

    if len(lines) == 4:
        lines.append('Nothing new: you have everything featured this week.')
    print('\n'.join(lines).rstrip())

if __name__ == '__main__':
    main()
