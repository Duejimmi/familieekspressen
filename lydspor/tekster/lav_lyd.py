"""Lydspor: laver én WAV-fil pr. tekstfil med gemini-tts-skill'en.

Brug (fra denne mappe):
  Mac:      python3 lav_lyd.py
  Windows:  py -3 -X utf8 lav_lyd.py

Valgfrit:
  --kun 01_maanen      kun én historie (god til at teste først)
  --stemme Kore        vælg en anden Gemini-stemme
  --proev              vis hvad der ville blive lavet, uden at kalde Google

Filer, der allerede findes, springes over, så scriptet kan køres igen,
hvis noget fejler. Der prøves aldrig automatisk igen (undgår dobbeltbetaling).
"""
import argparse, subprocess, sys
from pathlib import Path

HER = Path(__file__).resolve().parent
TTS = Path.home() / '.agents' / 'skills' / 'gemini-tts' / 'scripts' / 'tts.py'

p = argparse.ArgumentParser()
p.add_argument('--kun', help='fx 01_maanen')
p.add_argument('--stemme', default='Kore')
p.add_argument('--proev', action='store_true')
a = p.parse_args()

if not TTS.exists():
    sys.exit(f'Fandt ikke gemini-tts her: {TTS}\nInstallér skill\'en først (se LÆS MIG.md).')

mapper = sorted(d for d in HER.iterdir() if d.is_dir() and d.name[:2].isdigit())
if a.kun:
    mapper = [d for d in mapper if d.name == a.kun]

lavet, sprunget, fejl = 0, 0, []
for mappe in mapper:
    stil = (mappe / 'stil.txt').read_text(encoding='utf-8').strip()
    for tekst in sorted(mappe.glob(f'{mappe.name}_*.txt')):
        wav = tekst.with_suffix('.wav')
        if wav.exists():
            sprunget += 1
            continue
        cmd = [sys.executable, '-X', 'utf8', str(TTS), 'generate', '--file', str(tekst),
               '--voice', a.stemme, '--style', stil, '--out', str(wav)]
        if a.proev:
            cmd.append('--dry-run')
        print(f'→ {tekst.name}', flush=True)
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
        if r.returncode == 0:
            lavet += 1
        else:
            fejl.append((tekst.name, r.stderr.strip()))
            print(f'   FEJL: {r.stderr.strip()}')
            if '429' in r.stderr:
                print('   Kvoten er brugt op for nu. Vent lidt og kør scriptet igen.')
                print(f'\nStoppet: {lavet} lavet, {sprunget} fandtes allerede.')
                sys.exit(1)

print(f'\nFærdig: {lavet} lavet, {sprunget} fandtes allerede, {len(fejl)} fejl.')
