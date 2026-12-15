"""Sætter <billede navn>-markører i manuskripterne ud fra julekalender/scener.json og skriver billedpakken til ChatGPT.
Kør igen efter ændringer: gamle markører fjernes først, så scriptet kan køres flere gange.
Brug: python3 make_scener.py  (stier findes relativt til dette script)"""
import json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
JUL = HERE.parent / 'julekalender'
S = json.loads((JUL / 'scener.json').read_text(encoding='utf-8'))
STRIP = re.compile(r'\n\n<(?:billede|lyd) [\w-]+>[ \t]*(?=\n)')  # samme mønster som gen_jul.py

def place(text, rows, sounds=()):
    text = STRIP.sub('', text)
    paras = text.split('\n\n')
    marks = {}
    for kind, items in (('billede', [(a, n) for a, n, _ in rows]), ('lyd', sounds)):
        for anchor, name in items:
            hit = [i for i, p in enumerate(paras) if p.startswith(anchor)]
            if len(hit) != 1: sys.exit(f'anker ikke entydigt ({len(hit)}): {anchor!r}')
            marks.setdefault(hit[0], []).append(f'<{kind} {name}>')
    out = []
    for i, p in enumerate(paras):
        out += sorted(marks.get(i, []), key=lambda m: m.startswith('<billede'))  # lyd før billede
        out.append(p)
    new = '\n\n'.join(out)
    assert STRIP.sub('', new) == text, 'markørerne kan ikke fjernes præcist'
    return new

for ep in sorted(set(S['afsnit']) | set(S.get('lyde', {}))):
    rows, snd = S['afsnit'].get(ep, []), S.get('lyde', {}).get(ep, [])
    for _, n in snd:
        if not (HERE.parent / 'musik' / 'effekter' / f'{n}.mp3').exists(): sys.exit(f'mangler effekt {n}')
    f = JUL / 'afsnit' / f'{ep}.txt'
    f.write_text(place(f.read_text(encoding='utf-8'), rows, snd), encoding='utf-8')
    print(ep, len(rows), 'billedskift,', len(snd), 'lyde')

# Sangbilleder til build: sange.json får 'pics'
sp = JUL / 'sange.json'; sange = json.loads(sp.read_text(encoding='utf-8'))
for k, rows in S['sange'].items():
    sange[k]['pics'] = [n for n, _ in rows]
sp.write_text(json.dumps(sange, ensure_ascii=False, indent=1), encoding='utf-8')

# Billedpakke 2 til ChatGPT
eps = {e['id']: e['title'] for e in json.loads((JUL / 'afsnit.json').read_text(encoding='utf-8'))['eps']}
new = [(ep, n, d) for ep, rows in S['afsnit'].items() for _, n, d in rows if d]
songs = [(k, n, d) for k, rows in S['sange'].items() for n, d in rows if d]
L = [
 '# Billeder, pakke 2 – flere billeder undervejs i historierne',
 '',
 f'I alt {len(new) + len(songs)} billeder: {len(new)} scenebilleder til låge 1–14 og {len(songs)} stemningsbilleder til sangene.',
 'Scenebillederne skifter undervejs, mens historien bliver læst op. Tryk på billedet i appen for at se det stort.',
 '',
 '## Sådan gør du',
 '1. **Fortsæt i den samme ChatGPT-samtale som pakke 1.** Så ligner figurerne sig selv. Bruger du en ny samtale, så indsæt først "Trin 1" fra den første billedpakke igen, og upload jul_figurer.png og 2–3 af de tidligere billeder som reference.',
 '2. Indsæt beskeden nedenfor én gang.',
 '3. Send derefter én linje ad gangen, eller 3–4 linjer ad gangen, hvis ChatGPT kan klare det.',
 '4. Bed om en zip-fil efter hver blok (fx "Pak blok B i en zip med præcis de filnavne") og send den til Claude. Du behøver ikke lave det hele på én gang. Siger ChatGPT, at du skal vente, så fortsæt senere.',
 '5. Start gerne med de afsnit, pigerne skal høre først.',
 '',
 '---',
 '',
 '## Besked til ChatGPT (indsæt én gang)',
 '',
 'Nu skal vi lave mange flere billeder til "Nollers hemmelige julepost" i PRÆCIS samme stil, med de samme figurer og i samme 16:9-format som før. '
 'Billederne vises i appen, mens historien læses op, og skifter undervejs. Nederste fjerdedel og venstre kant skal være rolige, fordi appen lægger titlen der. '
 'Ingen tekst, bogstaver eller tal i billederne, medmindre jeg skriver det. Sedler og breve har kun små krøllede streger. '
 'Marsvinene: Knud er det mørke marsvin (sort med lidt brunt og en lille hvid plet i panden). Martin er det trefarvede (sort, rødbrun og hvid) med helt hvid næse. '
 'Noller er lillebitte, ikke højere end en mælkekarton, og voksne kan ikke se ham, så han gemmer sig, når de voksne er tæt på. '
 'Nye bifigurer: Holger (gammel mand, grøn hue med kvast, grå frakke), Fru Hansen (lille gammel dame, hvidt hår sat op med en kam), buschauffør Bent (venlig mand med kasket og julesweater), '
 'pølsemanden Kurt (stor mand med stort gråt overskæg og forklæde), katten Sofus (stor, rund, orange kat med hvide poter og lange knurhår), '
 'bagernissen Smuldermand (gammel, rund nisse med mel i skægget og lille bagerhue) og observatør Pertentlig (lillebitte, tynd nisse i blå uniform med guldknapper, blå hue der står lige op, kikkert og skriveblok). '
 'Når jeg skriver et filnavn, laver du ét billede med præcis det navn (.png). Bekræft, at du har forstået.',
 '',
 '---',
 '',
]
blocks = [('A', 'Sangene', [x for x in songs])]
order = list(S['afsnit'])
for i in range(0, len(order), 2):
    part = order[i:i + 2]
    blocks.append((chr(ord('B') + i // 2), 'Låge ' + ' og '.join(str(int(p[3:])) for p in part), [x for x in new if x[0] in part]))
for letter, title, items in blocks:
    L += [f'## Blok {letter} – {title} ({len(items)} billeder)', '']
    if letter == 'A':
        L += ['Her må motivet gerne fylde hele billedet, for der ligger ingen titel ovenpå.', '']
    cur = None
    for ep, n, d in items:
        if ep != cur and letter != 'A':
            L += [f'### {int(ep[3:])}. låge – {eps.get(ep, "")}']; cur = ep
        L.append(f'- **{n}.png:** {d}')
    L += ['', f'Til sidst: "Pak blok {letter} i en zip-fil med præcis de filnavne."', '', '---', '']
L += ['Pakke 3 med billeder til låge 15–24 og til valgene i 23 og 24 kommer, når de afsnit er skrevet.', '']
(JUL / 'billeder-pakke-2.md').write_text('\n'.join(L), encoding='utf-8')
print('pakke:', len(new), 'scener +', len(songs), 'sange')
