"""TAB series templates: one fixed design per content series.
Usage: python3 tools/tab_series.py spec.json out.jpg
spec["series"] picks the template:
  spotlight     feed 1080x1350  photo, num, name, line, foot (e.g. "Out now: Pressure"), handle
  lesson_cover  feed 1080x1350  num, title ("LINE\\nLINE"), sub, slides
  lesson_step   feed 1080x1350  num, step, of, title, body
  lesson_end    feed 1080x1350  num, line (the shareable line), of
  tip           feed 1080x1350  num, title, body
  ask           feed 1080x1350  question, name (optional, e.g. "Producer, Bristol")
  weekly_story  story 1080x1920 issue, title, inside ["Lesson: ...", "Studio tip", "Spotlight: ..."]
  howmade_cover story 1080x1920 ep, song, artist, photo (optional), detail
Colour roles: dark = spotlight, weekly, how it was made; cream = lesson, ask; orange = tip, shareable line.
Needs Pillow."""
import os, sys, json
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter

O = (240, 74, 18); INK = (237, 232, 223); BG = (12, 11, 10); MUTED = (150, 143, 133)
CREAM = (237, 232, 223); LINE_D = (58, 54, 50); LINE_C = (200, 193, 182)
FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
ANTON = os.path.join(FD, 'Anton.ttf'); IB = os.path.join(FD, 'Inter-Bold.otf')
IS = os.path.join(FD, 'Inter-SemiBold.otf'); IR = os.path.join(FD, 'Inter-Regular.otf')
UNB = os.path.join(FD, 'Unbounded.ttf'); DISPLAY_SCALE = 0.6
def F(p, s):
    """Load a font. The display face (formerly Anton) is now Unbounded Bold, scaled to fit the old sizes."""
    if p == ANTON:
        f = ImageFont.truetype(UNB, max(8, round(s * DISPLAY_SCALE))); f.set_variation_by_axes([700]); return f
    return ImageFont.truetype(p, s)
M = 64

MODES = {  # bg, ink, accent, muted, rule
    'dark':   (BG, INK, O, MUTED, LINE_D),
    'cream':  (CREAM, BG, O, (110, 104, 96), LINE_C),
    'orange': (O, BG, BG, (90, 30, 8), (200, 60, 12)),
}

def sw(d, t, f, sp):
    return sum(d.textlength(c, font=f) + sp for c in t) - sp

def spaced(d, x, y, t, f, fill, sp=4, right=False, center=False):
    w = sw(d, t, f, sp)
    if right: x -= w
    if center: x -= w / 2
    for c in t:
        d.text((x, y), c, font=f, fill=fill); x += d.textlength(c, font=f) + sp
    return w

def wrap(d, text, f, maxw):
    out = []
    for para in text.split('\n'):
        line = ''
        for w in para.split():
            t = (line + ' ' + w).strip()
            if d.textlength(t, font=f) <= maxw: line = t
            else: out.append(line); line = w
        out.append(line)
    return out

_LOGO_CACHE = {}
def logo_img(variant, h):
    """New TAB logo (letters + cable + jack) rendered from assets/tab-logo-<variant>.svg at height h."""
    import subprocess, tempfile
    key = (variant, h)
    if key not in _LOGO_CACHE:
        svg = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', f'tab-logo{variant}.svg')
        out = tempfile.mktemp(suffix='.png')
        subprocess.run(['rsvg-convert', '-h', str(h), svg, '-o', out], check=True)
        _LOGO_CACHE[key] = Image.open(out).convert('RGBA')
    return _LOGO_CACHE[key]

def logo(img, x, y, h, mode):
    """Paste the TAB logo: light on dark, dark (orange jack) on cream, all-black on orange. Returns width."""
    variant = {'dark': '', 'cream': '-dark', 'orange': '-black'}[mode]
    L = logo_img(variant, h)
    img.paste(L, (x, y), L)
    return L.width

def frame(img, mode, series, num=None, footl='The Audio Box', footr='@theaudiobox_', H=None):
    """Shared header + footer: logo + wordmark left, series pill right, rule + footer at the bottom."""
    W = img.width; H = H or img.height
    bg, ink, acc, muted, rule = MODES[mode]
    d = ImageDraw.Draw(img)
    logo(img, M, 50, 58, mode)
    label = series.upper() + (f'  {num}' if num not in (None, '') else '')
    f = F(IB, 21); w = sw(d, label, f, 4); h = 52; x1 = W - M; x0 = x1 - w - 52
    d.rounded_rectangle([x0, 58, x1, 58 + h], radius=h // 2, fill=bg, outline=acc, width=3)
    spaced(d, x0 + 26, 58 + 14, label, f, acc, 4)
    yf = H - 84
    d.line([(M, yf - 28), (W - M, yf - 28)], fill=rule, width=2)
    spaced(d, M, yf, footl.upper(), F(IS, 19), muted, 4)
    spaced(d, W - M, yf, footr.upper(), F(IS, 19), muted, 4, right=True)
    return yf - 28

def photo_bg(path, W, H, pos=(0.5, 0.3), fade_from=0.3):
    im = Image.open(path).convert('RGB')
    im = ImageOps.autocontrast(ImageOps.grayscale(im), cutoff=1).convert('RGB')
    iw, ih = im.size; s = max(W / iw, H / ih)
    im = im.resize((int(iw * s) + 1, int(ih * s) + 1), Image.LANCZOS)
    iw, ih = im.size; x = int((iw - W) * pos[0]); y = int((ih - H) * pos[1])
    im = im.crop((x, y, x + W, y + H))
    dark = Image.new('RGB', (W, H), BG)
    g = Image.new('L', (1, H))
    for yy in range(H):
        t = max(0, (yy - H * fade_from) / (H * 0.6)); g.putpixel((0, yy), int(255 * min(1, t ** 0.9 * 1.25)))
    im = Image.composite(dark, im, g.resize((W, H)))
    top = Image.new('L', (1, H))
    for yy in range(H): top.putpixel((0, yy), int(180 * max(0, 1 - yy / 240)))
    return Image.composite(dark, im, top.resize((W, H)))

def headline(d, x, y_bottom, text, size, ink, acc, accent_last=True, dot=True):
    lines = text.split('\n'); maxw = 1080 - 2 * M
    while size > 60 and max(d.textlength(l + '.', font=F(ANTON, size)) for l in lines) > maxw: size -= 6
    f = F(ANTON, size); lh = int(size * 0.74)
    y = y_bottom - len(lines) * lh
    for i, l in enumerate(lines):
        col = acc if (accent_last and i == len(lines) - 1 and len(lines) > 1) else ink
        d.text((x, y + i * lh), l, font=f, fill=col)
        if dot and i == len(lines) - 1 and l and l[-1] not in '.?!':
            d.text((x + d.textlength(l, font=f) + 4, y + i * lh), '.', font=f, fill=acc)
    return y

def body(d, x, y, text, size, fill, maxw, lh=1.4):
    f = F(IR, size); ls = wrap(d, text, f, maxw)
    for i, l in enumerate(ls): d.text((x, y + i * int(size * lh)), l, font=f, fill=fill)
    return y + len(ls) * int(size * lh)

def pill(d, x, y, text, fill, tcol, size=26):
    f = F(IB, size); w = sw(d, text.upper(), f, 4); h = int(size * 2.8)
    d.rounded_rectangle([x, y, x + w + 76, y + h], radius=h // 2, fill=fill)
    spaced(d, x + 38, y + (h - size) / 2 - 3, text.upper(), f, tcol, 4)
    return x + w + 76

def dots(d, W, y, n, k, mode):
    bg, ink, acc, muted, rule = MODES[mode]
    gap = 26; x = W / 2 - (n - 1) * gap / 2
    for i in range(n):
        r = 7 if i == k else 5
        d.ellipse([x + i * gap - r, y - r, x + i * gap + r, y + r], fill=acc if i == k else rule)

# ---------------- templates ----------------
def spotlight(p):
    W, H = 1080, 1350
    img = photo_bg(p['photo'], W, H, tuple(p.get('pos', (0.5, 0.3)))) if p.get('photo') else Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(img)
    yb = frame(img, 'dark', 'Spotlight', p.get('num', ''), footl=p.get('foot', 'Artist spotlight'), footr='@' + p.get('handle', 'theaudiobox_'))
    y = yb - 52
    if p.get('line'):
        f = F(IR, 32); ls = wrap(d, p['line'], f, W - 2 * M - 60); y -= len(ls) * 44
        for i, l in enumerate(ls): d.text((M, y + i * 44), l, font=f, fill=INK)
        y -= 64
    name = p['name'].upper(); size = 200 if len(name) <= 8 else 150
    if '\n' not in name and len(name) > 10: size = 120
    y = headline(d, M, y, name, size, INK, O, accent_last=False)
    spaced(d, M, y - 44, 'ARTIST SPOTLIGHT', F(IB, 24), O, 6)
    return img

def lesson_cover(p):
    W, H = 1080, 1350; img = Image.new('RGB', (W, H), CREAM); d = ImageDraw.Draw(img)
    yb = frame(img, 'cream', 'Lesson', p.get('num', ''), footl='Swipe for the steps', footr='Save for later')
    spaced(d, M, 300, 'FROM THE CLASSROOM', F(IB, 24), O, 6)
    headline(d, M, 340 + 3 * 168, p['title'].upper(), 168, BG, O)
    if p.get('sub'): body(d, M, 900, p['sub'], 36, (60, 56, 52), W - 2 * M - 40)
    pill(d, M, yb - 140, 'Swipe  →', BG, CREAM)
    return img

def lesson_step(p):
    W, H = 1080, 1350; img = Image.new('RGB', (W, H), CREAM); d = ImageDraw.Draw(img)
    yb = frame(img, 'cream', 'Lesson', p.get('num', ''), footl=f"Step {p['step']} of {p['of']}", footr='Save for later')
    d.text((M - 6, 170), f"{p['step']:02d}" if isinstance(p['step'], int) else str(p['step']), font=F(ANTON, 330), fill=O)
    y = 600
    for i, l in enumerate(p['title'].upper().split('\n')):
        d.text((M, y + i * 84), l, font=F(ANTON, 110), fill=BG)
    y += len(p['title'].split('\n')) * 112 + 40
    body(d, M, y, p['body'], 38, (40, 37, 34), W - 2 * M - 30)
    dots(d, W, yb - 50, p['of'] + 2, p['step'], 'cream')
    return img

def lesson_end(p):
    W, H = 1080, 1350; img = Image.new('RGB', (W, H), O); d = ImageDraw.Draw(img)
    yb = frame(img, 'orange', 'Lesson', p.get('num', ''), footl='Full lesson every Friday', footr='Link in bio')
    d.text((M - 10, 150), '“', font=F(ANTON, 300), fill=BG)
    f = F(ANTON, 118); ls = wrap(d, p['line'].upper(), f, W - 2 * M)
    y = 470
    for i, l in enumerate(ls): d.text((M, y + i * 90), l, font=f, fill=BG)
    y += len(ls) * 90 + 50
    pill(d, M, yb - 150, 'Save this · Send it on', BG, O)
    if p.get('of'): dots(d, W, yb - 50, p['of'], p['of'] - 1, 'orange')
    return img

def tip(p):
    W, H = 1080, 1350; img = Image.new('RGB', (W, H), O); d = ImageDraw.Draw(img)
    yb = frame(img, 'orange', 'Studio tip', p.get('num', ''), footl='More every Friday', footr='Link in bio')
    n = len(p['title'].split('\n')); top = 420
    spaced(d, M, top - 50, 'QUICK FIX', F(IB, 24), BG, 6)
    headline(d, M, top + n * 176, p['title'].upper(), 172, BG, CREAM)
    body(d, M, top + n * 176 + 84, p['body'], 40, BG, W - 2 * M - 40)
    return img

def ask(p):
    W, H = 1080, 1350; img = Image.new('RGB', (W, H), CREAM); d = ImageDraw.Draw(img)
    yb = frame(img, 'cream', 'Ask TAB', p.get('num', ''), footl="Answered in Friday's TAB Weekly", footr="DM us 'ASK'")
    x0, y0, x1 = M, 330, W - M
    f = F(ANTON, 92); ls = wrap(d, p['question'].upper(), f, x1 - x0 - 100)
    y1 = y0 + 80 + len(ls) * 74 + 50
    d.rounded_rectangle([x0, y0, x1, y1], radius=44, fill=BG)
    d.polygon([(x0 + 90, y1), (x0 + 170, y1), (x0 + 90, y1 + 70)], fill=BG)
    for i, l in enumerate(ls): d.text((x0 + 50, y0 + 64 + i * 74), l, font=f, fill=CREAM)
    if p.get('name'): spaced(d, x0 + 200, y1 + 24, p['name'].upper(), F(IB, 22), (90, 84, 76), 4)
    spaced(d, M, yb - 170, 'GOT A QUESTION ABOUT RECORDING, MIXING OR RELEASING?', F(IB, 22), O, 3)
    pill(d, M, yb - 120, "DM us 'ASK'", BG, CREAM, 24)
    return img

def weekly_story(p):
    W, H = 1080, 1920; img = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(img)
    yb = frame(img, 'dark', 'TAB Weekly', f"#{int(p['issue']):02d}", footl='Every Friday · 10:30am', footr='Free')
    spaced(d, M, 300, 'OUT NOW', F(IB, 28), O, 8)
    d.text((M - 8, 340), 'TAB', font=F(ANTON, 260), fill=INK)
    d.text((M - 8, 545), 'WEEKLY', font=F(ANTON, 260), fill=INK)
    d.text((M - 8, 750), f"#{int(p['issue']):02d}", font=F(ANTON, 260), fill=O)
    y = 1180
    f = F(IB, 40)
    for l in wrap(d, p['title'], f, W - 2 * M): d.text((M, y), l, font=f, fill=INK); y += 54
    y += 30; d.line([(M, y), (W - M, y)], fill=LINE_D, width=2); y += 34
    spaced(d, M, y, 'INSIDE', F(IB, 22), MUTED, 6); y += 50
    for it in p.get('inside', []):
        d.rectangle([M, y + 12, M + 14, y + 26], fill=O)
        d.text((M + 34, y), it, font=F(IS, 34), fill=INK); y += 56
    pill(d, M, yb - 170, 'Read it free · link in bio', O, BG, 28)
    return img

def howmade_cover(p):
    W, H = 1080, 1920
    img = photo_bg(p['photo'], W, H, tuple(p.get('pos', (0.5, 0.3))), fade_from=0.12) if p.get('photo') else Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(img)
    yb = frame(img, 'dark', 'How it was made', f"EP {int(p['ep']):02d}", footl='Watch the breakdown', footr='@theaudiobox_')
    # keep key text inside the centre 1080x1350 area so the grid crop still reads
    top = (H - 1350) // 2
    spaced(d, M, top + 700, 'THE STUDIO PROCESS BEHIND', F(IB, 26), O, 6)
    y = top + 750
    for l in p['song'].upper().split('\n'):
        d.text((M, y), l, font=F(ANTON, 150), fill=INK); y += 114
    y += 26
    d.text((M, y), p['artist'], font=F(IS, 40), fill=INK)
    y += 80
    if p.get('detail'):
        # a waveform-style strip as the series mark
        bx = M; import math
        for i in range(46):
            h = 14 + int(46 * abs(math.sin(i * 0.55) * math.cos(i * 0.21)))
            d.rectangle([bx + i * 20, y + 60 - h // 2, bx + i * 20 + 9, y + 60 + h // 2], fill=O if i < 18 else (90, 84, 76))
        spaced(d, M, y + 110, p['detail'].upper(), F(IB, 22), MUTED, 4)
    return img

T = dict(spotlight=spotlight, lesson_cover=lesson_cover, lesson_step=lesson_step, lesson_end=lesson_end,
         tip=tip, ask=ask, weekly_story=weekly_story, howmade_cover=howmade_cover)

def render(p, out):
    img = T[p['series']](p)
    img.save(out, quality=90)

if __name__ == '__main__':
    render(json.load(open(sys.argv[1])), sys.argv[2])
