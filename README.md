# Selekt Collection

LA shows, label showcases, and the artists and labels we follow.

Built with [Astro](https://astro.build). Deploys to GitHub Pages on every push to `main`.

## How it runs

| What | Where | When |
|---|---|---|
| This week in LA | `src/data/this-week.json`, written by `scripts/weekly_19hz.py` | Every Monday, a GitHub Action opens a pull request. Review it, merge it, and it publishes. |
| Artists + labels | `src/data/directory.json`, written by `scripts/export_public.py` from the private thesaurus | Whenever the thesaurus changes |
| Label showcases | One Markdown file each in `src/content/showcases/` | Whenever a post is ready |

## Writing a label showcase

Copy `src/content/showcases/transition.md`, rename it to the label's slug, and fill in the frontmatter and body.
The folder opens fine as an Obsidian vault.

## Rules

Read [`SLKT_RULES.md`](SLKT_RULES.md) before publishing. The short version:
- Images only from official press kits, credited.
- Crate counts and match scores never go in this repo or on the site.
- No guessing. Unknown facts get a `[ Confirm before publishing ]` placeholder.

## Local

```
npm install
npm run dev
```

## Custom domain (later)

1. Add `public/CNAME` with the domain.
2. In `astro.config.mjs`, set `site` to the domain and `base` to `'/'`.
3. Point the domain's DNS at GitHub Pages and turn on HTTPS in Settings → Pages.
