"""Hent det, der er online nu, som grundlag for en frys-bygning.
Brug: python3 -I build/hent_live.py <udmappe>
Skriver <udmappe>/live.html (den aktuelle index.html) og <udmappe>/livefiles.json (alle filer med sha1).
Netlify-nøglen indsættes af proxyen; scriptet sender kun 'dummy'."""
import json, sys, urllib.request
from pathlib import Path

SITE = 'cae4927a-a875-45ae-9922-8351355cc7f8'  # Lydspor (aldrig Eventyrland)
API = f'https://api.netlify.com/api/v1/sites/{SITE}'
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)


def get(url):
    req = urllib.request.Request(url, headers={'Authorization': 'Bearer dummy'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


files = json.loads(get(f'{API}/files'))
(OUT / 'livefiles.json').write_text(json.dumps(files, indent=1), encoding='utf-8')
site = json.loads(get(API))
html = get(site['ssl_url'].rstrip('/') + '/index.html').decode('utf-8')
(OUT / 'live.html').write_text(html, encoding='utf-8')
print('hentet', len(files), 'filer og index.html', len(html) // 1024, 'KB fra', site['ssl_url'])
