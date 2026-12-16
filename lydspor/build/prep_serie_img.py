"""Billeder fra ChatGPT til en miniserie: <prefix>*.png/jpg i en mappe -> <udmappe>/<navn>.webp (1664 px bred).
Brug: prep_serie_img.py <mappe-med-billeder> <udmappe> [prefix]   (fx ... miniserier/alma/billeder alma)
Samme behandling som prep_jul_img.py (julekalenderen)."""
import sys
from pathlib import Path
from PIL import Image
SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2]); PREFIX = sys.argv[3] if len(sys.argv) > 3 else ''
OUT.mkdir(parents=True, exist_ok=True)
for f in sorted(SRC.rglob(PREFIX + '*')):
    if f.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp') or f.stem.endswith('_figurer'): continue
    im = Image.open(f).convert('RGB')
    if im.width > 1664: im = im.resize((1664, round(im.height * 1664 / im.width)), Image.LANCZOS)
    im.save(OUT / (f.stem + '.webp'), quality=84); print('ok', f.stem, im.size)
