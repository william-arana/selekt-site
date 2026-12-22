"""SLKT Weekly email: built from src/data/weeks/<id>.json, the same data as the site's /weeks/ pages.

Every link is the real address (no tracking or redirect wrappers), so tapping one opens the page
straight away in any mail app.

  python scripts/newsletter.py --out issue.html        # write the email to a file to look at
  python scripts/newsletter.py --send                  # send the newest week through Resend
  python scripts/newsletter.py --week 2026-12-07 --send
  python scripts/newsletter.py --site-dir dist         # dist/email/issues/<id>.html + latest.json

Sending needs RESEND_API_KEY and SENDER_EMAIL (Will's address, kept out of this public repo).
With RESEND_SEGMENT_ID it goes out as a Resend broadcast to everyone signed up (named
slkt-weekly-<id>, sent once per week; Resend fills in each reader's unsubscribe link). Without it,
it's a test send to NEWSLETTER_TO (comma-separated, default SENDER_EMAIL).
--site-dir writes the issue for the signup worker (workers/signup), which sends this week's
issue to anyone who signs up after Monday's broadcast went out. MAILING_ADDRESS goes in the footer.
"""
import argparse, html, json, os, re, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEEKS = ROOT / 'src' / 'data' / 'weeks'
SITE = 'https://selektcollection.com'
DIR = {'label': 'labels', 'artist': 'artists', 'promoter': 'promoters', 'venue': 'venues'}
MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
DAYS = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY']
e_ = lambda s: html.escape(str(s or ''), quote=True)


def week_ids():
    return sorted((p.stem for p in WEEKS.glob('*.json')), reverse=True)  # newest first, like src/lib/la.ts


def dates(w):
    _, m1, d1 = map(int, w['from'].split('-')); _, m2, d2 = map(int, w['to'].split('-'))
    return f'{MON[m1-1]} {d1}–{d2}' if m1 == m2 else f'{MON[m1-1]} {d1} – {MON[m2-1]} {d2}'


def weekday(iso):
    import datetime
    return DAYS[datetime.date.fromisoformat(iso).weekday()]


def dot(iso):
    return f'{iso[5:7]}.{iso[8:10]}'


def page(r):
    return f"{SITE}/{DIR.get(r['type'], 'artists')}/{r['slug']}/"


def a(href, text, style):
    # Links to our own site get ?ref=slkt-weekly so GoatCounter shows newsletter readers as their own source.
    if href.startswith(SITE): href += ('&' if '?' in href else '?') + 'ref=slkt-weekly'
    return f'<a href="{e_(href)}" style="{style}">{e_(text)}</a>'


def wrap_page(inner, bg, scheme, title):
    # A whole page with no margin and the background on <body>, so the color runs to the screen edges
    # instead of sitting in a white frame the mail app adds around a bare table.
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta name="color-scheme" content="{scheme}"><meta name="supported-color-schemes" content="{scheme}">'
            f'<title>{e_(title)}</title><style>html,body{{margin:0!important;padding:0!important;background:{bg};-webkit-text-size-adjust:100%;text-size-adjust:100%}}'
            'img{max-width:100%;height:auto}</style></head>'
            f'<body style="margin:0;padding:0;background:{bg}" bgcolor="{bg}">{inner}</body></html>')


def org_ours(kind, slug):
    # Promoters and venues Will likes ("ours": true in la.json), bold like the artists on our list.
    la = json.loads((ROOT / 'src/data/la.json').read_text())
    return bool(la[kind].get(slug, {}).get('ours'))


def address(ev):
    # The show's own address if the week has one, otherwise the venue profile's. Empty for TBA venues.
    if ev.get('address'): return ev['address']
    f = ROOT / 'src/content/profiles/venue' / f"{ev.get('venue_slug') or '-'}.md"
    m = re.search(r'^address: "([^"]*)"', f.read_text(), re.M) if f.exists() else None
    return m.group(1) if m else ''


def card(ev, big):
    when = f"{weekday(ev['date'])[:3]} {dot(ev['date'])} · {ev.get('time', '')}" if big else ev.get('time', '')
    title = ev['title']  # the full bill, so one artist's three dates don't all read the same
    venue = a(f"{SITE}/venues/{ev['venue_slug']}/", ev['venue'], 'color:#3A2A29') if ev.get('venue_slug') else e_(ev['venue'])
    ad = address(ev)
    where = ('<div style="font-size:13px">' + a('https://www.google.com/maps/search/?api=1&query=' + urllib.parse.quote(ad), ad, 'color:#3A2A29') + '</div>') if ad else ''
    orgs = f" · {e_(ev['orgs'])}" if ev.get('orgs') else ''
    ours = ', '.join(a(page(r), r['name'], 'color:#8E2A30;font-weight:700') for r in ev.get('on_list', []))
    return (f'<tr><td style="padding:12px 0;border-bottom:1px solid #EADBD8">'
            f'<div style="font:12px monospace;color:#8E2A30">{e_(when)}</div>'
            f'<div style="font-size:{18 if big else 15}px;font-weight:800;color:#1A1A1A;margin:2px 0">{a(ev["url"], title, "color:#1A1A1A;text-decoration:none")}</div>'
            f'<div style="font-size:13px;color:#3A2A29">{venue}, {e_(ev.get("city"))}{orgs}</div>{where}'
            f'<div style="font-size:13px;color:#3A2A29">{e_(ev.get("tags"))} · {e_(ev.get("price"))}</div>'
            + (f'<div style="font-size:13px;margin-top:4px;color:#3A2A29">On our list: {ours}</div>' if ours else '')
            + f'<div style="margin-top:6px">{a(ev["url"], "TICKETS →", "font:12px monospace;color:#8E2A30")}</div></td></tr>')


def head(t, extra=''):
    return f'<div style="font:bold 13px monospace;letter-spacing:.1em;color:#8E2A30;border-bottom:2px solid #8e2a30;padding-bottom:6px{extra}">{t}</div>'


def build(wid, unsub=True):
    w = json.loads((WEEKS / f'{wid}.json').read_text())
    ids = week_ids(); no = str(len(ids) - ids.index(wid)).zfill(3)
    year = w['to'][:4]
    subject = f'[SLKT] {no} · {dates(w)}'
    picks = [e for e in w['events'] if e.get('pick')]
    rest = [e for e in w['events'] if not e.get('pick')]
    tbl = '<table width="100%" cellpadding="0" cellspacing="0">'

    # Everyone in this week, same grouping as Digest.astro
    groups = {k: {} for k in DIR}
    for ev in w['events']:
        for r in ev.get('on_list', []):
            groups.setdefault(r['type'], {})[r['slug']] = {**r, 'ours': True}
        for r in ev.get('lineup', []) + ev.get('promoters', []):
            g = groups.setdefault(r['type'], {})
            if r['slug'] not in g: g[r['slug']] = {**r, 'ours': org_ours('promoters', r['slug']) if r['type'] == 'promoter' else not r.get('la')}
        if ev.get('venue_slug') and ev['venue_slug'] not in groups['venue']:
            groups['venue'][ev['venue_slug']] = {'name': ev['venue'], 'slug': ev['venue_slug'], 'type': 'venue', 'ours': org_ours('venues', ev['venue_slug'])}

    out = [f'<table width="100%" cellpadding="0" cellspacing="0" bgcolor="#F4ECEA" style="font-family:Helvetica,Arial,sans-serif"><tr><td style="padding:0">'
           f'<table width="100%" cellpadding="0" cellspacing="0" bgcolor="#FFFFFF" style="max-width:600px;margin:0 auto;border-top:6px solid #8e2a30;table-layout:fixed">'
           f'<tr><td style="padding:28px 28px 8px">'
           f'<div style="font:12px monospace;letter-spacing:.1em;color:#8E2A30">LOS ANGELES · EVERY MONDAY</div>'
           f'<div style="font-size:44px;font-weight:900;letter-spacing:-.03em;color:#1A1A1A;line-height:1;margin-top:6px">SLKT Weekly</div>'
           f'<div style="font:bold 14px monospace;color:#1A1A1A;margin-top:10px">Issue {no} · {e_(dates(w))}, {year}</div>'
           f'<div style="font:12px monospace;color:#7A6664;margin-top:10px">{w["listings_read"]} listings read on '
           f'{a("https://19hz.info/eventlisting_LosAngeles.php", "19hz.info", "color:#7A6664")} · {len(w["events"])} with artists or labels we follow · {len(picks)} SLKT pick{"" if len(picks) == 1 else "s"}</div>'
           f'</td></tr>']
    if picks:
        out.append(f'<tr><td style="padding:16px 28px">{head("[SLKT] PICKS")}{tbl}{"".join(card(e, True) for e in picks)}</table></td></tr>')
    if rest:
        days = []
        for d in sorted({e['date'] for e in rest}):
            days.append(f'<div style="font:12px monospace;color:#8E2A30;margin-top:16px">{weekday(d)} {dot(d)}</div>{tbl}'
                        + ''.join(card(e, False) for e in rest if e['date'] == d) + '</table>')
        out.append(f'<tr><td style="padding:16px 28px">{head("ALSO ON THE RADAR")}{"".join(days)}</td></tr>')
    cols = []
    for k, t in [('artist', 'ARTISTS'), ('label', 'LABELS'), ('promoter', 'PROMOTERS'), ('venue', 'VENUES')]:
        items = sorted(groups.get(k, {}).values(), key=lambda r: r['name'].lower())
        if not items: continue
        links = '<br>'.join(a(page(r), r['name'], 'color:#8E2A30;font-weight:800' if r['ours'] else 'color:#3A2A29') for r in items)
        cols.append(f'<p style="margin:0 0 14px;font-size:14px;line-height:1.6"><span style="font:12px monospace;color:#8E2A30">{t} ({len(items)})</span><br>{links}</p>')
    out.append(f'<tr><td style="padding:16px 28px">{head("EVERYONE IN THIS WEEK", ";margin-bottom:12px")}'
               f'<div style="font:12px monospace;color:#7A6664;margin-bottom:12px">Bold = on our list. Every name has a page.</div>{"".join(cols)}</td></tr>')
    addr = os.environ.get('MAILING_ADDRESS', '').strip()
    # Footer: the logo is a full-width image with the oxblood baked in (Gmail's dark mode recolors
    # backgrounds and text but never images), then plain links on the page below it.
    L = 'color:#8E2A30'
    out.append(f'<tr><td style="padding:8px 0 0;font-size:0;line-height:0">'
               f'<img src="{SITE}/email/slkt-footer-v2.gif" width="600" alt="Selekt Collection" style="display:block;width:100%;max-width:600px;height:auto;border:0"></td></tr>'
               f'<tr><td align="center" style="padding:18px 28px 30px;color:#7A6664;font:12px/1.8 monospace">'
               f'{a(f"{SITE}/weeks/{wid}/", "Read it on the site", L)} · {a(f"{SITE}/newsletters/", "All issues", L)} · {a(SITE + "/", "selektcollection.com", L)}'
               + (f'<br>{e_(addr)}' if addr else '')
               + ('<br><a href="{{{RESEND_UNSUBSCRIBE_URL}}}" style="color:#7A6664">Unsubscribe</a>' if unsub else '')
               + '</td></tr></table></td></tr></table>')
    body = wrap_page(''.join(out), '#F4ECEA', 'light', subject)

    text = [f'SLKT Weekly — Issue {no} · {dates(w)}, {year}',
            f'{w["listings_read"]} listings read on 19hz.info · {len(w["events"])} with artists or labels we follow · {len(picks)} SLKT pick{"" if len(picks) == 1 else "s"}', '']
    if picks:
        text.append('[SLKT] PICKS')
        for ev in picks:
            text += [f"{weekday(ev['date'])[:3]} {dot(ev['date'])} {ev.get('time', '')} — {ev['title']}",
                     f"  {ev['venue']}, {ev.get('city')} · {ev.get('tags')} · {ev.get('price')}"] + ([f"  {address(ev)}"] if address(ev) else []) + [f"  Tickets: {ev['url']}"]
        text.append('')
    if rest:
        text.append('ALSO ON THE RADAR')
        for ev in rest:
            name = ev['title']
            text += [f"{weekday(ev['date'])[:3]} {dot(ev['date'])} {ev.get('time', '')} — {name} · {ev['venue']}, {ev.get('city')}"] + ([f"  {address(ev)}"] if address(ev) else []) + [f"  Tickets: {ev['url']}"]
        text.append('')
    text.append(f'Read it on the site: {SITE}/weeks/{wid}/')
    if os.environ.get('MAILING_ADDRESS'): text += ['', os.environ['MAILING_ADDRESS']]
    if unsub: text += ['', 'Unsubscribe: {{{RESEND_UNSUBSCRIBE_URL}}}']
    return subject, body, '\n'.join(text)


def api(path, payload=None, method=None, extra=None):
    req = urllib.request.Request('https://api.resend.com' + path, method=method or ('POST' if payload else 'GET'),
                                 data=json.dumps(payload).encode() if payload else None,
                                 headers={'Authorization': f'Bearer {os.environ["RESEND_API_KEY"]}', 'Content-Type': 'application/json',
                                          'User-Agent': 'selekt-site', **(extra or {})})
    try:
        with urllib.request.urlopen(req) as r: return json.load(r)
    except urllib.error.HTTPError as err:
        sys.exit(f'Resend refused {path} ({err.code}): {err.read().decode()[:400]}')


def send(wid):
    if not os.environ.get('RESEND_API_KEY') or not os.environ.get('SENDER_EMAIL'):
        print('RESEND_API_KEY or SENDER_EMAIL is not set, so nothing was sent.'); return
    me = os.environ['SENDER_EMAIL']
    # The issue comes from weekly@ on the same domain, not Will's own address: mail that claims to be
    # from you, sent to you by an outside server, looks like spoofing and lands in junk. Replies go to Will.
    sender = f'SLKT Weekly <weekly@{me.split("@")[1]}>'
    seg = os.environ.get('RESEND_SEGMENT_ID')
    test = os.environ.get('TEST_SEND') == 'true'
    if test: seg = None
    if seg:  # everyone signed up, as one broadcast; once per week
        name = f'slkt-weekly-{wid}'
        if any(b.get('name') == name and b.get('status') == 'sent' for b in api('/broadcasts').get('data', [])):
            print(f'{name} already went out; not sending it again.'); return
        subject, body, text = build(wid)
        r = api('/broadcasts', {'segment_id': seg, 'name': name, 'from': sender, 'reply_to': me,
                                'subject': subject, 'html': body, 'text': text, 'send': True})
        print(f'Broadcast {subject} to the signup list: {r.get("id")}')
    else:  # a test send to Will only (or NEWSLETTER_TO), without the unsubscribe line; doesn't count as the week's send
        subject, body, text = build(wid, unsub=False)
        if test:  # time in the subject so mail apps don't fold test copies into one conversation
            import datetime, zoneinfo
            now = datetime.datetime.now(zoneinfo.ZoneInfo('America/Los_Angeles'))
            subject = f'[TEST {now:%b %-d %-I:%M%p}] ' + subject
        to = [x.strip() for x in (os.environ.get('NEWSLETTER_TO') or me).split(',') if x.strip()]
        import time
        r = api('/emails', {'from': sender, 'reply_to': me, 'to': to, 'subject': subject, 'html': body, 'text': text},
                extra={'Idempotency-Key': f'slkt-weekly-{wid}-{int(time.time())}' if test else f'slkt-weekly-{wid}'})
        print(f'Sent {subject} to {len(to)} address(es): {r.get("id")}')


def run_alerts(wid, dry=False):
    # After the Monday broadcast: the signup worker emails each follower the shows this week from
    # the artists, labels, promoters and venues they follow (once per person per week).
    secret = os.environ.get('UNSUB_SECRET')
    if not secret:
        print('UNSUB_SECRET is not set, so no alerts.'); return
    import hmac, hashlib, base64
    key = base64.b64encode(hmac.new(secret.encode(), b'run-alerts', hashlib.sha256).digest()[:18]).decode().replace('+', '-').replace('/', '_')
    url = os.environ.get('SIGNUP_URL', 'https://join.selektcollection.com').rstrip('/') + '/run-alerts'
    req = urllib.request.Request(url, data=json.dumps({'week': wid, 'dry': dry}).encode(), method='POST',
                                 headers={'Authorization': f'Bearer {key}', 'Content-Type': 'application/json', 'User-Agent': 'selekt-site'})
    try:
        with urllib.request.urlopen(req, timeout=120) as r: print('Alerts:', r.read().decode()[:1500])
    except urllib.error.HTTPError as err:
        sys.exit(f'Alerts failed ({err.code}): {err.read().decode()[:400]}')


def site_files(out):
    d = Path(out) / 'email' / 'issues'; d.mkdir(parents=True, exist_ok=True)
    for wid in week_ids():
        (d / f'{wid}.html').write_text(build(wid)[1])
    wid = week_ids()[0]; w = json.loads((WEEKS / f'{wid}.json').read_text())
    (Path(out) / 'email' / 'latest.json').write_text(json.dumps({'id': wid, 'subject': build(wid)[0], 'from': w['from'], 'to': w['to'], 'address': os.environ.get('MAILING_ADDRESS', '').strip()}))
    print(f'Wrote email files for {len(week_ids())} issues; latest {wid}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--week', help='week id, e.g. 2026-12-07 (default: newest)')
    ap.add_argument('--out', help='write the HTML email to this file')
    ap.add_argument('--send', action='store_true')
    ap.add_argument('--site-dir')
    ap.add_argument('--alerts', action='store_true', help='after sending, have the signup worker send follow alerts')
    ap.add_argument('--alerts-dry', action='store_true', help='only list who would get an alert')
    o = ap.parse_args()
    wid = o.week or week_ids()[0]
    if o.out: subject, body, _ = build(wid); Path(o.out).write_text(body); print(f'Wrote {o.out} ({subject})')
    if o.site_dir: site_files(o.site_dir)
    if o.send: send(wid)
    if (o.alerts or o.alerts_dry) and os.environ.get('TEST_SEND') != 'true': run_alerts(wid, dry=o.alerts_dry)
    if not (o.out or o.send or o.site_dir): print(build(wid)[0])
