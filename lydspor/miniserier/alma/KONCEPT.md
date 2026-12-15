# Alma og Skovens Hjælpeklokke: koncept

Miniserie til Vera (6 år). Det er legehistorier til dagtimerne, ikke godnathistorier: Vera sidder selv og vælger.

## Idé

Alma (6 år, opdigtet) er på sommerferie hos mormor i et lille rødt hus ved skoven. I skuret finder hun en gammel messingklokke. Med klokken kan hun tale med skovens dyr, og den ringer, når nogen har brug for hjælp. Den lille markmus **Pjuske** (med agernhat og bøgebladstaske) bliver hendes makker.

- **Rød tråd:** Om tre dage er der Måneskinsfest, men festlanternen er væk. Hvert dyr, Alma hjælper, giver hende en lille gave, som hun får brug for i finalen.
- **Omkvæd:** »Pling-plong, klokken ringer. Hvem har brug for hjælp i dag?«
- **Alma hjælper med omtanke, mod og venlighed, ikke med magi.**
- **Mormors hemmelighed:** Hun var selv skovens hjælper, da hun var lille. Det bliver afsløret i finalen.
- Der er humor i hvert afsnit: sneglen, der kun tænker på salat, og Pjuske, der ikke kan tælle.

## Form

- 4 afsnit. Hver vej igennem et afsnit varer 5–6 min (ca. 800 ord).
- Hvert afsnit: start → **valg 1** → 2 veje → **valg 2** → 4 slutninger → fælles afslutning (`<videre slut>`). Den røde tråd hænger derfor sammen, uanset hvad man vælger.
- Fortæller: Aoede, med samme stil som julekalenderen, men lidt mere livlig.
- Billeder: 15 pr. afsnit (afsnit 1 har også seriens forside), og hver vej viser ca. 9 billeder. I alt 59 plus figurark, fordelt på 4 pakker. Stil: figurark variant 3 »gyldent lys« (`billeder/alma_figurer.png`).
- Manus i samme format som julekalenderen (`=== del ===`, `<valg>`, `<videre>`, `<billede>`).

## Afsnit

1. **Klokken i skuret** ✍️ (`afsnit/alma01.txt`): Alma finder klokken og møder Pjuske. Egernet Ebbe har glemt, hvor han gemte sine nødder.
   - Valg 1: spørg dyrene / Pjuske snuser.
   - Valg 2: sten eller stub / bakke eller bæk.
   - Gave: en fløjtenød. Uglen fortæller om den forsvundne lanterne.
2. **Ællingen der ikke turde** ✍️ (`afsnit/alma02.txt`): Ællingen Dunne tør ikke svømme. Alma fortæller, at hun selv er bange for mørke.
   - Valg 1: bladbåd / vandhul.
   - Valg 2: puste eller trække med græsstrå / frøens svømmetime eller Alma vader ud.
   - Gave: en andefjer. Ved søen finder de grævlingespor og et stykke rødt glas fra lanternen.
3. **Grævlingens briller** ✍️ (`afsnit/alma03.txt`): Den gamle grævling Gustav virker sur, men han er ked af det. Hans briller er gået i stykker, og han tabte selv lanternen.
   - Valg 1: lav nye briller / vær hans øjne.
   - Valg 2: mormors skur (mormor giver sine gamle briller, et hint) eller dugdråber / Ebbes fløjtenød eller andefjeren.
   - Gave: en glimtesten. Lanternen er fundet, men skal tændes med noget, der lyser af sig selv.
4. **Måneskinsfesten** ✍️ (`afsnit/alma04.txt`): Mormor går med i skoven.
   - Valg 1: ildfluer / månens lys.
   - Valg 2: synge eller glimtestenen / sejle på søen eller op i det højeste træ.
   - Fire forskellige fester. Uglen genkender »lille Inger«, og mormors hemmelighed bliver afsløret.

## Status

- 15/12: koncept, manus til afsnit 1 og billedpakke 1 skrevet. Venter på Jimmis rettelser og billeder fra ChatGPT.
- 15/12: figurark valgt (variant 3). Manus til afsnit 2–4 og billedpakke 2–4 skrevet. Hver vej varer ca. 5–5,5 min.
- Bemærk: Gustavs historie er ændret i forhold til planen. Han tabte selv lanternen, og ingen stjal den. Gaverne er fløjtenød, andefjer og glimtesten, og alle bruges i afsnit 3–4. Mormor hed »lille Inger«, og hendes musveninde Pjuskine var Pjuskes oldemor.
- Næste skridt: Jimmi læser manus og laver billederne. Derefter indtaling, ny serie-sektion i `build.py` (på samme mønster som `julBooks`, julekalenderen røres ikke), test og udgivelse.
- 15/12: **Udgivet.** Alle 4 afsnit er online under Serier → Alma → Sæson 1 med 59 billeder fra ChatGPT. Afsnit 1 er indtalt med den fulde model, afsnit 2–4 med Lite (Jimmis valg). Alle bidder er lyttet igennem af Gemini: 10/10, intet mangler. Lyd-backup ligger i `lyd/`.
- Senere: Afsnit 2–4 kan tages om med den fulde model via Batch (`TTS_BATCH=1`). En første Batch-prøve havde dog fejl i 4 af 33 bidder, bl.a. hvor instruksen blev læst op. Lyt efter med `tjek_lyd.py`, før de tages i brug.
