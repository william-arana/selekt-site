"""Gather what a show page needs for every artist on this week's lineups: top tracks on Deezer
(each with a play flag from scripts/preview_check.py),
plus latest releases for artists who aren't on our list yet (ours come from releases.json).

    python3 scripts/fetch_show_data.py [CACHE_DIR]

Writes src/data/shows.json. Runs after weekly_19hz.py in the Monday job.
Artists we can't match with confidence are left out (the page just shows their name).
"""
import json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_releases as fr  # same Deezer client, cache and matching rules
from preview_check import Checker  # decides which 30 s previews get a play button

ROOT = fr.ROOT
OUT = ROOT / 'src/data/shows.json'

# Words that describe a version, not a person: "Extended Mix", "Radio Edit", "Percussion Edit" stay.
VERSION_WORDS = {'extended', 'original', 'radio', 'club', 'short', 'long', 'vip', 'instrumental', 'dub', 'acapella',
                 'a', 'cappella', 'mixed', 'percussion', 'edit', 'version', 'mix', 'remix', 'remixed', 'rework',
                 'reprise', 'live', 'remaster', 'remastered', 'mono', 'stereo', 'deluxe', 'special', 'alternate',
                 'alt', 'single', 'album', 'full', 'length', 'piano', 'acoustic', 'techno', 'house', 'peak', 'time',
                 'afterhours', 'after', 'hours', 'night', 'day', 'sunrise', 'sunset', 'beat', 'tool', 'the', 'and'}
REMIX_RE = re.compile(r'^(.*?)\s*\b(remix|rmx|re-?edit|edit|rework|re-?work|bootleg|flip|dub|version|mix|remode)\b', re.I)

def remixer(title):
    """The name credited for a remix in the title, e.g. 'Aeroplane' in 'Armaghetton (Aeroplane Remix)', else None."""
    parts = re.findall(r'[\(\[]([^\)\]]+)[\)\]]', title)
    if ' - ' in title: parts.append(title.split(' - ', 1)[1])
    for part in parts:
        m = REMIX_RE.match(part.strip())
        # "(Charles D Epic Mix)" is Charles D's remix too: a name before "Mix" counts, version words don't
        if not m or not re.search(r'remix|rmx|re-?edit|rework|re-?work|bootleg|flip|remode|\bmix\b', part, re.I):
            continue
        who = re.sub(r'\b(extended|original|radio|club|vip|dub|instrumental)\b', ' ', m.group(1), flags=re.I).strip(' -,&')
        words = [w for w in re.findall(r"[A-Za-z0-9']+", who.lower())]
        if who and any(w not in VERSION_WORDS for w in words):
            return who
    return None

def theirs(t, artist_id, names):
    """SLKT rule: an artist's list only has tracks where they're the main artist, or their own remix of
    someone else's track. Features and other people's remixes go on those people's pages."""
    title = t.get('title', '')
    who = remixer(title)
    if who:
        return any(n and n in fr.norm(who) for n in map(fr.norm, names))
    return t.get('artist', {}).get('id') == artist_id

def base_title(title):
    """'The Answer (ASOT 1300)' and 'The Answer (Mixed)' are the same track."""
    return fr.norm(re.sub(r'[\(\[].*?[\)\]]', ' ', title.split(' - ')[0]))

APPLE = json.loads((ROOT / 'src/data/apple_previews.json').read_text()) if (ROOT / 'src/data/apple_previews.json').exists() else {'tracks': {}}
OWN = json.loads((ROOT / 'src/data/own_clips.json').read_text()) if (ROOT / 'src/data/own_clips.json').exists() else {'tracks': {}}
# Tracks Will picks by hand for an artist's show page and spotlight (src/data/pinned_tracks.json): listed first.
PINNED = json.loads((ROOT / 'src/data/pinned_tracks.json').read_text()).get('artists', {}) if (ROOT / 'src/data/pinned_tracks.json').exists() else {}

def top_tracks(artist_id, names, checker, n=5, pinned=(), slug=''):
    out = []
    pinset = {str(i) for i in pinned}
    pins = [t for t in (fr.get(f'track/{i}') for i in pinned) if t.get('id')]  # Will's hand picks go first
    top = [] if slug in fr.ALBUMS else fr.get(f'artist/{artist_id}/top?limit=25').get('data', [])  # mixed-up profile: hand picks only
    for t in pins + top:
        tid = str(t.get('id'))
        if tid not in pinset and not theirs(t, artist_id, names) and tid not in APPLE['tracks']: continue  # Will's approvals stay
        # one version per track: keep the first, unless a later one has a preview Will approved (a hand pick always stays)
        same = next((x for x in out if base_title(x['title']) == base_title(t.get('title', ''))), None)
        if same:
            sid = str(same['id'])
            if tid in APPLE['tracks'] and sid not in APPLE['tracks'] and sid not in pinset: out.remove(same)
            else: continue
        by = ', '.join(c['name'] for c in t.get('contributors', [])[:3]) or names[0]
        out.append({'id': t.get('id'), 'title': t.get('title', ''), 'link': t.get('link', ''),
                    'album': t.get('album', {}).get('title', ''), 'cover': t.get('album', {}).get('cover_medium', ''),
                    'with': [c['name'] for c in t.get('contributors', []) if c.get('id') != artist_id and c.get('name', '').strip().lower() not in {n.lower() for n in names}][:3],
                    'play': checker.playable(t.get('id'), t.get('title', ''), by)})
        if len(out) == n: break
    return out

def main():
    people = json.loads((ROOT / 'src/data/directory.json').read_text())
    by_slug = {(p['type'], p['slug']): p for p in people}
    dir_labels = {fr.lnorm(n) for p in people if p['type'] == 'label' for n in [p['name']] + p['aliases']}
    week = json.loads((ROOT / 'src/data/this-week.json').read_text())
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    out = {}
    todo = {}
    checker = Checker()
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
            if slug in old and slug not in fr.OVERRIDE: out[slug] = old[slug]  # keep what we had (not if Will turned it off)
            continue
        how, rel = got
        entry = {'deezer': c.get('link', ''), 'match': how, 'top': top_tracks(c['id'], [p['name']] + p.get('aliases', []), checker, pinned=PINNED.get(slug, []), slug=slug)}
        if loose:
            for x in rel: x.pop('upc', None)
            entry['releases'] = rel
        out[slug] = entry
        print(f"{'ok ' if not loose else 'la '} {p['name']}: {len(entry['top'])} tracks ({how})")
    # keep older shows' data so archived show pages still have it
    for k, v in old.items():
        if k in fr.OVERRIDE and not fr.OVERRIDE[k]: continue  # a match Will turned off goes everywhere
        out.setdefault(k, v)
    # a track Will blocks after it was published loses its play button on every page, old shows too;
    # an Apple preview Will approved plays instead of Deezer's
    for v in out.values():
        for t in v.get('top', []):
            k = str(t.get('id'))
            if k in checker.blocked: t['play'] = False
            if k in APPLE['tracks']: t.update(play=True, apple=APPLE['tracks'][k]['preview'], apple_url=APPLE['tracks'][k]['url'])
            if k in OWN['tracks']: t.update(play=True, clip=OWN['tracks'][k]['clip'])  # Will's own clip beats both
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=0))
    checker.save()
    (ROOT / '.cache').mkdir(exist_ok=True)
    (ROOT / '.cache' / 'previews.md').write_text(checker.report())
    (ROOT / '.cache' / 'previews_new.json').write_text(json.dumps(checker.new_passes(), ensure_ascii=False))
    print(checker.report().splitlines()[0])
    missing = [r['name'] for s, r in todo.items() if s not in out]
    print(f"Show pages: {len(todo) - len(missing)} of {len(todo)} lineup artists matched" + (f"; no match: {', '.join(missing)}" if missing else ''))

if __name__ == '__main__':
    main()
