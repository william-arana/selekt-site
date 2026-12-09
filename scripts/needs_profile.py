"""List every artist, label, venue and promoter in this week's shows that has no profile yet
(or one last checked over 6 months ago), then every artist and label that still needs this week's spotlight.

    python3 scripts/needs_profile.py [WEEK_JSON] [--json]

Reads src/data/this-week.json by default. A profile is src/content/profiles/<type>/<slug>.md.
Artists with a hand-written bio (src/content/bios/<slug>.md) count as covered.
A spotlight is src/content/spotlights/<type>/<slug>.md whose `weeks` includes this week (the week's "from" date).
The Monday job puts this list in the pull request; the Monday Claude task fills it (PROFILES.md).
"""
import datetime, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
args = [a for a in sys.argv[1:] if not a.startswith('--')]
week = json.loads(Path(args[0] if args else ROOT / 'src/data/this-week.json').read_text())
STALE = (datetime.date.today() - datetime.timedelta(days=183)).isoformat()

def checked(f):
    m = re.search(r'^checked:\s*"?(\d{4}-\d{2}-\d{2})', f.read_text(), re.M)
    return m.group(1) if m else ''

todo, seen = [], set()
for e in week['events']:
    refs = (e.get('on_list') or []) + (e.get('lineup') or []) + (e.get('promoters') or [])
    if e.get('venue_slug'):
        refs.append({'name': re.sub(r'\s+(indoors|outdoors|inside|outside)$', '', e['venue'], flags=re.I), 'slug': e['venue_slug'], 'type': 'venue'})
    for r in refs:
        k = (r['type'], r['slug'])
        if k in seen: continue
        seen.add(k)
        f = ROOT / 'src/content/profiles' / r['type'] / f"{r['slug']}.md"
        if r['type'] == 'artist' and (ROOT / 'src/content/bios' / f"{r['slug']}.md").exists(): continue
        if f.exists() and checked(f) >= STALE: continue
        todo.append({'type': r['type'], 'slug': r['slug'], 'name': r['name'], 'why': 'stale' if f.exists() else 'new',
                     'show': f"{e['date']} · {e['title']} @ {e['venue']}", 'tickets': e.get('url', '')})

# Spotlights: every artist and label on this week's lineups, once each.
week_id = week['from']
spots, sseen = [], set()
for e in week['events']:
    for r in (e.get('lineup') or []) + (e.get('on_list') or []):
        if r['type'] not in ('artist', 'label'): continue
        k = (r['type'], r['slug'])
        if k in sseen: continue
        sseen.add(k)
        f = ROOT / 'src/content/spotlights' / r['type'] / f"{r['slug']}.md"
        if f.exists() and re.search(r'^weeks:.*"' + re.escape(week_id) + '"', f.read_text(), re.M): continue
        spots.append({'type': r['type'], 'slug': r['slug'], 'name': r['name'], 'why': 'add this week' if f.exists() else 'new',
                      'show': f"{e['date']} · {e['title']} @ {e['venue']}", 'tickets': e.get('url', '')})

if '--json' in sys.argv:
    print(json.dumps({'profiles': todo, 'spotlights': spots, 'week': week_id}, indent=1))
else:
    print(f"{len(todo)} names need a profile" + (':' if todo else '.'))
    for t in todo: print(f"  {t['type']:<9} {t['slug']:<32} {t['name']}  ({t['why']})")
    print(f"{len(spots)} spotlights to write for the week of {week_id}" + (':' if spots else '.'))
    for t in spots: print(f"  {t['type']:<9} {t['slug']:<32} {t['name']}  ({t['why']})")
