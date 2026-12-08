#!/usr/bin/env python3
"""EPK builder: an artist's electronic press kit as a designed A4 PDF, in the artist's own look.

python3 tools/epk_build.py epk/src/SLUG.json OUT.pdf [--png PREFIX]

SLUG.json
{
  "artist": "1Fourteen4", "line": "London, UK / Melodic rap", "tagline": "One Look.",
  "style": "bold" | "wide" | "clean",            type pairing (Anton / Unbounded / Inter headings)
  "colors": {"bg": "#111", "ink": "#f4f1ec", "accent": "#f5b14c"} | {} (auto from the first photo),
  "photos": ["path.jpg", ...], "pos": ["50% 20%", ...], "credit": "Photography by …",
  "bio": "paragraphs, blank line between",
  "release": {"title", "date", "label", "url", "verb": "Stream" | "Pre-save", "art": "path.jpg", "about": "one or two lines"},
  Any text written as [[like this]] is shown as a highlighted "still to add" placeholder (links/urls too).
  "quote": {"text", "by"},
  "highlights": {"title": "Selected live appearances", "items": ["Afro Diverse", "QUBE"]},
  "stats": [{"n": "250K", "label": "Spotify streams"}],
  "press": [{"text": "…", "by": "Outlet"}],
  "links": [{"label": "Spotify", "url": "https://…"}],
  "contact": {"title": "Bookings & press", "name": "Kori Bennett", "company": "Mega Management", "email": "…", "phone": ""},
  "credit_tab": true                               small "EPK by The Audio Box" line
}
Page 2 is added only when there are extra photos, press quotes or stats.
"""
import base64, colorsys, html, io, json, os, re, sys, tempfile
from PIL import Image, ImageOps
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); FD = os.path.join(HERE, 'fonts')
E = lambda s: html.escape(str(s or ''), quote=True)

def data_url(path, maxw=1600, q=84):
    im = ImageOps.exif_transpose(Image.open(path)).convert('RGB'); im.thumbnail((maxw, maxw))
    b = io.BytesIO(); im.save(b, 'JPEG', quality=q); return 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()

def font_url(name):
    return 'data:font/ttf;base64,' + base64.b64encode(open(os.path.join(FD, name), 'rb').read()).decode()

def hexc(rgb): return '#%02x%02x%02x' % tuple(int(max(0, min(255, c))) for c in rgb)
def lum(rgb):
    def ch(c):
        c /= 255; return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb; return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)
def contrast(a, b):
    la, lb = sorted([lum(a), lum(b)], reverse=True); return (la + 0.05) / (lb + 0.05)

def palette(path):
    """Dark background + light ink + an accent taken from the photo's most vivid colour."""
    im = ImageOps.exif_transpose(Image.open(path)).convert('RGB'); im.thumbnail((200, 200))
    cols = im.quantize(12, method=Image.Quantize.MEDIANCUT).convert('RGB').getcolors(200 * 200)
    cols = sorted(cols, reverse=True)
    def hsv(c): return colorsys.rgb_to_hsv(*[x / 255 for x in c])
    bg = (16, 15, 14)
    dark = [c for n, c in cols if hsv(c)[2] < 0.45]
    if dark:
        h, s, v = hsv(dark[0]); bg = tuple(int(x * 255) for x in colorsys.hsv_to_rgb(h, min(s, 0.35), 0.09))
    best, score = None, -1
    for n, c in cols:
        h, s, v = hsv(c)
        sc = s * 1.4 + v - abs(v - 0.85) + (n / (200 * 200)) * 2
        if s > 0.3 and v > 0.45 and sc > score: best, score = c, sc
    if not best: best = (240, 74, 18)
    h, s, v = hsv(best); acc = tuple(int(x * 255) for x in colorsys.hsv_to_rgb(h, max(s, 0.55), max(v, 0.85)))
    ink = (244, 240, 233)
    if contrast(acc, bg) < 4.5:
        acc = tuple(int(x * 255) for x in colorsys.hsv_to_rgb(h, max(s, 0.5), 1.0))
    return {'bg': hexc(bg), 'ink': hexc(ink), 'accent': hexc(acc)}

STYLES = {
    'bold': ("'Anton'", 400, 'uppercase', '-.005em', 1.0, 'Anton.ttf'),
    'wide': ("'Unbounded'", 700, 'none', '-.03em', 0.78, 'Unbounded.ttf'),
    'clean': ("'Inter'", 700, 'none', '-.035em', 0.86, None),
}

def paras(t): return ''.join(f'<p>{E(p.strip())}</p>' for p in re.split(r'\n\s*\n', t or '') if p.strip())

def build_html(d, base):
    P = lambda p: os.path.join(base, p) if p and not os.path.isabs(p) else p
    photos = [P(p) for p in d.get('photos', []) if p]
    pos = d.get('pos', []) + ['50% 25%'] * 6
    col = {**(palette(photos[0]) if photos else {'bg': '#111', 'ink': '#f4f1ec', 'accent': '#f04a12'}), **{k: v for k, v in (d.get('colors') or {}).items() if v}}
    fam, wt, tt, ls, scale, ff = STYLES.get(d.get('style', 'bold'), STYLES['bold'])
    faces = f"@font-face{{font-family:Inter;src:url({font_url('Inter-Regular.otf')});font-weight:400}}@font-face{{font-family:Inter;src:url({font_url('Inter-SemiBold.otf')});font-weight:600}}@font-face{{font-family:Inter;src:url({font_url('Inter-Bold.otf')});font-weight:700}}"
    if ff == 'Anton.ttf': faces += f"@font-face{{font-family:Anton;src:url({font_url(ff)})}}"
    if ff == 'Unbounded.ttf': faces += f"@font-face{{font-family:Unbounded;src:url({font_url(ff)});font-weight:200 900}}"
    r = d.get('release') or {}; q = d.get('quote') or {}; hl = d.get('highlights') or {}; c = d.get('contact') or {}
    ph = lambda u: str(u or '').startswith('[[')
    links = ''.join(f'<span class="todo-l">{E(l["label"])} {E(l["url"])}</span>' if ph(l.get('url')) else f'<a href="{E(l["url"])}">{E(l["label"])}</a>' for l in d.get('links', []) if l.get('url'))
    name = d['artist']; nsize = min(150, int(1500 / max(6, len(name)) * scale * (1.5 if d.get('style', 'bold') == 'bold' else 1)))
    hero = f'<div class="hero" style="background-image:url({data_url(photos[0])});background-position:{E(pos[0])}"></div>' if photos else ''
    rel = f'''<section class="rel"><h3>Music</h3>{f'<img src="{data_url(P(r["art"]), 700)}" alt="">' if r.get('art') else ''}<div><b class="hd t">{E(r.get('title'))}</b>
<span class="meta">{E(' / '.join(x for x in [r.get('date'), r.get('label')] if x))}</span>{f'<p>{E(r["about"])}</p>' if r.get('about') else ''}{(f'<span class="go">{E(r.get("verb", "Stream"))} {E(r.get("title", ""))} → {E(r["url"])}</span>' if ph(r.get('url')) else f'<a class="go" href="{E(r["url"])}">{E(r.get("verb", "Stream"))} {E(r.get("title", ""))} →</a>') if r.get('url') else ''}</div></section>''' if r.get('title') else ''
    quote = f'<blockquote><p>“{E(q["text"].strip("“”\""))}”</p><cite>{E(q.get("by", name))}</cite></blockquote>' if q.get('text') else ''
    hls = f'<section class="hl"><h3>{E(hl.get("title", "Highlights"))}</h3>{"".join(f"<b class=\"hd\">{E(i)}</b>" for i in hl.get("items", []))}</section>' if hl.get('items') else ''
    contact = f'''<section class="ct"><h3>{E(c.get('title', 'Bookings & press'))}</h3><div><span>{E(' / '.join(x for x in [c.get('name'), c.get('company')] if x))}</span>{f'<a href="mailto:{E(c["email"])}">{E(c["email"])}</a>' if c.get('email') else ''}{f'<span>{E(c["phone"])}</span>' if c.get('phone') else ''}</div></section>''' if any(c.get(k) for k in ('name', 'email', 'phone')) else ''
    tabc = '<div class="tabc">EPK by The Audio Box · theaudiobox.co.uk</div>' if d.get('credit_tab', True) else ''
    p2 = ''
    extra, press, stats = photos[1:4], d.get('press', []), d.get('stats', [])
    if extra or press or stats:
        gal = f'<div class="gal n{len(extra)}">' + ''.join(f'<div style="background-image:url({data_url(p, 1200)});background-position:{E(pos[i + 1])}"></div>' for i, p in enumerate(extra)) + '</div>' if extra else ''
        st = f'<section class="stats">{"".join(f"<div><b class=\"hd\">{E(s.get('n'))}</b><span>{E(s.get('label'))}</span></div>" for s in stats)}</section>' if stats else ''
        pr = f'<section class="press"><h3>Press</h3>{"".join(f"<blockquote class=\"sm\"><p>“{E(x['text'].strip('“”'))}”</p><cite>{E(x.get('by', ''))}</cite></blockquote>" for x in press)}</section>' if press else ''
        p2 = f'<div class="page p2"><header class="mini"><b class="hd">{E(name)}</b><span>{E(d.get("line"))}</span></header>{gal}{st}{pr}{f"<div class=\"credit\">{E(d.get('credit'))}</div>" if d.get("credit") and extra else ""}<footer>{f"<nav>{links}</nav>" if links else ""}{tabc}</footer></div>'
    css = f'''{faces}
@page{{size:A4;margin:0}}*{{box-sizing:border-box;margin:0;padding:0}}
:root{{--bg:{col['bg']};--ink:{col['ink']};--ac:{col['accent']};--dim:color-mix(in srgb,var(--ink) 62%,transparent);--line:color-mix(in srgb,var(--ink) 16%,transparent)}}
html,body{{background:var(--bg);color:var(--ink);font-family:Inter,sans-serif;line-height:1.55;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.page{{width:210mm;height:297mm;position:relative;overflow:hidden;page-break-after:always;padding:0 14mm 12mm;display:flex;flex-direction:column}}
.page:last-child{{page-break-after:auto}}
.hd{{font-family:{fam},Inter,sans-serif;font-weight:{wt};text-transform:{tt};letter-spacing:{ls};line-height:.95}}
h3{{font:700 7.5pt Inter;letter-spacing:.22em;text-transform:uppercase;color:var(--ac);margin-bottom:3mm}}
a{{color:var(--ac);text-decoration:none;font-weight:600}}
.hero{{position:absolute;inset:0 0 auto 0;height:var(--hh,128mm);background-size:cover}}
.hero::after{{content:'';position:absolute;inset:0;background:linear-gradient(180deg,color-mix(in srgb,var(--bg) 35%,transparent) 0,transparent 25%,transparent 55%,var(--bg) 100%)}}
.kit{{position:relative;z-index:2;padding-top:10mm;font:700 7.5pt Inter;letter-spacing:.24em;text-transform:uppercase;display:flex;align-items:center;gap:3mm}}.kit i{{width:8mm;height:1.5px;background:var(--ac)}}
.name{{position:relative;z-index:2;margin-top:calc(var(--hh,128mm) - 52mm);font-size:{nsize}pt;color:var(--ink);white-space:nowrap;line-height:.9}}
.line{{position:relative;z-index:2;display:flex;justify-content:space-between;align-items:baseline;gap:6mm;margin:3mm 0 7mm;font-weight:600;font-size:11pt;color:var(--dim)}}.line em{{font-style:normal;color:var(--ac)}}
.cols{{display:grid;grid-template-columns:1.25fr 1fr;gap:9mm;flex:1;min-height:0;overflow:hidden}}
body{{font-size:var(--fs,10.5pt)}}
.bio p{{margin-bottom:3mm}}.bio p:first-of-type{{font-size:1.08em;color:var(--ink)}}.bio{{color:color-mix(in srgb,var(--ink) 86%,transparent)}}
blockquote{{margin:4mm 0 0;padding-left:4mm;border-left:2px solid var(--ac)}}blockquote p{{font-weight:600;font-size:1.08em;line-height:1.4;color:var(--ink)}}cite{{display:block;margin-top:1.5mm;font:700 7pt Inter;letter-spacing:.2em;text-transform:uppercase;font-style:normal;color:var(--ac)}}
.side{{display:flex;flex-direction:column;gap:7mm}}
.rel img{{width:26mm;height:26mm;object-fit:cover;border-radius:1.5mm;float:left;margin:0 4mm 3mm 0}}.rel .t{{font-size:1.9em;display:block;margin:1mm 0}}.rel .meta{{display:block;color:var(--dim);font-size:.86em;margin-bottom:2mm}}.rel p{{font-size:.9em;clear:both;color:color-mix(in srgb,var(--ink) 85%,transparent)}}.rel .go{{display:inline-block;margin-top:2mm;font-size:.9em}}.rel::after{{content:'';display:block;clear:both}}
.hl b{{display:block;font-size:1.6em;margin-bottom:1.5mm}}
footer{{margin-top:auto;padding-top:5mm;border-top:1px solid var(--line);display:flex;flex-direction:column;gap:4mm}}
.ct{{display:flex;justify-content:space-between;align-items:flex-end;gap:6mm;background:color-mix(in srgb,var(--ink) 6%,transparent);border-left:2px solid var(--ac);padding:4mm 5mm}}.ct h3{{margin:0 0 1.5mm}}.ct div{{display:flex;flex-direction:column;gap:.5mm;font-weight:600}}.ct div:last-child{{align-items:flex-end;text-align:right}}
nav{{display:flex;flex-wrap:wrap;gap:2mm 6mm;font-size:9.5pt}}
.todo{{background:color-mix(in srgb,var(--ac) 16%,transparent);color:var(--ac);outline:1px dashed var(--ac);outline-offset:1px;border-radius:2px;padding:0 1.2mm;font-weight:600;font-style:normal;font-family:Inter,sans-serif;text-transform:none;letter-spacing:0;-webkit-box-decoration-break:clone;box-decoration-break:clone}}
.hd .todo{{font-size:.5em;vertical-align:middle}}.todo-l{{font-weight:600}}
.tabc{{font-size:6.5pt;letter-spacing:.18em;text-transform:uppercase;color:var(--dim)}}
.credit{{font-size:7.5pt;color:var(--dim);position:relative;z-index:2}}
.mini{{display:flex;justify-content:space-between;align-items:baseline;padding:11mm 0 6mm;border-bottom:1px solid var(--line);margin-bottom:6mm}}.mini b{{font-size:22pt}}.mini span{{color:var(--dim);font-weight:600}}
.gal{{display:grid;gap:3mm;flex:1;min-height:150mm;margin-bottom:7mm}}.gal div{{background-size:cover;border-radius:1.5mm}}.gal.n1{{grid-template-columns:1fr}}.gal.n2{{grid-template-columns:1fr 1fr}}.gal.n3{{grid-template-columns:1.3fr 1fr;grid-template-rows:1fr 1fr}}.gal.n3 div:first-child{{grid-row:span 2}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(35mm,1fr));gap:5mm;margin-bottom:7mm}}.stats b{{display:block;font-size:26pt;color:var(--ac)}}.stats span{{font-size:8.5pt;color:var(--dim)}}
.press blockquote.sm{{margin-bottom:4mm}}
'''
    body = f'''<div class="page p1">{hero}<div class="kit"><i></i>Electronic press kit</div>
<h1 class="name hd">{E(name)}</h1><div class="line"><span>{E(d.get('line'))}</span>{f'<em>{E(d["tagline"])}</em>' if d.get('tagline') else ''}</div>
<div class="cols"><div class="bio"><h3>Biography</h3>{paras(d.get('bio'))}{quote}</div><div class="side">{rel}{hls}</div></div>
{f'<div class="credit" style="margin-top:3mm">{E(d["credit"])}</div>' if d.get('credit') and not p2 else ''}
<footer>{contact}{f'<nav>{links}</nav>' if links and not p2 else ''}{tabc if not p2 else ''}</footer></div>{p2}'''
    body = re.sub(r'\[\[(.+?)\]\]', r'<mark class="todo">\1</mark>', body)
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>{body}{FIT}</body></html>', col

FIT = '''<script>
document.fonts.ready.then(function(){
  const r=document.documentElement, n=document.querySelector('.name');
  // name: fill the width on one line
  let s=parseFloat(getComputedStyle(n).fontSize); const w=n.clientWidth;
  n.style.fontSize='400px'; let lo=20, hi=400; while(hi-lo>1){const m=(lo+hi)/2; n.style.fontSize=m+'px'; (n.scrollWidth>w?hi=m:lo=m);} n.style.fontSize=Math.min(lo, 190)+'px';
  // body: shrink hero, then text, until page 1 fits
  const cols=document.querySelector('.p1 .cols'); let hh=128, fs=10.5;
  const over=()=>cols.scrollHeight>cols.clientHeight+1;
  const room=()=>{const t=cols.getBoundingClientRect(); let m=0; cols.querySelectorAll(':scope > * > *').forEach(e=>{m=Math.max(m,e.getBoundingClientRect().bottom-t.top)}); return t.height-m;};
  while(!over() && room()>40 && hh<182){hh+=4; r.style.setProperty('--hh',hh+'mm'); if(over()){hh-=4; r.style.setProperty('--hh',hh+'mm'); break;}}
  while(over() && hh>96){hh-=4; r.style.setProperty('--hh',hh+'mm');}
  while(over() && fs>8.6){fs-=.2; r.style.setProperty('--fs',fs+'pt');}
  document.body.dataset.fit=over()?'overflow':'ok';
});
</script>'''

def render(src, out, png=None):
    d = json.load(open(src, encoding='utf-8')); base = ROOT
    doc, col = build_html(d, base)
    from playwright.sync_api import sync_playwright
    tmp = tempfile.mktemp(suffix='.html'); open(tmp, 'w', encoding='utf-8').write(doc)
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(); pg.goto('file://' + tmp); pg.wait_for_function('document.body.dataset.fit', timeout=15000)
        if pg.evaluate('document.body.dataset.fit') != 'ok': print('WARNING: page 1 text is too long to fit; shorten the bio', file=sys.stderr)
        pg.pdf(path=out, format='A4', print_background=True, prefer_css_page_size=True)
        if png:
            pg.set_viewport_size({'width': 794, 'height': 1123})
            n = pg.evaluate("document.querySelectorAll('.page').length")
            for i in range(n):
                pg.locator('.page').nth(i).screenshot(path=f'{png}-{i + 1}.png')
        b.close()
    print('epk', out, col)

if __name__ == '__main__':
    a = sys.argv[1:]; png = a[a.index('--png') + 1] if '--png' in a else None
    render(a[0], a[1], png)
