# mebis-kursbau

Du beschreibst einer KI in normalen Worten, wie dein Kurs aussehen soll. Die KI baut daraus eine Datei, die du in der ByCS-Lernplattform (mebis) einspielst. Danach steht der Kurs fertig da: mit Abschnitten, Texten, Videos, Übungen und allem, was du beschrieben hast.

Programmierkenntnisse brauchst du nicht.

## Was du bekommst

Einen Kurs in der Lernplattform, gebaut aus ihren eigenen Bausteinen: Text- und Medienfelder, Textseiten, Aufgaben, Pinnwände, Checklisten, H5P-Übungen und mehr (vollständige Liste weiter unten). Alles lässt sich danach wie gewohnt in der Lernplattform bearbeiten.

Wenn du nur einzelne H5P-Übungen brauchst, bekommst du auf Wunsch stattdessen Dateien für den Inhaltsspeicher.

## Was du brauchst

- Zugang zu einer KI, die Programme ausführen kann: **Claude**, **ChatGPT**, **Codex** oder **OpenCode** (siehe Schritt 1).
- In der Lernplattform einen leeren Kurs, in den du die Datei einspielst.
- Deine Materialien, falls sie in den Kurs sollen: Texte, eigene Bilder, Dateien. Die hängst du im Chat an.

## In vier Schritten zum Kurs

### 1. KI öffnen und dieses Projekt angeben

- **Claude:** Schreib den Link zu dieser Seite in deine Nachricht. Claude holt sich alles Nötige selbst.
- **ChatGPT:** ChatGPT kann den Link lesen, sich das Programm aber nicht selbst holen. Lade deshalb zuerst alles herunter: oben auf dieser Seite der grüne Knopf „Code“, dann „Download ZIP“. Häng die ZIP-Datei im Chat an.
- **Codex (Programm auf dem Rechner):** Nenne den Link. Codex lädt alles selbst herunter, ein GitHub-Konto brauchst du nicht.
- **OpenCode:** Nenne den Link und beschreib den Kurs. OpenCode holt das Projekt selbst herunter (Git muss installiert sein) – ein GitHub-Konto brauchst du nicht.

### 2. Kurs beschreiben

Beschreib den Kurs so, wie du ihn einer Kollegin erklären würdest. Zum Beispiel:

> Bau mir mit diesem Projekt einen Kurs „Weimarer Republik“ für die 9. Klasse. Abschnitt 1: kurze Einführung als Text und das angehängte Bild. Abschnitt 2: ein Lückentext zu den Parteien und eine Checkliste mit drei Punkten zur Wiederholung.

Die KI fragt nach, wenn ihr etwas fehlt. Am Ende bekommst du eine Datei mit der Endung **.mbz**.

### 3. Datei einspielen

1. In der Lernplattform einen neuen, leeren Kurs öffnen. So bleibt ein bestehender Kurs unberührt.
2. Im Kursmenü „Mehr“ → „Kurs wiederverwenden“ → „Wiederherstellen“.
3. Die .mbz-Datei hochladen und den Schritten folgen.

### 4. Durchsehen und nacharbeiten

Sieh dir den Kurs an, bevor Lernende ihn nutzen. Termine, Gruppen und Abschlussbedingungen stellst du wie gewohnt in der Lernplattform ein. Die KI setzt sie nicht.

## Tipps für eine gute Beschreibung

- **Nenne Jahrgangsstufe und Fach.** Dann passt die KI Sprache und Umfang an.
- **Gliedere in Abschnitte** und sag, was in jeden hinein soll.
- **Gib deine Materialien mit.** Eigene Bilder und Dateien packt die KI in den Kurs.
- **Sag, welche Bausteine du willst,** zum Beispiel „als Textfeld direkt auf der Kursseite“ oder „als H5P-Lernkarten“. Sonst wählt die KI selbst.
- **Lieber erst klein anfangen:** einen Abschnitt bauen, einspielen, ansehen, dann den Rest.

## Was in deiner Verantwortung bleibt

- **Fachlich prüfen.** Die KI kann Fehler machen, vor allem in Texten und Musterlösungen.
- **Keine Daten von Lernenden** in den Chat geben.
- **Rechte an Bildern und Texten** klären, die in den Kurs kommen.

## Was die KI bauen kann

| Element | Wofür |
|---|---|
| [Text- und Medienfeld](module/textfeld/README.md) | Text, der direkt auf der Kursseite steht, ohne dass man etwas anklicken muss. |
| [Video](module/video/README.md) | Ein YouTube-Video, eingebettet in ein Textfeld oder eine Textseite. |
| [Textseite](module/textseite/README.md) | Eine eigene Seite mit Text, die über einen Eintrag auf der Kursseite geöffnet wird. |
| [Link](module/link/README.md) | Ein Eintrag auf der Kursseite, der eine Internetseite öffnet. |
| [Aufgabe](module/aufgabe/README.md) | Lernende geben eine Arbeit ab, als Datei oder als Text. |
| [Abstimmung](module/abstimmung/README.md) | Eine Frage mit vorgegebenen Antworten, aus denen die Klasse auswählt. |
| [Checkliste](module/checkliste/README.md) | Eine Liste von Punkten zum Abhaken. |
| [Buch](module/buch/README.md) | Mehrere Seiten mit Kapiteln und Inhaltsverzeichnis. |
| [Board](module/board/README.md) | Pinnwand mit Spalten für Beiträge der Klasse. |
| [Kanban-Board](module/kanban/README.md) | Aufgabentafel für Projektarbeit. |
| [Tagebuch](module/tagebuch/README.md) | Persönlicher Text je lernender Person, nur für die Lehrkraft sichtbar. |
| [Feedback](module/feedback/README.md) | Umfrage mit mehreren Fragen, auf Wunsch anonym. |
| [H5P](module/h5p/README.md) | Interaktive Übungen, über 40 Arten von Lückentext über Lernkarten bis Zeitleiste. |
| [Datei](module/datei/README.md) | Eine einzelne Datei zum Herunterladen. |
| [Verzeichnis](module/verzeichnis/README.md) | Ein Ordner mit mehreren Dateien. |
| [Unterabschnitt](module/unterabschnitt/README.md) | Ein aufklappbarer Bereich innerhalb eines Abschnitts. |

## Was nicht geht

- **Test, Forum und die übrigen Aktivitäten** der Lernplattform. Die KI sagt dir das, statt etwas Ähnliches zu bauen.
- **Glossar mit Einträgen:** Die Einträge lassen sich auf diesem Weg nicht übertragen. Ein Glossar legst du selbst an.
- **Termine, Gruppen, Abschlussbedingungen:** stellst du nach dem Einspielen selbst ein.

## Wenn etwas nicht klappt

- **Du bekommst nur eine Beschreibung oder eine Datei mit der Endung .json, aber keine .mbz:** Die KI konnte das Programm nicht ausführen. Nimm den Weg über die ZIP-Datei (Schritt 1, ChatGPT).
- **Das Wiederherstellen bricht mit einer Meldung ab:** Kopier die Meldung in den Chat. Die KI korrigiert die Datei.
- **Etwas sieht im Kurs anders aus als gedacht:** Beschreib der KI, was du siehst, und lass die Datei neu bauen. Spiel sie wieder in einen leeren Kurs ein.

## Stand

Version 1.0.1 vom 12.12.2026 (siehe [`VERSION`](VERSION)). Was sich in den einzelnen Versionen geändert hat, steht in [`CHANGELOG.md`](CHANGELOG.md). Alle Elemente wurden in der ByCS-Lernplattform eingespielt und geprüft. Nach einem Update der Lernplattform kann sich etwas ändern. Spiel neue Kurse deshalb immer zuerst in einen leeren Kurs ein.

Lizenz: MIT, siehe [`LICENSE`](LICENSE). Nutzung ohne Gewähr.

---

## Für KI-Assistenten

Lies zuerst [`CLAUDE.md`](CLAUDE.md). Dort steht, wie du die Kursbeschreibung erstellst, welche Datei die Lehrkraft bekommt (`.mbz` oder `.h5p`) und was zu tun ist, wenn du das Programm nicht ausführen oder das Projekt nicht abrufen kannst.

## Für Technikinteressierte

- `kursbau.py` – das Programm, braucht nur Python 3 und läuft unter Windows, macOS und Linux: `python3 kursbau.py beispiele/testkurs.json` (unter Windows meist `python kursbau.py …`)
- `module/` – Beschreibung und Einzelbeispiel je Element
- `beispiele/` – ein Kurs mit allen Elementen, ein Kurs mit 30 weiteren H5P-Typen
- `doku/sicherungsformat.md` – Aufbau einer Kurssicherung
- `doku/h5p-erfahrungen.md` – Erfahrungen und Stolpersteine bei den H5P-Typen
- `werkzeuge/` – Hilfsprogramme für H5P
- Wer Python auf dem Rechner hat, kann die Kursbeschreibung (`kurs.json`) auch von einer KI ohne Programmausführung schreiben lassen, z. B. Fobizz, und `kursbau.py` dann selbst starten. Dafür das Repo herunterladen, die `kurs.json` in den Ordner legen und im Terminal `python3 kursbau.py kurs.json` ausführen (unter Windows `python` oder `py`).
