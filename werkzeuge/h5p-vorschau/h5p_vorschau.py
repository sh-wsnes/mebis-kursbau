# -*- coding: utf-8 -*-
"""H5P-Vorschau ohne Lernplattform/Moodle (Beitrag zu mebis-kursbau, MIT-Lizenz wie das Repo).

Aufruf:
  py -3 h5p_vorschau.py                 -> alle .h5p aus 01 Inbox und 01 Outbox
  py -3 h5p_vorschau.py PFAD [PFAD ...] -> nur diese .h5p/.mbz-Dateien oder Ordner
  Option --port 8766, --kein-server (nur aufbereiten)

Ablauf:
  1. Bibliotheken: Jede .h5p mit eingebauten Bibliotheken (z. B. Exporte von h5p.org)
     fuellt den Pool bibliotheken/ auf. Inhalts-Pakete ohne Bibliotheken
     (eigene Bauten) bedienen sich dort.
  2. Jedes Paket wird nach inhalte/<id>/ entpackt. Die Bibliotheksversionen in
     h5p.json und content.json werden auf die im Pool vorhandenen umgeschrieben
     (gleiche Hauptversion bevorzugt). Abweichungen und fehlende Bibliotheken
     zeigt die Vorschau an.
  3. .mbz: H5P-Aktivitaeten (hvp) werden aus hvp.xml + files.xml rekonstruiert.
  4. liste.json + http.server -> index.html spielt mit h5p-standalone ab.
"""
import sys, os, re, json, shutil, zipfile, tarfile, hashlib, argparse, io
import xml.etree.ElementTree as ET
from pathlib import Path

HIER = Path(__file__).resolve().parent
POOL = HIER / 'bibliotheken'
INHALTE = HIER / 'inhalte'
STANDARD = []                                   # ohne Angabe nichts: Pfade (.h5p, .mbz oder Ordner) auf der Kommandozeile uebergeben
POOL_QUELLEN = [HIER / 'quellen']                # hier .h5p-Pakete mit Bibliotheken ablegen (z. B. Exporte von h5p.org); sie fuellen den Pool

# Bibliotheken, die nur neuere Lernplattform-Versionen kennen (DragQuestion 1.15) und die
# aeltere Version aus dem H5P-Hub schlicht ignoriert -> kein Hinweis noetig
NUR_BYCS = {'H5P.DragQuestionDropzone'}

LIB_RE = re.compile(r'("library"\s*:\s*")([A-Za-z0-9_.]+) (\d+)\.(\d+)(")')


# ------------------------------------------------------------------ Pool
def pool_aus_zip(z):
    """Bibliotheksordner (Name-Major.Minor/library.json) einer .h5p in den Pool kopieren."""
    neu = 0
    ordner = {n.split('/')[0] for n in z.namelist() if n.count('/') == 1 and n.endswith('/library.json')}
    for o in ordner:
        ziel = POOL / o
        if (ziel / 'library.json').exists():
            continue
        for n in z.namelist():
            if n.startswith(o + '/') and not n.endswith('/'):
                p = ziel / n[len(o) + 1:]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(z.read(n))
        neu += 1
    return neu


def pool_index():
    idx = {}
    for d in POOL.iterdir() if POOL.exists() else []:
        if not (d / 'library.json').exists():
            continue
        m = re.match(r'(.+)-(\d+)\.(\d+)$', d.name)
        if m:
            idx.setdefault(m.group(1), []).append((int(m.group(2)), int(m.group(3))))
    return idx


def aufloesen(idx, name, major, minor):
    """Beste vorhandene Version: exakt > gleiche Hauptversion (naechste) > hoechste."""
    v = idx.get(name)
    if not v:
        return None
    if (major, minor) in v:
        return (major, minor)
    gleich = [x for x in v if x[0] == major]
    if gleich:
        return min(gleich, key=lambda x: (abs(x[1] - minor), -x[1]))
    return max(v)


# ------------------------------------------------------------------ Pakete
def bereite_auf(pid, h5p, content_text, dateien, quelle, gruppe, idx):
    """h5p.json (dict), content.json (str), dateien {pfad_in_content: bytes}."""
    ziel = INHALTE / pid
    if ziel.exists():
        shutil.rmtree(ziel)
    (ziel / 'content').mkdir(parents=True)
    hinweise, fehlt = [], []

    # Alle verwendeten Bibliotheken: h5p.json + Unterinhalte in content.json
    benoetigt = {}
    for d in h5p.get('preloadedDependencies', []):
        benoetigt[d['machineName']] = (int(d['majorVersion']), int(d['minorVersion']))
    for m in LIB_RE.finditer(content_text):
        benoetigt.setdefault(m.group(2), (int(m.group(3)), int(m.group(4))))
    ersetzt = {}
    deps = []
    for name, (ma, mi) in benoetigt.items():
        r = aufloesen(idx, name, ma, mi)
        if r is None:
            if name in NUR_BYCS:
                continue
            if name == h5p['mainLibrary']:
                fehlt.append('%s %d.%d' % (name, ma, mi))
            else:  # Unterinhalt: Rest der Uebung laeuft trotzdem
                hinweise.append('%s %d.%d fehlt (Teil der Übung wird nicht angezeigt)' % (name, ma, mi))
            continue
        if r != (ma, mi):
            ersetzt[name] = r
            hinweise.append('%s %d.%d → %d.%d' % (name, ma, mi, r[0], r[1]))
        deps.append({'machineName': name, 'majorVersion': r[0], 'minorVersion': r[1]})
    # Hauptbibliothek zuerst
    deps.sort(key=lambda d: d['machineName'] != h5p['mainLibrary'])
    h5p = dict(h5p, preloadedDependencies=deps)

    def ersetze(m):
        n = m.group(2)
        if n in ersetzt:
            return '%s%s %d.%d%s' % (m.group(1), n, ersetzt[n][0], ersetzt[n][1], m.group(5))
        return m.group(0)
    content_text = LIB_RE.sub(ersetze, content_text)

    (ziel / 'h5p.json').write_text(json.dumps(h5p, ensure_ascii=False), encoding='utf-8')
    (ziel / 'content' / 'content.json').write_text(content_text, encoding='utf-8')
    for pfad, daten in dateien.items():
        p = ziel / 'content' / pfad
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(daten)
    haupt = next((d for d in deps if d['machineName'] == h5p['mainLibrary']), None)
    return {'id': pid, 'titel': h5p.get('title') or Path(quelle).stem, 'typ': h5p['mainLibrary'],
            'version': '%d.%d' % (haupt['majorVersion'], haupt['minorVersion']) if haupt else '',
            'quelle': str(quelle), 'gruppe': gruppe, 'ersetzt': hinweise, 'fehlt': fehlt}


def pid_von(*teile):
    return hashlib.md5('|'.join(map(str, teile)).encode('utf-8')).hexdigest()[:12]


def lies_h5p(pfad, gruppe, idx_holen):
    z = zipfile.ZipFile(pfad)
    neu = pool_aus_zip(z)
    h5p = json.loads(z.read('h5p.json').decode('utf-8-sig'))
    content = z.read('content/content.json').decode('utf-8-sig')
    dateien = {n[len('content/'):]: z.read(n) for n in z.namelist()
               if n.startswith('content/') and not n.endswith('/') and n != 'content/content.json'}
    return neu, [bereite_auf(pid_von(pfad), h5p, content, dateien, pfad, gruppe, idx_holen(neu))]


def lies_mbz(pfad, gruppe, idx_holen):
    """H5P-Aktivitaeten (mod_hvp) einer Moodle-Sicherung."""
    with open(pfad, 'rb') as f:
        kopf = f.read(2)
    t = tarfile.open(pfad, 'r:gz' if kopf == b'\x1f\x8b' else 'r:')
    mitglieder = {m.name: m for m in t.getmembers()}
    lies = lambda n: t.extractfile(mitglieder[n]).read()
    # Dateien je Kontext
    dateien_ctx = {}
    if 'files.xml' in mitglieder:
        for f in ET.fromstring(lies('files.xml')).findall('file'):
            if f.findtext('component') != 'mod_hvp' or f.findtext('filearea') != 'content':
                continue
            name = f.findtext('filename')
            if name == '.':
                continue
            h = f.findtext('contenthash')
            n = 'files/%s/%s' % (h[:2], h)
            if n in mitglieder:
                rel = (f.findtext('filepath') or '/').strip('/')
                dateien_ctx.setdefault(f.findtext('contextid'), {})[(rel + '/' if rel else '') + name] = lies(n)
    # Abschnittsnamen
    abschnitte = {}
    for n in mitglieder:
        if re.match(r'sections/section_\d+/section\.xml$', n):
            s = ET.fromstring(lies(n))
            abschnitte[s.get('id')] = (s.findtext('name') or '').strip() or 'Abschnitt %s' % s.findtext('number')
    erg = []
    akt = sorted({n.split('/')[1] for n in mitglieder if n.startswith('activities/hvp_') and n.endswith('/hvp.xml')},
                 key=lambda s: int(s.split('_')[1]))
    for a in akt:
        root = ET.fromstring(lies('activities/%s/hvp.xml' % a))
        h = root.find('hvp')
        mod = ET.fromstring(lies('activities/%s/module.xml' % a))
        abschnitt = abschnitte.get(mod.findtext('sectionid'), '')
        name = h.findtext('name')
        lib = h.findtext('machine_name')
        h5p = {'title': name, 'language': 'de', 'mainLibrary': lib, 'embedTypes': ['iframe'],
               'preloadedDependencies': [{'machineName': lib, 'majorVersion': int(h.findtext('major_version')),
                                          'minorVersion': int(h.findtext('minor_version'))}]}
        content = h.findtext('json_content') or '{}'
        g = gruppe + (' › ' + abschnitt if abschnitt else '')
        e = bereite_auf(pid_von(pfad, a), h5p, content, dateien_ctx.get(root.get('contextid'), {}),
                        pfad, g, idx_holen(0))
        e['aktivitaet'] = a
        erg.append(e)
    return 0, erg


def kopiere_laufzeit(ziel, eintraege):
    """Player, spieler.html und nur die benoetigten Bibliotheken nach ziel kopieren
    (fuer eingebettete Vorschauen, z. B. die mbz-Kursvorschau)."""
    ziel = Path(ziel)
    shutil.copytree(HIER / 'player', ziel / 'player', dirs_exist_ok=True)
    shutil.copy2(HIER / 'spieler.html', ziel / 'spieler.html')
    offen, fertig = [], set()
    for e in eintraege:
        h = json.loads((INHALTE / e['id'] / 'h5p.json').read_text(encoding='utf-8'))
        offen += ['%s-%d.%d' % (d['machineName'], d['majorVersion'], d['minorVersion'])
                  for d in h['preloadedDependencies']]
    while offen:
        o = offen.pop()
        if o in fertig or not (POOL / o / 'library.json').exists():
            continue
        fertig.add(o)
        lib = json.loads((POOL / o / 'library.json').read_text(encoding='utf-8-sig'))
        offen += ['%s-%d.%d' % (d['machineName'], d['majorVersion'], d['minorVersion'])
                  for d in lib.get('preloadedDependencies', [])]
        shutil.copytree(POOL / o, ziel / 'bibliotheken' / o, dirs_exist_ok=True)
    return len(fertig)


# ------------------------------------------------------------------ Hauptteil
def sammle(pfade):
    liste = []
    for p in pfade:
        p = Path(p)
        if p.is_dir():
            for f in sorted(p.rglob('*.h5p')):
                liste.append((f, p))
        elif p.suffix.lower() in ('.h5p', '.mbz') and p.exists():
            liste.append((p, p.parent))
    return liste


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pfade', nargs='*')
    ap.add_argument('--port', type=int, default=8766)
    ap.add_argument('--kein-server', action='store_true')
    a = ap.parse_args()

    POOL.mkdir(exist_ok=True)
    # Pool aus den h5p.org-Downloads fuellen (einmalig, danach bleibt er)
    for q in POOL_QUELLEN:
        for f in sorted(q.glob('*.h5p')) if q.exists() else []:
            try:
                pool_aus_zip(zipfile.ZipFile(f))
            except zipfile.BadZipFile:
                pass
    # Pakete mit Bibliotheken zuerst in den Pool, dann aufbereiten
    pfade = a.pfade or [str(p) for p in STANDARD]
    if not pfade:
        ap.error('Bitte mindestens eine .h5p- oder .mbz-Datei bzw. einen Ordner angeben.')
    dateien = sammle(pfade)
    for f, _ in dateien:
        if f.suffix.lower() == '.h5p':
            try:
                pool_aus_zip(zipfile.ZipFile(f))
            except zipfile.BadZipFile:
                pass
    idx = pool_index()

    if INHALTE.exists():
        shutil.rmtree(INHALTE)
    INHALTE.mkdir()
    eintraege = []
    for f, basis in dateien:
        try:
            teile = []
            for t in f.parent.relative_to(basis).parts:
                # Einzelordner je Uebung ("07 Virtual Tour") und "H5Ps" nicht als eigene Gruppe
                if t == 'H5Ps' or re.match(r'\d\d ', t):
                    break
                teile.append(t)
            gruppe = ' › '.join(teile) or basis.name
        except ValueError:
            gruppe = f.parent.name
        try:
            if f.suffix.lower() == '.mbz':
                _, e = lies_mbz(f, f.stem, lambda n: idx)
            else:
                _, e = lies_h5p(f, gruppe, lambda n: idx)
            eintraege += e
        except Exception as ex:  # defektes Paket: anzeigen statt abbrechen
            eintraege.append({'id': pid_von(f), 'titel': f.stem, 'typ': '?', 'version': '', 'quelle': str(f),
                              'gruppe': gruppe, 'ersetzt': [], 'fehlt': ['Paket nicht lesbar: %s' % ex]})
    (HIER / 'liste.json').write_text(json.dumps(eintraege, ensure_ascii=False, indent=1), encoding='utf-8')

    ok = sum(1 for e in eintraege if not e['fehlt'])
    print('%d H5P-Inhalte aufbereitet, %d abspielbar, %d mit fehlender Bibliothek.' % (len(eintraege), ok, len(eintraege) - ok))
    fehl = sorted({x for e in eintraege for x in e['fehlt']})
    if fehl:
        print('Fehlende Bibliotheken:', ', '.join(fehl))
    print('Bibliotheks-Pool:', len(list(POOL.iterdir())), 'Ordner')
    if a.kein_server:
        return
    import http.server, socketserver, functools, webbrowser, threading
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(HIER))
    handler.log_message = lambda *x: None
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(('127.0.0.1', a.port), handler) as srv:
        url = 'http://localhost:%d/' % a.port
        print('Vorschau laeuft auf', url, '- zum Beenden Fenster schliessen.')
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
        srv.serve_forever()


if __name__ == '__main__':
    main()
