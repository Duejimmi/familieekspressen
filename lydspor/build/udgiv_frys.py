"""Udgiv en frys-bygning til Netlify uden at røre det, der allerede ligger online.
Brug: python3 -I build/udgiv_frys.py <sitemappe> <livefiles.json> [--kør]
Alle filer, der er online nu, beholdes (samme sha1). Filer i <sitemappe> lægges ovenpå
(index.html, manifest, nye filer/...). Uden --kør vises kun, hvad der ville ske.
Netlify-nøglen indsættes af proxyen; scriptet sender kun 'dummy'."""
import hashlib, json, sys, urllib.request
from pathlib import Path

SITE = 'cae4927a-a875-45ae-9922-8351355cc7f8'  # Lydspor (aldrig Eventyrland)
API = 'https://api.netlify.com/api/v1'
D, LIVE = Path(sys.argv[1]), Path(sys.argv[2])
RUN = '--kør' in sys.argv


def call(method, url, data=None, ctype='application/json'):
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={'Authorization': 'Bearer dummy', 'Content-Type': ctype})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read() or b'{}')


live = {f['path']: f['sha'] for f in json.loads(LIVE.read_text(encoding='utf-8'))}
local = {'/' + str(p.relative_to(D)).replace('\\', '/'): p for p in sorted(D.rglob('*')) if p.is_file()}
sha = {k: hashlib.sha1(p.read_bytes()).hexdigest() for k, p in local.items()}
files = {**live, **sha}
changed = [k for k in sha if live.get(k) != sha[k]]
print(f'online: {len(live)} filer · i alt efter udgivelse: {len(files)} · nye/ændrede: {len(changed)}')
for k in changed: print('  ', 'ny  ' if k not in live else 'ændr', k)
assert set(live) <= set(files), 'ingen filer må forsvinde'
if not RUN: sys.exit('(prøvekørsel – tilføj --kør for at udgive)')
dep = call('POST', f'{API}/sites/{SITE}/deploys', json.dumps({'files': files}).encode())
need = set(dep.get('required', []))
for k, p in local.items():
    if sha[k] in need:
        call('PUT', f"{API}/deploys/{dep['id']}/files{k}", p.read_bytes(), 'application/octet-stream')
        need.discard(sha[k]); print('  sendt', k)
assert not need, f'mangler at sende {len(need)} filer'
print('udgivet', dep['id'], dep.get('ssl_url') or dep.get('deploy_ssl_url'))
