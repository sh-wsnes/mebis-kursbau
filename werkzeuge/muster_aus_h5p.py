# -*- coding: utf-8 -*-
"""Macht aus einer .h5p-Datei ein Muster fuer mebis-kursbau (Felder name, bibliothek, dateien, inhalt).
Beitrag zu mebis-kursbau (MIT-Lizenz wie das Repo). Nur Python 3; fuer das Verkleinern von Bildern wird Pillow gebraucht (optional).

Aufruf:
  python3 muster_aus_h5p.py uebung.h5p [--ziel ordner] [--max-bild 1000] [--youtube-platzhalter]

Ergebnis in ZIEL (Standard: ./muster_aus_h5p):
  H5P.<Typ>.json                       das Muster
  dateien/<Typ>/<bild>                 die Bilder (images/), verkleinert, Breite/Hoehe im Inhalt angepasst

Hinweise:
- Audio- und Videodateien werden nicht uebernommen, sondern im Feld "hinweis" genannt (Rechte an Aufnahmen und Sprachausgabe klaeren!).
- --youtube-platzhalter ersetzt YouTube-Adressen durch VIDEO-ID, damit kein fremdes Video im Muster steckt.
- Vor dem Weitergeben immer pruefen, ob Texte, Bilder und Quellenangaben (Felder copyright, metadata) wirklich eigene Inhalte sind.
  Bilder und Texte aus Beispielpaketen anderer Autorinnen und Autoren gehoeren nicht in ein Muster.
"""
import sys, os, re, io, json, zipfile

YT = re.compile(r'https?://(?:www\.)?(?:youtube(?:-nocookie)?\.com|youtu\.be)/[^"\\\s]*')


def setze_dim(o, pfad, w, h):
    if isinstance(o, dict):
        if o.get('path') == pfad:
            o['width'], o['height'] = w, h
        for v in o.values():
            setze_dim(v, pfad, w, h)
    elif isinstance(o, list):
        for v in o:
            setze_dim(v, pfad, w, h)


def yt_ersetzen(text):
    return YT.sub(lambda m: 'https://www.youtube-nocookie.com/embed/VIDEO-ID' if 'embed' in m.group(0) else 'https://www.youtube.com/watch?v=VIDEO-ID', text)


def main(argv):
    if not argv or argv[0].startswith('-'):
        print(__doc__); return 2
    pfad, ziel, grenze, yt = argv[0], 'muster_aus_h5p', 1000, False
    i = 1
    while i < len(argv):
        if argv[i] == '--ziel': ziel = argv[i + 1]; i += 2
        elif argv[i] == '--max-bild': grenze = int(argv[i + 1]); i += 2
        elif argv[i] == '--youtube-platzhalter': yt = True; i += 1
        else: i += 1
    try:
        from PIL import Image
    except ImportError:
        Image = None
        print('Hinweis: Pillow fehlt, Bilder werden unveraendert uebernommen.')
    z = zipfile.ZipFile(pfad)
    h = json.loads(z.read('h5p.json').decode('utf-8-sig'))
    lib = h['mainLibrary']
    v = [d for d in h['preloadedDependencies'] if d['machineName'] == lib][0]
    text = z.read('content/content.json').decode('utf-8-sig')
    if yt:
        text = yt_ersetzen(text)
    inhalt = json.loads(text)
    dateien, uebersprungen = [], []
    for n in z.namelist():
        if not n.startswith('content/') or n.endswith('/') or n == 'content/content.json':
            continue
        ordner, name = n[len('content/'):].split('/', 1)
        if ordner != 'images':
            uebersprungen.append(n[len('content/'):]); continue
        daten = z.read(n)
        zielordner = os.path.join(ziel, 'dateien', lib); os.makedirs(zielordner, exist_ok=True)
        zdatei = os.path.join(zielordner, name)
        if Image is not None:
            try:
                im = Image.open(io.BytesIO(daten)); w, hh = im.size
                if max(w, hh) > grenze:
                    s = grenze / max(w, hh)
                    im = im.resize((int(w * s), int(hh * s)), Image.LANCZOS)
                if name.lower().endswith('.png'):
                    im.save(zdatei, optimize=True)
                else:
                    im.convert('RGB').save(zdatei, quality=82, optimize=True)
                w2, h2 = Image.open(zdatei).size
                setze_dim(inhalt, 'images/' + name, w2, h2)
            except Exception:
                open(zdatei, 'wb').write(daten)
        else:
            open(zdatei, 'wb').write(daten)
        dateien.append({'pfad': 'dateien/%s/%s' % (lib, name), 'ordner': 'images'})
    muster = {'name': h.get('title') or lib, 'bibliothek': '%s %s.%s' % (lib, v['majorVersion'], v['minorVersion']), 'dateien': dateien, 'inhalt': inhalt}
    if uebersprungen:
        muster['hinweis'] = 'Nicht uebernommen: ' + ', '.join(uebersprungen)
    os.makedirs(ziel, exist_ok=True)
    out = os.path.join(ziel, lib + '.json')
    json.dump(muster, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('Geschrieben:', out, '(%d Bilder, %d nicht uebernommen)' % (len(dateien), len(uebersprungen)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
