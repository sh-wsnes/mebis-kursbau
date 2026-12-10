#!/usr/bin/env python3
"""kursbau.py - erzeugt aus einer Kursbeschreibung (JSON) eine Kurssicherung (.mbz)
für die ByCS-Lernplattform (Moodle 5.2).

Aufruf:   python3 kursbau.py kurs.json [ausgabe.mbz]
          python3 kursbau.py kurs.json --h5p [ordner]   (je H5P-Übung eine .h5p-Datei)

Das Format der Kursbeschreibung steht in CLAUDE.md. Das Skript braucht nur
Python 3, keine weiteren Pakete. Die XML-Vorlagen sind aus einer echten
Sicherung der ByCS-Lernplattform (Stand 14.11.2026) abgeleitet.
"""
import hashlib
import html
import io
import mimetypes
import json
import re
import sys
import tarfile
import time
from html import escape, unescape
from pathlib import Path

# Werte aus der Mustersicherung der ByCS-Lernplattform
MOODLE_VERSION = "2026042004"
MOODLE_RELEASE = "5.2.4 (Build: 20261005)"
BACKUP_VERSION = "2026042000"
BACKUP_RELEASE = "5.2"
MODULE_VERSION = "2026042000"
MAXBYTES = "524288000"
NULL = "$@NULL@$"
XML = '<?xml version="1.0" encoding="UTF-8"?>\n'

ROOT_SETTINGS = [
    ("users", 0), ("anonymize", 0), ("role_assignments", 0), ("activities", 1),
    ("blocks", 1), ("files", 1), ("filters", 1), ("comments", 0), ("badges", 1),
    ("calendarevents", 1), ("userscompletion", 0), ("logs", 0),
    ("grade_histories", 0), ("groups", 1), ("competencies", 0), ("customfield", 1),
    ("contentbankcontent", 1), ("xapistate", 0), ("legacyfiles", 1),
]

TYPEN = {
    "textfeld": "label", "textseite": "page", "link": "url", "aufgabe": "assign",
    "abstimmung": "choice", "checkliste": "checklist", "datei": "resource", "buch": "book", "board": "board", "kanban": "kanban", "tagebuch": "journal", "feedback": "feedback", "h5p": "hvp",
    "verzeichnis": "folder", "unterabschnitt": "subsection",
}


class Fehler(Exception):
    pass


def x(text):
    """Text für XML maskieren (Moodle maskiert &, <, > und lässt Anführungszeichen stehen)."""
    return escape(str(text), quote=False)


def klartext(html):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html))).strip()


class Zaehler:
    def __init__(self, start):
        self.n = start

    def neu(self):
        self.n += 1
        return self.n


class Kurs:
    def __init__(self, spec, basis=Path(".")):
        self.spec = spec
        self.basis = Path(basis)      # Ordner, auf den sich Dateipfade in der Beschreibung beziehen
        self.binaer = {}              # Prüfsumme -> Bytes
        self.fileeintraege = []       # XML-Blöcke für files.xml
        self.jetzt = int(time.time())
        self.id = Zaehler(1000)
        self.dateien = {}          # Pfad im Archiv -> Inhalt (str)
        self.sections = []         # dicts: id, number, name, summary, sequence, parentcm
        self.activities = []       # dicts: modname, cmid, sectionid, title, insub
        self.settings = []         # (level, key, name) in Reihenfolge
        self.gradesort = 1
        self.pruefen()
        self.courseid = self.id.neu()
        self.coursectx = self.id.neu()
        self.gradecat = self.id.neu()
        self.bauen()

    # ---------- Prüfung der Eingabe ----------
    def pruefen(self):
        s = self.spec
        for feld in ("titel", "kurzname"):
            if not str(s.get(feld, "")).strip():
                raise Fehler(f'Pflichtangabe "{feld}" fehlt.')
        if not isinstance(s.get("abschnitte"), list) or not s["abschnitte"]:
            raise Fehler('"abschnitte" muss eine Liste mit mindestens einem Abschnitt sein.')
        for nr, a in enumerate(s["abschnitte"], 1):
            if not str(a.get("name", "")).strip():
                raise Fehler(f"Abschnitt {nr}: \"name\" fehlt.")
            self.inhalte_pruefen(a.get("inhalte", []), f"Abschnitt {nr}", False)
        self.inhalte_pruefen(s.get("allgemein", []), "allgemein", False)

    def inhalte_pruefen(self, inhalte, ort, in_unterabschnitt):
        pflicht = {
            "textfeld": ["html"], "textseite": ["name", "html"], "link": ["name", "url"],
            "aufgabe": ["name", "aufgabenstellung"], "abstimmung": ["name", "frage", "optionen"],
            "checkliste": ["name", "eintraege"], "datei": ["name", "datei"],
            "verzeichnis": ["name", "dateien"], "buch": ["name", "kapitel"], "board": ["name", "spalten"], "kanban": ["name"], "tagebuch": ["name", "schreibauftrag"], "feedback": ["name", "fragen"], "h5p": ["name", "bibliothek", "inhalt"], "unterabschnitt": ["name"],
        }
        for nr, i in enumerate(inhalte, 1):
            wo = f"{ort}, Inhalt {nr}"
            typ = i.get("typ")
            if typ not in TYPEN:
                raise Fehler(f'{wo}: unbekannter Typ "{typ}". Erlaubt: {", ".join(TYPEN)}.')
            for feld in pflicht[typ]:
                if not i.get(feld):
                    raise Fehler(f'{wo} ({typ}): Pflichtangabe "{feld}" fehlt.')
            video_warnung(i, wo)
            if typ == "link" and not str(i["url"]).startswith("https://"):
                raise Fehler(f"{wo}: Die Adresse muss mit https:// beginnen.")
            if typ == "abstimmung" and (not isinstance(i["optionen"], list) or len(i["optionen"]) < 2):
                raise Fehler(f"{wo}: Eine Abstimmung braucht mindestens zwei Optionen.")
            if typ == "aufgabe" and i.get("abgabe", "datei") not in ("datei", "text", "beides"):
                raise Fehler(f'{wo}: "abgabe" muss datei, text oder beides sein.')
            if typ == "checkliste":
                if not isinstance(i["eintraege"], list):
                    raise Fehler(f'{wo}: "eintraege" muss eine Liste sein.')
                for e in i["eintraege"]:
                    e = {"text": e} if isinstance(e, str) else e
                    if not str(e.get("text", "")).strip():
                        raise Fehler(f"{wo}: Ein Eintrag der Checkliste hat keinen Text.")
                    if e.get("link") and not str(e["link"]).startswith("https://"):
                        raise Fehler(f"{wo}: Links in der Checkliste müssen mit https:// beginnen.")
            if typ == "feedback":
                self.feedback_pruefen(i["fragen"], wo)
            if typ == "h5p":
                if not re.fullmatch(r"H5P\.\w+ \d+\.\d+", str(i["bibliothek"])):
                    raise Fehler(f'{wo}: "bibliothek" muss die Form "H5P.Name Major.Minor" haben, z. B. "H5P.Blanks 1.14".')
                if not isinstance(i["inhalt"], dict):
                    raise Fehler(f'{wo}: "inhalt" muss ein Objekt (die H5P-Parameter) sein.')
                vorhanden = set()
                for d in i.get("dateien", []):
                    self.datei_pruefen(d["pfad"] if isinstance(d, dict) else d, wo)
                    ordner = (d.get("ordner", "images") if isinstance(d, dict) else "images").strip("/") or "images"
                    vorhanden.add(ordner + "/" + Path(d["pfad"] if isinstance(d, dict) else d).name)
                # Jede Datei, auf die der Inhalt verweist (images/…, audios/…, videos/…), muss in "dateien" stehen.
                for verweis in re.findall(r'"path":\s*"((?:images|audios|videos)/[^"]+)"', json.dumps(i["inhalt"], ensure_ascii=False)):
                    if verweis not in vorhanden:
                        raise Fehler(f'{wo}: Der Inhalt verweist auf "{verweis}", die Datei steht aber nicht in "dateien".')
            if typ == "board":
                if not isinstance(i["spalten"], list) or not all(str(c).strip() for c in i["spalten"]) or not i["spalten"]:
                    raise Fehler(f'{wo}: "spalten" muss eine Liste von Spaltennamen sein.')
            if typ == "buch":
                if not isinstance(i["kapitel"], list) or not i["kapitel"]:
                    raise Fehler(f'{wo}: "kapitel" muss eine Liste mit mindestens einem Kapitel sein.')
                for k in i["kapitel"]:
                    if not isinstance(k, dict) or not k.get("titel") or not k.get("html"):
                        raise Fehler(f'{wo}: Jedes Kapitel braucht "titel" und "html".')
                if i["kapitel"][0].get("unterkapitel"):
                    raise Fehler(f"{wo}: Das erste Kapitel kann kein Unterkapitel sein.")
                for d in i.get("dateien", []):
                    self.datei_pruefen(d, wo)
            if typ == "datei":
                self.datei_pruefen(i["datei"], wo)
            if typ == "verzeichnis":
                if not isinstance(i["dateien"], list) or not i["dateien"]:
                    raise Fehler(f'{wo}: "dateien" muss eine Liste mit mindestens einer Datei sein.')
                for d in i["dateien"]:
                    self.datei_pruefen(d["pfad"] if isinstance(d, dict) else d, wo)
            if typ in ("textfeld", "textseite", "aufgabe"):
                for d in i.get("dateien", []):
                    self.datei_pruefen(d, wo)
            if typ == "unterabschnitt":
                if in_unterabschnitt:
                    raise Fehler(f"{wo}: Unterabschnitte dürfen nicht verschachtelt werden.")
                self.inhalte_pruefen(i.get("inhalte", []), f"{wo} (Unterabschnitt)", True)

    FEEDBACK_TYPEN = {"ueberschrift", "einfachauswahl", "mehrfachauswahl", "auswahlliste", "skala", "zahl", "kurztext", "langtext"}

    def feedback_pruefen(self, fragen, wo):
        if not isinstance(fragen, list) or not fragen:
            raise Fehler(f'{wo}: "fragen" muss eine Liste mit mindestens einer Frage sein.')
        for nr, f in enumerate(fragen, 1):
            art = f.get("art") if isinstance(f, dict) else None
            if art not in self.FEEDBACK_TYPEN:
                raise Fehler(f'{wo}, Frage {nr}: unbekannte "art" {art!r}. Erlaubt: {", ".join(sorted(self.FEEDBACK_TYPEN))}.')
            if not f.get("text"):
                raise Fehler(f'{wo}, Frage {nr}: "text" fehlt.')
            if art in ("einfachauswahl", "mehrfachauswahl", "auswahlliste", "skala"):
                if not isinstance(f.get("optionen"), list) or len(f["optionen"]) < 2:
                    raise Fehler(f'{wo}, Frage {nr}: "optionen" braucht mindestens zwei Einträge.')
            if art == "zahl" and not (isinstance(f.get("von"), (int, float)) and isinstance(f.get("bis"), (int, float))):
                raise Fehler(f'{wo}, Frage {nr}: "von" und "bis" müssen Zahlen sein.')

    def datei_pruefen(self, pfad, wo):
        if not isinstance(pfad, str) or not pfad.strip():
            raise Fehler(f"{wo}: Ein Dateipfad fehlt.")
        if not (self.basis / pfad).is_file():
            raise Fehler(f"{wo}: Datei nicht gefunden: {pfad} (gesucht ab {self.basis.resolve()})")

    # ---------- Dateien ----------
    def datei_aufnehmen(self, ctx, component, filearea, pfad, zielordner="/", itemid=0):
        """Nimmt eine Datei in die Sicherung auf und gibt die ID des files.xml-Eintrags zurück."""
        quelle = self.basis / pfad
        inhalt = quelle.read_bytes()
        pruefsumme = hashlib.sha1(inhalt).hexdigest()
        self.binaer[pruefsumme] = inhalt
        mime = mimetypes.guess_type(quelle.name)[0] or "application/octet-stream"
        return self.file_eintrag(ctx, component, filearea, zielordner, quelle.name, pruefsumme, len(inhalt), mime, itemid)

    def ordner_aufnehmen(self, ctx, component, filearea, zielordner, itemid=0):
        leer = hashlib.sha1(b"").hexdigest()   # Ordnereintrag, ohne Datei im Archiv (wie im Original)
        return self.file_eintrag(ctx, component, filearea, zielordner, ".", leer, 0, None, itemid)

    def file_eintrag(self, ctx, component, filearea, zielordner, name, pruefsumme, groesse, mime, itemid=0):
        fid = self.id.neu()
        n = NULL
        self.fileeintraege.append(
            f'  <file id="{fid}">\n    <contenthash>{pruefsumme}</contenthash>\n    <contextid>{ctx}</contextid>\n'
            f"    <component>{component}</component>\n    <filearea>{filearea}</filearea>\n    <itemid>{itemid}</itemid>\n"
            f"    <filepath>{x(zielordner)}</filepath>\n    <filename>{x(name)}</filename>\n    <userid>2</userid>\n"
            f"    <filesize>{groesse}</filesize>\n    <mimetype>{mime or n}</mimetype>\n    <status>0</status>\n"
            f"    <timecreated>{self.jetzt}</timecreated>\n    <timemodified>{self.jetzt}</timemodified>\n"
            f"    <source>{x(name) if name != '.' else n}</source>\n    <author>{n}</author>\n"
            f"    <license>{'U' if name != '.' else n}</license>\n    <sortorder>0</sortorder>\n"
            f"    <repositorytype>{n}</repositorytype>\n    <repositoryid>{n}</repositoryid>\n    <reference>{n}</reference>\n"
            "  </file>\n")
        return fid

    def dateien_zu(self, ctx, component, filearea, pfade, zielordner="/"):
        """Alle Dateien einer Liste plus den Ordnereintrag aufnehmen; gibt die IDs zurück."""
        ids = [self.datei_aufnehmen(ctx, component, filearea, p, zielordner) for p in pfade]
        ids.append(self.ordner_aufnehmen(ctx, component, filearea, zielordner))
        return ids

    @staticmethod
    def fileref(ids):
        if not ids:
            return ""
        return "  <fileref>\n" + "".join(f"    <file>\n      <id>{i}</id>\n    </file>\n" for i in ids) + "  </fileref>\n"

    # ---------- Aufbau ----------
    def bauen(self):
        s = self.spec
        haupt = [{"name": None, "beschreibung": "", "inhalte": s.get("allgemein", [])}] + s["abschnitte"]
        # Erst alle Hauptabschnitte nummerieren (0..n), Unterabschnitte bekommen die Nummern danach.
        geplant = []
        for nr, a in enumerate(haupt):
            sec = {"id": self.id.neu(), "number": nr, "name": a["name"],
                   "summary": a.get("beschreibung", ""), "sequence": [],
                   "parentcm": None, "itemid": None}
            self.sections.append(sec)
            geplant.append((sec, a.get("inhalte", [])))
        self.naechste_nummer = len(haupt)
        for sec, inhalte in geplant:
            self.settings.append(("section", f"section_{sec['id']}"))
            for inhalt in inhalte:
                self.aktivitaet(inhalt, sec, False)
        self.sections.sort(key=lambda sec: sec["number"])
        for sec in self.sections:
            self.section_schreiben(sec)
        self.kurs_schreiben()
        self.stammdateien()
        self.backup_xml()

    def aktivitaet(self, i, sec, insub):
        mod = TYPEN[i["typ"]]
        cmid, inst, ctx = self.id.neu(), self.id.neu(), self.id.neu()
        ordner = f"activities/{mod}_{cmid}"
        sec["sequence"].append(cmid)
        self.settings.append(("activity", f"{mod}_{cmid}"))
        inforef = "<inforef>\n</inforef>"
        grades = "  <grade_items>\n  </grade_items>\n"
        showdesc = 1

        fileids = []
        if mod == "label":
            fileids = self.dateien_zu(ctx, "mod_label", "intro", i.get("dateien", [])) if i.get("dateien") else []
            text = klartext(i["html"])
            name = text if len(text) <= 50 else text[:50] + "..."
            name = name or "Text- und Medienfeld"
            kern = (f"    <name>{x(name)}</name>\n    <intro>{x(i['html'])}</intro>\n"
                    f"    <introformat>1</introformat>\n    <timemodified>{self.jetzt}</timemodified>\n")
        elif mod == "page":
            name = i["name"]
            fileids = self.dateien_zu(ctx, "mod_page", "content", i.get("dateien", [])) if i.get("dateien") else []
            kern = (f"    <name>{x(name)}</name>\n    <intro>{x(i.get('beschreibung', ''))}</intro>\n"
                    f"    <introformat>1</introformat>\n    <content>{x(i['html'])}</content>\n"
                    "    <contentformat>1</contentformat>\n    <legacyfiles>0</legacyfiles>\n"
                    f"    <legacyfileslast>{NULL}</legacyfileslast>\n    <display>5</display>\n"
                    '    <displayoptions>a:2:{s:10:"printintro";s:1:"0";s:17:"printlastmodified";s:1:"0";}</displayoptions>\n'
                    f"    <revision>1</revision>\n    <timemodified>{self.jetzt}</timemodified>\n")
        elif mod == "url":
            name = i["name"]
            showdesc = 1 if i.get("beschreibung") else 0
            anzeige = 3 if i.get("neues_fenster", True) else 0
            kern = (f"    <name>{x(name)}</name>\n    <intro>{x(i.get('beschreibung', ''))}</intro>\n"
                    f"    <introformat>1</introformat>\n    <externalurl>{x(i['url'])}</externalurl>\n"
                    f"    <display>{anzeige}</display>\n    <displayoptions>a:0:{{}}</displayoptions>\n"
                    f"    <parameters>a:0:{{}}</parameters>\n    <timemodified>{self.jetzt}</timemodified>\n")
        elif mod == "choice":
            name = i["name"]
            optionen = "".join(
                f'      <option id="{self.id.neu()}">\n        <text>{x(o)}</text>\n'
                f"        <maxanswers>0</maxanswers>\n        <timemodified>{self.jetzt}</timemodified>\n      </option>\n"
                for o in i["optionen"])
            mehrfach = 1 if i.get("mehrfachauswahl") else 0
            kern = (f"    <name>{x(name)}</name>\n    <intro>{x(i['frage'])}</intro>\n    <introformat>1</introformat>\n"
                    "    <publish>0</publish>\n    <showresults>0</showresults>\n    <display>0</display>\n"
                    f"    <allowupdate>0</allowupdate>\n    <allowmultiple>{mehrfach}</allowmultiple>\n"
                    "    <showunanswered>0</showunanswered>\n    <limitanswers>0</limitanswers>\n"
                    f"    <timeopen>0</timeopen>\n    <timeclose>0</timeclose>\n    <timemodified>{self.jetzt}</timemodified>\n"
                    "    <completionsubmit>0</completionsubmit>\n    <showpreview>0</showpreview>\n"
                    "    <includeinactive>0</includeinactive>\n    <showavailable>0</showavailable>\n"
                    f"    <options>\n{optionen}    </options>\n    <answers>\n    </answers>\n")
        elif mod == "assign":
            name = i["name"]
            fileids = self.dateien_zu(ctx, "mod_assign", "introattachment", i.get("dateien", [])) if i.get("dateien") else []
            kern, grades, inforef = self.aufgabe(i, inst)
            inforef = inforef.replace("<inforef>\n", "<inforef>\n" + self.fileref(fileids), 1)
            self.dateien[f"{ordner}/grading.xml"] = (
                f'{XML}<areas>\n  <area id="{self.id.neu()}">\n    <areaname>submissions</areaname>\n'
                f"    <activemethod>{NULL}</activemethod>\n    <definitions>\n    </definitions>\n  </area>\n</areas>")
        elif mod == "checklist":
            name = i["name"]
            kern, grades, inforef = self.checkliste(i, inst)
        elif mod == "book":
            name = i["name"]
            showdesc = 1 if i.get("beschreibung") else 0
            kapitel = "".join(
                f'      <chapter id="{self.id.neu()}">\n        <pagenum>{nr}</pagenum>\n'
                f"        <subchapter>{1 if k.get('unterkapitel') else 0}</subchapter>\n        <title>{x(k['titel'])}</title>\n"
                f"        <content>{x(k['html'])}</content>\n        <contentformat>1</contentformat>\n        <hidden>0</hidden>\n"
                f"        <timemodified>{self.jetzt}</timemodified>\n        <importsrc></importsrc>\n      </chapter>\n"
                for nr, k in enumerate(i["kapitel"], 1))
            nummerierung = {"keine": 0, "zahlen": 1, "punkte": 2, "einrueckung": 3}.get(i.get("nummerierung", "zahlen"), 1)
            kern = (f"    <name>{x(name)}</name>\n    <intro>{x(i.get('beschreibung', ''))}</intro>\n    <introformat>1</introformat>\n"
                    f"    <numbering>{nummerierung}</numbering>\n    <navstyle>1</navstyle>\n    <customtitles>0</customtitles>\n"
                    f"    <timecreated>{self.jetzt}</timecreated>\n    <timemodified>{self.jetzt}</timemodified>\n"
                    f"    <chapters>\n{kapitel}    </chapters>\n    <chaptertags>\n    </chaptertags>\n")
        elif mod == "board":
            name = i["name"]
            showdesc = 1 if i.get("beschreibung") else 0
            spalten = "".join(
                f'      <column id="{self.id.neu()}">\n        <boardid>{inst}</boardid>\n        <name>{x(c)}</name>\n'
                f"        <sortorder>{nr}</sortorder>\n        <notes>\n        </notes>\n      </column>\n"
                for nr, c in enumerate(i["spalten"], 1))
            kern = (f"    <course>{self.courseid}</course>\n    <name>{x(name)}</name>\n    <timemodified>{self.jetzt}</timemodified>\n"
                    f"    <intro>{x(i.get('beschreibung', ''))}</intro>\n    <introformat>1</introformat>\n    <historyid>0</historyid>\n"
                    f"    <background_color>{x(i.get('farbe', 'gelb'))}</background_color>\n"
                    f"    <addrating>{1 if i.get('bewertung') else 0}</addrating>\n    <hideheaders>0</hideheaders>\n"
                    "    <sortby>3</sortby>\n    <postby>0</postby>\n"
                    f"    <userscanedit>{1 if i.get('bearbeiten_erlaubt') else 0}</userscanedit>\n    <singleusermode>0</singleusermode>\n"
                    f"    <completionnotes>0</completionnotes>\n    <embed>0</embed>\n    <columns>\n{spalten}    </columns>\n")
        elif mod == "kanban":
            name = i["name"]
            showdesc = 1 if i.get("beschreibung") else 0
            kern = (f"    <course>{self.courseid}</course>\n    <name>{x(name)}</name>\n    <intro>{x(i.get('beschreibung', ''))}</intro>\n"
                    f"    <introformat>1</introformat>\n    <userboards>{ {'keine': 0, 'zusaetzlich': 1, 'nur': 2}.get(i.get('eigene_tafeln', 'keine'), 0) }</userboards>\n"
                    "    <history>0</history>\n    <completioncreate>0</completioncreate>\n    <completioncomplete>0</completioncomplete>\n"
                    "    <boards>\n    </boards>\n")
        elif mod == "feedback":
            name = i["name"]
            showdesc = 1 if i.get("beschreibung") else 0
            kern = self.feedback(i)
        elif mod == "hvp":
            name = i["name"]
            lib, version = i["bibliothek"].split(" ")
            major, minor = version.split(".")
            fileids = []
            if i.get("dateien"):
                ordner_gesehen = set()
                for d in i["dateien"]:
                    pfad, ziel = (d["pfad"], d.get("ordner", "images")) if isinstance(d, dict) else (d, "images")
                    ziel = "/" + ziel.strip("/") + "/" if ziel.strip("/") else "/"
                    fileids.append(self.datei_aufnehmen(ctx, "mod_hvp", "content", pfad, ziel, inst))
                    ordner_gesehen.add(ziel)
                for o in sorted(ordner_gesehen | {"/"}):
                    fileids.append(self.ordner_aufnehmen(ctx, "mod_hvp", "content", o, inst))
            json_text = json.dumps(i["inhalt"], ensure_ascii=False, separators=(",", ":"))
            punkte = int(i.get("punkte", 10))
            n = NULL
            kern = (f"    <name>{x(name)}</name>\n    <machine_name>{lib}</machine_name>\n    <major_version>{major}</major_version>\n"
                    f"    <minor_version>{minor}</minor_version>\n    <intro>{x(i.get('beschreibung', ''))}</intro>\n    <introformat>1</introformat>\n"
                    f"    <json_content>{x(json_text)}</json_content>\n    <embed_type>div</embed_type>\n    <disable>14</disable>\n"
                    f"    <content_type>{n}</content_type>\n    <source>{n}</source>\n    <year_from>{n}</year_from>\n    <year_to>{n}</year_to>\n"
                    f"    <license_version>{n}</license_version>\n    <changes>[]</changes>\n    <license_extras>{n}</license_extras>\n"
                    f"    <author_comments>{n}</author_comments>\n    <slug></slug>\n    <timecreated>{self.jetzt}</timecreated>\n"
                    f"    <timemodified>{self.jetzt}</timemodified>\n    <authors>[]</authors>\n    <license>U</license>\n"
                    "    <completionpass>0</completionpass>\n    <content_user_data>\n    </content_user_data>\n")
            grades, inforef = self.bewertung("hvp", name, inst, punkte, "")
        elif mod == "journal":
            name = i["name"]
            punkte = int(i.get("punkte", 100))
            kern = (f"    <name>{x(name)}</name>\n    <intro>{x(i['schreibauftrag'])}</intro>\n    <introformat>1</introformat>\n"
                    f"    <days>{int(i.get('tage', 0))}</days>\n    <grade>{punkte}</grade>\n    <timemodified>{self.jetzt}</timemodified>\n"
                    "    <completion_create_entry>0</completion_create_entry>\n    <notifyteachers>1</notifyteachers>\n"
                    "    <notifystudents>1</notifystudents>\n    <entries>\n    </entries>\n")
            grades, inforef = self.bewertung("journal", name, inst, punkte, "")
        elif mod == "resource":
            name = i["name"]
            showdesc = 1 if i.get("beschreibung") else 0
            fileids = self.dateien_zu(ctx, "mod_resource", "content", [i["datei"]])
            anzeige = {"neues_fenster": 3, "einbetten": 1, "erzwingen": 4, "automatisch": 0}.get(i.get("anzeige", "neues_fenster"), 3)
            kern = (f"    <name>{x(name)}</name>\n    <intro>{x(i.get('beschreibung', ''))}</intro>\n    <introformat>1</introformat>\n"
                    f"    <tobemigrated>0</tobemigrated>\n    <legacyfiles>0</legacyfiles>\n    <legacyfileslast>{NULL}</legacyfileslast>\n"
                    f"    <display>{anzeige}</display>\n"
                    '    <displayoptions>a:2:{s:10:"printintro";i:1;s:8:"showtype";i:1;}</displayoptions>\n'
                    f"    <filterfiles>0</filterfiles>\n    <revision>1</revision>\n    <timemodified>{self.jetzt}</timemodified>\n")
        elif mod == "folder":
            name = i["name"]
            showdesc = 1 if i.get("beschreibung") else 0
            ordner_gesehen = set()
            for d in i["dateien"]:
                pfad, ziel = (d["pfad"], d.get("ordner", "")) if isinstance(d, dict) else (d, "")
                ziel = "/" + "/".join(t for t in ziel.replace("\\", "/").split("/") if t)
                ziel = ziel if ziel == "/" else ziel + "/"
                fileids.append(self.datei_aufnehmen(ctx, "mod_folder", "content", pfad, ziel))
                teile = [t for t in ziel.split("/") if t]
                for k in range(len(teile) + 1):
                    o = "/" + "/".join(teile[:k]) + ("/" if k else "")
                    if o not in ordner_gesehen:
                        ordner_gesehen.add(o)
                        fileids.append(self.ordner_aufnehmen(ctx, "mod_folder", "content", o))
            kern = (f"    <name>{x(name)}</name>\n    <intro>{x(i.get('beschreibung', ''))}</intro>\n    <introformat>1</introformat>\n"
                    f"    <revision>1</revision>\n    <timemodified>{self.jetzt}</timemodified>\n    <display>0</display>\n"
                    f"    <showexpanded>{1 if i.get('aufgeklappt', True) else 0}</showexpanded>\n"
                    f"    <forcedownload>1</forcedownload>\n    <studentedit>0</studentedit>\n")
        else:  # subsection
            name = i["name"]
            showdesc = 0
            kern = f"    <name>{x(name)}</name>\n    <timemodified>0</timemodified>\n"
            unter = {"id": self.id.neu(), "number": self.naechste_nummer, "name": name, "summary": "",
                     "sequence": [], "parentcm": cmid, "itemid": inst}
            self.naechste_nummer += 1
            self.sections.append(unter)

        self.activities.append({"modname": mod, "cmid": cmid, "sectionid": sec["id"],
                                "title": name, "insub": insub})
        leer = NULL if mod == "subsection" else ""
        self.dateien[f"{ordner}/{mod}.xml"] = (
            f'{XML}<activity id="{inst}" moduleid="{cmid}" modulename="{mod}" contextid="{ctx}">\n'
            f'  <{mod} id="{inst}">\n{kern}  </{mod}>\n</activity>')
        self.dateien[f"{ordner}/module.xml"] = (
            f'{XML}<module id="{cmid}" version="{MODULE_VERSION}">\n  <modulename>{mod}</modulename>\n'
            f"  <sectionid>{sec['id']}</sectionid>\n  <sectionnumber>{sec['number']}</sectionnumber>\n"
            f"  <idnumber>{leer}</idnumber>\n  <added>{self.jetzt}</added>\n  <score>0</score>\n  <indent>0</indent>\n"
            "  <visible>1</visible>\n  <visibleoncoursepage>1</visibleoncoursepage>\n  <visibleold>1</visibleold>\n"
            "  <groupmode>0</groupmode>\n  <groupingid>0</groupingid>\n  <completion>0</completion>\n"
            f"  <completiongradeitemnumber>{NULL}</completiongradeitemnumber>\n  <completionpassgrade>0</completionpassgrade>\n"
            "  <completionview>0</completionview>\n  <completionexpected>0</completionexpected>\n"
            f"  <availability>{NULL}</availability>\n  <showdescription>{showdesc}</showdescription>\n"
            f"  <downloadcontent>1</downloadcontent>\n  <lang>{leer}</lang>\n  <enableaitools>{NULL}</enableaitools>\n"
            f"  <enabledaiactions>{NULL}</enabledaiactions>\n  <tags>\n  </tags>\n</module>")
        if fileids and mod != "assign":
            inforef = inforef.replace("<inforef>\n", "<inforef>\n" + self.fileref(fileids), 1)
        self.dateien[f"{ordner}/inforef.xml"] = XML + inforef
        self.dateien[f"{ordner}/grades.xml"] = (
            f"{XML}<activity_gradebook>\n{grades}  <grade_letters>\n  </grade_letters>\n</activity_gradebook>")
        self.dateien[f"{ordner}/roles.xml"] = (
            f"{XML}<roles>\n  <role_overrides>\n  </role_overrides>\n  <role_assignments>\n  </role_assignments>\n</roles>")
        self.dateien[f"{ordner}/filters.xml"] = (
            f"{XML}<filters>\n  <filter_actives>\n  </filter_actives>\n  <filter_configs>\n  </filter_configs>\n</filters>")
        self.dateien[f"{ordner}/calendar.xml"] = f"{XML}<events>\n</events>"
        self.dateien[f"{ordner}/grade_history.xml"] = (
            f"{XML}<grade_history>\n  <grade_grades>\n  </grade_grades>\n</grade_history>")

        if mod == "subsection":
            self.settings.append(("section", f"section_{unter['id']}"))
            for inhalt in i.get("inhalte", []):
                self.aktivitaet(inhalt, unter, True)

    def aufgabe(self, i, inst):
        punkte = int(i.get("punkte", 100))
        abgabe = i.get("abgabe", "datei")
        datei = 1 if abgabe in ("datei", "beides") else 0
        text = 1 if abgabe in ("text", "beides") else 0
        configs = [
            ("mbsaudio", "assignsubmission", "enabled", 0),
            ("file", "assignsubmission", "enabled", datei),
            ("file", "assignsubmission", "maxfilesubmissions", 20),
            ("file", "assignsubmission", "maxsubmissionsizebytes", MAXBYTES),
            ("file", "assignsubmission", "filetypeslist", ""),
            ("comments", "assignsubmission", "enabled", 1),
            ("onlinetext", "assignsubmission", "enabled", text),
            ("aif", "assignfeedback", "enabled", 0),
            ("comments", "assignfeedback", "enabled", 1),
            ("comments", "assignfeedback", "commentinline", 0),
            ("editpdf", "assignfeedback", "enabled", 0),
            ("file", "assignfeedback", "enabled", 1),
            ("offline", "assignfeedback", "enabled", 0),
        ]
        cfg = "".join(
            f'      <plugin_config id="{self.id.neu()}">\n        <plugin>{p}</plugin>\n        <subtype>{st}</subtype>\n'
            f"        <name>{n}</name>\n        <value>{v}</value>\n      </plugin_config>\n"
            for p, st, n, v in configs)
        nullen = lambda *namen: "".join(f"    <{n}>0</{n}>\n" for n in namen)
        kern = (
            f"    <name>{x(i['name'])}</name>\n    <intro>{x(i['aufgabenstellung'])}</intro>\n    <introformat>1</introformat>\n"
            + nullen("alwaysshowdescription", "submissiondrafts", "sendnotifications", "sendlatenotifications")
            + "    <sendstudentnotifications>1</sendstudentnotifications>\n"
            + nullen("duedate", "cutoffdate", "gradingduedate", "allowsubmissionsfromdate")
            + f"    <grade>{punkte}</grade>\n    <timemodified>{self.jetzt}</timemodified>\n    <completionsubmit>1</completionsubmit>\n"
            + nullen("requiresubmissionstatement", "teamsubmission", "requireallteammemberssubmit",
                     "teamsubmissiongroupingid", "blindmarking", "hidegrader", "revealidentities")
            + "    <attemptreopenmethod>untilpass</attemptreopenmethod>\n    <maxattempts>1</maxattempts>\n"
            + nullen("markingworkflow", "markingallocation")
            + f"    <markercount>1</markercount>\n    <multimarkmethod>{NULL}</multimarkmethod>\n"
            + nullen("markinganonymous", "preventsubmissionnotingroup")
            + f"    <activity>{x(i.get('abgabehinweis', ''))}</activity>\n    <activityformat>1</activityformat>\n"
            + nullen("timelimit", "submissionattachments", "gradepenalty")
            + "".join(f"    <{n}>\n    </{n}>\n" for n in ("userflags", "allocatedmarkers", "submissions", "grades", "marks"))
            + f"    <plugin_configs>\n{cfg}    </plugin_configs>\n    <overrides>\n    </overrides>\n")
        grades, inforef = self.bewertung("assign", i["name"], inst, punkte, "")
        return kern, grades, inforef

    def bewertung(self, mod, name, inst, punkte, idnumber):
        gid = self.id.neu()
        self.gradesort += 1
        n = NULL
        grades = (
            f'  <grade_items>\n    <grade_item id="{gid}">\n      <categoryid>{self.gradecat}</categoryid>\n'
            f"      <itemname>{x(name)}</itemname>\n      <itemtype>mod</itemtype>\n      <itemmodule>{mod}</itemmodule>\n"
            f"      <iteminstance>{inst}</iteminstance>\n      <itemnumber>0</itemnumber>\n      <iteminfo>{n}</iteminfo>\n"
            f"      <idnumber>{idnumber}</idnumber>\n      <calculation>{n}</calculation>\n      <gradetype>1</gradetype>\n"
            f"      <grademax>{punkte}.00000</grademax>\n      <grademin>0.00000</grademin>\n      <scaleid>{n}</scaleid>\n"
            f"      <outcomeid>{n}</outcomeid>\n      <gradepass>0.00000</gradepass>\n      <multfactor>1.00000</multfactor>\n"
            "      <plusfactor>0.00000</plusfactor>\n      <aggregationcoef>0.00000</aggregationcoef>\n"
            "      <aggregationcoef2>0.00000</aggregationcoef2>\n      <weightoverride>0</weightoverride>\n"
            f"      <sortorder>{self.gradesort}</sortorder>\n      <display>0</display>\n      <decimals>{n}</decimals>\n"
            "      <hidden>0</hidden>\n      <locked>0</locked>\n      <locktime>0</locktime>\n      <needsupdate>0</needsupdate>\n"
            f"      <timecreated>{self.jetzt}</timecreated>\n      <timemodified>{self.jetzt}</timemodified>\n"
            "      <grade_grades>\n      </grade_grades>\n    </grade_item>\n  </grade_items>\n")
        inforef = (f"<inforef>\n  <grade_itemref>\n    <grade_item>\n      <id>{gid}</id>\n    </grade_item>\n"
                   "  </grade_itemref>\n</inforef>")
        return grades, inforef

    def checkliste(self, i, inst):
        eintraege = ""
        for pos, e in enumerate(i["eintraege"], 1):
            e = {"text": e} if isinstance(e, str) else e
            eintraege += (
                f'      <item id="{self.id.neu()}">\n        <userid>0</userid>\n'
                f"        <displaytext>{x(e['text'])}</displaytext>\n        <position>{pos}</position>\n"
                f"        <indent>{int(e.get('einrueckung', 0))}</indent>\n"
                f"        <itemoptional>{1 if e.get('optional') else 0}</itemoptional>\n        <duetime>0</duetime>\n"
                "        <colour>black</colour>\n        <moduleid>0</moduleid>\n        <hidden>0</hidden>\n"
                f"        <linkcourseid>{NULL}</linkcourseid>\n        <linkurl>{x(e.get('link', ''))}</linkurl>\n"
                f"        <openlinkinnewwindow>{1 if e.get('link') else 0}</openlinkinnewwindow>\n"
                "        <checks>\n        </checks>\n        <comments>\n        </comments>\n"
                "        <studentcomments>\n        </studentcomments>\n      </item>\n")
        eigene = 1 if i.get("eigene_eintraege", True) else 0
        kern = (
            f"    <name>{x(i['name'])}</name>\n    <intro>{x(i.get('beschreibung', ''))}</intro>\n    <introformat>1</introformat>\n"
            f"    <timecreated>{self.jetzt}</timecreated>\n    <timemodified>{self.jetzt}</timemodified>\n"
            f"    <useritemsallowed>{eigene}</useritemsallowed>\n    <studentcomments>0</studentcomments>\n"
            "    <teacheredit>0</teacheredit>\n    <theme>default</theme>\n    <duedatesoncalendar>0</duedatesoncalendar>\n"
            "    <teachercomments>1</teachercomments>\n    <maxgrade>100</maxgrade>\n    <autopopulate>0</autopopulate>\n"
            "    <autoupdate>1</autoupdate>\n    <completionpercent>0</completionpercent>\n"
            "    <completionpercenttype>percent</completionpercenttype>\n    <emailoncomplete>0</emailoncomplete>\n"
            f"    <lockteachermarks>0</lockteachermarks>\n    <items>\n{eintraege}    </items>\n")
        grades, inforef = self.bewertung("checklist", i["name"], inst, 100, NULL)
        return kern, grades, inforef

    def feedback(self, i):
        items = ""
        for pos, f in enumerate(i["fragen"], 1):
            art = f["art"]
            label = ""
            hasvalue = 1
            if art == "ueberschrift":
                typ, hasvalue, name, praes = "label", 0, "label", x(f["text"])
            else:
                name = x(f["text"])
                if art in ("einfachauswahl", "mehrfachauswahl", "auswahlliste"):
                    sub = {"einfachauswahl": "r", "mehrfachauswahl": "c", "auswahlliste": "d"}[art]
                    typ = "multichoice"
                    praes = sub + "&gt;&gt;&gt;&gt;&gt;" + "\n|".join(x(o) for o in f["optionen"])
                elif art == "skala":
                    typ = "multichoicerated"
                    praes = "r&gt;&gt;&gt;&gt;&gt;" + "|".join(f"{nr}####{x(o)}" for nr, o in enumerate(f["optionen"], 1))
                elif art == "zahl":
                    typ, praes = "numeric", f"{f['von']}|{f['bis']}"
                elif art == "kurztext":
                    typ, praes = "textfield", "30|255"
                else:
                    typ, praes = "textarea", "30|5"
            items += (f'      <item id="{self.id.neu()}">\n        <template>0</template>\n        <name>{name}</name>\n'
                      f"        <label>{label}</label>\n        <presentation>{praes}</presentation>\n        <typ>{typ}</typ>\n"
                      f"        <hasvalue>{hasvalue}</hasvalue>\n        <position>{pos}</position>\n"
                      f"        <required>{1 if f.get('pflicht') else 0}</required>\n        <dependitem>0</dependitem>\n"
                      "        <dependvalue></dependvalue>\n        <options></options>\n      </item>\n")
        return (f"    <name>{x(i['name'])}</name>\n    <intro>{x(i.get('beschreibung', ''))}</intro>\n    <introformat>1</introformat>\n"
                f"    <anonymous>{1 if i.get('anonym', True) else 2}</anonymous>\n    <email_notification>0</email_notification>\n"
                f"    <multiple_submit>{1 if i.get('mehrfach') else 0}</multiple_submit>\n    <autonumbering>0</autonumbering>\n"
                "    <site_after_submit></site_after_submit>\n"
                f"    <page_after_submit>{x(i.get('danke', ''))}</page_after_submit>\n    <page_after_submitformat>1</page_after_submitformat>\n"
                f"    <publish_stats>{1 if i.get('ergebnisse_zeigen') else 0}</publish_stats>\n    <timeopen>0</timeopen>\n    <timeclose>0</timeclose>\n"
                f"    <timemodified>{self.jetzt}</timemodified>\n    <completionsubmit>0</completionsubmit>\n"
                f"    <items>\n{items}    </items>\n    <completeds>\n    </completeds>\n")

    def section_schreiben(self, sec):
        ordner = f"sections/section_{sec['id']}"
        name = NULL if sec["name"] is None else x(sec["name"])
        komponente = "mod_subsection" if sec["parentcm"] else NULL
        itemid = sec["itemid"] if sec["parentcm"] else NULL
        self.dateien[f"{ordner}/section.xml"] = (
            f'{XML}<section id="{sec["id"]}">\n  <number>{sec["number"]}</number>\n  <name>{name}</name>\n'
            f"  <summary>{x(sec['summary'])}</summary>\n  <summaryformat>1</summaryformat>\n"
            f"  <sequence>{','.join(map(str, sec['sequence']))}</sequence>\n  <visible>1</visible>\n"
            f"  <availabilityjson>{NULL}</availabilityjson>\n  <component>{komponente}</component>\n"
            f"  <itemid>{itemid}</itemid>\n  <timemodified>{self.jetzt}</timemodified>\n</section>")
        self.dateien[f"{ordner}/inforef.xml"] = f"{XML}<inforef>\n</inforef>"

    def kurs_schreiben(self):
        s, n = self.spec, NULL
        fmt = s.get("format", "topics")
        optionen = "".join(
            f"    <courseformatoption>\n      <format>{fmt}</format>\n      <sectionid>0</sectionid>\n"
            f"      <name>{name}</name>\n      <value>{wert}</value>\n    </courseformatoption>\n"
            for name, wert in (("coursedisplay", 0), ("hiddensections", 1)))
        self.dateien["course/course.xml"] = (
            f'{XML}<course id="{self.courseid}" contextid="{self.coursectx}">\n'
            f"  <shortname>{x(s['kurzname'])}</shortname>\n  <fullname>{x(s['titel'])}</fullname>\n  <idnumber></idnumber>\n"
            f"  <summary>{x(s.get('beschreibung', ''))}</summary>\n  <summaryformat>1</summaryformat>\n  <format>{fmt}</format>\n"
            f"  <showgrades>1</showgrades>\n  <newsitems>0</newsitems>\n  <startdate>{self.jetzt}</startdate>\n  <enddate>0</enddate>\n"
            f"  <marker>0</marker>\n  <maxbytes>{MAXBYTES}</maxbytes>\n  <legacyfiles>0</legacyfiles>\n  <showreports>0</showreports>\n"
            "  <visible>1</visible>\n  <groupmode>0</groupmode>\n  <groupmodeforce>0</groupmodeforce>\n"
            "  <defaultgroupingid>0</defaultgroupingid>\n  <lang></lang>\n  <theme></theme>\n"
            f"  <timecreated>{self.jetzt}</timecreated>\n  <timemodified>{self.jetzt}</timemodified>\n  <requested>0</requested>\n"
            "  <showactivitydates>0</showactivitydates>\n  <showcompletionconditions>0</showcompletionconditions>\n"
            f"  <pdfexportfont>{n}</pdfexportfont>\n  <enablecompletion>1</enablecompletion>\n  <completionnotify>0</completionnotify>\n"
            f"  <enableaitools>{n}</enableaitools>\n  <plugin_local_mbslicenseinfo_course>\n    <metainfos>\n    </metainfos>\n"
            "  </plugin_local_mbslicenseinfo_course>\n"
            f'  <category id="1">\n    <name>Kursbau</name>\n    <description></description>\n  </category>\n'
            f"  <tags>\n  </tags>\n  <customfields>\n  </customfields>\n  <courseformatoptions>\n{optionen}  </courseformatoptions>\n</course>")
        felder = "".join(f"      <{f}>{n}</{f}>\n" for f in (
            "customint2", "customint3", "customint4", "customint5", "customint6", "customint7", "customint8",
            "customchar1", "customchar2", "customchar3", "customdec1", "customdec2",
            "customtext1", "customtext2", "customtext3", "customtext4"))
        self.dateien["course/enrolments.xml"] = (
            f'{XML}<enrolments>\n  <enrols>\n    <enrol id="{self.id.neu()}">\n      <enrol>manual</enrol>\n      <status>0</status>\n'
            f"      <name>{n}</name>\n      <enrolperiod>0</enrolperiod>\n      <enrolstartdate>0</enrolstartdate>\n"
            "      <enrolenddate>0</enrolenddate>\n      <expirynotify>0</expirynotify>\n      <expirythreshold>86400</expirythreshold>\n"
            f"      <notifyall>0</notifyall>\n      <password>{n}</password>\n      <cost>{n}</cost>\n      <currency>{n}</currency>\n"
            f"      <roleid>5</roleid>\n      <customint1>0</customint1>\n{felder}"
            f"      <timecreated>{self.jetzt}</timecreated>\n      <timemodified>{self.jetzt}</timemodified>\n"
            "      <user_enrolments>\n      </user_enrolments>\n    </enrol>\n  </enrols>\n</enrolments>")
        self.dateien["course/inforef.xml"] = (
            f"{XML}<inforef>\n  <roleref>\n    <role>\n      <id>5</id>\n    </role>\n  </roleref>\n</inforef>")
        self.dateien["course/roles.xml"] = (
            f"{XML}<roles>\n  <role_overrides>\n  </role_overrides>\n  <role_assignments>\n  </role_assignments>\n</roles>")
        self.dateien["course/filters.xml"] = (
            f"{XML}<filters>\n  <filter_actives>\n  </filter_actives>\n  <filter_configs>\n  </filter_configs>\n</filters>")
        self.dateien["course/calendar.xml"] = f"{XML}<events>\n</events>"
        self.dateien["course/completiondefaults.xml"] = f"{XML}<course_completion_defaults>\n</course_completion_defaults>"
        self.dateien["course/contentbank.xml"] = f"{XML}<contents>\n</contents>"

    def stammdateien(self):
        n, d = NULL, self.dateien
        d["badges.xml"] = f"{XML}<badges>\n</badges>"
        d["completion.xml"] = f"{XML}<course_completion>\n</course_completion>"
        d["files.xml"] = f"{XML}<files>\n" + "".join(self.fileeintraege) + "</files>"
        d["grade_history.xml"] = f"{XML}<grade_history>\n  <grade_grades>\n  </grade_grades>\n</grade_history>"
        d["groups.xml"] = (f"{XML}<groups>\n  <groupcustomfields>\n  </groupcustomfields>\n  <groupings>\n"
                           "    <groupingcustomfields>\n    </groupingcustomfields>\n  </groupings>\n</groups>")
        d["outcomes.xml"] = f"{XML}<outcomes_definition>\n</outcomes_definition>"
        d["questions.xml"] = f"{XML}<question_categories>\n</question_categories>"
        d["scales.xml"] = f"{XML}<scales_definition>\n</scales_definition>"
        d["roles.xml"] = (
            f'{XML}<roles_definition>\n  <role id="5">\n    <name>Schüler</name>\n    <shortname>student</shortname>\n'
            f"    <nameincourse>{n}</nameincourse>\n"
            "    <description>&lt;p&gt;Students generally have fewer privileges within a course.&lt;/p&gt;</description>\n"
            "    <sortorder>11</sortorder>\n    <archetype>student</archetype>\n  </role>\n</roles_definition>")
        d["gradebook.xml"] = (
            f'{XML}<gradebook>\n  <attributes>\n  </attributes>\n  <grade_categories>\n    <grade_category id="{self.gradecat}">\n'
            f"      <parent>{n}</parent>\n      <depth>1</depth>\n      <path>/{self.gradecat}/</path>\n      <fullname>?</fullname>\n"
            "      <aggregation>11</aggregation>\n      <keephigh>0</keephigh>\n      <droplow>0</droplow>\n"
            "      <aggregateonlygraded>1</aggregateonlygraded>\n      <aggregateoutcomes>0</aggregateoutcomes>\n"
            f"      <timecreated>{self.jetzt}</timecreated>\n      <timemodified>{self.jetzt}</timemodified>\n      <hidden>0</hidden>\n"
            f'    </grade_category>\n  </grade_categories>\n  <grade_items>\n    <grade_item id="{self.id.neu()}">\n'
            f"      <categoryid>{n}</categoryid>\n      <itemname>{n}</itemname>\n      <itemtype>course</itemtype>\n"
            f"      <itemmodule>{n}</itemmodule>\n      <iteminstance>{self.gradecat}</iteminstance>\n      <itemnumber>{n}</itemnumber>\n"
            f"      <iteminfo>{n}</iteminfo>\n      <idnumber>{n}</idnumber>\n      <calculation>{n}</calculation>\n"
            f"      <gradetype>1</gradetype>\n      <grademax>100.00000</grademax>\n      <grademin>0.00000</grademin>\n"
            f"      <scaleid>{n}</scaleid>\n      <outcomeid>{n}</outcomeid>\n      <gradepass>0.00000</gradepass>\n"
            "      <multfactor>1.00000</multfactor>\n      <plusfactor>0.00000</plusfactor>\n"
            "      <aggregationcoef>0.00000</aggregationcoef>\n      <aggregationcoef2>0.00000</aggregationcoef2>\n"
            f"      <weightoverride>0</weightoverride>\n      <sortorder>1</sortorder>\n      <display>0</display>\n"
            f"      <decimals>{n}</decimals>\n      <hidden>0</hidden>\n      <locked>0</locked>\n      <locktime>0</locktime>\n"
            f"      <needsupdate>0</needsupdate>\n      <timecreated>{self.jetzt}</timecreated>\n"
            f"      <timemodified>{self.jetzt}</timemodified>\n      <grade_grades>\n      </grade_grades>\n    </grade_item>\n"
            "  </grade_items>\n  <grade_letters>\n  </grade_letters>\n  <grade_settings>\n    <grade_setting id=\"\">\n"
            "      <name>minmaxtouse</name>\n      <value>1</value>\n    </grade_setting>\n  </grade_settings>\n</gradebook>")
        d["moodle_backup.log"] = ""

    def backup_xml(self):
        s = self.spec
        self.dateiname = f"sicherung-moodle2-course-{self.courseid}-{slug(s['kurzname'])}-" \
                         f"{time.strftime('%Y%m%d-%H%M', time.localtime(self.jetzt))}-nu.mbz"
        akt = "".join(
            f"        <activity>\n          <moduleid>{a['cmid']}</moduleid>\n          <sectionid>{a['sectionid']}</sectionid>\n"
            f"          <modulename>{a['modname']}</modulename>\n          <title>{x(a['title'])}</title>\n"
            f"          <directory>activities/{a['modname']}_{a['cmid']}</directory>\n"
            f"          <insubsection>{'1' if a['insub'] else ''}</insubsection>\n        </activity>\n"
            for a in self.activities)
        # Reihenfolge wie im Original: Abschnitt 0, Unterabschnitte, dann die übrigen Hauptabschnitte
        reihenfolge = sorted(self.sections, key=lambda c: (c["number"] != 0, not c["parentcm"], c["number"]))
        sec = "".join(
            f"        <section>\n          <sectionid>{c['id']}</sectionid>\n"
            f"          <title>{x(c['name']) if c['name'] is not None else c['number']}</title>\n"
            f"          <directory>sections/section_{c['id']}</directory>\n"
            f"          <parentcmid>{c['parentcm'] or ''}</parentcmid>\n"
            f"          <modname>{'subsection' if c['parentcm'] else ''}</modname>\n        </section>\n"
            for c in reihenfolge)
        einst = "".join(
            f"      <setting>\n        <level>root</level>\n        <name>{n}</name>\n        <value>{v}</value>\n      </setting>\n"
            for n, v in [("filename", self.dateiname)] + ROOT_SETTINGS)
        for level, key in self.settings:
            for endung, wert in (("included", 1), ("userinfo", 0)):
                einst += (f"      <setting>\n        <level>{level}</level>\n        <{level}>{key}</{level}>\n"
                          f"        <name>{key}_{endung}</name>\n        <value>{wert}</value>\n      </setting>\n")
        kennung = hashlib.md5(f"{self.dateiname}{self.jetzt}".encode()).hexdigest()
        self.dateien["moodle_backup.xml"] = (
            f"{XML}<moodle_backup>\n  <information>\n    <name>{self.dateiname}</name>\n"
            f"    <moodle_version>{MOODLE_VERSION}</moodle_version>\n    <moodle_release>{MOODLE_RELEASE}</moodle_release>\n"
            f"    <backup_version>{BACKUP_VERSION}</backup_version>\n    <backup_release>{BACKUP_RELEASE}</backup_release>\n"
            f"    <backup_date>{self.jetzt}</backup_date>\n    <mnet_remoteusers>0</mnet_remoteusers>\n"
            "    <include_files>1</include_files>\n"
            "    <include_file_references_to_external_content>0</include_file_references_to_external_content>\n"
            "    <original_wwwroot>https://kursbau.invalid</original_wwwroot>\n"
            f"    <original_site_identifier_hash>{hashlib.md5(b'mebis-kursbau').hexdigest()}</original_site_identifier_hash>\n"
            f"    <original_course_id>{self.courseid}</original_course_id>\n"
            f"    <original_course_format>{s.get('format', 'topics')}</original_course_format>\n"
            f"    <original_course_fullname>{x(s['titel'])}</original_course_fullname>\n"
            f"    <original_course_shortname>{x(s['kurzname'])}</original_course_shortname>\n"
            f"    <original_course_startdate>{self.jetzt}</original_course_startdate>\n"
            "    <original_course_enddate>0</original_course_enddate>\n"
            f"    <original_course_contextid>{self.coursectx}</original_course_contextid>\n"
            "    <original_system_contextid>1</original_system_contextid>\n"
            f'    <details>\n      <detail backup_id="{kennung}">\n        <type>course</type>\n        <format>moodle2</format>\n'
            "        <interactive>1</interactive>\n        <mode>10</mode>\n        <execution>1</execution>\n"
            "        <executiontime>0</executiontime>\n      </detail>\n    </details>\n"
            f"    <contents>\n      <activities>\n{akt}      </activities>\n      <sections>\n{sec}      </sections>\n"
            f"      <course>\n        <courseid>{self.courseid}</courseid>\n        <title>{x(s['kurzname'])}</title>\n"
            "        <directory>course</directory>\n      </course>\n    </contents>\n"
            f"    <settings>\n{einst}    </settings>\n  </information>\n</moodle_backup>")

    # ---------- Archiv ----------
    def packen(self, ziel):
        pfade = sorted(self.dateien)
        daten = {p: self.dateien[p].encode("utf-8") for p in pfade}
        for h, inhalt in sorted(self.binaer.items()):
            pfad = f"files/{h[:2]}/{h}"
            daten[pfad] = inhalt
            pfade.append(pfad)
        pfade.sort()
        ordner = sorted({str(p).replace("\\", "/") + "/" for pfad in pfade for p in Path(pfad).parents if str(p) != "."})
        zeilen = [f"{o}\td\t0\t?" for o in ordner] + [f"{p}\tf\t{len(daten[p])}\t{self.jetzt}" for p in pfade]
        index = (f"Moodle archive file index. Count: {len(zeilen)}\n" + "\n".join(zeilen) + "\n").encode("utf-8")
        with tarfile.open(ziel, "w:gz", format=tarfile.USTAR_FORMAT) as tar:
            def rein(name, inhalt, ist_ordner=False):
                info = tarfile.TarInfo(name.rstrip("/"))
                info.mtime = self.jetzt
                if ist_ordner:
                    info.type, info.mode = tarfile.DIRTYPE, 0o755
                    tar.addfile(info)
                else:
                    info.size, info.mode = len(inhalt), 0o644
                    tar.addfile(info, io.BytesIO(inhalt))
            rein(".ARCHIVE_INDEX", index)
            for o in ordner:
                rein(o, b"", True)
            for p in pfade:
                rein(p, daten[p])


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "kurs"


def video_warnung(inhalt, wo):
    """Warnt, wenn ein eingebettetes Video und zusätzlich ein YouTube-Link im selben Inhalt stehen (Video erscheint sonst doppelt)."""
    import re
    text = html.unescape(json.dumps(inhalt, ensure_ascii=False))
    if re.search(r"<iframe[^>]+youtube", text) and re.search(r"youtube\.com/watch|youtu\.be/", text):
        print(f"Warnung: {wo}: eingebettetes YouTube-Video und zusätzlich ein YouTube-Link. "
              "Die Lernplattform zeigt das Video dann doppelt. Den Link entfernen (siehe module/video/README.md).", file=sys.stderr)


def h5p_dateien(spec, basis, zielordner):
    """Schreibt jede H5P-Übung der Kursbeschreibung als eigene .h5p-Datei (zum Hochladen in den Inhaltsspeicher)."""
    import re, zipfile
    zielordner.mkdir(parents=True, exist_ok=True)
    gefunden = []
    for abschnitt in [{"inhalte": spec.get("allgemein", [])}] + spec.get("abschnitte", []):
        for i in abschnitt.get("inhalte", []):
            if i.get("typ") == "h5p":
                gefunden.append(i)
    if not gefunden:
        raise Fehler("Die Kursbeschreibung enthält keine H5P-Übung.")
    erzeugt = []
    for i in gefunden:
        lib, version = i["bibliothek"].split(" ")
        major, minor = version.split(".")
        inhalt_text = json.dumps(i["inhalt"], ensure_ascii=False, separators=(",", ":"))
        # Zusammengesetzte Typen (Course Presentation, Interactive Video, Column ...) verwenden weitere Bibliotheken im Inhalt;
        # H5P verlangt sie beim Hochladen auch in h5p.json (preloadedDependencies).
        abhaengig = {lib: (major, minor)}
        for m in re.finditer(r'"library":\s*"(H5P\.\w+) (\d+)\.(\d+)"', inhalt_text):
            abhaengig.setdefault(m.group(1), (m.group(2), m.group(3)))
        h5p_json = {"title": i["name"], "language": "de", "mainLibrary": lib, "embedTypes": ["iframe"], "license": "U",
                    "preloadedDependencies": [{"machineName": n, "majorVersion": v[0], "minorVersion": v[1]} for n, v in abhaengig.items()]}
        name = re.sub(r"[^\w\-]+", "-", i["name"]).strip("-") or "h5p"
        pfad = zielordner / (name + ".h5p")
        with zipfile.ZipFile(pfad, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("content/content.json", inhalt_text)
            z.writestr("h5p.json", json.dumps(h5p_json, ensure_ascii=False, separators=(",", ":")))
            for d in i.get("dateien", []):
                p = Path(d["pfad"] if isinstance(d, dict) else d)
                ordner = (d.get("ordner", "images") if isinstance(d, dict) else "images").strip("/") or "images"   # images, audios oder videos
                p = p if p.is_absolute() else basis / p
                if not p.is_file():
                    raise Fehler(f"Datei fehlt: {p}")
                z.write(p, f"content/{ordner}/" + p.name)
        erzeugt.append(pfad)
    return erzeugt


def main(argv):
    # Umlaute in den Meldungen auch auf Windows-Konsolen (cp1252) sauber ausgeben
    for strom in (sys.stdout, sys.stderr):
        try:
            strom.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    if len(argv) >= 3 and argv[2] == "--h5p":
        try:
            spec = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
            ordner = Path(argv[3]) if len(argv) == 4 else Path(".")
            for p in h5p_dateien(spec, Path(argv[1]).parent, ordner):
                print(f"Erzeugt: {p}")
        except (Fehler, json.JSONDecodeError, OSError, KeyError) as f:
            print(f"Fehler: {f}")
            return 1
        return 0
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    try:
        spec = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
        kurs = Kurs(spec, Path(argv[1]).parent)
    except (Fehler, json.JSONDecodeError, OSError) as f:
        print(f"Fehler: {f}")
        return 1
    ziel = Path(argv[2]) if len(argv) == 3 else Path(kurs.dateiname)
    kurs.packen(ziel)
    print(f"Erzeugt: {ziel}  ({len(kurs.sections)} Abschnitte, {len(kurs.activities)} Aktivitäten)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
