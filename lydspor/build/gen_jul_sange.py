"""Små sangnumre (30-40 sek.) midt i udvalgte afsnit af julekalenderen, med Lyria 3 Pro.
Brug: gen_jul_sange.py <ud-mappe> [navn ...]"""
import json, sys, base64, urllib.request, urllib.error, concurrent.futures as cf
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
URL = 'https://generativelanguage.googleapis.com/v1beta/models/lyria-3-pro-preview:generateContent'
BASE = ("A short song, about 35 seconds, for a cozy Danish Christmas advent-calendar story for children. Bright, warm "
        "children's choir singing clearly in Danish (Danish pronunciation, not Norwegian or Swedish). Professional "
        "film-musical production, polished, warm and high fidelity, with sleigh bells, celesta and glockenspiel. "
        "Very short instrumental intro of at most 4 seconds, then the choir starts singing. Total length about 35 seconds. "
        "Clear start and a proper, satisfying final chord at the end. Sing these lyrics exactly once, word for word, without changing any words:\n")
SANGE = {
 'jul02_sang_b': None, 'jul02_sang_c': None,
 'jul02_sang': ("Gentle, heartwarming Christmas lullaby waltz in 3/4, slow, music box, harp and soft strings, "
                "emotional and tender, like the moment the first candle is lit. ",
   "Ding, siger klokken, nu er det tændt,\ndet første lys, og ønsket er sendt.\n"
   "En morfar, en dreng, et bord med plads til to,\nog sneen falder stille, og alting falder til ro."),
 'jul03_sang': ("Playful, bouncy and funny Christmas march, pizzicato strings, woodwinds, sleigh bells and a little "
                "tuba, cheeky and joyful, about a brave little dog detective. ",
   "Pippi har en nissehue, rød med kvast på top,\nnæsen finder ønsker, og hun siger aldrig stop.\n"
   "Snuse hist og snuse her, og forbi en pølse – nej!\nPippi, Pippi, sporhund, hun finder altid vej!"),
}
SANGE['jul02_sang_b'] = SANGE['jul02_sang_c'] = SANGE['jul02_sang']
want = sys.argv[2:] or [k for k in SANGE if not k.endswith(('_b', '_c'))]
def make(name):
    if list(OUT.glob(f'{name}.*')): return f'findes {name}'
    style, lyr = SANGE[name]
    req = urllib.request.Request(URL, data=json.dumps({'contents': [{'parts': [{'text': BASE + lyr + '\n\nStyle: ' + style}]}]}).encode(),
                                 headers={'Content-Type': 'application/json', 'x-goog-api-key': 'dummy'})
    try:
        d = json.load(urllib.request.urlopen(req, timeout=900))
    except urllib.error.HTTPError as e:
        return f'FEJL {name}: {e.code} {e.read().decode()[:300]}'
    part = next(p for p in d['candidates'][0]['content']['parts'] if 'inlineData' in p)
    ext = part['inlineData']['mimeType'].split('/')[-1].replace('mpeg', 'mp3')
    (OUT / f'{name}.{ext}').write_bytes(base64.b64decode(part['inlineData']['data']))
    return f'ok {name}'
with cf.ThreadPoolExecutor(4) as ex:
    for r in ex.map(make, want): print(r, flush=True)
