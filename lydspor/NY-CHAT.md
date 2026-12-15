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

**Miniserie i gang (15/12):** »Alma og Skovens Hjælpeklokke« til Vera (6 år). Se `miniserier/alma/KONCEPT.md`.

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

**Tjek oplæsningen før bygning:** Lyt hver bid igennem mod manus. Det blev gjort med Gemini (»mangler/ekstra/engelsk/kvalitet«) og Whisper. Tag bidder med sprungne replikker om.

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
