# Lydspor – godnathistorier med valg

Selvstændig app (én HTML-fil) med 8 interaktive godnathistorier. Hver historie har 7 lydstykker: start, A/B og fire slutninger.

## Indhold
- `tekster/` – historierne opdelt til oplæsning, `manifest.json`, `stil.txt` pr. historie og det oprindelige `lav_lyd.py`.
- `build/gen_audio.py` – laver lyd med Gemini TTS (`gemini-3.8-flash-tts`). Hver historie har sin egen oplæser og en rigsdansk-instruktion.
- `build/meta.json` – titler, genre, beskrivelse, valgknapper og billedtekster til appen.
- `build/build.py` – samler appen: klipper spørgsmålet ud som separat "valg-lyd", finder afsnitstider ud fra pauser og lægger lyd og billeder ind i HTML-filen.
- `build/placeholder.py` – midlertidige billeder, indtil de rigtige illustrationer er lavet.

App-skabelonen (`Lydspor-Boern.html`, ca. 40 MB med de gamle historier) og de genererede lydfiler ligger ikke i repoet, fordi de er for store.

## Opsætning (cloud-miljøet "Lawrence")
- Skill'en `okooo5km/gemini-tts` installeres af miljøets opsætningsscript i `/root/.agents/skills/gemini-tts`.
- Gemini-nøglen ligger som netværkshemmelighed for `generativelanguage.googleapis.com` med headeren `x-goog-api-key` og uden præfiks. Scripts kører med `GEMINI_API_KEY=dummy`.
- Gratis-nøglen giver lyd med en minutgrænse og ingen billeder.

## Kørsel
```
GEMINI_API_KEY=dummy python3 build/gen_audio.py tekster wav
python3 build/placeholder.py img
python3 build/build.py Lydspor-Boern.html tekster wav img Lydspor.html
```
