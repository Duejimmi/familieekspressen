"""Byg Lydspor-appen med de 8 nye historier.
Brug: python3 -I build.py <orig.html> <tekstmappe> <wavmappe> <billedmappe> <ud.html>
"""
import sys, json, re, base64, subprocess, random, io
from pathlib import Path

ORIG, SRC, WAV, IMG, OUT = map(Path, sys.argv[1:6])
HERE = Path(__file__).resolve().parent
META = json.loads((HERE / 'meta.json').read_text(encoding='utf-8'))
TMP = HERE / 'tmp'; TMP.mkdir(exist_ok=True)
SEGS = ['start', 'A', 'B', 'A1', 'A2', 'B1', 'B2']
NEXT = {'start': ['A', 'B'], 'A': ['A1', 'A2'], 'B': ['B1', 'B2']}
PIC = {'A': 0, 'B': 1, 'A1': 2, 'A2': 2, 'B1': 3, 'B2': 3}
CUTS = json.loads((HERE / 'cuts.json').read_text()) if (HERE / 'cuts.json').exists() else {}


def duration(f):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                          '-of', 'csv=p=0', str(f)]).strip())


def silences(f, db=-38, d=0.22):
    err = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(f), '-af', f'silencedetect=noise={db}dB:d={d}',
                          '-f', 'null', '-'], capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', err)]
    en = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', err)]
    return list(zip(st, en))


def mp3(f, start=None, end=None):
    out = TMP / 'x.mp3'
    cmd = ['ffmpeg', '-loglevel', 'error', '-y']
    if start is not None: cmd += ['-ss', f'{start:.3f}']
    if end is not None: cmd += ['-to', f'{end:.3f}']
    cmd += ['-i', str(f), '-ac', '1', '-ar', '22050', '-b:a', '40k', str(out)]
    subprocess.run(cmd, check=True)
    return out.read_bytes(), duration(out)


MUSIC = HERE / 'lyria' if (HERE / 'lyria' / 'intro.wav').exists() else HERE / 'music'
OVERLAP = 6.0  # sek. hvor fortælleren begynder, mens introen toner ud


def intro_mix(body):
    """Intro der toner ud, mens stemmen begynder. Returnerer (mp3-bytes, varighed, stemmens start)."""
    L = duration(INTRO); lead = max(0.0, L - OVERLAP)
    out = TMP / 'i.mp3'
    fc = (f'[0:a]aresample=24000,aformat=channel_layouts=mono,afade=t=out:st={lead:.2f}:d={OVERLAP},volume=0.8[m];'
          f'[1:a]aresample=24000,aformat=channel_layouts=mono,adelay={int(lead*1000)}[v];'
          '[m][v]amix=inputs=2:duration=longest:normalize=0[o]')
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(INTRO), '-i', str(body), '-filter_complex', fc,
                    '-map', '[o]', '-ac', '1', '-ar', '22050', '-b:a', '40k', str(out)], check=True)
    return out.read_bytes(), duration(out), lead


def goodnight_mix(speech):
    """Hilsnen siges oven på outroen; musikken er dæmpet under talen og stiger bagefter."""
    S = duration(speech); st = 3.0; up = st + S + 0.5
    out = TMP / 'g.mp3'
    fc = (f"[0:a]aresample=24000,aformat=channel_layouts=mono,volume='if(lt(t,{st}),1-0.65*t/{st},if(lt(t,{up}),0.35,min(1,0.35+(t-{up})*0.15)))':eval=frame[m];"
          f'[1:a]aresample=24000,aformat=channel_layouts=mono,adelay={int(st*1000)}[v];'
          '[m][v]amix=inputs=2:duration=longest:normalize=0[o]')
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(OUTRO), '-i', str(speech), '-filter_complex', fc,
                    '-map', '[o]', '-ac', '1', '-ar', '22050', '-b:a', '40k', str(out)], check=True)
    return out.read_bytes()
INTRO, OUTRO = MUSIC / 'intro.wav', MUSIC / 'outro.wav'


def concat_mp3(files, gaps):
    """Sæt lydfiler efter hinanden med en pause (sek.) efter hver undtagen den sidste."""
    out = TMP / 'c.mp3'
    inputs, parts = [], []
    for k, f in enumerate(files):
        inputs += ['-i', str(f)]
        parts.append(f'[{k}:a]aresample=24000,aformat=channel_layouts=mono[a{k}];')
    chain = ''.join(parts)
    seq = ''
    for k in range(len(files)):
        if k < len(gaps) and gaps[k] > 0:
            chain += f'[a{k}]apad=pad_dur={gaps[k]}[p{k}];'; seq += f'[p{k}]'
        else:
            seq += f'[a{k}]'
    chain += f'{seq}concat=n={len(files)}:v=0:a=1[o]'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', *inputs, '-filter_complex', chain, '-map', '[o]',
                    '-ac', '1', '-ar', '22050', '-b:a', '40k', str(out)], check=True)
    return out.read_bytes(), duration(out)


import hashlib, os
ASSETS = os.environ.get('LYDSPOR_ASSETS')  # sæt til en mappe for at lægge lyd/billeder som separate filer (til hosting)


def uri(data, mime):
    if ASSETS:
        ext = {'audio/mpeg': 'mp3', 'image/webp': 'webp'}[mime]
        name = hashlib.sha1(data).hexdigest()[:16] + '.' + ext
        d = Path(ASSETS) / 'filer'; d.mkdir(parents=True, exist_ok=True)
        (d / name).write_bytes(data)
        return 'filer/' + name
    return f'data:{mime};base64,' + base64.b64encode(data).decode()


def snap(target, sil, window):
    """Nærmeste pause-slut (=start på næste tale) inden for vinduet."""
    best = None
    for s, e in sil:
        if abs(e - target) <= window and (best is None or abs(e - target) < abs(best - target)):
            best = e
    return best


def paragraphs(txt):
    return [p.strip() for p in re.split(r'\n\s*\n', txt) if p.strip()]


def node(sid, meta, seg):
    d = SRC / meta['dir']
    paras = paragraphs((d / f"{meta['dir']}_{seg}.txt").read_text(encoding='utf-8'))
    wav = WAV / meta['dir'] / f'{seg}.wav'
    total = duration(wav)
    sil = silences(wav)
    q = None
    if seg in NEXT:
        q = paras.pop()
    spoken = [p for p in paras]  # inkl. <short pause>-linjer (taler ikke, men tager tid)
    weight = lambda p: 18 if p == '<short pause>' else len(p) + 12
    allw = sum(weight(p) for p in spoken) + (weight(q) if q else 0)
    body_end = total
    prompt = None
    if q:
        guess = total * (1 - weight(q) / allw)
        cands = [(s, e) for s, e in sil if e - s > 0.35 and abs(e - guess) < 12]
        if cands:
            s, e = min(cands, key=lambda x: abs(x[1] - guess) - 0.6 * (x[1] - x[0]))
            cut = (s + e) / 2
        else:
            cut = guess
        cut = CUTS.get(f"{meta['dir']}/{seg}", cut)  # præcist klip fundet med find_cuts.py
        body_end = cut
        pdata, pdur = mp3(wav, cut - 0.05, None)
        psil = silences(TMP / 'x.mp3', d=0.18)
        sentences = re.findall(r'[^?.!]+[?.!]', q)
        pos, cues = 0, [0.0]
        for snt in sentences[:-1]:
            pos += len(snt)
            g = pdur * pos / len(q)
            cues.append(round(snap(g, [x for x in psil if x[1] > 1.0], 1.5) or g, 3))
        cues = (cues + [cues[-1]] * 3)[:3]
        prompt = (pdata, pdur, cues)
    data, dur = mp3(wav, 0, body_end)
    lead = 0.0
    # afsnitsstarter
    shown, starts, acc = [], [], 0
    bw = sum(weight(p) for p in spoken)
    for p in spoken:
        if p != '<short pause>':
            g = (dur - lead) * acc / bw
            t = 0.0 if not starts else (snap(g, sil, 2.5) or g)
            if starts and t <= starts[-1] + 0.3: t = max(g, starts[-1] + 0.3)
            shown.append(p.replace('<short pause>', '').strip())
            starts.append(round(min(t + (lead if starts else 0), dur - 0.1), 3))
        acc += weight(p)
    title = meta['titles'].get(seg) or ENDINGS[sid][seg]
    n = {'title': title, 'text': shown,
         'choices': [{'label': l, 'to': t} for l, t in zip(meta['labels'][seg], NEXT[seg])] if seg in NEXT else [],
         'audio': uri(data, 'audio/mpeg'), 'alt': meta['alt'][seg], 'duration': round(dur, 3), 'starts': starts}
    if prompt:
        n['prompt'] = uri(prompt[0], 'audio/mpeg'); n['cues'] = prompt[2]; n['choiceDuration'] = round(prompt[1], 3)
    if seg in PIC: n['pic'] = PIC[seg]
    return n


manifest = {m['id']: m for m in json.loads((SRC / 'manifest.json').read_text(encoding='utf-8'))}
ENDINGS = {}
books = []
for m in META:
    if not all((WAV / m['dir'] / f'{s}.wav').exists() for s in SEGS):
        print('mangler lyd:', m['dir']); continue
    ENDINGS[m['id']] = manifest[m['dir']]['endings']
    nodes = {s: node(m['id'], m, s) for s in SEGS}
    exp = nodes['start']['duration'] + (nodes['A']['duration'] + nodes['B']['duration']) / 2 \
        + sum(nodes[e]['duration'] for e in ['A1', 'A2', 'B1', 'B2']) / 4
    b = {'id': m['id'], 'title': manifest[m['dir']]['title'], 'genre': m['genre'], 'blurb': m['blurb'], 'sound': m['sound'],
         'nodes': nodes, 'count': 3, 'ends': 4, 'min': round(exp / 60),
         'art': uri((IMG / f"{m['id']}_art.webp").read_bytes(), 'image/webp'),
         'scenes': uri((IMG / f"{m['id']}_scenes.webp").read_bytes(), 'image/webp')}
    books.append(b)
    print('ok', m['id'], {s: (nodes[s]['duration'], len(nodes[s]['text'])) for s in SEGS})

RAW = HERE / 'lyria'


def music_file(name, args, kbps):
    out = TMP / f'{name}.mp3'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', *args, '-ar', '44100', '-ac', '2', '-b:a', f'{kbps}k', str(out)], check=True)
    return uri(out.read_bytes(), 'audio/mpeg')


def loop_bed(src):
    """Gør musik-bunden sømløs: de sidste 4 sek. tones over i starten."""
    import numpy as np, wave
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', str(src), '-ac', '2', '-ar', '44100', '-f', 's16le', '-'],
                         capture_output=True, check=True).stdout
    y = np.frombuffer(raw, np.int16).reshape(-1, 2).astype(float)
    x = int(44100 * 4); head, tail = y[:x], y[-x:]
    ramp = np.linspace(0, 1, x)[:, None]
    body = y[x:-x].copy() if False else y[:-x].copy()
    body[:x] = head * np.sqrt(ramp) + tail * np.sqrt(1 - ramp)
    f = TMP / 'bedloop.wav'
    with wave.open(str(f), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(44100)
        w.writeframes(np.clip(body, -32768, 32767).astype('<i2').tobytes())
    return f


INTRO_LEN, OUTRO_LEN = 12.0, 12.0
mus = {'intro': '', 'outro': '', 'bed': ''}
if (RAW / 'intro_raw.mp3').exists():
    mus['intro'] = music_file('intro', ['-i', str(RAW / 'intro_raw.mp3'), '-t', str(INTRO_LEN),
                                        '-af', f'afade=t=in:d=0.4,afade=t=out:st={INTRO_LEN - 3.5}:d=3.5'], 128)
if (RAW / 'outro_raw.mp3').exists():
    D = duration(RAW / 'outro_raw.mp3'); st = max(0, D - OUTRO_LEN)
    mus['outro'] = music_file('outro', ['-ss', f'{st:.2f}', '-i', str(RAW / 'outro_raw.mp3'),
                                        '-af', f'afade=t=in:d=1.5,afade=t=out:st={OUTRO_LEN - 2.5}:d=2.5'], 128)
# Ingen musik under oplæsningen: musik-bunden lægges bevidst ikke i appen.

godnat = []
GN = HERE / 'godnat'
for i in range(10):
    pair = [GN / f'godnat_{i}_{o}.wav' for o in (0, 1)]
    if not all(f.exists() for f in pair): break
    row = []
    for f in pair:
        out = TMP / 'gn.mp3'
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(f), '-af', 'adelay=900,apad=pad_dur=0.3',
                        '-ac', '1', '-ar', '24000', '-b:a', '64k', str(out)], check=True)
        row.append({'src': uri(out.read_bytes(), 'audio/mpeg'), 'dur': round(duration(out), 2)})
    godnat.append(row)
print('godnat-hilsner:', len(godnat), 'musik:', [k for k, v in mus.items() if v])

html = ORIG.read_text(encoding='utf-8')
i = html.index('const books = '); j = html.index('];\n', i) + 1
html = html[:i] + 'const books = ' + json.dumps(books, ensure_ascii=False) + html[j:]
html = html.replace('ambience.start(current.id,', 'ambience.start(current.sound||current.id,')

MUSIC_JS = """
// Musik i fuld kvalitet via Web Audio: intro, outro og en svag bund under oplæsningen, med bløde fades.
const music = (() => {
  const src = %s;
  const buf = {}, shots = new Set();
  let ctx, bed = null, wantBed = false, bedPos = 0, bedT0 = 0;
  const ac = () => ctx ??= new (window.AudioContext || window.webkitAudioContext)();
  async function load(k) {
    if (!src[k]) return null;
    buf[k] ??= fetch(src[k]).then(r => r.arrayBuffer()).then(a => ac().decodeAudioData(a));
    return buf[k];
  }
  function unlock() { try { ac().resume(); } catch {} for (const k in src) load(k)?.catch?.(() => {}); }
  async function shot(k, delay = 0) {
    const b = await load(k).catch(() => null); if (!b) return 0;
    const c = ac(), s = c.createBufferSource(), g = c.createGain();
    s.buffer = b; s.connect(g).connect(c.destination); s.start(c.currentTime + delay);
    const item = {s, g}; shots.add(item); s.onended = () => shots.delete(item);
    return b.duration;
  }
  function stopShots(fade = .5) {
    if (!ctx) return;
    for (const {s, g} of shots) { g.gain.setTargetAtTime(0, ctx.currentTime, fade / 3); try { s.stop(ctx.currentTime + fade + .1); } catch {} }
    shots.clear();
  }
  const level = v => Math.max(0, Math.min(1, Number(v) || 0)) * .3;
  async function bedStart(v) {
    wantBed = true;
    if (bed) { bed.g.gain.setTargetAtTime(level(v), ctx.currentTime, .4); return; }
    const b = await load('bed').catch(() => null);
    if (!b || !wantBed || bed) return;
    const c = ac(), s = c.createBufferSource(), g = c.createGain(), off = bedPos %% b.duration;
    s.buffer = b; s.loop = true; g.gain.value = 0; s.connect(g).connect(c.destination);
    s.start(0, off); bedT0 = c.currentTime - off; g.gain.setTargetAtTime(level(v), c.currentTime, 1.2);
    bed = {s, g};
  }
  function bedStop() {
    wantBed = false; if (!bed) return;
    const {s, g} = bed; bed = null; bedPos = ctx.currentTime - bedT0;
    g.gain.setTargetAtTime(0, ctx.currentTime, .3); s.stop(ctx.currentTime + 1.5);
  }
  function bedVolume(v) { if (bed) bed.g.gain.setTargetAtTime(level(v), ctx.currentTime, .2); }
  return {unlock, shot, stopShots, bedStart, bedStop, bedVolume};
})();
""" % json.dumps(mus)
marker = '// Mean length of the remaining paths'
assert marker in html
html = html.replace(marker, MUSIC_JS + marker, 1)

FLOW_JS = """
// Intro før historien begynder forfra; fortælleren starter først, når introen er helt slut.
let introPending = false, introTimer = 0;
async function playIntro() {
  music.unlock();
  audio.muted = true; audio.play().catch(() => {}); audio.pause(); audio.muted = false; // låser lyd op på iPhone
  introTimer = -1;
  const d = await music.shot('intro');
  if (introTimer !== -1) { music.stopShots(.2); return; }
  if (!d) { introTimer = 0; play(); return; }
  introTimer = setTimeout(() => { introTimer = 0; if (current) play(); }, (d + 0.6) * 1000);
}
function stopIntro(fade = .6) { if (introTimer) { clearTimeout(introTimer); introTimer = 0; } music.stopShots(fade); }
// Godnat til Vera og Esther: rækkefølgen skifter hver gang, og hilsnerne skiftes. Outroen begynder først, når hilsnen er helt slut.
const goodnights = %s;
function sayGoodnight() {
  music.unlock();
  let n = 0;
  try { n = Number(localStorage.getItem('lydspor.godnat.v1')) || 0; localStorage.setItem('lydspor.godnat.v1', String(n + 1)); } catch {}
  const g = goodnights.length ? goodnights[Math.floor(n / 2) %% goodnights.length][n %% 2] : null;
  if (g) { promptAudio.src = g.src; promptAudio.playbackRate = 1; promptAudio.play().catch(() => {}); }
  music.shot('outro', g ? g.dur + 0.5 : 0.8);
}
""" % json.dumps(godnat)
html = html.replace("function finish(readAloud=true){", FLOW_JS + "function finish(readAloud=true){", 1)
reps = [
 ("if(readAloud&&state.readChoices&&node().choices.length)speakChoices();",
  "if(readAloud&&state.readChoices&&node().choices.length)speakChoices();\n  else if(readAloud&&!node().choices.length)sayGoodnight();"),
 ("function play(){\n", "function play(){\n  if(introPending&&!record().ended&&record().path.length===1&&record().time<.5){introPending=false;playIntro();return;}\n  if(introTimer)stopIntro();\n  music.unlock();\n"),
 ("case 'play':audio.paused?play():audio.pause();break;", "case 'play':introTimer?(stopIntro(),play()):audio.paused?play():audio.pause();break;"),
 ("function resetRecord(){\n", "function resetRecord(){\n  introPending=true;\n"),
 ("  if(!record()||complete(current))resetRecord();\n", "  if(!record()||complete(current))resetRecord();\n  introPending=record().path.length===1&&record().time<.5&&!record().ended;\n"),
 ("function renderScene(){\n  stopPrompt();\n", "function renderScene(){\n  stopPrompt();stopIntro(.3);\n"),
 ("function go(page) {\n  stopPrompt();\n", "function go(page) {\n  stopPrompt();stopIntro(.3);\n"),
]
for a, b2 in reps:
    assert html.count(a) == 1, a
    html = html.replace(a, b2)
html = html.replace('Dansk syntetisk oplæsning med Piper.', 'Dansk oplæsning med Googles Gemini-stemmer.')
OUT.write_text(html, encoding='utf-8')
print('skrev', OUT, len(html) // 1024 // 1024, 'MB', len(books), 'historier')
