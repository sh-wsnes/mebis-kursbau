# H5P-Vorschau (lokal, ohne Lernplattform)

Spielt `.h5p`-Dateien und die H5P-Aktivitäten einer Kurssicherung (`.mbz`) im Browser ab. Nur Python 3.

## Vorbereitung (einmalig)

1. **Player:** Das Projekt `h5p-standalone` (MIT-Lizenz, https://github.com/tunapanda/h5p-standalone) herunterladen und den Inhalt des Ordners `dist/` in einen neuen Ordner `player/` neben `h5p_vorschau.py` kopieren (dabei die Lizenzdatei mitnehmen). Es werden `main.bundle.js`, `frame.bundle.js` und `styles/h5p.css` erwartet.
2. **Bibliotheken:** Die Vorschau braucht die Programmteile der Inhaltstypen. Lege `.h5p`-Pakete, die Bibliotheken mitbringen (z. B. die Exportdateien der Beispielseiten auf h5p.org), in den Ordner `quellen/`. Sie füllen beim ersten Start den Ordner `bibliotheken/` auf. Auch jede `.h5p`, die du öffnest, liefert ihre eigenen Bibliotheken nach.

Player und Bibliotheken sind **nicht** Teil dieses Beitrags (eigene Lizenzen der jeweiligen Projekte).

## Benutzung

```
python3 h5p_vorschau.py uebung.h5p
python3 h5p_vorschau.py kurs.mbz
python3 h5p_vorschau.py ordner/ --port 8766
python3 h5p_vorschau.py ordner/ --kein-server      # nur aufbereiten
```

Danach öffnet sich `http://localhost:8766/`; jede Übung läuft auf einer eigenen Seite (`spieler.html?id=…`). Wird für einen Inhaltstyp eine andere Bibliotheksversion benutzt als die in der Übung genannte, zeigt die Vorschau einen gelben Hinweis.

Hinweis: Mikrofon-Aufgaben (Tonaufnahme, Sprechen) laufen nur über HTTPS bzw. `localhost`.
