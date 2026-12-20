# Lit une feuille de match FFHB (PDF) : joueurs (buts, 7 m, tirs, arrêts, avertissements, 2 min, disqualif.), encadrement (officiels) et déroulé du match.
import io, re, json, sys, urllib.request
import pdfplumber
from pypdf import PdfReader

COLS = ['buts', 'sept_m', 'tirs', 'arrets', 'av', 'deux_min', 'dis']
HEAD = {'Buts': 'buts', '7m': 'sept_m', 'Tirs': 'tirs', 'Arrets': 'arrets', 'Av.': 'av', "2'": 'deux_min', 'Dis': 'dis'}

def lines_of(page):
    # regroupe les mots par ligne : un mot appartient à la ligne commencée moins de 7 pt plus haut
    # (sur les anciennes feuilles, le nom du responsable est légèrement décalé sous « Officiel Resp »)
    rows = []
    for w in sorted(page.extract_words(keep_blank_chars=False, use_text_flow=False, x_tolerance=1.5), key=lambda w: w['top']):
        if rows and w['top'] - rows[-1][0] <= 7: rows[-1][1].append(w)
        else: rows.append([w['top'], [w]])
    return [sorted(v, key=lambda w: w['x0']) for t, v in rows]

def parse_players(page):
    teams, cur, cols = [], None, None
    for ws in lines_of(page):
        ws = [w for w in ws if w['x0'] >= 60]  # la marge gauche contient du texte vertical (nom du club)
        if not ws: continue
        txt = ' '.join(w['text'] for w in ws)
        # le premier tableau est l'équipe qui reçoit, le second l'équipe visiteuse
        if 'Licence' in txt and 'Buts' in txt:
            cur = {'side': 'home' if not teams else 'away', 'players': []}
            teams.append(cur)
            cols = {HEAD[w['text']]: (w['x0'] + w['x1']) / 2 for w in ws if w['text'] in HEAD}
            continue
        if not cur or not cols: continue
        lic = next((i for i, w in enumerate(ws) if re.fullmatch(r'\d{13}', w['text'])), None)
        if lic is None: continue
        head = [w['text'] for w in ws[:lic]]
        # encadrement de l'équipe : « Officiel Resp. A NOM Prénom licence » (A = responsable, le coach)
        if head and head[0] == 'Officiel':
            h = [x for x in head[1:] if x not in ('Resp.', 'Resp')]
            role = next((x for x in h[:2] if re.fullmatch(r'[A-D]', x)), '')
            parts = [x for i, x in enumerate(h) if not (i < 2 and x == role)] if role else h
            full = re.sub(r'\s*\(N[ée]\.e [^)]*\)', '', ' '.join(parts)).strip()
            usage = None
            if ' - ' in full: full, usage = [x.strip() for x in full.split(' - ', 1)]  # « NOM prénom - NOM D'USAGE »
            names = full.split(' ')
            nom = ' '.join(x for x in names if x.isupper() or x == '-'); prenom = ' '.join(x for x in names if not x.isupper())
            if usage and usage.isupper(): nom = usage
            if nom: cur.setdefault('officials', []).append({'role': role, 'nom': nom, 'prenom': prenom})
            continue
        capt = bool(head) and head[0] == 'X'
        if capt: head = head[1:]
        if not head or not head[0].isdigit(): continue
        num = int(head[0]); names = ' '.join(head[1:])
        names = re.sub(r'\s*\(N[ée]\.e [^)]*\)', '', names).strip()
        parts = names.split(' ')
        nom = ' '.join(p for p in parts if p.isupper() or p in ('-',))
        prenom = ' '.join(p for p in parts if not p.isupper())
        stats = {c: None for c in COLS}
        for w in ws[lic + 1:]:
            x = (w['x0'] + w['x1']) / 2
            c = min(cols, key=lambda k: abs(cols[k] - x))
            if abs(cols[c] - x) > 14: continue
            v = w['text']
            stats[c] = 1 if v == 'X' else (int(v) if v.isdigit() else None)
        cur['players'].append({'numero': num, 'nom': nom, 'prenom': prenom, 'capitaine': capt, **stats})
    return teams

ACTIONS = ('Entrée Gardien', 'Sortie Gardien', "Temps Mort d'Equipe", 'Temps mort', 'Temps Mort', 'Avertissement', 'Disqualification', '2MN', '2 minutes', 'But 7m', 'Tir 7m', 'Arrêt 7m', 'But', 'Tir', 'Arrêt', 'Carton')

def parse_events(text):
    ev, period, last = [], 0, None
    lines = [l.strip() for l in text.split('\n')]
    for i, l in enumerate(lines):
        m = re.match(r'PERIODE\s+(\d)', l)
        if m: period = int(m.group(1)); continue
        # ancien format (2025-26) : tout sur une ligne, « 01:33 00 - 02 But 7m JV N°6 VAUDE nohlan - VAUDE »
        m = re.match(r'^(\d{1,3}):(\d{2})\s+(\d+)\s*-\s*(\d+)\s+(\S.*)$', l)
        if m and period:
            a = re.sub(r'\s*\(N[ée]\.e [^)]*\)', '', m.group(5))
            ev.append({'periode': period, 't': int(m.group(1)) * 60 + int(m.group(2)), 'home': int(m.group(3)), 'away': int(m.group(4)), 'action': '', 'joueur': ''})
            for k in ACTIONS:
                if a.startswith(k):
                    j = re.sub(r'^J[RV]\s+N°\s*\d+\s+', '', a[len(k):].strip())
                    j = re.sub(r'\s+-\s+.*$', '', j)  # « NOM prénom - NOM D'USAGE »
                    ev[-1]['action'] = k.lower(); ev[-1]['joueur'] = j.strip(); break
            else:
                ev[-1]['action'] = a
            last = None; continue
        m = re.match(r'^(\d{1,3}):(\d{2})\s+(\d+)\s*-\s*(\d+)$', l)
        if m and period:
            last = {'periode': period, 't': int(m.group(1)) * 60 + int(m.group(2)), 'home': int(m.group(3)), 'away': int(m.group(4)), 'action': '', 'joueur': ''}
            ev.append(last); continue
        if last is not None and l and not last['action']:
            a = re.sub(r'\s*\(N[ée]\.e [^)]*\)', '', l)
            for k in ACTIONS:
                if a.startswith(k):
                    last['action'] = k.lower(); last['joueur'] = a[len(k):].strip(); break
            else:
                last['action'] = a
    return ev

def read(url):
    data = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=40).read()
    with pdfplumber.open(io.BytesIO(data), password='') as pdf:
        teams = parse_players(pdf.pages[0])
        # aide au diagnostic : si l'encadrement n'a pas été trouvé, on garde les lignes qui en parlent
        ws0 = pdf.pages[0].extract_words(keep_blank_chars=False, use_text_flow=False, x_tolerance=1.5)
        rt = [w['top'] for w in ws0 if w['text'].startswith('Resp')]
        resp_words = [[w['text'], round(w['x0']), round(w['top'])] for w in ws0 if any(-14 <= w['top'] - t <= 22 for t in rt)][:80]
        off_lines = [l for l in (pdf.pages[0].extract_text() or '').split('\n') if re.search(r'fficiel|Resp|ntra[iî]n|Respons', l)][:12]
    r = PdfReader(io.BytesIO(data))
    if r.is_encrypted: r.decrypt('')
    text = '\n'.join((p.extract_text() or '') for p in r.pages[1:])
    ev = parse_events(text)
    # temps depuis le début du match (la 2e période peut repartir de 0)
    p1 = [e['t'] for e in ev if e['periode'] == 1]
    p2 = [e['t'] for e in ev if e['periode'] == 2]
    off = 0
    if p1 and p2 and min(p2) < max(p1): off = ((max(p1) + 59) // 60) * 60
    for e in ev: e['t_match'] = e['t'] + (off if e['periode'] == 2 else 0)
    # durée d'une mi-temps : 20 min en U13, 25 ou 30 dans d'autres catégories
    mi = off or ((min(p2) // 60) * 60 if p2 else 20 * 60)
    # aide au diagnostic : début du texte des pages suivantes quand le déroulé n'a pas été reconnu
    ev_lines = [] if ev else [l for l in text.split('\n') if l.strip()][:40]
    return {'teams': teams, 'events': ev, 'mi_temps': mi, 'off_lines': off_lines, 'resp_words': resp_words, 'ev_lines': ev_lines, 'pages': len(r.pages)}

if __name__ == '__main__':
    print(json.dumps(read(sys.argv[1]), ensure_ascii=False, indent=None if len(sys.argv) < 3 else 1))
