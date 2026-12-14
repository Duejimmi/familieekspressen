"""Lav forside (art) og 2x2-scenebillede (scenes) til appen. Brug: prep_img.py <billedmappe> <ud-mappe>"""
import sys
from pathlib import Path
from PIL import Image
SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
for cover in sorted(SRC.rglob('*_cover.*')):
    sid = cover.name.split('_')[0]
    Image.open(cover).convert('RGB').save(OUT / f'{sid}_art.webp', quality=82)
    scenes = [next(SRC.rglob(f'{sid}_{i}.*'), None) for i in range(1, 5)]
    if all(scenes):
        sheet = Image.new('RGB', (1254, 1254))
        for i, f in enumerate(scenes):
            im = Image.open(f).convert('RGB').resize((627, 627), Image.LANCZOS)
            sheet.paste(im, ((i % 2) * 627, (i // 2) * 627))
        sheet.save(OUT / f'{sid}_scenes.webp', quality=82)
    print(sid, 'forside', 'og scener' if all(scenes) else '(scener mangler)')
