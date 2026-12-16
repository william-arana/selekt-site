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
address: "..."                 # venues: street address, as the venue or ticket page lists it. Shows on every one of their shows, with a COPY button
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

# Weekly spotlights

Every artist and label on a week's LA lineups gets a spotlight. It sits at the top of their existing page
(/artists/<slug>/, /labels/<slug>/), with their LA show(s) and tickets, the official SoundCloud player
(taken from the profile's SoundCloud link) and their top tracks. It also shows up on This week,
the Artists and Labels tabs, and pinned at the top of the Index. `python3 scripts/needs_profile.py` lists
the spotlights still to write, after the profiles. Write the profile first: the spotlight uses it.

Spotlight = quick and automatic. Feature = the long, hand-made, numbered deep dive (src/content/showcases/,
kind label / artist / promoter). The Monday run never writes features.

## File

`src/content/spotlights/<type>/<slug>.md`, type `artist` or `label`, same slug as the page.

```
---
name: "Bedouin"
type: artist
weeks: ["2026-12-07"]     # the week's Monday ("from" in src/data/this-week.json); add to the list when they come back
standfirst: "One or two plain sentences: who they are and what the LA show is (day, date, venue)."
sources:
  - { label: "19hz.info: Los Angeles event listings", url: "https://19hz.info/eventlisting_LosAngeles.php" }
  - { label: "DICE: <show>, <date>, <venue>", url: "<ticket link from this-week.json>" }
  - { label: "<source for the who-they-are fact>", url: "https://..." }
---
```

- Already has a spotlight from an earlier week? Add this week to `weeks` and rewrite the standfirst for the new show.
- Same rules as profiles: every fact sourced, no guessing, no images, no crate counts or scores, plain words.
- Skipped the profile because you couldn't confirm the act? Skip the spotlight too and say so.
