"""Draw every SLKT brand asset from the mark: favicons, app icons, link-preview (OG) images.

    python3 scripts/make_brand.py FONT_DIR

FONT_DIR holds inter-tight-latin-800-normal.woff, silkscreen-latin-400-normal.woff and
ibm-plex-mono-latin-400-normal.woff (npm: @fontsource/inter-tight, /silkscreen, /ibm-plex-mono).
The mark is the white S-over-C zigzag with the black bar woven through it: the bar is drawn
first and the zigzag on top, and the zigzag already has a gap where the bar crosses over it.
"""
import re, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = Path(sys.argv[1])
PUB = ROOT / 'public'
OUT_ICONS = PUB / 'icons'; OUT_OG = PUB / 'og'
OUT_ICONS.mkdir(exist_ok=True); OUT_OG.mkdir(exist_ok=True)

OX = (75, 16, 19); BG = (18, 10, 10); BLUSH = (234, 210, 207); ROSE = (201, 138, 141); MUTED = (184, 152, 148); BLACK = (0, 0, 0)
ZZ = Image.open(PUB / 'brand' / 'slkt-zigzag.png').convert('RGBA')  # 163 x 936, vertical, white on clear
ZW, ZH = ZZ.size
BAR_X, BAR_W = 85, 29  # where the vertical bar sits in the zigzag image, and how thick it is
ZH_IMG = Image.open(PUB / 'brand' / 'slkt-zigzag-h.png').convert('RGBA')  # 936 x 163, the original orientation
HBAR_TOP, HBAR_BOT = 63, 91  # the bar's rows in that image; the bar runs its full width, like the original logo

def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)
SANS = lambda s: font('inter-tight-latin-800-normal.woff', s)
PIXEL = lambda s: font('silkscreen-latin-400-normal.woff', s)
MONO = lambda s: font('ibm-plex-mono-latin-400-normal.woff', s)

def mark_panel(w, h, mark_h, bars=True, cx=None, cy=None, grow=0):
    """Oxblood panel with the zigzag centred and the cross running edge to edge."""
    im = Image.new('RGBA', (w, h), OX + (255,))
    cx = w / 2 if cx is None else cx; cy = h / 2 if cy is None else cy
    k = mark_h / ZH
    zz = ZZ.resize((max(1, round(ZW * k)), max(1, round(mark_h))), Image.LANCZOS)
    if grow:
        a = zz.split()[3].filter(ImageFilter.MaxFilter(grow))
        zz = Image.merge('RGBA', (a.point(lambda _: 255),) * 3 + (a,))
    t = max(BAR_W * k, 1)
    if bars:
        d = ImageDraw.Draw(im)
        bx = cx + (BAR_X - ZW / 2) * k
        d.rectangle([bx - t / 2, 0, bx + t / 2, h], fill=BLACK)
        d.rectangle([0, cy - t / 2, w, cy + t / 2], fill=BLACK)
    im.alpha_composite(zz, (round(cx - zz.width / 2), round(cy - zz.height / 2)))
    return im

def icon(size, scale=0.91, small=False):
    """Square icon in the original orientation: oxblood, horizontal zigzag, one bar across.
    0.91 matches the 1024px original. Small sizes are drawn 8x bigger with thicker strokes, then scaled down."""
    ss = 8 if small else 1
    s = size * ss
    im = Image.new('RGBA', (s, s), OX + (255,))
    k = s * scale / ZH_IMG.width
    zz = ZH_IMG.resize((round(ZH_IMG.width * k), max(1, round(ZH_IMG.height * k))), Image.LANCZOS)
    if small:
        g = {16: 11, 24: 9, 32: 7, 48: 5}.get(size, 3)
        a = zz.split()[3].filter(ImageFilter.MaxFilter(g))
        zz = Image.merge('RGBA', (a.point(lambda _: 255),) * 3 + (a,))
    x0 = round((s - zz.width) / 2); y0 = round((s - zz.height) / 2)
    top, bot = y0 + HBAR_TOP * k, y0 + (HBAR_BOT + 1) * k
    if small:
        mid, half = (top + bot) / 2, max((bot - top) / 2, ss * 0.75)
        top, bot = mid - half, mid + half
    ImageDraw.Draw(im).rectangle([x0, top, x0 + zz.width, bot], fill=BLACK)
    im.alpha_composite(zz, (x0, y0))
    return im.resize((size, size), Image.LANCZOS) if ss > 1 else im

def rounded(im, radius):
    m = Image.new('L', im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=radius, fill=255)
    out = Image.new('RGBA', im.size, (0, 0, 0, 0)); out.paste(im, (0, 0), m)
    return out

# ---- favicons + app icons ----
fav = {s: icon(s, 0.98, small=True) for s in (16, 32, 48)}
fav[32].convert('RGB').save(PUB / 'favicon.png')
fav[48].save(PUB / 'favicon.ico', sizes=[(16, 16), (32, 32), (48, 48)], append_images=[fav[16], fav[32]])
icon(180).convert('RGB').save(OUT_ICONS / 'apple-touch-icon.png')          # iOS rounds the corners itself
for s in (192, 512):
    icon(s).convert('RGB').save(OUT_ICONS / f'icon-{s}.png')                 # Android / PWA
icon(512, 0.7).convert('RGB').save(OUT_ICONS / 'icon-maskable-512.png')          # safe inside Android's circle mask
icon(1024).convert('RGB').save(OUT_ICONS / 'icon-1024.png')                  # App Store / master
mac = Image.new('RGBA', (1024, 1024), (0, 0, 0, 0))                               # macOS: 824px squircle on a 1024 grid
mac.alpha_composite(rounded(icon(824, 0.86), 185), (100, 100))
mac.save(OUT_ICONS / 'macos-1024.png')
mac.save(OUT_ICONS / 'slkt.icns')
win = [icon(s, 0.91 if s >= 64 else 0.98, small=s < 64) for s in (16, 24, 32, 48, 64, 128, 256)]
win[-1].save(OUT_ICONS / 'slkt-windows.ico', sizes=[(i.width, i.height) for i in win], append_images=win[:-1])

# ---- link-preview images ----
def og(path, eyebrow, title, sub, w=1200, h=630, code=''):
    im = Image.new('RGBA', (w, h), BG + (255,))
    lw = round(w * 0.42)
    im.alpha_composite(mark_panel(lw, h, h * 0.72), (0, 0))
    d = ImageDraw.Draw(im)
    x = lw + 56; y = 70
    d.text((x, y), eyebrow, font=PIXEL(22), fill=ROSE)
    size = 96
    while size > 48 and max(d.textlength(line, font=SANS(size)) for line in title.split('\n')) > w - x - 56:
        size -= 4
    y += 58
    for line in title.split('\n'):
        d.text((x, y), line, font=SANS(size), fill=(255, 255, 255)); y += round(size * 0.98)
    if code:
        tag = f'[{code}]'; f = PIXEL(34); tw = d.textlength(tag, font=f)
        y += 24
        d.rectangle([x, y, x + tw + 28, y + 58], fill=BLUSH)
        d.text((x + 14, y + 9), tag, font=f, fill=OX)
        y += 58
    y += 18
    for line in wrap(sub, MONO(22), w - x - 56, d):
        d.text((x, y), line, font=MONO(22), fill=MUTED); y += 32
    d.rectangle([lw, h - 76, w, h - 70], fill=OX)
    d.text((x, h - 54), 'SELEKTCOLLECTION.COM', font=PIXEL(20), fill=BLUSH)
    im.convert('RGB').save(path, optimize=True)

def wrap(text, f, width, d):
    words, lines, cur = text.split(), [], ''
    for wd in words:
        t = (cur + ' ' + wd).strip()
        if d.textlength(t, font=f) <= width: cur = t
        else: lines.append(cur); cur = wd
    return lines + [cur] if cur else lines

og(OUT_OG / 'home.png', 'SLKT / LOS ANGELES', 'Selekt\nCollection', 'LA shows, label showcases, and the artists and labels we follow.')
og(OUT_OG / 'this-week.png', 'LA / THIS WEEK', '[SLKT] Picks', 'The shows worth leaving the house for, picked every Monday.')
og(OUT_OG / 'labels.png', 'LABEL SHOWCASES', 'Labels', 'Who runs them, who’s on them, and ten tracks to start with.')
og(OUT_OG / 'join.png', 'SLKT WEEKLY / LOS ANGELES', 'Get the\nSLKT Weekly', 'The LA shows worth leaving the house for, picked every Monday. Free.')
og(OUT_OG / 'directory.png', 'THE SELEKT LIST', 'Artists /\nLabels', 'Everyone we follow, in one place. Follow anyone for LA alerts.')
for md in sorted((ROOT / 'src' / 'content' / 'showcases').glob('*.md')):
    fm = md.read_text(encoding='utf-8').split('---')[1]
    t = re.search(r'^title:\s*"?(.*?)"?\s*$', fm, re.M).group(1)
    n = int(re.search(r'^number:\s*(\d+)', fm, re.M).group(1))
    sf = re.search(r'^standfirst:\s*"(.*)"\s*$', fm, re.M).group(1)
    cm = re.search(r'^code:\s*"?([^"\n]*)"?\s*$', fm, re.M)
    og(OUT_OG / f'labels-{md.stem}.png', f'LABEL SHOWCASE {n:02d}', t, sf.split('.')[0] + '.', code=cm.group(1).strip() if cm else '')
og(PUB / 'brand' / 'github-social-preview.png', 'SLKT / LOS ANGELES', 'Selekt\nCollection', 'LA shows, label showcases, and the artists and labels we follow.', 1280, 640)
print('done')
