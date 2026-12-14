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


def uri(data, mime):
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
    # afsnitsstarter
    shown, starts, acc = [], [], 0
    bw = sum(weight(p) for p in spoken)
    for p in spoken:
        if p != '<short pause>':
            g = dur * acc / bw
            t = 0.0 if not starts else (snap(g, sil, 2.5) or g)
            if starts and t <= starts[-1] + 0.3: t = max(g, starts[-1] + 0.3)
            shown.append(p.replace('<short pause>', '').strip())
            starts.append(round(min(t, dur - 0.1), 3))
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

html = ORIG.read_text(encoding='utf-8')
i = html.index('const books = '); j = html.index('];\n', i) + 1
html = html[:i] + 'const books = ' + json.dumps(books, ensure_ascii=False) + html[j:]
html = html.replace('ambience.start(current.id,', 'ambience.start(current.sound||current.id,')
html = html.replace('Dansk syntetisk oplæsning med Piper.', 'Dansk oplæsning med Googles Gemini-stemmer.')
OUT.write_text(html, encoding='utf-8')
print('skrev', OUT, len(html) // 1024 // 1024, 'MB', len(books), 'historier')
