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
# ---------- Frys: genbrug det, der allerede er online ----------
# LYDSPOR_FRYS=<live index.html> tager godnathistorier, julekalender, musik og godnat-hilsner
# ordret fra den side, der er online. Så bygges kun appens kode og det nye indhold (fx miniserier),
# og alt det gamle forbliver byte-identisk – ingen genberegning af lyd, effekter eller billeder.
FRYS = os.environ.get('LYDSPOR_FRYS')
if FRYS:
    _live = Path(FRYS).read_text(encoding='utf-8')
    def live_const(name):
        assert _live.count(name) >= 1, 'mangler i live-siden: ' + name
        return json.JSONDecoder().raw_decode(_live, _live.index(name) + len(name))[0]
    LIVE = {k: live_const(n) for k, n in [('books', 'const books = '), ('julBooks', 'const julBooks = '),
            ('julDoors', 'const julDoors = '), ('julBanner', 'const julBanner = '),
            ('goodnights', 'const goodnights = '), ('music', 'const src = ')]}
    print('frys: genbruger', {k: (len(v) if isinstance(v, (list, dict)) else 'ok') for k, v in LIVE.items()})
books = []
for m in ([] if FRYS else META):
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
    # Scenebillederne klippes ud af 2x2-arket, så de kan vises hele i fuld skærm (som i julekalenderen).
    from PIL import Image as _Img
    sheet = _Img.open(IMG / f"{m['id']}_scenes.webp").convert('RGB')
    hw, hh = sheet.width // 2, sheet.height // 2
    quads = []
    for q in range(4):
        x0, y0 = (q % 2) * hw, (q // 2) * hh
        qb = io.BytesIO()
        sheet.crop((x0 + 6, y0 + 6, x0 + hw - 6, y0 + hh - 6)).save(qb, 'WEBP', quality=88, method=6)
        quads.append(uri(qb.getvalue(), 'image/webp'))
    for n_ in nodes.values():
        if 'pic' in n_: n_['pics'] = [{'t': 0.0, 'src': quads[n_.pop('pic')]}]
    books.append(b)
    print('ok', m['id'], {s: (nodes[s]['duration'], len(nodes[s]['text'])) for s in SEGS})


# ---------- Julekalender: Nollers hemmelige julepost ----------
JULDIR = Path(os.environ.get('LYDSPOR_JUL', HERE.parent / 'julekalender'))
JULWAV = Path(os.environ.get('LYDSPOR_JULWAV', HERE / 'julwav'))


SANGE = json.loads((JULDIR / 'sange.json').read_text(encoding='utf-8')) if (JULDIR / 'sange.json').exists() else {}
GAP, SONG_GAP = 1.0, 1.2
LYDTID = json.loads((JULDIR / 'lyd-tider.json').read_text(encoding='utf-8')) if (JULDIR / 'lyd-tider.json').exists() else {}


def pcm_len(f):
    """Præcis afspillet længde (ffprobe på mp3 medregner encoder-polstring)."""
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', str(f), '-ac', '1', '-ar', '44100', '-f', 's16le', '-'],
                         capture_output=True, check=True).stdout
    return len(raw) / 2 / 44100


def jul_noder(raw):
    """Manus med valg (låge 23 og 24): '=== navn ===' deler afsnittet i dele.
    I en del: <valg> med '* tekst -> del' og </valg>, og <videre del> (fortsætter uden valg).
    Spørgsmålet er det sidste tekstafsnit før <valg>; det læses for sig (prompt.wav) og står ikke i delens tekst.
    Returnerer None for et almindeligt afsnit. (Samme fortolkning som i gen_jul.py.)"""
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


def jul_episode(ep, title, seq=None, base=None, wavdir=None):
    """Sæt afsnittet sammen efter plan.json: oplæsningsbidder + evt. sangnumre i fuld kvalitet.
    <lyd navn> i manuskriptet lægger en lydeffekt ind i pausen før det næste tekstafsnit.
    seq: for et afsnit med valg, de dele (i rækkefølge), der sættes sammen til én scene i appen.
    Returnerer node med tekst, afsnitsstarter og sang-tidspunkter (til stemningsbilleder)."""
    base = base or JULDIR; wavdir = wavdir or JULWAV  # miniserier genbruger funktionen med egne mapper
    d = JULDIR.parent / 'musik' / 'effekter'
    man = base / 'afsnit' / f'{ep}.txt'
    if seq:
        noder = jul_noder(man.read_text(encoding='utf-8'))
        mparas = [x.strip() for x in '\n\n'.join(noder[s]['tekst'] for s in seq).split('\n\n') if x.strip()]
    else:
        mparas = [x.strip() for x in man.read_text(encoding='utf-8').split('\n\n')] if man.exists() else []
    lyde, pend = [], []  # [(tekstafsnit, [effekter])] i rækkefølge
    for p in mparas:
        m = re.fullmatch(r'<lyd ([\w-]+)>', p)
        if m: pend.append(m.group(1)); continue
        if re.fullmatch(r'<billede [\w-]+>', p) or p == '<short pause>' or p.startswith('<sang'): continue
        if re.fullmatch(r'<(?:husk|stjerne) [\w -]+>', p): continue  # miniseriernes markeringer læses ikke op
        if pend: lyde.append((p, pend)); pend = []
    # en effekt uden lydfil (fx ikke fundet endnu) springes over, så afsnittet bygges uden den
    for p, names in lyde:
        for nm in [n for n in names if not (d / f'{n}.mp3').exists()]:
            print('  ! effekt mangler fil, springes over', ep, nm); names.remove(nm)
    lyde = [(p, names) for p, names in lyde if names]
    if os.environ.get('LYDSPOR_UDEN_EFFEKTER'): lyde = []  # nødbremse: byg uden lydeffekter
    li = 0
    sfx_dur = {}
    d_ep = wavdir / ep
    plan = json.loads((d_ep / 'plan.json').read_text(encoding='utf-8'))
    if seq: plan = [x for s in seq for x in plan['nodes'][s]['plan']]  # bidderne ligger i en mappe pr. del
    # en sang uden lydfil (ikke lavet endnu) springes over, så afsnittet stadig bygges
    for x in [x for x in plan if 'sang' in x and not (x['sang'] in SANGE and (JULDIR.parent / 'musik' / 'sange' / SANGE[x['sang']]['file']).exists())]:
        print('  ! sang mangler, springes over', ep, x['sang']); plan.remove(x)
    has_song = any('sang' in x for x in plan)
    sr, ch = (44100, 2) if has_song else (44100, 1)
    pieces, shown, starts, songs, t = [], [], [], [], 0.0
    weight = lambda p: 18 if p == '<short pause>' else len(p) + 12
    PRE, POST = 0.25, 0.35
    for k, item in enumerate(plan):
        last = k == len(plan) - 1
        if 'wav' in item:
            w = d_ep / item['wav']; L = duration(w); sil = silences(w)
            paras = paragraphs(w.with_suffix('.txt').read_text(encoding='utf-8'))
            bw = sum(weight(p) for p in paras); acc = 0
            cuts, shift, sha = [], 0.0, None  # (klip-tidspunkt i bidden, effekter)
            for p in paras:
                if p != '<short pause>':
                    g = L * acc / bw
                    tt = 0.0 if acc == 0 else (snap(g, sil, 2.5) or g)
                    j = next((j for j in range(li, len(lyde)) if lyde[j][0] == p), None)
                    if j is not None:  # effekter uden match (ny tekst, ikke indtalt endnu) springes over
                        for x in lyde[li:j]: print('  ! lyd ikke placeret', ep, x[1], x[0][:40])
                        names = lyde[j][1]; li = j + 1
                        # kun klip, som align_lyd.py har bekræftet med ordgenkendelse (aldrig gæt)
                        sha = sha or hashlib.sha1(w.read_bytes()).hexdigest()[:16]
                        at = LYDTID.get(ep, {}).get(f'{sha}|{p[:60]}') or {}
                        if not at.get('ok'): print('  ! lyd ikke bekræftet, springes over', ep, names, p[:40])
                        else:
                            cut = at['cut']; tt = at['speech'] if acc else 0.0
                            for nm in names:
                                if nm not in sfx_dur: sfx_dur[nm] = pcm_len(d / f'{nm}.mp3')
                            cuts.append((cut, names)); shift += sum(PRE + sfx_dur[nm] + POST for nm in names)
                    st = t + tt + shift
                    if starts and st <= starts[-1] + 0.3: st = starts[-1] + 0.3
                    shown.append(p); starts.append(round(st, 3))
                acc += weight(p)
            nxt_song = not last and 'sang' in plan[k + 1]
            gap = 0 if last else (SONG_GAP if nxt_song else GAP)
            a, ins = 0.0, 0.0
            for cut, names in cuts:
                D = sum(PRE + sfx_dur[nm] + POST for nm in names)
                print(f'  lyd {ep} {"+".join(names)} {t + cut + ins:.3f} {D:.3f}'); ins += D
                if cut - a > 0.01: pieces.append((['-ss', f'{a:.3f}', '-t', f'{cut - a:.3f}', '-i', str(w)], 'anull'))
                for nm in names:
                    pieces.append((['-i', str(d / f'{nm}.mp3')], f'adelay={int(PRE * 1000)}:all=1,apad=pad_dur={POST}'))
                a = cut
            pieces.append((['-ss', f'{a:.3f}', '-i', str(w)], f'apad=pad_dur={gap}' if gap else 'anull'))
            t += L + gap + shift
        else:
            sg = SANGE[item['sang']]; src = JULDIR.parent / 'musik' / 'sange' / sg['file']
            a0 = sg.get('start') or 0.0; a1 = sg.get('end') or duration(src); L = a1 - a0
            fi = sg.get('fadein', 0.05); fo = sg.get('fadeout', 0.6)
            pieces.append((['-ss', f'{a0:.2f}', '-t', f'{L:.2f}', '-i', str(src)],
                           f'afade=t=in:d={fi},afade=t=out:st={L - fo:.2f}:d={fo}' + (f',apad=pad_dur={SONG_GAP}' if not last else '')))
            files = [JULDIR / 'billeder' / f'{x}.webp' for x in sg.get('pics') or [item['sang']]]
            pics = [uri(f.read_bytes(), 'image/webp') for f in files if f.exists()]
            songs.append({'start': round(t, 3), 'end': round(t + L, 3), 'title': sg['title'],
                          'pic': pics[0] if pics else '', 'pics': pics})
            shown.append('♪ ' + sg['title'] + ' ♪\n' + '\n'.join(sg['lyrics'])); starts.append(round(t, 3))
            t += L + (0 if last else SONG_GAP)
    args, chain = [], ''
    for k, (inp, flt) in enumerate(pieces):
        args += inp
        chain += f'[{k}:a]aresample={sr},aformat=sample_fmts=fltp:channel_layouts={"stereo" if ch == 2 else "mono"},{flt}[p{k}];'
    chain += ''.join(f'[p{k}]' for k in range(len(pieces))) + f'concat=n={len(pieces)}:v=0:a=1[o]'
    out = TMP / 'jul.mp3'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', *args, '-filter_complex', chain, '-map', '[o]',
                    '-ar', str(sr), '-ac', str(ch), '-b:a', '112k' if has_song else '80k', str(out)], check=True)
    for x in lyde[li:]: print('  ! lyd ikke placeret', ep, x[1], x[0][:40])
    data = out.read_bytes(); dur = duration(out)
    pics = []
    if mparas:  # <billede navn> foran et tekstafsnit: billedet vises, når det afsnit læses
        pend, k0 = [], 0
        for p in mparas:
            m = re.fullmatch(r'<billede ([\w-]+)>', p)
            if m: pend.append(m.group(1)); continue
            if re.fullmatch(r'<lyd [\w-]+>', p) or re.fullmatch(r'<(?:husk|stjerne) [\w -]+>', p): continue
            if not pend or p == '<short pause>' or p.startswith('<sang'): continue
            hit = next((i for i in range(k0, len(shown)) if shown[i] == p), None)
            if hit is not None:
                for name in pend:
                    f = base / 'billeder' / f'{name}.webp'
                    if f.exists(): pics.append({'t': round(starts[hit], 2), 'src': uri(f.read_bytes(), 'image/webp')})
                k0 = hit
            pend = []
    n = {'title': title, 'text': shown, 'choices': [], 'audio': uri(data, 'audio/mpeg'), 'alt': title,
         'duration': round(dur, 3), 'starts': [min(x, dur - 0.1) for x in starts]}
    if songs: n['songs'] = songs
    if pics: n['pics'] = pics
    return n


def jul_prompt(wav, q):
    """Spørgsmålet før et valg (som i godnathistorierne): lyd + tidspunkter, hvor hver mulighed begynder."""
    pdata, pdur = mp3(wav)
    psil = silences(TMP / 'x.mp3', d=0.18)
    sentences = re.findall(r'[^?.!]+[?.!]', q)
    assert len(sentences) == 3, f'spørgsmålet skal være tre sætninger: {q}'
    pos, cues = 0, [0.0]
    for snt in sentences[:-1]:
        pos += len(snt)
        g = pdur * pos / len(q)
        cues.append(round(snap(g, [x for x in psil if x[1] > 1.0], 1.5) or g, 3))
    return pdata, pdur, cues


def jul_valg_noder(ep, title, base=None, wavdir=None):
    """Låge med valg: hver scene i appen er en gren, der fortsætter (<videre>) til næste valg eller slutningen.
    Delene efter et <videre> lægges i forlængelse af grenen, så appens almindelige valg-logik kan bruges."""
    base = base or JULDIR; wavdir = wavdir or JULWAV
    noder = jul_noder((base / 'afsnit' / f'{ep}.txt').read_text(encoding='utf-8'))
    pj = json.loads((wavdir / ep / 'plan.json').read_text(encoding='utf-8'))['nodes']
    labels = {c['to']: c['label'] for nd in noder.values() for c in nd['valg']}
    nodes, todo = {}, ['start']
    while todo:
        x = todo.pop(0)
        if x in nodes: continue
        seq = [x]
        while not noder[seq[-1]]['valg'] and noder[seq[-1]]['videre']: seq.append(noder[seq[-1]]['videre'])
        n = jul_episode(ep, title if x == 'start' else labels[x], seq=seq, base=base, wavdir=wavdir)
        # miniserier: <husk navn værdi> gemmer et valg (fx føllet), <stjerne slags> giver en stjerne for slutningen
        tekst = ''.join(noder[s]['tekst'] for s in seq)
        sets = dict(re.findall(r'<husk (\w+) (\w+)>', tekst)); stars = re.findall(r'<stjerne (\w+)>', tekst)
        if sets: n['set'] = sets
        if stars: n['star'] = stars[-1]
        last = noder[seq[-1]]
        if last['valg']:
            pdata, pdur, cues = jul_prompt(wavdir / ep / pj[seq[-1]]['prompt'], last['spm'])
            n['choices'] = [{'label': c['label'], 'to': c['to']} for c in last['valg']]
            n['prompt'] = uri(pdata, 'audio/mpeg'); n['cues'] = cues; n['choiceDuration'] = round(pdur, 3)
            todo += [c['to'] for c in last['valg']]
        nodes[x] = n
        print('  scene', ep, x, '=', '+'.join(seq), n['duration'], 'valg:', [c['to'] for c in n['choices']])
    def paths(k): return [[k]] if not nodes[k]['choices'] else [[k] + p for c in nodes[k]['choices'] for p in paths(c['to'])]
    ps = paths('start')
    assert len({len(p) for p in ps}) == 1, 'alle veje skal have lige mange scener'
    ends = len({p[-1] for p in ps})
    exp = sum(sum(nodes[k]['duration'] for k in p) for p in ps) / len(ps)
    return nodes, len(ps[0]), ends, exp


julBooks, julDoors = [], []
if not FRYS and (JULDIR / 'afsnit.json').exists():
    for e in json.loads((JULDIR / 'afsnit.json').read_text(encoding='utf-8'))['eps']:
        art = JULDIR / 'billeder' / f"{e['id']}.webp"
        art_uri = uri(art.read_bytes(), 'image/webp') if art.exists() else ''
        ready = (JULWAV / e['id'] / 'plan.json').exists()
        julDoors.append({'day': e['day'], 'title': e['title'], 'blurb': e['blurb'], 'id': e['id'] if ready else None, 'art': art_uri})
        if not ready: continue
        if isinstance(json.loads((JULWAV / e['id'] / 'plan.json').read_text(encoding='utf-8')), dict):  # låge med valg
            nodes, count, ends, exp = jul_valg_noder(e['id'], e['title'])
            julBooks.append({'id': e['id'], 'series': 'jul', 'day': e['day'], 'title': e['title'], 'genre': 'Julekalender',
                             'blurb': e['blurb'], 'sound': 'pejs', 'nodes': nodes, 'count': count, 'ends': ends,
                             'min': round(exp / 60), 'art': art_uri})
            print('ok jul', e['id'], 'scener', list(nodes), 'count', count, 'ends', ends, 'ca.', round(exp), 's')
            continue
        n = jul_episode(e['id'], e['title'])
        julBooks.append({'id': e['id'], 'series': 'jul', 'day': e['day'], 'title': e['title'], 'genre': 'Julekalender',
                         'blurb': e['blurb'], 'sound': 'pejs', 'nodes': {'start': n}, 'count': 1, 'ends': 1,
                         'min': round(n['duration'] / 60), 'art': art_uri})
        print('ok jul', e['id'], n['duration'], len(n['text']), n.get('songs', []) and [x['start'] for x in n['songs']])
JULBANNER = JULDIR / 'billeder' / 'jul_banner.webp'
julBanner = uri(JULBANNER.read_bytes(), 'image/webp') if JULBANNER.exists() and not FRYS else ''

# ---------- Miniserier (Serier-fanen): én mappe pr. serie i miniserier/<navn>/ ----------
# afsnit.json: {"id", "series" (titel), "short" (kort navn), "order", "cover", "sound", "tema", "intro": [fra, til], "outro": fra, "eps": [...]}
# Afsnittene er historier med valg (ikke 'series', som er julekalenderens logik). Id'erne må ikke ændres (gemt fremskridt).
SERIEROOT = Path(os.environ.get('LYDSPOR_SERIER', HERE.parent / 'miniserier'))
SERIEWAV = Path(os.environ.get('LYDSPOR_SERIEWAV') or os.environ.get('LYDSPOR_ALMAWAV') or HERE / 'seriewav')
shows, SHOW_CLIPS = [], {}
VARIANT = re.compile(r'\{([^|{}]*)\|([^|{}]*)\}')
for af in sorted(SERIEROOT.glob('*/afsnit.json')):
    meta = json.loads(af.read_text(encoding='utf-8')); D = af.parent; sid = meta.get('id', D.name)
    eps = []
    for e in meta['eps']:
        if not (SERIEWAV / e['id'] / 'plan.json').exists(): print('  ! serie mangler lyd', e['id']); continue
        art = D / 'billeder' / f"{e['id']}.webp"
        raw = (D / 'afsnit' / f"{e['id']}.txt").read_text(encoding='utf-8')
        vars_ = None
        if VARIANT.search(raw):  # {a|b}: to udgaver (fx Kanel/Stjerne); appen vælger ud fra lytterens valg (meta['valg'])
            if not (SERIEWAV / (e['id'] + '_2') / 'plan.json').exists(): print('  ! serie mangler lyd', e['id'] + '_2'); continue
            vb = TMP / 'varianter' / sid; (vb / 'afsnit').mkdir(parents=True, exist_ok=True)
            if not (vb / 'billeder').is_symlink(): (vb / 'billeder').symlink_to((D / 'billeder').resolve())
            (vb / 'afsnit' / f"{e['id']}.txt").write_text(VARIANT.sub(lambda m: m.group(1), raw), encoding='utf-8')
            (vb / 'afsnit' / f"{e['id']}_2.txt").write_text(VARIANT.sub(lambda m: m.group(2), raw), encoding='utf-8')
            nodes, count, ends, exp = jul_valg_noder(e['id'], e['title'], base=vb, wavdir=SERIEWAV)
            nodes2 = jul_valg_noder(e['id'] + '_2', e['title'], base=vb, wavdir=SERIEWAV)[0]
            assert list(nodes2) == list(nodes), 'udgaverne skal have samme dele'
            (key, opts), = meta['valg'].items()
            vars_ = {'key': key, 'opts': opts, 'alt': nodes2}
        else:
            nodes, count, ends, exp = jul_valg_noder(e['id'], e['title'], base=D, wavdir=SERIEWAV)
        eps.append({'id': e['id'], 'show': sid, 'season': e.get('season', 1), 'ep': e['ep'], 'title': e['title'],
                    'genre': 'Miniserie', 'blurb': e['blurb'], 'sound': meta.get('sound', 'skov'), 'nodes': nodes,
                    'count': count, 'ends': ends, 'min': round(exp / 60),
                    'art': uri(art.read_bytes(), 'image/webp') if art.exists() else ''})
        if vars_: eps[-1]['vars'] = vars_
        print('ok serie', e['id'], 'scener', list(nodes), 'count', count, 'ends', ends, 'ca.', round(exp), 's')
    if not eps: continue
    cover = D / 'billeder' / meta.get('cover', f'{sid}_cover.webp')
    shows.append({**({'valg': meta['valg']} if meta.get('valg') else {}), **({'samling': meta['samling']} if meta.get('samling') else {}), 'id': sid, 'title': meta['series'], 'short': meta.get('short', meta['series']), 'order': meta.get('order', 99),
                  'banner': uri(cover.read_bytes(), 'image/webp') if cover.exists() else '', 'books': eps})
    if meta.get('tema'):  # kort kendingsmelodi før og efter (ikke godnat-musikken)
        a0, a1 = meta.get('intro', [0.0, 14.0])
        SHOW_CLIPS[f'{sid}_intro'] = (meta['tema'], a0, a1, 0.05, 1.5)
        SHOW_CLIPS[f'{sid}_outro'] = (meta['tema'], meta.get('outro'), None, 1.0, 0)
shows.sort(key=lambda x: x['order'])

RAW = HERE / 'lyria'
if not (RAW / 'intro_raw.mp3').exists(): RAW = HERE.parent / 'musik'  # repoet har råfilerne i musik/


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
if not FRYS and (RAW / 'intro_raw.mp3').exists():
    mus['intro'] = music_file('intro', ['-i', str(RAW / 'intro_raw.mp3'), '-t', str(INTRO_LEN),
                                        '-af', f'afade=t=in:d=0.4,afade=t=out:st={INTRO_LEN - 3.5}:d=3.5'], 128)
if not FRYS and (RAW / 'outro_raw.mp3').exists():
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
JUL_CLIPS.update(SHOW_CLIPS)  # miniseriernes temaer (fx alma_intro/alma_outro)
if FRYS: mus = dict(LIVE['music'])  # al gammel musik ordret fra live
for k, (f, a, b, fi, fo) in JUL_CLIPS.items():
    src = MUSIK / f
    if not src.exists() or (FRYS and k in mus): continue
    D = duration(src)
    if a is None: a = max(0, D - 22)
    end = b if b is not None else D
    L = end - a
    af = f'afade=t=in:d={fi}' + (f',afade=t=out:st={L - fo:.2f}:d={fo}' if fo else '')
    mus[k] = music_file(k, ['-ss', f'{a:.2f}', '-t', f'{L:.2f}', '-i', str(src), '-af', af], 160)

godnat = []
GN = HERE / 'godnat'
for i in ([] if FRYS else range(10)):
    pair = [GN / f'godnat_{i}_{o}.wav' for o in (0, 1)]
    if not all(f.exists() for f in pair):  # repoet har hilsnerne som mp3 i godnat/
        pair = [HERE.parent / 'godnat' / f'godnat_{i}_{o}.mp3' for o in (0, 1)]
    if not all(f.exists() for f in pair): break
    row = []
    for f in pair:
        out = TMP / 'gn.mp3'
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(f), '-af', 'adelay=900,apad=pad_dur=0.3',
                        '-ac', '1', '-ar', '24000', '-b:a', '64k', str(out)], check=True)
        row.append({'src': uri(out.read_bytes(), 'audio/mpeg'), 'dur': round(duration(out), 2)})
    godnat.append(row)
if FRYS:
    books, julBooks, julDoors, julBanner, godnat = LIVE['books'], LIVE['julBooks'], LIVE['julDoors'], LIVE['julBanner'], LIVE['goodnights']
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
  function unlock() { try { if (navigator.audioSession && navigator.audioSession.type !== 'playback') navigator.audioSession.type = 'playback'; } catch {} try { ac().resume(); } catch {} for (const k in src) load(k)?.catch?.(() => {}); }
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
// "I gang" først når der faktisk er lyttet lidt (bare at åbne en låge tæller ikke).
const started=b=>{const h=b&&state.history[b.id];return !!h&&(h.ended||h.time>5);};
// Seriesiden: alle låger, hvor langt man er nået, og start/fortsæt/forfra for hver.
function drawSeries(){
  header('serie');
  const nextDoor=julDoors.find(d=>d.id&&julOpen(d.day)&&!complete(getBook(d.id)));
  const nb=nextDoor&&getBook(nextDoor.id);
  const rows=julDoors.map(d=>{
    const b=d.id&&getBook(d.id), open=julOpen(d.day), done=b&&complete(b), go=b&&started(b)&&!done;
    const h=b&&state.history[b.id], w=go?wholeTime(b,h):null;
    const st=!open?`${icon('clock',15)}Åbner ${d.day}. december`:!b?'Kommer snart':done?`${icon('check',15)}Hørt`:go?`${icon('wave',15)}${seconds(w.left)} tilbage`:`${icon('clock',15)}Ca. ${b.min} min`;
    const img=open&&d.art?`<img class="cover" src="${d.art}" alt="" draggable="false">`:`<span class="cover jul-ph" data-day="${d.day}"></span>`;
    const acts=open&&b?`<button class="ep-play" data-act="${done?'fromstart':'open'}" data-id="${b.id}">${icon(done?'reset':'play',17)}${done?'Hør igen':go?'Fortsæt':'Start'}</button>`
      +(go?`<button class="ep-restart" data-act="fromstart" data-id="${b.id}">${icon('reset',15)}Forfra</button>`:''):'';
    return `<article class="ep${open&&b?'':' ep-off'}${d===nextDoor?' ep-next':''}">
      <div class="ep-art">${img}<span class="ep-day">${d.day}</span></div>
      <div class="ep-copy"><span class="ep-title">${open?esc(d.title):'Låge '+d.day}</span>${open?`<span class="ep-blurb">${esc(d.blurb)}</span>`:''}
        <span class="ep-stat">${st}</span>${go?`<span class="ep-bar"><span style="width:${w.percent}%"></span></span>`:''}</div>
      <div class="ep-acts">${acts}</div></article>`;
  }).join('');
  main.innerHTML=`<button class="subtle serie-back" data-act="home">${icon('back',17)}Historier</button>
    <section class="jul-hero serie-hero">${julBanner?`<img class="cover" src="${julBanner}" alt="" draggable="false">`:''}<div class="jul-copy">
      <div class="eyebrow">${icon('stars',18)}Julekalender · 24 låger</div><h1>Nollers hemmelige julepost</h1>
      <p>${julLit()} af 24 lys tændt på Nollers ønsketavle</p>
      <div class="jul-btns">${nb?`<button class="primary" data-act="open" data-id="${nb.id}">${icon('play',18)}${started(nb)?'Fortsæt låge '+nb.day:'Åbn låge '+nb.day}</button>`:''}
      <button class="jul-auto" data-act="autonext" role="switch" aria-checked="${!!state.autoNext}">${icon('play',16)}Autoplay: ${state.autoNext?'til':'fra'}</button></div></div></section>
    <section class="ep-list">${rows}</section>${galFolder()}`;
  paint(main);
}
// Billeder fra Nollers julepost: alle billeder fra de låger, der er åbnet (intet smugkig i kommende låger).
function julPics(b){
  const out=[],seen=new Set(),add=src=>{if(src&&!seen.has(src)){seen.add(src);out.push(src);}};
  add(b.art);
  for(const n of Object.values(b.nodes||{})){
    const all=(n.pics||[]).map(p=>({t:p.t,src:p.src}));
    for(const sg of n.songs||[]){const ps=sg.pics?.length?sg.pics:(sg.pic?[sg.pic]:[]);ps.forEach((src,i)=>all.push({t:sg.start+i*(sg.end-sg.start)/ps.length,src}));}
    all.sort((x,y)=>x.t-y.t).forEach(p=>add(p.src));
  }
  return out;
}
function galDoors(){return julDoors.filter(d=>d.id&&julOpen(d.day)&&getBook(d.id)).map(d=>({d,pics:julPics(getBook(d.id))}));}
let galList=[],galIdx=0,galX=null,galTouch=false;
function galFolder(){
  const g=galDoors(),all=g.flatMap(x=>x.pics);if(!all.length)return '';
  const pick=[0,1,2,3].map(i=>all[Math.floor((i+.5)*all.length/4)]);
  return `<section class="gal-folder"><button class="gal-card" data-act="galleri" aria-label="Billeder fra Nollers julepost">
    <span class="gal-stack">${pick.map(src=>`<img src="${src}" alt="" draggable="false" loading="lazy">`).join('')}</span>
    <span class="gal-copy"><span class="gal-title">Billeder fra Nollers julepost</span><span class="gal-sub">${all.length} billeder fra låge 1–${g.at(-1).d.day}</span></span>
    <span class="gal-go">${icon('next',22)}</span></button></section>`;
}
function drawGallery(){
  header('galleri');
  const g=galDoors();galList=g.flatMap(x=>x.pics);let k=0;
  main.innerHTML=`<button class="subtle serie-back" data-act="serie">${icon('back',17)}Julekalender</button>
    <div class="gal-head"><div class="eyebrow">${icon('stars',18)}Julekalender</div><h1>Billeder fra Nollers julepost</h1>
    <p>${galList.length} billeder fra de låger, der er åbnet. Tryk på et billede for at se det stort.</p></div>
    ${g.map(({d,pics})=>`<section class="gal-door"><h2><span>Låge ${d.day}</span>${esc(d.title)}</h2>
      <div class="gal-grid">${pics.map(src=>`<button class="gal-pic" data-act="galpic" data-index="${k++}" aria-label="Vis billedet stort"><img src="${src}" alt="" loading="lazy" draggable="false"></button>`).join('')}</div></section>`).join('')}`;
  paint(main);
}
function showGal(i){
  if(!galList.length)return;
  galIdx=(i+galList.length)%galList.length;
  if(!modal.open||!modal.classList.contains('gal')){
    modal.className='picture gal';
    modal.innerHTML=`<div class="art-view"><img id="modalHeading" alt="">
      <button class="gal-nav gal-prev" data-act="galprev" aria-label="Forrige billede">${icon('prev',26)}</button>
      <button class="gal-nav gal-next" data-act="galnext" aria-label="Næste billede">${icon('next',26)}</button>
      <span class="gal-count"></span></div>
      <button class="back-to-story" data-act="close">${icon('close',20)}Tilbage til billederne</button>`;
  }
  if(!galTouch){galTouch=true;
    modal.addEventListener('touchstart',e=>{galX=modal.classList.contains('gal')?e.touches[0].clientX:null;},{passive:true});
    modal.addEventListener('touchend',e=>{if(galX==null)return;const dx=e.changedTouches[0].clientX-galX;galX=null;if(Math.abs(dx)>45)showGal(galIdx+(dx<0?1:-1));},{passive:true});}
  $('#modalHeading').src=galList[galIdx];
  modal.querySelector('.gal-count').textContent=(galIdx+1)+' / '+galList.length;
  if(!modal.open)modal.showModal();
}
function julRow(){
  if(!julDoors.length)return '';
  const nextDoor=julDoors.find(d=>d.id&&julOpen(d.day)&&!complete(getBook(d.id)));
  const nb=nextDoor&&getBook(nextDoor.id);
  const head=julBanner?`<div class="jul-hero" data-act="serie" role="link" aria-label="Alle låger i julekalenderen"><img class="cover" src="${julBanner}" alt="" draggable="false"><div class="jul-copy">
      <div class="eyebrow">${icon('stars',18)}Julekalender</div><h2>Nollers hemmelige julepost</h2>
      <p>${julLit()} af 24 lys tændt på Nollers ønsketavle</p>
      <div class="jul-btns">${nb?`<button class="primary" data-act="open" data-id="${nb.id}">${icon('play',18)}${started(nb)?'Fortsæt låge '+nb.day:'Åbn låge '+nb.day}</button>`:''}
      <button class="jul-all" data-act="serie">${icon('book',18)}Alle låger</button></div></div></div>`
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
  if(nx.id&&julOpen(nx.day)&&autoPending&&autoTarget)return badge+autoCard(autoTarget);
  if(nx.id&&julOpen(nx.day))return badge+`<button class="answer" data-act="open" data-id="${nx.id}">${icon('play')}Næste låge: ${esc(nx.title)}${icon('arrow')}</button>`;
  return badge+`<div class="end-badge">${icon('clock')}Låge ${nx.day} ${julOpen(nx.day)?'kommer snart':'åbner '+nx.day+'. december'}</div>`;
}
// Autoplay: når en historie slutter, starter den næste selv.
// Julekalender: næste låge (kun låger, der er åbnet). Godnathistorier: kun godnathistorier,
// først dem, I ikke har hørt til ende; er alle hørt, en tilfældig. De kører i "Bare lyt".
// Stop = godnat og outro som normalt. Med skærmen slukket startes den næste med det samme.
let autoTimer=0,autoPending=false,autoSkipIntro=false,autoTarget=null,autoChain=0;
const AUTO_MAX=3; // som Netflix: efter 3 automatisk i træk holder den pause (godnat)
function clearAutoNext(){if(autoTimer){clearInterval(autoTimer);autoTimer=0;}}
function autoNextTarget(){
  if(!state.autoNext||!current||node().choices.length||window.sleepDue?.())return null;
  if(current.series){
    const nx=julDoors.find(d=>d.day===current.day+1);
    return nx&&nx.id&&julOpen(nx.day)&&getBook(nx.id)?{id:nx.id,title:nx.title,series:true}:null;
  }
  const others=books.filter(b=>b.id!==current.id&&!b.series);
  if(!others.length)return null;
  const fresh=others.filter(b=>!state.history[b.id]?.ended), pool=fresh.length?fresh:others;
  const b=pool[Math.floor(Math.random()*pool.length)];
  return {id:b.id,title:b.title,series:false};
}
// Historier med flere slutninger: spørg, om I vil vælge selv eller bare lytte.
// Julekalenderen spørger kun i låger med valg (23 og 24).
const julValg=b=>!!b&&Object.keys(b.nodes||{}).length>1;
function askMode(id){
  const b=getBook(id);
  if(!b||(b.series&&!julValg(b))||current?.id===id){openStory(id);return;}
  const h=state.history[id],resume=h&&!complete(b);
  dialog(esc(b.title),`<p class="mode-q">${resume?'Hvordan vil I høre resten?':'Hvordan vil I høre historien?'}</p>
  <div class="mode-pick">
    <button class="primary" data-act="startmode" data-mode="choose" data-id="${b.id}">${icon('branch',22)}<span>Vælg selv<small>I bestemmer, hvad der skal ske</small></span></button>
    <button class="secondary" data-act="startmode" data-mode="listen" data-id="${b.id}">${icon('headphones',22)}<span>Bare lyt<small>Historien vælger selv og stopper ved slutningen</small></span></button>
  </div>`);
}
function autoButton(){
  const on=!!state.autoNext;
  return `<button type="button" class="tool auto-tg" data-act="autonext" aria-pressed="${on}" aria-label="Autoplay" title="Autoplay ${on?'til':'fra'}"><svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M5 5.5 14.5 12 5 18.5z"/><path d="M18.5 5.5v13"/></svg><small>Auto</small></button>`;
}
function autoChanged(){
  document.querySelectorAll('.auto-tg').forEach(el=>{el.setAttribute('aria-pressed',String(!!state.autoNext));el.title='Autoplay '+(state.autoNext?'til':'fra');});
  if(!state.autoNext&&autoTimer&&current){clearAutoNext();drawReader();}
}
function autoCard(t){
  return `<div class="auto-next" id="autoNext">${icon('play',22)}<span>${t.series?'Næste låge':'Næste historie'} starter om <b>8</b> sek.<small>${esc(t.title)}</small></span>
    <div class="acts"><button class="primary" data-act="autogo">${icon('play',17)}Start nu</button><button class="secondary" data-act="autostop">Stop</button></div></div>`;
}
function startNext(t,manual=false){clearAutoNext();autoChain=manual?0:autoChain+1;autoSkipIntro=document.hidden;openStory(t.id,!t.series||julValg(getBook(t.id)),view!=='player');}
function runAutoNext(nx){
  if(document.hidden){startNext(nx);return;}
  let left=8;
  autoTimer=setInterval(()=>{
    const el=$('#autoNext');
    if(!current||!el||window.sleepDue?.()){clearAutoNext();return;}
    if(--left<=0||document.hidden){startNext(nx);return;}
    el.querySelector('b').textContent=left;miniSync();
  },1000);
  miniSync();
}
function endedNaturally(){
  let nx=autoNextTarget();
  if(nx&&autoChain>=AUTO_MAX){nx=null;autoChain=0;notify('Godnat! Autoplay holder pause efter 3 i træk.');}
  autoTarget=nx;autoPending=!!nx;finish(!nx);autoPending=false;
  if(nx)runAutoNext(nx);
}
// Mini-afspiller (som Spotify): historien spiller videre, når man går tilbage i appen.
// Afspilleren ligger skjult i #stage, og bjælken nederst viser, hvad der spiller. Et tryk åbner den igen.
const stage=$('#stage'), mini=$('#mini');
const backNames={home:'Historier',serie:'Julekalender',galleri:'Billeder',library:'Bibliotek'};
mini.querySelector('.mini-x').innerHTML=icon('close',22);
function showView(page){
  const p=page==='player';
  stage.hidden=!p;main.hidden=p;
  miniSync();
}
function redrawPage(){if(view==='home')drawHome();else if(view==='serie')drawSeries();else if(view==='galleri')drawGallery();else if(view==='library')drawLibrary();}
const storyOver=()=>!!current&&record().ended&&!node().choices.length;
function showPlayer(){
  if(!current)return;
  if(modal.open)modal.close();
  if(view!=='player')from=view;
  header('player');
  const back=stage.querySelector('.navline [data-act=return]');
  if(back)back.innerHTML=icon('back',17)+(backNames[from]||'Historier');
  cineSync();syncReading();
  window.scrollTo(0,0);
}
function stopPlayer(){
  stopPrompt();stopIntro(.3);songView(-1);cinema(false);clearAutoNext();
  if(current){savePosition();audio.pause();current=null;ambience.stop();audio.removeAttribute('src');audio.load();}
  stage.innerHTML='';sceneShown=null;
  try{if(navigator.mediaSession)navigator.mediaSession.metadata=null;}catch{}
  miniSync();
}
function miniArt(){
  const im=mini.querySelector('img'),src=(current&&(sceneShown||current.art))||'';
  if(src&&im.getAttribute('src')!==src)im.src=src;
  im.hidden=!src;
}
function miniTick(){
  if(mini.hidden||!current)return;
  const h=record(),d=readyForSeek&&isFinite(audio.duration)?audio.duration:node().duration;
  const t=h.ended?d:(readyForSeek?audio.currentTime:h.time);
  mini.querySelector('.mini-bar span').style.width=(d?Math.min(100,100*t/d):0)+'%';
}
function miniSync(){
  const on=!!current&&view!=='player';
  mini.hidden=!on;document.body.classList.toggle('has-mini',on);
  if(!on)return;
  const h=record(),n=node(),ask=h.ended&&n.choices.length>0&&!handsFree,over=h.ended&&!n.choices.length;
  const playing=!audio.paused||introTimer!==0;
  mini.querySelector('strong').textContent=current.title;
  mini.querySelector('small').textContent=autoTimer?'Næste starter om '+($('#autoNext b')?.textContent||8)+' sek.'
    :ask?'Tid til at vælge':over?'Slut. Godnat':current.series?'Julekalender · Låge '+current.day:current.genre+' · Del '+h.path.length+' af '+current.count;
  mini.classList.toggle('ask',!!ask);
  const pb=mini.querySelector('.mini-play'),lbl=h.ended?'Åbn afspilleren':playing?'Pause':'Afspil';
  pb.innerHTML=icon(h.ended?'arrow':playing?'pause':'play',24);
  pb.setAttribute('aria-label',lbl);pb.title=lbl;
  miniArt();miniTick();
}
audio.addEventListener('timeupdate',miniTick);
// Netlifys mærke "Powered by Netlify" ligger fast nederst til højre (en del af gratisplanen, må ikke skjules).
// Når det rammer bjælken, lægger bjælken sig ovenover det, så knapperne altid kan trykkes.
(function(){let ro=null,seen=null;
  const fit=()=>{const f=document.getElementById('nl-badge-frame');let lift=0;
    if(f&&f.isConnected){const r=f.getBoundingClientRect(),cs=getComputedStyle(f);
      if(cs.display!=='none'&&cs.visibility!=='hidden'&&r.height>0&&r.bottom>innerHeight-24){
        const w=Math.min(680,innerWidth-20),l=(innerWidth-w)/2;
        if(r.left<l+w-2&&r.right>l+2)lift=Math.ceil(innerHeight-r.top)+6;}}
    document.documentElement.style.setProperty('--nlb',lift+'px');};
  const watch=()=>{const f=document.getElementById('nl-badge-frame');
    if(f!==seen){seen=f;if(ro)ro.disconnect();ro=null;if(f&&window.ResizeObserver){ro=new ResizeObserver(fit);ro.observe(f);}}fit();};
  new MutationObserver(watch).observe(document.body,{childList:true});
  addEventListener('resize',fit);watch();})();
// Tilbage i appen efter en tur i en anden app: få pejselyden i gang igen, hvis telefonen har sat den på pause.
document.addEventListener('visibilitychange',()=>{
  if(document.hidden||!current)return;
  if(!audio.paused&&state.volume)ambience.start(current.sound||current.id,state.volume);
  miniSync();
});
// Fuld skærm: billederne fylder skærmen, teksten kan foldes sammen til en rund knap i hjørnet.
let wakeLock=null,cineFS=false;
function cineSync(){const b=document.body;b.classList.toggle('cine-min',b.classList.contains('cinema')&&!!state.cineMin);cineChoices();}
// Fuld skærm + valg: tekstboksen ruller selv ned, så valgknapperne altid kan ses.
function cineChoices(){if(!document.body.classList.contains('cinema'))return;requestAnimationFrame(()=>{const r=$('#reader'),bs=r?r.querySelectorAll('.decisions [data-act=choose]'):[];if(!bs.length)return;const over=bs[bs.length-1].getBoundingClientRect().bottom-r.getBoundingClientRect().bottom+18;if(over>0)r.scrollTop+=over;});}
async function keepAwake(on){
  try{
    if(on&&!wakeLock&&navigator.wakeLock){wakeLock=await navigator.wakeLock.request('screen');wakeLock.addEventListener('release',()=>{wakeLock=null;});}
    else if(!on&&wakeLock){const w=wakeLock;wakeLock=null;await w.release();}
  }catch{}
}
function cinema(on){
  const b=document.body;
  if(on===b.classList.contains('cinema'))return;
  b.classList.toggle('cinema',on);b.classList.remove('cine-hide');cineSync();keepAwake(on);cinePoke();
  const fsEl=document.fullscreenElement||document.webkitFullscreenElement;
  if(on){
    const standalone=matchMedia('(display-mode: standalone)').matches||navigator.standalone;
    const el=document.documentElement,rq=el.requestFullscreen||el.webkitRequestFullscreen;
    if(!standalone&&rq){try{cineFS=true;const p=rq.call(el);p?.catch?.(()=>{cineFS=false;});}catch{cineFS=false;}}
  }else{
    cineFS=false;
    if(fsEl){try{(document.exitFullscreen||document.webkitExitFullscreen).call(document)?.catch?.(()=>{});}catch{}}
  }
}
for(const ev of ['fullscreenchange','webkitfullscreenchange'])document.addEventListener(ev,()=>{if(cineFS&&!(document.fullscreenElement||document.webkitFullscreenElement)){cineFS=false;cinema(false);}});
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&document.body.classList.contains('cinema'))keepAwake(true);});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&document.body.classList.contains('cinema')&&!modal.open){e.stopImmediatePropagation();cinema(false);}},true);
// Som YouTube/Netflix: knapperne gemmer sig efter 4 sek., mens den spiller; et tryk viser dem igen.
let cineIdle=0;
function cinePoke(){
  const b=document.body;clearTimeout(cineIdle);
  if(!b.classList.contains('cinema'))return;
  b.classList.remove('cine-hide');
  cineIdle=setTimeout(()=>{if(b.classList.contains('cinema')&&!audio.paused&&!$('#autoNext'))b.classList.add('cine-hide');},4000);
}
document.addEventListener('click',e=>{
  const b=document.body;
  if(!b.classList.contains('cinema')||e.target.closest('button,input,a,#reader,#songpic,dialog'))return;
  if(!e.target.closest('.jacket'))return;
  if(b.classList.contains('cine-hide'))cinePoke();else{clearTimeout(cineIdle);b.classList.add('cine-hide');}
});
document.addEventListener('input',e=>{if(e.target.id==='seek')cinePoke();});
document.addEventListener('play',e=>{if(e.target===audio)cinePoke();},true);
document.addEventListener('pause',e=>{if(e.target===audio&&document.body.classList.contains('cinema')){clearTimeout(cineIdle);document.body.classList.remove('cine-hide');}},true);
// Som Spotify: titel og billede på låseskærmen / i kontrolcenteret.
function mediaMeta(){
  if(!('mediaSession' in navigator)||!current||typeof MediaMetadata==='undefined')return;
  try{
    const art=sceneShown||current.art;
    navigator.mediaSession.metadata=new MediaMetadata({title:current.title,artist:current.series?'Nollers hemmelige julepost · Låge '+current.day:'Lydspor · Godnathistorier',album:'Lydspor',
      artwork:art?[{src:new URL(art,location.href).href,type:'image/webp'}]:[]});
  }catch{}
}
try{
  const ms=navigator.mediaSession;
  ms?.setActionHandler('play',()=>{if(current)play();});
  ms?.setActionHandler('pause',()=>{audio.pause();});
  ms?.setActionHandler('seekbackward',()=>{if(current)jump(Math.max(0,audio.currentTime-10));});
  ms?.setActionHandler('seekforward',()=>{if(current)jump(audio.currentTime+10);});
}catch{}
// Del Lydspor: QR-kode og link (forsiden og Indstillinger).
const appUrl='https://lydspor-godnat.netlify.app/', qrSrc='__QR__';
function qrBox(sz){return `<div class="qr-box"><img src="${qrSrc}" alt="QR-kode til Lydspor" width="${sz}" height="${sz}" draggable="false"></div>`;}
function shareCard(){
  return `<section class="share-card">${qrBox(132)}<div class="share-copy"><h2>Del Lydspor</h2>
    <p>Scan koden med kameraet på en anden telefon eller iPad, så åbner Lydspor med det samme.</p>
    <span class="share-url">lydspor-godnat.netlify.app</span>
    ${navigator.share?`<button class="secondary share-btn" data-act="share">${icon('arrow',16)}Del link</button>`:''}</div></section>`;
}
// Sangnumre: stemningsbilleder (skifter undervejs) og sangtekst vises, mens koret synger.
let songShown=null,songIdx=-1;
function songView(t){
  if(view!=='player')t=-1;
  const n=current&&node(), s=n?.songs?.find(x=>t>=x.start&&t<x.end)||null;
  let el=document.getElementById('songpic');
  if(!el){el=document.createElement('div');el.id='songpic';el.onclick=()=>el.classList.remove('show');document.body.append(el);}
  if(!s){if(songShown){songShown=null;songIdx=-1;el.classList.remove('show');}return;}
  const pics=s.pics?.length?s.pics:(s.pic?[s.pic]:[]);
  const idx=pics.length?Math.min(pics.length-1,Math.floor((t-s.start)/(s.end-s.start)*pics.length)):-1;
  if(s===songShown&&idx===songIdx)return;
  if(s!==songShown){
    songShown=s;
    const lyr=n.text[n.starts.findIndex(x=>Math.abs(x-s.start)<.01)]||'';
    el.innerHTML=(pics.length?`<div class="sp-frame">${pics.map((p,i)=>`<img src="${p}" alt="" data-i="${i}">`).join('')}</div>`:`<div class="note-ph">♪</div>`)+`<div class="lyr">${esc(lyr)}</div>`;
    requestAnimationFrame(()=>el.classList.add('show'));
  }
  songIdx=idx;
  el.querySelectorAll('.sp-frame img').forEach(im=>im.classList.toggle('on',+im.dataset.i===idx));
}
// Scenebilleder: skifter undervejs i julekalenderens afsnit (glider over i hinanden).
let sceneShown=null;
function sceneView(t){
  const n=current&&node(), jk=document.querySelector('.player .jacket');
  if(!jk||!n?.pics?.length)return;
  let src=current.art;
  for(const p of n.pics){if(p.t<=t+.05)src=p.src;else{const im=new Image();im.src=p.src;break;}}
  if(src===sceneShown)return; sceneShown=src;mediaMeta();miniArt();
  let ls=jk.querySelectorAll('img.scene');
  if(!ls.length){const base=jk.querySelector('.cover');for(let i=0;i<2;i++){const im=document.createElement('img');im.className='cover scene';im.alt='';im.draggable=false;base.after(im);}ls=jk.querySelectorAll('img.scene');}
  const [a,b]=ls, top=a.classList.contains('on')?b:a, old=top===a?b:a;
  if(src===current.art){a.classList.remove('on');b.classList.remove('on');return;}
  top.classList.remove('on');
  if(top.getAttribute('src')===src&&top.complete){top.classList.add('on');old.classList.remove('on');return;}
  top.onload=()=>{top.classList.add('on');old.classList.remove('on');};
  top.src=src;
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
#songpic .sp-frame{position:relative;width:min(92vw,1100px,calc(68vh * 16 / 9));aspect-ratio:16/9;border-radius:20px;overflow:hidden;box-shadow:0 20px 60px #000a;background:#0b1424}
#songpic .sp-frame img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:0;transition:opacity 1.6s ease}
#songpic .sp-frame img.on{opacity:1;animation:kb 30s ease-out both}
.jacket img.scene{opacity:0;transition:opacity 1.4s ease;object-position:42% 50%}
.jacket img.scene.on{opacity:1;animation:kb 45s ease-out both}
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
.jul-hero[data-act]{cursor:pointer}
.jul-btns{display:flex;flex-wrap:wrap;gap:10px}
.jul-all{gap:8px;padding:12px 18px;border-radius:999px;background:#ffffff1f;color:#fff;font-weight:600;font-size:15px;backdrop-filter:blur(6px)}
.serie-back{margin:4px 0 10px}
.serie-hero{min-height:clamp(230px,34vw,400px);margin-bottom:20px}
.serie-hero h1{font:400 clamp(32px,4vw,58px)/1.04 var(--serif);margin:6px 0 4px;letter-spacing:-.02em}
.ep-list{display:grid;gap:12px;padding-bottom:48px}
.ep{display:grid;grid-template-columns:clamp(120px,21vw,230px) 1fr auto;gap:18px;align-items:center;padding:10px;border-radius:16px;background:#ffffff0b;border:1px solid #ffffff12}
.ep-next{border-color:var(--gold);background:#ffffff14}
.ep-off{opacity:.5}
.ep-art{position:relative;aspect-ratio:16/9;border-radius:10px;overflow:hidden;background:#0a142e;isolation:isolate}
.ep-art .jul-ph:before{display:none}
.ep-art .cover{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.ep-day{position:absolute;left:6px;top:6px;min-width:26px;text-align:center;padding:2px 7px;border-radius:8px;background:#0a142ed9;color:var(--gold);font-weight:700;font-size:14px}
.ep-copy{display:flex;flex-direction:column;gap:5px;min-width:0}
.ep-title{font:400 clamp(19px,1.8vw,25px)/1.15 var(--serif)}
.ep-blurb{color:var(--dim);font-size:14px;line-height:1.4;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.ep-stat{display:flex;align-items:center;gap:6px;font-size:13px;color:#e9e3d8}
.ep-bar{display:block;height:4px;max-width:280px;border-radius:4px;background:#ffffff26;overflow:hidden}
.ep-bar>span{display:block;height:100%;background:var(--gold)}
.ep-acts{display:flex;flex-direction:column;gap:8px;align-items:stretch}
.ep-play,.ep-restart{gap:7px;padding:11px 18px;border-radius:999px;font-weight:700;font-size:15px;white-space:nowrap}
.ep-play{background:var(--gold);color:#1b1407}
.ep-restart{background:#ffffff17;color:#fff;font-weight:600}
.gal-folder{padding:6px 0 56px}
.gal-card{display:grid;grid-template-columns:auto 1fr auto;gap:20px;align-items:center;width:100%;padding:14px 18px 14px 14px;border-radius:18px;background:linear-gradient(135deg,#ffda9021,#ffffff0b);border:1px solid #ffda9047;color:var(--ink);text-align:left}
.gal-stack{display:grid;grid-template-columns:1fr 1fr;gap:4px;width:clamp(120px,21vw,230px);aspect-ratio:16/9;border-radius:12px;overflow:hidden;background:#0a142e}
.gal-stack img{width:100%;height:100%;object-fit:cover;display:block}
.gal-copy{display:grid;gap:6px}
.gal-title{font:400 clamp(20px,2.4vw,28px)/1.15 var(--serif)}
.gal-sub{color:#c3c4db;font-size:15px}
.gal-go{display:grid;place-items:center;width:44px;height:44px;border-radius:50%;background:var(--gold);color:#1b1407}
.gal-head{margin:8px 0 22px}.gal-head h1{font:400 clamp(30px,4.4vw,52px)/1.08 var(--serif);margin:8px 0 10px}.gal-head p{color:#c3c4db;margin:0}
.gal-door{margin:0 0 30px}
.gal-door h2{display:flex;gap:12px;align-items:baseline;font:400 clamp(20px,2.4vw,26px)/1.2 var(--serif);margin:0 0 12px}
.gal-door h2 span{font:750 13px/1 DM,system-ui,sans-serif;color:var(--gold);letter-spacing:.06em;text-transform:uppercase;white-space:nowrap}
.gal-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(clamp(140px,22vw,240px),1fr));gap:10px}
.gal-pic{padding:0;border:0;border-radius:12px;overflow:hidden;aspect-ratio:16/9;background:#0a142e;cursor:zoom-in}
.gal-pic img{width:100%;height:100%;object-fit:cover;display:block;transition:transform .25s}
.gal-pic:hover img{transform:scale(1.04)}
.gal .art-view{position:relative}
.gal-nav{position:absolute;top:50%;transform:translateY(-50%);width:48px;height:48px;border-radius:50%;display:grid;place-items:center;background:#0a142ecc;color:#fff;border:1px solid #ffffff30}
.gal-prev{left:10px}.gal-next{right:10px}
.gal-count{position:absolute;left:50%;bottom:10px;transform:translateX(-50%);padding:4px 12px;border-radius:999px;background:#0a142ecc;color:#fff;font-size:14px;font-weight:600}
.jul-auto{gap:8px;padding:10px 16px;border-radius:999px;background:#0a142e99;color:#fff;font-weight:650;font-size:15px;border:1px solid #ffffff33}
.mode-q{margin:4px 0 18px;color:var(--soft,#c9cbe0)}
.mode-pick{display:grid;gap:12px}
.mode-pick button{display:flex;align-items:center;gap:14px;text-align:left;width:100%;box-sizing:border-box;max-width:100%;white-space:normal;min-height:72px;padding:14px 18px;border-radius:16px;font-size:18px;justify-content:flex-start}
.mode-pick button span{display:flex;flex-direction:column;gap:3px}
.mode-pick small{font-size:13px;font-weight:500;opacity:.8;white-space:normal}
.mode-pick button>svg{flex-shrink:0}
.controls .play-pause{flex-shrink:0}
.controls .tool{min-width:0;flex-shrink:1}
.auto-tg{color:#9a9dbf}.auto-tg[aria-pressed=true]{color:var(--gold)}
.controls .auto-tg small{top:auto;bottom:-3px;font-size:9px;letter-spacing:.05em}
.jul-auto[aria-checked=true]{background:#ffda9033;border-color:var(--gold);color:var(--gold)}
.auto-next{display:grid;grid-template-columns:auto 1fr;gap:10px 14px;align-items:center;padding:14px 16px;border-radius:16px;background:#ffda901c;border:1px solid #ffda9055;margin-bottom:6px}
.auto-next{position:relative;overflow:hidden}
.auto-next:after{content:'';position:absolute;left:0;bottom:0;height:4px;width:100%;background:var(--gold);animation:autobar 8s linear forwards}
@keyframes autobar{to{width:0}}
.auto-next>svg{color:var(--gold)}
.auto-next span{font-weight:650;font-size:16px}.auto-next small{display:block;color:#c3c4db;font-weight:500;font-size:14px;margin-top:2px}
.auto-next .acts{grid-column:1/-1;display:flex;gap:10px}.auto-next .acts button{flex:1;margin:0;min-height:46px;gap:8px}
.share-card{display:grid;grid-template-columns:auto 1fr;gap:22px;align-items:center;margin:16px 0 44px;padding:18px;border-radius:20px;background:#ffffff0b;border:1px solid #ffffff14;max-width:660px}
.qr-box{background:#fff;border-radius:14px;padding:8px;line-height:0;flex:none}
.qr-box img{display:block;width:132px;height:132px}
.share-copy h2{font:400 clamp(22px,2.4vw,28px)/1.15 var(--serif);margin:0 0 6px}
.share-copy p{margin:0 0 8px;color:#c3c4db;font-size:15px}
.share-url{color:var(--gold);font-weight:650;font-size:15px}
.share-btn{margin-top:12px;min-height:42px}
.share-mini{display:flex;gap:16px;align-items:center}.share-mini .qr-box img{width:110px;height:110px}.share-mini p{margin:0;font-size:14px;color:#c3c4db;line-height:1.5}.share-mini b{color:var(--gold)}
@media(max-width:520px){.share-card{grid-template-columns:1fr;justify-items:center;text-align:center}}
.cine-x,.cine-bubble,.cine-fold{display:none}
body.cinema{overflow:hidden}
body.cinema header,body.cinema .navline{display:none!important}
body.cinema .player{position:fixed;inset:0;z-index:40;display:block;min-height:0;border:0;border-radius:0;background:#04060d}
body.cinema .jacket{position:absolute;inset:0;height:auto;max-height:none;min-height:0;border-radius:0;background:#04060d;justify-content:flex-end;padding:0 max(18px,env(safe-area-inset-right)) max(14px,env(safe-area-inset-bottom)) max(18px,env(safe-area-inset-left))}
body.cinema .jacket .cover,body.cinema .jacket img.scene{object-fit:contain;object-position:50% 50%}
body.cinema .jacket:after{background:linear-gradient(0deg,#04060de6 0,#04060d99 13%,transparent 30%)}
body.cinema .jacket .eyebrow,body.cinema .jacket h1,body.cinema .jacket .save,body.cinema .jacket .enlarge{display:none}
body.cinema .jacket .speaker{width:min(720px,100%);margin:0 auto;transition:opacity .35s}
body.cinema .cine-x{display:grid;place-items:center;position:absolute;z-index:3;top:max(14px,env(safe-area-inset-top));left:max(14px,env(safe-area-inset-left));transition:opacity .35s}
body.cinema.cine-hide .jacket .speaker,body.cinema.cine-hide .cine-x{opacity:0;pointer-events:none}
body.cinema.cine-min .cine-bubble{display:grid;place-items:center;position:absolute;z-index:3;top:max(14px,env(safe-area-inset-top));right:max(14px,env(safe-area-inset-right));width:58px;height:58px;border-radius:50%;background:var(--gold);color:#1b1407;box-shadow:0 8px 24px #0008;border:0}
body.cinema #reader{position:fixed;z-index:45;top:max(14px,env(safe-area-inset-top));right:max(14px,env(safe-area-inset-right));width:min(430px,calc(100vw - 28px));max-height:min(62vh,580px);min-height:0;overflow:auto;padding:16px 18px;gap:10px;border-radius:20px;background:#0a0f22e6;-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);border:1px solid #ffffff22;box-shadow:0 18px 50px #0009}
body.cinema.cine-min #reader{display:none}
body.cinema #reader .overall,body.cinema #reader .footline{display:none}
body.cinema #reader .question h2,body.cinema #reader .decisions h2{font-size:20px;padding-right:44px}
body.cinema #reader .text-wrap{flex:none;height:min(40vh,400px);min-height:0}
body.cinema #reader .transcript p{font-size:17px;line-height:1.5}
body.cinema .cine-fold{display:grid;place-items:center;position:absolute;top:10px;right:10px;width:38px;height:38px;border-radius:50%;background:#ffffff1f;color:#fff;border:0;z-index:2}
@media(max-width:600px) and (orientation:portrait){body.cinema #reader{top:calc(max(14px,env(safe-area-inset-top)) + 58px);left:max(14px,env(safe-area-inset-left));right:auto;width:calc(100vw - 28px);max-height:34vh}
 body.cinema #reader .text-wrap{height:18vh}
 body.cinema:not(.cine-min) .jacket .cover,body.cinema:not(.cine-min) .jacket img.scene{object-position:50% 66%}}
@media(max-width:720px){.gal-card{grid-template-columns:104px 1fr auto;gap:12px;padding:10px}.gal-stack{width:104px}.gal-go{width:38px;height:38px}.gal-grid{grid-template-columns:1fr 1fr;gap:8px}}
@media(max-width:720px){.ep{grid-template-columns:104px 1fr;gap:12px}.ep-blurb{display:none}.ep-acts{grid-column:1/-1;flex-direction:row}.ep-acts>button{flex:1}.ep-off .ep-acts{display:none}}
@media(max-width:720px){.row-scroll>.tile{flex-basis:80%}}
#mini{position:fixed;z-index:30;left:50%;transform:translateX(-50%);bottom:max(10px,env(safe-area-inset-bottom),var(--nlb,0px));width:min(680px,calc(100vw - 20px));box-sizing:border-box;display:flex;align-items:center;gap:6px;padding:8px 8px 11px 8px;border-radius:18px;background:#141a36f2;-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);border:1px solid #ffffff22;box-shadow:0 14px 40px #000a;overflow:hidden}
#mini[hidden]{display:none}
#mini .mini-open{flex:1;min-width:0;min-height:0;display:flex;align-items:center;gap:12px;margin:0;padding:0;background:none;border:0;border-radius:12px;color:inherit;text-align:left;font:inherit;cursor:pointer;box-shadow:none}
#mini .mini-open img{width:52px;height:52px;border-radius:11px;object-fit:cover;flex:none;background:#0a142e}
#mini .mini-open img[hidden]{display:none}
.mini-txt{display:flex;flex-direction:column;gap:3px;min-width:0}
.mini-txt strong{font-size:16px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mini-txt small{font-size:13px;font-weight:500;color:#c3c4db;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#mini.ask .mini-txt small{color:var(--gold);font-weight:650}
#mini .mini-play,#mini .mini-x{flex:none;display:grid;place-items:center;width:48px;height:48px;min-height:0;margin:0;border-radius:50%;border:0;padding:0;cursor:pointer;box-shadow:none}
#mini .mini-play{background:var(--gold);color:#1b1407}
#mini .mini-x{background:none;color:#c3c4db}
.mini-bar{position:absolute;left:0;right:0;bottom:0;height:3px;background:#ffffff1a}
.mini-bar span{display:block;height:100%;width:0;background:var(--gold);transition:width .3s linear}
body.has-mini #main{padding-bottom:calc(96px + env(safe-area-inset-bottom) + var(--nlb,0px))}
@media(max-width:360px){#mini{gap:4px;padding:7px 6px 10px 7px}#mini .mini-open{gap:9px}#mini .mini-open img{width:44px;height:44px}#mini .mini-play{width:44px;height:44px}#mini .mini-x{width:36px;height:44px}}
body.has-mini #toast{bottom:calc(96px + env(safe-area-inset-bottom) + var(--nlb,0px))}
body.cinema #reader:has(.decisions){max-height:min(80vh,660px)}
body.cinema.cine-min #reader:has(.decisions [data-act=choose]){display:flex}
body.cinema #reader:has(.decisions [data-act=choose]) .cine-fold{display:none}
@media(max-width:600px) and (orientation:portrait){body.cinema #reader:has(.decisions){max-height:64vh}}
"""
assert html.count('</style>') == 1
html = html.replace('</style>', HOME_CSS + '</style>', 1)
import base64 as _b64
_qr = next((q for q in (JULDIR.parent / 'qr' / 'lydspor-qr.svg', HERE.parent / 'qr' / 'lydspor-qr.svg') if q.exists()), None)
assert _qr, 'QR-kode mangler: lydspor/qr/lydspor-qr.svg'
QR_URI = 'data:image/svg+xml;base64,' + _b64.b64encode(_qr.read_bytes()).decode()
html = html.replace('function drawHome(){', HOME_JS.replace('__QR__', QR_URI) + 'function drawHome(){', 1)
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
 ("  image.src=n.pic==null?current.art:current.scenes;", "  image.src=n.pic==null?(sceneShown||current.art):current.scenes;"),
 ("const results=books.filter(b=>{", "const results=[...julBooks,...books].filter(b=>{"),
 ("const matches=books.filter(b=>", "const matches=[...julBooks,...books].filter(b=>"),
 ("""<div class="end-badge">${icon('branch')}${h.found.length} af ${current.ends} slutninger fundet</div>
      <button class="answer" data-act="undo">${icon('branch')}Prøv et andet valg${icon('arrow')}</button>""",
  """${current.series?julEnd():`<div class="end-badge">${icon('branch')}${h.found.length} af ${current.ends} slutninger fundet</div>
      <button class="answer" data-act="undo">${icon('branch')}Prøv et andet valg${icon('arrow')}</button>`}"""),
 ("function updatePosition(t) {\n", "function updatePosition(t) {\n  songView(t);sceneView(t);\n"),
 ("function renderScene(){\n  stopPrompt();stopIntro(.3);\n", "function renderScene(){\n  stopPrompt();stopIntro(.3);songView(-1);sceneShown=null;\n"),
 ("function go(page) {\n  stopPrompt();stopIntro(.3);\n", "function go(page) {\n  stopPrompt();stopIntro(.3);songView(-1);\n"),
 # seriesiden for julekalenderen
 ("  page==='home'?drawHome():drawLibrary();", "  page==='home'?drawHome():page==='serie'?drawSeries():page==='galleri'?drawGallery():drawLibrary();"),
 ("${from==='home'?'Historier':'Bibliotek'}", "${from==='home'?'Historier':from==='serie'?'Julekalender':'Bibliotek'}"),
 ("  if(current)syncTimeline();else if(view==='home')drawHome();else drawLibrary();", "  if(current)syncTimeline();else if(view==='home')drawHome();else if(view==='serie')drawSeries();else if(view==='galleri')drawGallery();else drawLibrary();"),
 ("      if(current)syncReading();else if(view==='home')drawHome();else drawLibrary();", "      if(current)syncReading();else if(view==='home')drawHome();else if(view==='serie')drawSeries();else if(view==='galleri')drawGallery();else drawLibrary();"),
 ("    case 'home':go('home');break;\n", "    case 'home':go('home');break;\n    case 'serie':go('serie');break;\n    case 'galleri':go('galleri');break;\n    case 'galpic':showGal(Number(index));break;\n    case 'galprev':showGal(galIdx-1);break;\n    case 'galnext':showGal(galIdx+1);break;\n    case 'fromstart':{const f=state.history[id]?.found||[];state.history[id]={path:['start'],time:0,ended:false,date:Date.now(),found:f};persist();julValg(getBook(id))?askMode(id):openStory(id);break;}\n"),
 # pejs-lyd til julekalenderen: blød glød og små knitren
 ("const train = id === 'tog', woods = id === 'skov', space = id === 'drage';",
  "const train = id === 'tog', woods = id === 'skov', space = id === 'drage', fire = id === 'pejs';"),
 ("      if (space) {\n", "      if (fire) {\n        samples[i] = .55 * rumble + .07 * wind;\n      } else if (space) {\n"),
 ("    if (woods) {\n", "    if (fire) {\n      for (let t = .2; t < span - .3; t += .04 + Math.random() * Math.random() * .9) {\n        const s0 = Math.round(t * hz), amp = .04 + .5 * Math.random() ** 4;\n        for (let j = 0; j < hz * .01; j++) samples[s0 + j] += amp * (Math.random() * 2 - 1) * Math.exp(-j / (hz * .0018));\n      }\n    }\n    if (woods) {\n"),
 # play på en historie med flere slutninger: spørg Vælg selv / Bare lyt
 ("    case 'open':openStory(id);break;",
  "    case 'open':askMode(id);break;\n    case 'startmode':openStory(id,button.dataset.mode==='listen');break;"),
 # autoplay er slået til som standard (et gemt valg om at slå det fra respekteres)
 ("state={saved:[],history:{},speed:1,volume:.6,lastVolume:.6,textSize:1,follow:true,readChoices:true};",
  "state={saved:[],history:{},speed:1,volume:.6,lastVolume:.6,textSize:1,follow:true,readChoices:true,autoNext:true};"),
 # autoplay-knap i afspilleren, til højre for +10
 ("${btn('forward','10 sekunder frem',icon('forward',28)+'<small>10</small>')}", "${btn('forward','10 sekunder frem',icon('forward',28)+'<small>10</small>')}\n            ${autoButton()}"),
 # forsiden: Del Lydspor med QR-kode nederst
 ("main.innerHTML=julRow()+hero(books[featured])+shelfRows();", "main.innerHTML=julRow()+hero(books[featured])+shelfRows()+shareCard();"),
 # Indstillinger: autoplay og Del Lydspor
 ("${toggleSetting('readChoices','Læs valgene højt','Hør begge muligheder, før du vælger.')}",
  "${toggleSetting('readChoices','Læs valgene højt','Hør begge muligheder, før du vælger.')}\n    ${toggleSetting('autoNext','Autoplay: afspil næste automatisk','Julekalenderen fortsætter med næste låge. Godnathistorierne fortsætter med en, I ikke har hørt, og ellers en tilfældig.')}"),
 ('<details class="about">', '<section class="settings-block"><h3>${icon(\'heart\',18)}Del Lydspor</h3><div class="share-mini">${qrBox(110)}<p>Scan koden med kameraet på en anden telefon eller iPad.<br><b>lydspor-godnat.netlify.app</b></p></div></section>\n    <details class="about">'),
 # autoplay: naturlig slutning -> næste låge (søvntimeren kan stadig stoppe)
 ("  window.refreshSleepTimer = refresh;\n", "  window.refreshSleepTimer = refresh;\n  window.sleepDue = due;\n"),
 ("  }else finish();\n};", "  }else endedNaturally();\n};"),
 ("  if(introPending&&!record().ended&&record().path.length===1&&record().time<.5){introPending=false;playIntro();return;}",
  "  if(autoSkipIntro){autoSkipIntro=false;introPending=false;}\n  if(introPending&&!record().ended&&record().path.length===1&&record().time<.5){introPending=false;playIntro();return;}"),
 ("function go(page) {\n  stopPrompt();stopIntro(.3);songView(-1);\n", "function go(page) {\n  stopPrompt();stopIntro(.3);songView(-1);cinema(false);clearAutoNext();\n"),
 ("function renderScene(){\n  stopPrompt();stopIntro(.3);songView(-1);sceneShown=null;\n", "function renderScene(){\n  stopPrompt();stopIntro(.3);songView(-1);sceneShown=null;clearAutoNext();cineSync();\n"),
 ("  window.refreshSleepTimer?.();\n  persist();\n  window.scrollTo(0,0);", "  window.refreshSleepTimer?.();\n  persist();mediaMeta();\n  window.scrollTo(0,0);"),
 # fuld skærm: knapper i afspilleren og i tekstvinduet
 ("${btn('enlarge','Vis hele billedet',icon('expand',21),'circle enlarge')}",
  "${btn('cinema','Fuld skærm',icon('expand',21),'circle enlarge')+btn('cinemaoff','Luk fuld skærm',icon('close',22),'circle cine-x')+btn('cinetext','Vis teksten',icon('book',24),'cine-bubble')}"),
 ("  $('#reader').innerHTML=head+content;", "  $('#reader').innerHTML=btn('cinetext','Skjul teksten','<svg aria-hidden=\"true\" width=\"20\" height=\"20\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.4\" stroke-linecap=\"round\"><path d=\"M5 12h14\"/></svg>','cine-fold')+head+content;cineChoices();"),
 ("function handle(button){\n  const {act,id,index,rate}=button.dataset;\n", "function handle(button){\n  const {act,id,index,rate}=button.dataset;\n  if(act!=='autogo')autoChain=0;cinePoke();\n"),
 ("${current.series?julEnd():`<div class=\"end-badge\">", "${current.series?julEnd():(autoPending&&autoTarget?autoCard(autoTarget):'')+`<div class=\"end-badge\">"),
 ("  showingResult=true;savePosition();drawReader();", "  showingResult=true;document.body.classList.remove('cine-min','cine-hide');clearTimeout(cineIdle);savePosition();drawReader();"),
 ("    case 'serie':go('serie');break;\n",
  "    case 'serie':go('serie');break;\n    case 'cinema':cinema(true);break;\n    case 'cinemaoff':cinema(false);break;\n    case 'cinetext':state.cineMin=!document.body.classList.contains('cine-min');persist();cineSync();break;\n    case 'autonext':state.autoNext=!state.autoNext;persist();autoChanged();if(view==='serie')drawSeries();notify(state.autoNext?'Autoplay er slået til.':'Autoplay er slået fra.');break;\n    case 'autostop':clearAutoNext();drawReader();sayGoodnight();break;\n    case 'autogo':if(autoTarget)startNext({...autoTarget},true);break;\n    case 'share':navigator.share?.({title:'Lydspor · Godnathistorier',url:appUrl}).catch(()=>{});break;\n"),
 # mini-afspiller: afspilleren i sit eget felt (#stage) og bjælken nederst
 ('<main id="main" class="wrap"></main>',
  '<main id="stage" class="wrap" hidden></main>\n<main id="main" class="wrap"></main>\n<div id="mini" hidden><button type="button" class="mini-open" data-act="miniopen" aria-label="Åbn afspilleren"><img alt="" draggable="false"><span class="mini-txt"><strong></strong><small></small></span></button><button type="button" class="mini-play" data-act="miniplay" aria-label="Afspil"></button><button type="button" class="mini-x" data-act="ministop" aria-label="Stop og luk afspilleren" title="Stop"></button><span class="mini-bar" aria-hidden="true"><span></span></span></div>'),
 ("function header(page) {\n  view=page;\n", "function header(page) {\n  view=page;showView(page);\n"),
 ("  stopPrompt();stopIntro(.3);songView(-1);cinema(false);clearAutoNext();\n  if(current){savePosition();audio.pause();current=null;ambience.stop();audio.removeAttribute('src');audio.load();}\n  if(modal.open) modal.close();",
  "  if(current&&!storyOver()){cinema(false);savePosition();}else stopPlayer();\n  if(modal.open) modal.close();"),
 ("function openStory(id,auto=false) {\n  if(modal.open)modal.close();\n  if(current?.id===id) return;",
  "function openStory(id,auto=false,stay=false) {\n  if(modal.open)modal.close();\n  if(current?.id===id){if(view!=='player')showPlayer();return;}"),
 ("  if(view!=='player')from=view;\n  handsFree=auto;", "  if(view!=='player'&&!stay)from=view;\n  handsFree=auto;"),
 ("  header('player');\n  if(handsFree&&record().ended", "  if(!stay)header('player');\n  if(handsFree&&record().ended"),
 ("  main.innerHTML=`<div class=\"navline\">", "  stage.innerHTML=`<div class=\"navline\">"),
 ("${from==='home'?'Historier':from==='serie'?'Julekalender':'Bibliotek'}", "${backNames[from]||'Historier'}"),
 ("  paint(main);\n  $('.jacket .cover').alt=n.alt;", "  paint(stage);\n  stage.querySelector('.jacket .cover').alt=n.alt;"),
 ("  persist();mediaMeta();\n  window.scrollTo(0,0);", "  persist();mediaMeta();\n  if(view==='player')window.scrollTo(0,0);"),
 ("function updatePlay(){\n", "function updatePlay(){\n  miniSync();\n"),
 ("  if(!current)return;\n  if(e.key==='Escape'){go(from);return;}", "  if(!current||view!=='player')return;\n  if(e.key==='Escape'){go(from);return;}"),
 ("      if(current)syncReading();else if(view==='home')drawHome();else if(view==='serie')drawSeries();else if(view==='galleri')drawGallery();else drawLibrary();",
  "      if(current)syncReading();redrawPage();"),
 ("  if(current)syncTimeline();else if(view==='home')drawHome();else if(view==='serie')drawSeries();else if(view==='galleri')drawGallery();else drawLibrary();",
  "  if(current)syncTimeline();redrawPage();"),
 ("""  if(view==='library')drawLibrary();
  else{
    const old=document.querySelector('.save[data-id="'+id+'"]');
    old.outerHTML=bookmark(b,view==='home'&&books[featured].id!==id?18:21);
  }""",
  """  document.querySelectorAll('.save[data-id="'+id+'"]').forEach(old=>{old.outerHTML=bookmark(b,Number(old.querySelector('svg')?.getAttribute('width'))||21);});
  if(view==='library')drawLibrary();"""),
 ("    case 'fromstart':{const f=", "    case 'fromstart':{if(current?.id===id)stopPlayer();const f="),
 ("function usePlace(i){\n  const m=state.places[i];", "function usePlace(i){\n  const m=state.places[i];\n  if(current?.id===m.book)stopPlayer();"),
 ("  function apply(){\n    go('home');", "  function apply(){\n    stopPlayer();go('home');"),
 ("    case 'cinemaoff':cinema(false);break;\n",
  "    case 'cinemaoff':cinema(false);break;\n    case 'miniopen':showPlayer();break;\n    case 'miniplay':if(!current)break;if(record().ended)showPlayer();else if(introTimer){stopIntro();updatePlay();}else if(audio.paused)play();else audio.pause();break;\n    case 'ministop':stopPlayer();break;\n"),
]
for a_, b_ in ui_reps:
    assert html.count(a_) == 1, a_[:80]
    html = html.replace(a_, b_)
html = html.replace('Dansk syntetisk oplæsning med Piper.', 'Dansk oplæsning med Googles Gemini-stemmer.')
ALMA_JS = r"""
// Miniserier (Serier-fanen). Hver serie: egen række på forsiden, egen serieside med sæsoner og »Næste afsnit« til sidst.
let curShow=shows[0]?.id;
const showOf=b=>shows.find(s=>s.id===b?.show)||shows[0];
const showNext=s=>s.books.find(b=>!complete(b))||s.books[0];
const showHeard=s=>s.books.filter(complete).length;
function showRow(s){
  const nx=showNext(s);
  const head=`<div class="jul-hero alma-hero" data-act="show" data-id="${s.id}" role="link" aria-label="Alle afsnit af ${esc(s.title)}">${s.banner?`<img class="cover" src="${s.banner}" alt="" draggable="false">`:''}<div class="jul-copy">
      <div class="eyebrow">${icon('stars',18)}Miniserie · ${s.books.length} afsnit</div><h2>${esc(s.title)}</h2>
      <p>${showHeard(s)} af ${s.books.length} afsnit hørt</p>
      <div class="jul-btns"><button class="primary" data-act="open" data-id="${nx.id}">${icon('play',18)}${started(nx)?'Fortsæt':'Hør'} afsnit ${nx.ep}</button>
      <button class="jul-all" data-act="show" data-id="${s.id}">${icon('book',18)}Alle afsnit</button></div></div></div>`;
  return `<section class="shelf jul alma">${head}<div class="tiles row-scroll">${s.books.map(tile).join('')}</div></section>`;
}
function showRows(){return shows.map(showRow).join('');}
// Serier: oversigt over serierne (miniserierne og julekalenderen som special).
function drawShows(){
  header('serier');
  const card=(act,id,banner,eyebrow,title,sub)=>`<div class="jul-hero show-card" data-act="${act}" data-id="${id}" role="link" aria-label="${esc(title)}">${banner?`<img class="cover" src="${banner}" alt="" draggable="false">`:''}<div class="jul-copy">
      <div class="eyebrow">${icon('stars',18)}${eyebrow}</div><h2>${esc(title)}</h2><p>${sub}</p>
      <div class="jul-btns"><button class="primary" data-act="${act}" data-id="${id}">${icon('book',18)}Se serien</button></div></div></div>`;
  const seasons=s=>new Set(s.books.map(b=>b.season)).size;
  main.innerHTML=`<div class="gal-head"><h1>Serier</h1><p>Historier i flere afsnit, hvor I selv vælger, hvad der skal ske.</p></div>
    <section class="show-list">${shows.map(s=>card('show',s.id,s.banner,'Serie · '+(seasons(s)>1?seasons(s)+' sæsoner':'Sæson 1')+' · '+s.books.length+' afsnit',s.title,showHeard(s)+' af '+s.books.length+' afsnit hørt')).join('')}
    ${julDoors.length?card('serie','',julBanner,'Julekalender · 24 låger','Nollers hemmelige julepost',julLit()+' af 24 lys tændt på Nollers ønsketavle'):''}</section>`;
  paint(main);
}
// Seriesiden: alle afsnit, delt op i sæsoner (samme opbygning som julekalenderens side).
function drawShow(){
  header('show');
  const s=shows.find(x=>x.id===curShow)||shows[0];
  backNames.show=s.short;
  const nx=showNext(s);
  const row=b=>{
    const h=state.history[b.id],done=complete(b),go=started(b)&&!done,w=go?wholeTime(b,h):null;
    const found=h?.found?.length||0;
    const sv=s.samling?` · ${s.samling.tegn||'★'} ${starsGot(s,b).length} af ${starsIn(b).length}`:'';
    const st=done?`${icon('check',15)}Hørt · ${found} af ${b.ends} slutninger fundet${sv}`:go?`${icon('wave',15)}${seconds(w.left)} tilbage`:`${icon('clock',15)}Ca. ${b.min} min · ${b.ends} slutninger`;
    const img=b.art?`<img class="cover" src="${b.art}" alt="" draggable="false">`:`<span class="cover jul-ph" data-day=""></span>`;
    const acts=`<button class="ep-play" data-act="${done?'fromstart':'open'}" data-id="${b.id}">${icon(done?'reset':'play',17)}${done?'Hør igen':go?'Fortsæt':'Start'}</button>`
      +(go?`<button class="ep-restart" data-act="fromstart" data-id="${b.id}">${icon('reset',15)}Forfra</button>`:'');
    return `<article class="ep${b===nx?' ep-next':''}">
      <div class="ep-art">${img}<span class="ep-day">${b.ep}</span></div>
      <div class="ep-copy"><span class="ep-title">${esc(b.title)}</span><span class="ep-blurb">${esc(b.blurb)}</span>
        <span class="ep-stat">${st}</span>${go?`<span class="ep-bar"><span style="width:${w.percent}%"></span></span>`:''}</div>
      <div class="ep-acts">${acts}</div></article>`;
  };
  const seasons=[...new Set(s.books.map(b=>b.season))];
  main.innerHTML=`<button class="subtle serie-back" data-act="serier">${icon('back',17)}Serier</button>
    <section class="jul-hero serie-hero">${s.banner?`<img class="cover" src="${s.banner}" alt="" draggable="false">`:''}<div class="jul-copy">
      <div class="eyebrow">${icon('stars',18)}Serie · ${s.books.length} afsnit</div><h1>${esc(s.title)}</h1>
      <p>${showHeard(s)} af ${s.books.length} afsnit hørt</p>
      <div class="jul-btns">${nx?`<button class="primary" data-act="open" data-id="${nx.id}">${icon('play',18)}${started(nx)?'Fortsæt':'Hør'} afsnit ${nx.ep}</button>`:''}
      <button class="jul-auto" data-act="autonext" role="switch" aria-checked="${!!state.autoNext}">${icon('play',16)}Autoplay: ${state.autoNext?'til':'fra'}</button></div></div></section>
    ${stald(s)}${seasons.map(n=>`<div class="section-head season-head"><h2>Sæson ${n}</h2></div>
    <section class="ep-list">${s.books.filter(b=>b.season===n).map(row).join('')}</section>`).join('')}`;
  paint(main);
}
// Godnathistorier: kun godnathistorierne (samme hylder som forsiden).
function drawGodnat(){
  header('godnat');
  main.innerHTML=hero(books[featured])+shelfRows();
  paint(main);
}
// Hukommelse på tværs af afsnit (fx Æblegårdens føl og stjerner). Egen nøgle; de gamle nøgler røres ikke.
const serieKey='lydspor.serier.v1';
let serieMem={};try{serieMem=JSON.parse(localStorage.getItem(serieKey))||{};}catch{}
const serieSave=()=>{try{localStorage.setItem(serieKey,JSON.stringify(serieMem));}catch{}};
function serieVariant(b){
  if(!b?.vars)return;
  b.vars.base??=b.nodes;
  const v=serieMem[b.show]?.valg?.[b.vars.key];
  b.nodes=v&&v===b.vars.opts[1]?b.vars.alt:b.vars.base;
}
function serieMark(b,n){
  if(!b?.ep||!n||(!n.set&&!n.star))return;
  const m=(serieMem[b.show]??={valg:{},stjerner:{}});
  if(n.set)Object.assign(m.valg,n.set);
  if(n.star){const s=[].concat(m.stjerner[b.id]||[]);if(!s.includes(n.star))s.push(n.star);m.stjerner[b.id]=s;} // stjerner samles, intet går tabt
  serieSave();
}
// Hvilke stjerner kan findes i et afsnit, og hvilke er fundet
const starsIn=b=>[...new Set(Object.values(b.nodes).map(n=>n.star).filter(Boolean))];
const starsGot=(s,b)=>[].concat(serieMem[s.id]?.stjerner?.[b.id]||[]);
function stald(s){
  const c=s.samling;if(!c)return '';
  const m=serieMem[s.id]||{valg:{},stjerner:{}};
  const all=Object.values(m.stjerner).flat(),cnt=k=>all.filter(x=>x===k).length;
  const total=s.books.reduce((a,b)=>a+starsIn(b).length,0);
  let top='';
  if(s.valg){const [key]=Object.keys(s.valg),v=m.valg[key],name=v?v[0].toUpperCase()+v.slice(1):'';
    top=`<p>${name?`${key==='foel'?'Dit føl':'Dit valg'}: <b>${esc(name)}</b>`:'Du vælger dit føl i afsnit 1.'}</p>`;}
  else if(c.tekst)top=`<p>${esc(c.tekst)}</p>`;
  let rang='';
  if(c.rang){let r=c.rang[0][1];for(const [n,l] of c.rang)if(all.length>=n||(n==='alle'&&all.length>=total&&total))r=l;rang=`<p class="stald-rang">Din rang: <b>${esc(r)}</b></p>`;}
  return `<section class="stald"><h2>${esc(c.titel)}</h2>${top}${rang}
    <p class="stald-sum">${all.length} af ${total} ${esc(c.enhed)} fundet${all.length<total?(all.length?'. Lyt igen og vælg en anden vej for at finde flere.':'. Hver slutning giver noget nyt.'):''}</p>
    <div class="stald-stars">${Object.entries(c.slags).map(([k,l])=>`<span class="stald-star${cnt(k)?'':' stald-tom'}"><span class="stald-n">${cnt(k)}</span> ${esc(l)}</span>`).join('')}</div></section>`;
}
function fundKort(){
  const s=showOf(current),n=node();
  if(!s?.samling||!n?.star)return '';
  const l=s.samling.slags[n.star]||n.star;
  return `<div class="fund-kort">${esc(s.samling.fundet||'Du fandt')}: <b>${esc(l)}</b><span>${esc(s.samling.titel)}</span></div>`;
}
const nextEp=b=>{const s=showOf(b),i=s.books.indexOf(s.books.find(x=>x.id===b.id));return s.books[i+1]||null;};
function almaEnd(){
  const nx=nextEp(current),f=fundKort();
  if(!nx||(autoPending&&autoTarget))return f;
  return f+`<button class="answer" data-act="open" data-id="${nx.id}">${icon('play')}Næste afsnit: ${esc(nx.title)}${icon('arrow')}</button>`;
}
"""
alma_reps = [
 ("  if(state.volume)ambience.start(current.sound||current.id,state.volume);\n}\n",
  "  if(state.volume)ambience.start(current.sound||current.id,state.volume);\n  playWatch(seq);\n}\n"
  "// Vagthund (iPhone): hvis fortællingen ikke kommer i gang, prøv igen; ellers stop skovlyden og bed om et tryk på afspil.\n"
  "let watchT=0;\nfunction playWatch(seq){\n  clearTimeout(watchT);audio.muted=false;const t0=audio.currentTime;\n"
  "  const stuck=()=>current&&seq===loadNumber&&!audio.paused&&!record().ended&&audio.currentTime<=t0+.05;\n"
  "  watchT=setTimeout(()=>{if(!stuck())return;audio.pause();audio.play().catch(()=>{});\n"
  "    watchT=setTimeout(()=>{if(!stuck())return;audio.pause();ambience.stop();updatePlay();notify('Tryk på afspil for at høre historien.');},7000);},7000);\n}\n"),
 ('<nav aria-label="Hovedmenu"><button data-act="home" id="homeTab">Historier</button><button data-act="library" id="libTab">Mit bibliotek</button></nav>',
  '<nav aria-label="Hovedmenu"><button data-act="home" id="homeTab">Forside</button><button data-act="serier" id="showsTab">Serier</button><button data-act="godnat" id="godnatTab">Godnat</button><button data-act="library" id="libTab">Mit bibliotek</button></nav>'),
 ("  for(const [id,key] of [['#homeTab','home'],['#libTab','library']]){\n    if(page===key) $(id).setAttribute('aria-current','page');\n    else $(id).removeAttribute('aria-current');\n  }\n  document.title=page==='player'?current.title+' · Lydspor':page==='library'?'Mit bibliotek · Lydspor':'Lydspor · Godnathistorier';",
  "  const tab={home:'#homeTab',serie:'#homeTab',galleri:'#homeTab',serier:'#showsTab',show:'#showsTab',godnat:'#godnatTab',library:'#libTab'}[page];\n  for(const id of ['#homeTab','#showsTab','#godnatTab','#libTab']){\n    if(id===tab) $(id).setAttribute('aria-current','page');\n    else $(id).removeAttribute('aria-current');\n  }\n  document.title=page==='player'?current.title+' · Lydspor':page==='library'?'Mit bibliotek · Lydspor':page==='godnat'?'Godnathistorier · Lydspor':page==='serier'||page==='show'?'Serier · Lydspor':'Lydspor';"),
 ('<title>Lydspor · Godnathistorier</title>', '<title>Lydspor</title>'),
 ("const backNames={home:'Historier',serie:'Julekalender',galleri:'Billeder',library:'Bibliotek'};",
  "const backNames={home:'Forside',serie:'Julekalender',galleri:'Billeder',library:'Bibliotek',serier:'Serier',show:'Serien',godnat:'Godnathistorier'};"),
 ("else if(view==='galleri')drawGallery();else if(view==='library')drawLibrary();}",
  "else if(view==='galleri')drawGallery();else if(view==='serier')drawShows();else if(view==='show')drawShow();else if(view==='godnat')drawGodnat();else if(view==='library')drawLibrary();}"),
 ("page==='galleri'?drawGallery():drawLibrary();",
  "page==='galleri'?drawGallery():page==='serier'?drawShows():page==='show'?drawShow():page==='godnat'?drawGodnat():drawLibrary();"),
 ("    case 'serie':go('serie');break;\n", "    case 'serie':go('serie');break;\n    case 'serier':go('serier');break;\n    case 'show':if(id&&shows.some(s=>s.id===id))curShow=id;go('show');break;\n    case 'godnat':go('godnat');break;\n"),
 ("</style>", ".show-list{display:grid;gap:18px;margin-bottom:24px}.show-card{cursor:pointer}.alma-hero{cursor:pointer}.season-head{margin:26px 0 12px}.stald{margin:22px 0 6px;padding:16px 20px;border-radius:18px;background:rgba(255,255,255,.07)}.stald h2{margin:0 0 4px;font-size:20px}.stald p{margin:0}.stald-sum{margin-top:6px!important;opacity:.8;font-size:14px}.stald-stars{display:flex;gap:6px 14px;flex-wrap:wrap;margin-top:10px}.stald-star{font-size:15px;white-space:nowrap}.stald-n{font-weight:700;font-size:20px;color:#ffd36b}.stald-tom{opacity:.45}.stald-rang{margin-top:4px!important}.fund-kort{margin:0 0 12px;padding:12px 16px;border-radius:14px;background:rgba(255,211,107,.14);border:1px solid rgba(255,211,107,.35);font-size:16px}.fund-kort b{color:#ffd36b}.fund-kort span{display:block;font-size:13px;opacity:.75;margin-top:2px}\n@media(max-width:720px){nav{gap:18px}}@media(max-width:370px){nav{gap:13px}nav button{font-size:13px}}\n</style>"),
 ("const julBanner = ", "const shows = " + json.dumps(shows, ensure_ascii=False) + ";\nconst almaBooks = shows.flatMap(s=>s.books);\nconst julBanner = "),
 ("||julBooks.find(b=>b.id===id);", "||julBooks.find(b=>b.id===id)||almaBooks.find(b=>b.id===id);"),
 ("function drawHome(){", ALMA_JS + "function drawHome(){"),
 ("  current=getBook(id);\n", "  current=getBook(id);serieVariant(current);\n"),
 ("const h=record(),n=node(), b=current;", "const h=record(),n=node(), b=current;serieMark(b,n);"),
 ("main.innerHTML=julRow()+hero(books[featured])", "main.innerHTML=julRow()+showRows()+hero(books[featured])"),
 ("  const others=books.filter(b=>b.id!==current.id&&!b.series);",
  "  if(current.ep){const nx=nextEp(current);return nx?{id:nx.id,title:nx.title,series:false,ep:nx.ep}:null;}\n  const others=books.filter(b=>b.id!==current.id&&!b.series);"),
 ("${t.series?'Næste låge':'Næste historie'}", "${t.series?'Næste låge':t.ep?'Næste afsnit':'Næste historie'}"),
 ("(autoPending&&autoTarget?autoCard(autoTarget):'')+`<div class=\"end-badge\">", "(autoPending&&autoTarget?autoCard(autoTarget):'')+(current.ep?almaEnd():'')+`<div class=\"end-badge\">"),
 ("function sayGoodnight() {\n  music.unlock();\n", "function sayGoodnight() {\n  music.unlock();\n  if (current?.ep) { music.shot(current.show + '_outro', 0.8); return; } // miniserien: egen glad outro, ingen godnat-hilsen\n"),
 ("function introKey() {\n", "function introKey() {\n  if (current?.ep) return current.show + '_intro'; // miniserien: kort, glad kendingsmelodi (ikke godnat-introen)\n"),
 (":over?'Slut. Godnat':", ":over?(current.ep?'Slut':'Slut. Godnat'):"),
 ("artist:current.series?'Nollers hemmelige julepost · Låge '+current.day:", "artist:current.series?'Nollers hemmelige julepost · Låge '+current.day:current.ep?showOf(current).title+' · Afsnit '+current.ep:"),
]
for a_, b_ in alma_reps:
    assert html.count(a_) == 1, ('alma', a_[:80], html.count(a_))
    html = html.replace(a_, b_)
assert html.count('[...julBooks,...books]') == 2
html = html.replace('[...julBooks,...books]', '[...julBooks,...almaBooks,...books]')
OUT.write_text(html, encoding='utf-8')
print('skrev', OUT, len(html) // 1024 // 1024, 'MB', len(books), 'historier')
