# Selekt Collection

LA shows, label showcases, and the artists and labels we follow.

Built with [Astro](https://astro.build). Deploys to GitHub Pages on every push to `main`.

## How it runs

| What | Where | When |
|---|---|---|
| This week in LA + newsletter | `src/data/this-week.json`, archived in `src/data/weeks/` (each issue at `/weeks/<id>/`, listed on `/newsletters/`, newest on the homepage), written by `scripts/weekly_19hz.py` | Every Monday, a GitHub Action opens a pull request. Review it, merge it, and it publishes. |
| Artists + labels | `src/data/directory.json`, written by `scripts/export_public.py` from the private thesaurus | Whenever the thesaurus changes |
| Label showcases | One Markdown file each in `src/content/showcases/` | Whenever a post is ready |
| Profiles (about, basics, links) for every artist, label, venue and promoter in the week | `src/content/profiles/<type>/<slug>.md`, see [`PROFILES.md`](PROFILES.md) | Every Monday, a Claude task fills the names the weekly PR lists, then merges |

## Writing a label showcase

Copy `src/content/showcases/transition.md`, rename it to the label's slug, and fill in the frontmatter and body.
Set `code` to the label's catalog prefix (`TRSN` for Transition). It shows as `[TRSN]` on the page, in the labels list and on the link preview.
The folder opens fine as an Obsidian vault.

## Rules

Read [`SLKT_RULES.md`](SLKT_RULES.md) before publishing. The short version:
- Images only from official press kits, credited.
- Crate counts and match scores never go in this repo or on the site.
- No guessing. Unknown facts stay off the page and go on the to-do list (`scripts/todo.py`, shown on the weekly review sheet).

## Local

```
npm install
npm run dev
```

## Domain

Live at https://selektcollection.com (GitHub Pages, custom domain set in Settings → Pages, DNS on Cloudflare).
`public/CNAME` holds the domain; `astro.config.mjs` has `site` set to it and `base: '/'`.

## Brand assets

`scripts/make_brand.py` draws every icon and link-preview image from the mark (`public/brand/slkt-zigzag.png`):

| File | Used for |
|---|---|
| `public/favicon.ico`, `public/favicon.png` | Browser tab |
| `public/icons/apple-touch-icon.png` | iPhone / iPad home screen |
| `public/icons/icon-192.png`, `icon-512.png`, `icon-maskable-512.png` | Android home screen (`site.webmanifest`) |
| `public/icons/icon-1024.png` | App Store / master icon |
| `public/icons/macos-1024.png`, `slkt.icns` | Mac app |
| `public/icons/slkt-windows.ico` | Windows app |
| `public/og/*.png` | Link previews (iMessage, Instagram DMs, X, Slack). One per page; showcases get their own |
| `public/brand/github-social-preview.png` | GitHub repo preview (Settings → Social preview) |

New showcase? Re-run the script and it makes that page's preview too:
`python3 scripts/make_brand.py FONT_DIR` (fonts from npm `@fontsource/inter-tight`, `@fontsource/silkscreen`, `@fontsource/ibm-plex-mono`).
