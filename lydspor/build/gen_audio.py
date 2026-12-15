import subprocess, sys, json, os, time
from pathlib import Path
SRC = Path(sys.argv[1]); OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
TTS = Path.home()/'.agents/skills/gemini-tts/scripts/tts.py'
VOICES = {'01_maanen':'Aoede','02_huset':'Puck','03_viggo':'Leda','04_ulven':'Algieba',
          '05_skyen':'Sulafat','06_skibet':'Charon','07_droemmemaskine':'Kore','08_karla':'Umbriel'}
BASE = ("Du er en dansk skuespiller, der læser en godnathistorie højt for børn på 6-10 år. "
 "Læs på naturligt, klart rigsdansk med korrekt dansk udtale og dansk tryk. Aldrig engelsk udtale af danske ord. "
 "Vær levende og indlevende: giv personerne hver deres lille stemme, byg spændingen op med små pauser før det vigtige, "
 "og smil i stemmen ved det sjove. Hold tydelige pauser ved afsnitsskift og ved <short pause>. "
 "Det afsluttende spørgsmål læses nysgerrigt og indbydende, med en tydelig pause før hver af de to muligheder. ")
EXTRA = {'01_maanen':"Ordet 'ballon' udtales på dansk med tryk på sidste stavelse: ba-LONG, ba-LONG-en. "}
only = sys.argv[3:] 
env = dict(os.environ, GEMINI_API_KEY='dummy')
made = 0
for d in sorted(p for p in SRC.iterdir() if p.is_dir() and p.name[:2].isdigit()):
    if only and d.name not in only: continue
    style = BASE + EXTRA.get(d.name,'') + (d/'stil.txt').read_text(encoding='utf-8').strip()
    od = OUT/d.name; od.mkdir(exist_ok=True)
    for seg in ['start','A','B','A1','A2','B1','B2']:
        wav = od/f'{seg}.wav'
        if wav.exists(): continue
        for attempt in range(6):
            r = subprocess.run([sys.executable,'-X','utf8',str(TTS),'generate','--file',str(d/f'{d.name}_{seg}.txt'),
                 '--voice',VOICES[d.name],'--style',style,'--out',str(wav)],capture_output=True,text=True,env=env)
            if r.returncode and '429' in r.stderr:
                print(f'kvote/minut – venter ({d.name} {seg})', flush=True); time.sleep(75); continue
            break
        time.sleep(8)
        if r.returncode:
            print(f'FEJL {d.name} {seg}: {r.stderr.strip()[:300]}', flush=True); sys.exit(1)
        made += 1; print(f'ok {d.name} {seg} {VOICES[d.name]}', flush=True)
print('færdig', made)
