"""Små sangnumre (30-40 sek.) midt i udvalgte afsnit af julekalenderen, med Lyria 3 Pro.
Brug: gen_jul_sange.py <ud-mappe> [navn ...]"""
import json, sys, base64, urllib.request, urllib.error, concurrent.futures as cf
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
URL = 'https://generativelanguage.googleapis.com/v1beta/models/lyria-3-pro-preview:generateContent'
BASE = ("A short song, about 35 seconds, for a cozy Danish Christmas advent-calendar story for children. "
        "THE VOCALS ARE THE STAR: clear, warm, expressive, full-bodied singing, close-miked and mixed loud and up front, "
        "with rich harmonies and a little natural hall reverb. Every Danish word must be clearly understandable "
        "(Danish pronunciation, not Norwegian or Swedish). Instruments stay softer underneath the voices. "
        "Professional film-musical production, polished, warm and high fidelity. "
        "Very short instrumental intro of at most 4 seconds, then the singing starts. Total length about 35 seconds. "
        "Clear start and a proper, satisfying final chord that rings out naturally at the end, never cut off. "
        "Sing these lyrics exactly once, word for word, without changing any words:\n")
SANGE = {
 'jul02_sang': ("Gentle, heartwarming Christmas lullaby waltz in 3/4, slow, music box, harp and soft strings, "
                "emotional and tender, like the moment the first candle is lit. Voices: a sweet, clear solo girl's voice sings the first two lines, then a warm children's choir joins in soft harmony on the last two lines, with a gentle choir 'ooh' on the final chord. ",
   "Ding, siger klokken, nu er det tændt,\ndet første lys, og ønsket er sendt.\n"
   "En morfar, en dreng, et bord med plads til to,\nog sneen falder stille, og alting falder til ro."),
 'jul03_sang': ("Playful, bouncy and funny Christmas march, pizzicato strings, woodwinds, sleigh bells and a little "
                "tuba, cheeky and joyful, about a brave little dog detective. Voices: a big, happy, energetic children's choir singing with a lot of character and smiles, crisp and together; a few kids shout the word 'nej!' playfully, and everyone sings the last line loud and proud. ",
   "Pippi har en nissehue, rød med kvast på top,\nnæsen finder ønsker, og hun siger aldrig stop.\n"
   "Snuse hist og snuse her, og forbi en pølse – nej!\nPippi, Pippi, sporhund, hun finder altid vej!"),
 'jul06_sang': ("Funny, bouncy, catchy children's sing-along in a cheerful 2/4 polka feel, sleigh bells, accordion-like "
                "woodwinds, pizzicato strings and a little glockenspiel, with two tiny squeaky 'uiiik' sounds as a joke. Voices: a warm, goofy, happy adult male lead (a silly dad) sings together with a bright children's choir; the choir answers with high, squeaky 'uiiik' voices, and the final line is a big, joyful group shout-sing. ",
   "Knud, han gnasker gulerod, han gnasker hele dagen,\nMartin elsker agurk og har en lille, rund mave.\n"
   "Uiiik, siger Knud, og uiiik, siger Martin,\nKnud og Martin, Knud og Martin – det glemmer far aldrig!"),
 'jul08_sang': ("Cheeky, vain and glamorous jazzy swing number in the style of a classic animated-film villain song, but cute "
                "and funny, not scary: a sassy female solo singer (a show-off magpie), finger snaps, walking upright bass, "
                "brushed drums, muted trumpet, celesta and sleigh bells, ending with a big showy final chord. Voices: one big, brassy, theatrical female diva voice, full of attitude and fun, with smooth backing singers adding 'ooh' and 'skra' echoes. ",
   "Alt, der skinner, det er mit,\nsølvpapir og glimmerglit,\njulekugler, knapper, guld,\nmin fine rede, den er fuld!\n"
   "Skra, skra, skra – jeg er Glimmer, ja,\nden fineste skade herfra til Afrika!"),
 'jul14_sang': ("Tender, old-fashioned Danish Christmas lullaby (a 'nissevise' from the 1960s) in a slow, rocking 3/4, sung "
                "by a single warm, gentle and slightly fragile female voice, like a grandmother remembering a song from her "
                "childhood. Music box, soft celesta, a little harp and warm, quiet strings. Intimate, nostalgic and very moving. Voices: the warm female voice is clear, rich and present, close to the microphone; on the last two lines two soft, sweet young girls' voices quietly join her in harmony. ",
   "Lille nisse under trappen,\nmed din hue, grå og lappet,\nnår det sner, og alle sover,\nbliver jeg her, det har jeg lovet.\n"
   "Du er mit smørøje, du,\njeg glemmer dig aldrig, aldrig nu."),
}
want = sys.argv[2:] or list(SANGE)  # ekstra optagelser: navn_b, navn_c …
def make(name):
    if list(OUT.glob(f'{name}.*')): return f'findes {name}'
    base = name[:-2] if name[-2] == '_' and name[-1] in 'bcdef' else name
    style, lyr = SANGE[base]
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
