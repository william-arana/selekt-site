# SLKT site rules

These apply to every page, post, email and automated draft on the Selekt Collection site.

## Images
1. Artist and label photos come only from official press kits (EPKs), with the photographer credited. Credit line: show at venue, date · Photo: @photographer, courtesy of promoter (and its series if it has one: "courtesy of Framework/re:frame" for photos from re:frame nights).
2. Cover art comes from the official store page of that release (the label's Bandcamp, Apple Music, Deezer), shown next to a link back to it. Audio only through official Bandcamp, Beatport or SoundCloud embeds, Will's own clips, or Deezer's and Apple Music's official 30-second previews (rules below).
3. Photos Will takes himself are fine.
4. Never use images pulled from Instagram, Google Images, other publications or fan pages.
5. No press photo? Use type and color blocks. Never fill the slot with a found image.

## What stays private
6. Library and crate counts (tracks owned per artist or label) are never shown. They are used only to rank.
7. The internal match score is never shown. The public label is "SLKT Pick" / "[SLKT] Picks".
8. Track lists mix the label's or artist's best-known tracks with picks from the library, and never say which came from where.

## Facts
9. Every fact in a post needs a source listed at the bottom of the post.
10. If a fact can't be found (for example who runs a label), leave it off the page and add it to Will's to-do list (a feature's `todo` field, or `data/todo.json`). Never guess, and never put a note to Will or an empty placeholder on a public page.
11. Event listings come from 19hz.info, read once a week, credited and linked on every listing page and email.
12. Common-word names (Ultra, Rossi, Hills, Malone...) need a manual check before they count as a match.

## Email
13. Emails follow the site style: oxblood #4B1013 header, black or oxblood bar, dark #120A0A body.
14. Every email has a working unsubscribe link, a "manage who you follow" link and a mailing address.

## Previews
15. A Deezer preview gets a play button only if it passes `scripts/preview_check.py` (steady groove, or it catches a drop with 40%+ of the clip after it) and isn't on Will's blocklist (`src/data/preview_blocklist.json`). Anything else stays in the list with an empty play spot and its store link.
16. Every Monday PR lists the week's new playable previews. Will listens; any he rejects go on the blocklist and never play anywhere on the site.
17. An artist's track list only has tracks where they're the main artist, or their own remix of someone else's track. Features and other people's remixes go on those people's pages.
18. Will's own clips (cut to the drop) come before store previews.
19. Apple Music previews play only when Will approves them by ear (`src/data/apple_previews.json`). They're tried for tracks whose Deezer preview fails or is blocked, and for label releases.
20. One version per track in a card (no "Mixed" and "ASOT" of the same song), and no track or release repeated across cards on a page. On label cards, remixes are preferred.
