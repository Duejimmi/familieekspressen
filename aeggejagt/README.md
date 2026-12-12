# Æggejagt

Et hyggeligt 3D-spil til børn på 5-8 år. Spillet er bygget med three.js og laver selv al sin lyd og musik. Det kører i Safari på iPad, og når det først er åbnet én gang, virker det også uden internet.

**Link:** https://duejimmi.github.io/aeggejagt/
(Linket virker først, når repoet er oprettet og GitHub Pages er slået til. Se "Udgivelse" nederst.)

## Sådan spiller man

- **Mine dyr (hovedspillet):** Her passer man sine dyr. Man kan:
  - give mad (🍎)
  - vaske (🛁)
  - lege med bold (⚽)
  - putte i seng (🌙)
  - træne tricks (🎓): dyret viser en række tricks, og barnet trykker dem i samme rækkefølge
  - købe æg og pynt i butikken (🛍️)

  Dyrene bliver langsomt sultne, beskidte og trætte i løbet af dagen, også når spillet er lukket. De dør aldrig, og deres behov falder aldrig under 15 %.
- **Æggejagt (90 sek.):** Styr den runde figur rundt på øen. Når den rører et æg, klækker ægget, og dyret følger efter i en kæde.
  - Almindelige æg giver 1 point, guldæg giver 5.
  - Rammer man en rullende sten, hopper det bageste dyr væk, men pointene beholder man.
  - Pointene bliver til stjerner (⭐), og ét af de klækkede dyr kommer med hjem.
- **Fremgang:**
  - Hver pleje og træning giver erfaring. Dyret stiger i niveau (op til 20) og lærer nye tricks: hop, snurre, sid, vink, rul og dans.
  - Spilleren stiger også i niveau og låser nye dyr op: kat (niveau 3), hund (5), gris (7), panda (10) og enhjørning (14). Gulddragen findes kun i guldæg.
  - Man får en daglig gave på 10 ⭐ og kan have op til 12 dyr.

**Styring på iPad:** Sæt tommelfingeren i venstre side af skærmen, så kommer joysticket frem. HOP-knappen sidder nederst til højre.
**Styring på computer:** WASD eller piletaster, mellemrum for at hoppe og P eller Esc for pause.

## Læg spillet på hjemmeskærmen (iPad)

1. Åbn linket i **Safari** med internet på.
2. Tryk på **Del** (firkanten med pilen op), og vælg **Føj til hjemmeskærm** og derefter **Tilføj**.
3. Åbn spillet én gang fra ikonet med internet på. Derefter virker det offline.

Safari og hjemmeskærms-appen gemmer hver for sig på iPad. Dyr og rekord fra Safari-fanen kommer derfor ikke med over i appen. Spil fra ikonet.

## Udgiv en ny version

1. Ret i `index.html`.
2. Hæv tallet i `const CACHE_VERSION = 1;` øverst i `sw.js`, fx til 2. Ellers bliver iPad'en ved med at vise den gamle version.
3. Commit og push til `main`. GitHub Pages opdaterer siden efter 1-2 minutter. iPad'en henter den nye version næste gang spillet åbnes med internet. Nogle gange skal appen lukkes og åbnes igen.

Gemte data (dyr, stjerner, rekord og lydvalg) ligger i localStorage under nøgler, der starter med `aeggejagt.`. Omdøb dem ikke, så forsvinder børnenes dyr.

## Gør spillet lettere eller sværere (CONFIG øverst i `index.html`)

| Ønske | Ret |
|---|---|
| Længere eller kortere runde | `roundTime` (sek.) |
| Hurtigere figur | `player.speed` |
| Flere æg | `eggs.startMax`, `eggs.endMax`, `eggs.spawnStart`/`spawnEnd` (lavere = oftere) |
| Flere guldæg | `eggs.goldChance` (0-1) |
| Langsommere eller færre sten | `rocks.speedStart`, `rocks.speedEnd`, `rocks.startCount`, `rocks.endCount` |
| Lettere at hoppe over sten | `rocks.jumpClearHeight` (lavere) eller `player.jumpVelocity` (højere) |
| Dyrene får behov langsommere | `home.decayPerHour` (lavere tal) |
| Hurtigere fremgang | `home.careXp`, `home.trainXp`, `home.playerXpPerLevel`, `home.petXpPerLevel` |
| Flere stjerner | `home.dailyGift`, `home.trainStars`, `home.eggPrice` |

**Lyd:**
- `audio.master` styrer den samlede lydstyrke.
- `audio.music` styrer musikken (standard 0,4 = ca. 40 %).
- `audio.sfx` styrer effekterne.
- `audio.hurryTempo` styrer tempoet de sidste 15 sek.

Knapperne 🎵 og 🔊 slår musik og effekter til og fra, og valget huskes.

## Valg jeg har truffet

- **Placering:** Spillet ligger i mappen `aeggejagt/` i repoet `familieekspressen`, fordi projektreglerne siger, at udviklingen skal ligge her. Familieekspressens egen side er ikke rørt.
- **three.js:** Version **0.187.0** ligger i `vendor/` sammen med licensen. `three.module.js` importerer `three.core.js`, så begge filer ligger der og caches.
- **Grafik:** Ingen modeller, billeder eller lydfiler. Alt er bygget af kugler, kegler, cylindre, kasser og kapsler med toon-shading. Skyggerne er "falske" (mørke cirkler), så iPad'en kan holde 60 fps.
- **Lyd:** Én AudioContext, som låses op ved første berøring, og `navigator.audioSession.type = 'playback'`, så der er lyd, selv når iPad'en står på lydløs.
  - Lyden går gennem tre kanaler: master, musik og effekter.
  - Musikken kommer fra en lille sequencer med lookahead-planlægning og har fire spor: menu, hjem, spil og sejrsfanfare. Der er crossfade mellem sporene.
- **Pleje i stedet for straf:** Dyrene dør aldrig og bliver aldrig rigtig triste. Man mister heller aldrig stjerner. Fejl i træningen giver bare "PRØV IGEN".
- **iPad-detaljer** (efter iOS-PWA-guiden):
  - `100vh` i stedet for `100%`/`dvh`, fordi det er korrekt ved kold start.
  - Canvas-størrelsen beregnes ud fra `innerWidth`/`innerHeight`, med et loft over antal pixels af hensyn til hukommelsen.
  - Canvas skifter kun størrelse, når målene faktisk ændrer sig (WebGL lækker ved hver resize).
  - Efter rotation venter spillet, til målene passer med den nye retning, og joysticket nulstilles.
  - Safe areas bruger `max(minimum, env(...))`, så der også er luft øverst i landskab.
  - Swipe fra kanten (frem/tilbage i Safari-fanen) er blokeret.
  - I hjemmeskærms-tilstand genberegnes safe areas ved opstart.

## Filer

```
index.html          spillet (HTML, CSS og JS samlet – ingen build-step)
sw.js               service worker (cache-first, versionsnummer i cache-navnet)
manifest.json       app-navn, ikoner og farver til hjemmeskærmen
vendor/             three.js 0.187.0 (three.module.js + three.core.js + licens)
icons/              ikoner i 180, 192 og 512 px
```

Kør lokalt: `python3 -m http.server` i mappen over `aeggejagt/`, og åbn http://localhost:8000/aeggejagt/.
