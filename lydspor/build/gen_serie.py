"""Oplæsning af miniserien »Alma og Skovens Hjælpeklokke« med Gemini TTS (Aoede). Kopi af gen_jul.py med egen stil.
Brug: python3 gen_serie.py <afsnitmappe> <udmappe> [alma01 alma02 ...]
Deler hvert afsnit i bidder (~350 ord) ved <short pause>, læser dem og sætter dem sammen."""
import subprocess, sys, os, time, re, json
from pathlib import Path
SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
only = sys.argv[3:]
TTS = Path(os.environ.get('TTS_SCRIPT', Path.home()/'.agents/skills/gemini-tts/scripts/tts.py'))
MODEL = os.environ.get('TTS_MODEL', 'gemini-3.8-flash-tts')  # samme model hele vejen (ikke lite)
VOICE = 'Aoede'  # fortælleren fra godnathistorierne; en serie kan vælge sin egen i afsnit.json ("voice")
if (SRC.parent / 'afsnit.json').exists():
    VOICE = json.loads((SRC.parent / 'afsnit.json').read_text(encoding='utf-8')).get('voice', VOICE)
VOICE = os.environ.get('TTS_VOICE', VOICE)
STYLE = ("Du er en dansk skuespiller, der læser et afsnit af en eventyrlig lydbogsserie højt for en pige på 6 år, som selv sidder og lytter og vælger, hvad der skal ske. "
 "Læs på naturligt, klart rigsdansk med korrekt dansk udtale og dansk tryk. Aldrig engelsk udtale af danske ord. "
 "Varm, glad og levende sommerstemning med et smil i stemmen og masser af nysgerrighed og humor. Tempoet er roligt og tydeligt, så et barn på 6 år kan følge med. "
 "Giv personerne hver deres lille stemme: Alma er en modig, venlig pige på 6 år. Musen Pjuske taler hurtigt, pibende og lidt pralende. "
 "Mormor er blød, lun og hemmelighedsfuld. Egernet Ebbe er lidt forpustet. Ællingen Dunne er lille og genert. Grævlingen Gustav brummer dybt og langsomt. "
 "Uglen er gammel, langsom og klog. Frøen er streng, men sjov. "
 "Lydord som 'Pling-plong', 'Fjuuu', 'Plask' og 'Kvæk' siges legende og tydeligt. Byg spændingen op med små pauser før det vigtige, "
 "og hold tydelige pauser ved afsnitsskift og ved <short pause>. "
 "Afsnittet begynder med en glad velkomst og en kort opsummering ('Sidst …'); læs den i et lidt hurtigere, fortroligt tempo, og hold så en tydelig pause, før historien begynder. "
 "Er teksten et kort spørgsmål til barnet med to muligheder, så læs det nysgerrigt og indbydende med en tydelig pause før hver mulighed. "
 "Navne: Alma udtales AL-ma, Pjuske udtales PJUS-ke, Ebbe udtales EB-be, Dunne udtales DUN-ne, Gustav udtales GU-stav, Inger udtales ING-er.")
if (SRC.parent / 'stil.txt').exists():  # hver serie har sin egen stemme-instruks (miniserier/<navn>/stil.txt)
    STYLE = (SRC.parent / 'stil.txt').read_text(encoding='utf-8').strip()
STYLE += (' ' + os.environ['EKSTRA_STIL']) if os.environ.get('EKSTRA_STIL') else ''  # ekstra instrukser, fx til Lite-modellen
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

BATCH = os.environ.get('TTS_BATCH')  # 1 = send alle bidder via Gemini Batch API (uden om dagsgrænsen, halv pris)
JOBS = []

def tts(text, wav):
    if BATCH: JOBS.append((text, wav)); return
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
        w.unlink(missing_ok=True); tts(c, w); time.sleep(0 if BATCH else 1)
        print(f'{"kø" if BATCH else "ok"} {label} ({len(c.split())} ord)', flush=True)


def voice(text, d, ep):
    """Indtal en tekst i bidder i mappen d. Returnerer planen: bidder og sange i rækkefølge."""
    # <sang navn> deler afsnittet; sangen sættes ind i appen-bygningen (build.py), ikke her
    # <billede navn> og <lyd navn> markerer billedskift og lydeffekter; de læses ikke op og påvirker ikke bidderne
    text = re.sub(r'\n\n<(?:billede|lyd|husk|stjerne) [\w -]+>[ \t]*(?=\n)', '', text)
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


VARIANT = re.compile(r'\{([^|{}]*)\|([^|{}]*)\}')
def varianter(ep, raw):
    """{a|b} i manus (fx føllets navn): afsnittet indtales i to udgaver, ep (a) og ep_2 (b). Appen vælger ud fra lytterens valg."""
    if not VARIANT.search(raw): return [(ep, raw)]
    return [(ep, VARIANT.sub(lambda m: m.group(1), raw)), (ep + '_2', VARIANT.sub(lambda m: m.group(2), raw))]


for f, ep, raw in [(f, e, r) for f in sorted(SRC.glob(os.environ.get('SERIE_GLOB', '*.txt')))
                   for e, r in varianter(f.stem, f.read_text(encoding='utf-8'))]:
    if only and ep not in only and f.stem not in only: continue
    d = OUT/ep; d.mkdir(exist_ok=True)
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


def run_batch(jobs, size=8):
    """Gemini Batch API: instruksen står som DIRECTOR'S NOTES, så den ikke læses op (testet 15/12)."""
    import base64, requests
    api = 'https://generativelanguage.googleapis.com/v1beta'
    hdr = {'x-goog-api-key': 'dummy', 'Content-Type': 'application/json'}
    gc = {'responseModalities': ['AUDIO'], 'speechConfig': {'voiceConfig': {'prebuiltVoiceConfig': {'voiceName': VOICE}}}}
    groups = [jobs[i:i + size] for i in range(0, len(jobs), size)]
    names = []
    for g in groups:
        reqs = [{'request': {'contents': [{'parts': [{'text': "### DIRECTOR'S NOTES (læses aldrig op)\n" + STYLE + "\nLæs KUN teksten under TRANSCRIPT højt, ord for ord. Sig aldrig noget fra disse noter.\n\n### TRANSCRIPT\n" + t}]}],
                             'generationConfig': gc}, 'metadata': {'key': str(k)}} for k, (t, w) in enumerate(g)]
        r = requests.post(f'{api}/models/{MODEL}:batchGenerateContent', headers=hdr, timeout=120,
                          json={'batch': {'display_name': 'lydspor-serie', 'input_config': {'requests': {'requests': reqs}}}})
        r.raise_for_status(); names.append(r.json()['name']); print('batch sendt', names[-1], len(g), 'bidder', flush=True)
    failed = 0
    for name, g in zip(names, groups):
        while True:
            d = requests.get(f'{api}/{name}', headers=hdr, timeout=300).json()
            st = d['metadata']['state']
            if st not in ('BATCH_STATE_PENDING', 'BATCH_STATE_RUNNING'): break
            time.sleep(20)
        out = d.get('response', {}).get('inlinedResponses', {}).get('inlinedResponses', [])
        for x in out:
            t, w = g[int(x['metadata']['key'])]
            try:
                raw = base64.b64decode(x['response']['candidates'][0]['content']['parts'][0]['inlineData']['data'])
            except (KeyError, IndexError):
                failed += 1; print('FEJL', w, x.get('error'), flush=True); continue
            w.write_bytes(raw); w.with_suffix('.txt').write_text(t, encoding='utf-8'); w.with_suffix('.model').write_text(MODEL)
            print('ok', w.parent.name + '/' + w.name, flush=True)
        if st != 'BATCH_STATE_SUCCEEDED' or len(out) < len(g): failed += len(g) - len(out); print('batch', name, st, flush=True)
    if failed: sys.exit(f'{failed} bidder fejlede – kør scriptet igen (færdige bidder springes over)')


if JOBS: run_batch(JOBS)
