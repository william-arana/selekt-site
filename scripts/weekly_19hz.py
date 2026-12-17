"""Read 19hz LA listings once, match them against the Selekt list, write this week's picks.

Runs from .github/workflows/weekly.yml every Monday and opens a pull request.
Output has no scores and no crate counts (SLKT_RULES.md, rules 6-7).

Also keeps src/data/la.json: every artist, promoter and venue on the shows we list, so each one
gets a page. New names are listed in the PR. To drop a wrong one, move its name into "ignore".
A listing with a typo or an event name read as an artist ("Bedouin: sagan" is Bedouin's SAGA)
gets a line in "titles": the corrected title is used from then on. Key it by ticket link instead to fix
only that one show (adding its support act, say). "venue_names" does the same for a venue 19hz shortens.
A co-promoter 19hz leaves off (Goldenvoice on some re:frame nights) gets a line in "add_orgs":
{"venue": ..., "match": text in the title, "orgs": [...], "until": last date, "source": url}.
A name on our list that matched the wrong show ("Afterlife Afterparty" isn't Afterlife Records)
gets a line in "not": {"label:afterlife-records": ["Afterlife Afterparty"]}.
A show Will picks by hand goes in "picks" as its ticket link (query string optional): it is always listed
and always an SLKT Pick that week, whatever it scores.
A show Will wants listed but not as a pick goes in "shows" the same way: always listed, never a pick.
A promoter or venue Will likes gets "ours": true in its la.json entry: bold in the weekly names list. It never
lists a show or makes a pick by itself.
A listing with no end time gets a line in "times": {ticket link: "10pm-5am"}, from the ticket page.
The PR also names any show still missing its closing time.
Weeks run Monday to Sunday, Los Angeles time. Each week is archived to src/data/weeks/<monday>.json
(the newsletter pages read these). Running again in the same week overwrites that week's file and keeps
the shows from days already past, so an edit or a re-run never starts a new issue.
"""
import html, json, re, sys, unicodedata, urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = 'https://19hz.info/eventlisting_LosAngeles.php'
# The week is always Monday to Sunday (Los Angeles time). An old day-count argument is ignored.
PICKS = 6

# Names that are everyday words or too short: only count on an exact, case-sensitive hit,
# and the weekly PR still asks for a human check (rule 12).
COMMON = set('push sian regal void hills realize south trick relief exhale ultra trym jam era mood sola anna bec beau vii slash cult kiki colle noir rossi hyden schak samm maz tom omri kream disco exos cid rafael inez anne genesi on martin raw crowd vod sofia saved tidy synthatic andata area isaiah malone friends ede subculture disorder'.split()) | {'and friends'}
GENRE = re.compile(r'techno|house|trance|hard|acid|minimal|progressive|melodic|afro|groove', re.I)
# archive = names only in old Replays / old playlists: low enough that archive names alone never make a pick
PTS = {('artist', 'core'): 40, ('artist', 'followed'): 22, ('artist', 'archive'): 5,
       ('label', 'core'): 30, ('label', 'followed'): 15, ('label', 'archive'): 3}

def ks(x):
    x = x.replace('д', 'a').replace('ø', 'o').replace('Ø', 'O')
    x = unicodedata.normalize('NFKD', x)
    x = ''.join(c for c in x if not unicodedata.combining(c)).lower().replace('&', ' and ')
    return ' ' + re.sub(r'[^a-z0-9]+', ' ', x).strip() + ' '

def text(h):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', h))).strip()

def fetch():
    req = urllib.request.Request(URL, headers={'User-Agent': 'selekt-site weekly digest (credits 19hz.info)'})
    return urllib.request.urlopen(req, timeout=30).read().decode('utf-8', 'ignore')

def parse(s):
    out = []
    for tr in re.findall(r'<tr>(.*?)</tr>', s, flags=re.S):
        tds = re.split(r'<td[^>]*>', tr)[1:]
        if len(tds) < 7: continue
        link = re.search(r"href='([^']+)'", tds[1])
        title_at = text(tds[1])
        title, _, venue = title_at.rpartition(' @ ')
        try:
            d = datetime.strptime(text(tds[6]), '%Y/%m/%d').date()
        except ValueError:
            continue
        when = text(tds[0])
        t = re.search(r'\(([^)]*)\)', when)
        out.append(dict(date=d.isoformat(), time=t.group(1) if t else '', title=title or title_at,
                        venue=re.sub(r'\s*\([^)]*\)\s*$', '', venue), city=(re.search(r'\(([^()]*)\)\s*$', venue) or [None, ''])[1],
                        tags=text(tds[2]), price=text(tds[3]), orgs=text(tds[4]), url=link.group(1) if link else ''))
    return out

JUNK = re.compile(r"\b(tour|presents?|party|afterparty|after party|festival|nights?|rave|nye|new years?|edition|vol|showcase|special guests?|guests?|friends|tba|tbd|more|residency|launch|takeover|open air|brunch|weekend|halloween|christmas|release|birthday|anniversary|day|sessions|experience|live from|series|music|records)\b", re.I)
NO_VENUE = re.compile(r'^(tba|tbd|secret|undisclosed|location tba)', re.I)

def slugify(s):
    s = unicodedata.normalize('NFKD', s.replace('ø', 'o').replace('Ø', 'O'))
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower().replace('&', 'and')
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')

def names_in(title, keep=()):
    """Artist names in a 19hz title: 'Brand: A, B & C', 'A w/ B', 'A - Tour Name'.
    keep: names that contain a separator but are one act ('X & Ivy'); they are never split."""
    keep = [k for k in keep if k in title]
    for i, k in enumerate(keep): title = title.replace(k, f'\x00{i}\x00')
    t = re.sub(r'\s*\((dj set|live|live set|extended set|all night long|open to close|b2b|hybrid|vinyl)[^)]*\)', '', title, flags=re.I)
    t = re.sub(r'\s+["\'\u2018\u201c][^"\'\u2019\u201d]*["\'\u2019\u201d]\s*$', '', t)
    t = re.sub(r'\s+presents:?\s+', ': ', t, count=1, flags=re.I)  # 'Polyamor presents A, B' reads like 'Polyamor: A, B'
    prefix, rest = (t.split(': ', 1) + [''])[:2] if ': ' in t else ('', t)
    if ' - ' in rest: rest = rest.split(' - ', 1)[0]
    parts = re.split(r',\s*|\s+w/\s*|\s+with\s+|\s+&\s+|\s+and\s+|\s+b2b\s+|\s+x\s+|\s+\+\s+|\s+vs\.?\s+', rest, flags=re.I)
    out = []
    for n in [prefix] + parts:
        n = re.sub(r'^(and|&)\s+', '', n.strip(' -–—"\'')).strip()
        if not n or len(n) > 40 or len(n.split()) > 4: continue  # JUNK is checked later, after known names
        out.append(n)
    out = [re.sub(r'\x00(\d+)\x00', lambda m: keep[int(m.group(1))], n) for n in out]
    if not prefix and len(parts) == 1 and out and len(out[0].split()) > 3: return []
    return out

def entities(e, exact, la):
    """Fill e['lineup'] (names in the title), e['promoters'] and e['venue_slug']; add new names to la."""
    new = []
    def known(n):
        return exact.get(ks(n))
    def add(kind, n):
        if n in la['ignore']: return None
        k = slugify(n)
        if not k: return None
        book = la[kind]
        hit = next((s for s, v in book.items() if v['name'].lower() == n.lower()), None)
        if hit: return hit
        while k in book or (kind == 'artists' and ('artist', k) in exact.get('_slugs', set())): k += '-la'
        book[k] = {'name': n, 'first': e['date']}; new.append((kind, n))
        return k
    lineup = []
    for p in e.get('on_list', []):
        lineup.append(dict(p))
    one_act = [v['name'] for v in la['artists'].values() if re.search(r',|\s(&|and|x|b2b|vs\.?|w/|with)\s', v['name'], re.I)]
    for n in names_in(e['title'], one_act):
        p = known(n)
        if p:
            if not any(x['slug'] == p['slug'] and x['type'] == p['type'] for x in lineup):
                lineup.append({'name': p['name'], 'slug': p['slug'], 'type': p['type'], 'as': n})
            else:
                for x in lineup:
                    if x['slug'] == p['slug'] and x['type'] == p['type'] and n != x['name']: x['as'] = n
            continue
        if JUNK.search(n): continue
        k = add('artists', n)
        if k: lineup.append({'name': n, 'slug': k, 'type': 'artist', 'la': True})
    promoters = []
    for o in [x.strip() for x in e['orgs'].split(',') if x.strip()]:
        p = known(o)
        if p:
            promoters.append({'name': o, 'slug': p['slug'], 'type': p['type']})
            if not any(x['slug'] == p['slug'] and x['type'] == p['type'] for x in e.get('on_list', [])):
                e.setdefault('on_list', []).append({'name': p['name'], 'slug': p['slug'], 'type': p['type']})
        else:
            k = add('promoters', o)
            if k: promoters.append({'name': o, 'slug': k, 'type': 'promoter'})
    v = re.sub(r'\s+(indoors|outdoors|inside|outside)$', '', e['venue'].strip(), flags=re.I)  # one page per venue, not per room
    e['venue_slug'] = '' if not v or NO_VENUE.match(v) else add('venues', v) or ''
    e['lineup'] = lineup
    e['promoters'] = promoters
    return new

def load_la():
    f = ROOT / 'src/data/la.json'
    la = json.loads(f.read_text()) if f.exists() else {}
    for k in ('artists', 'promoters', 'venues'): la.setdefault(k, {})
    la.setdefault('ignore', [])
    la.setdefault('titles', {})
    la.setdefault('not', {})
    la.setdefault('add_orgs', [])
    la.setdefault('picks', [])
    la.setdefault('shows', [])
    la.setdefault('times', {})
    la.setdefault('venue_names', {})
    return la

def exact_index(people):
    ex = {}
    for p in people:
        for n in [p['name']] + p['aliases']:
            ex.setdefault(ks(n), p)
    ex['_slugs'] = {(p['type'], p['slug']) for p in people}
    return ex

def prune(la):
    """Drop artists, promoters and venues no archived show points to any more (a show taken off the list).
    Promoters and venues marked "watch" (ones Will follows) or "ours" stay, so their pages wait for their next show."""
    used = set()
    for f in (ROOT / 'src/data/weeks').glob('*.json'):
        for e in json.loads(f.read_text())['events']:
            for r in e.get('lineup', []) + e.get('promoters', []): used.add((r['type'], r['slug']))
            if e.get('venue_slug'): used.add(('venue', e['venue_slug']))
    for kind, t in (('artists', 'artist'), ('promoters', 'promoter'), ('venues', 'venue')):
        for k in [k for k in la[kind] if (t, k) not in used and not (la[kind][k].get('watch') or la[kind][k].get('ours'))]: del la[kind][k]

def archive(week):
    d = ROOT / 'src/data/weeks'; d.mkdir(parents=True, exist_ok=True)
    (d / f"{week['from']}.json").write_text(json.dumps(week, ensure_ascii=False, indent=1))

def main():
    people = json.load(open(ROOT / 'src/data/directory.json'))
    pats = []
    for p in people:
        for n in [p['name']] + p['aliases']:
            core = ks(n).strip()
            if len(core) < 3: continue
            strict = len(core) <= 5 or core in COMMON or core.split()[0] in COMMON
            pats.append((p, n, ks(n), strict))
    today = datetime.now(ZoneInfo('America/Los_Angeles')).date()
    monday = today - timedelta(days=today.weekday()); end = monday + timedelta(days=6)
    events = [e for e in parse(fetch()) if today.isoformat() <= e['date'] <= end.isoformat() and not any(c in e['city'] for c in ('San Diego', 'Santa Barbara'))]
    la = load_la()
    for e in events:
        e['title'] = la['titles'].get(e['url'].split('?')[0]) or la['titles'].get(e['title'], e['title'])
        e['venue'] = la['venue_names'].get(e['venue'], e['venue'])
        for r in la['add_orgs']:
            if r.get('until') and e['date'] > r['until']: continue
            if r['venue'].lower() in e['venue'].lower() and r['match'].lower() in e['title'].lower():
                have = [x.strip().lower() for x in e['orgs'].split(',')]
                for o in r['orgs']:
                    if o.lower() not in have: e['orgs'] = f"{e['orgs']}, {o}" if e['orgs'].strip() else o
    pins = {u.split('?')[0] for u in la['picks']}
    listed = {u.split('?')[0] for u in la['shows']} - pins  # always on the list, never a pick
    times = {u.split('?')[0]: t for u, t in la['times'].items()}
    hits = []
    for e in events:
        link = e['url'].split('?')[0]
        pinned = link in pins
        e['time'] = times.get(link, e['time'])
        hay = ks(e['title'] + ' | ' + e['orgs']); raw = e['title'] + ' | ' + e['orgs']
        found, check = {}, []
        for p, n, k, strict in pats:
            if any(x.lower() in raw.lower() for x in la['not'].get(f"{p['type']}:{p['slug']}", [])): continue
            if re.search(re.escape(n) + r'[\s-]*(inspired|tribute|themed|style)\b', raw, re.I): continue  # a nod to them, not their show
            if k in hay and (not strict or re.search(r'(?<![\w])' + re.escape(n) + r'(?![\w])', raw)):
                found[(p['type'], p['slug'])] = p
                if strict: check.append(p['name'])
        if not pinned and link not in listed and (not found or len(check) == len(found)): continue  # common-word-only hits are too often someone else
        score = sum(PTS.get((p['type'], p['tier']), 0) for p in found.values()) + (10 if GENRE.search(e['tags']) else 0)
        e['on_list'] = [{'name': p['name'], 'slug': p['slug'], 'type': p['type']} for p in
                        sorted(found.values(), key=lambda p: -PTS.get((p['type'], p['tier']), 0))]
        e['check'] = check
        e['_s'] = score
        e['_pin'] = pinned
        e['_list'] = link in listed
        hits.append(e)
    ranked = sorted((e for e in hits if not e['_list']), key=lambda e: -e['_s'])
    top = {id(e) for e in ranked[:PICKS] if e['_s'] >= 40}
    for e in hits:
        e['pick'] = id(e) in top or e['_pin']
    hits.sort(key=lambda e: (e['date'], e['time']))
    ex, new = exact_index(people), []
    for e in hits:
        new += entities(e, ex, la)
    # Same week already archived (a re-run or an edit)? Keep its shows from days already past; 19hz drops those.
    old = ROOT / 'src/data/weeks' / f"{monday.isoformat()}.json"
    past = [e for e in json.loads(old.read_text())['events'] if e['date'] < today.isoformat()] if old.exists() else []
    week = {'from': monday.isoformat(), 'to': end.isoformat(), 'listings_read': len(events),
            'events': past + [{k: v for k, v in e.items() if k not in ('_s', '_pin', '_list')} for e in hits]}
    (ROOT / 'src/data/this-week.json').write_text(json.dumps(week, ensure_ascii=False, indent=1))
    (ROOT / 'src/data/la.json').write_text(json.dumps(la, ensure_ascii=False, indent=1))
    archive(week)
    prune(la)
    (ROOT / 'src/data/la.json').write_text(json.dumps(la, ensure_ascii=False, indent=1))
    print(f"{len(events)} listings, {len(hits)} on the list, {len(top)} picks")
    for e in hits:
        flag = 'PICK ' if e['pick'] else '     '
        print(flag, e['date'], e['title'][:60], '->', ', '.join(x['name'] for x in e['on_list']), ('CHECK: ' + ', '.join(e['check'])) if e['check'] else '')
    open_end = [e for e in hits if '-' not in e['time']]
    if open_end:
        print('\nNo closing time on 19hz. Check the ticket page and add it to "times" in src/data/la.json:')
        for e in open_end: print(f"  {e['date']} {e['time'] or 'no time'}  {e['title'][:60]}  {e['url']}")
    if new:
        print(f"\nNew pages ({len(new)}). Wrong one? Move its name into \"ignore\" in src/data/la.json:")
        for kind, n in new: print(f"  {kind[:-1]:9} {n}")

if __name__ == '__main__':
    main()
