"""Lyt hver indtalt bid igennem mod manus med Gemini (mangler/ekstra/engelsk/kvalitet).
Brug: GEMINI_API_KEY=dummy python3 tjek_lyd.py <wavmappe> [rapport.json]
Finder alle *.wav med en tilhørende *.txt (manus for bidden) og skriver en rapport."""
import base64, hashlib, json, os, re, subprocess, sys, tempfile, time
from pathlib import Path
import requests

URL = 'https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent'
KEY = os.environ.get('GEMINI_API_KEY', 'dummy')
ROOT = Path(sys.argv[1]); REPORT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / 'tjek.json'
PROMPT = ('Du hører en dansk oplæsning for børn. Sammenlign lyden med manuskriptet nedenfor, ord for ord. '
          'Tags som <short pause> er pauser og skal ikke siges. Svar KUN med JSON: '
          '{"mangler": [sætninger/replikker fra manus, der ikke bliver sagt], '
          '"ekstra": [ord der siges, men ikke står i manus], '
          '"engelsk": [ord der udtales engelsk eller forkert], '
          '"kvalitet": tal 1-10 for dansk udtale, tydelighed og indlevelse, '
          '"note": kort bemærkning}. Små forskelle i tegnsætning tæller ikke.\n\nMANUSKRIPT:\n')

def mp3(wav):
    f = tempfile.NamedTemporaryFile(suffix='.mp3', delete=False).name
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(wav), '-ac', '1', '-b:a', '48k', f], check=True)
    data = Path(f).read_bytes(); os.unlink(f); return data

def check(wav, text):
    body = {'contents': [{'parts': [
        {'inline_data': {'mime_type': 'audio/mpeg', 'data': base64.b64encode(mp3(wav)).decode()}},
        {'text': PROMPT + text}]}],
        'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0}}
    for _ in range(20):
        r = requests.post(URL, json=body, headers={'x-goog-api-key': KEY}, timeout=300)
        if r.status_code in (429, 500, 503):
            time.sleep(30); continue
        r.raise_for_status()
        t = r.json()['candidates'][0]['content']['parts'][0]['text']
        return json.loads(re.sub(r'^```(json)?|```$', '', t.strip()))
    raise SystemExit(f'opgav {wav}')

rep = json.loads(REPORT.read_text()) if REPORT.exists() else {}
for wav in sorted(ROOT.rglob('*.wav')):
    txt = wav.with_suffix('.txt')
    if not txt.exists(): continue
    key = str(wav.relative_to(ROOT)); text = txt.read_text(encoding='utf-8')
    sha = hashlib.sha1(wav.read_bytes()).hexdigest()  # ny lyd med samme tekst skal også tjekkes igen
    if key in rep and rep[key].get('_tekst') == text and rep[key].get('_sha') == sha: continue
    res = check(wav, text); res['_tekst'] = text; res['_sha'] = sha; rep[key] = res
    REPORT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    flag = '!!' if res.get('mangler') or res.get('engelsk') or res.get('kvalitet', 10) < 8 else 'ok'
    print(f"{flag} {key}: kvalitet {res.get('kvalitet')} mangler {len(res.get('mangler') or [])} "
          f"engelsk {res.get('engelsk') or '-'} | {res.get('note', '')[:120]}", flush=True)
