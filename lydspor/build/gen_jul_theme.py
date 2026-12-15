"""Kendingsmelodi til julekalenderen med Lyria 3 Pro – tre bud. Brug: gen_jul_theme.py <ud-mappe> [navn ...]"""
import json, sys, base64, urllib.request, urllib.error, concurrent.futures as cf
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
URL = 'https://generativelanguage.googleapis.com/v1beta/models/lyria-3-pro-preview:generateContent'
COMMON = ("Main title theme for a cozy, magical Christmas advent-calendar series for children, about a little secret "
          "Christmas elf who runs a tiny post office under the stairs. Professional film-score production, rich, warm, "
          "polished studio mix, high fidelity. Memorable, hummable main melody that sounds like a classic. "
          "About 30 seconds long, with a clear beginning and a proper ending on a final, satisfying chord with a little "
          "sleigh-bell shimmer. ")
PIECES = {
 'tema_orkester': COMMON + "Full orchestral Christmas film score: sleigh bells, celesta and glockenspiel sparkle, "
   "pizzicato strings for the playful elf, lush sweeping strings, warm French horns, a little harp glissando. "
   "Playful and mischievous at first, then big, heartwarming and magical. Instrumental, no vocals.",
 'tema_kor': COMMON + "Orchestral Christmas theme song with a bright children's choir singing in Danish, clear and joyful. "
   "Sleigh bells, celesta, glockenspiel, strings and warm horns. Lyrics (Danish):\n"
   "Under trappen, bag den røde dør,\nbor der en nisse, som ingen har set før.\n"
   "Nollers hemmelige julepost,\nding, ding, ding – et ønske kommer frem!",
 'tema_hygge': COMMON + "Cozy swinging Christmas jingle in the style of classic 1950s-60s holiday records: celesta and "
   "glockenspiel lead melody, warm upright bass, soft brushed drums, sleigh bells, gentle muted trumpet and warm strings, "
   "a cheeky, playful elf feeling, like snow falling outside a warm window. Instrumental, no vocals.",
}
want = sys.argv[2:] or list(PIECES)
def make(name):
    if list(OUT.glob(f'{name}.*')): return f'findes {name}'
    req = urllib.request.Request(URL, data=json.dumps({'contents': [{'parts': [{'text': PIECES[name]}]}]}).encode(),
                                 headers={'Content-Type': 'application/json', 'x-goog-api-key': 'dummy'})
    try:
        d = json.load(urllib.request.urlopen(req, timeout=900))
    except urllib.error.HTTPError as e:
        return f'FEJL {name}: {e.code} {e.read().decode()[:300]}'
    part = next(p for p in d['candidates'][0]['content']['parts'] if 'inlineData' in p)
    ext = part['inlineData']['mimeType'].split('/')[-1].replace('mpeg', 'mp3')
    (OUT / f'{name}.{ext}').write_bytes(base64.b64decode(part['inlineData']['data']))
    return f'ok {name} {part["inlineData"]["mimeType"]}'
with cf.ThreadPoolExecutor(3) as ex:
    for r in ex.map(make, want): print(r, flush=True)
