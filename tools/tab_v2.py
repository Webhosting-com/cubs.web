#!/usr/bin/env python3
"""TAB post styles v2 (new logo, Unbounded + Inter). 1080x1350 feed posts.

Usage: python3 tools/tab_v2.py spec.json out.jpg

Every spec has "style" (A–I) plus optional "pill" (top-right label), "footl", "footr".
Headlines take *stars* round the words to colour orange, and \n for a forced line break.

A glow cover     headline, body                       blog, news, announcements
B spotlight      photo, pos [x,y], name, body          artist spotlight (full-bleed photo)
C quote          photo, pos, kicker, quote             testimonial / artist quote
D tip            big (e.g. "-6"), headline, body       studio tip / lesson slide (cream)
E poster         headline, body                        call to action (orange)
F before/after   headline                              mix reel cover
G credit         cover (image path), title, sub, roles credit from Our work
H big number     photo (optional), big, unit, line, bullets[]   services
I push           headline                              Monday push (cable motif)
P press          photo, pos, headline, body, pill       TAB Press write-up cover
"""
import json, os, subprocess, sys, tempfile, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
FD = os.path.join(HERE, 'fonts')
ASSETS = os.path.join(HERE, '..', 'assets')
W, H, M = 1080, 1350, 72
INK = (237, 232, 223); O = (240, 74, 18); BG = (12, 11, 10); DARK = (11, 10, 9); CREAM = (237, 232, 223)

def U(size, weight=700):
    f = ImageFont.truetype(os.path.join(FD, 'Unbounded.ttf'), int(size)); f.set_variation_by_axes([weight]); return f
def I(size, w='Regular'):
    w = {'Medium': 'SemiBold'}.get(w, w)
    return ImageFont.truetype(os.path.join(FD, f'Inter-{w}.otf'), int(size))

def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def logo(img, variant, h=58, x=M, y=M):
    svg = os.path.join(ASSETS, f'tab-logo{variant}.svg'); out = tempfile.mktemp(suffix='.png')
    subprocess.run(['rsvg-convert', '-h', str(h), svg, '-o', out], check=True)
    L = Image.open(out).convert('RGBA'); img.paste(L, (x, y), L)

def spaced(d, xy, text, font, fill, sp, anchor_right=False):
    x, y = xy
    w = sum(d.textlength(c, font=font) + sp for c in text) - sp
    if anchor_right: x -= w
    for c in text:
        d.text((x, y), c, font=font, fill=fill); x += d.textlength(c, font=font) + sp
    return w

def pill(img, text, color, filled=False, textcol=None):
    d = ImageDraw.Draw(img); f = I(22, 'SemiBold'); t = text.upper(); sp = 3.5
    tw = sum(d.textlength(c, font=f) + sp for c in t) - sp; bw, bh = tw + 48, 50
    x1 = W - M; x0 = x1 - bw; y0 = 80
    if filled: d.rounded_rectangle([x0, y0, x1, y0 + bh], radius=25, fill=color)
    else: d.rounded_rectangle([x0, y0, x1, y0 + bh], radius=25, outline=color, width=2)
    spaced(d, (x0 + 24, y0 + 13), t, f, textcol or color, sp)

def footer(img, left, right, color):
    d = ImageDraw.Draw(img); f = I(22, 'SemiBold'); y = H - 64 - 22
    if left: spaced(d, (M, y), left.upper(), f, color, 2.6)
    if right: spaced(d, (W - M, y), right.upper(), f, color, 2.6, anchor_right=True)

def tokens(text):
    """'Chords that *always work.*' -> lines of words; each word = [(segment, accent)]. * toggles orange, even mid-word."""
    lines, acc = [], False
    for raw in text.split('\n'):
        line = []
        for w in raw.split(' '):
            if not w: continue
            segs, cur = [], ''
            for ch in w:
                if ch == '*':
                    if cur: segs.append((cur, acc)); cur = ''
                    acc = not acc
                else: cur += ch
            if cur: segs.append((cur, acc))
            if segs: line.append(segs)
        lines.append(line)
    return lines

def wtext(word): return ''.join(t for t, _ in word)

def wrap_tokens(d, text, font, maxw):
    out = []
    for line in tokens(text):
        cur = []
        for word in line:
            trial = cur + [word]
            if cur and d.textlength(' '.join(wtext(w) for w in trial), font=font) > maxw:
                out.append(cur); cur = [word]
            else: cur = trial
        out.append(cur)
    return out

def headline(img, text, x, y, size, color, maxw=W - 2 * M, lh=1.02, max_lines=5, align='left', weight=700, track=-0.02, accent=O):
    d = ImageDraw.Draw(img)
    while True:
        f = U(size, weight); lines = wrap_tokens(d, text, f, maxw)
        if len(lines) <= max_lines or size < 40: break
        size -= 4
    step = int(size * lh); sp = track * size; space = d.textlength(' ', font=f)
    seg_w = lambda t: sum(d.textlength(c, font=f) + sp for c in t)
    for i, line in enumerate(lines):
        lw = sum(sum(seg_w(t) for t, _ in w) - sp for w in line) + space * (len(line) - 1)
        cx = x if align == 'left' else x + (maxw - lw) / 2
        for w in line:
            for t, a in w:
                spaced(d, (cx, y + i * step), t, f, accent if a else color, sp); cx += seg_w(t)
            cx += space - sp
    return y + len(lines) * step + int(size * 0.18)

def para(img, text, x, y, size, color, maxw, lh=1.45, w='Regular', align='left'):
    d = ImageDraw.Draw(img); f = I(size, w); lines = []
    for raw in text.split('\n'):
        cur = ''
        for word in raw.split(' '):
            t = (cur + ' ' + word).strip()
            if cur and d.textlength(t, font=f) > maxw: lines.append(cur); cur = word
            else: cur = t
        lines.append(cur)
    for i, l in enumerate(lines):
        lx = x if align == 'left' else x + (maxw - d.textlength(l, font=f)) / 2
        d.text((lx, y + i * size * lh), l, font=f, fill=color)
    return y + len(lines) * size * lh

def glow(strength=1.0, ring=True):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.zeros((H, W, 3), np.float32) + np.array(BG, np.float32)
    d1 = np.sqrt((xx - 1170) ** 2 + (yy + 0) ** 2) / 750
    fill = np.clip(1 - np.sqrt((xx - 1150) ** 2 + (yy - 50) ** 2) / 560, 0, 1) ** 1.4 * 0.75
    r = np.exp(-((d1 - 1) / 0.06) ** 2) if ring else 0
    core = np.exp(-((d1 - 1) / 0.022) ** 2) * 0.6 if ring else 0
    a = np.clip((r + fill) * strength, 0, 1)[..., None]
    img = img * (1 - a) + np.array((240, 90, 24), np.float32) * a
    if ring: img = img + (np.array((255, 176, 96), np.float32) - img) * (core * strength)[..., None]
    cool = (np.exp(-(((xx + 50) ** 2 + (yy - 1300) ** 2) / 560 ** 2)) * 0.9 * strength)[..., None]
    img = img * (1 - cool) + np.array((18, 46, 52), np.float32) * cool
    im = Image.fromarray(np.clip(img, 0, 255).astype('uint8')).filter(ImageFilter.GaussianBlur(50))
    return Image.blend(im, Image.effect_noise((W, H), 45).convert('RGB'), 0.035)

def cover(path, w, h, pos=(0.5, 0.3)):
    im = ImageOps.exif_transpose(Image.open(path)).convert('RGB')
    s = max(w / im.width, h / im.height); im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x = int((im.width - w) * pos[0]); y = int((im.height - h) * pos[1])
    return im.crop((x, y, x + w, y + h))

def vgrad(img, stops):
    """stops: [(y_fraction, alpha)] dark overlay"""
    ys = np.linspace(0, 1, H); a = np.interp(ys, [s[0] for s in stops], [s[1] for s in stops])
    ov = Image.new('RGB', (W, H), BG); mask = Image.fromarray((np.tile(a[:, None], (1, W)) * 255).astype('uint8'))
    img.paste(ov, (0, 0), mask)

# ---------- styles ----------
def sA(p):
    img = glow(); logo(img, ''); pill(img, p.get('pill', 'New on the blog'), INK)
    y = headline(img, p['headline'], M, 520, p.get('hsize', 104), INK, max_lines=4)
    if p.get('body'): para(img, p['body'], M, y + 24, 34, mix(BG, INK, .85), 820)
    footer(img, p.get('footl', 'The Audio Box'), p.get('footr', 'Link in bio'), mix(BG, INK, .75)); return img

def sB(p):
    img = cover(p['photo'], W, H, tuple(p.get('pos', (0.5, 0.25))))
    vgrad(img, [(0, .55), (.25, 0), (.45, 0), (.82, .95), (1, .97)])
    logo(img, ''); pill(img, p.get('pill', 'Artist spotlight'), O, filled=True, textcol=DARK)
    d = ImageDraw.Draw(img); name = p['name'].rstrip('.') + '*.*'
    size = p.get('hsize', 140)
    f = U(size); lines = wrap_tokens(d, name, f, W - 2 * M)
    while len(lines) > 2 and size > 60: size -= 6; f = U(size); lines = wrap_tokens(d, name, f, W - 2 * M)
    body_h = 52 if p.get('body') else 0
    top = H - 150 - body_h - len(lines) * int(size * 1.02)
    y = headline(img, name, M, top, size, INK, max_lines=2)
    if p.get('body'): para(img, p['body'], M, y + 18, 32, mix(BG, INK, .85), W - 2 * M, w='Medium')
    footer(img, p.get('footl', 'Artist spotlight'), p.get('footr', ''), mix(BG, INK, .75)); return img

def sC(p):
    if not p.get('photo'):
        img = Image.new('RGB', (W, H), CREAM); logo(img, '-dark'); pill(img, p.get('pill', 'Quote'), DARK)
        d = ImageDraw.Draw(img); quote = '“' + p['quote'].strip('"“”') + '”'
        size = p.get('hsize', 104)
        spaced(d, (M, 400), p.get('kicker', 'Quote').upper(), I(26, 'Bold'), O, 4)
        headline(img, quote, M, 460, size, DARK, lh=1.08, max_lines=5)
        footer(img, p.get('footl', 'The Audio Box'), p.get('footr', '@theaudiobox_'), mix(CREAM, DARK, .75)); return img
    img = Image.new('RGB', (W, H), CREAM); ph = cover(p['photo'], W, H - 520, tuple(p.get('pos', (0.5, 0.25)))); img.paste(ph, (0, 0))
    logo(img, '')
    d = ImageDraw.Draw(img); quote = '“' + p['quote'].strip('"“”') + '”'
    f = U(62); lines = wrap_tokens(d, quote, f, W - 2 * M); qh = len(lines) * int(62 * 1.15)
    top = H - 140 - qh
    spaced(d, (M, top - 58), p.get('kicker', 'In their words').upper(), I(26, 'Bold'), O, 4)
    headline(img, quote, M, top, 62, DARK, lh=1.15, max_lines=4)
    footer(img, p.get('footl', ''), p.get('footr', ''), mix(CREAM, DARK, .7)); return img

def sD(p):
    img = Image.new('RGB', (W, H), CREAM); logo(img, '-dark'); pill(img, p.get('pill', 'Studio tip'), DARK)
    y = 330
    if p.get('big'):
        d = ImageDraw.Draw(img); f = U(p.get('bigsize', 400)); spaced(d, (M - 10, y - 40), p['big'], f, O, -0.06 * p.get('bigsize', 400)); y = 720
    y = headline(img, p['headline'], M, y, p.get('hsize', 96), DARK, max_lines=4)
    if p.get('body'): para(img, p['body'], M, y + 30, 34, mix(CREAM, DARK, .8), 880)
    footer(img, p.get('footl', 'Save for your next session'), p.get('footr', '@theaudiobox_'), mix(CREAM, DARK, .75)); return img

def sE(p):
    img = Image.new('RGB', (W, H), O); logo(img, '-black'); pill(img, p.get('pill', 'Members only'), DARK)
    y = headline(img, p['headline'], M, p.get('top', 430), p.get('hsize', 150), DARK, max_lines=4, track=-0.04, accent=DARK)
    if p.get('body'): para(img, p['body'], M, y + 40, 36, DARK, 840, lh=1.4, w='Medium')
    footer(img, p.get('footl', 'theaudiobox.co.uk'), p.get('footr', 'Link in bio'), DARK); return img

def wave(d, x, y, w, h, color, kind, seed=7):
    r = seed; n = int(w / 12)
    for i in range(n):
        r = (r * 9301 + 49297) % 233280; v = r / 233280
        env = (.55 + .4 * math.sin(i / 6) ** 2) if kind == 'after' else (.25 + .7 * v * abs(math.sin(i / 3)))
        hh = max(8, env * h)
        d.rounded_rectangle([x + i * 12, y + h / 2 - hh / 2, x + i * 12 + 7, y + h / 2 + hh / 2], radius=3.5, fill=color)

def sF(p):
    img = glow(0.55, ring=False); logo(img, ''); pill(img, p.get('pill', 'Hear the difference'), INK)
    d = ImageDraw.Draw(img); f = I(26, 'SemiBold')
    spaced(d, (M, 300), 'BEFORE', f, mix(BG, INK, .6), 4); wave(d, M, 350, W - 2 * M, 170, (107, 101, 94), 'before')
    spaced(d, (M, 580), 'AFTER', f, O, 4); wave(d, M, 630, W - 2 * M, 170, O, 'after')
    headline(img, p.get('headline', 'Same song.\n*Mixed properly.*'), M, 880, p.get('hsize', 80), INK, max_lines=3)
    footer(img, p.get('footl', 'Mixing & mastering'), p.get('footr', 'Swipe to listen'), mix(BG, INK, .75)); return img

def sG(p):
    img = glow(); logo(img, ''); pill(img, p.get('pill', 'Our work'), INK)
    S = 700; art = cover(p['cover'], S, S, (0.5, 0.3)); mask = Image.new('L', (S, S), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, S, S], radius=18, fill=255)
    sh = Image.new('L', (W, H), 0); ImageDraw.Draw(sh).rounded_rectangle([190, 270, 190 + S, 230 + S + 40], radius=30, fill=150)
    img.paste(Image.new('RGB', (W, H), (0, 0, 0)), (0, 0), sh.filter(ImageFilter.GaussianBlur(50)))
    img.paste(art, (190, 230), mask)
    y = headline(img, p['title'], M, 990, p.get('hsize', 70), INK, max_lines=2, align='center')
    d = ImageDraw.Draw(img)
    if p.get('sub'): y = para(img, p['sub'], M, y + 6, 30, mix(BG, INK, .75), W - 2 * M, w='Medium', align='center')
    roles = p.get('roles', []); f = I(24, 'SemiBold')
    ws = [d.textlength(r, font=f) + 44 for r in roles]; tot = sum(ws) + 14 * (len(ws) - 1); x = (W - tot) / 2; yy = y + 26
    for r, wv in zip(roles, ws):
        d.rounded_rectangle([x, yy, x + wv, yy + 46], radius=23, fill=mix(BG, O, .2)); d.text((x + 22, yy + 9), r, font=f, fill=O); x += wv + 14
    return img

def sH(p):
    img = Image.new('RGB', (W, H), BG)
    if p.get('photo'):
        ph = ImageOps.grayscale(cover(p['photo'], W, H, tuple(p.get('pos', (0.5, 0.3))))).convert('RGB')
        img = Image.blend(img, ImageOps.autocontrast(ph), 0.35)
        vgrad(img, [(0, .6), (.7, 1), (1, 1)])
    logo(img, ''); pill(img, p.get('pill', 'Artist development'), INK)
    d = ImageDraw.Draw(img); fb = U(300); bw = spaced(d, (M - 8, 380), p['big'], fb, INK, -15)
    if p.get('unit'): spaced(d, (M + bw + 20, 380 + 300 * 0.95 - 120 * 0.95), p['unit'], U(120), INK, -2)
    y = 720
    if p.get('line'): d.text((M, y), p['line'], font=I(40, 'SemiBold'), fill=INK); y += 110
    for b in p.get('bullets', []):
        d.text((M, y), '+', font=I(34, 'Medium'), fill=O); d.text((M + 32, y), b, font=I(34, 'Medium'), fill=mix(BG, INK, .85)); y += 56
    footer(img, p.get('footl', ''), p.get('footr', 'Link in bio'), mix(BG, INK, .75)); return img

def sI(p):
    img = Image.new('RGB', (W, H), BG); logo(img, ''); pill(img, p.get('pill', 'Monday push'), INK)
    headline(img, p['headline'], M, 360, p.get('hsize', 112), INK, max_lines=4)
    big = Image.new('RGBA', (W * 2, H * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(big)
    def bez(p0, p1, p2, p3, n=80):
        return [((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t * t * p2[0] + t ** 3 * p3[0],
                 (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t * t * p2[1] + t ** 3 * p3[1]) for t in [i / n for i in range(n + 1)]]
    pts = bez((-20, 1020), (260, 860), (520, 1080), (760, 940)) + bez((760, 940), (1000, 800), (980, 880), (1000, 890))[1:]
    d.line([(x * 2, y * 2) for x, y in pts], fill=INK + (255,), width=20, joint='curve')
    big = big.resize((W, H), Image.LANCZOS); img.paste(big, (0, 0), big)
    d = ImageDraw.Draw(img); d.rounded_rectangle([990, 870, 1060, 912], radius=10, fill=O); d.rectangle([1060, 882, 1080, 900], fill=INK)
    footer(img, p.get('footl', 'The Audio Box'), p.get('footr', '@theaudiobox_'), mix(BG, INK, .75)); return img


def press_logo(img, x=M, y=M, h=54):
    """TAB Press lockup: white TAB logo with small PRESS centred beneath between orange rules."""
    svg = os.path.join(ASSETS, 'tab-logo-white.svg'); out = tempfile.mktemp(suffix='.png')
    subprocess.run(['rsvg-convert', '-h', str(h), svg, '-o', out], check=True)
    L = Image.open(out).convert('RGBA'); img.paste(L, (x, y), L)
    d = ImageDraw.Draw(img); f = U(round(h * 0.3), 500); sp = h * 0.13; t = 'PRESS'
    tw = sum(d.textlength(c, font=f) + sp for c in t) - sp; cx = x + L.width / 2; ty = y + h + round(h * 0.2)
    spaced(d, (cx - tw / 2, ty), t, f, INK, sp)
    ry = ty + round(h * 0.17); gap = h * 0.25
    d.rectangle([x, ry, cx - tw / 2 - gap, ry + 2], fill=O); d.rectangle([cx + tw / 2 + gap, ry, x + L.width, ry + 2], fill=O)

def sP(p):
    """TAB Press write-up cover: full photo, press lockup, kicker pill, headline (*orange*), standfirst."""
    img = cover(p['photo'], W, H, tuple(p.get('pos', (0.5, 0.2))))
    vgrad(img, [(0, .6), (.2, 0), (.42, 0), (.72, .9), (1, .97)])
    press_logo(img); pill(img, p.get('pill', 'New music'), O, filled=True, textcol=DARK)
    size = p.get('hsize', 92); d = ImageDraw.Draw(img)
    lines = wrap_tokens(d, p['headline'], U(size), W - 2 * M)
    while len(lines) > 4 and size > 56: size -= 4; lines = wrap_tokens(d, p['headline'], U(size), W - 2 * M)
    body = p.get('body', ''); bl = 0
    if body:
        f = I(32, 'Regular'); cur = ''; bl = 1
        for w in body.split(' '):
            t = (cur + ' ' + w).strip()
            if cur and d.textlength(t, font=f) > W - 2 * M: bl += 1; cur = w
            else: cur = t
    top = H - 150 - (bl * 46 + 22 if body else 0) - len(lines) * int(size * 1.02)
    y = headline(img, p['headline'], M, top, size, INK, max_lines=4)
    if body: para(img, body, M, y + 8, 32, mix(BG, INK, .85), W - 2 * M)
    footer(img, p.get('footl', 'TAB Press'), p.get('footr', 'Read it: link in bio'), mix(BG, INK, .75)); return img

def press_logo_dark(img, x=M, y=M, h=54):
    svg = os.path.join(ASSETS, 'tab-logo-black.svg'); out = tempfile.mktemp(suffix='.png')
    subprocess.run(['rsvg-convert', '-h', str(h), svg, '-o', out], check=True)
    L = Image.open(out).convert('RGBA'); img.paste(L, (x, y), L)
    d = ImageDraw.Draw(img); f = U(round(h * 0.3), 500); sp = h * 0.13; t = 'PRESS'
    tw = sum(d.textlength(c, font=f) + sp for c in t) - sp; cx = x + L.width / 2; ty = y + h + round(h * 0.2)
    spaced(d, (cx - tw / 2, ty), t, f, DARK, sp)
    ry = ty + round(h * 0.17); gap = h * 0.25
    d.rectangle([x, ry, cx - tw / 2 - gap, ry + 2], fill=O); d.rectangle([cx + tw / 2 + gap, ry, x + L.width, ry + 2], fill=O)

def sPT(p):
    """TAB Press carousel text slide: glow, press lockup, pill, headline, body."""
    img = glow(0.75); press_logo(img); pill(img, p.get('pill', 'The story'), INK)
    y = headline(img, p['headline'], M, p.get('top', 400), p.get('hsize', 92), INK, max_lines=4)
    if p.get('body'): para(img, p['body'], M, y + 30, 36, mix(BG, INK, .86), W - 2 * M, lh=1.5)
    footer(img, p.get('footl', 'TAB Press'), p.get('footr', ''), mix(BG, INK, .7)); return img

def sPQ(p):
    """TAB Press quote slide: photo top, cream panel with the artist's words."""
    img = Image.new('RGB', (W, H), CREAM); ph = cover(p['photo'], W, H - 600, tuple(p.get('pos', (0.5, 0.2)))); img.paste(ph, (0, 0))
    vgrad(img, [(0, .5), (.16, 0), (1, 0)])
    press_logo(img)
    d = ImageDraw.Draw(img); quote = '“' + p['quote'].strip('"“”') + '”'
    size = p.get('hsize', 54); lines = wrap_tokens(d, quote, U(size), W - 2 * M)
    while len(lines) > 5 and size > 40: size -= 2; lines = wrap_tokens(d, quote, U(size), W - 2 * M)
    top = H - 150 - len(lines) * int(size * 1.18)
    spaced(d, (M, top - 58), p.get('kicker', 'In his words').upper(), I(26, 'Bold'), O, 4)
    headline(img, quote, M, top, size, DARK, lh=1.18, max_lines=5)
    footer(img, p.get('footl', 'TAB Press'), p.get('footr', ''), mix(CREAM, DARK, .7)); return img

def sPR(p):
    """TAB Press release slide: cover art, title, out-now line, where to read."""
    img = glow(0.9); press_logo(img); pill(img, p.get('pill', 'Out now'), O, filled=True, textcol=DARK)
    a = 600; art = cover(p['art'], a, a, (0.5, 0.5)); x = (W - a) // 2; y = 230
    sh = Image.new('RGBA', (a + 80, a + 80), (0, 0, 0, 0)); ImageDraw.Draw(sh).rectangle([40, 50, a + 40, a + 60], fill=(0, 0, 0, 150))
    sh = sh.filter(ImageFilter.GaussianBlur(24)); img.paste(sh, (x - 40, y - 40), sh); img.paste(art, (x, y))
    d = ImageDraw.Draw(img); f = U(76); t = p['title']; tw = d.textlength(t, font=f)
    d.text(((W - tw) / 2, y + a + 52), t, font=f, fill=INK)
    para(img, p.get('sub', ''), M, y + a + 160, 32, mix(BG, INK, .85), W - 2 * M, align='center')
    footer(img, p.get('footl', 'TAB Press'), p.get('footr', ''), mix(BG, INK, .7)); return img

STYLES = dict(PT=sPT, PQ=sPQ, PR=sPR, P=sP, A=sA, B=sB, C=sC, D=sD, E=sE, F=sF, G=sG, H=sH, I=sI)

def render(spec, out):
    img = STYLES[spec['style'].upper()](spec)
    img.convert('RGB').save(out, quality=spec.get('quality', 90))

if __name__ == '__main__':
    render(json.load(open(sys.argv[1])), sys.argv[2])
