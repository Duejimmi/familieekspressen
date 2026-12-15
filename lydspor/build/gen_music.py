"""Musik med Googles Lyria 3. Brug: gen_music.py <ud-mappe>
Laver intro, outro og en blød musik-bund til oplæsningen. Instrumental, ingen sang."""
import json, sys, base64, urllib.request, urllib.error, subprocess
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
URL = 'https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent'
STYLE = ("Instrumental lullaby for a Danish children's bedtime story app. Warm, magical and safe, like the opening of a "
         "classic animated fairy tale. Music box, celesta, soft harp, gentle warm strings and a little felt piano. "
         "Slow 3/4 waltz feel, around 66 bpm, F major. No vocals, no drums, no sudden changes.")
PIECES = {
    'intro': ('lyria-3-clip-preview', STYLE + " About 25 seconds. A short, inviting opening theme that starts with a "
              "twinkling music box, blooms gently into strings and ends softly and openly, as if a story is about to begin."),
    'outro': ('lyria-3-pro-preview', STYLE + " About 60 seconds. A calm goodnight theme that slowly winds down, "
              "getting softer and slower, with the music box alone at the end, fading out completely as the child falls asleep."),
    'bed': ('lyria-3-pro-preview', STYLE + " About 2 minutes. Very soft, sparse background music to play quietly under "
            "spoken narration: gentle harp and celesta arpeggios over a warm string pad, no prominent melody, even "
            "volume throughout, so it loops seamlessly."),
}
for name, (model, prompt) in PIECES.items():
    if (OUT / f'{name}.wav').exists(): continue
    req = urllib.request.Request(URL.format(model), data=json.dumps({'contents': [{'parts': [{'text': prompt}]}]}).encode(),
                                 headers={'Content-Type': 'application/json', 'x-goog-api-key': 'dummy'})
    try:
        d = json.load(urllib.request.urlopen(req, timeout=600))
    except urllib.error.HTTPError as e:
        sys.exit(f'FEJL {name}: {e.code} {e.read().decode()[:300]}')
    part = next(p for p in d['candidates'][0]['content']['parts'] if 'inlineData' in p)
    ext = part['inlineData']['mimeType'].split('/')[-1].replace('mpeg', 'mp3')
    raw = OUT / f'{name}_raw.{ext}'
    raw.write_bytes(base64.b64decode(part['inlineData']['data']))
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(raw), '-ac', '1', '-ar', '24000', str(OUT / f'{name}.wav')], check=True)
    print('ok', name, part['inlineData']['mimeType'], flush=True)
