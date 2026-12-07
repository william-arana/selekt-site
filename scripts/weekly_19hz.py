"""Read 19hz LA listings once, match them against the Selekt list, write this week's picks.

Runs from .github/workflows/weekly.yml every Monday and opens a pull request.
Output has no scores and no crate counts (SLKT_RULES.md, rules 6-7).
"""
import html, json, re, sys, unicodedata, urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = 'https://19hz.info/eventlisting_LosAngeles.php'
DAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 9
PICKS = 6

# Names that are everyday words or too short: only count on an exact, case-sensitive hit,
# and the weekly PR still asks for a human check (rule 12).
COMMON = set('push sian regal void hills realize south trick relief exhale ultra trym jam era mood sola anna bec beau vii slash cult kiki colle noir rossi hyden schak samm maz tom omri kream disco exos cid rafael inez anne genesi on martin raw crowd vod sofia saved tidy synthatic andata area isaiah malone friends ede subculture disorder'.split())
GENRE = re.compile(r'techno|house|trance|hard|acid|minimal|progressive|melodic|afro|groove', re.I)
PTS = {('artist', 'core'): 40, ('artist', 'followed'): 22, ('label', 'core'): 30, ('label', 'followed'): 15}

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

def main():
    people = json.load(open(ROOT / 'src/data/directory.json'))
    pats = []
    for p in people:
        for n in [p['name']] + p['aliases']:
            core = ks(n).strip()
            if len(core) < 3: continue
            strict = len(core) <= 5 or core in COMMON or core.split()[0] in COMMON
            pats.append((p, n, ks(n), strict))
    today = date.today(); end = today + timedelta(days=DAYS)
    events = [e for e in parse(fetch()) if today.isoformat() <= e['date'] <= end.isoformat() and not any(c in e['city'] for c in ('San Diego', 'Santa Barbara'))]
    hits = []
    for e in events:
        hay = ks(e['title'] + ' | ' + e['orgs']); raw = e['title'] + ' | ' + e['orgs']
        found, check = {}, []
        for p, n, k, strict in pats:
            if k in hay and (not strict or re.search(r'(?<![\w])' + re.escape(n) + r'(?![\w])', raw)):
                found[(p['type'], p['slug'])] = p
                if strict: check.append(p['name'])
        if not found or len(check) == len(found): continue  # common-word-only hits are too often someone else
        score = sum(PTS.get((p['type'], p['tier']), 0) for p in found.values()) + (10 if GENRE.search(e['tags']) else 0)
        e['on_list'] = [{'name': p['name'], 'slug': p['slug'], 'type': p['type']} for p in
                        sorted(found.values(), key=lambda p: -PTS.get((p['type'], p['tier']), 0))]
        e['check'] = check
        e['_s'] = score
        hits.append(e)
    ranked = sorted(hits, key=lambda e: -e['_s'])
    top = {id(e) for e in ranked[:PICKS] if e['_s'] >= 40}
    for e in hits:
        e['pick'] = id(e) in top
    hits.sort(key=lambda e: (e['date'], e['time']))
    week = {'from': today.isoformat(), 'to': end.isoformat(), 'listings_read': len(events),
            'events': [{k: v for k, v in e.items() if k != '_s'} for e in hits]}
    (ROOT / 'src/data/this-week.json').write_text(json.dumps(week, ensure_ascii=False, indent=1))
    print(f"{len(events)} listings, {len(hits)} on the list, {len(top)} picks")
    for e in hits:
        flag = 'PICK ' if e['pick'] else '     '
        print(flag, e['date'], e['title'][:60], '->', ', '.join(x['name'] for x in e['on_list']), ('CHECK: ' + ', '.join(e['check'])) if e['check'] else '')

if __name__ == '__main__':
    main()
