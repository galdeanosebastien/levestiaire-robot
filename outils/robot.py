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
# La FFHB limite le nombre de téléchargements rapprochés (erreur 429). On espace les feuilles et, si elle bloque quand même,
# on attend puis on réessaie ; si elle bloque encore, on s'arrête là sans erreur : les feuilles restantes seront lues au passage suivant.
TEMPO, REPRISES = 2, (30, 90)
def temporaire(e):
    if isinstance(e, urllib.error.HTTPError): return e.code == 429 or e.code >= 500
    return isinstance(e, (urllib.error.URLError, TimeoutError, ConnectionError))
reportees = 0
for n, t in enumerate(todo):
    if n: time.sleep(TEMPO)
    data, err = None, None
    for attente in (0,) + REPRISES:
        if attente:
            ra = getattr(err, 'headers', None) and err.headers.get('Retry-After')
            attente = min(int(ra), 300) if ra and str(ra).isdigit() else attente
            print(t['url'], '→ FFHB occupée (', err, '), nouvel essai dans', attente, 's'); time.sleep(attente)
        try:
            data = read(t['url']); err = None; break
        except Exception as e:
            err = e
            if not temporaire(e): break
    if err is not None:
        if isinstance(err, urllib.error.HTTPError) and err.code == 404:   # feuille pas (encore) publiée : mise de côté sans bloquer les autres
            try: print(t['url'], '→ introuvable, mise de côté', call(APP + '?fdm=push', {'id': t['id'], 'stamp': t['stamp'], 'missing': True}))
            except Exception as e2: print(t['url'], '→ erreur :', e2); ok = False
        elif temporaire(err):
            reportees = len(todo) - n
            print('FFHB indisponible (', err, ') :', reportees, 'feuille(s) reportée(s) au prochain passage'); break
        else:
            print(t['url'], '→ erreur :', err); ok = False
        continue
    try:
        print(t['url'], 'encadrement :', json.dumps([(x['side'], x.get('officials', [])) for x in data['teams']], ensure_ascii=False))
        r = call(APP + '?fdm=push', {'id': t['id'], 'stamp': t['stamp'], 'data': data})
        print(t['url'], '→', json.dumps(r, ensure_ascii=False))
    except Exception as e:
        print(t['url'], '→ erreur :', e); ok = False
if reportees: print('::notice::' + str(reportees) + ' feuille(s) reportée(s) : la FFHB limitait les téléchargements')
sys.exit(0 if ok else 1)
