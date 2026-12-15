"""Julet intro og outro til julekalenderen med Googles Lyria 3. Brug: gen_jul_music.py <ud-mappe>"""
import json, sys, base64, urllib.request, urllib.error
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
URL = 'https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent'
STYLE = ("Instrumental Christmas music for a cozy Danish children's advent calendar story at bedtime. Warm, magical, "
         "snowy and safe, like the opening of a classic animated Christmas special. Sleigh bells, music box, celesta, "
         "glockenspiel, pizzicato strings and warm soft strings, a hint of a nisse's mischief. No vocals, no drums, no choir.")
PIECES = {
    'jul_intro': ('lyria-3-clip-preview', STYLE + " About 20 seconds. A short, sparkling opening theme: starts with gentle "
                  "sleigh bells and a twinkling music box, blooms into a playful, memorable little melody on celesta and "
                  "pizzicato strings, and ends softly on a warm held chord, as if a little door is opening."),
    'jul_outro': ('lyria-3-clip-preview', STYLE + " About 25 seconds. A calm goodnight version of the same Christmas theme, "
                  "slow and soft, music box and celesta over quiet strings, distant sleigh bells, fading out completely."),
}
for name, (model, prompt) in PIECES.items():
    if list(OUT.glob(f'{name}_raw.*')): continue
    req = urllib.request.Request(URL.format(model), data=json.dumps({'contents': [{'parts': [{'text': prompt}]}]}).encode(),
                                 headers={'Content-Type': 'application/json', 'x-goog-api-key': 'dummy'})
    try:
        d = json.load(urllib.request.urlopen(req, timeout=600))
    except urllib.error.HTTPError as e:
        sys.exit(f'FEJL {name}: {e.code} {e.read().decode()[:300]}')
    part = next(p for p in d['candidates'][0]['content']['parts'] if 'inlineData' in p)
    ext = part['inlineData']['mimeType'].split('/')[-1].replace('mpeg', 'mp3')
    (OUT / f'{name}_raw.{ext}').write_bytes(base64.b64decode(part['inlineData']['data']))
    print('ok', name, part['inlineData']['mimeType'], flush=True)
