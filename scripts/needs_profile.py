"""List every artist, label, venue and promoter in this week's shows that has no profile yet
(or one last checked over 6 months ago).

    python3 scripts/needs_profile.py [WEEK_JSON] [--json]

Reads src/data/this-week.json by default. A profile is src/content/profiles/<type>/<slug>.md.
Artists with a hand-written bio (src/content/bios/<slug>.md) count as covered.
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

if '--json' in sys.argv:
    print(json.dumps(todo, indent=1))
else:
    print(f"{len(todo)} names need a profile" + (':' if todo else '.'))
    for t in todo: print(f"  {t['type']:<9} {t['slug']:<32} {t['name']}  ({t['why']})")
