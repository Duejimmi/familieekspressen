"""Find præcist, hvor spørgsmålet begynder i start/A/B, med Gemini + pauser. Skriver cuts.json."""
import json, base64, urllib.request, subprocess, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
SRC, WAV = Path(sys.argv[1]), Path(sys.argv[2])
URL = 'https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent'
sys.path.insert(0, str(HERE))
def dur(f): return float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(f)]))
def silences(f, db=-38, d=0.25):
    e = subprocess.run(['ffmpeg','-hide_banner','-i',str(f),'-af',f'silencedetect=noise={db}dB:d={d}','-f','null','-'],capture_output=True,text=True).stderr
    return list(zip([float(x) for x in re.findall(r'silence_start: ([\d.]+)', e)], [float(x) for x in re.findall(r'silence_end: ([\d.]+)', e)]))
def ask(mp3, first):
    body = {'contents':[{'parts':[{'inlineData':{'mimeType':'audio/mpeg','data':base64.b64encode(mp3).decode()}},
      {'text': f'Lyden er dansk oplæsning. Hvor mange sekunder inde i lyden begynder sætningen "{first}"? '
               'Svar kun med JSON: {"start": <sekunder som decimaltal>, "foer": "<de sidste 6 ord lige før sætningen>"}'}]}],
      'generationConfig':{'responseMimeType':'application/json'}}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={'Content-Type':'application/json','x-goog-api-key':'dummy'})
    d = json.load(urllib.request.urlopen(req, timeout=120))
    return json.loads(d['candidates'][0]['content']['parts'][0]['text'])
cuts = {}
for d in sorted(p for p in SRC.iterdir() if p.is_dir() and p.name[:2].isdigit()):
    for seg in ['start','A','B']:
        txt = (d/f'{d.name}_{seg}.txt').read_text(encoding='utf-8')
        q = [p.strip() for p in re.split(r'\n\s*\n', txt) if p.strip()][-1]
        first = re.findall(r'[^?.!]+[?.!]', q)[0].strip()
        wav = WAV/d.name/f'{seg}.wav'; T = dur(wav); off = max(0, T-40)
        clip = subprocess.run(['ffmpeg','-loglevel','error','-ss',f'{off}','-i',str(wav),'-ac','1','-b:a','64k','-f','mp3','-'],capture_output=True).stdout
        r = ask(clip, first); est = off + float(r['start'])
        sil = [(s,e) for s,e in silences(wav) if e-s > 0.3 and abs(e-est) < 3]
        cut = (max(sil, key=lambda x: -abs(x[1]-est))) if sil else None
        cut = round((cut[0]+cut[1])/2, 3) if cut else round(est-0.15, 3)
        cuts[f'{d.name}/{seg}'] = cut
        print(d.name, seg, 'gæt', round(est,2), 'klip', cut, '| før:', r.get('foer'), flush=True)
json.dump(cuts, open(HERE/'cuts.json','w'), indent=1)
