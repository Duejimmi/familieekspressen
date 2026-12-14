"""Gør web-udgaven klar til 'Føj til hjemmeskærm' (iPhone/iPad/Android). Brug: pwa.py <mappe>"""
import sys, json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
D = Path(sys.argv[1])
NAVY, GOLD = (12, 20, 42), (250, 200, 121)


def icon(size):
    s = size * 4
    im = Image.new('RGB', (s, s), NAVY)
    d = ImageDraw.Draw(im)
    for y in range(s):  # blød nattehimmel
        t = y / s
        d.line([(0, y), (s, y)], fill=tuple(int(NAVY[i] * (1 - t) + (35, 40, 85)[i] * t) for i in range(3)))
    glow = Image.new('L', (s, s), 0)
    ImageDraw.Draw(glow).ellipse([s * .2, s * .2, s * .8, s * .8], fill=70)
    im = Image.composite(Image.new('RGB', (s, s), (60, 60, 120)), im, glow.filter(ImageFilter.GaussianBlur(s * .12)))
    d = ImageDraw.Draw(im)
    # lydspor-bølgen fra logoet
    bars = [.10, .22, .36, .30, .46, .30, .20]
    w = s * .055; gap = s * .095; x0 = s / 2 - gap * 3
    for i, h in enumerate(bars):
        x = x0 + i * gap; hh = s * h
        d.rounded_rectangle([x - w / 2, s * .58 - hh / 2, x + w / 2, s * .58 + hh / 2], radius=w / 2, fill=GOLD)
    # lille måne
    cx, cy, r = s * .72, s * .24, s * .085
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 236, 190))
    d.ellipse([cx - r * .45, cy - r * 1.15, cx + r * 1.5, cy + r * .75], fill=NAVY)
    return im.resize((size, size), Image.LANCZOS)


for n in (180, 192, 512):
    icon(n).save(D / f'ikon-{n}.png')
(D / 'manifest.webmanifest').write_text(json.dumps({
    'name': 'Lydspor · Godnathistorier', 'short_name': 'Lydspor', 'lang': 'da',
    'start_url': './', 'scope': './', 'display': 'standalone', 'orientation': 'any',
    'background_color': '#0c142a', 'theme_color': '#0c142a',
    'icons': [{'src': 'ikon-192.png', 'sizes': '192x192', 'type': 'image/png'},
              {'src': 'ikon-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'any maskable'}]},
    ensure_ascii=False, indent=1), encoding='utf-8')
# Netlify: cache lyd og billeder længe (filnavnene ændres, når indholdet ændres)
(D / '_headers').write_text('/filer/*\n  Cache-Control: public, max-age=31536000, immutable\n/\n  Cache-Control: no-cache\n')
html = (D / 'index.html').read_text(encoding='utf-8')
head = ('<link rel="manifest" href="manifest.webmanifest">\n'
        '<link rel="apple-touch-icon" href="ikon-180.png">\n'
        '<meta name="apple-mobile-web-app-capable" content="yes">\n'
        '<meta name="mobile-web-app-capable" content="yes">\n'
        '<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">\n'
        '<meta name="apple-mobile-web-app-title" content="Lydspor">\n')
if 'rel="manifest"' not in html:
    html = html.replace('<meta name="theme-color"', head + '<meta name="theme-color"', 1)
(D / 'index.html').write_text(html, encoding='utf-8')
print('pwa ok')
