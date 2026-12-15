# Lydspor – godnathistorier med valg

Selvstændig app (én HTML-fil) med 8 interaktive godnathistorier. Hver historie har 7 lydstykker: start, A/B og fire slutninger.

## Indhold
- `tekster/` – historierne opdelt til oplæsning, `manifest.json`, `stil.txt` pr. historie og det oprindelige `lav_lyd.py`.
- `build/gen_audio.py` – laver lyd med Gemini TTS (`gemini-3.8-flash-tts`). Hver historie har sin egen oplæser og en rigsdansk-instruktion.
- `build/meta.json` – titler, genre, beskrivelse, valgknapper og billedtekster til appen.
- `build/build.py` – samler appen: klipper spørgsmålet ud som separat "valg-lyd", finder afsnitstider ud fra pauser og lægger lyd og billeder ind i HTML-filen.
- `build/placeholder.py` – midlertidige billeder, indtil de rigtige illustrationer er lavet.

- `lyd/` – den færdige oplæsning (mp3, 48 kbit/s) af alle 56 stykker. Oplæsere: Månen Aoede, Huset Puck, Viggo Leda, Ulven Algieba, Skyen Sulafat, Skibet Charon, Drømmemaskinen Kore, Karla Umbriel.
- `musik/` – intro, outro og musik-bund fra Googles Lyria 3 (`build/gen_music.py`).
- `godnat/` – 4 godnat-hilsner til Vera og Esther, hver i begge rækkefølger (`build/gen_godnat.py`). Appen skifter rækkefølge og hilsen hver gang (localStorage-nøglen `lydspor.godnat.v1`).
- `billeder/` – illustrationer fra ChatGPT (`<id>_cover` og `<id>_1`–`_4`). Huset, Viggo, Ulven og Månens scener mangler.

App-skabelonen ligger i repoet som `build/app-skabelon.html` (app-koden uden de gamle historiedata; giver samme resultat som den store `Lydspor-Boern.html`). Den færdige app ligger ikke i repoet, fordi den er for stor. Lydfilerne her laves om til WAV (`ffmpeg -i x.mp3 x.wav`) i `wav/<mappe>/`, før `build.py` køres.

## Opsætning (cloud-miljøet "Lawrence")
- Skill'en `okooo5km/gemini-tts` installeres af miljøets opsætningsscript i `/root/.agents/skills/gemini-tts`.
- Gemini-nøglen ligger som netværkshemmelighed for `generativelanguage.googleapis.com` med headeren `x-goog-api-key` og uden præfiks. Scripts kører med `GEMINI_API_KEY=dummy`.
- Gratis-nøglen giver lyd med en minutgrænse og ingen billeder.

## Kørsel
```
GEMINI_API_KEY=dummy python3 build/gen_audio.py tekster wav
python3 build/placeholder.py img
python3 build/prep_img.py billeder img
python3 build/build.py Lydspor-Boern.html tekster wav img Lydspor.html
```

## Online (Netlify)
Appen ligger som et separat Netlify-projekt: https://lydspor-godnat.netlify.app (site-id `cae4927a-a875-45ae-9922-8351355cc7f8`). Det ændrer intet ved andre projekter på kontoen.

Web-udgaven bygges med lyd og billeder som separate filer og gøres klar til "Føj til hjemmeskærm":
```
LYDSPOR_ASSETS=netlify python3 build/build.py Lydspor-Boern.html tekster wav img netlify/index.html
python3 build/pwa.py netlify
(cd netlify && zip -r ../lydspor-netlify.zip .)
curl -X POST -H "Content-Type: application/zip" --data-binary @lydspor-netlify.zip https://api.netlify.com/api/v1/sites/cae4927a-a875-45ae-9922-8351355cc7f8/deploys
```
Netlify-nøglen ligger som netværkshemmelighed for `api.netlify.com` i miljøet "Lawrence".

## Julekalender: Nollers hemmelige julepost
Ligger i samme app og på samme adresse, som en række låger øverst på forsiden. Lågerne åbner efter dato i december.
- `julekalender/serie-bibel.md`: personer, regler, tone og afsnitsplan.
- `julekalender/afsnit.json`: titler og korte beskrivelser af de 24 afsnit.
- `julekalender/afsnit/julNN.txt`: manuskripter. `<short pause>` giver pause; `<sang julNN_sang>` indsætter et sangnummer; `<billede navn>` skifter billede; `<lyd navn>` lægger en effekt fra `musik/effekter/` ind i pausen før næste afsnit.
  - Låger med valg (23 og 24) deles med `=== del ===`. En del kan slutte med et valg: spørgsmålet står som sidste afsnit før `<valg>`, derefter én linje pr. knap, `* tekst -> del`, og `</valg>`. `<videre del>` fortsætter uden valg. Spørgsmålet indtales for sig (`del/prompt.wav`), og i appen bliver hver gren + det, den fortsætter i, til én scene. Julekalenderen spørger kun »Vælg selv / Bare lyt« i disse låger, og autoplay ind i dem kører som »Bare lyt«.
- Effekter lægges kun ind, hvor ordgenkendelse har bekræftet pausen (`build/align_lyd.py <wav-mappe> julekalender [julNN …]` → `julekalender/lyd-tider.json`). Ubekræftede effekter og effekter uden fil springes over. `LYDSPOR_UDEN_EFFEKTER=1` bygger uden effekter. Kilder og licenser: `musik/effekter/KILDER.md`.
- `julekalender/sange.json`: sangtitler, tekster og klip (filerne ligger i `musik/sange/`).
- `julekalender/lyd/julNN/`: oplæsningen i bidder (mp3) + `plan.json` (rækkefølge af bidder og sange). Låger med valg har en undermappe pr. del.
- `julekalender/billeder-til-chatgpt.md`: billedpakken til ChatGPT. Billederne lægges ind med `build/prep_jul_img.py <mappe>`.
- Musik (Lyria 3 Pro): `musik/jul_tema_kor.mp3` (intro: første omkvæd; outro: sidste omkvæd; jingle: »ding, ding, ding« når flere afsnit høres samme aften), `jul_tema_orkester.mp3` (intro til afsnit 23-24), `jul_tema_hygge.mp3` (outro til afsnit 23-24).

Oplæsning (Aoede) og sange. NB: Gemini-stemmemodellen har en grænse på 100 forespørgsler pr. døgn (Tier 1); gen_jul.py venter og prøver igen ved 429.

```
python3 build/gen_jul.py julekalender/afsnit <wav-mappe> jul04
python3 build/gen_jul_sange.py <sang-mappe> julNN_sang
```
Bygning: som ovenfor, med `LYDSPOR_JULWAV=<wav-mappe>` (mappen med julNN/plan.json og bidderne som wav).
Nye localStorage-nøgler: `lydspor.julintro.v1` (dato for aftenens første julekalender-intro). Eksisterende nøgler er uændrede.

## Afspilleren (ens for alle historier)
- Godnathistorier og julekalender afspilles ens: fuld skærm med billedet, teksten i en boks, der kan foldes sammen, og valgknapper, der altid kan ses (boksen ruller selv ned til valget).
- Godnathistoriernes scenebilleder (2×2-arket `<id>_scenes`) klippes ud i fire hele billeder ved bygningen, så de kan vises i fuld skærm.
- Lyden spiller videre, når man går tilbage i appen. En bjælke nederst viser, hvad der spiller, med pause og luk; tryk på bjælken for at komme tilbage. Ved et valg står der "Tid til at vælge", og ved "Bare lyt" tæller bjælken ned til næste historie.
- Lyd i baggrunden og på låst skærm bruger telefonens mediestyring (Media Session). Om iPhone holder lyden kørende i baggrunden, skal prøves på en rigtig iPhone.
- Netlifys mærke "Powered by Netlify" er en del af gratisplanen og må ikke skjules. Hvis det dækker bjælken, lægger bjælken sig oven over det (CSS-variablen `--nlb`).
