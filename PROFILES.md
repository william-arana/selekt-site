# Weekly profiles

Every name in a week's shows (artists, labels, venues, promoters) gets a profile.
Run `python3 scripts/needs_profile.py` to see who still needs one. The Monday job lists them in its pull request,
and the Monday Claude task fills them in, then merges.

## File

`src/content/profiles/<type>/<slug>.md`, where type is `artist`, `label`, `venue` or `promoter` and the slug matches the site's URL.

```
---
name: "Reframe Studios"
type: venue
checked: "2026-12-08"          # the day you researched it
location: ""                   # artists/labels/promoters: city they're based in
neighborhood: "Arts District"  # venues
address: "..."                 # venues: street address, as the venue or ticket page lists it
capacity: ""                   # venues, only if a source states it
founded: ""                    # year, labels/promoters/venues
run_by: ""                     # founders or owners, labels/promoters
links:                         # official only: website, Instagram, Resident Advisor, Bandcamp, SoundCloud, Beatport
  - { label: "Website", url: "https://..." }
sources:                       # every fact above and in the body
  - { label: "Venue site: about page", url: "https://..." }
missing: ["capacity"]          # facts you looked for and couldn't source (not shown on the page)
---
Two to four plain sentences: what they are, their sound, what they're known for, anything LA-specific.
```

## Rules (from SLKT_RULES.md)
- Every fact needs a source in `sources`. Prefer the name's own site, Resident Advisor, Beatport, Bandcamp, Discogs, the venue or ticket page, then established music press.
- Can't source it? Leave the field empty and put its name in `missing`. Never guess. Unknown fields don't show on the page.
- No images. Photos come only from press kits, added by hand.
- Never mention crate or library counts or match scores.
- Common-word names: make sure the source is about the same act (genre, city, the label or promoter on the show).
- Not sure it's the right act at all? Skip the file and list the name in the PR comment instead.
- Write plainly: short sentences, no hype words.
- Stale profiles (checked over 6 months ago): re-check facts and links, update `checked`.
