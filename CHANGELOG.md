# Änderungen

Hier steht, was sich von Version zu Version geändert hat. Die neueste Version steht oben. Die aktuelle Versionsnummer steht auch in der Datei [`VERSION`](VERSION).

## 1.0.1 – 12.12.2026

### Geändert

- **Windows:** Die Anleitung für die KI (`CLAUDE.md`) erklärt jetzt, dass Python unter Windows mit `python` oder `py` aufgerufen wird statt mit `python3`. Vorher wich die KI an dieser Stelle unnötig auf den Weg über die ZIP-Datei aus. Vorschlag von [fdagner](https://github.com/fdagner).
- **README:** OpenCode ist als weiteres KI-Werkzeug genannt. Vorschlag von [fdagner](https://github.com/fdagner).

## 1.0 – 10.12.2026

Erste veröffentlichte Fassung.

### Neu

- **Kurs aus einer Beschreibung:** Eine KI erstellt aus deinem Auftrag eine Kursbeschreibung, das Programm `kursbau.py` macht daraus eine Sicherungsdatei (`.mbz`), die du in einen Kurs der ByCS-Lernplattform einspielst.
- **16 Elemente:** Text- und Medienfeld, Video, Textseite, Link, Aufgabe, Abstimmung, Checkliste, Buch, Board, Kanban-Board, Tagebuch, Feedback, H5P, Datei, Verzeichnis und Unterabschnitt, dazu eigene Bilder und Dateien.
- **43 H5P-Übungen** mit getesteten Mustern, von Lückentext über Lernkarten bis Zeitleiste.
- **Einzelne H5P-Dateien:** Wer nur Übungen braucht, bekommt auf Wunsch je Übung eine `.h5p`-Datei für den Inhaltsspeicher statt eines ganzen Kurses.
- **README für Lehrkräfte:** was du bekommst, was du brauchst, Tipps für den Auftrag an die KI und Hilfe bei Problemen.
- **Dokumentation:** Aufbau der Sicherungsdateien (`doku/sicherungsformat.md`) und Erfahrungen mit H5P in der Lernplattform (`doku/h5p-erfahrungen.md`).
- **Werkzeuge** zum Prüfen und Anschauen von H5P-Übungen (`werkzeuge/`).
