"""Kendingsmelodi til miniserien Alma og Skovens Hjælpeklokke med Lyria 3 Pro – tre bud (glad dagmusik, ikke godnat).
Brug: gen_alma_theme.py <ud-mappe> [navn ...]"""
import json, sys, base64, urllib.request, urllib.error, concurrent.futures as cf
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
URL = 'https://generativelanguage.googleapis.com/v1beta/models/lyria-3-pro-preview:generateContent'
COMMON = ("Main title theme for a bright, playful Danish children's audio adventure series about a brave six-year-old girl "
          "who finds a magic brass bell in her grandmother's garden shed and helps the little animals of a sunny summer beech forest, "
          "together with a tiny mouse. Daytime, sunny, curious and joyful, NOT a lullaby, NOT sleepy. "
          "Professional film-score production, warm, polished studio mix, high fidelity. Memorable, hummable main melody. "
          "About 30 seconds long, with a clear beginning and a proper ending on a final, satisfying chord, "
          "and a small bright bell 'pling-plong' (two notes) as the signature motif at the start and the end. ")
PIECES = {
 'alma_tema_skov': COMMON + "Light orchestral adventure: playful flute and piccolo lead melody like birdsong, bouncy pizzicato strings, "
   "a little glockenspiel and celesta sparkle, warm clarinet, light hand percussion, a gentle major-key gallop. "
   "Like running through a sunlit forest. Instrumental, no vocals.",
 'alma_tema_folk': COMMON + "Nordic folk-inspired: acoustic guitar, plucked mandolin, fiddle melody, recorder, "
   "glockenspiel accents and soft hand claps, cheerful and warm, a little bouncy dance feel. Instrumental, no vocals.",
 'alma_tema_hygge': COMMON + "Whimsical storybook theme: marimba and ukulele, playful bassoon for a cheeky mouse, "
   "flute birdsong, light strings and celesta, a curious tiptoe feel that blooms into a bright, happy chorus. Instrumental, no vocals.",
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
