#!/usr/bin/env python3
"""TAB Press builder.

python3 tools/press_build.py            -> rebuilds every write-up in press/src/*.json, press/index.html and press/press.json
python3 tools/press_build.py ig SLUG    -> renders the Instagram cover to ig/press/SLUG.jpg (tab_v2 style P)

press/src/SLUG.json
{
  "slug": "1fourteen4-motivation",
  "status": "preview" | "live",        preview = unlisted page at press/p/TOKEN.html (noindex), not on the TAB Press page
  "token": "random string",            for the preview URL
  "date": "2026-12-11",                publish date shown on the article
  "kicker": "New music",
  "artist": "1Fourteen4", "handle": "instagram handle without @ (optional; links to their TAB spotlight if they have one)",
  "title": "1Fourteen4 turns loss into *“Motivation”*",      *stars* = orange
  "standfirst": "...",
  "photo": "press/img/x.jpg", "pos": "50% 20%", "credit": "Kori Bennett",
  "art": "press/img/x-art.jpg",
  "release": {"title": "Motivation", "date": "Friday 11 December 2026", "label": "MM Recordings", "url": "https://..."},
  "embed": "spotify or youtube URL (optional)",
  "links": [{"label": "Spotify", "url": "..."}],
  "body": "paragraphs separated by blank lines; '## Heading'; '[quote]' places the pull quote; '[photo]' places the second image",
  "quote": {"text": "...", "by": "1Fourteen4"},
  "quoteKicker": "In his words",                 (optional; default "In their words")
  "carousel": [{"pill": "The story", "headline": "Some records are made for the *moment.*", "body": "..."}, ...]   (optional Instagram carousel text slides)
}
"""
import glob, html, json, os, re, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
SITE = 'https://theaudiobox.co.uk'
E = lambda s: html.escape(str(s or ''), quote=True)

def stars(t):
    out, on = '', False
    for part in re.split(r'(\*)', E(t)):
        if part == '*': out += '</em>' if on else '<em>'; on = not on
        else: out += part
    return out + ('</em>' if on else '')
SITENAV = '<nav class="sitenav" aria-label="The Audio Box"><a href="/">Home</a><a href="/#spotlight">Spotlights</a><a href="/#services">Services</a><a href="/#blog">Blog</a></nav>'
plain = lambda t: str(t or '').replace('*', '')

def fmt_date(iso):
    import datetime as dt
    d = dt.date.fromisoformat(iso); return f'{d.day} {d.strftime("%b %Y")}'

def read_time(body):
    return max(1, round(len(re.findall(r'\w+', body)) / 220))

def spotlight_handles():
    s = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    block = s.split('const SPOTLIGHTS')[1].split('\n];')[0]
    return {h.lower() for h in re.findall(r"handle:\s*[\"']([^\"']+)", block)}

LOGO = '<a class="pl" href="/press/" aria-label="TAB Press"><img src="/assets/tab-logo-white.svg" alt="The Audio Box"><span class="pw"><i></i><span>PRESS</span><i></i></span></a>'
HEAD = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{title}</title><meta name="description" content="{desc}">{robots}
<meta property="og:type" content="{ogtype}"><meta property="og:title" content="{ogt}"><meta property="og:description" content="{desc}"><meta property="og:image" content="{img}"><meta property="og:url" content="{url}"><meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{url}"><link rel="icon" href="/assets/favicon-32.png"><link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Unbounded:wght@400;500;600;700;800&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/press/press.css"></head><body class="{cls}">'''
FOOT = '''<footer class="pf"><div class="pf-in">%s<p>Write-ups on new music from independent artists, by The Audio Box.</p>
<nav><a href="/press/">All write-ups</a><a href="/press/#request">Request a write-up</a><a href="/">theaudiobox.co.uk</a><a href="https://instagram.com/theaudiobox_" target="_blank" rel="noopener">Instagram</a></nav><small>© The Audio Box</small></div></footer>
<script>document.querySelectorAll('[data-share]').forEach(function(b){b.onclick=function(){var u=location.href.split('#')[0],t=document.title;if(navigator.share){navigator.share({title:t,url:u}).catch(function(){})}else if(navigator.clipboard){navigator.clipboard.writeText(u).then(function(){b.textContent='Link copied'})}}})</script>
</body></html>''' % LOGO

def embed(u):
    if not u: return ''
    m = re.search(r'open\.spotify\.com/(track|album|artist|playlist)/([A-Za-z0-9]+)', u)
    if m: return f'<div class="embed sp"><iframe src="https://open.spotify.com/embed/{m[1]}/{m[2]}" loading="lazy" allow="encrypted-media" title="Listen on Spotify"></iframe></div>'
    m = re.search(r'(?:youtu\.be/|v=)([\w-]{11})', u)
    if m: return f'<div class="embed yt"><iframe src="https://www.youtube-nocookie.com/embed/{m[1]}" loading="lazy" allowfullscreen title="Watch on YouTube"></iframe></div>'
    return ''

def article(d, spots):
    slug, live = d['slug'], d.get('status') == 'live'
    path = f'/press/{slug}.html' if live else f'/press/p/{d["token"]}.html'
    q = d.get('quote') or {}
    blocks = []
    for i, b in enumerate([x.strip() for x in re.split(r'\n\s*\n', d.get('body', '')) if x.strip()]):
        if b == '[quote]':
            if q.get('text'): blocks.append(f'<blockquote class="q"><p>“{E(q["text"].strip("“”\""))}”</p><cite>{E(q.get("by", d["artist"]))}</cite></blockquote>')
        elif b == '[photo]':
            if d.get('art'): blocks.append(f'<figure class="fig"><img src="/{E(d["art"])}" alt="{E(d["release"]["title"]) if d.get("release") else ""} artwork" loading="lazy"><figcaption>“{E((d.get("release") or {}).get("title", ""))}”, official artwork</figcaption></figure>')
        elif b.startswith('## '): blocks.append(f'<h2>{E(b[3:])}</h2>')
        else: blocks.append(f'<p>{E(b)}</p>')
    r = d.get('release') or {}
    links = ''.join(f'<a href="{E(l["url"])}" target="_blank" rel="noopener">{E(l["label"])}</a>' for l in d.get('links', []))
    listen = f'''<section class="listen">{f'<img src="/{E(d["art"])}" alt="">' if d.get('art') else ''}<div><span class="kick">Listen</span><b>{E(r.get('title', ''))}</b><small>{E(' · '.join(x for x in [d['artist'], r.get('label'), r.get('date')] if x))}</small>
{f'<a class="btn" href="{E(r["url"])}" target="_blank" rel="noopener">Stream {E(r.get("title", ""))}</a>' if r.get('url') else ''}</div></section>{embed(d.get('embed'))}{f'<nav class="links">{links}</nav>' if links else ''}'''
    spot = f'<a class="spot" href="/#spotlights"><span class="kick">Artist spotlight</span><b>{E(d["artist"])} is one of our spotlight artists</b><small>See their spotlight →</small></a>' if d.get('handle') and d['handle'].lstrip('@').lower() in spots else ''
    meta = ' · '.join(x for x in [fmt_date(d['date']), f'{read_time(d.get("body", ""))} min read', f'Photo: {d["credit"]}' if d.get('credit') else ''] if x)
    preview = '' if live else '<div class="pv">Preview for approval. This page isn’t public on the TAB Press page yet.</div>'
    h = HEAD.format(title=E(f'{plain(d["title"])} | TAB Press'), desc=E(d.get('standfirst')), robots='' if live else '<meta name="robots" content="noindex,nofollow">',
                    ogtype='article', ogt=E(plain(d['title'])), img=E(f'{SITE}/{d["photo"]}'), url=E(SITE + path), cls='art')
    page = f'''{h}{preview}<header class="hero" style="--ph:url('/{E(d['photo'])}');--pos:{E(d.get('pos', '50% 20%'))}"><div class="top">{LOGO}{SITENAV}</div><div class="subnav"><a href="/press/">&larr; All write-ups</a></div>
<div class="in"><span class="kick">TAB Press · {E(d.get('kicker', 'New music'))}</span><h1>{stars(d['title'])}</h1><p class="s">{E(d.get('standfirst'))}</p></div></header>
<main class="wrap"><div class="meta"><span>{E(meta)}</span><button type="button" class="share" data-share>Share</button></div>
<article class="body">{''.join(blocks)}</article>{listen}{spot}
<section class="join"><h3>Hear it first.</h3><p>Join The Audio Box free for new music, write-ups and studio tips in your inbox every Friday.</p><a class="btn" href="/">Join free</a></section>
<section class="req"><p>Releasing something soon? <a href="/press/#request">Request a TAB Press write-up</a></p></section></main>{FOOT}'''
    return path, page

def index(items):
    lead, rest = (items[0], items[1:]) if items else (None, [])
    card = lambda d: f'''<a class="card" href="/press/{E(d['slug'])}.html"><span class="ph"><img src="/{E(d['photo'])}" alt="" loading="lazy" style="object-position:{E(d.get('pos', '50% 20%'))}"></span><span class="kick">{E(d.get('kicker', 'New music'))} · {E(fmt_date(d['date']))}</span><b>{stars(d['title'])}</b><small>{E(d.get('standfirst'))}</small></a>'''
    leadh = f'''<a class="lead" href="/press/{E(lead['slug'])}.html" style="--ph:url('/{E(lead['photo'])}');--pos:{E(lead.get('pos', '50% 20%'))}"><span class="in"><span class="kick">Latest · {E(lead.get('kicker', 'New music'))} · {E(fmt_date(lead['date']))}</span><b>{stars(lead['title'])}</b><small>{E(lead.get('standfirst'))}</small><span class="go">Read the write-up →</span></span></a>''' if lead else '<p class="empty">The first write-ups land soon.</p>'
    mail = 'mailto:theaudiobox.pr@gmail.com?subject=' + 'TAB%20Press%20write-up%20request' + '&body=' + re.sub(' ', '%20', 'Artist name:%0AInstagram:%0ARelease title:%0ARelease date:%0ALink to the music (private link is fine):%0A%0APlease attach your EPK, press photos and any info about the release.')
    h = HEAD.format(title='TAB Press | The Audio Box', desc='Write-ups on new music from independent artists, by The Audio Box.', robots='', ogtype='website', ogt='TAB Press', img=E(f'{SITE}/{lead["photo"]}' if lead else f'{SITE}/og.jpg'), url=SITE + '/press/', cls='idx')
    return f'''{h}<header class="itop"><div class="top">{LOGO}{SITENAV}</div>
<div class="mast"><h1>TAB <em>Press</em></h1><p>Write-ups on new music from independent artists. Releases, projects and the stories behind them.</p></div></header>
<main class="wrap wide">{leadh}{f'<h2 class="sec">More write-ups</h2><div class="grid">{"".join(card(d) for d in rest)}</div>' if rest else ''}
<section class="request" id="request"><div><span class="kick">Request a write-up</span><h2>Got a release coming?</h2><p>Send us your EPK, press photos and the details of your release or project. If it’s a fit, we’ll write it up, send it to you to approve, and publish it here and on our Instagram.</p></div><a class="btn" href="{mail}">Request a write-up</a></section></main>{FOOT}'''

def build():
    spots = spotlight_handles(); live = []
    for f in sorted(glob.glob(os.path.join(ROOT, 'press/src/*.json'))):
        d = json.load(open(f, encoding='utf-8')); path, page = article(d, spots)
        out = os.path.join(ROOT, path.lstrip('/')); os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, 'w', encoding='utf-8').write(page); print('built', path)
        if d.get('status') == 'live':
            live.append(d); stale = os.path.join(ROOT, f'press/p/{d.get("token")}.html')
            if d.get('token') and os.path.exists(stale): os.remove(stale)
    live.sort(key=lambda d: d['date'], reverse=True)
    open(os.path.join(ROOT, 'press/index.html'), 'w', encoding='utf-8').write(index(live))
    json.dump([{'slug': d['slug'], 'url': f'/press/{d["slug"]}.html', 'title': plain(d['title']), 'artist': d['artist'], 'handle': (d.get('handle') or '').lstrip('@').lower(), 'date': d['date'], 'photo': d['photo'], 'kicker': d.get('kicker', 'New music')} for d in live],
              open(os.path.join(ROOT, 'press/press.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(len(live), 'live')

def ig(slug):
    """Cover post ig/press/SLUG.jpg, plus a carousel ig/press/SLUG-01.jpg… when the src has "carousel":
    [{"pill","headline","body"}, …] text slides. Carousel = cover, first text slide, quote (if any), other text slides, release slide (if art)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import tab_v2
    d = json.load(open(os.path.join(ROOT, f'press/src/{slug}.json'), encoding='utf-8'))
    x, y = [float(v.strip('%')) / 100 for v in d.get('pos', '50% 20%').split()]
    os.makedirs(os.path.join(ROOT, 'ig/press'), exist_ok=True); out = os.path.join(ROOT, f'ig/press/{slug}.jpg')
    photo = os.path.join(ROOT, d['photo']); cov = {'style': 'P', 'photo': photo, 'pos': [x, y], 'pill': d.get('kicker', 'New music'), 'headline': d['title'], 'body': d.get('igLine', '')}
    tab_v2.render(cov, out); print('ig', out)
    car = [c for c in d.get('carousel') or [] if c.get('headline')]
    if not car: return
    q = (d.get('quote') or {}).get('text'); r = d.get('release') or {}
    slides = [dict(cov, footr='Swipe →'), {'style': 'PT', **car[0]}]
    if q: slides.append({'style': 'PQ', 'photo': photo, 'pos': [x, max(0, y - 0.06)], 'quote': q, 'kicker': d.get('quoteKicker', 'In their words')})
    slides += [{'style': 'PT', **c} for c in car[1:]]
    if d.get('art'): slides.append({'style': 'PR', 'art': os.path.join(ROOT, d['art']), 'pill': 'Out now', 'title': r.get('title', ''), 'sub': f"{d['artist']} · {d.get('igLine', '').rstrip('.')}\nRead the full write-up on TAB Press: link in bio"})
    n = len(slides)
    for i, sp in enumerate(slides, 1):
        if i > 1: sp.setdefault('footr', f'{i}/{n}')
        o = os.path.join(ROOT, f'ig/press/{slug}-{i:02d}.jpg'); tab_v2.render(sp, o); print('slide', o)

if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == 'ig': ig(sys.argv[2])
    else: build()
