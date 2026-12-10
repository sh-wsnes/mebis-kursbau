# -*- coding: utf-8 -*-
"""Prueft H5P-Inhalte gegen die semantics.json der Bibliotheken und sucht uebrig gebliebene englische Beschriftungen.
Beitrag zu mebis-kursbau (MIT-Lizenz wie das Repo). Nur Python 3, keine weiteren Pakete.

Aufruf:
  python3 h5p_pruefen.py [--semantik QUELLE ...] ZIEL [ZIEL ...]

  ZIEL     eine .h5p-Datei, eine Muster-JSON aus module/h5p/muster/ (Felder "bibliothek" und "inhalt") oder ein Ordner
           (dann werden alle .h5p und alle *.json darin geprueft).
  QUELLE   Woher die Feldbeschreibungen (semantics.json) kommen: ein .h5p-Paket MIT Bibliotheken (z. B. Export von h5p.org),
           ein Ordner mit Bibliotheksordnern wie "H5P.Blanks-1.14/semantics.json" oder eine einzelne semantics.json
           (dann Dateiname = Bibliotheksname, z. B. H5P.Blanks.json). Ohne Quelle laufen nur die Dateiprueifung und die Englisch-Suche.

Was geprueft wird: unbekannte Felder, fehlende Pflichtfelder, falsche Typen (Zahl, Wahrheitswert, Auswahl), nicht erlaubte
Unterbibliotheken, Dateien, die im Inhalt stehen, aber im Paket oder in "dateien" fehlen.
Bekannte Fehlalarme: flach gespeicherte Ein-Feld-Gruppen, bewusst leere Bildfelder, Zusatzfelder aus Mustern der Lernplattform.
"""
import sys, os, json, zipfile, glob, re

SEM = {}        # "H5P.Name Major.Minor" -> Felderliste
SEM_NAME = {}   # "H5P.Name" -> Felderliste (irgendeine Version)


def lade_semantik(quelle):
    def merke(name, v, daten):
        SEM['%s %s.%s' % (name, v[0], v[1])] = daten
        SEM_NAME.setdefault(name, daten)
    if os.path.isdir(quelle):
        for p in glob.glob(os.path.join(quelle, '*', 'semantics.json')):
            m = re.match(r'^(H5P[\w.]*)-(\d+)\.(\d+)$', os.path.basename(os.path.dirname(p)))
            if m:
                merke(m.group(1), (m.group(2), m.group(3)), json.load(open(p, encoding='utf-8-sig')))
    elif quelle.lower().endswith('.json'):
        SEM_NAME.setdefault(os.path.basename(quelle)[:-5], json.load(open(quelle, encoding='utf-8-sig')))
    else:
        try:
            z = zipfile.ZipFile(quelle)
        except zipfile.BadZipFile:
            return
        for n in z.namelist():
            m = re.match(r'^(H5P[\w.]*)-(\d+)\.(\d+)/semantics\.json$', n)
            if m:
                merke(m.group(1), (m.group(2), m.group(3)), json.loads(z.read(n).decode('utf-8-sig')))


def sem_for(lib):
    return SEM.get(lib) or SEM_NAME.get(lib.split()[0])


def check(sem_fields, c, pfad, out):
    if not isinstance(c, dict):
        out.append('%s: Gruppe erwartet, gefunden %s' % (pfad, type(c).__name__)); return
    namen = {f['name'] for f in sem_fields}
    for k in c:
        if k not in namen and k not in ('subContentId', 'metadata'):
            out.append('%s: unbekanntes Feld "%s"' % (pfad, k))
    for f in sem_fields:
        if f['name'] not in c:
            if not f.get('optional') and 'default' not in f and f['type'] not in ('group', 'list', 'boolean'):
                out.append('%s: Pflichtfeld "%s" fehlt' % (pfad, f['name']))
            continue
        feld(f, c[f['name']], pfad + '.' + f['name'], out)


def feld(f, v, pfad, out):
    t = f['type']
    if t == 'group':
        fs = f.get('fields', [])
        if len(fs) == 1 and (not isinstance(v, dict) or fs[0]['name'] not in v):
            feld(fs[0], v, pfad, out)
        else:
            check(fs, v, pfad, out)
    elif t == 'list':
        if not isinstance(v, list):
            out.append('%s: Liste erwartet' % pfad); return
        for i, x in enumerate(v):
            feld(f['field'], x, '%s[%d]' % (pfad, i), out)
    elif t == 'select':
        werte = [o['value'] for o in f.get('options', [])]
        if werte and v not in werte and not f.get('multiple'):
            out.append('%s: Wert %r nicht erlaubt (%s)' % (pfad, v, werte))
    elif t == 'library':
        if not isinstance(v, dict) or 'library' not in v:
            out.append('%s: Bibliothek erwartet' % pfad); return
        erlaubt = f.get('options', [])
        name = v['library'].split()[0]
        if erlaubt and v['library'] not in erlaubt:
            gleichname = [o for o in erlaubt if o.split()[0] == name]
            out.append('%s: %s nicht in options%s' % (pfad, v['library'], (' (dort: %s)' % gleichname) if gleichname else ''))
        s_ = sem_for(v['library'])
        if s_:
            check(s_, v.get('params', {}), pfad + '<' + name + '>', out)
    elif t == 'number':
        if not isinstance(v, (int, float)) and not (isinstance(v, str) and re.match(r'^-?\d+(\.\d+)?$', v)):
            out.append('%s: Zahl erwartet, %r' % (pfad, v))
    elif t == 'boolean':
        if not isinstance(v, bool):
            out.append('%s: Wahrheitswert erwartet, %r' % (pfad, v))
    elif t in ('image', 'file'):
        if not isinstance(v, dict) or 'path' not in v:
            out.append('%s: Datei erwartet' % pfad)
    elif t in ('audio', 'video'):
        if not isinstance(v, list):
            out.append('%s: Dateiliste erwartet' % pfad)


ENGLISCH = re.compile(r'\b(the|your|you|Check|Retry|Submit|Next|Previous|Show|answer|question|Correct|Incorrect|Click|Press|points|of)\b')


def englisch(o, pfad, out):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ('library', 'path', 'mime', 'subContentId', 'contentType', 'license', 'machineName'):
                continue
            englisch(v, pfad + '.' + k, out)
    elif isinstance(o, list):
        for i, x in enumerate(o):
            englisch(x, '%s[%d]' % (pfad, i), out)
    elif isinstance(o, str) and ENGLISCH.search(o) and not o.startswith('http'):
        out.append('%s = %r' % (pfad, o[:90]))


def pruefe(titel, lib, inhalt, vorhandene_dateien, gesamt):
    fehler, eng = [], []
    s = sem_for(lib)
    if s:
        check(s, inhalt, 'inhalt', fehler)
        quelle = 'semantics'
    else:
        quelle = 'KEINE semantics'
    englisch(inhalt, 'inhalt', eng)
    for m in re.findall(r'"path": "((?:images|audios|videos)/[^"#]+)"', json.dumps(inhalt)):
        if vorhandene_dateien is not None and m not in vorhandene_dateien:
            fehler.append('Datei fehlt: ' + m)
    print('== %-40s %-36s %s  Fehler:%d  Englisch:%d' % (titel[:40], lib, quelle, len(fehler), len(eng)))
    for f in fehler[:12]:
        print('   F', f)
    for e in eng[:6]:
        print('   E', e)
    return gesamt + len(fehler)


def main(argv):
    quellen, ziele = [], []
    i = 0
    while i < len(argv):
        if argv[i] == '--semantik' and i + 1 < len(argv):
            quellen.append(argv[i + 1]); i += 2
        else:
            ziele.append(argv[i]); i += 1
    if not ziele:
        print(__doc__); return 2
    for q in quellen:
        lade_semantik(q)
    dateien = []
    for z in ziele:
        if os.path.isdir(z):
            dateien += sorted(glob.glob(os.path.join(z, '**', '*.h5p'), recursive=True)) + sorted(glob.glob(os.path.join(z, '**', '*.json'), recursive=True))
        else:
            dateien.append(z)
    gesamt = 0
    for p in dateien:
        if p.lower().endswith('.h5p'):
            try:
                z = zipfile.ZipFile(p)
                hj = json.loads(z.read('h5p.json').decode('utf-8-sig')); c = json.loads(z.read('content/content.json').decode('utf-8-sig'))
            except Exception as e:
                print('== %s: nicht lesbar (%s)' % (p, e)); gesamt += 1; continue
            main_ = [d for d in hj['preloadedDependencies'] if d['machineName'] == hj['mainLibrary']][0]
            lib = '%s %s.%s' % (main_['machineName'], main_['majorVersion'], main_['minorVersion'])
            namen = {n[len('content/'):] for n in z.namelist() if n.startswith('content/')}
            gesamt = pruefe(os.path.basename(p), lib, c, namen, gesamt)
        else:
            try:
                m = json.load(open(p, encoding='utf-8-sig'))
            except Exception:
                continue
            if not isinstance(m, dict) or 'bibliothek' not in m or 'inhalt' not in m:
                continue
            namen = {'%s/%s' % ((d.get('ordner', 'images') if isinstance(d, dict) else 'images').strip('/'), os.path.basename(d['pfad'] if isinstance(d, dict) else d))
                     for d in m.get('dateien', [])}
            gesamt = pruefe(os.path.basename(p), m['bibliothek'], m['inhalt'], namen, gesamt)
    print('GESAMT Fehler:', gesamt)
    return 1 if gesamt else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
