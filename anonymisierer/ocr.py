"""OCR (Texterkennung für eingescannte PDFs) auf Basis des in PyMuPDF eingebauten Tesseract.

Öffentliche Schnittstelle (CONTRACT.md, CONTRACT_V2.md 12.3):
    _tessdata_finden()                      Sprachdaten-Ordner suchen (Projekt-tessdata zuerst)
    seiten_pruefung(seite)                  EINE Heuristik für Analyse, Schwärzung und Kontrolle:
                                            SeitenPruefung(modus, bereiche, zeichen, bildanteil, meldungen);
                                            auch unlesbare Textebene, Text in Mustern, Text als Vektorpfade
    textebene_pruefen(seite), schrift_unlesbar(text), paar_bewertung(text), vektortext_bereiche(seite),
    muster_mit_text(seite)                  Bausteine dieser Entscheidung (Befunde R-02, R-03; verdächtige Schriften
                                            entscheidet eine OCR-Probe ihrer Textläufe)
    pruefung_merken()                       Kontext: Seitenprüfung je Seite nur einmal (Seitenmodell)
    drehung_entfernen(seite)                /Rotate entfernen, sichtbarer Ausschnitt bleibt exakt (Befund R-05)
    strukturbaum_entfernen(doc)             vor dem Rendern: Strukturbaum-Zyklen lassen MuPDF 1.28 hängen
    strukturbaum_ausgeblendet(doc)          dasselbe nur für einen with-Block (Dokument bleibt danach unverändert)
    render_dpi(seite, clip, dpi), render_aufloesung(...)
                                            Renderauflösung der OCR (mit Grund), riesige Seiten begrenzt (Befund R-06)
    ocr_noetig(seite, meldungen=None)       "nein" | "seite" | "bilder"   (= seiten_pruefung(...).modus)
    bild_bereiche(seite, meldungen=None)    relevante Bildbereiche (= seiten_pruefung(...).bereiche)
    woerter_zu_zeilen(woerter, winkel=None, schraeg=None)
                                            robuste Zeilenbildung für OCR-Wörter -> list[list[Wort]]
                                            (gerade gerückt; Etikett und Wert derselben Höhe = eine Zeile)
    woerter_zu_text(woerter, winkel=None)   Text aus woerter_zu_zeilen (Zeilen "\\n", Wörter " ")
    lesekasten(w, winkel, schraeg)          Wortkasten in gerade gerückten Lesekoordinaten
    ausrichtung_der_woerter(woerter)        (winkel, schraeg) einer Wortliste (aus den 10-Tupeln)
    tessdata_mit_einstellungen(tessdata, sprache, einstellungen=None)
                                            Ordner mit traineddata-Kopie samt Tesseract-Einstellungen
    schraeglage_schaetzen(grau), hintergrund_ungleichmaessig(grau), hintergrund_herausrechnen(grau)
    class OcrDienst                         OCR im Prozess-Pool (Start-Methode "spawn"):
        woerter / ergebnis / text / winkel / winkel_falls_bekannt / kammfelder_falls_bekannt / vorab /
        selbsttest / abbrechen / zuruecksetzen / schliessen (Context-Manager)
Kompatibilität für ältere Aufrufer: ist_scan_seite(seite), ocr_textpage(seite).

Kammfelder (Kästchen „je Kästchen ein Zeichen“, kammraster.py): Vor jeder vollen Lesung sucht die OCR Kästchenreihen
im Rendering, übermalt ihre Linien und Wände weiß (sonst hält die Seitenaufteilung die Kästchen für Grafik und
verwirft Werte samt Feldnamen) und liest die Felder ein zweites Mal für sich (KAMM_PSM); je Feld zählt die bessere
Lesung. ergebnis()["kammfelder"] gibt die Felder in Seitenkoordinaten weiter ({"rahmen", "kaesten", "gefuellt",
"offen"}) – an das Seitenmodell (Seite.kammfelder, Erkennung struktur.kammfeld_scan) und über die Schwärzung an die
Restrisiko-Prüfung der Ausgabe.

Koordinaten: Alle Wörter (x0, y0, x1, y1, text[, block, zeile, wort, winkel, schraeg]) beziehen sich auf die
Seite NACH drehung_entfernen() (= Koordinaten der gedrehten Ansicht, wie get_text sie auf der Originalseite
liefert). Ein Wort ist ein 5-Tupel (woerter()) bzw. 10-Tupel (ergebnis()["woerter"]):
die letzten beiden Werte sind die erkannte Ausrichtung (0/90/180/270) und die für die OCR herausgedrehte
Schräglage in Grad (0, wenn die Seite nicht gerade gerückt wurde) – so trägt jede Wortliste (auch der ocr_cache
zwischen Analyse und Schwärzung) alles, was die Zeilenbildung braucht, und Analyse, Schwärzung und Kontrolle
bilden dieselben Zeilen.

Seitenaufteilung (Messung Phase 3): PyMuPDF reicht keine Parameter an das eingebaute Tesseract durch, das
deshalb mit seiner Bibliotheks-Voreinstellung PSM 6 ("ein einheitlicher Textblock") liest. Zweispaltige
Briefköpfe werden so verzahnt ("04109 Leipzi Telefon pzig"), auf schrägen Tabellen-Scans fällt jede zweite
Zeile aus. Volle Lesungen laufen deshalb mit PSM 3 (automatische Seitenaufteilung wie die Tesseract-
Kommandozeile): Die Einstellung steht in der Komponente "config" einer Kopie der traineddata-Datei
(tessdata_mit_einstellungen), die Tesseract beim Laden übernimmt. Gemessen auf den Scan-Seiten des
Entwicklungskorpus: 79 % -> 93 % der Wahrheitstexte im OCR-Text bei +10 % OCR-Zeit. Die Ausrichtungsproben
(100 dpi) bleiben bei PSM 6 – dafür sind ihre Schwellen gemessen.

Ausrichtung (Gutachten S-01/PERF-02): Gedrehter Text liefert bei Tesseract keinen erkennbaren Müll,
sondern wortähnlichen Buchstabensalat ("youyseN uuewlesjsnyy"). Maß ist deshalb der Anteil "starker"
Wörter: häufige deutsche (und einige englische) Wörter ab drei Buchstaben sowie wohlgeformte Daten,
Beträge, IBAN-Anfänge, E-Mail-Adressen. Aufrechte Seiten liegen bei 0,12-0,60, gedrehte bei 0,00-0,02.
Reihenfolge: 0° zuerst; ist 0° nicht klar plausibel, wird IMMER 180° gelesen; 90°/270° nur, wenn weder
0° noch 180° plausibel sind. Eine Drehung gewinnt nur, wenn sie deutlich besser ist als 0° (aufrechte
Code-Tabellen bleiben bei 0°). Bleibt die beste Lesung unplausibel: Meldung OCR_UNPLAUSIBEL.
"""

import concurrent.futures
import concurrent.futures.process  # registriert sein Beenden-Hook vor unserem (siehe _beim_beenden)
import contextlib
import hashlib
import math
import multiprocessing
import os
import re
import struct
import sys
import tempfile
import threading
import time
import unicodedata
import warnings
import weakref
from pathlib import Path
from typing import NamedTuple

try:
    import pymupdf as fitz
except ImportError:  # ältere PyMuPDF-Versionen kennen nur den Namen "fitz"
    import fitz

from . import kammraster as _kammraster

Wort = tuple  # (x0, y0, x1, y1, text) bzw. (x0, y0, x1, y1, text, block, zeile, wort)

PROJEKTWURZEL = Path(__file__).resolve().parent.parent

# ----------------------------------------------------------------------
# Schwellen der Seiten-Heuristik (ocr_noetig / bild_bereiche) – EINE Quelle für alle Nutzer
# ----------------------------------------------------------------------
BILD_ABSTAND_PT = 2.0         # Bilder, die sich bis auf diesen Abstand nähern, bilden EINEN Bereich
                              # (Kacheln, Streifen-Scans aus 50-300 Bändern, PERF-03)
MIN_BILD_ANTEIL = 0.0025      # zusammengefasste Bereiche unter 0,25 % der Seitenfläche (Icons, Aufzählungs-
                              # zeichen) zählen nicht; ein Stempel- oder Unterschriftsbild (ca. 80 x 30 pt)
                              # liegt darüber. Die Schwelle gilt NACH dem Zusammenfassen.
MIN_BILD_KANTE_PT = 6.0       # schmaler als 6 pt (Linien, Rahmen als Bild) trägt keinen lesbaren Text
SCAN_BILD_ANTEIL = 0.20       # ab 20 % Bildfläche (in Summe) gilt eine textarme Seite als Scan
WENIG_TEXT_ZEICHEN = 200      # weniger sichtbare Zeichen = textarm (Stempel, Faxkopf, Seitenzahl, DMS-Fuß)
AUSRICHTUNG_BILD_ANTEIL = 0.20  # Bildbereiche ab dieser Größe bekommen ebenfalls die Ausrichtungssuche

# Textebene ohne lesbare Zeichen (Befund R-02: falsche/fehlende ToUnicode, Type3 ohne Unicode). Gemessen je Schrift
# einer Seite: Entwicklungs- und Prüfkorpora (über 700 Schrift-Seiten) liegen bei 0 % seltsamen Zeichen, höchstens
# 1,5 % Sonderzeichen (E-Mail-Ausdrucke: "<", ">", "_") und finden in jedem Fließtext häufige Wörter; Überschriften
# ("Besondere Vereinbarungen") haben keine, aber höchstens 11 Wörter ohne Sonderzeichen. Zeichensalat: 100 %
# U+FFFD, bzw. 0 häufige Wörter bei 12-32 % Sonderzeichen ("Pd{#Pxvwhupdqq", "AMn!AecdQb^M__").
SALAT_SELTSAM_MIN = 8         # so viele U+FFFD-/Steuer-/Private-Use-Zeichen einer Schrift …
SALAT_SELTSAM_ANTEIL = 0.25   # … mit diesem Anteil an ihren Zeichen: Textebene unlesbar
SALAT_MIN_ZEICHEN = 30        # Zeichensalat ohne seltsame Zeichen: Schrift mit mindestens 30 Zeichen …
SALAT_MIN_WOERTER = 6         # … und 6 Wörtern, keinem häufigen Wort …
SALAT_SONDER_ANTEIL = 0.05    # … und >= 5 % Sonderzeichen (# { } ^ _ [ ] = | ~ ` \ < > $ !) oder …
SALAT_WORTLAENGE = 20.0       # … mittlerer "Wortlänge" ab 20 (Leerzeichen sind mitverschlüsselt)
_SALAT_SONDERZEICHEN = frozenset("#{}^_][=|~`\\<>$!")
_SYMBOLSCHRIFTEN = ("wingding", "webding", "dingbat", "symbol", "marlett")  # Aufzählungszeichen in Private Use
# Zeichensalat aus druckbaren Zeichen (Befund R-02, Runde 2): Erzeuger, die Glyphennummern als Unicode ausgeben
# (Identitäts-ToUnicode, /ToUnicode /Identity-H: "Muster" -> "0XVWHU", Leerzeichen und Ziffern werden Steuerzeichen),
# und falsche Zuordnungen Buchstabe -> Buchstabe ("Pxvwhupdqq"). Gemessen je Schrift: ganze Seiten liegen bei 21-23 %
# seltsamen Zeichen, ein fetter Name bei 1 von 14 – zu wenig für die Regeln oben. Verdächtig ist deshalb jede
# Schrift mit seltsamen Zeichen, mit Unicode = Glyphennummer oder mit Buchstabenpaaren wie Salat (Paarbewertung
# unten); ob die Textebene zu den gezeichneten Glyphen passt, entscheidet eine OCR-Probe ihrer Textläufe. Gemessen
# auf den Entwicklungskorpora (364 Schrift-Seiten) und 188 fremden PDFs (1042 Schrift-Seiten): deutsche Texte
# bewerten 0,75-3,0 (Ausnahme maschinenlesbare Ausweiszeilen), Caesar-/Zufallsersetzungen und Glyphennummern zu
# 96-100 % unter 0,5; Glyphennummern als Unicode gab es nur bei Schriften, deren Glyphen nach Unicode geordnet sind
# (lesbar – die Probe bestätigt das).
IDENTITAET_ANTEIL = 0.8       # so viele sichtbare Zeichen mit Unicode == Glyphennummer: verdächtig
PAAR_MIN = 6                  # Buchstabenpaare (mit Wortanfang/-ende), ab denen die Paarbewertung zählt …
PAAR_SCHWELLE = 0.5           # … und darunter verdächtig ist; unter 0 (ab 16 Paaren) gilt das als starkes Zeichen
PAAR_STARK_MIN = 16
PROBE_MIN_ZEICHEN = 3         # Schriften mit weniger sichtbaren Zeichen werden nicht geprüft (Aufzählungszeichen)
PROBE_MAX_LAEUFE = 3          # je Schrift höchstens so viele Textläufe per OCR lesen …
PROBE_GENUG = 12              # … und aufhören, sobald die OCR so viele Buchstaben/Ziffern gelesen hat
PROBE_MAX_SCHRIFTEN = 6       # je Seite höchstens so viele Schriften prüfen (übrige verdächtige: siehe _schrift_stufe)
PROBE_ZEILE_PX = 48           # die Probe rendert eine Zeile etwa so hoch (150-400 dpi, höchstens 4 MP)
PROBE_MIN_DPI, PROBE_MAX_DPI, PROBE_MAX_PIXEL = 150, 400, 4_000_000
PROBE_GLEICH = 0.5            # Ähnlichkeit OCR <-> Textebene (Buchstaben und Ziffern in Lesefolge), ab der sie passen
PROBE_MIN_GELESEN = 3         # die OCR muss mindestens so viele Buchstaben/Ziffern lesen, sonst keine Aussage
# Bewertung der Buchstabenpaare: log2(Anteil des Paars x Anzahl möglicher Paare), gerundet auf -6..+4 und als
# Zeichen chr(ord("a") + Wert + 6) abgelegt; "a" = unbekannt. Zeilen: erstes Zeichen "^" (Wortanfang), a-z, ä, ö,
# ü, ß; Spalten: zweites Zeichen "$" (Wortende), a-z, ä, ö, ü, ß. Gezählt über die Wörter (Typen) der Wortlisten
# in anonymisierer/daten (Allerwelts-, Formular-, Berufs- und Diagnosewörter dreifach, Vor- und Nachnamen aller
# Herkunftsländer einfach) und _HAEUFIGE_WOERTER (Stand Runde 2).
_PAAR_ERSTE = "^abcdefghijklmnopqrstuvwxyzäöüß"
_PAAR_ZWEITE = "$abcdefghijklmnopqrstuvwxyzäöüß"
_PAARE = (
    "ajjghiiiihgiiihgieijigihcehcdea iehhhdhiifdgihjdgajiiiedeeeaaae ehdadjccdgcbfbegaaggdgacaccecfa "
    "ceacafaakeahcaafaacacdaaabcaaaa hhdadjcdeiadfdffbaggehddaebbaba kghihfghhkcgjhkfgakiihffedfaaac "
    "gidaahgcbgachddgcahfhgccaacfefa jgcackcddhafgdeebahjehbbaccdbda hieacjdcdhaehghgcaifihdfaecgfea "
    "hgfigjghecdhigkhecgjjdfcbdgbaab cfaaaeaaadaaaaaeaaaaaeaaaaadaaa gicacicdegadgdeiaahfhhcdabcddea "
    "hifdhjgfdicfifeheaeghhfdaeefdea hiebdiccbiaddhdgfacffgadadcdeca kigejihkfichffhgebgiihffachebca "
    "gegfgdfgfddfhhiegaihgfffccfaaac ehaaahhafgabgabggahefeaaabadaaa aaaaaaaaabaaaaaaaaaaaeaaaaaaaaa "
    "jjhehjghgjdhghgifagiiifgadhgdga iihjfjgggichfgfhhbgikhgfagfebda jifbdkefhjaegefheaiihiffadigeea "
    "fefgfghgeebfghkdgahihdcccbdaaae egaaajaaagaababgaabaabbaaaaabaa ehaaaiaaahaababfaabdaeaaaaaebba "
    "ccaaacaaaeabaaaabaaadaaaaaaaaaa ffadcdabacacddedeacgddaaaaaaaaa hgebbicdchaddccecacdfhdeadccbea "
    "aaaefaeffaaaeegaaagegeaaaaaaaaa aabdbaceeaaccacabagdbaaaaabaaab aaffaafdgaaaecfaaafedaaaaaaaaab "
    "cabaaeabaaaaaadaaaabaaaaaaaaaaa "
)
_PAAR_WERT = {(a, b): ord(zeile[j]) - ord("a") - 6
              for a, zeile in zip(_PAAR_ERSTE, _PAARE.split()) for j, b in enumerate(_PAAR_ZWEITE)}
_PAAR_WORT = re.compile(r"[a-zäöüß]+")
VERBORGEN_MIN_ZEICHEN = 10    # sichtbar gezeichnete Zeichen, die die Textextraktion nicht liefert (Kachelmuster)
# Text als Vektorpfade (Befund R-03: "Text als Grafik drucken", Druckdaten mit Kurven): viele kleine Umrisse. Gezählt
# werden Glyphenformen – Teilpfade gefüllter UND gestrichener Pfade mit mindestens zwei Kurven- oder Schrägsegmenten,
# höchstens 60 x 40 pt groß; Kurven sind keine Pflicht (Druckertreiber und "In Polygon umwandeln" lösen sie in
# Linienzüge auf), ein Pfad darf eine Zeile, einen Textblock oder die ganze Seite umfassen (zusammengesetzte Umrisse,
# "In Pfade umwandeln") und Strichschrift (CAD/SHX) ist nur gestrichen. Rechtecke, waagerechte und senkrechte Linien
# (Tabellen) zählen nicht. Gemessen: Korpora 0 solche Bereiche je Seite, eine Textseite als Kurven, Polygone,
# Zeilenpfade oder Striche 362-415 Formen in 1-415 Pfaden.
VEKTORTEXT_MAX_BREITE = 60.0  # eine Glyphenform (Teilpfad) ist höchstens so breit …
VEKTORTEXT_MAX_HOEHE = 40.0   # … und so hoch
VEKTORTEXT_ABSTAND_PT = 12.0  # Glyphenformen bis zu diesem Abstand bilden einen Bereich (Wörter, Zeilen)
VEKTORTEXT_MIN_GRUPPE = 8     # ein Bereich braucht mindestens 8 Formen (sonst Symbol, Logo-Bogen, Unterschrift)
VEKTORTEXT_GLEICHFORM = 0.7   # haben so viele Formen eines Bereichs dieselbe Größe, ist es ein Symbolraster (Streu-,
                              # Lage-, Baumplan), kein Text – Glyphen sind verschieden breit
VEKTORTEXT_VIELFALT = 5       # ab 13 Formen braucht ein Bereich so viele verschiedene Größen (0,5 pt): gemessen Text
                              # 7-32, Diagramm-Marker einer fremden Fachzeitschrift 1-4
VEKTORTEXT_STARK_GRUPPE = 20  # "sicher Text" (Warnung, wenn die OCR dort nichts liest): so viele Formen …
VEKTORTEXT_STARK_VIELFALT = 6  # … in so vielen Größen
VEKTORTEXT_GRUNDLINIE = 0.8   # Formen aus großen gefüllten Pfaden (zusammengesetzte Umrisse): so viele müssen auf
VEKTORTEXT_GRUNDLINIE_TOLERANZ = 0.06  # gemeinsamen Grundlinien stehen (auf 6 % der Formhöhe genau)
VEKTORTEXT_MAX_PFADE = 20000  # mehr Pfade: Plan/Karte, get_drawings wäre zu teuer (eine Textseite ~3000)

# ----------------------------------------------------------------------
# Ausrichtung / Plausibilität der OCR-Wörter
# ----------------------------------------------------------------------
WORTQUOTE_KLAR = 0.10         # 0° mit >= 10 % starken Wörtern (und >= 2 Treffern): keine weitere Drehung
WORTQUOTE_MIN = 0.05          # darunter (oder < 2 Treffer) gilt eine Lesung als unplausibel
MIN_TREFFER = 2               # so viele starke Wörter braucht eine plausible Lesung mindestens
KLEINE_SEITE_TOKENS = 5       # bis zu so vielen Wörtern reicht 1 starkes Wort (Stempel, Seitenzahl) ...
KLEINE_SEITE_SALAT = 15       # ... bei Proben aber nur, wenn auch die volle 0°-Lesung kurz war (<= 15 Wörter):
                              # sonst könnte auf einer Handschrift-/Rauschseite ein zufälliges "den" in einer
                              # Probe mit 3 Wörtern eine Drehung wählen und die Warnung unterdrücken
MIN_TOKENS_SUCHE = 4          # weniger Wörter bei 0°: nichts, was sich auszurichten lohnt
MIN_TOKENS_WARNUNG = 10       # erst ab so vielen Wörtern wird "unplausibel" gemeldet
DREHUNG_FAKTOR = 2.0          # eine Drehung gewinnt nur mit >= 2-facher Quote von 0° ...
DREHUNG_VORSPRUNG = 0.03      # ... und mindestens 3 Prozentpunkten Vorsprung
PROBE2_DPI = 200              # zweite Probenstufe, wenn keine 100-dpi-Probe plausibel ist, die Seite aber Text
                              # trägt: kleine Schrift (Tabellen, 8-9 pt) ist bei 100 dpi unlesbar, und PSM 6 liest
                              # Tabellen auch richtig herum nicht – gemessen: kopfstehende/seitliche Bestandslisten
                              # blieben ungedreht (0 von 73 Einträgen lesbar); die Stufe liest mit PSM 3 und 200 dpi
PROBE_DPI = 100               # Ausrichtungsproben (nur wenn 0° bei voller Auflösung nicht klar ist): bei 100 dpi
                              # liegt die richtige Ausrichtung gemessen bei 0,30-0,62, jede falsche <= 0,04; eine
                              # Probe kostet 0,1-4 s statt 5-13 s Buchstabensalat bei 300 dpi, und Fotos mit
                              # Bildunterschrift ertrinken nicht im Rauschen (300 dpi: 695 Rauschwörter).
PLAUSIBEL_SKALA = 0.25        # "plausibel" (0..1) = min(1, Quote / 0,25) – Kompatibilität zur alten Skala
PLAUSIBEL_GUT = 0.75          # alte Namen (Skala 0..1), nur noch für Aufrufer, die sie importieren
PLAUSIBEL_WARNUNG = 0.40      # unter 0,40 (= Quote 0,10) melden alte Ergebnisse ohne Flag "unplausibel"

OCR_ZEITLIMIT_S = 900         # Sekunden je Auftrag (ab Beginn des Wartens), danach gilt er als gescheitert
OCR_DPI = 300
MAX_FEHLVERSUCHE = 2          # ein Auftrag, der den Arbeiter zweimal abstürzen lässt, wird übersprungen

# ----------------------------------------------------------------------
# Riesige Seiten (Befund R-06): Fotos, die mit 1 px = 1 pt ins PDF gewandelt wurden (4032 x 3024 pt und mehr)
# ----------------------------------------------------------------------
MAX_RENDER_PIXEL = 40_000_000  # höchstens 40 Megapixel je Rendering (A2 bei 300 dpi = 35 MP bleibt unverändert):
                               # 300 dpi auf einer 12-MP-Fotoseite wären 212 MP (gemessen 3,1 GB je Arbeiter, ab
                               # ~1 GiB Pixmap bricht MuPDF mit "Overly large image" ab)
GROSS_MIN_DPI = 72             # große Seiten: mindestens 1 Pixel je Punkt (sofern die Grenze das erlaubt) …
GROSS_HOCHSKALIERUNG = 2.0     # … kleine Bilder höchstens doppelt so fein wie ihre eigenen Pixel; sonst die echte
                               # Auflösung des Seitenbilds (gemessen 12-MP-Foto: 72 dpi 64 Wörter, 2,4 s, 329 MB;
                               # 144 dpi dieselben 64 Wörter, 4,6 s, 992 MB)
GROSS_BILD_ANTEIL = 0.25       # ein Bild prägt die Auflösung, wenn es mindestens 25 % der Fläche bedeckt – aber nur,
                               # wenn außer Bildern nichts auf der Seite liegt (_nur_bild, Befund R-06, Runde 2)
GROSS_WARN_DPI = 100           # reicht der Arbeitsspeicher nur für weniger, ist das eine Warnung (kleine Schrift)
GROSS_BILD_NAH = 0.75          # mindestens 75 % der eigenen Auflösung eines Seitenbilds: "mit seiner Auflösung gelesen"
SPEICHER_MIN_DPI = 50          # Wiederholung nach Speichermangel: halbe Auflösung, aber nicht unter 50 dpi
_SPEICHER_FEHLER = ("FzErrorLimit", "FzErrorMemory", "MemoryError")

# ----------------------------------------------------------------------
# Tesseract-Einstellungen der vollen Lesungen (siehe Modulbeschreibung "Seitenaufteilung")
# ----------------------------------------------------------------------
SEITENAUFTEILUNG = 3          # Tesseract-PSM 3: Spalten, Blöcke und Tabellenzeilen automatisch finden
OCR_EINSTELLUNGEN = {"tessedit_pageseg_mode": str(SEITENAUFTEILUNG)}
_TRAINEDDATA_CONFIG = 0       # Index der Komponente "config" (lang.config) im traineddata-Archiv
_TRAINEDDATA_MAX_EINTRAEGE = 1000

# ----------------------------------------------------------------------
# Schräglage und Hintergrund (Bildanalyse vor der OCR, numpy optional)
# ----------------------------------------------------------------------
SCHRAEG_DPI = 100             # Auflösung der Schräglagen-Schätzung (Projektionsprofil dunkler Pixel)
SCHRAEG_MAX_GRAD = 5.0        # gesucht wird in -5° … +5° (größere Winkel: Ausrichtungssuche 90/180/270)
SCHRAEG_MIN_GRAD = 0.1        # darunter gilt eine Seite als gerade
SCHRAEG_KORREKTUR_AB = 1.0    # ab 1° Schräglage wird für die OCR gerade gerückt gerendert: darüber verliert
                              # die Seitenaufteilung Zeilen (gemessen: 3 Zeilen eines 2,85°-Absatzes fehlten)
                              # und ordnet Formularwerte der Nachbarzeile zu; darunter kein Gewinn
SCHRAEG_MIN_PIXEL = 400       # weniger dunkle Pixel: zu wenig Text für eine Schätzung
SCHRAEG_MAX_PIXEL = 150_000   # mehr dunkle Pixel werden gleichmäßig ausgedünnt (Laufzeit)
TINTE_MIN = 0.005             # ab 0,5 % dunkler Pixel trägt eine Seite sichtbar Inhalt: liest die Seitenaufteilung
                              # dort (fast) nichts (Handschrift, Kritzel – PSM 3 verwirft sie als Nicht-Text),
                              # laufen trotzdem die Proben, damit OCR_UNPLAUSIBEL gemeldet werden kann
HINTERGRUND_BLOCK = 16        # Blockgröße (Pixel) der Hintergrund-Schätzung bei OCR_DPI
HINTERGRUND_SPANNE = 40       # Grauwert-Spanne des Hintergrunds (5.-95. Perzentil), ab der er ungleichmäßig
                              # ist (Schatten, Fotos, Kopierränder) und vor der OCR herausgerechnet wird.
                              # Gleichmäßiges Papier bleibt unverändert (gemessen: dort kein Gewinn).
HINTERGRUND_STREIFEN_PIXEL = 2_000_000  # Bildrechnungen in Streifen dieser Größe (Spitzenspeicher, Befund R-06)
# Kammfelder (kammraster.py): vor jeder vollen Lesung werden Kästchenreihen gesucht und ihre Linien weiß übermalt –
# Kästchen hält die Seitenaufteilung sonst für Grafik und verwirft Werte samt Feldnamen. Ein zweiter Lauf liest nur die
# Felder mit KAMM_PSM ("ein einheitlicher Textblock"); je Feld zählt die Lesung, die mehr gefüllte Kästchen mit Wörtern
# überdeckt und besser ein Zeichen je gefülltem Kästchen liefert (gemessen auf neun Kammfeld-Scans: Hauptlauf 753,
# zweiter Lauf 771, Wahl 779 von 779 gefüllten Kästchen überdeckt; 70 von 92 Werten genau). Seiten ohne Kammfeld
# werden unverändert gelesen.
KAMM_PSM = 6
KAMM_HAUPTLAUF_BEREINIGT = True  # auch der Hauptlauf liest das bereinigte Rendering (neun Kammfeld-Scans: Kern 92 statt
                              # 71 von 106 Werten – die Feldnamen neben den Kästchen gehen sonst mit verloren). Weil
                              # schon wenige weiß übermalte Pixel die Seitenaufteilung der ganzen Seite ändern, muss ein
                              # Feld sicher eins sein: kammraster verwirft Schreiblinien mit Handschrift und Textzeilen
                              # (KAMM_MAX_DICKE_MM, WAND_FREI_ANTEIL)
KAMM_MAX_PIXEL = 15_000_000   # größere Renderings (A3 und größer bei 300 dpi) ohne Kammfeld-Suche (Speicher)
KAMM_RAND_PT = 1.5            # Wörter mit der Mitte bis so weit außerhalb eines Felds gehören zu ihm
# Speicher großer Aufträge (Befund R-06, Runde 2): Bis zu drei Arbeiter lasen gleichzeitig je bis zu 40 MP – mit
# Schattenentfernung je rund 1 GB, zusammen 3,5-3,8 GB. Aufträge ab GROSS_AUFTRAG_PIXEL laufen deshalb nacheinander
# (eine Sperre für alle Arbeiter eines Dienstes), ihr OCR-PDF wird komprimiert erzeugt (gemessen 40 MP: 530 ->
# 418 MB Spitze, +0,5 s).
GROSS_AUFTRAG_PIXEL = 15_000_000
GROSS_GLEICHZEITIG = 1
GROSS_WARTEN_S = OCR_ZEITLIMIT_S / 3   # höchstens so lange auf die Sperre warten, dann ohne – das Zeitlimit
                                       # eines Auftrags zählt ab Beginn des Wartens, Warten darf es nicht aufbrauchen

_RANDZEICHEN = ".,;:!?()[]{}\"'„“”‚‘’«»/\\|<>*-–—_•·"

# Häufige Wörter (klein, >= 3 Buchstaben): Funktionswörter und Geschäfts-/Versicherungskorrespondenz,
# dazu englische und einige romanische/türkische/polnische Funktionswörter (fremdsprachige Seiten sollen
# nicht als "verdreht" gelten). Buchstabensalat verdrehter Seiten trifft diese Wörter praktisch nie.
_HAEUFIGE_WOERTER = frozenset("""
und oder aber auch als wie wenn dass daß weil damit sowie bzw ggf evtl inkl zzgl usw etc der die das den dem
des ein eine einen einem einer eines kein keine keinen keinem keiner nicht nur noch schon bereits sehr mehr
viel viele vielen alle allen aller alles jede jeder jedes jeden jedem dieser diese dieses diesen diesem
welche welcher welches welchen wir sie ihr ihre ihren ihrem ihrer ihres ihnen uns unser unsere unseren
unserem unserer ich mich mir mein meine meinen meinem meiner sich man ist sind war waren wird werden wurde
wurden worden sein seine seinen seinem seiner hat haben hatte hatten habe kann können konnte konnten muss
müssen musste soll sollen sollte sollten darf dürfen will wollen möchten möchte gibt geben bitte danke dank
mit für von vom zum zur bei beim nach über unter aus auf durch gegen ohne bis seit während wegen trotz laut
gemäß per pro zwischen hier dort dann denn doch also etwa rund ganz gern gerne heute morgen jetzt immer
wieder hiermit anbei folgende folgenden folgendes weitere weiteren weiterer jedoch daher deshalb dazu davon
dafür darauf darüber hierzu hierbei insgesamt nämlich sofern soweit falls was wer wem wen warum wann wie
neu neue neuen neuer alt alte alten erste ersten zweite letzte letzten gut beide beiden andere anderen
sehr geehrte geehrter geehrten herr herrn frau damen herren freundlichen freundlicher grüßen gruß grüße
betreff datum seite seiten anlage anlagen unterschrift telefon tel fax mail e-mail internet www iban bic
bank konto kontoinhaber nummer versicherung versicherungen versicherungsschein versicherungsnehmer
versicherungsnehmerin versicherte versicherten versicherer vertrag vertrages vertrags verträge beitrag
beiträge beitrags leistung leistungen schaden schadens schäden schadenmeldung antrag anträge police tarif
tarife kunde kunden kundin kundennummer person personen name vorname nachname geburtsdatum geboren
anschrift adresse straße str ort plz postfach land deutschland euro eur betrag beträge summe gesamt
zahlung zahlungen rechnung rechnungen monat monate monatlich jahr jahre jahres jahren jährlich quartal tag
tage tagen woche wochen termin frist fristen beginn ende ablauf laufzeit kündigung änderung änderungen
mitteilung information informationen hinweis hinweise unterlagen dokument dokumente angaben frage fragen
rückfragen verfügung stehen steht erhalten erhalt gezahlt erstattung erstatten überweisen überwiesen
gutschrift abrechnung leistungsabrechnung gesellschaft gmbh mbh krankenversicherung lebensversicherung
haftpflicht hausrat rente renten rentenversicherung kranken unfall kfz fahrzeug kennzeichen halter
sachbearbeiter sachbearbeiterin ansprechpartner ansprechpartnerin kundenservice service büro abteilung
januar februar märz april mai juni juli august september oktober november dezember montag dienstag
mittwoch donnerstag freitag samstag sonntag uhr nein bitte vers
the and for with you your this that are from have has had will would not our all can could been was were
which their there they his her she him any may date name policy insurance dear please sincerely regards
yours thank thanks page number amount total account address phone email claim claims payment customer
letter contact questions regarding should also other more about into than them these those such only
les des est pour dans une que qui avec sur par pas vous nous votre sont che del della non con sono gli
los las por para usted bir için ile olarak nie jest się dla oraz
""".split())

_STRUKTUR_TOKEN = re.compile(
    r"(?:0?[1-9]|[12]\d|3[01])\.(?:0?[1-9]|1[0-2])\.(?:\d{2}|\d{4})"   # Datum 02.09.1983
    r"|\d{1,3}(?:\.\d{3})+,\d{2}|\d+,\d{2}"                             # Betrag 1.287,60 / 1278,01
    r"|\d+,\d{1,2}%"                                                     # 3,5%
    r"|(?:[01]?\d|2[0-3]):[0-5]\d"                                       # Uhrzeit 09:12
    r"|[A-Z]{2}\d{2}"                                                    # IBAN-Anfang DE44
    r"|[\w.+-]+@[\w-]+(?:\.[\w-]+)+"                                    # E-Mail
    r"|www\.[\w-]+(?:\.[\w-]+)+")                                       # Web-Adresse
# "Lange" Treffer: im Buchstabensalat praktisch nie zufällig (zufällige Treffer sind kurz: den, Ein, are)
_LANGE_STRUKTUR = re.compile(
    r"(?:0?[1-9]|[12]\d|3[01])\.(?:0?[1-9]|1[0-2])\.(?:\d{2}|\d{4})|\d{1,3}(?:\.\d{3})*,\d{2}"
    r"|[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


class OcrAbgebrochen(Exception):
    """Die OCR wurde über OcrDienst.abbrechen() gestoppt."""


def _meldung(art, code, text, seite=None) -> dict:
    """Strukturierte Meldung (Vertrag 12.6)."""
    return {"art": art, "code": code, "text": text, "seite": seite}


def _protokollieren(fehler: BaseException):
    """Unerwartete Ausnahme in fehler.log festhalten (Gutachten KQ-12: nichts still verschlucken)."""
    try:
        from .dateien import fehler_protokollieren
        fehler_protokollieren(type(fehler), fehler, fehler.__traceback__)
    except Exception:
        pass


# ----------------------------------------------------------------------
# Sprachdaten
# ----------------------------------------------------------------------
def _hat_sprachdaten(ordner) -> bool:
    try:
        return any(Path(ordner).glob("*.traineddata"))
    except OSError:
        return False


def _hat_deutsch(ordner) -> bool:
    try:
        return (Path(ordner) / "deu.traineddata").is_file()
    except OSError:
        return False


def _system_tessdata() -> list:
    """Übliche Sprachdaten-Ordner einer fremden Tesseract-Installation – nur Ersatz für den mitgelieferten Ordner."""
    if sys.platform == "win32":
        return [r"C:\Program Files\Tesseract-OCR\tessdata",
                r"C:\Program Files (x86)\Tesseract-OCR\tessdata",
                str(Path.home() / r"AppData\Local\Programs\Tesseract-OCR\tessdata")]
    return ["/usr/share/tesseract-ocr/5/tessdata", "/usr/share/tesseract-ocr/4.00/tessdata",
            "/usr/share/tessdata", "/usr/local/share/tessdata"]


def _tessdata_finden():
    """Sucht den Tesseract-Sprachdaten-Ordner. Rückgabe: Pfad als str oder None.

    Reihenfolge:
    1. der mitgelieferte Ordner mit deu.traineddata: <Projektwurzel>/tessdata, in der EXE sys._MEIPASS/tessdata,
    2. $TESSDATA_PREFIX, aber nur mit deu.traineddata,
    3. die üblichen Installationsordner von Tesseract mit deu.traineddata,
    4. erst danach – als Ersatz, _ocr_sprache warnt dann – der erste dieser Ordner mit irgendeiner *.traineddata.
    Eine fremde Tesseract-Installation, deren $TESSDATA_PREFIX z. B. nur auf eng.traineddata zeigt, verdrängt so die
    mitgelieferte deutsche Sprachdatei nicht mehr (vorher lasen dann alle Scans englisch). Der gewählte Ordner steht
    danach auch in $TESSDATA_PREFIX (für PyMuPDF-Aufrufe ohne tessdata=).
    """
    kandidaten = [PROJEKTWURZEL / "tessdata"]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        kandidaten.append(Path(meipass) / "tessdata")
    umgebung = os.environ.get("TESSDATA_PREFIX")
    if umgebung:
        kandidaten.append(Path(umgebung))
    kandidaten += [Path(k) for k in _system_tessdata()]
    gewaehlt = next((k for k in kandidaten if _hat_deutsch(k)), None)
    if gewaehlt is None:
        gewaehlt = next((k for k in kandidaten if _hat_sprachdaten(k)), None)
    if gewaehlt is None:
        return None
    pfad = str(gewaehlt)
    os.environ["TESSDATA_PREFIX"] = pfad
    return pfad


def _sprachdatei_hilfe() -> str:
    """Wo die deutsche Sprachdatei liegen muss und was hilft – passend zur Betriebsart: in der EXE (PyInstaller,
    sys.frozen) unter _internal\\tessdata, in der Skript-Version unter tessdata im Programmordner. In beiden Fällen
    liefert die ZIP-Datei sie mit; Installieren.bat bringt sie nicht zurück (es installiert nur Python-Pakete und
    bricht ohne sie mit „Dateien fehlen“ ab). Gleiche Abhilfe wie in der Übersetzung der Oberfläche (M-70)."""
    ordner = "_internal\\tessdata" if getattr(sys, "frozen", False) else "tessdata"
    return (f"Die Datei deu.traineddata muss im Programmordner unter {ordner} liegen (bitte den Programmordner "
            f"vollständig neu entpacken bzw. eine neue ZIP-Datei anfordern; ggf. die Quarantäne des Virenscanners "
            f"prüfen).")


def _ocr_sprache(tessdata):
    """Liefert (Sprachkürzel oder None, Warnung oder None) für den Sprachdaten-Ordner. Die Warnung nennt den Ordner,
    aus dem die OCR wirklich liest (z. B. eine fremde Tesseract-Installation, wenn die mitgelieferte Datei fehlt)."""
    if tessdata is None:
        return None, ("Tesseract-Sprachdaten nicht gefunden – Scans können nicht gelesen werden. "
                      + _sprachdatei_hilfe())
    if (Path(tessdata) / "deu.traineddata").exists():
        return "deu", None
    if (Path(tessdata) / "eng.traineddata").exists():
        return "eng", (f"Deutsche OCR-Sprachdatei fehlt – nutze Englisch aus {tessdata} (Umlaute werden evtl. falsch "
                       f"erkannt). " + _sprachdatei_hilfe())
    return None, (f"Keine deutsche oder englische OCR-Sprachdatei in {tessdata} – Scans können nicht gelesen werden. "
                  + _sprachdatei_hilfe())


def traineddata_mit_einstellungen(daten: bytes, einstellungen: dict) -> bytes:
    """Kopie einer traineddata-Datei, deren Komponente "config" (lang.config) die Tesseract-Einstellungen
    enthält; Tesseract liest sie beim Laden der Sprache (TessdataManager: uint32 Anzahl der Einträge,
    int64-Versatz je Eintrag oder -1, danach die Komponenten lückenlos in Index-Reihenfolge).
    Vorhandene Zeilen der Komponente bleiben, gleichnamige Einstellungen werden ersetzt.
    ValueError, wenn die Daten kein traineddata-Archiv sind."""
    if len(daten) < 4:
        raise ValueError("traineddata zu kurz")
    anzahl = struct.unpack_from("<I", daten, 0)[0]
    kopf = 4 + 8 * anzahl
    if not 1 <= anzahl <= _TRAINEDDATA_MAX_EINTRAEGE or len(daten) < kopf:
        raise ValueError("kein traineddata-Archiv")
    versatz = struct.unpack_from(f"<{anzahl}q", daten, 4)
    vorhanden = [(i, o) for i, o in enumerate(versatz) if o >= 0]
    teile = {}
    for k, (i, o) in enumerate(vorhanden):
        ende = vorhanden[k + 1][1] if k + 1 < len(vorhanden) else len(daten)
        if not kopf <= o <= ende <= len(daten):
            raise ValueError("traineddata-Verzeichnis beschädigt")
        teile[i] = daten[o:ende]
    if _TRAINEDDATA_CONFIG >= anzahl:
        raise ValueError("traineddata ohne Platz für eine Konfiguration")
    alt = teile.get(_TRAINEDDATA_CONFIG, b"").decode("utf-8", "replace").splitlines()
    zeilen = [z for z in alt if z.split()[:1] and z.split()[0] not in einstellungen]
    zeilen += [f"{schluessel} {wert}" for schluessel, wert in sorted(einstellungen.items())]
    teile[_TRAINEDDATA_CONFIG] = ("\n".join(zeilen) + "\n").encode("utf-8")
    neu_versatz, inhalt, pos = [], [], kopf
    for i in range(anzahl):
        if i in teile:
            neu_versatz.append(pos)
            inhalt.append(teile[i])
            pos += len(teile[i])
        else:
            neu_versatz.append(-1)
    return struct.pack("<I", anzahl) + struct.pack(f"<{anzahl}q", *neu_versatz) + b"".join(inhalt)


_EINSTELLUNGS_ORDNER: dict = {}       # (tessdata, sprache, Einstellungen) -> Ordner (je Prozess)


def tessdata_mit_einstellungen(tessdata, sprache, einstellungen=None):
    """Ordner mit einer Kopie von <sprache>.traineddata, die `einstellungen` (Standard: OCR_EINSTELLUNGEN)
    enthält – für pdfocr_tobytes(tessdata=...). Der Ordner liegt im Temp-Verzeichnis (der Programmordner kann
    schreibgeschützt sein) und ist nach Inhalt benannt; fehlt die Datei (z. B. von der Datenträgerbereinigung
    gelöscht), wird sie neu angelegt. Rückgabe: Ordner oder None (dann liest die OCR mit der Voreinstellung)."""
    if not tessdata or not sprache:
        return None
    einstellungen = OCR_EINSTELLUNGEN if einstellungen is None else einstellungen
    schluessel = (str(tessdata), str(sprache), tuple(sorted(einstellungen.items())))
    ordner = _EINSTELLUNGS_ORDNER.get(schluessel)
    if ordner is not None and (Path(ordner) / f"{sprache}.traineddata").exists():
        return ordner
    try:
        daten = (Path(tessdata) / f"{sprache}.traineddata").read_bytes()
        neu = traineddata_mit_einstellungen(daten, einstellungen)
        kennung = hashlib.blake2b(neu, digest_size=10).hexdigest()
        ziel = Path(tempfile.gettempdir()) / "pdf-anonymisierer-ocr" / kennung
        datei = ziel / f"{sprache}.traineddata"
        if not (datei.exists() and datei.stat().st_size == len(neu) and datei.read_bytes() == neu):
            ziel.mkdir(parents=True, exist_ok=True)
            tmp = ziel / f".{sprache}.{os.getpid()}.{threading.get_ident()}.tmp"
            tmp.write_bytes(neu)
            os.replace(tmp, datei)
        _EINSTELLUNGS_ORDNER[schluessel] = str(ziel)
        return str(ziel)
    except Exception as e:      # Temp-Ordner nicht beschreibbar, Datei beschädigt …
        _protokollieren(e)
        return None


# ----------------------------------------------------------------------
# Seitendrehung (/Rotate) entfernen – der sichtbare Ausschnitt bleibt exakt erhalten (Befund R-05)
# ----------------------------------------------------------------------
_PDF_ZAHL_RE = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)")
_PDF_VERWEIS_RE = re.compile(r"(\d+)\s+(\d+)\s+R")
_VERERBBARE_BOXEN = frozenset({"MediaBox", "CropBox"})
_PUNKT_SCHLUESSEL = ("QuadPoints", "Vertices", "L", "CL")
_NICHT_DREHEN = 16                  # Anmerkungs-Flag NoRotate


def _pdf_zahl(v: float) -> str:
    text = f"{float(v):.4f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def _pdf_wert(doc, typ, wert):
    """Wert eines Schlüssels (xref_get_key) – indirekte Objekte aufgelöst."""
    if typ == "xref":
        try:
            nummer = int(wert.split()[0])
            if doc.xref_is_stream(nummer):
                return "stream", nummer
            return "objekt", doc.xref_object(nummer, compressed=True)
        except Exception:
            return None, None
    return typ, wert


def _pdf_rechteck(doc, typ, wert):
    """[a b c d] (auch indirekt) -> (x0, y0, x1, y1) normalisiert oder None."""
    typ, wert = _pdf_wert(doc, typ, wert)
    if typ not in ("array", "objekt") or not isinstance(wert, str):
        return None
    zahlen = _PDF_ZAHL_RE.findall(wert)
    if len(zahlen) != 4:
        return None
    a, b, c, d = (float(z) for z in zahlen)
    return (min(a, c), min(b, d), max(a, c), max(b, d))


def _seitenbox(doc, xref: int, name: str):
    """Seitenbox in PDF-Koordinaten (MediaBox und CropBox werden über /Parent geerbt) oder None."""
    gesehen: set = set()
    while xref > 0 and xref not in gesehen and len(gesehen) < 64:
        gesehen.add(xref)
        typ, wert = doc.xref_get_key(xref, name)
        if typ not in ("null", None):
            return _pdf_rechteck(doc, typ, wert)
        if name not in _VERERBBARE_BOXEN:
            return None
        typ, wert = doc.xref_get_key(xref, "Parent")
        if typ != "xref":
            return None
        xref = int(wert.split()[0])
    return None


def _neuer_strom(doc, daten: bytes) -> int:
    xref = doc.get_new_xref()
    doc.update_object(xref, "<<>>")
    doc.update_stream(xref, daten)
    return xref


def _inhalts_verweise(doc, xref: int) -> list:
    """Verweise ("12 0 R") der Inhaltsströme einer Seite (einzeln, Feld oder indirektes Feld)."""
    typ, wert = doc.xref_get_key(xref, "Contents")
    if typ == "xref":
        nummer = int(wert.split()[0])
        if doc.xref_is_stream(nummer):
            return [wert.strip()]
        wert = doc.xref_object(nummer, compressed=True)
    elif typ != "array":
        return []
    return [f"{a} {b} R" for a, b in _PDF_VERWEIS_RE.findall(wert)]


def _anmerkungen_drehen(doc, xref: int, matrix, drehung) -> None:
    """Rechtecke, Punktlisten und Erscheinungsbilder der Anmerkungen einer Seite mitdrehen (nach dem
    Einbrennen sind das meist nur noch Links)."""
    typ, wert = _pdf_wert(doc, *doc.xref_get_key(xref, "Annots"))
    if typ not in ("array", "objekt") or not isinstance(wert, str):
        return
    for a, _ in _PDF_VERWEIS_RE.findall(wert):
        annot = int(a)
        try:
            rect = _pdf_rechteck(doc, *doc.xref_get_key(annot, "Rect"))
            if rect is None:
                continue
            neu = fitz.Rect(rect) * matrix
            doc.xref_set_key(annot, "Rect", "[" + " ".join(_pdf_zahl(v) for v in neu) + "]")
            for schluessel in _PUNKT_SCHLUESSEL:
                t, w = _pdf_wert(doc, *doc.xref_get_key(annot, schluessel))
                if t not in ("array", "objekt") or not isinstance(w, str):
                    continue
                zahlen = [float(z) for z in _PDF_ZAHL_RE.findall(w)]
                if len(zahlen) < 2 or len(zahlen) % 2:
                    continue
                punkte = [fitz.Point(zahlen[i], zahlen[i + 1]) * matrix for i in range(0, len(zahlen), 2)]
                doc.xref_set_key(annot, schluessel, "[" + " ".join(f"{_pdf_zahl(p.x)} {_pdf_zahl(p.y)}"
                                                                   for p in punkte) + "]")
            t, w = doc.xref_get_key(annot, "F")
            if t == "int" and int(w) & _NICHT_DREHEN:
                continue
            # Erscheinungsbild mitdrehen: Matrix des Formulars um die Seitendrehung ergänzen
            t, w = doc.xref_get_key(annot, "AP/N")
            ziele = []
            if t == "xref":
                ziele = [int(w.split()[0])]
            elif t == "dict":
                ziele = [int(x) for x, _ in _PDF_VERWEIS_RE.findall(w)]
            for ap in ziele:
                if not doc.xref_is_stream(ap):
                    continue
                t, w = doc.xref_get_key(ap, "Matrix")
                alt = [float(z) for z in _PDF_ZAHL_RE.findall(w)] if t == "array" else []
                alt_matrix = fitz.Matrix(*alt) if len(alt) == 6 else fitz.Matrix(1, 0, 0, 1, 0, 0)
                m = alt_matrix * drehung
                doc.xref_set_key(ap, "Matrix", "[" + " ".join(_pdf_zahl(v) for v in m) + "]")
        except Exception as e:
            _protokollieren(e)


def _anmerkungen_einbrennen(doc, seite) -> None:
    """Arbeiter der OCR (Originaldatei): Trägt eine gedrehte Seite Anmerkungen oder Formularfelder, werden sie wie
    in der Vorbereitung des Seitenmodells eingebrannt – dann sieht die OCR genau den Seiteninhalt des Modells, und
    drehung_entfernen muss keine Erscheinungsbilder umrechnen."""
    try:
        if next(iter(seite.annots()), None) is None and next(iter(seite.widgets()), None) is None:
            return
        doc.bake()
    except Exception as e:
        _protokollieren(e)


def drehung_entfernen(seite) -> bool:
    """Setzt die Seitendrehung (/Rotate) auf 0, ohne dass sich das Aussehen der Seite ändert.

    Der Inhalt bekommt eine vorangestellte Drehung (q … cm … Q), MediaBox, CropBox, TrimBox, BleedBox und ArtBox
    und die Anmerkungen werden mitgedreht. page.remove_rotation() von PyMuPDF dreht nur die MediaBox: bei
    90°/270° setzt es die CropBox auf die ganze Seite zurück, bei 180° bleibt sie ungedreht, und der Inhalt
    verschiebt sich um den Unterschied von CropBox und MediaBox – weggeschnittene Inhalte würden sichtbar,
    sichtbare gingen verloren (Befund R-05). Danach gelten die Koordinaten der gedrehten Ansicht, genau wie
    get_text() sie auf der Originalseite liefert. Rückgabe: True, wenn gedreht wurde."""
    winkel = int(seite.rotation or 0) % 360
    if not winkel:
        return False
    doc = seite.parent
    xref = seite.xref
    try:
        mb = _seitenbox(doc, xref, "MediaBox")
        crop = _seitenbox(doc, xref, "CropBox")
        weitere = {name: _seitenbox(doc, xref, name) for name in ("TrimBox", "BleedBox", "ArtBox")}
        verweise = _inhalts_verweise(doc, xref)
    except Exception as e:                  # Seitenbaum nicht lesbar: Verfahren von PyMuPDF
        _protokollieren(e)
        mb = None
    if winkel not in (90, 180, 270) or mb is None or mb[2] - mb[0] <= 0 or mb[3] - mb[1] <= 0:
        seite.remove_rotation()             # unbekannter Aufbau: Verfahren von PyMuPDF
        return True
    x0, y0, x1, y1 = mb
    if winkel == 90:
        werte = (0, -1, 1, 0, -y0, x1)
        neu_mb = (0, 0, y1 - y0, x1 - x0)
    elif winkel == 180:
        werte = (-1, 0, 0, -1, x1, y1)
        neu_mb = (0, 0, x1 - x0, y1 - y0)
    else:
        werte = (0, 1, -1, 0, y1, -x0)
        neu_mb = (0, 0, y1 - y0, x1 - x0)
    matrix = fitz.Matrix(*werte)
    drehung = fitz.Matrix(*werte[:4], 0, 0)

    def abgebildet(box):
        r = fitz.Rect(box) * matrix
        return "[" + " ".join(_pdf_zahl(v) for v in (r.x0, r.y0, r.x1, r.y1)) + "]"

    crop = fitz.Rect(crop) & fitz.Rect(mb) if crop is not None else fitz.Rect(mb)
    if crop.is_empty:
        crop = fitz.Rect(mb)
    if verweise:
        vor = _neuer_strom(doc, ("q\n" + " ".join(_pdf_zahl(v) for v in werte) + " cm\n").encode("ascii"))
        nach = _neuer_strom(doc, b"\nQ\n")
        doc.xref_set_key(xref, "Contents", "[" + " ".join([f"{vor} 0 R"] + verweise + [f"{nach} 0 R"]) + "]")
    doc.xref_set_key(xref, "MediaBox", "[" + " ".join(_pdf_zahl(v) for v in neu_mb) + "]")
    doc.xref_set_key(xref, "CropBox", abgebildet(crop))
    for name, box in weitere.items():
        if box is not None:
            doc.xref_set_key(xref, name, abgebildet(box))
    doc.xref_set_key(xref, "Rotate", "0")
    _anmerkungen_drehen(doc, xref, matrix, drehung)
    return True


# ----------------------------------------------------------------------
# Seiten-Heuristik: EINE Entscheidung für Analyse, Schwärzung und Kontrolle (KQ-06/S-15)
# ----------------------------------------------------------------------
class SeitenPruefung(NamedTuple):
    modus: str              # "nein" | "seite" | "bilder"
    bereiche: list          # relevante Bildbereiche (fitz.Rect, zusammengefasst, auf die Seite beschnitten)
    zeichen: int            # sichtbare Textzeichen
    bildanteil: float       # Fläche der Bereiche / Seitenfläche
    meldungen: list         # strukturierte Meldungen (z. B. fehlgeschlagene Bildanalyse)
    vektor: tuple = ()      # Bereiche, die sicher Text als Vektorpfade tragen (_vektortext) – liest die OCR dort
                            # nichts, meldet das Seitenmodell eine Warnung


def _vereinige(rechtecke, abstand: float = BILD_ABSTAND_PT) -> list:
    """Fasst sich überlappende oder bis auf `abstand` nahe Rechtecke zusammen (Kacheln, Streifen -> ein
    Bereich). Sweep über x mit Union-Find, wiederholt, bis keine Bereiche mehr zusammenwachsen –
    auch tausende Streifen kosten nur Millisekunden."""
    rs = [fitz.Rect(r) for r in rechtecke]
    rs = [r for r in rs if not r.is_empty and not r.is_infinite]
    while True:
        rs.sort(key=lambda r: r.x0)
        eltern = list(range(len(rs)))

        def wurzel(i):
            while eltern[i] != i:
                eltern[i] = eltern[eltern[i]]
                i = eltern[i]
            return i

        aktiv: list = []
        for i, r in enumerate(rs):
            aktiv = [j for j in aktiv if rs[j].x1 + abstand >= r.x0]
            for j in aktiv:
                a = rs[j]
                if a.y0 - abstand <= r.y1 and r.y0 - abstand <= a.y1:
                    wi, wj = wurzel(i), wurzel(j)
                    if wi != wj:
                        eltern[wi] = wj
            aktiv.append(i)
        gruppen: dict = {}
        for i, r in enumerate(rs):
            w = wurzel(i)
            gruppen[w] = gruppen[w] | r if w in gruppen else fitz.Rect(r)
        neu = list(gruppen.values())
        if len(neu) == len(rs):
            return neu
        rs = neu


def _relevant(r, seitenrect) -> bool:
    """Ein (zusammengefasster) Bildbereich kann lesbaren Text tragen."""
    flaeche = abs(seitenrect) or 1.0
    return (abs(r) >= MIN_BILD_ANTEIL * flaeche and min(r.width, r.height) >= MIN_BILD_KANTE_PT)


def _sichtbare_zeichen(seite, meldungen=None) -> int:
    """Anzahl sichtbarer Textzeichen auf der Seite. Unsichtbarer Text (Rendermodus 3, z. B. die OCR-Ebene
    eines Kopierers) und völlig transparenter Text zählen nicht – sonst gälte ein durchsuchbarer Scan als
    Textseite."""
    try:
        anzahl = 0
        rect = seite.rect
        for span in seite.get_texttrace():
            if span.get("type", 0) == 3 or span.get("opacity", 1) == 0:
                continue
            for z in span["chars"]:
                if chr(z[0]).isspace():
                    continue
                box = fitz.Rect(z[3]) if len(z) > 3 else None
                if box is not None and not box.is_empty and not box.intersects(rect):
                    continue
                anzahl += 1
        return anzahl
    except Exception as e:      # Rückfall: einfacher Text (zählt unsichtbaren Text mit)
        _protokollieren(e)
        try:
            return len(re.sub(r"\s", "", seite.get_text()))
        except Exception as e2:
            _protokollieren(e2)
            if meldungen is not None:
                meldungen.append(_meldung("warnung", "BILDER_UNGEPRUEFT",
                                          f"Seite {seite.number + 1}: Text der Seite nicht prüfbar ({e2}) – "
                                          f"sie wird vorsorglich per OCR gelesen.", seite.number))
            return 0


def _hat_zeichnungen(seite) -> bool:
    """Vektorgrafik auf der Seite (z. B. in Pfade gewandelter Text). Im Fehlerfall True (vorsorglich OCR)."""
    try:
        return any(art.endswith("path") and "clip" not in art for art, _ in seite.get_bboxlog())
    except Exception as e:
        _protokollieren(e)
        return True


def _seltsam(c: str) -> bool:
    """Zeichen ohne Bedeutung: Ersatzzeichen U+FFFD, Steuerzeichen, Private Use, nicht zugewiesen."""
    if c == "�":
        return True
    kategorie = unicodedata.category(c)
    return kategorie in ("Co", "Cn", "Cs") or (kategorie == "Cc" and not c.isspace())


def schrift_unlesbar(text: str) -> bool:
    """Ist der Text EINER Schrift Zeichensalat (Befund R-02)? Dieselbe Wortquote wie _lesung_bewerten (häufige
    Wörter), dazu der Anteil seltsamer Zeichen (U+FFFD, Steuerzeichen, Private Use: Schrift ohne ToUnicode) und
    der Anteil von Sonderzeichen bzw. die Wortlänge (verschobene Zuordnung, bei der auch das Leerzeichen zu "#"
    wird). Kurze Texte (Überschriften, Firmennamen) gelten nie als Salat."""
    sichtbar = [c for c in text if not c.isspace()]
    if not sichtbar:
        return False
    seltsam = sum(1 for c in sichtbar if _seltsam(c))
    if seltsam >= SALAT_SELTSAM_MIN and seltsam >= SALAT_SELTSAM_ANTEIL * len(sichtbar):
        return True
    if len(sichtbar) < SALAT_MIN_ZEICHEN:
        return False
    woerter = "".join(" " if (c.isspace() or _seltsam(c)) else c for c in text).split()
    if len(woerter) < SALAT_MIN_WOERTER or _lesung_bewerten(woerter)["treffer"]:
        return False
    sonder = sum(1 for c in sichtbar if c in _SALAT_SONDERZEICHEN) / len(sichtbar)
    laenge = sum(len(w) for w in woerter) / len(woerter)
    return sonder >= SALAT_SONDER_ANTEIL or laenge >= SALAT_WORTLAENGE


def paar_bewertung(text: str) -> tuple:
    """Mittlere Bewertung der Buchstabenpaare eines Texts (Wortanfang und -ende eingeschlossen, siehe _PAARE) und ihre
    Anzahl: deutscher Text, Namen und Anschriften liegen gemessen bei 0,75-3,0, Buchstabensalat (falsche Zuordnung
    Buchstabe -> Buchstabe, Glyphennummern als Unicode) fast immer unter 0,5. (None, 0) ohne Buchstabenpaare."""
    summe = anzahl = 0
    for wort in _PAAR_WORT.findall(unicodedata.normalize("NFC", text).lower()):
        if len(wort) < 2:
            continue
        wort = "^" + wort + "$"
        for a, b in zip(wort, wort[1:]):
            summe += _PAAR_WERT[(a, b)]
            anzahl += 1
    return (summe / anzahl if anzahl else None), anzahl


def _schrift_stufe(text: str, sichtbar: int, seltsam: int, identisch: int) -> tuple:
    """("lesbar" | "pruefen" | "unlesbar", stark) für den Text EINER Schrift (Befund R-02). "unlesbar": eindeutiger
    Zeichensalat (schrift_unlesbar). "pruefen": verdächtig – seltsame Zeichen (Glyphennummern als Unicode machen
    Leer-, Satzzeichen und Ziffern zu Steuerzeichen), Unicode = Glyphennummer oder Buchstabenpaare wie Salat; ob die
    Textebene zu den Glyphen passt, entscheidet die OCR-Probe. stark: das Zeichen ist auch ohne Probe deutlich (gilt,
    wenn keine Probe möglich ist)."""
    if schrift_unlesbar(text):
        return "unlesbar", True
    if sichtbar < PROBE_MIN_ZEICHEN:
        return "lesbar", False
    if seltsam:
        return "pruefen", True
    if identisch >= IDENTITAET_ANTEIL * sichtbar:
        return "pruefen", True
    wert, paare = paar_bewertung(text)
    if wert is not None and paare >= PAAR_MIN and wert < PAAR_SCHWELLE:
        return "pruefen", paare >= PAAR_STARK_MIN and wert < 0
    return "lesbar", False


_MERKER = threading.local()           # pruefung_merken(): Ergebnisse je (Dokument, Seite) während eines Aufbaus


class pruefung_merken:
    """Kontext, in dem textebene_pruefen und seiten_pruefung ihr Ergebnis je Seite eines Dokuments behalten (Befund
    R-03/Laufzeit: das Seitenmodell fragte jede Seite 2- bis 4-mal). Nur für Abschnitte, in denen die Seiten nicht
    verändert werden (dokument_aufbauen); verschachtelbar, je Thread."""

    def __enter__(self):
        stapel = getattr(_MERKER, "stapel", None)
        if stapel is None:
            stapel = _MERKER.stapel = []
        stapel.append({})
        return self

    def __exit__(self, *_):
        _MERKER.stapel.pop()
        return False


def _gemerkt(art: str, seite, berechnen):
    stapel = getattr(_MERKER, "stapel", None)
    if not stapel:
        return berechnen()
    schluessel = (art, id(seite.parent), seite.number)
    speicher = stapel[-1]
    if schluessel not in speicher:
        speicher[schluessel] = (seite.parent, berechnen())     # Dokument festhalten: id() bleibt eindeutig
    return speicher[schluessel][1]


_PROBE_SPRACHE: list = []             # [(tessdata, sprache)] – einmal je Prozess ermittelt
_PROBE_ERGEBNISSE: dict = {}          # (Schrift, Läufe) -> True/False/None (Analyse und Schwärzung lesen gleich)
_PROBE_MAX_EINTRAEGE = 4096


def _probe_sprache():
    if not _PROBE_SPRACHE:
        tessdata = _tessdata_finden()
        sprache, _ = _ocr_sprache(tessdata)
        _PROBE_SPRACHE.append((tessdata, sprache))
    return _PROBE_SPRACHE[0]


def _probe_kern(text: str) -> str:
    """Buchstaben und Ziffern eines Texts in Lesefolge (klein, NFKC) – Vergleichsform der OCR-Probe."""
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())


def strukturbaum_entfernen(doc) -> None:
    """Den Strukturbaum (Tagged PDF) aus dem Katalog des geöffneten Dokuments nehmen, bevor gerendert wird: MuPDF
    1.28 hängt beim Rendern einer Seite, deren Strukturbaum einen Zyklus hat (gemessen: über 10 Minuten für eine
    Seite, die ohne Strukturbaum in 0,01 s gerendert ist; Textauszug und Zeichenspur sind nicht betroffen). Nur für
    Dokumente, die nicht gespeichert werden oder deren Strukturbaum ohnehin entfällt (die Ausgabe trägt keinen)."""
    try:
        katalog = doc.pdf_catalog()
        if doc.xref_get_key(katalog, "StructTreeRoot")[0] != "null":
            doc.xref_set_key(katalog, "StructTreeRoot", "null")
    except Exception as e:
        _protokollieren(e)


@contextlib.contextmanager
def strukturbaum_ausgeblendet(doc):
    """Wie strukturbaum_entfernen, aber nur für die Dauer des with-Blocks – für Dokumente, die danach weiterbenutzt
    oder gespeichert werden (Tintenanteil im Dokument der Analyse und der Schwärzung). MuPDF liest den Strukturbaum
    erst beim Rendern; danach steht der Eintrag im Katalog wieder genau so da wie vorher."""
    katalog, vorher = None, None
    try:
        katalog = doc.pdf_catalog()
        art, wert = doc.xref_get_key(katalog, "StructTreeRoot")
        if art != "null":
            vorher = wert
            doc.xref_set_key(katalog, "StructTreeRoot", "null")
    except Exception as e:
        _protokollieren(e)
    try:
        yield doc
    finally:
        if vorher is not None:
            try:
                doc.xref_set_key(katalog, "StructTreeRoot", vorher)
            except Exception as e:
                _protokollieren(e)


def _probe_seite(seite):
    """Einseitige Kopie der Seite zum Rendern der OCR-Probe – ohne Strukturbaum (siehe strukturbaum_entfernen) und
    ohne Änderung am Dokument, das gerade geprüft wird."""
    kopie = fitz.open()
    kopie.insert_pdf(seite.parent, from_page=seite.number, to_page=seite.number, links=False, annots=False)
    return kopie


def _probe_lesen(seite, rect, richtung, tessdata, sprache) -> str:
    """OCR eines Textlaufs (Rechteck, Schreibrichtung (cos, sin)) im eigenen Prozess: klein und kurz (gemessen
    0,06 s für einen Namen), deshalb ohne Prozess-Pool. seite: die Seite der einseitigen Kopie (_probe_seite)."""
    winkel = math.degrees(math.atan2(richtung[1], richtung[0])) if richtung else 0.0
    gerade = round(winkel / 90.0) * 90.0
    if abs(winkel - gerade) > 3.0:
        return ""                                       # schräger Text: keine Aussage
    r = (fitz.Rect(rect) + (-2, -2, 2, 2)) & seite.rect
    if r.is_empty or r.width < 2 or r.height < 2:
        return ""
    hoehe = r.height if int(gerade) % 180 == 0 else r.width
    dpi = max(PROBE_MIN_DPI, min(PROBE_MAX_DPI, 72.0 * PROBE_ZEILE_PX / max(hoehe, 1.0)))
    dpi = min(dpi, 72.0 * math.sqrt(PROBE_MAX_PIXEL / max(abs(r), 1.0)))
    matrix = fitz.Matrix(dpi / 72.0, dpi / 72.0).prerotate(-gerade)
    pix = seite.get_pixmap(matrix=matrix, clip=r, colorspace=fitz.csRGB, alpha=False)
    pix.set_dpi(int(dpi), int(dpi))
    ocr_doc = fitz.open("pdf", pix.pdfocr_tobytes(compress=False, language=sprache, tessdata=tessdata))
    try:
        return " ".join(w[4] for w in ocr_doc[0].get_text("words"))
    finally:
        ocr_doc.close()


def _schrift_probe(seite, name: str, laeufe: list):
    """OCR-Probe einer verdächtigen Schrift (Befund R-02): Lesen die gezeichneten Glyphen ihrer längsten Textläufe
    dasselbe wie ihre Textebene? laeufe: [(Rechteck, Text, Richtung)]. True = die Textebene passt nicht (unlesbar),
    False = sie passt, None = keine Aussage (die OCR liest dort nichts, z. B. Aufzählungszeichen, oder ist nicht
    verfügbar)."""
    auswahl = sorted(laeufe, key=lambda lauf: -len(_probe_kern(lauf[1]) or lauf[1].strip()))[:PROBE_MAX_LAEUFE]
    schluessel = (name, tuple((tuple(round(v, 1) for v in r), t) for r, t, _ in auswahl))
    if schluessel in _PROBE_ERGEBNISSE:
        return _PROBE_ERGEBNISSE[schluessel]
    tessdata, sprache = _probe_sprache()
    if not sprache:
        return None
    import difflib
    try:
        kopie = _probe_seite(seite)
    except Exception as e:
        _protokollieren(e)
        return None
    gleich = gesamt = gelesen = 0
    try:
        for r, text, richtung in auswahl:
            try:
                lesung = _probe_kern(_probe_lesen(kopie[0], r, richtung, tessdata, sprache))
            except Exception as e:      # Probe gescheitert: keine Aussage aus diesem Lauf
                _protokollieren(e)
                continue
            if len(lesung) < PROBE_MIN_GELESEN:
                continue
            ebene = _probe_kern(text)
            treffer = sum(b.size for b in difflib.SequenceMatcher(None, lesung, ebene, autojunk=False)
                          .get_matching_blocks())
            gleich += 2 * treffer
            gesamt += len(lesung) + len(ebene)
            gelesen += len(lesung)
            if gelesen >= PROBE_GENUG:
                break
    finally:
        kopie.close()
    ergebnis = None if not gesamt else gleich / gesamt < PROBE_GLEICH
    if len(_PROBE_ERGEBNISSE) >= _PROBE_MAX_EINTRAEGE:
        _PROBE_ERGEBNISSE.clear()
    _PROBE_ERGEBNISSE[schluessel] = ergebnis
    return ergebnis


class TextebenenBefund(NamedTuple):
    zeichen: int            # sichtbare Textzeichen (wie _sichtbare_zeichen)
    unlesbar: list          # Schriften, deren Text Zeichensalat ist
    unlesbar_zeichen: int   # sichtbare Zeichen in diesen Schriften
    verborgen: int          # sichtbar gezeichnete Zeichen, die die Textextraktion nicht liefert (Kachelmuster,
                            # abgeschnittener Text)
    geprueft: tuple = ()    # verdächtige Schriften, die als lesbar gelten: von der OCR-Probe bestätigt oder (ohne
                            # OCR) nur schwach verdächtig
    muster: bool = False    # die verborgenen Zeichen können aus einem Kachelmuster stammen (muster_mit_text); sonst
                            # schneidet ein Beschneidungspfad sie ab (unsichtbar, für Textprogramme aber lesbar)


def textebene_pruefen(seite) -> TextebenenBefund:
    """Ein Durchlauf über die gezeichneten Zeichen (get_texttrace): sichtbare Zeichen zählen, je Schrift auf
    Zeichensalat prüfen (_schrift_stufe; verdächtige Schriften per OCR-Probe ihrer Textläufe) und Zeichen finden,
    die get_text nicht liefert – Text in Kachelmustern (Befund R-03). Unsichtbarer Text (Rendermodus 3, OCR-Ebene
    eines Kopierers) zählt nicht."""
    return _gemerkt("textebene", seite, lambda: _textebene_pruefen(seite))


def _zeichenspur(seite) -> tuple:
    """Ein Durchlauf über die gezeichneten Zeichen (get_texttrace): (je Schrift {text, sichtbar, seltsam, identisch,
    laeufe}, Ursprünge der sichtbaren Glyphen, Anzahl sichtbarer Zeichen). Textläufe: [(Rechteck, Text, Richtung)].
    Kästen werden als Zahlen geführt, nicht als fitz.Rect je Zeichen (gemessen: halbe Laufzeit auf Tabellenseiten)."""
    px0, py0, px1, py1 = seite.rect
    je_schrift: dict = {}
    mitten: list = []
    zeichen = 0
    unendlich = math.inf
    for span in seite.get_texttrace():
        if span.get("type", 0) == 3 or span.get("opacity", 1) == 0:
            continue
        name = str(span.get("font") or "")
        eintrag = je_schrift.setdefault(name, {"text": [], "sichtbar": 0, "seltsam": 0, "identisch": 0,
                                               "laeufe": []})
        liste, laeufe = eintrag["text"], eintrag["laeufe"]
        richtung = tuple(span.get("dir") or (1.0, 0.0))
        rc, rs = richtung[0], richtung[1]
        groesse = float(span.get("size") or 10.0) or 10.0
        quer_max, vor_min, vor_max = 0.3 * groesse, -0.5 * groesse, 3.0 * groesse
        sichtbar = seltsam = identisch = 0
        lauf_text, voriger = [], None
        lx0 = ly0 = unendlich                       # Rechteck des Textlaufs (leer, solange lx0 >= lx1)
        lx1 = ly1 = -unendlich
        for z in span["chars"]:
            c = chr(z[0])
            liste.append(c)
            ursprung = z[2] if len(z) > 2 else None
            if ursprung is not None:
                if voriger is not None:
                    # Ein Span der Zeichenspur kann mehrere Zeilen umfassen (Td ohne Schriftwechsel): neuer
                    # Textlauf, wo die Grundlinie springt oder eine große Lücke ist – die Probe liest Zeile für Zeile
                    dx, dy = ursprung[0] - voriger[0], ursprung[1] - voriger[1]
                    vor = dx * rc + dy * rs
                    if abs(dy * rc - dx * rs) > quer_max or not vor_min <= vor <= vor_max:
                        if lx0 < lx1 and ly0 < ly1:
                            laeufe.append((fitz.Rect(lx0, ly0, lx1, ly1), "".join(lauf_text), richtung))
                        lauf_text = []
                        lx0 = ly0 = unendlich
                        lx1 = ly1 = -unendlich
                voriger = ursprung
            lauf_text.append(c)
            if c.isspace():
                continue
            b = z[3] if len(z) > 3 else None
            voll = b is not None and b[0] < b[2] and b[1] < b[3]                 # Glyphenkasten nicht leer
            if voll and not (b[0] < px1 and px0 < b[2] and b[1] < py1 and py0 < b[3]):
                continue                                                         # außerhalb der Seite
            zeichen += 1
            sichtbar += 1
            if _seltsam(c):
                seltsam += 1
            if len(z) > 1 and z[1] == z[0]:
                identisch += 1
            if voll and (b[2] - b[0]) * (b[3] - b[1]) < 1e6:
                lx0, ly0 = min(lx0, b[0]), min(ly0, b[1])
                lx1, ly1 = max(lx1, b[2]), max(ly1, b[3])
            if ursprung is not None:
                mitten.append((float(ursprung[0]), float(ursprung[1])))     # Ursprung (Grundlinie) der Glyphe
        liste.append(" ")
        if lx0 < lx1 and ly0 < ly1:
            laeufe.append((fitz.Rect(lx0, ly0, lx1, ly1), "".join(lauf_text), richtung))
        eintrag["sichtbar"] += sichtbar
        eintrag["seltsam"] += seltsam
        eintrag["identisch"] += identisch
    return je_schrift, mitten, zeichen


def _textebene_pruefen(seite) -> TextebenenBefund:
    je_schrift, mitten, zeichen = _zeichenspur(seite)
    unlesbar, unlesbar_zeichen, geprueft = [], 0, []
    pruefen = []
    for name, eintrag in je_schrift.items():
        if any(s in name.lower() for s in _SYMBOLSCHRIFTEN):
            continue
        text = "".join(eintrag["text"])
        stufe, stark = _schrift_stufe(text, eintrag["sichtbar"], eintrag["seltsam"], eintrag["identisch"])
        if stufe == "unlesbar":
            unlesbar.append(name)
            unlesbar_zeichen += eintrag["sichtbar"]
        elif stufe == "pruefen":
            pruefen.append((not stark, name, eintrag, stark))
    for nummer, (_, name, eintrag, stark) in enumerate(sorted(pruefen, key=lambda p: (p[0], p[1]))):
        ergebnis = _schrift_probe(seite, name, eintrag["laeufe"]) if nummer < PROBE_MAX_SCHRIFTEN else None
        if ergebnis is None and _probe_sprache()[1] and nummer < PROBE_MAX_SCHRIFTEN:
            ergebnis = False         # die OCR liest an den Glyphen nichts (Aufzählungszeichen, Symbole)
        if ergebnis or (ergebnis is None and stark):
            unlesbar.append(name)
            unlesbar_zeichen += eintrag["sichtbar"]
        else:
            geprueft.append(name)
    verborgen = 0
    if len(mitten) >= VERBORGEN_MIN_ZEICHEN:
        bekannt: set = set()
        flags = fitz.TEXT_PRESERVE_LIGATURES | fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_MEDIABOX_CLIP  # wie das Modell
        for block in seite.get_text("rawdict", flags=flags).get("blocks", ()):
            for zeile in block.get("lines", ()):
                for sp in zeile.get("spans", ()):
                    for ch in sp.get("chars", ()):
                        o = ch.get("origin") or (0.0, 0.0)
                        bekannt.add((round(o[0]), round(o[1])))
        for x, y in mitten:
            rx, ry = round(x), round(y)
            if not any((rx + dx, ry + dy) in bekannt for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                verborgen += 1
    muster = verborgen >= VERBORGEN_MIN_ZEICHEN and muster_mit_text(seite)
    return TextebenenBefund(zeichen, unlesbar, unlesbar_zeichen, verborgen, tuple(geprueft), muster)


_TEXT_OPERATOR = re.compile(rb"(?:^|[\s\]\)>])BT(?=[\s/\[(<])")


def muster_mit_text(seite) -> bool:
    """Zeichnet ein Kachelmuster der Seite Text – im Musterstrom selbst oder in einem Form-XObject in seinen
    Ressourcen (Befund R-03)? Unterscheidet Text in Füllmustern (die Seite wird per OCR gelesen, der Mustertext
    entfernt) von Text, den ein Beschneidungspfad abschneidet (überlanger Formularwert, Tabellenzelle): beide liefert
    get_text nicht, die Zeichenspur schon. Im Fehlerfall True (vorsichtig: wie bisher per OCR lesen)."""
    doc = seite.parent
    try:
        stapel = [(seite.xref, False)] + [(x[0], False) for x in seite.get_xobjects()]
        gesehen: set = set()
        while stapel:
            xref, im_muster = stapel.pop()
            if (xref, im_muster) in gesehen or xref <= 0 or len(gesehen) > 1000:
                continue
            gesehen.add((xref, im_muster))
            if im_muster and doc.xref_is_stream(xref) and _TEXT_OPERATOR.search(doc.xref_stream(xref) or b""):
                return True
            for schluessel in ("Resources/Pattern", "Resources/XObject"):
                art, wert = doc.xref_get_key(xref, schluessel)
                if art == "xref":
                    wert = doc.xref_object(int(wert.split()[0]), compressed=True)
                elif art != "dict":
                    continue
                for nummer in re.findall(r"(\d+)\s+0\s+R", wert):
                    stapel.append((int(nummer), im_muster or schluessel.endswith("Pattern")))
        return False
    except Exception as e:
        _protokollieren(e)
        return True


def _glyphenformen(pfad) -> list:
    """Teilpfade eines gezeichneten Pfads, die eine Glyphe sein können: mindestens zwei Kurven- oder Schrägsegmente,
    höchstens VEKTORTEXT_MAX_BREITE x VEKTORTEXT_MAX_HOEHE. Ein Teilpfad beginnt, wo ein Segment nicht am Ende des
    vorigen ansetzt (ein Zeilenpfad enthält so jede Glyphe einzeln). Rückgabe: [(x0, y0, x1, y1)]."""
    formen = []
    x0 = y0 = x1 = y1 = None
    form = 0
    ende = None

    def abschliessen():
        if form >= 2 and x0 is not None and 0 < x1 - x0 <= VEKTORTEXT_MAX_BREITE \
                and 0 < y1 - y0 <= VEKTORTEXT_MAX_HOEHE:
            formen.append((x0, y0, x1, y1))

    for item in pfad.get("items", ()):
        art = item[0]
        if art in ("re", "qu"):                           # Rechteck/Viereck: eigener Teilpfad, keine Glyphenform
            abschliessen()
            x0 = y0 = x1 = y1 = None
            form, ende = 0, None
            continue
        punkte = item[1:]
        anfang = punkte[0]
        if ende is None or abs(anfang.x - ende.x) > 0.01 or abs(anfang.y - ende.y) > 0.01:
            abschliessen()
            x0 = y0 = x1 = y1 = None
            form = 0
        for p in punkte:
            x0 = p.x if x0 is None else min(x0, p.x)
            y0 = p.y if y0 is None else min(y0, p.y)
            x1 = p.x if x1 is None else max(x1, p.x)
            y1 = p.y if y1 is None else max(y1, p.y)
        if art == "c" or (abs(punkte[-1].x - anfang.x) > 0.3 and abs(punkte[-1].y - anfang.y) > 0.3):
            form += 1
        ende = punkte[-1]
    abschliessen()
    return formen


def _nahe_gruppen(rechtecke, abstand: float) -> list:
    """Gruppen (Listen von Indizes) nahe beieinander liegender kleiner Rechtecke in linearer Zeit: jedes Rechteck,
    um abstand/2 vergrößert, wird in die Zellen eines Gitters der Weite `abstand` eingetragen; was sich eine Zelle
    teilt, gehört zusammen (Union-Find). So liegen Formen bis `abstand` sicher, bis etwa 2 x `abstand` höchstens in
    einer Gruppe – Befund R-03/Laufzeit: das paarweise Zählen kostete bei 4000 Symbolen 84 s je Aufruf."""
    eltern = list(range(len(rechtecke)))

    def wurzel(i):
        while eltern[i] != i:
            eltern[i] = eltern[eltern[i]]
            i = eltern[i]
        return i

    zellen: dict = {}
    halb = abstand / 2.0
    for i, (x0, y0, x1, y1) in enumerate(rechtecke):
        for gx in range(int(math.floor((x0 - halb) / abstand)), int(math.floor((x1 + halb) / abstand)) + 1):
            for gy in range(int(math.floor((y0 - halb) / abstand)), int(math.floor((y1 + halb) / abstand)) + 1):
                erster = zellen.setdefault((gx, gy), i)
                if erster != i:
                    a, b = wurzel(i), wurzel(erster)
                    if a != b:
                        eltern[a] = b
    gruppen: dict = {}
    for i in range(len(rechtecke)):
        gruppen.setdefault(wurzel(i), []).append(i)
    return list(gruppen.values())


def _grundlinien_anteil(formen: list) -> float:
    """Anteil der äußeren Formen einer Gruppe, deren Unterkante mit mindestens zwei anderen übereinstimmt (auf
    VEKTORTEXT_GRUNDLINIE_TOLERANZ der mittleren Formhöhe, mindestens 0,8 pt): Glyphen einer Zeile stehen auf einer
    Grundlinie, Diagramm-Marker und Fehlerbalken nicht. Innenformen (Punzen von o, A, B: liegen ganz in einer
    anderen Form) zählen nicht – ihre Unterkanten liegen je Buchstabe anders. Gemessen: Textblöcke 8-36 pt in
    Helvetica, Times und Courier 0,87-1,00; Diagramme 0,00-0,67, ein Logo 0,71."""
    zellen: dict = {}
    for i, (x0, y0, _, _) in enumerate(formen):
        zellen.setdefault((int(math.floor(x0 / VEKTORTEXT_MAX_BREITE)), int(math.floor(y0 / VEKTORTEXT_MAX_HOEHE))),
                          []).append(i)
    unten = []
    for i, (x0, y0, x1, y1) in enumerate(formen):
        gx, gy = int(math.floor(x0 / VEKTORTEXT_MAX_BREITE)), int(math.floor(y0 / VEKTORTEXT_MAX_HOEHE))
        # eine umschließende Form beginnt links oberhalb und ist höchstens 60 x 40 pt groß: eigene oder Nachbarzelle
        innen = any(o != i and formen[o][0] <= x0 and formen[o][1] <= y0 and formen[o][2] >= x1
                    and formen[o][3] >= y1
                    and (formen[o][2] - formen[o][0]) * (formen[o][3] - formen[o][1]) > (x1 - x0) * (y1 - y0)
                    for zx in (gx - 1, gx) for zy in (gy - 1, gy) for o in zellen.get((zx, zy), ()))
        if not innen:
            unten.append((y1, y1 - y0))
    if len(unten) < 3:
        return 0.0
    hoehen = sorted(h for _, h in unten)
    toleranz = max(0.8, VEKTORTEXT_GRUNDLINIE_TOLERANZ * hoehen[len(hoehen) // 2])
    werte = sorted(u for u, _ in unten)
    links = rechts = treffer = 0
    for i, v in enumerate(werte):
        while werte[links] < v - toleranz:
            links += 1
        rechts = max(rechts, i)
        while rechts + 1 < len(werte) and werte[rechts + 1] <= v + toleranz:
            rechts += 1
        if rechts - links >= 2:                          # mindestens zwei andere auf derselben Höhe
            treffer += 1
    return treffer / len(werte)


def _vektortext(seite) -> tuple:
    """(Bereiche, sichere Bereiche) mit Text als Vektorpfaden (Befund R-03): Glyphenformen (_glyphenformen)
    gefüllter und gestrichener Pfade, zu Bereichen zusammengefasst. Eine Gruppe braucht VEKTORTEXT_MIN_GRUPPE Formen
    in mindestens drei Größen, von denen keine VEKTORTEXT_GLEICHFORM ausmacht, und ab 13 Formen
    VEKTORTEXT_VIELFALT Größen – Glyphen sind verschieden groß, Diagramm-Marker, Streu- und Lagepläne nicht.
    "Sicher" ist ein Bereich mit einer Gruppe ab VEKTORTEXT_STARK_GRUPPE Formen in VEKTORTEXT_STARK_VIELFALT Größen
    (liest die OCR dort nichts, warnt das Seitenmodell). Auch große gefüllte Pfade zählen: ein zusammengesetzter
    Umriss kann einen ganzen Textblock tragen (gemessen: Anschrift als EIN Pfad, 54 pt hoch, und eine ganze
    Briefseite als ein Pfad blieben sonst unerkannt). Ihre Formen bilden eigene Gruppen, die zusätzlich auf
    gemeinsamen Grundlinien stehen müssen (_grundlinien_anteil) – sonst sind es Diagramme mit Markern und
    Fehlerbalken. Große gestrichene Pfade sind Zeichnungen (Strichschrift steht je Glyphe oder Zeile). Gemessen an
    fremden PDFs: technische Zeichnung, Diagramme einer Fachzeitschrift. Seiten ohne Pfade oder mit über
    VEKTORTEXT_MAX_PFADE (Bounding-Box-Protokoll) werden nicht genauer angesehen (get_drawings ist teurer)."""
    try:
        pfade = sum(1 for art, _ in seite.get_bboxlog() if art in ("fill-path", "stroke-path"))
    except Exception as e:
        _protokollieren(e)
        return [], []
    if not pfade or pfade > VEKTORTEXT_MAX_PFADE:
        return [], []
    formen, formen_gross = [], []
    try:
        for pfad in seite.get_drawings():
            art = pfad.get("type")
            if art not in ("f", "s", "fs"):
                continue
            if 0 < fitz.Rect(pfad["rect"]).height <= VEKTORTEXT_MAX_HOEHE:
                formen.extend(_glyphenformen(pfad))
            elif art != "s":
                formen_gross.extend(_glyphenformen(pfad))
    except Exception as e:
        _protokollieren(e)
        return [], []
    if len(formen) + len(formen_gross) < VEKTORTEXT_MIN_GRUPPE:
        return [], []
    seitenrect = fitz.Rect(seite.rect)
    kandidaten, stark = [], []
    for menge, zusammengesetzt in ((formen, False), (formen_gross, True)):
        for gruppe in _nahe_gruppen(menge, VEKTORTEXT_ABSTAND_PT):
            if len(gruppe) < VEKTORTEXT_MIN_GRUPPE:
                continue                                 # einzelnes Symbol, Logo-Bogen, Unterschrift
            groessen: dict = {}
            for i in gruppe:
                x0, y0, x1, y1 = menge[i]
                schluessel = (round(2 * (x1 - x0)), round(2 * (y1 - y0)))
                groessen[schluessel] = groessen.get(schluessel, 0) + 1
            # Glyphen sind verschieden groß; Diagramm-Marker, Streu- und Lagepläne haben eine bis vier Formen
            if max(groessen.values()) >= VEKTORTEXT_GLEICHFORM * len(gruppe) or len(groessen) < 3 \
                    or (len(groessen) < VEKTORTEXT_VIELFALT and len(gruppe) > 12):
                continue
            if zusammengesetzt and _grundlinien_anteil([menge[i] for i in gruppe]) < VEKTORTEXT_GRUNDLINIE:
                continue
            x0 = min(menge[i][0] for i in gruppe)
            y0 = min(menge[i][1] for i in gruppe)
            x1 = max(menge[i][2] for i in gruppe)
            y1 = max(menge[i][3] for i in gruppe)
            kandidaten.append(fitz.Rect(x0, y0, x1, y1))
            if len(gruppe) >= VEKTORTEXT_STARK_GRUPPE and len(groessen) >= VEKTORTEXT_STARK_VIELFALT:
                stark.append(fitz.Rect(x0, y0, x1, y1))
    aus = []
    for bereich in _vereinige(kandidaten, VEKTORTEXT_ABSTAND_PT):
        r = (bereich + (-2, -2, 2, 2)) & seitenrect
        if not r.is_empty and min(r.width, r.height) >= 4.0:   # auch eine einzelne Namenszeile zählt
            aus.append(r)
    return aus, [r for r in aus if any(r.intersects(s) for s in stark)]


def vektortext_bereiche(seite) -> list:
    """Bereiche mit Text als Vektorpfaden (Befund R-03): Glyphenformen (_glyphenformen) gefüllter und gestrichener
    Pfade, zu Bereichen zusammengefasst (siehe _vektortext)."""
    return _vektortext(seite)[0]


def seiten_pruefung(seite) -> SeitenPruefung:
    """Entscheidet je Seite, ob und wie OCR nötig ist (dokumentierte Schwellen oben).

    modus "seite":  Scan – OCR der ganzen Seite: kein sichtbarer Text (Bilder oder Vektorgrafik vorhanden)
                    oder textarm (< WENIG_TEXT_ZEICHEN) mit Bildfläche >= SCAN_BILD_ANTEIL. Stempel,
                    Faxkopf, Kacheln und Streifen-Scans ändern daran nichts: die Bildfläche zählt in Summe,
                    die Mindestgröße gilt erst nach dem Zusammenfassen.
    modus "bilder": Textseite mit relevanten Bildbereichen (Briefkopf, Unterschrift, Ausweiskopie, Foto,
                    ganzseitiges Hintergrundbild) – OCR dieser Bereiche.
    modus "nein":   reiner Text.
    Schlägt die Bildanalyse fehl, wird die ganze Seite als Bildbereich behandelt (vorsorglich OCR) und eine
    Meldung BILDER_UNGEPRUEFT erzeugt – nie still "kein Bild" (Gutachten KQ-12).
    Textseiten, deren Text sich nicht verlässlich auslesen lässt, werden wie Scans gelesen (modus "seite"):
    Zeichensalat in der Textebene (Befund R-02, Meldung TEXTEBENE_UNLESBAR), Text in Kachelmustern und Text als
    Vektorpfade auf textarmen Seiten (Befund R-03). Text als Vektorpfade auf Seiten mit viel echtem Text: diese
    Bereiche werden wie Bildbereiche gelesen (modus "bilder").
    """
    p = _gemerkt("seite", seite, lambda: _seiten_pruefung(seite))
    return p._replace(bereiche=list(p.bereiche), meldungen=[dict(m) for m in p.meldungen])


def _seiten_pruefung(seite) -> SeitenPruefung:
    meldungen: list = []
    seitenrect = fitz.Rect(seite.rect)
    nr = seite.number
    try:
        infos = seite.get_image_info()
        rechtecke = []
        for info in infos:
            r = fitz.Rect(info["bbox"]) & seitenrect
            if not r.is_empty and not r.is_infinite:
                rechtecke.append(r)
        bereiche = [r for r in _vereinige(rechtecke) if _relevant(r, seitenrect)]
    except Exception as e:
        _protokollieren(e)
        meldungen.append(_meldung("warnung", "BILDER_UNGEPRUEFT",
                                  f"Seite {nr + 1}: Bildanalyse fehlgeschlagen ({e}) – die ganze "
                                  f"Seite wird vorsorglich per OCR gelesen, bitte prüfen.", nr))
        bereiche = [seitenrect]
    flaeche = abs(seitenrect) or 1.0
    bildanteil = sum(abs(r) for r in bereiche) / flaeche
    try:
        befund = textebene_pruefen(seite)
        zeichen = befund.zeichen
    except Exception as e:
        _protokollieren(e)
        befund = None
        zeichen = _sichtbare_zeichen(seite, meldungen)
    if zeichen == 0:
        modus = "seite" if bereiche or _hat_zeichnungen(seite) else "nein"
    elif zeichen < WENIG_TEXT_ZEICHEN and bildanteil >= SCAN_BILD_ANTEIL:
        modus = "seite"
    else:
        modus = "bilder" if bereiche else "nein"
    if zeichen and befund is not None and befund.unlesbar:
        modus = "seite"
        meldungen.append(_meldung(
            "warnung", "TEXTEBENE_UNLESBAR",
            f"Seite {nr + 1}: Der Text ist im PDF falsch gespeichert (Schrift ohne gültige Zeichenzuordnung) – die "
            f"Seite wird deshalb per Texterkennung gelesen und geschwärzt. Bitte das Ergebnis dieser Seite besonders "
            f"sorgfältig prüfen.", nr))
    elif zeichen and modus != "seite" and befund is not None and befund.verborgen >= VERBORGEN_MIN_ZEICHEN \
            and befund.muster:
        modus = "seite"
        meldungen.append(_meldung(
            "hinweis", "OCR_GELESEN",
            f"Seite {nr + 1}: enthält Text in einem Füllmuster, der sich nicht auslesen lässt – die Seite wird per "
            f"Texterkennung gelesen.", nr))
    if zeichen and befund is not None and befund.verborgen >= VERBORGEN_MIN_ZEICHEN and not befund.muster:
        # Befund R-03, Runde 2: abgeschnittener Text (überlanger Formularwert, Tabellenzelle) – unsichtbar, die OCR
        # sieht ihn nicht, Textprogramme lesen ihn aber; die Schwärzung entfernt ihn (keine Ganzseiten-OCR)
        meldungen.append(_meldung(
            "warnung", "TEXT_ABGESCHNITTEN",
            f"Seite {nr + 1}: enthält abgeschnittenen Text (z. B. einen zu langen Formularwert), der unsichtbar ist, "
            f"von Programmen aber mitgelesen wird – er wird nicht geprüft und beim Schwärzen entfernt. Ohne "
            f"Schwärzung die Datei so nicht weitergeben.", nr))
    vektor: list = []
    sicher: list = []
    if zeichen and modus != "seite":
        vektor, sicher = _vektortext(seite)
        if vektor:
            if zeichen < WENIG_TEXT_ZEICHEN:
                modus = "seite"
            else:
                # Vektortext-Bereiche zählen auch unter der Mindestgröße der Bildbereiche (eine Namenszeile)
                bereiche = [r for r in _vereinige(bereiche + vektor)
                            if _relevant(r, seitenrect) or any(r.intersects(v) for v in vektor)]
                bildanteil = sum(abs(r) for r in bereiche) / flaeche
                modus = "bilder"
            meldungen.append(_meldung(
                "hinweis", "OCR_GELESEN",
                f"Seite {nr + 1}: enthält Text als Grafik (Kurven statt Schrift) – er wird per Texterkennung gelesen.",
                nr))
    return SeitenPruefung(modus, bereiche, zeichen, bildanteil, meldungen, tuple(sicher))


def bild_bereiche(seite, meldungen=None) -> list:
    """Relevante Bildbereiche der Seite (zusammengefasst, auf die Seite beschnitten, Winzlinge entfernt).
    meldungen: optionale Liste, an die Meldungen (fehlgeschlagene Bildanalyse) angehängt werden."""
    pruefung = seiten_pruefung(seite)
    if meldungen is not None:
        meldungen.extend(pruefung.meldungen)
    return pruefung.bereiche


def ocr_noetig(seite, meldungen=None) -> str:
    """"nein" | "seite" | "bilder" – siehe seiten_pruefung()."""
    pruefung = seiten_pruefung(seite)
    if meldungen is not None:
        meldungen.extend(pruefung.meldungen)
    return pruefung.modus


def ist_scan_seite(seite) -> bool:
    """Kompatibilität: True, wenn die ganze Seite per OCR gelesen werden muss."""
    return ocr_noetig(seite) == "seite"


# ----------------------------------------------------------------------
# Plausibilität und Ausrichtung
# ----------------------------------------------------------------------
def _lesung_bewerten(texte) -> dict:
    """Bewertet eine OCR-Lesung: {"quote": Anteil starker Wörter, "treffer": Anzahl, "tokens": Wörter}.
    Stark = häufiges Wort (>= 3 Buchstaben, siehe _HAEUFIGE_WOERTER) oder wohlgeformte Struktur
    (Datum, Betrag, Uhrzeit, IBAN-Anfang, E-Mail)."""
    tokens = []
    for t in texte:
        kern = unicodedata.normalize("NFC", str(t)).strip(_RANDZEICHEN + " ")
        if kern:
            tokens.append(kern)
    treffer = lange = 0
    for kern in tokens:
        wort = len(kern) >= 3 and kern.lower() in _HAEUFIGE_WOERTER
        if wort or _STRUKTUR_TOKEN.fullmatch(kern):
            treffer += 1
            if (wort and len(kern) >= 5) or _LANGE_STRUKTUR.fullmatch(kern):
                lange += 1
    return {"quote": treffer / len(tokens) if tokens else 0.0, "treffer": treffer, "tokens": len(tokens),
            "lange_treffer": lange}


def lesung_plausibel(texte) -> bool:
    """Öffentlich: Ist eine OCR-Lesung (Liste von Wörtern/Texten) plausibel? Dieselbe Regel wie die
    Ausrichtungssuche (_plausibel(_lesung_bewerten(...))); die internen Namen bleiben für ältere Aufrufer
    (restrisiko) erhalten."""
    return _plausibel(_lesung_bewerten(texte))


def _plausibilitaet(texte) -> float:
    """Plausibilität einer Lesung auf der Skala 0..1 (Quote starker Wörter / PLAUSIBEL_SKALA, gekappt)."""
    return min(1.0, _lesung_bewerten(texte)["quote"] / PLAUSIBEL_SKALA)


def _kurz_plausibel(b) -> bool:
    """Kurze Lesung (<= KLEINE_SEITE_TOKENS Wörter) mit einem starken Wort. Für Proben auf langen Salatseiten
    (klein_erlaubt=False, siehe KLEINE_SEITE_SALAT) zählt nur ein langer Treffer (Wort ab 5 Buchstaben,
    Datum, Betrag, E-Mail): zufällige Treffer im Buchstabensalat sind kurz ("den", "Ein", "are")."""
    if b["tokens"] > KLEINE_SEITE_TOKENS:
        return False
    if b.get("klein_erlaubt", True):
        return b["treffer"] >= 1
    return b.get("lange_treffer", 0) >= 1


def _klar(b) -> bool:
    return _kurz_plausibel(b) or (b["treffer"] >= MIN_TREFFER and b["quote"] >= WORTQUOTE_KLAR)


def _plausibel(b) -> bool:
    return _kurz_plausibel(b) or (b["treffer"] >= MIN_TREFFER and b["quote"] >= WORTQUOTE_MIN)


def _naechster_winkel(bewertungen: dict):
    """Welche Ausrichtung als Nächstes gelesen werden muss; None = Suche beendet.
    0° zuerst; 180° immer, wenn 0° nicht klar plausibel ist; 90°/270° nur, wenn weder 0° noch 180°
    plausibel sind (dort Abbruch, sobald eine Drehung klar plausibel ist)."""
    if 0 not in bewertungen:
        return 0
    b0 = bewertungen[0]
    if _klar(b0) or b0["tokens"] < MIN_TOKENS_SUCHE:
        return None
    if 180 not in bewertungen:
        return 180
    if _klar(bewertungen[180]) or _plausibel(b0) or _plausibel(bewertungen[180]):
        return None
    for w in (90, 270):
        if w not in bewertungen:
            return w
        if _klar(bewertungen[w]):
            return None
    return None


def _ausrichtung_waehlen(bewertungen: dict) -> int:
    """Gelesene Ausrichtung mit der besten Lesung. Eine Drehung gewinnt nur, wenn sie für sich plausibel
    und deutlich besser als 0° ist – sonst bleibt 0° (aufrechte Code-/Zahlentabellen werden nicht gedreht)."""
    b0 = bewertungen.get(0, {"quote": 0.0, "treffer": 0, "tokens": 0})
    beste = 0
    for w in (180, 90, 270):
        b = bewertungen.get(w)
        if b is None or not _plausibel(b):
            continue
        if b["quote"] < DREHUNG_FAKTOR * b0["quote"] or b["quote"] < b0["quote"] + DREHUNG_VORSPRUNG:
            continue
        if beste == 0 or b["quote"] > bewertungen[beste]["quote"]:
            beste = w
    return beste


# ----------------------------------------------------------------------
# Bildanalyse vor der OCR: Schräglage, ungleichmäßiger Hintergrund (numpy; ohne numpy: keine Analyse)
# ----------------------------------------------------------------------
def _numpy():
    try:
        import numpy
        return numpy
    except Exception:      # numpy fehlt (kommt sonst mit PyMuPDF 2.x und spaCy): ohne Bildanalyse weiter
        return None


def _grauwerte(pix):
    """Pixmap -> 2D-Array uint8 (Graustufen). Liest die Pixel ohne Kopie (samples_mv) und rechnet Farbbilder in
    Streifen um (Befund R-06, Runde 2: bei 40 MP lagen sonst rund 300 MB Zwischenwerte im Speicher)."""
    np = _numpy()
    daten = getattr(pix, "samples_mv", None)
    if daten is None:
        daten = pix.samples
    a = np.frombuffer(daten, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    if pix.n >= 3:
        aus = np.empty((pix.height, pix.width), dtype=np.uint8)
        schritt = max(1, HINTERGRUND_STREIFEN_PIXEL // max(1, pix.width))
        for r0 in range(0, pix.height, schritt):
            b = a[r0:r0 + schritt]
            aus[r0:r0 + schritt] = (b[:, :, 0].astype(np.uint16) * 77 + b[:, :, 1].astype(np.uint16) * 150
                                    + b[:, :, 2].astype(np.uint16) * 29) >> 8
        return aus
    return a[:, :, 0].copy()


def schraeglage_schaetzen(grau) -> float:
    """Schräglage eines Graustufenbilds (2D-Array, Text dunkel) in Grad: der Winkel, unter dem das
    Projektionsprofil der dunklen Pixel am schärfsten ist (Textzeilen = Spitzen). Vorzeichen wie
    fitz.Matrix.prerotate: Rendern mit prerotate(-schraeg) richtet die Zeilen waagerecht aus.
    0.0, wenn zu wenig Text da ist oder numpy fehlt."""
    np = _numpy()
    if np is None or grau is None or grau.size == 0:
        return 0.0
    schwelle = min(160, int(np.percentile(grau, 50)) - 40)
    ys, xs = np.nonzero(grau < schwelle)
    if len(xs) < SCHRAEG_MIN_PIXEL:
        return 0.0
    if len(xs) > SCHRAEG_MAX_PIXEL:
        schritt = int(math.ceil(len(xs) / SCHRAEG_MAX_PIXEL))
        ys, xs = ys[::schritt], xs[::schritt]
    ys = ys.astype(np.float64)
    xs = xs.astype(np.float64) - grau.shape[1] / 2.0

    def schaerfe(grad):
        y = ys - xs * math.tan(math.radians(grad))
        profil = np.bincount((y - y.min()).astype(np.int64)).astype(np.float64)
        return float((profil * profil).sum())

    grob = max(np.arange(-SCHRAEG_MAX_GRAD, SCHRAEG_MAX_GRAD + 1e-9, 0.25), key=schaerfe)
    fein = max(np.arange(grob - 0.25, grob + 0.25 + 1e-9, 0.025), key=schaerfe)
    grad = float(round(fein, 3))
    return grad if abs(grad) >= SCHRAEG_MIN_GRAD else 0.0


def _hintergrund(grau, block: int):
    """Geschätzter Papierhintergrund (hellster Wert je Block, 3x3-Maximum, 3x3-Mittel) in Blockauflösung."""
    np = _numpy()
    h, w = grau.shape
    hb, wb = (h + block - 1) // block, (w + block - 1) // block
    rand = np.pad(grau, ((0, hb * block - h), (0, wb * block - w)), mode="edge")
    klein = rand.reshape(hb, block, wb, block).max(axis=(1, 3)).astype(np.float32)
    p = np.pad(klein, 1, mode="edge")
    m = np.max([p[dy:dy + hb, dx:dx + wb] for dy in range(3) for dx in range(3)], axis=0)
    p = np.pad(m, 1, mode="edge")
    return np.mean([p[dy:dy + hb, dx:dx + wb] for dy in range(3) for dx in range(3)], axis=0)


def hintergrund_ungleichmaessig(grau) -> bool:
    """Ist der Papierhintergrund ungleichmäßig (Schatten, Foto, dunkle Kopierränder)? grau: ~100 dpi."""
    np = _numpy()
    if np is None or grau is None or min(grau.shape) < 32:
        return False
    bg = _hintergrund(grau, max(4, HINTERGRUND_BLOCK * SCHRAEG_DPI // OCR_DPI))
    unten, oben = np.percentile(bg, [5, 95])
    return float(oben - unten) >= HINTERGRUND_SPANNE


def hintergrund_herausrechnen(grau, block: int = HINTERGRUND_BLOCK):
    """Graustufenbild durch den geschätzten Hintergrund teilen: Schatten und Papierton werden weiß,
    Schrift bleibt dunkel (vor der Binarisierung durch Tesseract). Gerechnet wird in Streifen von höchstens
    HINTERGRUND_STREIFEN_PIXEL Pixeln (Befund R-06, Runde 2: in einem Stück brauchte ein 40-MP-Foto 505 MB
    Zwischenspeicher, in Streifen rund 50 MB); das Ergebnis ist bitgleich."""
    np = _numpy()
    h, w = grau.shape
    bg = _hintergrund(grau, block)
    aus = np.empty((h, w), dtype=np.uint8)
    schritt = block * max(1, HINTERGRUND_STREIFEN_PIXEL // max(1, w * block))
    for r0 in range(0, h, schritt):
        r1 = min(h, r0 + schritt)
        voll = np.repeat(np.repeat(bg[r0 // block:(r1 + block - 1) // block], block, axis=0), block, axis=1)
        stueck = grau[r0:r1].astype(np.float32)
        stueck /= np.maximum(voll[:r1 - r0, :w], 1.0)
        stueck *= 255.0
        np.clip(stueck, 0, 255, out=stueck)
        aus[r0:r1] = stueck
    return aus


def _flaeche_pt(seite, clip) -> float:
    r = fitz.Rect(clip) & seite.rect if clip is not None else fitz.Rect(seite.rect)
    return max(abs(r), 1.0) if not r.is_empty else 1.0


def dpi_grenze(seite, clip=None) -> float:
    """Höchste Auflösung (dpi), mit der Seite bzw. Ausschnitt höchstens MAX_RENDER_PIXEL Pixel ergeben."""
    return 72.0 * math.sqrt(MAX_RENDER_PIXEL / _flaeche_pt(seite, clip))


def _bild_aufloesung(seite, clip=None):
    """Echte Auflösung (dpi) des Bilds, das die Seite bzw. den Ausschnitt prägt (bedeckt mindestens
    GROSS_BILD_ANTEIL der Fläche), sonst None – z. B. 72 dpi bei einem Handyfoto, das mit 1 px = 1 pt
    gewandelt wurde."""
    bereich = fitz.Rect(clip) & seite.rect if clip is not None else fitz.Rect(seite.rect)
    flaeche = _flaeche_pt(seite, clip)
    beste = None
    try:
        for info in seite.get_image_info():
            box = fitz.Rect(info["bbox"])
            sichtbar = box & bereich
            if sichtbar.is_empty or abs(sichtbar) < GROSS_BILD_ANTEIL * flaeche or box.width <= 0 or box.height <= 0:
                continue
            dpi = 72.0 * max(info.get("width", 0) / box.width, info.get("height", 0) / box.height)
            if dpi > 0 and (beste is None or dpi > beste):
                beste = dpi
    except Exception as e:
        _protokollieren(e)
    return beste


def _nur_bild(seite, clip=None) -> bool:
    """Trägt die Seite bzw. der Ausschnitt außer Bildern keinen Inhalt – keinen sichtbaren Text und keine
    Vektorgrafik (Befund R-06, Runde 2)? Nur dann bestimmt die Auflösung des Bilds, wie fein es sich lesen lässt;
    liegt Text oder ein Schriftfeld als Kurven über einer groben Unterlage, braucht er die volle Auflösung.
    Unsichtbarer Text (Rendermodus 3, OCR-Ebene) und Beschneidungspfade zählen nicht. Im Fehlerfall False."""
    bereich = fitz.Rect(clip) & seite.rect if clip is not None else fitz.Rect(seite.rect)
    try:
        for art, box in seite.get_bboxlog():
            if art in ("fill-text", "stroke-text", "fill-path", "stroke-path"):
                r = fitz.Rect(box)
                if not r.is_empty and r.intersects(bereich):
                    return False
        return True
    except Exception as e:
        _protokollieren(e)
        return False


def render_aufloesung(seite, clip=None, dpi: int = OCR_DPI) -> tuple:
    """(Auflösung, Grund) der OCR-Lesung (Befund R-06). Normale Seiten: (`dpi`, "voll"). Ergäbe `dpi` mehr als
    MAX_RENDER_PIXEL Pixel (Handyfotos mit 1 px = 1 pt, A0-Pläne): Besteht die Seite bzw. der Ausschnitt nur aus
    Bildern, die echte Auflösung des prägenden Bilds (kleine Bilder bis doppelt so fein, mindestens
    GROSS_MIN_DPI) – Grund "bild"; sonst die höchste Auflösung innerhalb der Grenze – Grund "speicher". Gemessen
    (Befund R-06, Runde 2): ein Schriftfeld als Kurven über einer Unterlage mit 17 dpi wurde mit 34 dpi gelesen
    (0 Wörter), mit der Grenze (227 dpi auf A1) vollständig. Dieselbe Regel gilt für Lesung, Proben und Kontroll-OCR."""
    grenze = dpi_grenze(seite, clip)
    if dpi <= grenze:
        return int(dpi), "voll"
    nativ = _bild_aufloesung(seite, clip) if _nur_bild(seite, clip) else None
    if nativ is None:
        return max(1, int(min(dpi, grenze))), "speicher"
    ziel = max(nativ, min(GROSS_MIN_DPI, GROSS_HOCHSKALIERUNG * nativ))
    aufloesung = max(1, int(min(dpi, grenze, ziel)))
    # fast die eigene Auflösung des Bilds (48-MP-Foto: 65 statt 72 dpi) verliert nichts; deutlich darunter schon
    return aufloesung, ("bild" if aufloesung >= GROSS_BILD_NAH * nativ else "speicher")


def render_dpi(seite, clip=None, dpi: int = OCR_DPI) -> int:
    """Auflösung, mit der die OCR die Seite bzw. den Ausschnitt rendert (render_aufloesung ohne Grund)."""
    return render_aufloesung(seite, clip, dpi)[0]


def _bildanalyse(seite, clip, winkel: int, dpi_max: int = SCHRAEG_DPI) -> dict:
    """Schräglage (in Leserichtung `winkel`) und Hintergrund der Seite bzw. des Ausschnitts, aus einem
    Rendering mit SCHRAEG_DPI (höchstens dpi_max, auf großen Seiten weniger). Fehler oder fehlendes numpy:
    {"schraeg": 0.0, "hintergrund": False}."""
    ergebnis = {"schraeg": 0.0, "hintergrund": False, "tinte": None}
    if _numpy() is None:
        return ergebnis
    try:
        aufloesung = min(SCHRAEG_DPI, dpi_max)
        matrix = fitz.Matrix(aufloesung / 72.0, aufloesung / 72.0).prerotate(winkel)
        pix = seite.get_pixmap(matrix=matrix, clip=clip, colorspace=fitz.csGRAY, alpha=False)
        grau = _grauwerte(pix)
        ergebnis["schraeg"] = schraeglage_schaetzen(grau)
        ergebnis["hintergrund"] = hintergrund_ungleichmaessig(grau)
        np = _numpy()
        ergebnis["tinte"] = float((grau < min(160, int(np.percentile(grau, 50)) - 40)).mean())
    except Exception as e:
        _protokollieren(e)
    return ergebnis


# ----------------------------------------------------------------------
# OCR-Kern (läuft im Kindprozess ODER – nur wenn kein Pool startbar ist – im eigenen Prozess)
# ----------------------------------------------------------------------
_LINIEN_ZEICHEN = "|¦"           # senkrechte Tabellenlinien, die Tesseract als Zeichen liest
# Wörter aus höchstens zwei dieser Zeichen, die FREI in der Zeile stehen, sind Staub/Rauschen ("°", ".", ";",
# "'") – sie zerreißen sonst "Etikett: Wert" in Zellen ("Name:\t\t:\t\tHerr …"). Bedeutungstragende Zeichen
# bleiben immer: * (geboren), & § % € + # @ / und ein am Wort hängender Doppelpunkt ("Geburtsdatum :").
_RAUSCH_ZEICHEN = frozenset(".,:;'\"`´°^~-_–—·•()[]{}<>!?\\¸¨")
RAUSCH_ABSTAND = 0.6          # frei = Lücke zu beiden Nachbarn > 0,6 x Worthöhe


def _rauschen(text: str) -> bool:
    return 0 < len(text) <= 2 and all(c in _RAUSCH_ZEICHEN for c in text)


def _linien_trennen(text: str, x0: float, x1: float) -> list:
    """Ein OCR-Wort mit eingelesenen Tabellenlinien ("1|Wolkow,", "1.714,85|01.12.2039", "|") in seine Teile
    zerlegen: [(Text, x0, x1)] in Wortkoordinaten (anteilig nach Zeichen), Linienzeichen entfallen."""
    if not any(c in _LINIEN_ZEICHEN for c in text):
        return [(text, x0, x1)]
    breite = (x1 - x0) / max(len(text), 1)
    teile, start = [], 0
    for i, c in enumerate(text + "|"):
        if c in _LINIEN_ZEICHEN:
            if i > start:
                teile.append((text[start:i], x0 + start * breite, x0 + i * breite))
            start = i + 1
    return teile


ENTARTET_FAKTOR = 3.0         # Zeile, deren Wortkästen höher sind als 3 x Median der Seite …
ENTARTET_ZEICHEN = 4.0        # … und höher als 4 x ihre mittlere Zeichenbreite: entartete Zeilenmaße


def _entartete_zeilen_reparieren(woerter, pix, dpi):
    """Die in MuPDF eingebaute OCR schreibt einzelne Zeilen mit unsinniger Schriftgröße/Grundlinie ins OCR-PDF
    (gemessen: "Geburtsdatum …" mit 86 pt statt 14 pt, Kasten über die ganze Seitenhöhe), obwohl Tesseract die
    Wörter richtig gefunden hat; die waagerechte Lage stimmt. Geschwärzt würde dann ein seitenhoher Streifen.
    Reparatur: Im Bild (pix) wird im waagerechten Bereich der Zeile das Tintenband gesucht, das kein anderes
    Wort erklärt, und die Wörter werden dorthin gesetzt. woerter: Liste von Listen [x0, y0, x1, y1, text, b, l, w]
    in Koordinaten des OCR-PDFs (Punkte, Rendering-Richtung). Rückgabe: (repariert, nicht reparierbar)."""
    if len(woerter) < 3:
        return 0, 0
    hoehen = sorted(w[3] - w[1] for w in woerter)
    median = hoehen[len(hoehen) // 2]
    zeilen: dict = {}
    for w in woerter:
        zeilen.setdefault((w[5], w[6]), []).append(w)
    entartet = []
    for schluessel, ws in zeilen.items():
        h = max(w[3] - w[1] for w in ws)
        zeichen = sum(len(str(w[4])) for w in ws) or 1
        breite = sum(w[2] - w[0] for w in ws) / zeichen
        if h > ENTARTET_FAKTOR * median and h > ENTARTET_ZEICHEN * max(breite, 0.5):
            entartet.append(schluessel)
    if not entartet:
        return 0, 0
    np = _numpy()
    if np is None or pix is None:
        return 0, len(entartet)
    try:
        grau = _grauwerte(pix)
    except Exception as e:
        _protokollieren(e)
        return 0, len(entartet)
    s = dpi / 72.0                                         # Punkte -> Pixel
    tinte = grau < min(160, int(np.percentile(grau, 50)) - 60)
    erklaert = np.zeros_like(tinte)
    kaputt = {id(w) for k in entartet for w in zeilen[k]}
    for w in woerter:
        if id(w) in kaputt:
            continue
        x0, y0 = max(0, int(w[0] * s) - 2), max(0, int(w[1] * s) - 2)
        x1, y1 = min(tinte.shape[1], int(w[2] * s) + 3), min(tinte.shape[0], int(w[3] * s) + 3)
        if x1 > x0 and y1 > y0:
            erklaert[y0:y1, x0:x1] = True
    offen = tinte & ~erklaert
    med_px = max(2.0, median * s)
    repariert = nicht = 0
    for k in entartet:
        ws = zeilen[k]
        x0 = max(0, int(min(w[0] for w in ws) * s))
        x1 = min(offen.shape[1], int(max(w[2] for w in ws) * s) + 1)
        if x1 - x0 < 2:
            nicht += 1
            continue
        profil = offen[:, x0:x1].sum(axis=1)
        schwelle = max(2, int(0.01 * (x1 - x0)))
        zeilen_mit = np.nonzero(profil >= schwelle)[0]
        baender = []
        if len(zeilen_mit):
            anfang = vorige = int(zeilen_mit[0])
            for y in zeilen_mit[1:]:
                y = int(y)
                if y - vorige > 0.3 * med_px:
                    baender.append((anfang, vorige + 1))
                    anfang = y
                vorige = y
            baender.append((anfang, vorige + 1))
        kandidaten = [(int(profil[a:b].sum()), a, b) for a, b in baender if 0.4 * med_px <= b - a <= 4.0 * med_px]
        if not kandidaten:
            nicht += 1
            continue
        _, a, b = max(kandidaten)
        reihe0, reihe1 = max(0, a - int(med_px)), min(offen.shape[0], b + int(med_px))
        ws = sorted(ws, key=lambda w: w[0])
        for i, w in enumerate(ws):
            # Die linke Kante stimmt; die rechte ist mit der falschen Schriftgröße berechnet: bis zum nächsten
            # Wort (bzw. höchstens die dreifache Breite) die letzte Tintenspalte im Band suchen
            wx0 = max(0, int(w[0] * s))
            grenze = int(ws[i + 1][0] * s) - 1 if i + 1 < len(ws) else int((w[0] + 3 * (w[2] - w[0])) * s)
            grenze = min(offen.shape[1], max(grenze, wx0 + 1))
            band = tinte[a:b, wx0:grenze]
            spalten = np.nonzero(band.sum(axis=0) > 0)[0] if band.size else []
            wx1 = wx0 + int(spalten[-1]) + 1 if len(spalten) else min(offen.shape[1], int(w[2] * s) + 1)
            if i + 1 == len(ws) and len(spalten):
                # letztes Wort: an einer Lücke von mehr als einer Zeilenhöhe endet es
                luecken = np.diff(spalten)
                bruch = np.nonzero(luecken > med_px)[0]
                if len(bruch):
                    wx1 = wx0 + int(spalten[bruch[0]]) + 1
            fenster = offen[reihe0:reihe1, wx0:max(wx1, wx0 + 1)]
            reihen = np.nonzero(fenster.sum(axis=1) > 0)[0] if fenster.size else []
            if len(reihen):
                oben, unten = reihe0 + int(reihen[0]), reihe0 + int(reihen[-1]) + 1
            else:
                oben, unten = a, b
            w[1], w[3] = oben / s, unten / s
            w[2] = max(w[2], wx1 / s)
        repariert += 1
    return repariert, nicht


def _woerter_aus_ocr_pdf(ocr_bytes, dpi, pix_x, pix_y, matrix, pix=None, zaehler=None):
    """Wörter (8-Tupel wie get_text("words")) aus dem OCR-PDF, in Seitenkoordinaten umgerechnet.
    Reihenfolge und Block-/Zeilennummern sind die Lesefolge der OCR (Grundlage für woerter_zu_zeilen).
    Als "|" gelesene senkrechte Tabellenlinien entfallen; ein Wort, an dem eine Linie klebt, wird an ihr
    geteilt (die Teile sind Zellinhalte). Entartete Zeilenmaße werden mit dem Bild (pix) repariert
    (_entartete_zeilen_reparieren); zaehler (dict) erhält "entartet_repariert"/"entartet_offen"."""
    ocr_doc = fitz.open("pdf", ocr_bytes)
    try:
        ocr_seite = ocr_doc[0]
        zoom = fitz.Matrix(dpi / 72.0, dpi / 72.0)        # OCR-PDF (Punkte bei dpi) -> Pixel
        rueck = ~matrix                                    # Pixel -> Seitenkoordinaten
        roh = []
        for w in ocr_seite.get_text("words"):
            for text, tx0, tx1 in _linien_trennen(w[4], w[0], w[2]):
                roh.append([tx0, w[1], tx1, w[3], text, w[5], w[6], w[7]])
        repariert, offen = _entartete_zeilen_reparieren(roh, pix, dpi)
        if zaehler is not None:
            zaehler["entartet_repariert"] = zaehler.get("entartet_repariert", 0) + repariert
            zaehler["entartet_offen"] = zaehler.get("entartet_offen", 0) + offen
        ergebnis = []
        for w in roh:
            r = fitz.Rect(w[0], w[1], w[2], w[3]) * zoom
            r = fitz.Rect(r.x0 + pix_x, r.y0 + pix_y, r.x1 + pix_x, r.y1 + pix_y) * rueck
            r.normalize()
            ergebnis.append((r.x0, r.y0, r.x1, r.y1, w[4], w[5], w[6], w[7]))
        return ergebnis
    finally:
        ocr_doc.close()


def _ocr_durchlauf(seite, dpi, clip, winkel, sprache, tessdata, hintergrund=False, zaehler=None, kamm=None):
    """Rendert die Seite (oder den Ausschnitt) um `winkel` gedreht, lässt Tesseract laufen und
    liefert die Wörter in Seitenkoordinaten (Drehung herausgerechnet). hintergrund: ungleichmäßigen
    Papierhintergrund (Schatten) vorher herausrechnen. zaehler: siehe _woerter_aus_ocr_pdf.
    kamm (dict, nur volle Lesungen): Kammfelder suchen, ihre Linien vor der Erkennung entfernen, die Felder ein
    zweites Mal lesen (_kammfelder_lesen); kamm["felder"] erhält die Felder in Seitenkoordinaten."""
    matrix = fitz.Matrix(dpi / 72.0, dpi / 72.0).prerotate(winkel)
    pix = None
    if hintergrund and _numpy() is not None:
        try:
            grau_pix = seite.get_pixmap(matrix=matrix, clip=clip, colorspace=fitz.csGRAY, alpha=False)
            ursprung = (grau_pix.x, grau_pix.y)
            grau = _grauwerte(grau_pix)
            del grau_pix
            grau = hintergrund_herausrechnen(grau, max(4, HINTERGRUND_BLOCK * dpi // OCR_DPI))
            grau_pix = fitz.Pixmap(fitz.csGRAY, grau.shape[1], grau.shape[0], grau.tobytes(), False)
            del grau
            # RGB ist Pflicht (siehe unten); MuPDF wandelt Grau -> RGB ohne den Umweg über numpy (Befund R-06)
            pix = fitz.Pixmap(fitz.csRGB, grau_pix)
            del grau_pix
            pix.set_origin(*ursprung)
        except Exception as e:
            if _speicherfehler(e):
                raise
            _protokollieren(e)
            pix = None
    if pix is None:
        # RGB ist Pflicht: mit Graustufen-Pixmaps liefert pdfocr_tobytes keine Wörter (MuPDF 1.28)
        pix = seite.get_pixmap(matrix=matrix, clip=clip, colorspace=fitz.csRGB, alpha=False)
    pix.set_dpi(dpi, dpi)
    felder, sauber = [], None
    if kamm is not None:
        bereinigt, felder, sauber = _kammfelder_vorbereiten(pix, dpi)
        if KAMM_HAUPTLAUF_BEREINIGT:
            pix = bereinigt
        del bereinigt
    gross = pix.width * pix.height >= GROSS_AUFTRAG_PIXEL      # unkomprimiert läge das Bild ein zweites Mal im Speicher
    ocr_bytes = pix.pdfocr_tobytes(compress=gross, language=sprache, tessdata=tessdata)
    woerter = _woerter_aus_ocr_pdf(ocr_bytes, dpi, pix.x, pix.y, matrix, pix, zaehler)
    if felder:
        woerter = _kammfelder_lesen(woerter, felder, sauber, pix, dpi, matrix, sprache, tessdata, kamm)
    return woerter


def _kammfelder_vorbereiten(pix, dpi):
    """(Pixmap, Felder, bereinigtes Graubild): Kammfelder im Rendering suchen und ihre Linien weiß übermalen. Ohne
    Kammfeld (oder ohne numpy, bei Riesenseiten, bei einem Fehler) bleibt das Rendering unverändert: ([], None)."""
    if _numpy() is None or pix.width * pix.height > KAMM_MAX_PIXEL:
        return pix, [], None
    try:
        grau = _grauwerte(pix)
        felder = _kammraster.kammfelder_finden(grau, dpi)
        if not felder:
            return pix, [], None
        vorher = grau.copy()
        _kammraster.linien_entfernen(grau, felder)
        felder = _kammraster.fuellung_bestimmen(grau, felder, dpi)
        # nur die übermalten Pixel ändern sich, Farbe und alles andere bleiben wie im Rendering
        np = _numpy()
        daten = getattr(pix, "samples_mv", None)
        bild = np.frombuffer(daten if daten is not None else pix.samples, dtype=np.uint8)
        bild = bild.reshape(pix.height, pix.width, pix.n).copy()
        bild[grau != vorher] = 255
        del vorher
        neu = fitz.Pixmap(pix.colorspace, pix.width, pix.height, bild.tobytes(), False)
        del bild
        neu.set_origin(pix.x, pix.y)
        neu.set_dpi(dpi, dpi)
        return neu, felder, grau
    except Exception as e:
        if _speicherfehler(e):
            raise
        _protokollieren(e)
        return pix, [], None


def _px_rechteck(r, pix_x, pix_y, rueck) -> list:
    q = fitz.Rect(r[0] + pix_x, r[1] + pix_y, r[2] + pix_x, r[3] + pix_y) * rueck
    q.normalize()
    return [round(q.x0, 2), round(q.y0, 2), round(q.x1, 2), round(q.y1, 2)]


def _feld_auf_seite(feld, pix_x, pix_y, rueck) -> dict:
    """Kammfeld (Pixel des Renderings) in Seitenkoordinaten: {"rahmen", "kaesten", "gefuellt", "offen"}."""
    return {"rahmen": _px_rechteck(_kammraster.feld_bereich(feld), pix_x, pix_y, rueck),
            "kaesten": [_px_rechteck(k, pix_x, pix_y, rueck) for k in feld.kaesten],
            "gefuellt": [bool(g) for g in feld.gefuellt], "offen": feld.offen}


def _im_feld(w, feld, rand: float = KAMM_RAND_PT) -> bool:
    """Steht das Wort im Feld (Mitte in einem Kästchen samt Wand)? Nicht der Rahmen: siehe kammraster.im_feld."""
    return _kammraster.im_feld(feld, (w[0] + w[2]) / 2.0, (w[1] + w[3]) / 2.0, rand_x=rand + 0.5, rand_y=rand)


def kaesten_bedeckt(feld, woerter) -> list:
    """Je Kästchen eines Felds (Seitenkoordinaten): überdeckt ein Wort es (mindestens 40 % seiner Breite und 30 %
    seiner Höhe)? Ein Zeichen ist schmaler als sein Kästchen."""
    aus = []
    for k in feld["kaesten"]:
        b, h = max(k[2] - k[0], 0.1), max(k[3] - k[1], 0.1)
        aus.append(any(min(k[2], w[2]) - max(k[0], w[0]) >= 0.4 * b and min(k[3], w[3]) - max(k[1], w[1]) >= 0.3 * h
                       for w in woerter))
    return aus


def _lesung_guete(feld, woerter) -> tuple:
    """(gefüllte Kästchen mit Wort, -Abweichung der Zeichenzahl von den gefüllten Kästchen) – größer ist besser."""
    bedeckt = kaesten_bedeckt(feld, woerter)
    n = sum(1 for g in feld["gefuellt"] if g)
    treffer = sum(1 for g, b in zip(feld["gefuellt"], bedeckt) if g and b)
    zeichen = sum(1 for w in woerter for c in str(w[4]) if c.isalnum())
    return treffer, -abs(zeichen - n)


def _kammfelder_lesen(woerter, felder, sauber, pix, dpi, matrix, sprache, tessdata, kamm) -> list:
    """Zweiter Lauf nur über die Kammfelder (kammraster.nur_felder, KAMM_PSM) und Wahl der besseren Lesung je Feld
    (_lesung_guete). Die Wörter des zweiten Laufs stehen an der Stelle der ersetzten (Lesefolge, Block und Zeile der
    OCR) bzw. hinter dem Feldnamen derselben Zeile."""
    rueck = ~matrix
    seiten_felder = [_feld_auf_seite(f, pix.x, pix.y, rueck) for f in felder]
    kamm["felder"] = seiten_felder
    if not any(any(f["gefuellt"]) for f in seiten_felder):
        return woerter
    try:
        bild = _kammraster.nur_felder(sauber, felder)
        p2 = fitz.Pixmap(fitz.csRGB, fitz.Pixmap(fitz.csGRAY, bild.shape[1], bild.shape[0], bild.tobytes(), False))
        p2.set_origin(pix.x, pix.y)
        p2.set_dpi(dpi, dpi)
        td = tessdata_mit_einstellungen(tessdata, sprache, {"tessedit_pageseg_mode": str(KAMM_PSM)}) or tessdata
        zweit = _woerter_aus_ocr_pdf(p2.pdfocr_tobytes(language=sprache, tessdata=td), dpi, p2.x, p2.y, matrix)
    except Exception as e:
        if _speicherfehler(e):
            raise
        _protokollieren(e)
        return woerter
    aus = list(woerter)
    gewaehlt = 0
    for feld in seiten_felder:
        if not any(feld["gefuellt"]):
            continue
        haupt = [i for i, w in enumerate(aus) if _im_feld(w, feld)]
        neu = sorted((w for w in zweit if _im_feld(w, feld)), key=lambda w: w[0])
        if not neu or _lesung_guete(feld, neu) <= _lesung_guete(feld, [aus[i] for i in haupt]):
            continue
        gewaehlt += 1
        aus = _woerter_ersetzen(aus, haupt, neu, feld)
    kamm["zweiter_lauf"] = gewaehlt
    return aus


def _woerter_ersetzen(woerter, alt: list, neu: list, feld) -> list:
    """Wörter mit den Indizes `alt` durch `neu` ersetzen. Ohne alte Wörter stehen die neuen hinter dem Wort derselben
    Zeile links vom Feld (Feldname: gleiche OCR-Zeile) oder hinter dem letzten Wort über dem Feld (eigene Zeile)."""
    if alt:
        pos = alt[0]
        block, zeile, nr = woerter[pos][5:8] if len(woerter[pos]) >= 8 else (0, 0, 0)
    else:
        x0, y0, x1, y1 = _kammraster.kopfkasten(feld)
        links = [i for i, w in enumerate(woerter) if y0 <= (w[1] + w[3]) / 2.0 <= y1 and w[2] <= x0 + KAMM_RAND_PT]
        if links:
            i = max(links, key=lambda i: woerter[i][2])
            pos = i + 1
            block, zeile, nr = (woerter[i][5], woerter[i][6], woerter[i][7] + 1) if len(woerter[i]) >= 8 else (0, 0, 0)
        else:
            ueber = [i for i, w in enumerate(woerter) if (w[1] + w[3]) / 2.0 < y0]
            pos = max(ueber) + 1 if ueber else 0
            block = 1 + max([w[5] for w in woerter if len(w) >= 8] or [0])
            zeile, nr = 0, 0
    eingefuegt = [tuple(w[:5]) + (block, zeile, nr + k) for k, w in enumerate(neu)]
    weg = set(alt)
    vorher = [w for i, w in enumerate(woerter[:pos]) if i not in weg]
    nachher = [w for i, w in enumerate(woerter[pos:], pos) if i not in weg]
    return vorher + eingefuegt + nachher


def _normwort(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold().strip(_RANDZEICHEN + " ")


def _ohne_textebene(woerter, seite, clip):
    """Entfernt OCR-Wörter, die GENAU ein sichtbares Wort der Textebene an derselben Stelle doppeln
    (Text über einem Hintergrundbild). Weicht die OCR-Lesung ab, bleibt sie erhalten – sie kann der
    richtig gelesene Bildinhalt sein, während die Textebene (z. B. eines Kopierers) sich verlesen hat."""
    try:
        textwoerter = [(fitz.Rect(w[:4]), _normwort(w[4])) for w in seite.get_text("words", clip=clip)]
    except Exception as e:
        _protokollieren(e)
        return woerter
    if not textwoerter:
        return woerter
    behalten = []
    for w in woerter:
        r = fitz.Rect(w[:4])
        flaeche = abs(r) or 1.0
        norm = _normwort(w[4])
        if any(t == norm and abs(r & tr) > 0.5 * flaeche for tr, t in textwoerter if r.intersects(tr)):
            continue
        behalten.append(w)
    return behalten


_SPEICHER_TEXT = re.compile(r"overly large|too large|out of memory|insufficient memory|memoryerror|cannot allocate"
                            r"|\b(?:malloc|calloc|realloc)\b[^\n]*\bfailed", re.IGNORECASE)


def _speicherfehler(fehler: BaseException) -> bool:
    """Speichermangel beim Rendern/Lesen (Befund R-06, Runde 2): MemoryError, MuPDF-Grenze ("Overly large image"),
    fehlgeschlagene Anforderung ("FzErrorSystem: malloc (117343056 bytes) failed") und MemoryError im Schreibrückruf
    des OCR-PDF ("FzErrorGeneric: Director error: <class 'MemoryError'>"). So kommen echte Engpässe unter Windows an
    (Anforderungen schlagen fehl, kein OOM-Abbruch). Ein- und Ausgabefehler (FzErrorSystem "cannot open") und
    "exception stack overflow" zählen nicht."""
    if isinstance(fehler, MemoryError) or type(fehler).__name__ in _SPEICHER_FEHLER[1:]:
        return True
    return _SPEICHER_TEXT.search(str(fehler)) is not None


def _fehlertext(fehler: BaseException) -> str:
    """Fehlertext für die Meldung OCR_FEHLER: Art und erste Zeile, ohne Traceback und ohne Dateipfade (die Nutzerin
    sah vorher "Director error … Traceback … /…/site-packages/pymupdf/__init__.py:24360:write()")."""
    zeilen = [z.strip() for z in str(fehler).splitlines() if z.strip()]
    text = zeilen[0] if zeilen else ""
    text = re.split(r"\s*Traceback\b", text)[0]
    text = re.sub(r"(?:[A-Za-z]:)?[\\/][^\s:]*[\\/][^\s:]*", "…", text).strip(" :")
    if len(text) > 160:
        text = text[:157] + "…"
    return f"{type(fehler).__name__}: {text}" if text else type(fehler).__name__


def _ocr_worker(pdf_pfad, seite_nr0, dpi, clip, sprache, tessdata, ausrichtung_pruefen=True,
                nur_bilder=False, winkel_fest=None, kamm_suchen=True):
    """Modulfunktion für den Kindprozess (muss per Import erreichbar sein – Start-Methode "spawn").

    Liest die Seite mit _ocr_lesen (Beschreibung dort). Reicht der Speicher nicht (_speicherfehler), wird einmal
    mit halber Auflösung (mindestens SPEICHER_MIN_DPI, nie höher als zuvor) wiederholt. Jede Ausnahme verlässt den
    Arbeiter als RuntimeError mit lesbarem Text: MuPDF-Ausnahmen lassen sich nicht zwischen Prozessen übertragen,
    sonst sähe die Nutzerin nur "cannot pickle 'SwigPyObject'" (Befund R-06)."""
    warnings.simplefilter("ignore")
    try:
        return _ocr_lesen(pdf_pfad, seite_nr0, dpi, clip, sprache, tessdata, ausrichtung_pruefen, nur_bilder,
                          winkel_fest, kamm_suchen=kamm_suchen)
    except Exception as e:
        if not _speicherfehler(e):
            raise RuntimeError(_fehlertext(e)) from None
    try:
        ergebnis = _ocr_lesen(pdf_pfad, seite_nr0, dpi, clip, sprache, tessdata, ausrichtung_pruefen, nur_bilder,
                              winkel_fest, verkleinern=0.5, kamm_suchen=kamm_suchen)
        ergebnis["speicher_knapp"] = True
        return ergebnis
    except Exception as e:
        if _speicherfehler(e):
            raise RuntimeError("die Seite ist zu groß für den verfügbaren Arbeitsspeicher") from None
        raise RuntimeError(_fehlertext(e)) from None


def _ocr_lesen(pdf_pfad, seite_nr0, dpi, clip, sprache, tessdata, ausrichtung_pruefen=True,
               nur_bilder=False, winkel_fest=None, verkleinern: float = 1.0, kamm_suchen: bool = True):
    """OCR einer Seite bzw. eines Ausschnitts (im Arbeiter; aufgerufen von _ocr_worker).

    Rückgabe: {"woerter": [(x0, y0, x1, y1, text, block, zeile, nr, winkel, schraeg), ...],
               "winkel": 0|90|180|270, "schraeg": Schräglage in Grad (Leserichtung), "hintergrund": bool
               (ungleichmäßiger Hintergrund herausgerechnet), "seitenaufteilung": PSM der vollen Lesung,
               "plausibel": 0..1, "wortquote": Anteil starker Wörter, "treffer", "tokens",
               "laeufe": Anzahl OCR-Durchläufe, "lesungen": [{winkel, dpi, quote, treffer, tokens, dauer}],
               "unplausibel": bool, "aufloesung": tatsächlich gelesene dpi, "kammfelder": Kammfelder der
               gewählten Lesung in Seitenkoordinaten (siehe Modulkopf)}. Koordinaten beziehen sich auf die
    Seite nach drehung_entfernen().
    Ablauf: 0° bei voller Auflösung; ist das klar plausibel, fertig (Normalfall, ein Lauf). Sonst
    Ausrichtungsproben bei PROBE_DPI (0°, 180°, ggf. 90°/270° nach _naechster_winkel) und – falls eine
    Drehung gewinnt – ein Lauf bei voller Auflösung in dieser Ausrichtung.
    Volle Lesungen laufen mit OCR_EINSTELLUNGEN (Seitenaufteilung PSM 3), Proben mit der Voreinstellung.
    Ab SCHRAEG_KORREKTUR_AB Schräglage wird für volle Lesungen gerade gerückt gerendert (Wortkästen in
    Seitenkoordinaten = Umriss des schrägen Worts); darunter findet Tesseract die schrägen Zeilen selbst.
    winkel_fest: Ausrichtung vorgeben (Kontroll-OCR der Ausgabe) statt sie zu suchen.
    Ausschnitte (clip) bekommen die Ausrichtungssuche erst ab AUSRICHTUNG_BILD_ANTEIL der Seitenfläche.
    Riesige Seiten liest render_dpi mit geringerer Auflösung (Befund R-06); verkleinern < 1 senkt sie weiter
    (Wiederholung nach Speichermangel). kamm_suchen=False: volle Lesungen ohne Kammfeld-Suche (Kontroll-OCR einer
    Seite, die im Original kein Kammfeld hatte; AB4U-08).
    """
    doc = fitz.open(pdf_pfad)
    gesperrt = False
    try:
        strukturbaum_entfernen(doc)          # eigene Kopie im Arbeiter: Zyklen im Strukturbaum ließen MuPDF hängen
        seite = doc[seite_nr0]
        if seite.rotation:
            _anmerkungen_einbrennen(doc, seite)
            seite = doc[seite_nr0]
            drehung_entfernen(seite)
        clip_rect = fitz.Rect(clip) if clip else None
        angefragt = int(dpi)
        dpi, aufloesung_grund = render_aufloesung(seite, clip_rect, angefragt)
        if verkleinern < 1.0:
            # Wiederholung nach Speichermangel: die Auflösung nur senken, nie anheben (Befund R-06, Runde 2: aus
            # 34 dpi wurden 50); lässt sie sich nicht weiter senken, ist die Seite zu groß
            kleiner = min(dpi, max(SPEICHER_MIN_DPI, int(dpi * verkleinern)))
            if kleiner >= dpi:
                raise MemoryError("Auflösung lässt sich nicht weiter senken")
            dpi, aufloesung_grund = kleiner, "speicher"
        gesperrt = _gross_sperre_holen(_flaeche_pt(seite, clip_rect) * (dpi / 72.0) ** 2)
        suchen = winkel_fest is None and ausrichtung_pruefen
        if suchen and clip_rect is not None:
            suchen = abs(clip_rect & seite.rect) >= AUSRICHTUNG_BILD_ANTEIL * abs(seite.rect)
        protokoll: list = []
        tessdata_voll = tessdata_mit_einstellungen(tessdata, sprache) or tessdata
        seitenaufteilung = {"psm": SEITENAUFTEILUNG if tessdata_voll != tessdata else 6}
        start_winkel = int(winkel_fest or 0) % 360
        analyse = _bildanalyse(seite, clip_rect, start_winkel, dpi)
        schraeg_je_lage = {start_winkel % 180: analyse["schraeg"]}

        def korrektur(winkel) -> float:
            """Schräglage, um die eine volle Lesung in Ausrichtung `winkel` gerade gerückt wird (0 = keine).
            Nur ganze Seiten: ein gedrehtes Rendering mit Ausschnitt umfasst den Umriss des gedrehten
            Ausschnitts und läse Text der Seite neben dem Bildbereich mit."""
            if clip_rect is not None:
                return 0.0
            lage = winkel % 180
            if lage not in schraeg_je_lage:      # 90°/270°: die Zeilen liefen in der ersten Analyse senkrecht
                schraeg_je_lage[lage] = _bildanalyse(seite, clip_rect, winkel, dpi)["schraeg"]
            s = float(schraeg_je_lage[lage] or 0.0)  # (180° ändert die Steigung der Zeilen nicht)
            return s if abs(s) >= SCHRAEG_KORREKTUR_AB else 0.0

        kamm_je_winkel: dict = {}           # volle Lesung je Ausrichtung -> Kammfelder (Seitenkoordinaten)

        def lesen(winkel, aufloesung, probe=False, aufteilung=False):
            t0 = time.perf_counter()
            zaehler: dict = {}
            kamm = None if probe or not kamm_suchen else {}
            if probe and aufteilung and seitenaufteilung["psm"] != 6:
                korr = 0.0                          # Probe mit Seitenaufteilung (zweite Probenstufe)
                woerter = _ocr_durchlauf(seite, aufloesung, clip_rect, winkel, sprache, tessdata_voll, False, zaehler)
            elif probe or seitenaufteilung["psm"] == 6:
                korr = 0.0 if probe else korrektur(winkel)
                woerter = _ocr_durchlauf(seite, aufloesung, clip_rect, winkel - korr, sprache, tessdata,
                                         analyse["hintergrund"] and not probe, zaehler, kamm)
            else:
                korr = korrektur(winkel)
                try:
                    woerter = _ocr_durchlauf(seite, aufloesung, clip_rect, winkel - korr, sprache, tessdata_voll,
                                             analyse["hintergrund"], zaehler, kamm)
                except Exception as e:     # abgeleitete Sprachdatei unbrauchbar: Voreinstellung
                    if _speicherfehler(e):
                        raise                # Speichermangel: halbe Auflösung (_ocr_worker), nicht dieselbe noch mal
                    _protokollieren(e)
                    seitenaufteilung["psm"] = 6
                    zaehler = {}
                    kamm = {} if kamm_suchen else None
                    woerter = _ocr_durchlauf(seite, aufloesung, clip_rect, winkel - korr, sprache, tessdata,
                                             analyse["hintergrund"], zaehler, kamm)
            if not probe:
                seitenaufteilung["entartet"] = zaehler
                seitenaufteilung["korrektur"] = korr
                kamm_je_winkel[winkel % 360] = (kamm or {}).get("felder") or []
            bewertung = _lesung_bewerten([w[4] for w in woerter])
            protokoll.append(dict(bewertung, winkel=winkel, dpi=aufloesung,
                                  dauer=round(time.perf_counter() - t0, 2)))
            return woerter, bewertung

        if not suchen:
            winkel = start_winkel
            woerter, bewertung = lesen(winkel, dpi)
            plausibel_gelesen = _plausibel(bewertung)
        else:
            woerter, bewertung = lesen(0, dpi)
            winkel = 0
            plausibel_gelesen = _plausibel(bewertung)
            viel_tinte = (analyse.get("tinte") or 0.0) >= TINTE_MIN
            if not _klar(bewertung) and (bewertung["tokens"] >= MIN_TOKENS_SUCHE or viel_tinte):
                probe_dpi = min(PROBE_DPI, dpi)
                seite_kurz = bewertung["tokens"] <= KLEINE_SEITE_SALAT
                proben: dict = {0: bewertung}
                if probe_dpi < dpi:
                    # 0° auch als Probe: Rauschen (Foto, Raster) verschwindet bei geringer Auflösung; ist die
                    # Probe für sich plausibel und besser, ist sie die Vergleichsbasis für alle Drehungen
                    probe0 = dict(lesen(0, probe_dpi, probe=True)[1], klein_erlaubt=seite_kurz)
                    if ((_plausibel(probe0) and probe0["quote"] > bewertung["quote"])
                            or bewertung["tokens"] < MIN_TOKENS_SUCHE <= probe0["tokens"]):
                        # (die Seitenaufteilung verwirft verdrehten Text und Kritzel oft fast ganz – dann ist
                        # die Probe die Vergleichsbasis, sonst würde 180° gar nicht erst geprüft)
                        proben[0] = probe0
                while True:
                    naechster = _naechster_winkel(proben)
                    if naechster is None:
                        break
                    proben[naechster] = dict(lesen(naechster, probe_dpi, probe=True)[1], klein_erlaubt=seite_kurz)
                null = (woerter, bewertung, plausibel_gelesen)        # volle 0°-Lesung
                winkel = _ausrichtung_waehlen(proben)
                plausibel_gelesen = _plausibel(proben[winkel]) or (winkel == 0 and plausibel_gelesen)

                def drehung_lesen(drehung):
                    """Volle Lesung in der gewählten Drehung – sie zählt nur, wenn sie selbst plausibel oder
                    deutlich besser als 0° ist (eine 100-dpi-Probe kann zufällig Wörter "treffen")."""
                    w_d, b_d = lesen(drehung, dpi)
                    if _plausibel(b_d) or b_d["quote"] >= null[1]["quote"] + DREHUNG_VORSPRUNG:
                        return w_d, b_d, _plausibel(b_d)
                    return None

                if winkel != 0:
                    gelesen = drehung_lesen(winkel)
                    if gelesen is None:
                        winkel = 0
                        woerter, bewertung, plausibel_gelesen = null
                    else:
                        woerter, bewertung = gelesen[0], gelesen[1]
                        plausibel_gelesen = plausibel_gelesen or gelesen[2]
                if (winkel == 0 and not plausibel_gelesen and probe_dpi < PROBE2_DPI <= dpi
                        and (bewertung["tokens"] >= MIN_TOKENS_WARNUNG or viel_tinte)):
                    # Zweite Stufe: Text ist da, aber keine Probe ergab eine plausible Lesung – kleine Schrift oder
                    # Tabelle. Proben mit Seitenaufteilung bei PROBE2_DPI, Vergleich mit der vollen 0°-Lesung
                    # (ebenfalls Seitenaufteilung); 180° zuerst, Abbruch bei klarer Lesung.
                    proben2: dict = {0: bewertung}
                    for drehung in (180, 90, 270):
                        proben2[drehung] = lesen(drehung, PROBE2_DPI, probe=True, aufteilung=True)[1]
                        if _klar(proben2[drehung]):
                            break
                    winkel2 = _ausrichtung_waehlen(proben2)
                    if winkel2 != 0:
                        gelesen = drehung_lesen(winkel2)
                        if gelesen is not None:
                            winkel = winkel2
                            woerter, bewertung = gelesen[0], gelesen[1]
                            plausibel_gelesen = _plausibel(proben2[winkel2]) or gelesen[2]
        schraeg = float(schraeg_je_lage.get(winkel % 180) or 0.0)
        korr = float(seitenaufteilung.get("korrektur") or 0.0)
        # 10-Tupel: Ausrichtung und die TATSÄCHLICH herausgedrehte Schräglage – nur dann sind die Wortkästen
        # gerade gerückt Zeilenbänder; ohne Korrektur trägt MuPDF jedem Wort das Band seiner ganzen schrägen
        # Zeile ein, und eine nachträgliche Drehung würde die Zeilen gegeneinander verschieben
        woerter = [tuple(w[:8]) + (winkel, korr) for w in woerter]
        if nur_bilder and clip_rect is not None:
            woerter = _ohne_textebene(woerter, seite, clip_rect)
        # Wortzahl aus ALLEN Lesungen: die Seitenaufteilung (PSM 3) verwirft Kritzel/Handschrift oft als
        # Nicht-Text – die Proben (PSM 6) zeigen dann, dass dort etwas steht, das nicht lesbar ist
        tokens_max = max([bewertung["tokens"]] + [lauf.get("tokens", 0) for lauf in protokoll])
        unplausibel = (winkel_fest is None and not plausibel_gelesen and tokens_max >= MIN_TOKENS_WARNUNG)
        entartet = seitenaufteilung.get("entartet") or {}
        return {"woerter": woerter, "winkel": winkel, "schraeg": schraeg, "korrektur": korr,
                "kammfelder": kamm_je_winkel.get(winkel % 360, []),
                "hintergrund": analyse["hintergrund"], "seitenaufteilung": seitenaufteilung["psm"],
                "zeilen_repariert": entartet.get("entartet_repariert", 0),
                "zeilen_unsicher": entartet.get("entartet_offen", 0),
                "plausibel": min(1.0, bewertung["quote"] / PLAUSIBEL_SKALA),
                "wortquote": round(bewertung["quote"], 4), "treffer": bewertung["treffer"],
                "tokens": bewertung["tokens"], "laeufe": len(protokoll), "lesungen": protokoll,
                "unplausibel": unplausibel, "aufloesung": dpi, "angefragt": angefragt,
                "aufloesung_grund": aufloesung_grund,
                "seitengroesse": (round(seite.rect.width), round(seite.rect.height))}
    finally:
        if gesperrt:
            _gross_sperre_freigeben()
        doc.close()


def _ping_worker():
    """Selbsttest des Pools: liefert (PID, Start-Methode, ist Kindprozess)."""
    return (os.getpid(), multiprocessing.get_start_method(allow_none=True),
            multiprocessing.parent_process() is not None)


_GROSS_SPERRE = None                  # im Arbeiter: Semaphore der großen Aufträge seines Dienstes (_arbeiter_start)


def _gross_sperre_holen(pixel: float) -> bool:
    """Große Aufträge (ab GROSS_AUFTRAG_PIXEL) laufen nacheinander: wartet auf die Sperre des Dienstes (höchstens
    GROSS_WARTEN_S, dann ohne). True, wenn sie gehalten wird (freigeben mit _gross_sperre_freigeben)."""
    if pixel < GROSS_AUFTRAG_PIXEL or _GROSS_SPERRE is None:
        return False
    try:
        return bool(_GROSS_SPERRE.acquire(timeout=GROSS_WARTEN_S))
    except Exception as e:
        _protokollieren(e)
        return False


def _gross_sperre_freigeben():
    try:
        _GROSS_SPERRE.release()
    except Exception as e:
        _protokollieren(e)


def _arbeiter_start(sperre=None):
    """Initialisierer jedes Arbeitsprozesses: Sperre der großen Aufträge übernehmen, Elternwächter starten."""
    global _GROSS_SPERRE
    _GROSS_SPERRE = sperre
    _eltern_waechter()


def _eltern_waechter():
    """Initialisierer jedes Arbeitsprozesses: beendet ihn, sobald der Elternprozess (die Oberfläche) nicht
    mehr lebt (Absturz, "Task beenden"). Sonst blieben verwaiste Tesseract-Prozesse mit je 100-180 MB
    zurück, weil die Auftragswarteschlange des Pools nie geschlossen wird (Gutachten GR-03/S-09).
    parent_process().join() wartet plattformübergreifend auf das Prozess-Handle bzw. die Pipe."""
    eltern = multiprocessing.parent_process()
    if eltern is None:
        return

    def warten():
        try:
            eltern.join()
        except Exception:
            while eltern.is_alive():
                time.sleep(1.0)
        os._exit(0)

    threading.Thread(target=warten, daemon=True, name="Eltern-Waechter").start()


POOL_VERWALTUNG_WARTEN_S = 5.0     # so lange wartet _pool_beenden auf den Verwaltungsfaden des Pools


def _pool_beenden(pool, hart=False):
    """Pool herunterfahren; hart: laufende Tesseract-Aufrufe sofort beenden (Abbruch, Zeitlimit, Ende). Danach bis zu
    POOL_VERWALTUNG_WARTEN_S auf den Verwaltungsfaden des Pools warten (Abnahme 10, A10-RB-01): läuft er beim
    Programmende noch, schreibt concurrent.futures in seinem Beenden-Hook in dessen schon geschlossene Weckleitung
    ("OSError: [Errno 9] Bad file descriptor"), threading._shutdown bricht ab und ein nicht-daemon Faden wie
    „Arbeitskopien-loeschen“ räumt nicht mehr auf. Der Faden wird VOR shutdown() gemerkt – shutdown() setzt
    _executor_manager_thread auf None, danach ist er nicht mehr erreichbar. Nicht aus dem Verwaltungsfaden selbst."""
    prozesse = list((getattr(pool, "_processes", None) or {}).values())
    verwaltung = getattr(pool, "_executor_manager_thread", None)
    try:
        pool.shutdown(wait=False, cancel_futures=True)
    except Exception:
        pass
    if hart:
        for prozess in prozesse:
            try:
                prozess.terminate()
            except Exception:
                pass
    if isinstance(verwaltung, threading.Thread) and verwaltung is not threading.current_thread():
        try:
            verwaltung.join(timeout=POOL_VERWALTUNG_WARTEN_S)
        except Exception:
            pass


# Alle lebenden Dienste: beim Programmende werden ihre Arbeiter sofort beendet. concurrent.futures wartet
# sonst in seinem eigenen Beenden-Hook auf laufende Aufträge (bis zu einer ganzen Seite, im Fehlerfall bis
# zum Zeitlimit). threading._register_atexit läuft in umgekehrter Reihenfolge – unser Hook vor dem von
# concurrent.futures (oben importiert).
_DIENSTE: "weakref.WeakSet" = weakref.WeakSet()


def _beim_beenden():
    for dienst in list(_DIENSTE):
        try:
            dienst._pool_verwerfen(hart=True)
        except Exception:
            pass


try:
    threading._register_atexit(_beim_beenden)
except Exception:   # andere Python-Implementierung: gewöhnlicher atexit-Hook
    import atexit
    atexit.register(_beim_beenden)


# ----------------------------------------------------------------------
# Datei-Fingerabdruck (Cache-Schlüssel)
# ----------------------------------------------------------------------
_KOPF_BYTES = 1 << 20
_PROBEN = 32
_PROBE_BYTES = 64 << 10


def _datei_fingerabdruck(pdf_pfad) -> tuple:
    """Inhaltsbasierter Schlüssel (Größe + BLAKE2b): bis 4 MB über die ganze Datei, sonst über Anfang, Ende
    und 32 Stichproben. Ein Pfad allein genügt nicht – dieselbe Hilfsdatei der Schwärzung wird für mehrere
    Dokumente nacheinander benutzt, und FAT/Netzlaufwerke haben grobe Zeitstempel. Das Dateiende enthält
    bei jeder neu gespeicherten PDF eine neue /ID und neue xref-Offsets."""
    p = Path(pdf_pfad)
    try:
        groesse = p.stat().st_size
        h = hashlib.blake2b(digest_size=16)
        with open(p, "rb") as f:
            if groesse <= 4 * _KOPF_BYTES:
                h.update(f.read())
            else:
                h.update(f.read(_KOPF_BYTES))
                schritt = (groesse - 2 * _KOPF_BYTES) // (_PROBEN + 1)
                for i in range(1, _PROBEN + 1):
                    f.seek(_KOPF_BYTES + i * schritt)
                    h.update(f.read(_PROBE_BYTES))
                f.seek(groesse - _KOPF_BYTES)
                h.update(f.read(_KOPF_BYTES))
        return (groesse, h.hexdigest())
    except OSError:
        return (str(p), 0)


# ----------------------------------------------------------------------
# OcrDienst
# ----------------------------------------------------------------------
class _Auftrag:
    """Ein OCR-Auftrag im Pool (für vorab() und ergebnis())."""
    __slots__ = ("funktion", "args", "zukunft", "pool", "fehlschlaege", "start")

    def __init__(self, funktion, args):
        self.funktion = funktion
        self.args = args
        self.zukunft = None
        self.pool = None
        self.fehlschlaege = 0
        self.start = None


class OcrDienst:
    """OCR außerhalb des GUI-Threads: Prozess-Pool (Start-Methode "spawn" wie unter Windows), damit
    Tesseract den GIL der Oberfläche nicht blockiert und Abstürze von Tesseract/MuPDF die Oberfläche nicht
    mitreißen.

    * Ergebnisse werden je (Datei-Fingerabdruck, Seite, dpi, Ausschnitt, Winkel) zwischengespeichert.
    * vorab(): mehrere Seiten parallel einreihen (alle Arbeiter nutzen), spätere Aufrufe warten nur noch.
    * Jeder Arbeiter beendet sich, wenn der Elternprozess stirbt (keine verwaisten Prozesse).
    * Stürzt ein Arbeiter ab, wird der Pool neu aufgebaut und der Auftrag einzeln wiederholt; stürzt er
      erneut ab, gilt nur dieser Auftrag als gescheitert (Meldung OCR_FEHLER). NIE läuft die OCR danach im
      eigenen Prozess – derselbe Absturz würde die Oberfläche beenden (Gutachten KQ-05/S-10).
    * Nur wenn sich gar kein Pool starten lässt (eingeschränkte Umgebung), läuft die OCR im eigenen
      Prozess (Hinweis in self.hinweise).
    """

    def __init__(self, prozesse: int | None = None):
        kerne = os.cpu_count() or 2
        self.prozesse = max(1, prozesse if prozesse else min(3, kerne - 1))
        self._pool = None
        self._pool_fehler = None          # Grund, falls kein Pool startbar ist (dann OCR im eigenen Prozess)
        self._pool_lief = False           # mindestens ein Auftrag ist im Pool fertig geworden
        self._seriell = False             # nach einem Absturz: Aufträge einzeln (Verursacher isolieren)
        self._seriell_sperre = threading.Lock()
        self._lock = threading.RLock()
        self._abbruch = threading.Event()
        self._cache: dict = {}
        self._vorgaben: dict = {}         # (Datei, Seite, Ausschnitt) -> vorgegebene Ausrichtung (Kontroll-OCR)
        self._ohne_kammsuche: set = set()  # (Datei, Seite): Kontroll-OCR ohne Kammfeld-Suche (Original ohne Kammfeld)
        self._laufend: dict = {}          # Schlüssel -> _Auftrag (vorab eingereiht)
        self.tessdata = _tessdata_finden()
        self.sprache, self.sprach_warnung = _ocr_sprache(self.tessdata)
        self.in_prozess = False           # True, sobald die OCR ohne Pool im eigenen Prozess läuft
        self.hinweise: list[str] = []     # einmalige Hinweise (z. B. OCR im Hauptprozess)
        self.statistik = {"auftraege": 0, "abstuerze": 0, "laeufe": 0}
        _DIENSTE.add(self)

    # -- Pool-Verwaltung ------------------------------------------------
    def _pool_holen(self):
        """Liefert den Pool (legt ihn bei Bedarf an) oder None, wenn kein Pool startbar ist."""
        with self._lock:
            if self._pool is None and self._pool_fehler is None:
                try:
                    kontext = multiprocessing.get_context("spawn")
                    # je Pool eine neue Sperre: ein abgestürzter Arbeiter kann die alte nicht mehr freigeben
                    sperre = None
                    if self.prozesse > 1:
                        try:
                            sperre = kontext.Semaphore(GROSS_GLEICHZEITIG)
                        except Exception as e:      # ohne Sperre lesen große Seiten eben gleichzeitig
                            _protokollieren(e)
                    self._pool = concurrent.futures.ProcessPoolExecutor(
                        max_workers=self.prozesse, mp_context=kontext, initializer=_arbeiter_start,
                        initargs=(sperre,))
                except Exception as e:  # z. B. eingeschränkte Umgebung ohne Prozessstart
                    self._pool = None
                    self._pool_fehler = str(e) or type(e).__name__
            return self._pool

    def _fallback_melden(self, grund):
        if not self.in_prozess:
            self.in_prozess = True
            self.hinweise.append(f"OCR läuft im Hauptprozess ({grund}) – die Oberfläche kann "
                                 f"während der Texterkennung kurz einfrieren.")

    def _pool_verwerfen(self, pool=None, hart=False):
        """Verwirft den aktuellen Pool (oder nur `pool`, falls er noch der aktuelle ist)."""
        with self._lock:
            if pool is not None and pool is not self._pool:
                alt = None
            else:
                alt, self._pool = self._pool, None
        if alt is not None:
            _pool_beenden(alt, hart=hart)
        elif pool is not None and hart:
            _pool_beenden(pool, hart=True)

    def _pool_startbar(self) -> bool:
        """Prüft nach einem Absturz vor dem ersten erfolgreichen Auftrag, ob sich überhaupt ein Arbeiter
        starten lässt. Wenn nicht: _pool_fehler setzen (dann OCR im eigenen Prozess)."""
        pool = self._pool_holen()
        if pool is None:
            return False
        try:
            pool.submit(_ping_worker).result(timeout=120)
            self._pool_lief = True
            return True
        except Exception as e:
            self._pool_verwerfen(pool, hart=True)
            if self._abbruch.is_set():
                raise OcrAbgebrochen() from e
            with self._lock:
                self._pool_fehler = f"Arbeitsprozess startet nicht: {type(e).__name__} {e}".strip()
            return False

    def _einreichen(self, auftrag: _Auftrag) -> bool:
        """Reicht den Auftrag im Pool ein (ohne zu warten). False, wenn kein Pool verfügbar ist."""
        pool = self._pool_holen()
        if pool is None:
            return False
        auftrag.zukunft = pool.submit(auftrag.funktion, *auftrag.args)
        auftrag.pool = pool
        auftrag.start = None
        self.statistik["auftraege"] += 1
        return True

    def _warten(self, auftrag: _Auftrag):
        """Wartet auf das Ergebnis des Auftrags (reicht ihn bei Bedarf ein). Beachtet Abbruch und
        Zeitlimit; nach einem Absturz des Arbeiters wird der Pool neu aufgebaut und der Auftrag einzeln
        wiederholt (höchstens MAX_FEHLVERSUCHE Abstürze je Auftrag, dann RuntimeError)."""
        while True:
            if self._abbruch.is_set():
                raise OcrAbgebrochen()
            if self.in_prozess:
                return auftrag.funktion(*auftrag.args)
            seriell = self._seriell
            sperre = self._seriell_sperre if seriell else None
            if sperre is not None:
                sperre.acquire()
            try:
                if auftrag.zukunft is None:
                    try:
                        if not self._einreichen(auftrag):
                            self._fallback_melden("Prozess-Pool konnte nicht gestartet werden: "
                                                  + (self._pool_fehler or "unbekannt"))
                            return auftrag.funktion(*auftrag.args)
                    except Exception as e:   # Pool gerade im Abbau (abbrechen) oder kaputt
                        self._pool_verwerfen(auftrag.pool, hart=True)
                        if self._abbruch.is_set():
                            raise OcrAbgebrochen() from e
                        auftrag.zukunft = None
                        auftrag.fehlschlaege += 1
                        if auftrag.fehlschlaege >= MAX_FEHLVERSUCHE:
                            raise RuntimeError(f"OCR-Prozess nicht verfügbar ({e})") from e
                        continue
                if auftrag.start is None:
                    auftrag.start = time.monotonic()
                while True:
                    try:
                        ergebnis = auftrag.zukunft.result(timeout=0.25)
                        self._pool_lief = True
                        return ergebnis
                    except concurrent.futures.TimeoutError:
                        if self._abbruch.is_set():
                            auftrag.zukunft.cancel()
                            self._pool_verwerfen(hart=True)
                            raise OcrAbgebrochen()
                        if time.monotonic() - auftrag.start > OCR_ZEITLIMIT_S:
                            self._pool_verwerfen(auftrag.pool, hart=True)
                            raise RuntimeError(f"Zeitlimit von {OCR_ZEITLIMIT_S} s überschritten")
                    except concurrent.futures.CancelledError:
                        if self._abbruch.is_set():
                            raise OcrAbgebrochen()
                        auftrag.zukunft = None       # durch einen Pool-Neustart verdrängt: neu einreichen
                        break
                    except concurrent.futures.process.BrokenProcessPool as e:
                        self.statistik["abstuerze"] += 1
                        self._seriell = True
                        self._pool_verwerfen(auftrag.pool, hart=True)
                        if self._abbruch.is_set():
                            raise OcrAbgebrochen() from e
                        auftrag.zukunft = None
                        auftrag.fehlschlaege += 1
                        if not self._pool_lief and not self._pool_startbar():
                            self._fallback_melden("Prozess-Pool konnte nicht gestartet werden: "
                                                  + (self._pool_fehler or "unbekannt"))
                            return auftrag.funktion(*auftrag.args)
                        if auftrag.fehlschlaege >= MAX_FEHLVERSUCHE:
                            raise RuntimeError("OCR-Prozess wiederholt abgestürzt – Seite wird übersprungen") \
                                from e
                        break                        # Pool neu aufbauen, Auftrag einzeln wiederholen
            finally:
                if sperre is not None:
                    sperre.release()

    def _ausfuehren(self, funktion, *args):
        """Führt `funktion(*args)` im Pool aus und wartet auf das Ergebnis (siehe _warten)."""
        return self._warten(_Auftrag(funktion, args))

    def selbsttest(self):
        """Prüft den Pool: liefert (PID des Arbeiters, Start-Methode, ist Kindprozess) oder None."""
        try:
            return self._ausfuehren(_ping_worker)
        except Exception:
            return None

    # -- Schnittstelle ---------------------------------------------------
    @staticmethod
    def _datei_schluessel(pdf_pfad):
        return _datei_fingerabdruck(pdf_pfad)

    @staticmethod
    def _clip_tupel(clip):
        return tuple(round(float(v), 1) for v in fitz.Rect(clip)) if clip is not None else None

    def _schluessel(self, pdf_pfad, seite_nr0, dpi, clip, winkel):
        datei, ausschnitt = self._datei_schluessel(pdf_pfad), self._clip_tupel(clip)
        w = None if winkel is None else int(winkel) % 360
        if w is None and self._vorgaben:
            w = self._vorgaben.get((datei, int(seite_nr0), ausschnitt))
        return (datei, int(seite_nr0), int(dpi), ausschnitt, w)

    def winkel_vorgeben(self, pdf_pfad, seite_nr0: int, clip, winkel) -> None:
        """Kontroll-OCR einer Ausgabe (Befund M-51): Anfragen OHNE Ausrichtung für diese Datei, Seite und diesen
        Ausschnitt lesen mit `winkel` – keine zweite Ausrichtungssuche, und Selbstkontrolle und Restrisiko-Prüfung
        teilen sich das Ergebnis im Zwischenspeicher."""
        schluessel = (self._datei_schluessel(pdf_pfad), int(seite_nr0), self._clip_tupel(clip))
        with self._lock:
            self._vorgaben[schluessel] = int(winkel or 0) % 360

    def kammsuche_vorgeben(self, pdf_pfad, seite_nr0: int, suchen: bool) -> None:
        """Kontroll-OCR einer Ausgabe (Abnahme 4 AB4U-08): hatte die Seite im Original kein Kammfeld, liest die
        Kontroll-OCR sie ohne Kammfeld-Suche – Schwärzungen schaffen keine Kammfelder, und die Lage der Felder des
        Originals kennt die Prüfung schon (restrisiko: kammfelder). Vor vorab()/ergebnis() für diese Seite setzen."""
        schluessel = (self._datei_schluessel(pdf_pfad), int(seite_nr0))
        with self._lock:
            if suchen:
                self._ohne_kammsuche.discard(schluessel)
            else:
                self._ohne_kammsuche.add(schluessel)

    def _auftrag_fuer(self, pdf_pfad, seite_nr0, dpi, clip_tupel, winkel) -> _Auftrag:
        # _ocr_worker wird erst hier nachgeschlagen (Tests ersetzen ihn im Modul)
        args = (str(pdf_pfad), int(seite_nr0), int(dpi), clip_tupel, self.sprache, self.tessdata, True,
                clip_tupel is not None, winkel)
        if self._ohne_kammsuche and (self._datei_schluessel(pdf_pfad), int(seite_nr0)) in self._ohne_kammsuche:
            args += (False,)                         # kamm_suchen (AB4U-08)
        return _Auftrag(_ocr_worker, args)

    def vorab(self, pdf_pfad, seiten, dpi: int = OCR_DPI, winkel=None) -> int:
        """Reiht OCR-Aufträge parallel im Pool ein (wartet nicht); spätere woerter()/ergebnis()/text()
        für dieselben Seiten warten nur noch auf das Ergebnis (Gutachten PERF-05).

        seiten: Seitenindizes (0-basiert) oder Paare (seite, clip) für Bildbereiche.
        winkel: None (Ausrichtung suchen), eine feste Ausrichtung oder {seite: winkel} (Kontroll-OCR).
        Rückgabe: Anzahl neu eingereihter Aufträge (0, wenn kein Pool läuft, nach einem Absturz oder
        Abbruch – dann liest ergebnis() wie gewohnt einzeln)."""
        if self.sprache is None or self._abbruch.is_set() or self.in_prozess or self._seriell:
            return 0
        neu = 0
        for eintrag in seiten:
            nr, clip = (eintrag if isinstance(eintrag, (tuple, list)) else (eintrag, None))
            w = winkel.get(nr) if isinstance(winkel, dict) else winkel
            schluessel = self._schluessel(pdf_pfad, nr, dpi, clip, w)
            with self._lock:
                if schluessel in self._cache or schluessel in self._laufend:
                    continue
                auftrag = self._auftrag_fuer(pdf_pfad, nr, dpi, schluessel[3], schluessel[4])
                try:
                    if not self._einreichen(auftrag):
                        return neu
                except Exception:
                    return neu
                self._laufend[schluessel] = auftrag
            neu += 1
        return neu

    def ergebnis(self, pdf_pfad, seite_nr0: int, dpi: int = OCR_DPI, clip=None, winkel=None) -> dict:
        """Vollständiges OCR-Ergebnis einer Seite:
        {"woerter": 8-Tupel in Lesefolge, "winkel": erkannte/vorgegebene Ausrichtung, "plausibel": 0..1,
         "wortquote", "laeufe", "unplausibel": bool, "warnung": Text oder None, "meldungen": [...]}.
        clip: nur dieser Bereich (Bilder auf Textseiten; Ausrichtungssuche erst ab 20 % der Seite).
        winkel: Ausrichtung vorgeben (Kontroll-OCR der Ausgabe, Gutachten S-08) statt sie zu suchen."""
        schluessel = self._schluessel(pdf_pfad, seite_nr0, dpi, clip, winkel)
        with self._lock:
            if schluessel in self._cache:
                return self._cache[schluessel]
        if self.sprache is None:
            return {"woerter": [], "winkel": 0, "plausibel": 0.0, "wortquote": 0.0, "laeufe": 0,
                    "unplausibel": False, "warnung": self.sprach_warnung,
                    "meldungen": [_meldung("warnung", "OCR_FEHLER", self.sprach_warnung, seite_nr0)]}
        with self._lock:
            auftrag = self._laufend.get(schluessel)
            if auftrag is None:
                auftrag = self._auftrag_fuer(pdf_pfad, seite_nr0, dpi, schluessel[3], schluessel[4])
                self._laufend[schluessel] = auftrag
        try:
            roh = self._warten(auftrag)
        except OcrAbgebrochen:
            return {"woerter": [], "winkel": 0, "plausibel": 0.0, "wortquote": 0.0, "laeufe": 0,
                    "unplausibel": False, "warnung": "Abgebrochen",
                    "meldungen": [_meldung("hinweis", "ABGEBROCHEN", "Abgebrochen", seite_nr0)]}
        except Exception as e:
            text = (f"Seite {seite_nr0 + 1}: OCR fehlgeschlagen ({e}) – Seite nicht lesbar, bitte selbst prüfen "
                    f"und nicht ungeprüft weitergeben.")
            ergebnis = {"woerter": [], "winkel": 0, "plausibel": 0.0, "wortquote": 0.0, "laeufe": 0,
                        "unplausibel": False, "warnung": text, "fehler": True,
                        "meldungen": [_meldung("warnung", "OCR_FEHLER", text, seite_nr0)]}
            with self._lock:
                self._cache[schluessel] = ergebnis    # dieselbe Seite nicht erneut abstürzen lassen
            return ergebnis
        finally:
            with self._lock:
                if self._laufend.get(schluessel) is auftrag:
                    del self._laufend[schluessel]
        ergebnis = self._ergebnis_aufbereiten(roh, seite_nr0, clip, schluessel[4])
        with self._lock:
            self._cache[schluessel] = ergebnis
        return ergebnis

    def _ergebnis_aufbereiten(self, roh, seite_nr0, clip, winkel) -> dict:
        warnungen, meldungen = [], []
        if self.sprach_warnung:
            warnungen.append(self.sprach_warnung)
            meldungen.append(_meldung("warnung", "OCR_FEHLER", self.sprach_warnung, seite_nr0))
        gedreht = int(roh.get("winkel") or 0)
        if gedreht and winkel is None:
            ort = "Bildbereich auf Seite" if clip is not None else "Seite"
            text = f"{ort} {seite_nr0 + 1}: Scan lag um {gedreht}° gedreht – OCR mit korrigierter Ausrichtung."
            warnungen.append(text)
            meldungen.append(_meldung("hinweis", "OCR_GELESEN", text, seite_nr0))
        if "unplausibel" in roh:
            unplausibel = bool(roh["unplausibel"])
        else:   # Ergebnis im alten Format (ohne Flag)
            unplausibel = (roh.get("plausibel", 1.0) < PLAUSIBEL_WARNUNG and len(roh.get("woerter", [])) >= 5
                           and winkel is None)
        if unplausibel and winkel is None:
            if clip is None:
                text = (f"Seite {seite_nr0 + 1}: OCR-Text ist unplausibel (Seite verdreht, Handschrift oder "
                        f"unleserlich?) – dort kann NICHTS zuverlässig erkannt werden. Unbedingt manuell "
                        f"prüfen!")
                warnungen.append(text)
                meldungen.append(_meldung("warnung", "OCR_UNPLAUSIBEL", text, seite_nr0))
            else:
                text = (f"Seite {seite_nr0 + 1}: Text in einem Bildbereich ist unplausibel (Foto, Handschrift "
                        f"oder verdreht?) – Bildbereich bitte ansehen.")
                meldungen.append(_meldung("hinweis", "OCR_UNPLAUSIBEL", text, seite_nr0))
        self.statistik["laeufe"] += int(roh.get("laeufe", 1) or 1)
        aufloesung, angefragt = roh.get("aufloesung"), roh.get("angefragt")
        if winkel is None and aufloesung and angefragt and aufloesung < angefragt:
            ort = "Bildbereich auf Seite" if clip is not None else "Seite"
            breite, hoehe = roh.get("seitengroesse") or (0, 0)
            groesse = f" ({breite * 2.54 / 72:.0f} x {hoehe * 2.54 / 72:.0f} cm)" if breite and hoehe else ""
            grund = roh.get("aufloesung_grund")
            if roh.get("speicher_knapp"):
                text = (f"{ort} {seite_nr0 + 1}{groesse}: Arbeitsspeicher knapp – mit nur {aufloesung} dpi gelesen, "
                        f"die Texterkennung kann dort mehr übersehen. Bitte prüfen!")
                warnungen.append(text)
                meldungen.append(_meldung("warnung", "OCR_FEHLER", text, seite_nr0))
            elif grund == "bild":
                # die Seite ist ein Bild: feiner als seine eigenen Pixel lässt es sich nicht lesen
                text = (f"{ort} {seite_nr0 + 1} ist sehr groß{groesse}, z. B. ein Handyfoto – mit der Auflösung des "
                        f"Bilds gelesen ({aufloesung} dpi).")
                meldungen.append(_meldung("hinweis", "OCR_GELESEN", text, seite_nr0))
            elif aufloesung < GROSS_WARN_DPI:
                text = (f"{ort} {seite_nr0 + 1} ist sehr groß{groesse} – der Arbeitsspeicher reicht nur für "
                        f"{aufloesung} dpi, kleine Schrift kann die Texterkennung dort übersehen. Bitte prüfen!")
                warnungen.append(text)
                meldungen.append(_meldung("warnung", "OCR_FEHLER", text, seite_nr0))
            else:
                text = (f"{ort} {seite_nr0 + 1} ist sehr groß{groesse} – für die Texterkennung mit {aufloesung} statt "
                        f"{angefragt} dpi gelesen, damit der Arbeitsspeicher reicht.")
                meldungen.append(_meldung("hinweis", "OCR_GELESEN", text, seite_nr0))
        if roh.get("zeilen_unsicher"):
            ort = "Bildbereich auf Seite" if clip is not None else "Seite"
            text = (f"{ort} {seite_nr0 + 1}: Lage von {roh['zeilen_unsicher']} OCR-Zeile(n) unsicher – dort wird "
                    f"großzügig geschwärzt, bitte prüfen.")
            warnungen.append(text)
            meldungen.append(_meldung("warnung", "OCR_UNPLAUSIBEL", text, seite_nr0))
        if roh.get("seitenaufteilung") == 6 and SEITENAUFTEILUNG != 6:
            hinweis = ("OCR-Einstellung für die Seitenaufteilung konnte nicht gesetzt werden – Scans werden mit "
                       "der Grundeinstellung gelesen (mehrspaltige Seiten und Tabellen schlechter).")
            if hinweis not in self.hinweise:
                self.hinweise.append(hinweis)
        return {"woerter": roh.get("woerter", []), "winkel": gedreht, "schraeg": float(roh.get("schraeg") or 0.0),
                "korrektur": float(roh.get("korrektur") or 0.0), "kammfelder": list(roh.get("kammfelder") or []),
                "hintergrund": bool(roh.get("hintergrund")), "seitenaufteilung": roh.get("seitenaufteilung"),
                "plausibel": roh.get("plausibel", 0.0),
                "wortquote": roh.get("wortquote", 0.0), "laeufe": roh.get("laeufe", 1),
                "lesungen": roh.get("lesungen", {}), "unplausibel": bool(unplausibel and winkel is None),
                "warnung": " ".join(warnungen) if warnungen else None, "meldungen": meldungen}

    def woerter(self, pdf_pfad, seite_nr0: int, dpi: int = OCR_DPI, clip=None, winkel=None):
        """Wörter der OCR-Ebene einer Seite (nach remove_rotation; mit clip nur dieser Bereich).

        Rückgabe: (Liste von (x0, y0, x1, y1, text) in Lesefolge, Warnung oder None). Bei kopfstehenden
        oder seitlichen Scans wird die Ausrichtung erkannt und korrigiert (winkel=None); mit winkel wird
        diese Ausrichtung ohne Suche verwendet (Kontroll-OCR der Ausgabe).
        """
        ergebnis = self.ergebnis(pdf_pfad, seite_nr0, dpi, clip, winkel)
        return [tuple(w[:5]) for w in ergebnis["woerter"]], ergebnis["warnung"]

    def winkel(self, pdf_pfad, seite_nr0: int, dpi: int = OCR_DPI, clip=None) -> int:
        """Erkannte Ausrichtung (0/90/180/270) der Seite – OCR läuft, falls noch nicht geschehen."""
        return self.ergebnis(pdf_pfad, seite_nr0, dpi, clip)["winkel"]

    def winkel_falls_bekannt(self, pdf_pfad, seite_nr0: int, dpi: int = OCR_DPI, clip=None):
        """Ausrichtung aus dem Zwischenspeicher (startet KEINE OCR) oder None (Gutachten S-08)."""
        with self._lock:
            eintrag = self._cache.get(self._schluessel(pdf_pfad, seite_nr0, dpi, clip, None))
        if eintrag is None or eintrag.get("fehler"):
            return None
        return eintrag["winkel"]

    def schraeglage_falls_bekannt(self, pdf_pfad, seite_nr0: int, dpi: int = OCR_DPI, clip=None):
        """(geschätzte Schräglage in Grad, tatsächlich herausgedrehte Korrektur) aus dem Zwischenspeicher – startet
        KEINE OCR; None, wenn die Seite noch nicht gelesen wurde."""
        with self._lock:
            eintrag = self._cache.get(self._schluessel(pdf_pfad, seite_nr0, dpi, clip, None))
        if eintrag is None or eintrag.get("fehler"):
            return None
        return float(eintrag.get("schraeg") or 0.0), float(eintrag.get("korrektur") or 0.0)

    def kammfelder_falls_bekannt(self, pdf_pfad, seite_nr0: int, dpi: int = OCR_DPI, clip=None):
        """Kammfelder der Lesung (kammraster.py, Seitenkoordinaten) aus dem Zwischenspeicher – startet KEINE OCR;
        None, wenn die Seite noch nicht gelesen wurde."""
        with self._lock:
            eintrag = self._cache.get(self._schluessel(pdf_pfad, seite_nr0, dpi, clip, None))
        if eintrag is None or eintrag.get("fehler"):
            return None
        return list(eintrag.get("kammfelder") or [])

    def text(self, pdf_pfad, seite_nr0: int, dpi: int = OCR_DPI, winkel=None, clip=None) -> str:
        """OCR-Text einer Seite (Kontroll-OCR), zeilenweise in Lesefolge. winkel: Ausrichtung des Originals
        übernehmen – die Ausgabe enthält zu wenige Wörter, um sie neu zu bestimmen (Gutachten S-08)."""
        ergebnis = self.ergebnis(pdf_pfad, seite_nr0, dpi, clip, winkel)
        return woerter_zu_text(ergebnis["woerter"], winkel=ergebnis["winkel"])

    def abbrechen(self):
        """Stoppt laufende und wartende OCR-Aufträge (Kindprozesse werden beendet)."""
        self._abbruch.set()
        self._pool_verwerfen(hart=True)
        with self._lock:
            self._laufend.clear()

    def zuruecksetzen(self):
        """Hebt einen Abbruch wieder auf (für einen neuen Lauf mit demselben Dienst); der Einzelmodus nach
        einem Absturz endet, ein nicht startbarer Pool wird erneut versucht (außer die OCR läuft schon
        dauerhaft im eigenen Prozess)."""
        self._abbruch.clear()
        with self._lock:
            self._pool_fehler = None
            self._seriell = False
            self._laufend.clear()

    def schliessen(self):
        """Beendet den Pool und leert den Zwischenspeicher."""
        self._pool_verwerfen(hart=True)
        with self._lock:
            self._cache.clear()
            self._vorgaben.clear()
            self._ohne_kammsuche.clear()
            self._laufend.clear()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.schliessen()
        return False


# ----------------------------------------------------------------------
# Zeilenbildung (Gutachten EQ-01) – von Seitenmodell, Analyse, Schwärzung und Kontrolle benutzt
# ----------------------------------------------------------------------
ZEILE_GLEICHE_HOEHE = 0.25    # Zeilenwechsel der OCR, aber gleiche Höhe (Mitte < 0,25 x Wortkasten): Tabellen-
                              # spalte derselben Zeile ("Vers.-Nr.:" | "4455/667788") – zusammenfassen
ZEILE_TOLERANZ = 0.40         # ohne OCR-Struktur: Mitte weicht um mehr als 0,4 x Zeilenabstand ab -> neue Zeile
ZEILE_UEBERLAPP_PT = 1.0      # so weit darf ein Wort links vom Ende des vorigen beginnen (kein Wagenrücklauf)


def _lesebox(w, winkel: int, schraeg: float = 0.0):
    """Wortkasten in Lesekoordinaten (Leserichtung = +x, Zeilen untereinander = +y); mit `schraeg` (Grad,
    Vorzeichen wie schraeglage_schaetzen) zusätzlich gerade gerückt: Mittelpunkt um -schraeg gedreht, Breite
    und Höhe aus dem achsenparallelen Kasten des schrägen Worts zurückgerechnet."""
    x0, y0, x1, y1 = (float(v) for v in w[:4])
    if winkel == 180:
        box = (-x1, -y1, -x0, -y0)
    elif winkel == 90:        # Seite * Matrix(90): (x, y) -> (-y, x)
        box = (-y1, x0, -y0, x1)
    elif winkel == 270:       # Seite * Matrix(270): (x, y) -> (y, -x)
        box = (y0, -x1, y1, -x0)
    else:
        box = (x0, y0, x1, y1)
    if not schraeg:
        return box
    c, s = math.cos(math.radians(schraeg)), math.sin(math.radians(schraeg))
    mx, my = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    gx, gy = mx * c + my * s, -mx * s + my * c        # wie Matrix.prerotate(-schraeg)
    b, h = box[2] - box[0], box[3] - box[1]
    d = c * c - s * s
    b2, h2 = (b * c - h * abs(s)) / d, (h * c - b * abs(s)) / d
    if b2 <= 0.2 * b or h2 <= 0.2 * h:              # sehr flache/schmale Kästen: Größe beibehalten
        b2, h2 = b, h
    return (gx - b2 / 2, gy - h2 / 2, gx + b2 / 2, gy + h2 / 2)


def _wort_ausrichtung(woerter):
    """(winkel, schraeg) aus 10-Tupeln (ergebnis()["woerter"]), sonst (None, 0.0)."""
    for w in woerter:
        if len(w) >= 10:
            try:
                return int(w[8]) % 360, float(w[9] or 0.0)
            except (TypeError, ValueError):
                break
    return None, 0.0


def lesekasten(w, winkel: int = 0, schraeg: float = 0.0):
    """Öffentlich: Wortkasten eines OCR-Worts in gerade gerückten Lesekoordinaten (für Zeilenbildung und
    Spaltenlücken im Seitenmodell). Rückgabe (x0, y0, x1, y1)."""
    return _lesebox(w, int(winkel or 0) % 360, float(schraeg or 0.0))


def ausrichtung_der_woerter(woerter) -> tuple:
    """(winkel, schraeg) einer Wortliste: aus den 10-Tupeln von ergebnis(), sonst Leserichtung aus der
    Lesefolge geschätzt und Schräglage 0 – dieselbe Annahme, die woerter_zu_zeilen trifft."""
    woerter = [w for w in (woerter or []) if len(w) >= 5 and str(w[4]).strip()]
    if not woerter:
        return 0, 0.0
    winkel, schraeg = _wort_ausrichtung(woerter)
    if winkel is None:
        winkel = _leserichtung_schaetzen(woerter)
    return int(winkel) % 360, float(schraeg or 0.0)


def _leserichtung_schaetzen(woerter) -> int:
    """Ausrichtung aus der Lesefolge der OCR schätzen (aufeinanderfolgende Wörter derselben Zeile laufen
    in Leserichtung): 0, 90, 180 oder 270. Ohne Anhaltspunkte 0."""
    stimmen = {0: 0, 90: 0, 180: 0, 270: 0}
    hat_struktur = len(woerter[0]) >= 8
    for a, b in zip(woerter, woerter[1:]):
        if hat_struktur and (a[5], a[6]) != (b[5], b[6]):
            continue
        dx = (b[0] + b[2]) / 2 - (a[0] + a[2]) / 2
        dy = (b[1] + b[3]) / 2 - (a[1] + a[3]) / 2
        if abs(dx) < 0.5 and abs(dy) < 0.5:
            continue
        if abs(dx) >= abs(dy):
            stimmen[0 if dx > 0 else 180] += 1
        else:
            stimmen[90 if dy < 0 else 270] += 1
    beste = max(stimmen, key=stimmen.get)
    return beste if stimmen[beste] > 0 else 0


def woerter_zu_zeilen(woerter, winkel=None, schraeg=None) -> list:
    """Gruppiert OCR-Wörter zu Zeilen in Lesereihenfolge (Gutachten EQ-01).

    woerter: 5-, 8- oder 10-Tupel in Seitenkoordinaten, in der Reihenfolge, in der die OCR sie liefert
    (OcrDienst.woerter()/ergebnis(), ocr_cache der Analyse). winkel: erkannte Ausrichtung des Scans
    (OcrDienst.ergebnis()["winkel"]); None = aus den 10-Tupeln bzw. aus der Lesefolge schätzen.
    schraeg: Schräglage in Grad (None = aus den 10-Tupeln, sonst 0): die Zeilen werden in gerade gerückten
    Koordinaten gebildet – auch lange Tabellenzeilen eines schrägen Scans bleiben EINE Zeile.
    Regeln (in Lesekoordinaten, also auch für gedrehte Scans):
      * Grundlage ist die Lesefolge der OCR, nicht die y-Lage: OCR-Wortkästen sind oft höher als der
        Zeilenabstand, eine Sortierung nach y verzahnt sonst Nachbarzeilen (IBAN, Telefon zerrissen).
      * Neue Zeile beim Wagenrücklauf (das Wort beginnt links vom Ende des vorigen) oder wenn es nicht auf
        gleicher Höhe liegt; bei 8-Tupeln zusätzlich beim Zeilen-/Blockwechsel der OCR – außer das Wort
        setzt die Zeile auf gleicher Höhe nach rechts fort (Tabellenspalte: "Vers.-Nr.:" "4455/667788").
      * Schräg gescannte Zeilen bleiben zusammen, weil nur benachbarte Wörter verglichen werden.
      * Kommen 5-Tupel erkennbar NICHT in Lesefolge (eine Zeile liegt über der vorigen in derselben
        Spalte), wird geometrisch gruppiert: Toleranz aus dem Zeilenabstand, echte Zeilenmitte.
    Rückgabe: Liste von Zeilen, jede eine Liste der ursprünglichen Wort-Tupel in Leserichtung.
    """
    woerter = [w for w in (woerter or []) if len(w) >= 5 and str(w[4]).strip()]
    if not woerter:
        return []
    eigen_winkel, eigen_schraeg = _wort_ausrichtung(woerter)
    if winkel is None:
        winkel = eigen_winkel
    if schraeg is None:
        schraeg = eigen_schraeg
    schraeg = float(schraeg or 0.0)
    winkel_vorgegeben = winkel is not None
    if winkel is None:
        winkel = _leserichtung_schaetzen(woerter)
    winkel = int(winkel) % 360
    zeilen = _zeilen_aus_lesefolge(woerter, winkel, schraeg)
    if zeilen is None:                   # keine Lesefolge: geometrisch, Ausrichtung vorgegeben oder aufrecht
        w = winkel if winkel_vorgegeben else 0
        boxen = [_lesebox(x, w, schraeg) for x in woerter]
        hoehen = sorted(max(b[3] - b[1], 0.5) for b in boxen)
        return _zeilen_geometrisch(woerter, boxen, hoehen[len(hoehen) // 2])
    zeilen = _rauschen_entfernen(zeilen, winkel, schraeg)
    return _zeilen_zusammenfuehren(zeilen, winkel, schraeg)


def _rauschen_entfernen(zeilen: list, winkel: int, schraeg: float) -> list:
    """Frei stehende Staubzeichen (siehe _rauschen) aus den Zeilen nehmen; leere Zeilen entfallen."""
    aus = []
    for zeile in zeilen:
        if not any(_rauschen(str(w[4])) for w in zeile):
            aus.append(zeile)
            continue
        boxen = [_lesebox(w, winkel, schraeg) for w in zeile]
        hoehen = sorted(max(b[3] - b[1], 0.5) for b in boxen)
        h = hoehen[len(hoehen) // 2]
        neu = []
        for i, w in enumerate(zeile):
            if _rauschen(str(w[4])):
                links = boxen[i][0] - boxen[i - 1][2] if i else None
                rechts = boxen[i + 1][0] - boxen[i][2] if i + 1 < len(zeile) else None
                frei = [x for x in (links, rechts) if x is not None]
                if all(x > RAUSCH_ABSTAND * h for x in frei):
                    continue
            neu.append(w)
        if neu:
            aus.append(neu)
    return aus


ZUSAMMEN_LUECKE = 12.0        # Zeilen derselben Höhe bis 12 x Worthöhe Abstand gehören zu einer Zeile …


def _ist_etikett(zeile) -> bool:
    """… wenn die linke ein Etikett ist: endet auf ":" (auch als eigenes Wort "Name :")."""
    return str(zeile[-1][4]).rstrip().endswith(":")


def _zeilen_zusammenfuehren(zeilen: list, winkel: int, schraeg: float) -> list:
    """Die Seitenaufteilung (PSM 3) liest Formulare spaltenweise: alle Etiketten eines Abschnitts, dann alle
    Werte ("Anschrift:" | "Dr.-Martin-Luther-Ring 74 b …"). Textseiten halten Etikett und Wert auf einer Zeile
    (Spaltentrenner dazwischen) – eine Etikett-Zeile (endet auf ":") wird deshalb mit der Zeile derselben Höhe
    rechts daneben vereinigt, wenn die Lücke höchstens ZUSAMMEN_LUECKE Worthöhen beträgt. Andere Spalten
    (Fußzeilen-Blöcke, Briefkopf, Fließtext) bleiben getrennt wie auf Textseiten: dort laufen Namen über das
    Zeilenende in die nächste Zeile DERSELBEN Spalte ("Vorstand: Horst / Biedermann"). Reihenfolge: die
    vereinigte Zeile steht an der frühesten Stelle ihrer Teile."""
    if len(zeilen) < 2:
        return zeilen
    infos = []
    for zeile in zeilen:
        boxen = [_lesebox(w, winkel, schraeg) for w in zeile]
        hoehen = sorted(max(b[3] - b[1], 0.5) for b in boxen)
        infos.append({"x0": min(b[0] for b in boxen), "x1": max(b[2] for b in boxen),
                      "m": sum((b[1] + b[3]) / 2 for b in boxen) / len(boxen),
                      "h": hoehen[len(hoehen) // 2], "n": len(zeile), "etikett": _ist_etikett(zeile)})
    # 1) je Zeile der nächste passende rechte Nachbar
    rechts: dict = {}
    for i, a in enumerate(infos):
        beste = None
        for j, b in enumerate(infos):
            if j == i:
                continue
            luecke = b["x0"] - a["x1"]
            h = max(a["h"], b["h"])
            if luecke < -1.0 or luecke > ZUSAMMEN_LUECKE * h:
                continue
            if not (0.6 <= a["h"] / b["h"] <= 1.67) or abs(a["m"] - b["m"]) > 0.35 * min(a["h"], b["h"]):
                continue
            if not a["etikett"]:
                continue
            if beste is None or luecke < beste[0]:
                beste = (luecke, j)
        if beste is not None:
            rechts[i] = beste
    # 2) jede Zeile ist höchstens EINES linken Nachbar (der nächste gewinnt)
    links: dict = {}
    for i, (luecke, j) in rechts.items():
        if j not in links or luecke < links[j][0]:
            links[j] = (luecke, i)
    folge = {i: j for j, (_, i) in links.items()}
    # 3) Ketten von links nach rechts; jede Kette steht an der frühesten Stelle ihrer Teile (Lesefolge)
    ketten = []
    for start in range(len(zeilen)):
        if start in links:
            continue
        kette, i, gesehen = [start], start, {start}
        while i in folge and folge[i] not in gesehen:
            i = folge[i]
            gesehen.add(i)
            kette.append(i)
        ketten.append(kette)
    erfasst = {i for k in ketten for i in k}
    ketten += [[i] for i in range(len(zeilen)) if i not in erfasst]     # Ringe (sollten nicht vorkommen)
    ketten.sort(key=min)
    return [[w for i in kette for w in zeilen[i]] for kette in ketten]


def _zeilen_aus_lesefolge(woerter, winkel, schraeg=0.0):
    """Zeilen aus der Lesefolge der OCR (siehe woerter_zu_zeilen); None, wenn 5-Tupel erkennbar nicht in
    Lesefolge kamen."""
    boxen = [_lesebox(w, winkel, schraeg) for w in woerter]
    hat_struktur = all(len(w) >= 8 for w in woerter)
    hoehen = sorted(max(b[3] - b[1], 0.5) for b in boxen)
    median_hoehe = hoehen[len(hoehen) // 2]

    # Zeilenabstand aus eindeutigen Zeilenwechseln (Wagenrücklauf) schätzen
    abstaende = []
    for i in range(1, len(boxen)):
        a, b = boxen[i - 1], boxen[i]
        if b[0] < a[2] - ZEILE_UEBERLAPP_PT:
            d = (b[1] + b[3]) / 2 - (a[1] + a[3]) / 2
            if d > 0.5:
                abstaende.append(d)
    abstaende.sort()
    zeilenabstand = abstaende[len(abstaende) // 2] if abstaende else None

    def gleiche_hoehe(a, b, streng) -> bool:
        ha, hb = a[3] - a[1], b[3] - b[1]
        d = abs((a[1] + a[3]) / 2 - (b[1] + b[3]) / 2)
        if streng:
            return d <= ZEILE_GLEICHE_HOEHE * max(min(ha, hb), 0.5)
        grenze = 0.5 * max(min(ha, hb), 0.5)
        if zeilenabstand:
            grenze = min(grenze, ZEILE_TOLERANZ * zeilenabstand)
        return d <= max(grenze, 1.0)

    zeilen, aktuell, letzte = [], [], None
    for i, (w, b) in enumerate(zip(woerter, boxen)):
        if letzte is None:
            aktuell = [i]
            letzte = (i, b)
            continue
        vorher = woerter[letzte[0]]
        a = letzte[1]
        rechts = b[0] >= a[2] - ZEILE_UEBERLAPP_PT or b[0] >= (a[0] + a[2]) / 2
        if hat_struktur and (w[5], w[6]) != (vorher[5], vorher[6]):
            weiter = rechts and gleiche_hoehe(a, b, streng=True)
        else:
            weiter = rechts and gleiche_hoehe(a, b, streng=False)
        if weiter:
            aktuell.append(i)
        else:
            zeilen.append(aktuell)
            aktuell = [i]
        letzte = (i, b)
    if aktuell:
        zeilen.append(aktuell)
    if not hat_struktur and _unordnung(zeilen, boxen, median_hoehe):
        return None
    return [[woerter[i] for i in zeile] for zeile in zeilen]


def _unordnung(zeilen, boxen, median_hoehe) -> bool:
    """True, wenn die Wörter offenbar NICHT in Lesefolge kamen: eine Zeile liegt über der vorigen in
    derselben Spalte (waagerechte Überlappung). Spaltenwechsel (nach oben UND daneben) sind erlaubt."""
    def umriss(zeile):
        return (min(boxen[i][0] for i in zeile), min(boxen[i][1] for i in zeile),
                max(boxen[i][2] for i in zeile), max(boxen[i][3] for i in zeile))
    vorige = None
    for zeile in zeilen:
        u = umriss(zeile)
        if vorige is not None:
            ueberlappt = min(u[2], vorige[2]) - max(u[0], vorige[0]) > 0
            hoeher = (u[1] + u[3]) / 2 < (vorige[1] + vorige[3]) / 2 - 0.5 * median_hoehe
            if ueberlappt and hoeher:
                return True
        vorige = u
    return False


def _zeilen_geometrisch(woerter, boxen, median_hoehe) -> list:
    """Rückfall für Wörter ohne Lesefolge: nach der Höhe sortieren und zu Zeilen fassen. Die Toleranz richtet
    sich nach dem Zeilenabstand der Seite (Median der Abstände verschiedener Wortmitten), nicht nach der
    Worthöhe, und die Zeilenmitte ist ein echter Mittelwert (kein Wandern) – Gutachten EQ-01."""
    mitten = sorted({round((b[1] + b[3]) / 2, 1) for b in boxen})
    abstaende = sorted(y - x for x, y in zip(mitten, mitten[1:]) if y - x > 1.5)
    toleranz = 0.5 * median_hoehe
    if abstaende:
        toleranz = min(toleranz, 0.45 * abstaende[len(abstaende) // 2])
    toleranz = max(toleranz, 1.5)
    reihenfolge = sorted(range(len(woerter)), key=lambda i: ((boxen[i][1] + boxen[i][3]) / 2, boxen[i][0]))
    zeilen, aktuell, summe = [], [], 0.0
    for i in reihenfolge:
        m = (boxen[i][1] + boxen[i][3]) / 2
        if aktuell and abs(m - summe / len(aktuell)) > toleranz:
            zeilen.append(aktuell)
            aktuell, summe = [], 0.0
        aktuell.append(i)
        summe += m
    if aktuell:
        zeilen.append(aktuell)
    return [[woerter[i] for i in sorted(zeile, key=lambda i: boxen[i][0])] for zeile in zeilen]


def woerter_zu_text(woerter, winkel=None) -> str:
    """Setzt Wörter (5- oder 8-Tupel) zu Text zusammen: Zeilen (woerter_zu_zeilen) durch Umbruch,
    Wörter durch Leerzeichen."""
    return "\n".join(" ".join(str(w[4]) for w in zeile) for zeile in woerter_zu_zeilen(woerter, winkel))


# ----------------------------------------------------------------------
# Kompatibilität (alte Aufrufer): OCR-Textpage im eigenen Prozess
# ----------------------------------------------------------------------
def ocr_textpage(seite, melde=None):
    """Erzeugt per OCR eine durchsuchbare Textebene für eine Scan-Seite (im eigenen Prozess).
    Rückgabe: (textpage oder None, Warnung oder None). Dreht /Rotate-Seiten vorher gerade."""
    tessdata = _tessdata_finden()
    sprache, warnung = _ocr_sprache(tessdata)
    if sprache is None:
        return None, warnung
    try:
        if seite.rotation:
            drehung_entfernen(seite)
        tp = seite.get_textpage_ocr(language=sprache, dpi=300, full=True, tessdata=tessdata)
        return tp, warnung
    except Exception as e:
        return None, f"OCR fehlgeschlagen: {e}"
