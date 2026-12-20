# Robot du Vestiaire : 1) demande à l'app de relire la FFHB, 2) lit les feuilles de match PDF des matchs du PCHB
# (stats détaillées et déroulé du match) et les envoie à l'app, qui les vérifie avant de les enregistrer.
import json, sys, time, urllib.request, urllib.error
sys.path.insert(0, 'outils')
from fdm import read

APP = 'https://www.levestiairepchb.fr/cron.php'

def call(url, data=None, timeout=170):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers={'Content-Type': 'application/json', 'User-Agent': 'levestiaire-robot'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or '{}')

ok = True
for i in range(3):
    try:
        print('Synchro FFHB :', json.dumps(call(APP), ensure_ascii=False)); break
    except Exception as e:
        print('Synchro, essai', i + 1, ':', e); time.sleep(20)
else:
    ok = False

try:
    todo = call(APP + '?fdm=todo').get('todo', [])
except Exception as e:
    print('Liste des feuilles impossible :', e); todo = []; ok = False
print(len(todo), 'feuille(s) de match à lire')
for t in todo:
    try:
        data = read(t['url'])
        print(t['url'], 'encadrement :', json.dumps([(x['side'], x.get('officials', [])) for x in data['teams']], ensure_ascii=False), '| lignes :', json.dumps(data.get('off_lines', []), ensure_ascii=False))
        print(t['url'], 'mots autour de Resp :', json.dumps(data.get('resp_words', []), ensure_ascii=False))
        if not data['events']: print(t['url'], 'déroulé non reconnu (', data.get('pages'), 'pages) :', json.dumps(data.get('ev_lines', []), ensure_ascii=False))
        print(t['url'], 'tirs lus :', sum(1 for x in data['teams'] for p in x['players'] if p.get('tirs') is not None), '/', sum(len(x['players']) for x in data['teams']))
        r = call(APP + '?fdm=push', {'id': t['id'], 'stamp': t['stamp'], 'data': data})
        print(t['url'], '→', json.dumps(r, ensure_ascii=False))
    except urllib.error.HTTPError as e:
        if e.code == 404:  # feuille pas (encore) publiée par la FFHB : on la met de côté sans bloquer les autres
            try: print(t['url'], '→ introuvable, mise de côté', call(APP + '?fdm=push', {'id': t['id'], 'stamp': t['stamp'], 'missing': True}))
            except Exception as e2: print(t['url'], '→ erreur :', e2); ok = False
        else:
            print(t['url'], '→ erreur :', e); ok = False
    except Exception as e:
        print(t['url'], '→ erreur :', e); ok = False
sys.exit(0 if ok else 1)
