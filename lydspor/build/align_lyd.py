"""Find præcist, hvor tekstafsnittet efter hver <lyd> begynder i oplæsningen, og bekræft det.

Whisper (lokalt, faster-whisper 'small') genkender ordene omkring det skønnede skift med ordtider.
De genkendte ord sammenlignes med manuskriptet: slutningen af afsnittet før og begyndelsen af
afsnittet efter skal begge kunne genkendes. Klippet lægges i den stille pause mellem de to.
Effekter, der ikke kan bekræftes, får ingen tid, og build.py lægger dem så ikke ind (aldrig gæt).

Skriver julekalender/lyd-tider.json:
  {ep: {"<sha1 af wav>|<ankertekst>": {"cut": s, "speech": s, "foer": "...", "efter": "...", "ok": true}}}
Nøglen indeholder lydfilens fingeraftryk, så en ny indtaling automatisk kræver ny kørsel.

Brug: python3 align_lyd.py JULWAV JULDIR [jul01 jul02 ...]
"""
import sys, os, json, re, subprocess, hashlib, difflib
from pathlib import Path
import numpy as np

JULWAV, JULDIR = Path(sys.argv[1]), Path(sys.argv[2])
ONLY = set(sys.argv[3:])
OUT = JULDIR / 'lyd-tider.json'
SR = 16000


def paragraphs(txt):
    return [p.strip() for p in re.split(r'\n\s*\n', txt) if p.strip()]


def norm(s):
    s = s.lower().replace('-', ' ')
    return [w for w in re.sub(r"[^\wæøå ]", ' ', s).split() if w]


def load(f, a=0.0, d=None):
    cmd = ['ffmpeg', '-loglevel', 'error', '-ss', f'{a:.3f}'] + (['-t', f'{d:.3f}'] if d else []) + \
          ['-i', str(f), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-']
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32)


def silences(f, db=-38, d=0.12):
    err = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(f), '-af', f'silencedetect=noise={db}dB:d={d}',
                          '-f', 'null', '-'], capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', err)]
    en = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', err)]
    return list(zip(st, en))


def duration(f):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(f)]))


_model = None


def words_in(f, a, d, prompt, vad=False, beam=1):
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel('small', device='cpu', compute_type='int8',
                              download_root=str(Path(__file__).resolve().parent / 'tmp' / 'whisper'))
    segs, _ = _model.transcribe(load(f, a, d), language='da', beam_size=beam, word_timestamps=True,
                                condition_on_previous_text=False, initial_prompt=prompt, vad_filter=vad)
    out = []
    for s in segs:
        for w in s.words or []:
            for x in norm(w.word):
                out.append((x, a + w.start, a + w.end))
    return out


def lyd_list(ep):
    man = JULDIR / 'afsnit' / f'{ep}.txt'
    raw = man.read_text(encoding='utf-8')
    # låge med valg: delenes overskrifter, valg og <videre> læses ikke op (se gen_jul.py)
    raw = re.sub(r'^=== \w+ ===[ \t]*$', '', raw, flags=re.M)
    raw = re.sub(r'^<valg>[ \t]*\n.*?\n</valg>[ \t]*$', '', raw, flags=re.S | re.M)
    raw = re.sub(r'^<videre \w+>[ \t]*$', '', raw, flags=re.M)
    lyde, pend = [], []
    for p in (x.strip() for x in re.split(r'\n\s*\n', raw)):
        if not p: continue
        m = re.fullmatch(r'<lyd ([\w-]+)>', p)
        if m: pend.append(m.group(1)); continue
        if re.fullmatch(r'<billede [\w-]+>', p) or p == '<short pause>' or p.startswith('<sang'): continue
        if pend: lyde.append((p, pend)); pend = []
    return lyde


def transcript(w, sha, paras):
    """Hele bidden genkendes én gang (gemmes), med tid på hvert ord."""
    cache = Path(__file__).resolve().parent / 'tmp' / 'whisper_cache'; cache.mkdir(parents=True, exist_ok=True)
    f = cache / f'{sha}.json'
    if f.exists(): return json.loads(f.read_text())
    prompt = ' '.join(' '.join(p for p in paras if p != '<short pause>').split()[:60])
    got = words_in(w, 0.0, None, prompt)
    f.write_text(json.dumps(got)); return got


def align(w, sha, paras, j):
    """paras[j] er ankeret (ikke første afsnit i bidden). Returnér dict med tider eller en afvisning."""
    got = transcript(w, sha, paras)
    exp, B = [], None
    for i, p in enumerate(paras):
        if p == '<short pause>': continue
        if i == j: B = len(exp)
        exp += norm(p)
    r, pairs = match(w, got, exp, B)
    if r['ok']: return r
    # anden runde: Whisper sprang noget over. Lyt igen kun til stykket mellem sikre ord længere væk.
    lo = [gi for ei, gi in pairs if ei < B - 6]; hi = [gi for ei, gi in pairs if ei >= B + 6]
    a = max(0.0, got[lo[-1]][1] - 1.0) if lo else 0.0
    b = got[hi[0]][2] + 1.0 if hi else duration(w)
    local = ' '.join(exp[max(0, B - 30):B + 30])
    if b - a <= 75:
        r2, _ = match(w, words_in(w, a, b - a, local), exp, B)
        if r2['ok']: r2['runde'] = 2; return r2
    # tredje runde: teksten som prompt kan få Whisper til at digte (især i starten af en bid).
    # Lyt igen uden prompt, med VAD, til et vindue omkring det forventede sted (efter antal ord).
    # Her må ét ord mere efter skiftet være hørt forkert, men kun hvis pausen er lang og den eneste.
    D = duration(w); t = D * B / max(1, len(exp))
    a3, b3 = max(0.0, t - 35), min(D, t + 35)
    r3, _ = match(w, words_in(w, a3, b3 - a3, None, vad=True, beam=5), exp, B, slack=2)
    if r3['ok']: r3['runde'] = 3; return r3
    return r


def match(w, got, exp, B, slack=1):
    """Skiftet godkendes kun, hvis de sidste ord før og de første ord efter genkendes
    (højst ét ukendt ord på hver side), og der er én tydelig, lang pause imellem.
    slack=2 (kun tredje runde): to ukendte ord efter skiftet, hvis ordet lige før er genkendt,
    pausen er mindst 0,8 s og er den eneste pause over 0,3 s mellem de to ord."""
    sm = difflib.SequenceMatcher(None, exp, [x[0] for x in got], autojunk=False)
    pairs = [(bi + k, bj + k) for bi, bj, n in sm.get_matching_blocks() for k in range(n)]
    before = [(ei, gi) for ei, gi in pairs if B - 6 <= ei < B]
    after = [(ei, gi) for ei, gi in pairs if B <= ei < B + 6]
    need_b, need_a = min(3, B), min(3, len(exp) - B)
    if len(before) < need_b or len(after) < need_a or not before or not after or before[-1][1] >= after[0][1]:
        return {'ok': False, 'grund': f'ord genkendes ikke ({len(before)} før, {len(after)} efter)'}, pairs
    (ib, gi_prev), (ia, gi_next) = before[-1], after[0]
    if ib < B - 2 or ia > B + slack or (ia > B + 1 and ib != B - 1):
        return {'ok': False, 'grund': f'ordene lige ved skiftet genkendes ikke (før {ib - B}, efter {ia - B})'}, pairs
    w0, w1 = got[gi_prev], got[gi_next]
    for db in (-38, -32):
        sil = sorted([(s, e) for s, e in silences(w, db) if s >= w0[1] - 0.25 and s < w1[1] + 0.1 and e <= w1[2] and e > s],
                     key=lambda x: x[0] - x[1])
        if sil: break
    foer = ' '.join(x[0] for x in got[max(0, gi_prev - 5):gi_prev + 1])
    if not sil:
        return {'ok': False, 'grund': 'ingen målt pause mellem ordene', 'foer': foer}, pairs
    s, e = sil[0]; L = e - s
    if L < (0.3 if (ib == B - 1 and ia == B) else 0.4) or (len(sil) > 1 and L < 1.5 * (sil[1][1] - sil[1][0])):
        return {'ok': False, 'grund': f'pausen er ikke tydelig ({L:.2f} s)', 'foer': foer}, pairs
    if ia > B + 1 and (L < 0.8 or any(y - x >= 0.3 for x, y in sil[1:])):
        return {'ok': False, 'grund': f'to ukendte ord efter skiftet og pausen er ikke entydig ({L:.2f} s)', 'foer': foer}, pairs
    cut = max(s, e - min(0.15, L / 2))
    return {'ok': True, 'cut': round(cut, 3), 'speech': round(e, 3), 'pause': round(L, 2), 'db': db,
            'foer': foer, 'efter': ' '.join(x[0] for x in got[gi_next:gi_next + 6]),
            'forventet_foer': ' '.join(exp[max(0, B - 6):B]), 'forventet_efter': ' '.join(exp[B:B + 6])}, pairs


def main():
    res = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}
    bad = 0
    for epdir in sorted(JULWAV.glob('jul*')):
        ep = epdir.name
        if ONLY and ep not in ONLY or not (epdir / 'plan.json').exists(): continue
        lyde = lyd_list(ep); li = 0; keep = {}
        plan = json.loads((epdir / 'plan.json').read_text(encoding='utf-8'))
        if isinstance(plan, dict): plan = [x for nd in plan['nodes'].values() for x in nd['plan']]  # dele i manus-rækkefølge
        for item in plan:
            if 'wav' not in item: continue
            w = epdir / item['wav']; paras = paragraphs(w.with_suffix('.txt').read_text(encoding='utf-8'))
            sha = hashlib.sha1(w.read_bytes()).hexdigest()[:16]; L = None
            for j, p in enumerate(paras):
                k = next((k for k in range(li, len(lyde)) if lyde[k][0] == p), None)
                if k is None: continue
                li = k + 1; key = f'{sha}|{p[:60]}'
                if all(x == '<short pause>' for x in paras[:j]):
                    keep[key] = {'ok': True, 'cut': 0.0, 'speech': 0.0, 'hvordan': 'starten af bidden'}; continue
                if not os.environ.get('FORNY') and key in res.get(ep, {}) and res[ep][key].get('ok'):
                    keep[key] = res[ep][key]; continue
                r = align(w, sha, paras, j); keep[key] = r
                print(ep, item['wav'], 'OK' if r['ok'] else 'AFVIST', json.dumps(r, ensure_ascii=False), flush=True)
                bad += not r['ok']
        res[ep] = keep
        OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    print('afvist:', bad)


if __name__ == '__main__':
    main()
