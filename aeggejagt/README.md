# Æggejagt – Den Store Ø

Et hyggeligt open world-spil i 3D til børn på 5-8 år. Man går rundt på en stor ø, finder æg og bringer de nye dyr med hjem, hvor de bliver passet. Spillet er bygget med three.js og laver selv al sin grafik, lyd og musik. Det kører i Safari på iPad, og når det først er åbnet én gang, virker det også uden internet.

**Link:** https://duejimmi.github.io/aeggejagt/

## Sådan spiller man

Spillet er delt i ca. **60 % ude på øen** og **40 % hjemme**. To af de tre opgaver handler altid om øen og én om hjemmet.

### Ude på øen
- **Æg:** Der ligger æg rundt omkring. En lysstråle viser, hvor de er, og kompasset øverst peger mod det nærmeste. Når man rører et æg, klækker det, og ungen følger med i en kæde. Hvilket dyr der kommer ud, afhænger af stedet: kyllinger og kaniner på engen, katte og hunde i skoven, drager i svampeskoven, pandaer på bjerget. Hver dag ligger der et guldæg på bjergtoppen.
- **Ting at samle:** Stjerner ⭐, bær 🫐 fra buskene, æbler 🍎 fra træerne, svampe 🍄 og frø 🌱 fra solsikkerne. De vokser ud igen efter et par minutter. Fang sommerfugle for at få ekstra stjerner.
- **Seks steder at opdage:** vindmøllen, fyrtårnet, træhuset (hop op ad stubbene), svampeskoven (hoppesvampe), bjergtoppen og regnbuesøen. Man får stjerner, første gang man finder et sted.
- **Skattekister:** Der er 8 kister. Første gang man åbner en kiste, får man gratis pynt, og derefter får man stjerner én gang om dagen.
- **Bevægelse:** Man kan løbe, hoppe og svæve. Hold HOP nede for at svæve på et blad, fx ned fra bjerget. I vand svømmer man med badering. Der er dag og nat: om natten lyser fyrtårnet, og der kommer ildfluer.

### Hjemme
- **Haven:** Dyrene går rundt i haven, og nye unger flytter ind, når man kommer hjem med dem.
- **Pas dyr (🏡):** Giv mad, vask, leg, læg i seng og træn tricks. Maden fra øen mætter mere end almindeligt foder, og hvert dyr har en yndlingsmad. Under TAG MED kan man tage op til 3 dyr med ud på øen.
- **Køkkenhave:** Så frø, vand dem og høst gulerødder 🥕. Vanding halverer ventetiden, og planterne gror videre, selv når spillet er lukket.
- **Butik:** Pynt til dyrene, ting til haven (bænk, lygter, gynge, springvand, dyrehus …) og æg.
- **Opslagstavlen og kortet (🗺️):** Her ser man opgaverne og kan gå direkte hjem.

Dyrene bliver langsomt sultne, beskidte og trætte, også når spillet er lukket. De dør aldrig, og deres behov falder aldrig under 15 %. Man mister heller aldrig noget.

**Styring på iPad:** Venstre halvdel af skærmen er joystick. Træk i højre halvdel for at dreje kameraet. Til højre sidder HOP (hold nede for at svæve) og den grønne knap, som viser hvad man kan gøre lige der (ÅBN, HØST, PAS DYR …).
**Styring på computer:** WASD eller piletaster, mellemrum for hop og svæv, Q/E drejer kameraet, F eller Enter er handling, M er kort, og P eller Esc er pause.

## Læg spillet på hjemmeskærmen (iPad)

1. Åbn linket i **Safari** med internet på.
2. Tryk på **Del** (firkanten med pilen op), og vælg **Føj til hjemmeskærm** og derefter **Tilføj**.
3. Åbn spillet én gang fra ikonet med internet på. Derefter virker det offline.

Safari og hjemmeskærms-appen gemmer hver for sig på iPad. Dyr fra Safari-fanen kommer derfor ikke med over i appen. Spil fra ikonet.

## Udgiv en ny version

1. Ret i `index.html`.
2. Hæv tallet i `const CACHE_VERSION = 2;` øverst i `sw.js`, fx til 3. Ellers bliver iPad'en ved med at vise den gamle version.
3. Commit og push til `main`. GitHub Pages opdaterer siden efter 1-2 minutter. iPad'en henter den nye version næste gang spillet åbnes med internet. Nogle gange skal appen lukkes og åbnes igen.

Gemte data ligger i localStorage under nøgler, der starter med `aeggejagt.`. Omdøb dem ikke, ellers forsvinder børnenes dyr.
- `aeggejagt.dyr` indeholder dyr, stjerner, lager, have, opgaver og fundne steder. Gemte data fra version 1 bliver flyttet med automatisk.
- `aeggejagt.musik` og `aeggejagt.effekter` gemmer lydvalgene.
- `aeggejagt.kvalitet` gemmer det automatiske grafikniveau.
- `aeggejagt.rekord` (fra version 1) bliver ikke brugt længere, men er bevaret.

## Juster spillet (CONFIG øverst i scriptet i `index.html`)

| Ønske | Ret |
|---|---|
| Længere eller kortere døgn | `dayLength` (sek. for dag + nat) |
| Hurtigere figur, højere hop, længere svæv | `player.speed`, `player.jump`, `player.glideFall` (lavere = svæver længere) |
| Flere æg | `eggs.active` (antal på øen), `eggs.respawnEvery` (sek.) |
| Flere stjerner og sommerfugle | `stars.count`, `stars.respawn`, `butterflies` |
| Bær og frugt vokser hurtigere | `regrow.berry`, `regrow.apple`, `regrow.mushroom`, `regrow.seed` |
| Flere dyr med ud | `companions.max` (valgte dyr), `companions.chainMax` (inkl. nye unger) |
| Dyrene får behov langsommere | `home.decayPerHour` (lavere tal) |
| Mad mætter mere | `home.basicFood`, `home.foodGain`, `home.favFoodGain` |
| Hurtigere køkkenhave | `home.growSeconds` |
| Hurtigere fremgang | `home.careXp`, `home.trainXp`, `home.playerXpPerLevel`, `home.petXpPerLevel` |
| Ny ø (anden form) | `world.seed` |

**Lyd:**
- `audio.master`, `audio.music` (0,4 = ca. 40 %) og `audio.sfx` styrer lydstyrken.
- `audio.ambient` styrer naturlydene.
- `audio.reverb` styrer efterklangen.
- `audio.zoneFade` er crossfade-tiden mellem musikken ude, hjemme og om natten.

## Valg jeg har truffet

- **Original verden:** Øen, figurerne og musikken er lavet til dette spil. Øen genereres ud fra et fast frø, så den er den samme hver gang.
- **Grafik:** Ingen modeller, billeder eller lydfiler. Alt er bygget af primitiver med toon-shading.
  - Himmel med solopgang, solnedgang og stjerner.
  - Vand med bølger og glimt.
  - Græs og blomster, der svajer i vinden.
  - Rigtige skygger fra én lyskilde, der følger spilleren (1024-skyggekort).
- **Ydelse:** Træer, græs, blomster og stjerner tegnes med instancing i bidder, og statiske ting smeltes sammen til ét mesh. Typisk er det ca. 120-170 tegnekald. Hvis iPad'en ikke kan holde tempoet, skruer spillet selv ned for opløsningen og derefter for skyggerne, og valget huskes.
- **Lyd:**
  - Én AudioContext, der låses op ved første berøring, med `navigator.audioSession.type = 'playback'`.
  - Musik i fire spor (menu, ude, nat og hjemme) med rumklang og ekko. Musikken skifter blødt efter, hvor man er.
  - Naturlyde: hav, vind, sø, fugle om dagen og fårekyllinger om natten.
  - Fodtrin, der lyder forskelligt på græs, sand, sne, træ og i vand.
- **Pleje i stedet for straf:** Der er ingen tidsgrænse, ingen fjender og ingen måde at dø eller miste ting på.
- **iPad-detaljerne fra version 1 er bevaret:** `100vh`, pixelbudget for canvas, resize kun ved reel ændring, rotation med polling og nulstilling af joystick, safe areas, blokering af kant-swipe og pause ved `visibilitychange`.

## Filer

```
index.html          spillet (HTML, CSS og JS samlet – ingen build-step)
sw.js               service worker (cache-first, versionsnummer i cache-navnet)
manifest.json       app-navn, ikoner og farver til hjemmeskærmen
vendor/             three.js 0.187.0 (three.module.js + three.core.js + licens)
icons/              ikoner i 180, 192 og 512 px
```

Kør lokalt: `python3 -m http.server` i mappen over `aeggejagt/`, og åbn http://localhost:8000/aeggejagt/.
