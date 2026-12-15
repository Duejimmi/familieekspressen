"""Oplæsning af julekalenderen med Gemini TTS (Aoede).
Brug: python3 gen_jul.py <afsnitmappe> <udmappe> [jul01 jul02 ...]
Deler hvert afsnit i bidder (~350 ord) ved <short pause>, læser dem og sætter dem sammen."""
import subprocess, sys, os, time, re, json
from pathlib import Path
SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
only = sys.argv[3:]
TTS = Path(os.environ.get('TTS_SCRIPT', Path.home()/'.agents/skills/gemini-tts/scripts/tts.py'))
MODEL = os.environ.get('TTS_MODEL', 'gemini-3.8-flash-tts')  # samme model hele vejen (ikke lite)
VOICE = 'Aoede'
STYLE = ("Du er en dansk skuespiller, der læser et afsnit af en hyggelig julekalender højt som godnathistorie for to små piger. "
 "Læs på naturligt, klart rigsdansk med korrekt dansk udtale og dansk tryk. Aldrig engelsk udtale af danske ord. "
 "Varm, julet og tryg stemning med et smil i stemmen. Vær levende og indlevende: giv personerne hver deres lille stemme. "
 "Nissen Noller taler lidt hurtigt, lidt stolt og brysk, men kærligt. Far er glad og fjollet. Bedstemor Karen er blød og lun. "
 "Marsvinenes 'Uiiik!' siges som et lille fornærmet hvin. Byg spændingen op med små pauser før det vigtige, "
 "og hold tydelige pauser ved afsnitsskift og ved <short pause>. Afslut roligt og stille, som når man putter et barn. "
 "Afsnittet begynder med en lun velkomst og en kort opsummering af sidste afsnit ('Sidst …'); læs den i et lidt hurtigere, fortrolig tempo, og hold så en tydelig pause, før historien begynder. "
 "Begynder teksten med 'Der var engang', er det seriens eventyr-indledning: læs den langsomt, lunt og lidt højtideligt som et klassisk juleeventyr ved kaminen, med små, hemmelighedsfulde pauser. "
 "Er teksten et kort spørgsmål til børnene med to muligheder, så læs det lunt og tydeligt med en lille pause før hver mulighed. "
 "Navne: Vera udtales VE-ra, Esther udtales ES-ter, Noller udtales NOL-ler, Pippi udtales PIP-pi.")
env = dict(os.environ, GEMINI_API_KEY='dummy')

def chunks(text, maxw=350):
    parts = [p.strip() for p in re.split(r'\n\s*<short pause>\s*\n', text) if p.strip()]
    out, cur = [], ''
    for p in parts:
        if cur and len((cur+' '+p).split()) > maxw:
            out.append(cur); cur = p
        else:
            cur = (cur + '\n\n<short pause>\n\n' + p) if cur else p
    if cur: out.append(cur)
    return out

def tts(text, wav):
    tmp = wav.with_suffix('.txt'); tmp.write_text(text, encoding='utf-8')
    for _ in range(30):
        r = subprocess.run([sys.executable,'-X','utf8',str(TTS),'generate','--file',str(tmp),'--voice',VOICE,
                            '--style',STYLE,'--out',str(wav)],capture_output=True,text=True,env=env)
        if r.returncode and ('429' in r.stderr or '503' in r.stderr or '500' in r.stderr):
            print('venter …', r.stderr.strip()[-200:], flush=True); time.sleep(45); continue
        break
    if r.returncode: sys.exit(f'FEJL {wav}: {r.stderr.strip()[:400]}')
    wav.with_suffix('.model').write_text(MODEL)

def jul_noder(raw):
    """Manus med valg (låge 23 og 24): '=== navn ===' deler afsnittet i dele.
    I en del: <valg> med '* tekst -> del' og </valg>, og <videre del> (fortsætter uden valg).
    Spørgsmålet er det sidste tekstafsnit før <valg>; det læses for sig (som i godnathistorierne)
    og står derfor ikke i delens egen oplæsning. Returnerer None for et almindeligt afsnit.
    (Samme fortolkning findes i build.py.)"""
    parts = re.split(r'^=== (\w+) ===[ \t]*$', raw, flags=re.M)
    if len(parts) == 1: return None
    out = {}
    for name, body in zip(parts[1::2], parts[2::2]):
        valg, spm = [], None
        m = re.search(r'^<valg>[ \t]*\n(.*?)\n</valg>[ \t]*$', body, re.S | re.M)
        if m:
            valg = [{'label': a.strip(), 'to': b} for a, b in re.findall(r'^\*\s*(.+?)\s*->\s*(\w+)\s*$', m.group(1), re.M)]
            before = body[:m.start()].rstrip(); k = before.rfind('\n\n')
            spm = before[k + 2:].strip()
            assert spm and not spm.startswith('<'), f'{name}: spørgsmålet før <valg> mangler'
            body = before[:k] + '\n' + body[m.end():]
        v = re.search(r'^<videre (\w+)>[ \t]*$', body, re.M)
        if v: body = body[:v.start()] + body[v.end():]
        out[name] = {'tekst': '\n\n' + body.strip('\n') + '\n', 'valg': valg, 'spm': spm, 'videre': v.group(1) if v else None}
    for name, nd in out.items():
        assert all(c['to'] in out for c in nd['valg']) and (nd['videre'] is None or nd['videre'] in out), name
        assert len(nd['valg']) in (0, 2), f'{name}: præcis to valg'
    return out


def voice_one(c, w, label):
    """Indtal én bid, hvis den mangler eller teksten er ændret."""
    t = w.with_suffix('.txt')
    m = w.with_suffix('.model'); have = m.read_text().strip() if m.exists() else 'gemini-3.8-flash-tts'
    stale = os.environ.get('FORCE_MODEL_MATCH') and have != MODEL  # erstat midlertidige lite-bidder
    if stale or not (w.exists() and t.exists() and t.read_text(encoding='utf-8') == c):
        w.unlink(missing_ok=True); tts(c, w); time.sleep(1)
        print(f'ok {label} ({len(c.split())} ord)', flush=True)


def voice(text, d, ep):
    """Indtal en tekst i bidder i mappen d. Returnerer planen: bidder og sange i rækkefølge."""
    # <sang navn> deler afsnittet; sangen sættes ind i appen-bygningen (build.py), ikke her
    # <billede navn> og <lyd navn> markerer billedskift og lydeffekter; de læses ikke op og påvirker ikke bidderne
    text = re.sub(r'\n\n<(?:billede|lyd) [\w-]+>[ \t]*(?=\n)', '', text)
    sections = re.split(r'\n\s*<sang ([\w-]+)>\s*\n', text)
    plan, i = [], 0
    for k, sec in enumerate(sections):
        if k % 2:
            plan.append({'sang': sec}); continue
        for c in chunks(sec):
            w = d/f'{i:02d}.wav'
            voice_one(c, w, f'{ep} del {i+1}')
            plan.append({'wav': w.name}); i += 1
    return plan


for f in sorted(SRC.glob('jul*.txt')):
    ep = f.stem
    if only and ep not in only: continue
    d = OUT/ep; d.mkdir(exist_ok=True)
    raw = f.read_text(encoding='utf-8')
    noder = jul_noder(raw)
    if noder is None:
        plan = voice(raw, d, ep)
        (d/'plan.json').write_text(json.dumps(plan), encoding='utf-8')
        print(f'FÆRDIG {ep}: {len([p for p in plan if "wav" in p])} dele, {len([p for p in plan if "sang" in p])} sange', flush=True)
        continue
    # afsnit med valg: hver del i sin egen mappe; spørgsmålet før et valg som prompt.wav
    res = {}
    for name, nd in noder.items():
        dn = d/name; dn.mkdir(exist_ok=True)
        plan = [{'wav': f'{name}/{x["wav"]}'} if 'wav' in x else x for x in voice(nd['tekst'], dn, f'{ep}/{name}')]
        r = {'plan': plan}
        if nd['valg']:
            voice_one(nd['spm'], dn/'prompt.wav', f'{ep}/{name} spørgsmål')
            r.update(choices=nd['valg'], prompt=f'{name}/prompt.wav')
        if nd['videre']: r['videre'] = nd['videre']
        res[name] = r
    (d/'plan.json').write_text(json.dumps({'nodes': res}, ensure_ascii=False), encoding='utf-8')
    print(f'FÆRDIG {ep}: dele {", ".join(f"{k} ({len([p for p in v["plan"] if "wav" in p])})" for k, v in res.items())}', flush=True)
