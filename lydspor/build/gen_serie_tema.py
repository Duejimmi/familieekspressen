"""Kendingsmelodier til miniserierne med Lyria 3 Pro (ca. 30 sek., glad/spændende dagmusik, ikke godnat).
Brug: gen_serie_tema.py <ud-mappe> [navn ...]   – navnene står i PIECES herunder."""
import json, sys, base64, urllib.request, urllib.error, concurrent.futures as cf
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
URL = 'https://generativelanguage.googleapis.com/v1beta/models/lyria-3-pro-preview:generateContent'
COMMON = ("Main title theme for a Danish children's audio adventure series for ages 6-8. NOT a lullaby, NOT sleepy. "
          "Professional film-score production, polished studio mix, high fidelity. Memorable, hummable main melody. "
          "About 30 seconds long, with a clear beginning and a proper ending on a final, satisfying chord. Instrumental, no vocals. ")
PIECES = {
 'oe_tema': COMMON + "Series: three kids stranded on a small Nordic island after a storm, with an old lighthouse. "
   "Sweeping, brave sea-adventure: rolling 6/8 rhythm like waves, bold French horns and strings, a whistled or tin-whistle sea-shanty melody, "
   "frame drum and a distant seagull-like violin glissando, bright and hopeful, a sense of wide open sea and sunshine.",
 'agent_tema': COMMON + "Series: a secret spy school for kids hidden under an old candy shop. "
   "Cheeky retro spy theme: walking upright bass, muted trumpet, snappy brushed drums, pizzicato strings, a sly baritone guitar riff "
   "and a tick-tock woodblock, playful and mysterious, with a little 'ta-daa' sting at the end. Fun, never scary.",
 'aeble_tema': COMMON + "Series: a cosy, sunny horse series on a small Danish apple farm with a little stud farm, a girl of nine and her newborn foal. "
   "Warm, joyful Nordic folk theme: lively fiddle melody, fingerpicked acoustic guitar, a little accordion, light hand-claps "
   "and a gentle trotting-hooves rhythm on woodblocks, bright spring morning feeling, apple blossoms and sunshine, heart-warming and cheerful.",
 'aeble_tema_b': COMMON + "Series: a cosy, sunny horse series on a small Danish apple farm, a girl and her foal. "
   "Heart-warming pastoral folk theme in a gentle canter rhythm (3/4 or 6/8): sweet violin and flute melody, acoustic guitar and harp, "
   "soft brushed percussion like hoofbeats in the grass, warm strings swelling in the middle, sunny, happy and tender, like a summer day in the meadow.",
 'doer_tema': COMMON + "Series: a magical thirteenth door in an old apartment stairwell that appears when the tower clock strikes nine. "
   "Enchanting, slightly mysterious fairytale theme: celesta and music-box melody over warm strings and harp, a soft ticking clock rhythm, "
   "a deep single bell chime at the start and the end, wondering and magical, cosy-mysterious, never frightening.",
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
