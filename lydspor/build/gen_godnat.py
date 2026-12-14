"""Godnat-hilsner til Vera og Esther i begge rækkefølger. Brug: gen_godnat.py <ud-mappe>"""
import subprocess, sys, os, time
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TTS = Path.home()/'.agents/skills/gemini-tts/scripts/tts.py'
VOICE = 'Aoede'
STYLE = ("Læs på naturligt, varmt rigsdansk med korrekt dansk udtale. Det er slutningen på en godnathistorie, "
         "sagt direkte til to små piger lige før de sover. Blødt, roligt og kærligt, med et smil i stemmen og små pauser. "
         "Navnene udtales på dansk: Vera (VE-ra) og Esther (ES-ter).")
TEXTS = [
 "Og så er historien slut for i aften. Sov godt, {1} og {2}, mine små prinsesser. Vi ses i morgen.",
 "Godnat, {1}. Godnat, {2}. Luk øjnene, og drøm om noget dejligt. Jeg glæder mig til at fortælle jer en ny historie i morgen.",
 "Kan I nu sove godt, {1} og {2}? Tag en dyb indånding … og pust langsomt ud. I morgen finder vi på et nyt eventyr sammen.",
 "Sov sødt, {1}. Sov sødt, {2}. Månen holder øje med jer i nat. Vi ses i morgen, små prinsesser.",
]
env = dict(os.environ, GEMINI_API_KEY='dummy')
for i, t in enumerate(TEXTS):
    for order, (a, b) in enumerate([('Vera', 'Esther'), ('Esther', 'Vera')]):
        wav = OUT/f'godnat_{i}_{order}.wav'
        if wav.exists(): continue
        r = subprocess.run([sys.executable, '-X', 'utf8', str(TTS), 'generate', '--text', t.replace('{1}', a).replace('{2}', b),
                            '--voice', VOICE, '--style', STYLE, '--out', str(wav)], capture_output=True, text=True, env=env)
        if r.returncode: sys.exit(f'FEJL {wav.name}: {r.stderr.strip()[:300]}')
        print('ok', wav.name, flush=True); time.sleep(3)
