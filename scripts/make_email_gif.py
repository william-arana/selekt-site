# Older draw-in version of the footer mark. The live public/email/slkt-mark.gif is now Bill's cleaner
# version (bar first, zigzag draws over it, erases left to right), reordered to open on the full logo.
# python3 scripts/make_email_gif.py . out.gif
# Animated SLKT mark for the email footer: the zigzag draws in like a waveform, the black bar
# slides through it, a hold, then a quick fade and loop. On the footer's oxblood (#4B1013).
import sys
from PIL import Image, ImageDraw, ImageFilter
ROOT = sys.argv[1]; OUT = sys.argv[2]
ZZ = Image.open(f'{ROOT}/public/brand/slkt-zigzag-h.png').convert('RGBA')  # 936x163 white on clear
W, H = 600, 170; S = 520 / ZZ.width
zz = ZZ.resize((520, round(ZZ.height * S)), Image.LANCZOS)
X0, Y0 = (W - zz.width) // 2, (H - zz.height) // 2
BT, BB = Y0 + round(63 * S), Y0 + round(91 * S)
BG = (75, 16, 19)
alpha = zz.split()[3]
glow = Image.new('RGBA', zz.size, (255, 196, 196, 0)); glow.putalpha(alpha.filter(ImageFilter.GaussianBlur(6)))

def frame(reveal, bar, fade=1.0, shine=None):
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    if bar > 0:  # bar first, zigzag on top
        d.rectangle([X0 - 20, BT, X0 - 20 + round((zz.width + 40) * bar), BB], fill=(0, 0, 0))
    cut = round(zz.width * reveal)
    if cut > 0:
        part = zz.crop((0, 0, cut, zz.height))
        if shine is not None:  # soft glow at the drawing edge
            l = max(0, cut - 60); g = glow.crop((l, 0, cut, zz.height))
            ramp = Image.linear_gradient('L').rotate(90, expand=True).transpose(Image.FLIP_LEFT_RIGHT).resize(g.size)
            a = Image.composite(g.split()[3], Image.new('L', g.size, 0), ramp); g.putalpha(a)
            im.paste(g, (X0 + l, Y0), g)
        im.paste(part, (X0, Y0), part)
    if fade < 1:
        im = Image.blend(Image.new('RGB', (W, H), BG), im, fade)
    return im

ease = lambda t: 1 - (1 - t) ** 3
frames, durs = [], []
for i in range(18):  # draw in
    t = ease((i + 1) / 18); frames.append(frame(t, 0, shine=True)); durs.append(40)
for i in range(10):  # bar slides through
    t = ease((i + 1) / 10); frames.append(frame(1, t)); durs.append(40)
frames.append(frame(1, 1)); durs.append(1800)  # hold
for i in range(6):  # fade out
    frames.append(frame(1, 1, fade=1 - (i + 1) / 6)); durs.append(50)
frames.append(frame(0, 0)); durs.append(250)
pal = [f.quantize(colors=48, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for f in frames]
pal[0].save(OUT, save_all=True, append_images=pal[1:], duration=durs, loop=0, disposal=1)
frames[28].save(OUT.replace('.gif', '-still.png'))
