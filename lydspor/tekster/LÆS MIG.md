# Lydspor – tekstfiler til oplæsning

8 historier × 7 lydstykker = 56 tekstfiler, renset til oplæsning:
ingen overskrifter eller pile, og [pause] er skiftet ud med `<short pause>`.
Valgspørgsmålet ligger til sidst i filerne `start`, `A` og `B`, så barnet hører spørgsmålet lige efter historien.

## Mapper og filer

- `01_maanen/` … `08_karla/` – én mappe pr. historie
  - `*_start.txt` → slutter med valg 1 (A eller B)
  - `*_A.txt` / `*_B.txt` → slutter med valg 2
  - `*_A1.txt`, `*_A2.txt`, `*_B1.txt`, `*_B2.txt` → de fire slutninger
  - `stil.txt` → stemme- og tempoinstruktion til netop den historie
- `manifest.json` – hele strukturen (titler, valg, filnavne) til appen
- `lav_lyd.py` – laver alle lydfilerne på én gang

## Sådan laver du lyden

1. Installér skill'en (én gang): skriv i Claude Code
   *"Installér skill'en okooo5km/gemini-tts globalt"*
2. Gem din Gemini API-nøgle (én gang), i din egen terminal:
   - Mac: `python3 ~/.agents/skills/gemini-tts/scripts/tts.py configure`
   - Windows: `py -3 -X utf8 "$HOME/.agents/skills/gemini-tts/scripts/tts.py" configure`
3. Test én historie først, fra denne mappe:
   - Mac: `python3 lav_lyd.py --kun 01_maanen`
   - Windows: `py -3 -X utf8 lav_lyd.py --kun 01_maanen`
4. Lyt. Er du tilfreds, så kør uden `--kun` for at lave resten.

Vil du prøve en anden stemme: tilføj fx `--stemme Aoede`. Slet de gamle WAV-filer først, ellers springes de over.

Eller lad Claude Code gøre det: *"Kør lav_lyd.py i denne mappe for 01_maanen og fortæl mig, hvordan det gik."*

Indsæt aldrig API-nøglen i en chat.
