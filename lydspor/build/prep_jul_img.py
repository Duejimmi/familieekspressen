"""Billeder fra ChatGPT til julekalenderen: jul*.png/jpg i en mappe -> julekalender/billeder/<navn>.webp (1664 px bred).
Brug: prep_jul_img.py <mappe-med-billeder>"""
import sys
from pathlib import Path
from PIL import Image
SRC = Path(sys.argv[1]); OUT = Path(__file__).resolve().parent.parent / 'julekalender' / 'billeder'
OUT.mkdir(parents=True, exist_ok=True)
for f in sorted(SRC.rglob('jul*')):
    if f.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp'): continue
    im = Image.open(f).convert('RGB')
    if im.width > 1664: im = im.resize((1664, round(im.height * 1664 / im.width)), Image.LANCZOS)
    im.save(OUT / (f.stem + '.webp'), quality=84); print('ok', f.stem, im.size)
