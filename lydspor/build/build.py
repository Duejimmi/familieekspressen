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


# ---------- Julekalender: Nollers hemmelige julepost ----------
JULDIR = Path(os.environ.get('LYDSPOR_JUL', HERE.parent / 'julekalender'))
JULWAV = Path(os.environ.get('LYDSPOR_JULWAV', HERE / 'julwav'))


SANGE = json.loads((JULDIR / 'sange.json').read_text(encoding='utf-8')) if (JULDIR / 'sange.json').exists() else {}
GAP, SONG_GAP = 1.0, 1.2


def jul_episode(ep, title):
    """Sæt afsnittet sammen efter plan.json: oplæsningsbidder + evt. sangnumre i fuld kvalitet.
    Returnerer node med tekst, afsnitsstarter og sang-tidspunkter (til stemningsbilleder)."""
    d = JULWAV / ep
    plan = json.loads((d / 'plan.json').read_text(encoding='utf-8'))
    has_song = any('sang' in x for x in plan)
    sr, ch = (44100, 2) if has_song else (24000, 1)
    pieces, shown, starts, songs, t = [], [], [], [], 0.0
    weight = lambda p: 18 if p == '<short pause>' else len(p) + 12
    for k, item in enumerate(plan):
        last = k == len(plan) - 1
        if 'wav' in item:
            w = d / item['wav']; L = duration(w); sil = silences(w)
            paras = paragraphs((d / item['wav']).with_suffix('.txt').read_text(encoding='utf-8'))
            bw = sum(weight(p) for p in paras); acc = 0
            for p in paras:
                if p != '<short pause>':
                    g = L * acc / bw
                    tt = 0.0 if acc == 0 else (snap(g, sil, 2.5) or g)
                    st = t + tt
                    if starts and st <= starts[-1] + 0.3: st = starts[-1] + 0.3
                    shown.append(p); starts.append(round(st, 3))
                acc += weight(p)
            nxt_song = not last and 'sang' in plan[k + 1]
            gap = 0 if last else (SONG_GAP if nxt_song else GAP)
            pieces.append((['-i', str(w)], f'apad=pad_dur={gap}' if gap else 'anull')); t += L + gap
        else:
            sg = SANGE[item['sang']]; src = JULDIR.parent / 'musik' / 'sange' / sg['file']
            a0 = sg.get('start') or 0.0; a1 = sg.get('end') or duration(src); L = a1 - a0
            fi = sg.get('fadein', 0.05)
            pieces.append((['-ss', f'{a0:.2f}', '-t', f'{L:.2f}', '-i', str(src)],
                           f'afade=t=in:d={fi},afade=t=out:st={L - 0.6:.2f}:d=0.6' + (f',apad=pad_dur={SONG_GAP}' if not last else '')))
            pic = JULDIR / 'billeder' / f"{item['sang']}.webp"
            songs.append({'start': round(t, 3), 'end': round(t + L, 3), 'title': sg['title'],
                          'pic': uri(pic.read_bytes(), 'image/webp') if pic.exists() else ''})
            shown.append('♪ ' + sg['title'] + ' ♪\n' + '\n'.join(sg['lyrics'])); starts.append(round(t, 3))
            t += L + (0 if last else SONG_GAP)
    args, chain = [], ''
    for k, (inp, flt) in enumerate(pieces):
        args += inp
        chain += f'[{k}:a]aresample={sr},aformat=sample_fmts=fltp:channel_layouts={"stereo" if ch == 2 else "mono"},{flt}[p{k}];'
    chain += ''.join(f'[p{k}]' for k in range(len(pieces))) + f'concat=n={len(pieces)}:v=0:a=1[o]'
    out = TMP / 'jul.mp3'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', *args, '-filter_complex', chain, '-map', '[o]',
                    '-ar', str(sr), '-ac', str(ch), '-b:a', '112k' if has_song else '48k', str(out)], check=True)
    data = out.read_bytes(); dur = duration(out)
    n = {'title': title, 'text': shown, 'choices': [], 'audio': uri(data, 'audio/mpeg'), 'alt': title,
         'duration': round(dur, 3), 'starts': [min(x, dur - 0.1) for x in starts]}
    if songs: n['songs'] = songs
    return n


julBooks, julDoors = [], []
if (JULDIR / 'afsnit.json').exists():
    for e in json.loads((JULDIR / 'afsnit.json').read_text(encoding='utf-8'))['eps']:
        art = JULDIR / 'billeder' / f"{e['id']}.webp"
        art_uri = uri(art.read_bytes(), 'image/webp') if art.exists() else ''
        ready = (JULWAV / e['id'] / 'plan.json').exists()
        julDoors.append({'day': e['day'], 'title': e['title'], 'blurb': e['blurb'], 'id': e['id'] if ready else None, 'art': art_uri})
        if not ready: continue
        n = jul_episode(e['id'], e['title'])
        julBooks.append({'id': e['id'], 'series': 'jul', 'day': e['day'], 'title': e['title'], 'genre': 'Julekalender',
                         'blurb': e['blurb'], 'sound': 'pejs', 'nodes': {'start': n}, 'count': 1, 'ends': 1,
                         'min': round(n['duration'] / 60), 'art': art_uri})
        print('ok jul', e['id'], n['duration'], len(n['text']), n.get('songs', []) and [x['start'] for x in n['songs']])
JULBANNER = JULDIR / 'billeder' / 'jul_banner.webp'
julBanner = uri(JULBANNER.read_bytes(), 'image/webp') if JULBANNER.exists() else ''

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
MUSIK = JULDIR.parent / 'musik'
JUL_CLIPS = {  # (fil, start, slut, fade ind, fade ud)
    'jul_intro': ('jul_tema_kor.mp3', 6.0, 24.6, 0.4, 1.6),             # første omkvæd
    'jul_outro': ('jul_tema_kor.mp3', 38.5, None, 1.5, 0),              # sidste omkvæd + slutakkord
    'jul_jingle': ('jul_tema_kor.mp3', 20.38, 25.98, 0.05, 1.7),        # kort: »ding, ding, ding – et ønske kommer frem«
    'jul_intro_special': ('jul_tema_orkester.mp3', 0.0, 16.8, 0.3, 1.8),
    'jul_outro_special': ('jul_tema_hygge.mp3', None, None, 2.0, 0),    # sidste 22 sek.
}
for k, (f, a, b, fi, fo) in JUL_CLIPS.items():
    src = MUSIK / f
    if not src.exists(): continue
    D = duration(src)
    if a is None: a = max(0, D - 22)
    end = b if b is not None else D
    L = end - a
    af = f'afade=t=in:d={fi}' + (f',afade=t=out:st={L - fo:.2f}:d={fo}' if fo else '')
    mus[k] = music_file(k, ['-ss', f'{a:.2f}', '-t', f'{L:.2f}', '-i', str(src), '-af', af], 160)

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
html = html.replace('const getBook = id => books.find(b=>b.id===id);', 'const julBooks = ' + json.dumps(julBooks, ensure_ascii=False) + ';\nconst julDoors = ' + json.dumps(julDoors, ensure_ascii=False) + ';\nconst julBanner = ' + json.dumps(julBanner) + ';\nconst getBook = id => books.find(b=>b.id===id)||julBooks.find(b=>b.id===id);', 1)
assert 'const julBooks' in html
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
// Julekalender: første afsnit om aftenen får hele omkvædet, de næste den korte jingle.
function introKey() {
  if (!current?.series) return 'intro';
  if (current.day >= 23) return 'jul_intro_special';
  const today = new Date().toDateString(); let seen = '';
  try { seen = localStorage.getItem('lydspor.julintro.v1') || ''; localStorage.setItem('lydspor.julintro.v1', today); } catch {}
  return seen === today ? 'jul_jingle' : 'jul_intro';
}
async function playIntro() {
  music.unlock();
  audio.muted = true; audio.play().catch(() => {}); audio.pause(); audio.muted = false; // låser lyd op på iPhone
  introTimer = -1;
  const d = await music.shot(introKey());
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
  music.shot(current?.series ? (current.day >= 23 ? 'jul_outro_special' : 'jul_outro') : 'outro', g ? g.dur + 0.5 : 0.8);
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

# ---------- Forside som på Netflix: julekalender øverst + rækker efter kategori ----------
HOME_JS = r"""
// Julekalenderen: låger åbner efter dato i december (1.-24.); resten af året er alle åbne.
function julOpen(day){const n=new Date(),m=n.getMonth();return m===11?n.getDate()>=day:m!==10;}
function julLit(){return julBooks.filter(complete).length;}
function door(d,next){
  const b=d.id&&getBook(d.id), open=julOpen(d.day);
  const ph=`<span class="cover jul-ph" data-day="${d.day}"></span>`;
  if(open&&b){
    const t=tile(b).replace('<article class="tile ','<article '+(next?'data-next ':'')+'class="tile door ');
    return t;
  }
  const img=open&&d.art?`<img class="cover" src="${d.art}" alt="" draggable="false">`:ph;
  return `<article class="tile door ${open?'soon':'locked'}">${img}<div class="tile-copy"><span class="tag">Låge ${d.day}</span>
    <span class="tile-title">${open?esc(d.title):'Åbner '+d.day+'. december'}</span><span class="meta"><span>${open?'Kommer snart':icon('clock',15)+'Låst'}</span></span></div></article>`;
}
function julRow(){
  if(!julDoors.length)return '';
  const nextDoor=julDoors.find(d=>d.id&&julOpen(d.day)&&!complete(getBook(d.id)));
  const nb=nextDoor&&getBook(nextDoor.id);
  const head=julBanner?`<div class="jul-hero"><img class="cover" src="${julBanner}" alt="" draggable="false"><div class="jul-copy">
      <div class="eyebrow">${icon('stars',18)}Julekalender</div><h2>Nollers hemmelige julepost</h2>
      <p>${julLit()} af 24 lys tændt på Nollers ønsketavle</p>
      ${nb?`<button class="primary" data-act="open" data-id="${nb.id}">${icon('play',18)}${state.history[nb.id]?'Fortsæt låge '+nb.day:'Åbn låge '+nb.day}</button>`:''}</div></div>`
    :`<div class="section-head"><h2>${icon('stars',24)}Nollers hemmelige julepost</h2><span class="jul-sub">Julekalender · ${julLit()} af 24 lys tændt</span></div>`;
  return `<section class="shelf jul">${head}
    <div class="tiles row-scroll" id="julRow">${julDoors.map(d=>door(d,d===nextDoor)).join('')}</div></section>`;
}
const shelves=[['Fortsæt, hvor I slap',b=>state.history[b.id]&&!complete(b)&&!b.series],['Eventyr',b=>b.genre==='Eventyr'],['Sjove historier',b=>b.genre==='Humor'],['Spænding og dyr',b=>['Mysterium','Dyr'].includes(b.genre)]];
function shelfRows(){
  return shelves.map(([name,f])=>{const list=books.filter(f);return list.length?`<section class="shelf"><div class="section-head"><h2>${name}</h2></div><div class="tiles row-scroll">${list.map(tile).join('')}</div></section>`:'';}).join('');
}
function julEnd(){
  const nx=julDoors.find(d=>d.day===current.day+1);
  const badge=`<div class="end-badge">${icon('stars')}${julLit()} af 24 lys tændt på Nollers ønsketavle</div>`;
  if(!nx)return badge+'<div class="end-badge">Glædelig jul!</div>';
  if(nx.id&&julOpen(nx.day))return badge+`<button class="answer" data-act="open" data-id="${nx.id}">${icon('play')}Næste låge: ${esc(nx.title)}${icon('arrow')}</button>`;
  return badge+`<div class="end-badge">${icon('clock')}Låge ${nx.day} ${julOpen(nx.day)?'kommer snart':'åbner '+nx.day+'. december'}</div>`;
}
// Sangnumre: stemningsbillede og sangtekst vises, mens koret synger.
let songShown=null;
function songView(t){
  const n=current&&node(), s=n?.songs?.find(x=>t>=x.start&&t<x.end)||null;
  if(s===songShown)return; songShown=s;
  let el=document.getElementById('songpic');
  if(!el){el=document.createElement('div');el.id='songpic';el.onclick=()=>el.classList.remove('show');document.body.append(el);}
  if(!s){el.classList.remove('show');return;}
  const lyr=n.text[n.starts.findIndex(x=>Math.abs(x-s.start)<.01)]||'';
  el.innerHTML=(s.pic?`<img src="${s.pic}" alt="">`:`<div class="note-ph">♪</div>`)+`<div class="lyr">${esc(lyr)}</div>`;
  requestAnimationFrame(()=>el.classList.add('show'));
}
"""
HOME_CSS = """
.row-scroll{display:flex!important;overflow-x:auto;scroll-snap-type:x mandatory;gap:16px;padding:2px 2px 8px;scrollbar-width:none;-webkit-overflow-scrolling:touch;scroll-padding-left:2px}
.row-scroll::-webkit-scrollbar{display:none}
.row-scroll>.tile{flex:0 0 clamp(250px,31%,380px);scroll-snap-align:start;min-height:0!important;position:relative;isolation:isolate;overflow:hidden}
.shelf .section-head{margin:30px 0 14px}
.jul .section-head{flex-wrap:wrap;gap:4px 16px;justify-content:flex-start}
.jul .section-head h2{display:flex;align-items:center;gap:10px}.jul .section-head h2 svg{color:var(--gold)}
.jul-sub{color:var(--dim);font-size:14px}
.jul-ph{display:block;background:radial-gradient(circle at 70% 38%,#ffbe6e40,transparent 55%),linear-gradient(160deg,#122848,#46181f)}
.jul-ph:before{content:attr(data-day);position:absolute;right:26%;top:16%;font:400 clamp(64px,7vw,110px)/1 var(--serif);color:#ffd48c}
.door.locked{opacity:.5}.door.locked .tile-copy,.door.soon .tile-copy{cursor:default}
.transcript p{white-space:pre-line}
#songpic{position:fixed;inset:0;z-index:50;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;padding:24px;background:#060a16f2;opacity:0;pointer-events:none;transition:opacity 1.2s}
#songpic.show{opacity:1;pointer-events:auto}
#songpic img{max-width:min(92vw,1100px);max-height:68vh;border-radius:20px;box-shadow:0 20px 60px #000a;animation:kb 40s ease-out both}
#songpic .note-ph{font-size:120px;color:var(--gold)}
#songpic .lyr{white-space:pre-line;text-align:center;color:#fff3dc;font:400 clamp(17px,2.1vw,24px)/1.45 var(--serif);max-width:34em}
.jul-hero{position:relative;isolation:isolate;overflow:hidden;border-radius:22px;min-height:clamp(250px,27vw,360px);display:flex;align-items:flex-end;padding:clamp(20px,3vw,40px);margin:20px 0 16px;box-shadow:0 12px 33px #06061638,inset 0 0 0 1px #fff2}
.jul-hero .cover{object-fit:cover;object-position:55% 35%}
.jul-hero:after{content:"";position:absolute;inset:0;z-index:-1;pointer-events:none;background:linear-gradient(0deg,#0a142ef2 0%,#0a142ea6 30%,transparent 62%),linear-gradient(90deg,#0a142e99,transparent 55%)}
.jul-copy{max-width:36em}.jul-copy h2{font:400 clamp(32px,3.8vw,56px)/1.04 var(--serif);margin:6px 0 4px;letter-spacing:-.02em}
.jul-copy p{color:#efe7da;margin:0 0 14px;font-size:clamp(15px,1.2vw,18px)}
.jul-copy .eyebrow{color:var(--gold);gap:8px;font-size:12px;font-weight:700;letter-spacing:.22em;text-transform:uppercase}
.jul-copy .primary{display:inline-flex;align-items:center;gap:8px}
@keyframes kb{from{transform:scale(1)}to{transform:scale(1.08)}}
@media(max-width:720px){.row-scroll>.tile{flex-basis:80%}}
"""
assert html.count('</style>') == 1
html = html.replace('</style>', HOME_CSS + '</style>', 1)
html = html.replace('function drawHome(){', HOME_JS + 'function drawHome(){', 1)
ui_reps = [
 ("function cover(b) {return `<img class=\"cover\" data-art=\"${b.id}\" alt=\"\" draggable=\"false\">`;}",
  "function cover(b) {return b.art?`<img class=\"cover\" data-art=\"${b.id}\" alt=\"\" draggable=\"false\">`:`<span class=\"cover jul-ph\" data-day=\"${b.day||''}\"></span>`;}"),
 ("<span>${icon('branch',full?18:16)}${b.ends} slutninger</span>",
  "<span>${b.series?icon('stars',full?18:16)+'Låge '+b.day:icon('branch',full?18:16)+b.ends+' slutninger'}</span>"),
 ("""  main.innerHTML=hero(books[featured])+`<section><div class="section-head"><h2>Flere godnathistorier</h2></div>
    <div class="tiles">${books.filter((b,i)=>featured!==i).map(tile).join('')}</div></section>`;
  paint(main);""",
  """  main.innerHTML=julRow()+hero(books[featured])+shelfRows();
  paint(main);
  const jr=$('#julRow'),nd=jr?.querySelector('[data-next]');if(jr&&nd)jr.scrollLeft=Math.max(0,nd.offsetLeft-jr.offsetLeft-2);"""),
 ("const results=books.filter(b=>{", "const results=[...julBooks,...books].filter(b=>{"),
 ("const matches=books.filter(b=>", "const matches=[...julBooks,...books].filter(b=>"),
 ("""<div class="end-badge">${icon('branch')}${h.found.length} af ${current.ends} slutninger fundet</div>
      <button class="answer" data-act="undo">${icon('branch')}Prøv et andet valg${icon('arrow')}</button>""",
  """${current.series?julEnd():`<div class="end-badge">${icon('branch')}${h.found.length} af ${current.ends} slutninger fundet</div>
      <button class="answer" data-act="undo">${icon('branch')}Prøv et andet valg${icon('arrow')}</button>`}"""),
 ("function updatePosition(t) {\n", "function updatePosition(t) {\n  songView(t);\n"),
 ("function renderScene(){\n  stopPrompt();stopIntro(.3);\n", "function renderScene(){\n  stopPrompt();stopIntro(.3);songView(-1);\n"),
 ("function go(page) {\n  stopPrompt();stopIntro(.3);\n", "function go(page) {\n  stopPrompt();stopIntro(.3);songView(-1);\n"),
 # pejs-lyd til julekalenderen: blød glød og små knitren
 ("const train = id === 'tog', woods = id === 'skov', space = id === 'drage';",
  "const train = id === 'tog', woods = id === 'skov', space = id === 'drage', fire = id === 'pejs';"),
 ("      if (space) {\n", "      if (fire) {\n        samples[i] = .55 * rumble + .07 * wind;\n      } else if (space) {\n"),
 ("    if (woods) {\n", "    if (fire) {\n      for (let t = .2; t < span - .3; t += .04 + Math.random() * Math.random() * .9) {\n        const s0 = Math.round(t * hz), amp = .04 + .5 * Math.random() ** 4;\n        for (let j = 0; j < hz * .01; j++) samples[s0 + j] += amp * (Math.random() * 2 - 1) * Math.exp(-j / (hz * .0018));\n      }\n    }\n    if (woods) {\n"),
]
for a_, b_ in ui_reps:
    assert html.count(a_) == 1, a_[:80]
    html = html.replace(a_, b_)
html = html.replace('Dansk syntetisk oplæsning med Piper.', 'Dansk oplæsning med Googles Gemini-stemmer.')
OUT.write_text(html, encoding='utf-8')
print('skrev', OUT, len(html) // 1024 // 1024, 'MB', len(books), 'historier')
