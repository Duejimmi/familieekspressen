"""Indtal en miniserie og bliv ved, til alle bidder er rene.
Brug: python3 -I build/indtal_rent.py miniserier/<navn>/afsnit <wavmappe> <afsnit-id> [...]
For hvert afsnit: indtal via Batch (fuld model) -> lyttetjek med Gemini -> slet bidder med fejl -> indtal dem igen.
Højst 4 runder. En bid er ren, når tjek_lyd intet mangler, intet ekstra og intet engelsk finder, og kvaliteten er mindst 9."""
import json, os, subprocess, sys
from pathlib import Path
HERE = Path(__file__).parent
SRC, OUT, EPS = sys.argv[1], Path(sys.argv[2]), sys.argv[3:]
env = dict(os.environ, TTS_BATCH='1', TTS_MODEL=os.environ.get('TTS_MODEL', 'gemini-3.8-flash-tts'), GEMINI_API_KEY='dummy')
for runde in range(1, 5):
    subprocess.run([sys.executable, '-I', str(HERE / 'gen_serie.py'), SRC, str(OUT), *EPS], env=env, check=True)
    daarlige = []
    for ep in EPS:
        rap = OUT / ep / 'tjek.json'
        subprocess.run([sys.executable, '-I', str(HERE / 'tjek_lyd.py'), str(OUT / ep), str(rap)], env=env, check=True)
        for navn, r in json.loads(rap.read_text(encoding='utf-8')).items():
            fil = OUT / ep / navn
            ok = not r.get('mangler') and not r.get('ekstra') and not r.get('engelsk') and (r.get('kvalitet') or 0) >= 9
            if not ok and fil.exists():
                daarlige.append(fil)
    print(f'runde {runde}: {len(daarlige)} bidder skal tages om', [str(f.relative_to(OUT)) for f in daarlige], flush=True)
    if not daarlige: print('ALT RENT'); break
    for f in daarlige:
        f.unlink(); f.with_suffix('.txt').unlink(missing_ok=True)
else:
    sys.exit('stadig fejl efter 4 runder – lyt selv efter')
