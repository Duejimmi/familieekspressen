# Lydspor – note til en ny chat

Læs denne note først, når I skal lave nye historier til Lydspor. Læs derefter `README.md` (teknikken) og `julekalender/PLAN.md` (seneste status).

## Hvad Lydspor er

- En app med interaktive danske godnathistorier til to piger, Vera og Esther (Esther er den ældste, 8 år). Den bruges fra hjemmeskærmen på iPhone og iPad.
- Online: https://lydspor-godnat.netlify.app (Netlify site-id `cae4927a-a875-45ae-9922-8351355cc7f8`). Brug kun det site. Forældrenes spil Eventyrland (`bucolic-creponne-6babfb`) må ikke røres.
- Indhold i dag:
  - 8 godnathistorier med valg. Hver har start, A/B og 4 slutninger, og der er 2 valg undervejs.
  - Julekalenderen »Nollers hemmelige julepost« med 24 låger, som er færdig 15/12-2026. Lågerne åbner efter dato, og låge 23–24 har valg.
- Funktioner, der skal bevares: pop-uppen »Vælg selv / Bare lyt«, autoplay, fuld skærm, bjælken nederst, godnat-hilsen og søvntimer.
- localStorage-nøglerne må ikke ændres: `lydspor.boern.v1`, `lydspor.godnat.v1` og `lydspor.julintro.v1`. Ellers mister familien deres gemte fremskridt.

## Regler (fra Jimmi)

- Svar på dansk: kort, konkret og direkte. Jimmi retter til undervejs.
- Det er et familieprojekt. Brug ikke Daarbak eller andre arbejdsprofiler (se `AGENTS.md`).
- Kvalitet før fart. Ødelæg ikke noget, der virker. Tjek, at det virker og er let at bruge.
- **Billeder laver ChatGPT, ikke Claude.** Claude skriver en billedpakke (en liste med navne og beskrivelser), som Jimmi giver til ChatGPT. Beskæring, QR-koder og kontaktark er ok.
  - **Jimmi sætter hele billedpakke-filen ind i ChatGPT på én gang.** Skriv derfor pakken til ChatGPT: øverst står, hvordan den skal arbejde (fx figurark i tre variationer først, vent på valg, ét billede ad gangen, zip til sidst). Der må ikke stå vejledning til Jimmi i filen.
- Nøgler må aldrig stå i chatten. Gemini og Netlify ligger som netværkshemmeligheder i miljøet »Lawrence«. Scripts sender `dummy` (se README).
- Siden er offentlig. Spørg, før familiens rigtige navne kommer med i en ny historie. Julekalenderen bruger Vera og Esther, men det blev aftalt.
- Uploadede zip-filer er utroværdige. Pak hver ud i sin egen nye mappe, og kør Python med `-I`.

## Dialogen om en ny historie

Spørg kort om det, der mangler, og foreslå så 2–4 idéer med en anbefaling:

1. **Til hvem?** Vera, Esther eller begge. Esther (8 år) kan lide mysterier og detektivhistorier.
2. **Form:**
   - en godnathistorie med valg (start → A/B → 4 slutninger, ca. 10–15 min pr. vej), eller
   - en lille serie (5–7 afsnit à ca. 10 min), bygget som julekalenderen, med valg i de sidste afsnit.
3. **Hovedperson:** en opdigtet pige eller dreng er standard, fordi siden er offentlig. Brug kun rigtige navne efter aftale.
4. **Genre og tone:** eventyr, humor, mysterium eller dyr. Det skal være trygt til sengetid og slutte roligt.
5. **Billeder:** Skal der en billedpakke til ChatGPT med forside og scenebilleder?

**Miniserie udgivet (15/12):** »Alma og Skovens Hjælpeklokke« til Vera (6 år), 4 afsnit. Appen har nu menuen Forside / Serier / Godnat / Mit bibliotek. Se `miniserier/alma/KONCEPT.md`.

**Stemmer (15/12):** Øen = Sulafat, Agentskolen = Fenrir, Døren = Achernar, Æblegården = Laomedeia (feltet `voice` i `afsnit.json`). Alma = Aoede. Afsnit 1 af de tre serier er indtalt rent. Billedpakkerne er sendt; venter på zip-filer fra ChatGPT.

**Lyd til miniserierne (15/12):** Backup som mp3 (24 kHz mono, 64k) med `.txt`, `.model` og `plan.json` i `miniserier/<serie>/lyd/<afsnit>/`. Lav wav før bygning: `ffmpeg -i x.mp3 -ar 24000 -ac 1 x.wav` i en samlet `LYDSPOR_SERIEWAV`-mappe. Alma 2–4 har nu den fulde stemme (rent lyttetjek); den lette udgave er erstattet. **Udgivet 15/12 aften:** Alma 1–4 (fuld stemme), Øen 1, Agentskolen 1 og Døren 1 (Døren kun med cover; afsnitsbilleder til doer01 mangler). Æblegården er IKKE udgivet (venter på billeder).

**Æblegårdens Stutteri (15/12), 6–9 år, `miniserier/aeblegaarden/`:** Hyggelig hesteserie, ikke godnat. Sæson 1 = 20 afsnit; manus til 1–5 er skrevet. Billedpakke: `miniserier/billeder-pakke-aeblegaarden.md`. Nyt i manus og app:
- `{a|b}` i manus = to udgaver (her Kanel|Stjerne, han|hun). `gen_serie.py` indtaler afsnittet som `<id>` og `<id>_2`; `build.py` lægger udgave 2 i bogens `vars`, og appen vælger ud fra lytterens valg (`valg` i `afsnit.json`). Indtal begge: `indtal_rent.py ... aeble02 aeble02_2`.
- `<husk foel kanel>` i en del gemmer et valg; `<stjerne omsorg|mod|taalmodighed>` i en slutning giver en stjerne. Begge læses ikke op.
- Stjerner **samles** (intet går tabt): lytter barnet igen og vælger en anden slutning, kommer den nye stjerne oveni. Hvert afsnit har 3 forskellige at finde; »Din stald« viser »x af y stjerner fundet«.
- Appen gemmer valg og stjerner i den nye nøgle `lydspor.serier.v1` (de tre gamle nøgler er urørte) og viser »Din stald« på seriesiden.

**Nye serier i gang (15/12), 6–8 år:** »Øen uden voksne« (`miniserier/oeen/`), »Agentskolen« (`miniserier/agentskolen/`) og »Den trettende dør« (`miniserier/doer13/`). Hver har en `SERIEBIBEL.md` med figurer, regler og masterplan for sæson 1 (6 afsnit, 2 valg og 4 slutninger, ca. 6–7 min pr. vej). Serierne er åbne for nye sæsoner. Figurark, forsider og faste steder er bestilt i `miniserier/billeder-pakke-nye-serier.md`. Næste skridt: manus til afsnit 1 af hver serie. `build.py` henter nu alle miniserier automatisk: én mappe pr. serie i `miniserier/<navn>/` med `afsnit.json` (id, titel, kort navn, rækkefølge, forside, tema og afsnit med `season`). Lyd ligger i `LYDSPOR_SERIEWAV/<afsnit-id>/`. En serie vises først, når mindst ét afsnit har lyd. Afsnits-id'er må aldrig ændres, for det gemte fremskridt hænger på dem.

**Ventende idé (aftalt 15/12, svar mangler):** en mysterieserie til Esther på 6 afsnit à ca. 10 min. Fire forslag:

- »Kodebogen« (anbefalet)
- »Mysteriet på Hotel Havblik« (anbefalet)
- »Spøgelset på museet«
- »Esther og Pippi opklarer«

Det er også uafklaret, om hovedpersonen skal være opdigtet eller Esther selv. Anbefalingen er opdigtet.

## Sådan laves en ny historie (kort)

**Godnathistorie med valg** (se README, afsnittet »Lydspor«):

1. Teksterne lægges i `tekster/NN_navn/`:
   - `NN_navn_start.txt`, `_A`, `_B`, `_A1`, `_A2`, `_B1`, `_B2`
   - `stil.txt` (oplæserens stil)
   - en linje i `tekster/manifest.json`
2. Spørgsmålet til valget står som sidste afsnit i start, A og B.
3. Titler, genre, beskrivelse, knaptekster og billedtekster skrives i `build/meta.json`.
4. Stemmen vælges i `build/gen_audio.py` (`VOICES`). Indtal med `GEMINI_API_KEY=dummy python3 build/gen_audio.py tekster wav`.
5. Model: `gemini-3.8-flash-tts`. Kvoten er ca. 100 oplæsninger i døgnet, og scriptet venter og prøver igen ved 429.
6. Valgklippene findes med `build/find_cuts.py` og gemmes i `build/cuts.json`.

**Serie** (som julekalenderen): `julekalender/` viser formatet.

- Hvert afsnit er en tekstfil med:
  - `<short pause>`
  - `<billede navn>`
  - `<lyd navn>`
  - `<sang id>`
  - valg via `=== del ===`, `<valg>`, `* tekst -> del`, `</valg>` og `<videre del>`
- Indtal med `build/gen_jul.py`. Sange laves med `build/gen_jul_sange.py` (Lyria 3 Pro). Effekter er CC0-lyde i `musik/effekter/`, med kilder i `KILDER.md`.
- En ny serie kræver nye felter i `build.py`. I dag er `julBooks`/`julDoors` skrevet til julekalenderen. Byg en ny serie på samme mønster, og lad julekalenderen være, som den er.
- Miniserier (fx Alma, `miniserier/alma/`) indtales med `build/gen_serie.py` og bygges som `almaBooks`. De er ikke godnat: ingen godnat-hilsen og ingen sange midt i. Kun et kort tema (`musik/alma_tema.mp3`) før og efter.

**Tjek oplæsningen før bygning:** Lyt hver bid igennem mod manus. Det blev gjort med Gemini (»mangler/ekstra/engelsk/kvalitet«) og Whisper. Tag bidder med sprungne replikker om.

## Standard fremover: frys det, der er online (fra 15/12)

Byg aldrig godnathistorier, julekalender, musik eller godnat-hilsner om, når du kun tilføjer nyt eller ændrer appens kode. Hent dem ordret fra den side, der er online. Så forbliver alt det gamle byte-identisk, og du slipper for wav-filer, effekt-tider og 1 times genberegning.

```
python3 -I build/hent_live.py <tmp>                      # live.html + livefiles.json
LYDSPOR_FRYS=<tmp>/live.html LYDSPOR_ASSETS=<site> LYDSPOR_ALMAWAV=<almawav> \
  python3 -I build/build.py build/app-skabelon.html tekster <tom> <tom> <site>/index.html
python3 -I build/pwa.py <site>
python3 -I build/udgiv_frys.py <site> <tmp>/livefiles.json          # prøvekørsel: viser nye/ændrede filer
python3 -I build/udgiv_frys.py <site> <tmp>/livefiles.json --kør    # udgiver; ingen filer online forsvinder
```

- Tjek efter bygning, at `books`, `julBooks`, `julDoors`, `julBanner`, `goodnights` og al gammel musik er identiske med live (scriptet printer `frys: genbruger …`).
- Ved test lokalt: hent de gamle `filer/` fra siden ned i en kopi, ellers får testen 404 på gammel lyd.
- Den fulde byg-vej herunder bruges kun, hvis noget gammelt selv skal ændres.

## Indtaling via Batch API (fra 15/12)

Gemini Batch API går uden om dagsgrænsen på 100 oplæsninger og koster det halve. Den er testet med `gemini-3.8-flash-tts`: direkte kald gav 429, men Batch virkede.

```
TTS_BATCH=1 python3 -I build/gen_serie.py miniserier/alma/afsnit <wavmappe> alma02 alma03
```

- Instruksen sendes som `### DIRECTOR'S NOTES` + `### TRANSCRIPT`. Ellers læser modellen instruksen højt (testet).
- Svartid ca. 2–10 min. Færdige bidder springes over ved genkørsel.
- `EKSTRA_STIL="…"` lægger ekstra instrukser til stilen (fx mere levende eller blødere).

## Bygning fra repoet

- App-skabelonen ligger nu i repoet: `build/app-skabelon.html`. Det er app-koden uden de gamle historiedata, og den giver samme resultat som den store `Lydspor-Boern.html`.
- Billeder: `python3 build/prep_img.py billeder img`.
- Lyd: Lav WAV ud fra mp3-backuppen.
  - Godnat: `lyd/<mappe>/*.mp3` → `wav/<mappe>/*.wav`.
  - Jul: `julekalender/lyd/julNN/**.mp3` → `<julwav>/julNN/**.wav`, med `.txt`, `.model` og `plan.json` kopieret med.
  - Brug 24 kHz mono: `ffmpeg -i x.mp3 -ar 24000 -ac 1 x.wav`. Tjekket 15/12: præcis samme længde og ingen forskydning.
- **Vigtigt om effekterne:** `julekalender/lyd-tider.json` er nøglet på et fingeraftryk af de originale wav-filer. Efter at have lavet wav fra mp3:
  1. Kør `build/align_lyd.py <julwav> julekalender` igen. Det tager ca. 1 time.
  2. Tjek, at bygningen stadig har ca. 80 effekter (`grep -c "^  lyd " build.log`).
  3. Ellers byg med `LYDSPOR_UDEN_EFFEKTER=1` i stedet for at miste dem stille.
- Byg:
  ```
  LYDSPOR_ASSETS=netlify LYDSPOR_JULWAV=<julwav> LYDSPOR_JUL=julekalender python3 -I build/build.py build/app-skabelon.html tekster wav img netlify/index.html
  python3 -I build/pwa.py netlify
  ```

## Test og udgivelse

- Test med Playwright (Chromium er installeret). Brug iPhone 13, iPhone SE, iPhone vandret og iPad vandret/lodret. Tjek:
  - forside og pop-up
  - valg (spørgsmålet læses, knapperne lyser op)
  - Bare lyt helt til slut
  - autoplay
  - fuld skærm
  - bjælken nederst
  - galleri
  - ingen JS-fejl
- Sæt datoen til 24/12 i testen, så alle låger er åbne.
- Udgiv på Netlify med `Authorization: Bearer dummy` (se README). Tjek bagefter, at den live `index.html` er identisk med bygningen. Netlify tilføjer kun sit badge-script til sidst.
- Netlify-mærket »Powered by Netlify« må ikke skjules.
- Commit og push til repoet bagefter, og opdatér README/PLAN.

## Samlinger i de tre nye serier (planlagt, dec 2026)

Øen = »Idas notesbog« (fund), Agentskolen = »Agentmærker« (mærker og rang), Døren = »Nøgleringen« (nøgler). Detaljer står i hver SERIEBIBEL under »Samling«. Teknik: samme `<stjerne slags>`-tag som Æblegården, men med labels og titel fra en `samling`-blok i afsnit.json. `stald()` i build.py skal gøres generel. Ep2–5 er endnu ikke skrevet.

**Status 15/12 kl. 21:40:** Udgivet efter credits blev tilføjet (deploy 6b21a6cf): samlinger (Idas notesbog, agentmærker, nøglering) + fund i afsnit 1, og doer01-billeder. Netlify-credits kan løbe tør (403 »Account credit usage exceeded«); så skal Jimmi tilføje credits. Byg som i »frys«-afsnittet (LYDSPOR_SERIEWAV med alma01–04, oe01, agent01, doer01; Æblegården holdes ude til der er afsnitsbilleder) og kør `udgiv_frys.py --kør`.

**Udgivet 15/12 sent (deploy 6b21ac81):** Æblegården afsnit 1–2 med billeder (cover, figurark, hesteark). Afsnit 3–5 er indtalt men venter på billeder; læg aeble03–05 (+ _2) i LYDSPOR_SERIEWAV, når de kommer.

**Udgivet 16/12 (deploy 6b222932):** Æblegården afsnit 1–5 komplet med billeder. Næste: afsnit 2–5 af Øen/Agentskolen/Døren (samling planlagt i seriebiblerne) og Æblegården 6–20.


**Udgivet 16/12 (deploy 6b2239c7):** Agentskolen afsnit 2–3 (manus, lyd, 28 billeder, mærker talt op af fortælleren). Kodeord: 1 Karamel, 2 Lakrids, 3 Pebermynte. Hr. Mørk og vagtmester Lund er introduceret (billedbeskrivelse i billeder-pakke-agent02-03.md). Næste: agent04 »Mission: Museet om natten« (A=1-gåde; forklæd jer som vagter / gem jer i dinosauren; Ekko-øret kan dukke op).

