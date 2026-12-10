# H5P in der Lernplattform: Erfahrungen und Stolpersteine

Ergänzt [`module/h5p/README.md`](../module/h5p/README.md) und [`sicherungsformat.md`](sicherungsformat.md). Alles hier stammt aus eigenen Versuchen (Nov./Dez. 2026) mit der ByCS-Lernplattform (Moodle 5.2) und mit selbst erstellten Beispielübungen. Es ist in eigenen Worten geschrieben; Texte der H5P-Bibliotheken oder der ByCS-Hilfeseiten sind nicht übernommen.

## 1 Aufbau einer H5P-Übung

- **Als Aktivität (`mod_hvp`)** liegt in der Sicherung `activities/hvp_<id>/hvp.xml` mit `machine_name`, `major_version`, `minor_version` und dem Inhalt als Text (`json_content`). Dateien liegen unter `component mod_hvp`, `filearea content`, `itemid` = Aktivitäts-ID; Bilder im Dateipfad `/images/`, Töne in `/audios/`, Videos in `/videos/`.
- **Als `.h5p`-Datei** (ZIP): `h5p.json` (Titel, Hauptbibliothek, `preloadedDependencies`), `content/content.json` (derselbe Inhalt wie `json_content`) und `content/images|audios|videos/…`. Ohne mitgelieferte Bibliotheken funktioniert das Hochladen nur, wenn die Plattform alle in `preloadedDependencies` genannten Bibliotheken kennt. **Zusammengesetzte Typen** (Course Presentation, Interactive Video, Column, Branching Scenario …) verwenden weitere Bibliotheken im Inhalt (`"library": "H5P.AdvancedText 1.1"`). Diese Unterbibliotheken müssen ebenfalls in `preloadedDependencies` stehen; der Patch `kursbau-h5p-export.patch` liest sie dazu aus dem Inhalt.
- **Bildfelder** sind Objekte der Form `{"path": "images/NAME.png", "mime": "image/png", "width": 800, "height": 600, "copyright": {"license": "U"}}`. `width` und `height` müssen zum echten Bild passen, sonst verzerrt oder verrutscht die Darstellung (vor allem bei Hotspots und bei Folien).

## 2 Versionen und Feldbeschreibungen

- **Nie eine Version raten.** Die Versionsnummer einer Bibliothek steht in einer Sicherung, die eine solche Übung enthält (`hvp.xml`), oder in der Verwaltung der Plattform. Eine falsche Version ergibt eine leere oder kaputte Aktivität.
- Die erlaubten Felder einer Bibliothek stehen in deren `semantics.json`. Bibliotheken liegen als offene Projekte auf GitHub (Organisation `h5p`, je Bibliothek ein Repo); Exportpakete mit allen Bibliotheken bieten die Beispielseiten auf h5p.org an. `werkzeuge/h5p_pruefen.py` vergleicht eine Übung mit diesen Beschreibungen.
- **Abweichungen zwischen H5P-Hub und Plattform:** Die Plattform kann neuere Patchstände haben als die Beispielpakete (bei uns Drag and Drop 1.15 statt 1.14, Question Set 1.21 statt 1.20). Beim Übernehmen eines Beispielpakets die Versionen auf die der Plattform setzen und die Felder prüfen: Drag and Drop 1.15 verlangt je Ablagefeld `"type": {"library": "H5P.DragQuestionDropzone 0.1"}`.
- Platzhalter in Beschriftungen sind je Typ verschieden: `@score`/`@total` in den Rückmeldungen (Quiz, Lückentext, Drag and Drop), `:num`/`:total` in der Punkteleiste (`scoreBarLabel`) und in einzelnen Anzeigen der Bibliotheken. Ein falscher Platzhalter bleibt unverändert im Text stehen („Du hast :num von :total …“).

## 3 Medien und Rechte

- **Ordner im Paket:** Bilder `images/`, Töne `audios/`, Videos `videos/`. In `kursbau.py` über `dateien` mit `"ordner"` (siehe Patch).
- **Bilder verkleinern.** Für Übungen reichen etwa 1000 Pixel an der langen Seite. Ausnahmen: Panoramen (Rundgang) 2048 × 1024 oder mehr, Bilder, die eine Präsentation oder einen Rundgang füllen, 1920 × 1200. Zu kleine, stark komprimierte Bilder wirken in diesen Typen sofort unscharf.
- **Eigene Bilder statt Fremdbilder:** Beispielpakete von h5p.org enthalten Fotos und Texte mit eigenen Lizenzen. Für Muster nur Struktur und Version übernehmen, Inhalte und Bilder neu machen (oder frei lizenzierte mit korrekter Quellenangabe in `copyright` einsetzen).
- **KI-Inhalte kennzeichnen.** Bilder, Ton und Video aus KI-Werkzeugen gehören gekennzeichnet (EU-KI-Verordnung, Art. 50). In der Praxis hat sich bewährt: Hinweis „Grafik: KI-generiert“ in die Aktivitätsbeschreibung und im Bild selbst.
- **Sprachausgabe (Diktat):** Audiodateien aus Sprachausgabe nur mitgeben, wenn die Nutzungsbedingungen des Dienstes das Weitergeben erlauben. In den mitgelieferten Mustern fehlen sie deshalb.
- **YouTube:** Videos nicht als Muster mitliefern; im Muster steht ein Platzhalter `VIDEO-ID`.

## 4 Stolpersteine je Inhaltstyp

### Drag and Drop (`H5P.DragQuestion`)
- Größe und Lage: Ablagefelder (`dropZones`) haben `x`, `y`, `width`, `height` in **Prozent** des Hintergrunds. Ziehbare Elemente haben `x`, `y` in Prozent, aber `width` und `height` in **em** (Pixel geteilt durch 16, wenn der Hintergrund `size` 1:1 gilt). Wer auch bei Elementen Prozent einträgt, bekommt stark vergrößerte Elemente.
- **Die Lösung nicht verraten:** Steht in `elements[].dropZones` nur das richtige Feld, lässt sich das Element nur dort ablegen; das zeigt die Lösung. Setze für jedes Element **alle** Felder in `dropZones` (alle Indizes als Text, `"0"`, `"1"` …). Die Richtigkeit steht in `correctElements` des Feldes. Dazu `behaviour.dropZoneHighlighting` auf `"none"` stellen, sonst werden beim Ziehen alle Felder hervorgehoben.
- Gehört ein Element in **mehrere** Felder (z. B. ein Werkzeug, das zu zwei Werkstücken passt), `"multiple": true` setzen und das Element in `correctElements` beider Felder nennen. Die Höchstpunktzahl ist die Summe aller `correctElements`.
- `autoAlign: true` ordnet mehrere Elemente im Feld untereinander an; Felder in der Höhe so groß machen, dass alle richtigen Elemente passen.

### Quiz (`H5P.QuestionSet`)
- Es nimmt auch Lückentext-Aufgaben mit Bild: Unterinhalt `H5P.Blanks 1.14`, im Parameterblock steht das Bild in `media.type` (ein `H5P.Image`-Unterinhalt). So entsteht eine Folge von Bildaufgaben mit Freitext („Wie heißt dieses Werkzeug?“) mit Gesamtpunktzahl am Ende.
- Beschriftungen des Fragesatzes (`texts`, `endGame`) komplett deutsch setzen, sonst bleiben einzelne englische Reste stehen.

### Lückentext (`H5P.Blanks`)
- `acceptSpellingErrors: true` verzeiht kleine Tippfehler; gleichbedeutende Antworten mit `/` trennen (`*Planfräser/Messerkopf*`).

### Bild mit Infopunkten (`H5P.ImageHotspots`)
- Der **Titel** eines Punktes (`header`) ist reiner Text. HTML-Auszeichnungen wie `a<sub>e</sub>` erscheinen als sichtbarer Code. Der Fließtext im Popup darf HTML enthalten.
- **Die Knöpfe sind groß** (je nach Breite etwa 34 bis 67 Pixel im Rahmen von 950 Pixeln) und lassen sich aus dem Inhalt heraus nicht verkleinern; sie haben weißen Hintergrund und Schatten. `iconType: "icon"` (Symbole `plus`, `minus`, `times`, `check`, `question`, `info`, `exclamation`) oder `"image"` (eigenes Symbolbild) ändern nur das Symbol im Knopf. Nur der Bibliotheks-Stil (CSS) könnte das ändern; Lehrkräfte können Bibliotheken auf der Plattform in der Regel nicht aktualisieren.
- **Regel für alle Punkte-Typen:** Infopunkte neben Beschriftungen, Maße, Pfeile und Bauteile setzen, nie darauf. Auf kleinen Teilen deckt ein Knopf sonst das Gesuchte zu.
- Kein weißer Rand ans Bild kleben, um die Übung „schmaler“ zu machen: das zerstört die Anordnung auf der Kursseite. Das Bild in der gewünschten Größe verwenden.

### Präsentation mit Aufgaben (`H5P.CoursePresentation`)
- Folien haben das Seitenverhältnis 16:9. Bilder nicht strecken: Breite und Höhe in Prozent aus dem Seitenverhältnis des Bildes berechnen (`Breite% = 100 · (b/h)/(16/9)`, wenn die Höhe 100 % beträgt) und mittig setzen.
- **Alternative zu Hotspots:** Ein Bild als Folie, darauf kleine Info-Knöpfe: Elemente mit `displayAsButton: true`, `buttonSize: "small"` und `title`; Inhalt (z. B. `H5P.AdvancedText`) als Popup. Die Knöpfe sind kleiner als die der Image Hotspots. `presentation.keywordListEnabled` auf `false`, wenn die Seitenleiste mit Stichwörtern stört.

### Rundgang (`H5P.ThreeImage`, Virtual Tour 360°)
- Szenen: `sceneType: "360"` (Panorama im Seitenverhältnis 2:1, z. B. 4096 × 2048) oder `"static"` (normales Bild). Infopunkte und Szenenwechsel (`H5P.GoToScene`) sind Unterinhalte mit `interactionpos`.
- **Position im 360°-Bild:** `"yaw,pitch"` in Bogenmaß. Ein Bildpunkt mit den Bruchteilen `u` (von links) und `v` (von oben) liegt bei `yaw = 2π · (u + 0,25)` und `pitch = π · (0,5 − v)`. Umgekehrt für das Zeichnen von Kontrollbildern. Bei `"static"`-Szenen steht dort `"x%,y%"`.
- Eine zweite, statische Szene mit Nahansicht und Rückweg (`GoToScene`) macht aus einer Panoramaszene einen brauchbaren Rundgang. Mehrere Kamerastandpunkte als eigene Panoramen, verbunden durch Szenenwechsel-Punkte in Richtung des anderen Standorts, wirken natürlicher als viele Punkte in einer Szene.

### 3D-Präsentation (`H5P.ImpressPresentation`, Alpha)
- Jede Ansicht hat ein Hintergrundfeld (`backgroundWidth`/`backgroundHeight`, Standard 640 × 400) und eine Position im Raum (`x`, `y`, `z`, Drehwinkel). Ein Bild füllt das ganze Feld und wird groß dargestellt: kleine oder stark komprimierte Bilder (unter etwa 1900 Pixel Breite) sehen sofort schlecht aus.

### Bildpaare (`H5P.ImagePair`)
- Kommt dasselbe rechte Bild bei mehreren Karten vor, ist die Zuordnung mehrdeutig (jede rechte Karte gehört genau zu einer linken). Für Mehrfachzuordnungen Drag and Drop mit Feldern nehmen.

### Diktat, Sprechaufgaben, Tonaufnahme
- Diktat braucht je Satz zwei Audiodateien (normal und langsam) im Ordner `audios/`. Sprechaufgaben und Tonaufnahme brauchen ein Mikrofon und eine HTTPS-Adresse.

### Iframe und Video-Typen
- Der Iframe-Embedder braucht eine Adresse, die das Einbetten erlaubt (YouTube: `https://www.youtube-nocookie.com/embed/VIDEO-ID`, mit `?start=` und `&end=` für Ausschnitte). Interactive Video und Cornell Notes nehmen die normale Videoadresse.

## 5 H5P in ein Text- und Medienfeld einbetten

Möchte man eine H5P-Übung mitten im Text anzeigen (z. B. nach einem Arbeitsauftrag), geht das mit einer **versteckten Aktivität** plus Einbettung:

1. Die H5P-Aktivität bekommt in ihrer `module.xml` `visible=1`, `visibleoncoursepage=0`, `visibleold=1` (auf der Kursseite nicht sichtbar, aber verfügbar; die Plattform erlaubt das).
2. Im Text- und Medienfeld steht ein Rahmen mit dem Platzhalter der Aktivität:
   `<iframe src="$@HVPEMBEDBYID*<cmid>@$" width="948" height="745" frameborder="0" allowfullscreen="allowfullscreen" title="…"></iframe>` und darunter `<script src="https://<plattform>/mod/hvp/library/js/h5p-resizer.js" charset="UTF-8"></script>`.
3. Beim Wiederherstellen schreibt `mod_hvp` den Platzhalter auf die neue Kursmodul-ID (`cmid`) um.

Bei uns belegt (Sicherung aus der Lernplattform, Kurs mit eingebetteten Übungen). **Offen:** ob Abschluss und Bewertung über die Einbettung zählen; beim ersten Einsatz mit „Rolle wechseln“ testen. In `kursbau.py` ist `visibleoncoursepage` noch fest auf 1; es bräuchte eine Option je Aktivität (z. B. `"versteckt": true`) und das Einsetzen der `cmid` im Feldtext.

## 6 Gestaltungsregeln für Bildübungen

- **Nur abfragen, was erarbeitet wurde.** Eine Übung steht nach der Erarbeitung (Text, Video, Skript), nicht davor.
- **Ablenker aus dem Fach.** In Multiple Choice, Drag the Words usw. nur fachliche falsche Antworten; keine Platzhalter aus Mustern stehen lassen (das Muster für Drag the Words bringt ein Beispiel-Ablenkwort mit).
- **Hinweise im Bild nicht verdecken** (siehe Hotspots); Beschriftungsfelder im Bild so lassen, dass die Lernenden sie nicht lesen müssen, um die Aufgabe zu lösen.
- **Zeichenfilter der Plattform:** In Texten werden Klammerfolgen wie `(a)` zu Emoticons; `a)` schreiben.
- **Kontrollieren, bevor ausgeliefert wird:** Übung in einer lokalen Vorschau (`werkzeuge/h5p-vorschau`) durchklicken, einmal absichtlich falsch beantworten und die Auswertung prüfen.

## 7 Werkzeuge im Beitrag

| Datei | Zweck |
|---|---|
| `werkzeuge/h5p_pruefen.py` | prüft `.h5p`-Dateien und Muster-JSONs gegen `semantics.json`, sucht englische Reste und fehlende Dateien |
| `werkzeuge/muster_aus_h5p.py` | macht aus einer `.h5p`-Datei ein Muster (Bilder verkleinert, YouTube-Adressen ersetzt, Audio/Video nicht übernommen) |
| `werkzeuge/h5p-vorschau/` | spielt `.h5p` und H5P-Aktivitäten aus `.mbz` lokal im Browser ab (Player und Bibliotheken separat besorgen, siehe dortige `LIESMICH.md`) |
| `kursbau-h5p-export.patch` | `kursbau.py --h5p`: Unterbibliotheken in `h5p.json`, `dateien` mit `ordner` (Audio/Video), `dateien` als Objekte bei der Eingabeprüfung |

## 8 Grenzen

- Die Beispielübungen sind kleine Demos zum Thema Zerspanung; sie zeigen Aufbau, nicht didaktische Güte.
- Die Typen wurden mit den Versionen der ByCS-Lernplattform (Stand Nov. 2026) ausprobiert. Andere Plattformstände können abweichen.
- Bibliotheken werden von Lehrkräften nicht aktualisiert; was eine Bibliothek nicht kann (z. B. kleinere Hotspot-Knöpfe), lässt sich über den Inhalt nicht erzwingen.
