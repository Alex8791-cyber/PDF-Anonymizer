"""Analyse: Text und PDFs nach personenbezogenen Daten durchsuchen (Vertrag Phase 2, Abschnitte 2–4).

Ablauf:
  1. Seitenmodell bauen (seitenmodell.dokument_vorbereiten + dokument_aufbauen; Scans per OCR) –
     dasselbe Modell benutzen Schwärzung und Selbstkontrolle.
  2. Alle passenden Detektoren laufen lassen (detektoren.alle_treffer) -> Treffer mit Offsets. Dazu laufen
     die Hinweis-Kategorien der Schutzstufe (muster.hinweis_kategorien: Gesundheitsdaten in „hoch“ und
     „ausgewogen“, sofern nicht selbst angehakt) – ihre Funde werden nur angeboten (alle Stellen abgewählt).
  3. NIE-Liste: Ganzphrasen-Vorkommen sind Schutzhüllen – Treffer darin entfallen (auch Bruchstücke wie
     eine "Telefonnummer" mitten in der freigegebenen eigenen IBAN). Einträge mit Ziffern (IBAN, Nummern)
     gelten auch mit anderem Leerraum ("DE89 3704 …" gibt "DE893704…" frei und umgekehrt). Namens-Treffer, die
     ganz aus Diagnosen/Medikamenten der Wissensbasis bestehen („Distale Radiusfraktur“), entfallen.
  4. Weitergabe: jeder Treffertext an ALLEN Ganzwort-Stellen des Dokuments (Vergleichsmodus je Kategorie;
     bei Namen alle Schreibweisen), dazu Namensbestandteile (Vor-, Nach-, Doppelnamensteile).
  5. Überlappende Stellen zusammenführen: die umfassende Stelle gewinnt (Bruchstücke gehen in ihr auf);
     bei gleicher Spanne entscheidet die Kategorie-Priorität (IMMER-Begriff > Kennungen > Namen >
     Adresse > Rest); teilweise Überlappung -> Vereinigung, Kategorie nach Priorität. Stellen der
     Gesundheitskategorien (angeboten oder angehakt) und der übrigen Hinweis-Kategorien werden getrennt
     zusammengeführt: sie schlucken nie eine andere Stelle (ein Name in „Diabetes bei Herrn Meier“ behält seine
     eigene, angehakte Stelle – auch in „maximal“, wo die Nutzerin die Diagnose abwählen kann, damit sie lesbar
     bleibt) und entfallen, wo eine andere Stelle sie ganz überdeckt.
  6. Funde bilden (Format v2: id, stellen, quellen, sicherheit, hinweis; alte Schlüssel bleiben) mit festen
     Pseudonymen je Person. Hinweise: Gesundheitsdaten (abgewählt angeboten; „möglicherweise“, wenn nur
     allgemeine Fachbegriffe ohne Personenbezug erkannt sind – Quelle "….vermutet"), Prüfziffer ungültig
     (Quelle "….lesefehler", muster.quellen_hinweis), nur als Namensbestandteil erkannt.
  Runde 2: Auf OCR-Seiten zählen auch leicht verlesene Vorkommen eines bestätigten Werts (gleiche Wortzahl und
  Ziffern, Abstand <= Länge/7: 'Birkanallea 40' für 'Birkenallee 40'). Ein Name in einer Stelle einer anderen
  Kategorie („Meier“ in „Meier Bau GmbH“) behält eine eigene Stelle. Ein Titel ohne Namen (Formularfeld „Titel“:
  „Dipl.-Ing.“) wird nur an seiner Stelle geschwärzt ([TITEL]) und ist keine Person – nie aber ein Wort, das die
  Wissensbasis als Vor- oder Nachnamen kennt („Graf“, „Ritter“, „Kaplan“, „Pastor“: das bleibt eine Person).
  Firmenanschriften, die die Strukturregeln stehen lassen, werden abgewählt angeboten („vermutlich
  Firmenanschrift“) – außer im Absender einer Person (eigener Briefkopf von Selbständigen, Fußzeile eines
  Privatbriefs: ein angehakter Name, den die Wortlisten als Vor- oder Nachnamen kennen, vorn in der Zeile oder bis zu
  drei Zeilen darüber, ohne Firmenzeile dazwischen, und das erste Segment endet mit ihm – _absender_einer_person,
  _person_vorn) oder wenn ein anderes Dokument des Laufs dieselbe Anschrift als Kundenanschrift angehakt hat.
  Vor dem Seitenmodell: keine PDF (Bild/Webseite mit Endung .pdf) -> klare Meldung statt Absturz (R-01); jedes Objekt
  einmal geladen, damit MuPDF eine nötige Reparatur JETZT ausführt und nicht erst nach Änderungen -> DATEI_REPARIERT
  (R-11); beschädigte Bilder (abgebrochenes JPEG) -> BILD_BESCHAEDIGT (R-07); Nebenkanäle mit denselben Detektoren
  geprüft (auch Skripte, Link-Ziele, Seitenbeschriftungen, XMP an Seiten und Bildern; Werte in Dateinamen-
  Schreibweise als Wörter, in einem eigenen Durchgang; Programmfelder und Gerätenamen im Titel nur auf
  Personennamen) -> „nebenkanaele“, NEBENKANAL_FUND (R-04; ein Hinweis, wenn auf den Seiten ohnehin geschwärzt
  wird). Nach dem Seitenmodell: „kaum lesbar“ (weniger als 25 OCR-Wörter) bleibt nur eine Warnung, wenn die Lesung
  schlecht ist oder die Tinte nicht zu den Wörtern passt (scan_kaum_lesbar, dieselbe Regel wie der _PRUEFEN-Grund
  der Schwärzung); sonst Hinweis WENIG_TEXT.
  Status (Runde 3, EINE Regel für Analyse und Schwärzung): WARNUNGS_CODES, FEHLER_CODES und HINWEIS_CODES führen
  jeden Meldungscode mit einer Zeile Begründung; ist_leckrelevant(meldung) entscheidet – jede Meldung der Art
  „fehler“ und jede leckrelevante oder unbekannte Warnung macht die Ausgabe _PRUEFEN (oder verhindert sie), ein
  Hinweis nie. Die leckrelevanten Meldungen der Analyse stehen am Modell (dok.leckrelevant, R-07), alle Meldungen
  der Analyse in dok.meldungen_analyse.
  Ohne jeden Text: KEIN_TEXT (leckrelevant) – auch für einen hellen Scan; nur eine Datei, auf deren Seiten gar nichts
  gezeichnet ist, meldet stattdessen den Hinweis LEERE_SEITEN (nur_leere_seiten). Ob eine Scan-Seite, auf der die OCR
  nichts gelesen hat, wirklich leer ist, misst seite_nachweislich_leer (sieht auch hell gedruckten Text).

Öffentlich: analysiere_pdf, analysiere_text, weitergabe_anwenden, LaufWissen, hinweis_kategorien,
gesundheit_nur_vermutet, ANZEIGE_BEGRIFF, PLATZHALTER_BEGRIFF, HINWEIS_GESUNDHEIT, HINWEIS_GESUNDHEIT_VERMUTET,
HINWEIS_RELIGION, MELDUNG_RELIGION, keine_pdf_meldung, datei_repariert, reparatur_erzwingen, bild_schaeden,
scan_kaum_lesbar, tintenanteil,
seite_nachweislich_leer, nur_leere_seiten, KAUM_LESBAR_WOERTER, nebenkanaele_pruefen, NEBENKANAELE_LEER,
HINWEIS_FIRMENANSCHRIFT, HINWEIS_ABSENDER, ANZEIGE_TITEL.
"""

from __future__ import annotations

import re
import threading
from bisect import bisect_left, bisect_right
from pathlib import Path
from typing import NamedTuple

try:
    import pymupdf as fitz
except ImportError:  # ältere PyMuPDF-Versionen kennen nur den Namen "fitz"
    import fitz

from . import detektoren
from .detektoren import kammfelder as _kammfelder
from . import muster as _muster
from . import ki as _ki
from . import nebenkanaele as _nebenkanaele
from . import ocr as _ocr
from . import personenkontext
from .detektoren import Kontext
from .muster import KATEGORIE_PRIORITAET, KATEGORIEN
from .namen import (ANREDEN, GEBURTSNAME_QUELLE, NAMEN_STOPPLISTE, PARTIKEL, TITEL, finde_personen,  # noqa: F401
                    geburtsname_teilen, lade_ner, ner_fehler)
from .seitenmodell import (Abgebrochen, dokument_aufbauen, dokument_aus_text, dokument_vorbereiten,
                           fund_schluessel, ganzwort_stellen, ganzwort_stellen_viele, hat_xfa, modus_fuer,
                           woerter_zu_zeilen)

ANZEIGE_BEGRIFF = "Begriff (IMMER-Liste)"
PLATZHALTER_BEGRIFF = "[BEGRIFF]"
ANZEIGE_NAME = "Name"
ANZEIGE_BESTANDTEIL = "Name (Bestandteil)"
_KONTEXT_RAND = 25

_KATEGORIE_INFO = {k: (anzeige, platzhalter) for k, anzeige, platzhalter, _, _ in KATEGORIEN}


# ----------------------------------------------------------------------
# Hilfen
# ----------------------------------------------------------------------
def _normalisiert(text: str) -> str:
    """Leerraum zusammenziehen (für Anzeige, Hinweise und Vergleiche)."""
    return re.sub(r"\s+", " ", text).strip()


def _such_muster(fundtext: str) -> re.Pattern:
    """Regex, der den Fundtext als ganzes Wort/Wortfolge mit beliebigem Leerraum zwischen den Wörtern
    findet (Groß-/Kleinschreibung egal). Nur noch Hilfsfunktion für Tests/Werkzeuge – Analyse und
    Schwärzung benutzen seitenmodell.ganzwort_stellen."""
    teile = [re.escape(t) for t in fundtext.split()]
    if not teile:
        return re.compile(r"(?!x)x")
    muster = r"\s+".join(teile)
    if re.match(r"[\wäöüß]", fundtext):
        muster = r"(?<![\wäöüß])" + muster
    if re.search(r"[\wäöüß]$", fundtext.strip()):
        muster = muster + r"(?![\wäöüß])"
    return re.compile(muster, re.IGNORECASE)


def _spannen(text: str, fundtext: str) -> list:
    return [(m.start(), m.end()) for m in _such_muster(fundtext).finditer(text)]


def _kontext_text(text: str, s: int, e: int) -> str:
    """Ca. 25 Zeichen vor und nach einer Stelle, Zeilenumbrüche -> Leerzeichen, Fund in »…«."""
    davor = _normalisiert(text[max(0, s - _KONTEXT_RAND):s])
    danach = _normalisiert(text[e:e + _KONTEXT_RAND])
    mitte = _normalisiert(text[s:e])
    kontext = (f"{'…' if s > _KONTEXT_RAND else ''}{davor} »{mitte}« {danach}"
               f"{'…' if e + _KONTEXT_RAND < len(text) else ''}")
    return _normalisiert(kontext)


def _anzeige(kategorie: str) -> str:
    if kategorie == "begriff":
        return ANZEIGE_BEGRIFF
    if kategorie == "namen":
        return ANZEIGE_NAME
    return _KATEGORIE_INFO.get(kategorie, (kategorie, None))[0] or kategorie


def _platzhalter(kategorie: str) -> str:
    if kategorie == "begriff":
        return PLATZHALTER_BEGRIFF
    p = _KATEGORIE_INFO.get(kategorie, (None, None))[1]
    return p or f"[{kategorie.upper()}]"


def _prioritaeten() -> dict:
    """Rang je Kategorie für Stellen gleicher Spanne (kleiner = gewinnt): IMMER-Begriff (ausdrücklicher
    Wunsch) > Kennungen (Reihenfolge aus muster.KATEGORIE_PRIORITAET) > Namen > Adresse > Rest."""
    adresse, rest = ["strasse", "plzort"], ["geburt", "datum"]
    kennungen = [k for k in KATEGORIE_PRIORITAET if k not in adresse + rest]
    reihenfolge = ["begriff"] + kennungen + ["namen"] + adresse + rest
    return {k: i for i, k in enumerate(reihenfolge)}


_PRIORITAET = _prioritaeten()


def _rang(kategorie: str) -> int:
    return _PRIORITAET.get(kategorie, len(_PRIORITAET))


_QUELLE_KI = "ki.zweitpruefung"        # Quelle der KI-Zweitprüfung (detektoren/ki_zweitpruefung.QUELLE)
_QUELLE_KI_ANGEBOT = "ki.zweitpruefung.angebot"   # ganzer Satz, ganze Seite, Hauptwort als Name: angeboten (V-T8-03)


def _wissen_modul():
    try:
        from . import wissen  # Agent "regeln" (Listen der Wissensbasis)
        return wissen
    except Exception:
        return None


def _melde(meldungen, liste, art, code, text, seite=None):
    if liste is not None and text not in liste:
        liste.append(text)
    if meldungen is not None:
        meldungen.append({"art": art, "code": code, "text": text, "seite": seite})


def _zum_hinweis(meldungen, warnungen, hinweise, code):
    """Warnungen mit diesem Code zu Hinweisen machen (Text wandert von den Warnungen zu den Hinweisen)."""
    for m in meldungen or ():
        if m.get("code") != code or m.get("art") != "warnung":
            continue
        m["art"] = "hinweis"
        if warnungen is not None and m["text"] in warnungen:
            warnungen.remove(m["text"])
        if hinweise is not None and m["text"] not in hinweise:
            hinweise.append(m["text"])


# ----------------------------------------------------------------------
# Hinweis-Kategorien der Schutzstufe (Gesundheitsdaten in „hoch“/„ausgewogen“) und Fund-Hinweise
# ----------------------------------------------------------------------
HINWEIS_GESUNDHEIT = "Gesundheitsdaten (Art. 9 DSGVO) – angeboten, nicht angehakt"
HINWEIS_GESUNDHEIT_VERMUTET = ("möglicherweise Gesundheitsdaten (Art. 9 DSGVO): nur ein Fachbegriff, ohne Etikett "
                               "„Diagnose:“, ICD-Code oder Bezug zu einer Person – angeboten, nicht angehakt")
# dasselbe in einem Dokument, das eine Person nennt (Abnahme 10, A10-P01): nie „ohne Bezug zu einer Person“
HINWEIS_GESUNDHEIT_VERMUTET_PERSON = ("möglicherweise Gesundheitsdaten (Art. 9 DSGVO): Fachbegriff aus einer allgemeinen "
                                      "Tarif-, Leistungs- oder Fragenbeschreibung, ohne Etikett „Diagnose:“ und ohne "
                                      "ICD-Code – das Dokument nennt aber eine Person: bitte prüfen, ob es eine Angabe "
                                      "über sie ist – angeboten, nicht angehakt")
HINWEIS_RELIGION = "Religion/Konfession (Art. 9 DSGVO) – angeboten, nicht angehakt"
MELDUNG_RELIGION = ("Das Dokument enthält Angaben zur Religion bzw. Konfession (z. B. ein Kirchensteuermerkmal). Sie "
                    "sind nach Art. 9 DSGVO besonders geschützt. Sie stehen in der Fundliste, sind aber nicht angehakt "
                    "und bleiben deshalb lesbar. Zum Schwärzen bitte anhaken – oder die Schutzstufe „Maximal“ wählen.")
HINWEIS_ANGEBOTEN = "angeboten, nicht angehakt"
HINWEIS_KI_ANGEBOT = ("KI-Fund nur angeboten: die Gestalt passt nicht zur genannten Art (ganzer Satz, ganze Seite, "
                      "Hauptwort statt Name oder Alltagswort, das auch ein Name sein kann) – bitte ansehen und bei "
                      "Bedarf anhaken")
HINWEIS_BESTANDTEIL = "nur als Namensbestandteil erkannt"
HINWEIS_WEITERGABE = "aus einem anderen Dokument dieses Laufs übernommen"
_GESUNDHEIT_ANZEIGE = {"diagnose": "Diagnosen", "medikament": "Medikamente"}
_VERMUTET = ".vermutet"                 # Quellen-Endung der Detektoren: nur vermutet (wissen.gesundheit.vermutet)
_OHNE_KONTEXT = ".ohne_kontext"         # Fachbegriff ohne jeden Zusammenhang (wissen.gesundheit.ohne_kontext)
_VERMUTET_ENDUNGEN = (_VERMUTET, _OHNE_KONTEXT)
_GESUNDHEIT_ARTEN = "gesundheit_arten"  # Art je Stelle am Dokument (detektoren/wissen_kontext.ARTEN_ATTRIBUT)
_GESUNDHEIT_PERSON = "gesundheit_person"  # nennt der Text eine Person? (detektoren/wissen_kontext.PERSON_ATTRIBUT)
# Stellen, die nur mangels Person „allgemein“ sind (detektoren/wissen_kontext.KONTEXT_ATTRIBUT; G1)
_GESUNDHEIT_KONTEXT = "gesundheit_allgemein_kontext"
_KLASSE_KONTEXT = "allgemein_kontext"     # Klasse solcher Stellen: mit Personenbezug wie „vermutet“, sonst „allgemein“
_NEUTRALE_QUELLEN = {"weitergabe", "weitergabe.aehnlich"}   # Weitergabe im Dokument: erbt die Art der übrigen Quellen
# Angehakte Funde dieser Kategorien zeigen eine Person im Dokument: dann sind auch allgemeine Fachbegriffe
# („Physiotherapie“ in einer Leistungsabrechnung) vermutlich Angaben über sie – die Meldung ist sicher. Anschrift,
# Telefon, IBAN, Nummern zählen nicht (auch Versicherer und Tarifblätter tragen sie).
_PERSONEN_KATEGORIEN = {"namen", "geburt", "svnr", "kvnr", "steuerid", "ausweis", "kindergeld"}


def hinweis_kategorien(profil, aktive) -> set:
    """Kategorien, die in dieser Schutzstufe erkannt, aber nur abgewählt angeboten werden (muster.hinweis_kategorien:
    Gesundheitsdaten in „hoch“/„ausgewogen“, ohne die selbst angehakten). Leer, wenn muster sie nicht kennt."""
    funktion = getattr(_muster, "hinweis_kategorien", None)
    if funktion is None:
        return set()
    try:
        return set(funktion(profil, set(aktive or ())))
    except Exception:  # unbekanntes Profilformat: nichts nur anbieten (alles Erkannte bleibt wie angehakt)
        return set()


def _gesundheit_kategorien() -> set:
    return set(getattr(_muster, "GESUNDHEIT", _GESUNDHEIT_ANZEIGE))


def _ist_gesundheit(kategorie: str) -> bool:
    return kategorie in _gesundheit_kategorien()


def _ist_religion(kategorie: str) -> bool:
    return kategorie in getattr(_muster, "RELIGION", ("religion",))


# Klassen einer Gesundheitsstelle nach den Quellen der Detektoren (detektoren/wissen_kontext.py): sicher (Etikett,
# ICD-Code, Dosierung, Personenbezug) > vermutet (allgemeine Kontextwörter) > ohne (kein Kontext: nur mit
# Personenbezug im Dokument gemeldet) > allgemein (Tarif- und Leistungsbeschreibung, Bedingungen, Fragetext mit
# „nein“, Briefkopf: in „Hoch“ angeboten statt geschwärzt). „neutral“: nur Weitergabe im Dokument (erbt die übrigen).
_GESUNDHEIT_KLASSEN_RANG = {"allgemein": 0, _KLASSE_KONTEXT: 0.5, "ohne": 1, "vermutet": 2, "sicher": 3}


def _gesundheit_klasse(quellen, arten=None, kategorie="", s=0, e=0, kontext=frozenset()) -> str:
    """Klasse einer Stelle aus ihren eigenen Quellen; eine vermutete Stelle, die nur aus Stellen der Art „allgemein“
    des Detektors besteht (arten: {(kategorie, start, ende): art} am Dokument), ist „allgemein“ – _KLASSE_KONTEXT, wenn
    eine davon nur mangels Person allgemein ist (kontext: Schlüssel aus wissen_kontext.KONTEXT_ATTRIBUT; G1)."""
    eigene = set(quellen or ()) - _NEUTRALE_QUELLEN
    if not eigene:
        return "neutral"
    if not all(q.endswith(_VERMUTET_ENDUNGEN) for q in eigene):
        return "sicher"
    if any(q.endswith(_VERMUTET) for q in eigene):
        teile = [(k, a0, e0) for (k, a0, e0), a in (arten or {}).items() if k == kategorie and a0 < e and s < e0]
        if teile and all(arten[t] == "allgemein" for t in teile):
            return _KLASSE_KONTEXT if kontext and any(t in kontext for t in teile) else "allgemein"
        return "vermutet"
    return "ohne"


def _fund_klasse(klassen) -> str:
    """Klasse eines Gesundheitsfunds: die stärkste seiner Stellen (im Zweifel geschwärzt); nur Weitergabe: sicher."""
    klassen = set(klassen or ()) - {"neutral"}
    return max(klassen, key=_GESUNDHEIT_KLASSEN_RANG.get) if klassen else "sicher"


def _angebots_hinweis(kategorie: str, vermutet: bool = False) -> str:
    """Hinweis eines nur angebotenen Funds (alle Stellen abgewählt)."""
    if _ist_gesundheit(kategorie):
        return HINWEIS_GESUNDHEIT_VERMUTET if vermutet else HINWEIS_GESUNDHEIT
    if _ist_religion(kategorie):
        return HINWEIS_RELIGION
    return f"{_anzeige(kategorie)} – {HINWEIS_ANGEBOTEN}"


def gesundheit_nur_vermutet(fund: dict) -> bool:
    """Für die Oberfläche: ist ein Fund eine nur vermutete, angebotene Gesundheitsangabe (allgemeiner Fachbegriff
    ohne Etikett, ICD-Code, Dosierung oder Personenbezug – z. B. „Physiotherapie“ in einer Tarifübersicht)?"""
    teile = str(fund.get("hinweis") or "").split("; ")
    return HINWEIS_GESUNDHEIT_VERMUTET in teile or HINWEIS_GESUNDHEIT_VERMUTET_PERSON in teile


def _gesundheit_meldungstext(kategorien, beispiel: str | None = None, person: bool = False) -> str:
    """Meldung GESUNDHEITSDATEN. `beispiel`: Text eines nur vermuteten Funds, wenn ALLE angebotenen Gesundheitsfunde
    nur vermutet sind – dann vorsichtiger („möglicherweise“). person: das Dokument nennt eine Person – dann nie „ohne
    erkennbaren Bezug zu einer Person“ (Abnahme 10, A10-P01)."""
    arten = [_GESUNDHEIT_ANZEIGE.get(k, _anzeige(k)) for k in sorted(kategorien, key=_rang)]
    welche = f" ({', '.join(dict.fromkeys(arten))})" if arten else ""
    if beispiel is None:
        return (f"Das Dokument enthält Gesundheitsdaten{welche}. Gesundheitsdaten sind nach Art. 9 DSGVO besonders "
                f"geschützt. Sie stehen in der Fundliste, sind aber nicht angehakt und bleiben deshalb lesbar. Zum "
                f"Schwärzen bitte anhaken – oder die Schutzstufe „Maximal“ wählen.")
    kurz = _normalisiert(beispiel)
    kurz = kurz if len(kurz) <= 40 else kurz[:39] + "…"
    if person:
        return (f"Das Dokument enthält möglicherweise Gesundheitsdaten{welche}: erkannt wurden Fachbegriffe wie "
                f"„{kurz}“ aus allgemeinen Tarif-, Leistungs- oder Fragentexten – ohne Etikett wie „Diagnose:“ und ohne "
                f"ICD-Code. Das Dokument nennt aber eine Person: bitte prüfen, ob es Angaben über sie sind. "
                f"Gesundheitsdaten sind nach Art. 9 DSGVO besonders geschützt. Sie stehen in der Fundliste, sind aber "
                f"nicht angehakt und bleiben lesbar. Sind es Angaben über eine Person, bitte anhaken – oder die "
                f"Schutzstufe „Maximal“ wählen.")
    return (f"Das Dokument enthält möglicherweise Gesundheitsdaten{welche}: erkannt wurden nur Fachbegriffe wie "
            f"„{kurz}“ – ohne Etikett wie „Diagnose:“, ohne ICD-Code und ohne erkennbaren Bezug zu einer Person "
            f"(in Tarif- und Leistungsübersichten sind das meist nur Leistungen). Gesundheitsdaten sind nach Art. 9 "
            f"DSGVO besonders geschützt. Sie stehen in der Fundliste, sind aber nicht angehakt und bleiben lesbar. "
            f"Sind es Angaben über eine Person, bitte anhaken – oder die Schutzstufe „Maximal“ wählen.")


_ANREDE_DAVOR_RE = re.compile(r"(?<![\wäöüß])(?:Herrn?|Frau|Hr\.|Fr\.|Dr\.|Prof\.)[ \t]+$")
_WORT_RE = re.compile(r"[^\W\d_][\w'’\-]*")


# Name aus der Aufzählung hinter einer Personenrolle (= detektoren/struktur.QUELLE_AUFZAEHLUNG; Vorab-Nachbesserung
# N11, V-D: „Zeugen: Krebs, Fieber“ – dort ist auch ein Gesundheitswort ein Name)
QUELLE_AUFZAEHLUNG = "struktur.etikett_wert.aufzaehlung"


def _gesundheitsbegriff_als_name(wissen, text: str, t) -> bool:
    """Ein Namens-Treffer, der ganz aus Diagnosen/Medikamenten der Wissensbasis besteht („Distale Radiusfraktur“ als
    Tabellenzelle), ist ein Fehltreffer – sonst schwärzte er einen Teil einer abgewählten, also lesbar gewollten
    Diagnose als [PERSON …]. Ausnahmen: Kundenliste, bekannter Vor-/Nachname („Krebs“), Anrede davor und ein Glied der
    Aufzählung hinter einer Personenrolle („Zeugen: Krebs, Fieber“, QUELLE_AUFZAEHLUNG)."""
    if t.kategorie != "namen" or t.quelle in ("kundenliste", QUELLE_AUFZAEHLUNG) or wissen is None:
        return False
    wort = text[t.start:t.ende]
    try:
        if not any(wissen.index(liste).deckt_ab(wort) for liste in ("diagnosen", "medikamente")):
            return False
        if any(wissen.ist_vorname(w) or wissen.ist_nachname(w) for w in _WORT_RE.findall(wort)):
            return False
    except Exception:  # ältere Wissensbasis ohne diese Funktionen: Treffer behalten
        return False
    return not _ANREDE_DAVOR_RE.search(text[max(0, t.start - 20):t.start])


def _hinweise_verbinden(*hinweise) -> str | None:
    """Mehrere Fund-Hinweise zu einem Text ("; "), ohne Wiederholungen; None, wenn keiner da ist."""
    teile: list = []
    for h in hinweise:
        for t in str(h or "").split("; "):
            t = t.strip()
            if t and t not in teile:
                teile.append(t)
    return "; ".join(teile) or None


def _quellen_hinweise(quellen) -> list:
    """Hinweise zu den Quellen eines Funds ("muster.iban.lesefehler" -> "Prüfziffer ungültig (Lesefehler?)")."""
    funktion = getattr(_muster, "quellen_hinweis", None)
    if funktion is None:
        return []
    return [h for h in (funktion(q) for q in sorted(quellen or ())) if h]


def _geerbte_hinweise(fund: dict) -> list:
    """Hinweise eines Funds, die mit seinem Text in ein anderes Dokument wandern („Prüfziffer ungültig …“)."""
    texte = set(getattr(_muster, "QUELLEN_HINWEISE", {}).values())
    return [h for h in str(fund.get("hinweis") or "").split("; ") if h in texte]


def _alle_abgewaehlt(fund: dict) -> bool:
    stellen = fund.get("stellen") or []
    return bool(stellen) and not any(st.get("an", True) for st in stellen)


def _nur_ki_angebot(fund: dict) -> bool:
    """Ein Fund, den nur die KI-Zweitprüfung angeboten hat (Quelle ki.zweitpruefung.angebot, sonst höchstens die
    Weitergabe im Dokument) und der ganz abgewählt ist – keine Entscheidung der Nutzerin (V-T8-03/V-T8-04)."""
    quellen = set(fund.get("quellen") or ())
    return (_QUELLE_KI_ANGEBOT in quellen and quellen - _NEUTRALE_QUELLEN == {_QUELLE_KI_ANGEBOT}
            and _alle_abgewaehlt(fund))


# ein Kartennummer-Etikett direkt vor einer kurzen Nummer ("Karten-Nr.: 1234", "Kartennummer 1234"): die (gekürzte)
# Kartennummer, keine Kartenprüfnummer – sie wird wie jede Kennung weitergegeben ("Karte 1234 gesperrt")
_KARTENNUMMER_DAVOR_RE = re.compile(r"(?i)(?<![\wäöüß])(?:kredit|debit|giro|ec|bank)?-?karten?-?(?:nr\.?|nummer|no\.?)"
                                    r"[ \t]*[:.#]?[ \t]*$")


def _kartenpruefnummer(kategorie: str, text: str, davor: str | None = None) -> bool:
    """Kurze Kartenprüfnummer (CVC/CVV, Kategorie kreditkarte, höchstens vier Zeichen)? Sie gilt nur hinter ihrem
    Etikett: dieselben drei oder vier Ziffern anderswo sind Beträge, Seitenzahlen, Flächen oder Tarife ("250 EUR",
    "Seite 2 von 250") – sie wird weder im Dokument noch in andere Dokumente weitergegeben. davor: Text vor der
    Fundstelle – steht dort ein Kartennummer-Etikett ("Karten-Nr.: 1234"), ist es keine Kartenprüfnummer."""
    if kategorie != "kreditkarte" or sum(c.isalnum() for c in text or "") > 4:
        return False
    return davor is None or not _KARTENNUMMER_DAVOR_RE.search(davor)


_HAUSNUMMER_KURZ_RE = re.compile(r"\d{1,3}[ ]?[A-Za-z]?")


def _nur_am_etikett(kategorie: str, text: str) -> bool:
    """Kurzer Wert, der nur hinter seinem Etikett gilt und weder im Dokument noch in andere Dokumente weitergegeben
    wird (wie die Kartenprüfnummer): eine PIN oder ein kurzer Code der Zugangsdaten (bis sechs Zeichen: "4711" ist
    anderswo ein Betrag oder eine Seitenzahl), ein Kirchensteuermerkmal ("rk", "ev": anderswo ein Kürzel), eine
    Hausnummer allein ("8", "13a" im Feld „Hausnummer“: anderswo Seitenzahl, Menge oder Halle 8; Abnahme 4 AB4U-12)
    und jeder Wert aus höchstens zwei Zeichen außer einem Namen ("DE" hinter „Staatsangehörigkeit“, "x": anderswo ein
    Länderkürzel oder ein Maßzeichen; AB4U-02) – von einem Namen ein einzelner Buchstabe (das „L“ eines Kammfelds,
    dessen zweiten Buchstaben die Texterkennung verloren hat: anderswo eine Größe oder ein Kürzel)."""
    n = sum(c.isalnum() for c in text or "")
    return (kategorie == "zugangsdaten" and n <= 6) or (kategorie == "religion" and n <= 4) \
        or (kategorie == "strasse" and bool(_HAUSNUMMER_KURZ_RE.fullmatch((text or "").strip()))) \
        or (kategorie not in ("namen", "begriff") and n <= 2) or (kategorie == "namen" and n <= 1) \
        or (kategorie == "geburt" and _datumsteil_kurz(text or ""))


def _datumsteil_kurz(text: str) -> bool:
    """Tag oder Monat eines Geburtsdatums für sich (höchstens drei Ziffern, kein Trennzeichen eines Datums: "04",
    "Tg25", "Monat O0 4" aus einem Kammfeld): anderswo dieselben Ziffern sind ein anderes Datum oder eine Zahl
    (Kammfeld-Probe der Abnahme 5, k01: der Monat des Versicherungsbeginns wurde über den Geburtsmonat geschwärzt) –
    wie die übrigen kurzen Werte nur an seiner Stelle. Ein Jahr und ein ganzes Datum werden weitergegeben."""
    return sum(c.isdigit() for c in text) <= 3 and not re.search(r"\d[ ]?[./-][ ]?\d", text)


# Ein kurzer Wert, der nur hinter seinem Etikett gilt (_nur_am_etikett), wird trotzdem weitergegeben, wo der Text ihn
# als Ort bzw. Hausnummer nennt: ein Ort hinter einer Präposition des Orts ("Geburtsort: Au" ⏎ "Sie wuchs in Au bei
# Freising auf."), eine Hausnummer hinter "Haus" ("Hausnummer: 7" ⏎ "Das Haus 7 …"; Abnahme 5 A5-04) – nicht "Halle 8",
# "Tor 8", "Seite 1 von 8" und kein Länderkürzel (Abnahme 4 AB4U-02/12)
_KURZ_ORT_DAVOR_RE = re.compile(r"(?i)(?<![\wäöüß])(?:in|aus|nach|bei|von|vom|zu|nahe|nähe|naehe|über|ueber|ab)"
                                r"[ \t]+$")
_KURZ_HAUS_DAVOR_RE = re.compile(r"(?i)(?<![\wäöüß])(?:haus|hausnummer|hausnr\.?|haus-nr\.?)[ \t]*$")


def _kurzwert_im_kontext(kategorie: str, text: str, s: int, e: int) -> bool:
    """Steht der kurze Wert text[s:e] als Ort hinter einer Präposition des Orts bzw. als Hausnummer hinter "Haus"?"""
    davor = text[max(0, s - 14):s]
    if kategorie == "plzort":
        return _KURZ_ORT_DAVOR_RE.search(davor) is not None and text[s:e][:1].isupper()
    if kategorie == "strasse":
        return _KURZ_HAUS_DAVOR_RE.search(davor) is not None
    return False


def _kontext_davor(fund: dict) -> str | None:
    """Text vor dem Fund in seinem Kontext ("… Karten-Nr.: »1234« …" -> "… Karten-Nr.:")."""
    kontext = fund.get("kontext") or ""
    return kontext.split(" »", 1)[0] if " »" in kontext else None


def _nicht_weitergeben(fund: dict) -> bool:
    """Funde, die nie in andere Dokumente wandern: Titel ohne Namen (gehören zu keiner Person), angebotene
    Firmenanschriften (sonst würden sie dort zu angehakten Stellen), kurze Kartenprüfnummern (_kartenpruefnummer) und
    mehrdeutige Geburtsnamen (_mehrdeutiger_geburtsname: "geb. Deutsch" macht "Vertragssprache ist Deutsch." in einem
    anderen Dokument nicht zur Person)."""
    return (fund.get("anzeige") == ANZEIGE_TITEL or QUELLE_FIRMENANSCHRIFT in (fund.get("quellen") or ())
            or _kartenpruefnummer(fund.get("kategorie", ""), fund.get("text", ""), _kontext_davor(fund))
            or _nur_am_etikett(fund.get("kategorie", ""), fund.get("text", ""))
            or (fund.get("kategorie") == "namen" and _mehrdeutiger_geburtsname(fund.get("text", ""),
                                                                                fund.get("quellen") or ())))


# Quellen, die einen Geburtsnamen nur über "geb."/sein Etikett finden (und seine Weitergabe)
_NUR_GEBURTSNAME_QUELLEN = frozenset({GEBURTSNAME_QUELLE, "weitergabe", "bestandteil", "weitergabe.aehnlich"})


def _mehrdeutiger_geburtsname(text: str, quellen) -> bool:
    """Geburtsname, den nur die Regel "geb."/Geburtsnamen-Etikett gefunden hat und der zugleich ein Ort, eine
    Herkunftsbezeichnung oder ein gewöhnliches Wort ist (kennungsformen.mehrdeutiger_geburtsname: "Deutsch",
    "Mainzer", "Linz")? Er wird nur in Personenkontext weitergegeben (Gegenprüfung 4d, Befund 13)."""
    quellen = set(quellen or ())
    if GEBURTSNAME_QUELLE not in quellen or not quellen <= _NUR_GEBURTSNAME_QUELLEN:
        return False
    try:
        from . import kennungsformen
        return kennungsformen.mehrdeutiger_geburtsname(text)
    except Exception:  # pragma: no cover - Wissensbasis fehlt
        return False


class LaufWissen:
    """Dokumentübergreifendes Wissen eines Laufs (für Detektoren und weitergabe_anwenden):
    bekannte Personen (Name -> Pseudonym) und Kennungen der bisher analysierten Dokumente. Nur angebotene Funde
    der Hinweis-Kategorien (Gesundheitsdaten in „hoch“) werden nicht übernommen – sie dürfen in anderen
    Dokumenten nicht als angehakte Kennung wiederkehren."""

    def __init__(self):
        self.personen: dict = {}       # Namensschlüssel -> Pseudonym
        self.kennungen: dict = {}      # (Kategorie, Schlüssel) -> Text

    def aufnehmen(self, ergebnis: dict):
        ergebnis = ergebnis or {}
        nur_hinweis = hinweis_kategorien(ergebnis.get("profil"), ergebnis.get("aktive") or ()) \
            if "aktive" in ergebnis else set()
        for f in ergebnis.get("funde", []):
            if f["kategorie"] in nur_hinweis or _nicht_weitergeben(f):
                continue
            modus = modus_fuer(f["kategorie"])
            schluessel = fund_schluessel(f["text"], modus)
            if f["kategorie"] == "namen":
                self.personen.setdefault(schluessel, f.get("ersatz"))
            elif modus == "kennung":
                self.kennungen.setdefault((f["kategorie"], schluessel), f["text"])


# ----------------------------------------------------------------------
# NIE-Liste als Schutzhüllen
# ----------------------------------------------------------------------
def _ohne_leerraum_stellen(text: str, eintrag: str) -> list:
    """Vorkommen eines Eintrags mit Ziffern, bei denen nur der Leerraum abweicht (Gutachten EQ-19: NIE
    "DE89 3704 0044 0532 0130 00" = "DE89370400440532013000", "123 4567" = "1234567"). Ganzwort wie
    ganzwort_stellen: davor und danach kein Buchstabe/keine Ziffer – "123" passt nicht in "41234" oder "1234"."""
    kompakt = "".join(eintrag.split())
    if sum(1 for c in kompakt if c.isalnum()) < 3:
        return []
    muster = r"\s*".join(re.escape(c) for c in kompakt)
    if kompakt[0].isalnum():
        muster = r"(?<![^\W_])" + muster
    if kompakt[-1].isalnum():
        muster += r"(?![^\W_])"
    return [(m.start(), m.end()) for m in re.finditer(muster, text, re.IGNORECASE)]


class _NieHuellen:
    """NIE-schwärzen-Liste: Ganzwort-/Ganzphrasen-Vorkommen (Mindestlänge 3, Groß-/Kleinschreibung egal,
    Einträge mit Ziffern trennzeichen-flexibel wie Kennungen und unabhängig vom Leerraum: Gutachten EQ-19).
    Jede Stelle, die ganz in einem Vorkommen liegt, bleibt stehen – auch Bruchstücke anderer Kategorien
    (Gutachten KQ-03/KQ-04); ein Vorkommen innerhalb einer längeren Nummer gibt diese nicht frei."""

    def __init__(self, dok, eintraege):
        huellen = []
        text = dok if isinstance(dok, str) else dok.text
        for e in eintraege or []:
            n = _normalisiert(str(e or "")).strip(".,;:")
            if len(n) < 3:
                continue
            if any(c.isdigit() for c in n):
                huellen.extend(ganzwort_stellen(dok, n, "kennung"))
                huellen.extend(_ohne_leerraum_stellen(text, n))
            else:
                huellen.extend(ganzwort_stellen(dok, n, "begriff"))
        huellen = sorted(set(huellen))
        self.anfaenge = [h[0] for h in huellen]
        self.huellen = huellen
        laufendes = []
        m = -1
        for _, e in huellen:
            m = max(m, e)
            laufendes.append(m)
        self.max_ende = laufendes

    def __bool__(self):
        return bool(self.huellen)

    def umhuellt(self, s: int, e: int) -> bool:
        if not self.huellen:
            return False
        i = bisect_right(self.anfaenge, s)
        if i == 0 or self.max_ende[i - 1] < e:
            return False
        return any(he >= e for hs, he in self.huellen[:i] if hs <= s)


# ----------------------------------------------------------------------
# Namen und Pseudonyme
# ----------------------------------------------------------------------
_NAMENSSUFFIXE = {"jun.", "jun", "sen.", "sen", "junior", "senior", "jr.", "jr", "sr.", "sr"}
# Häufige Nachnamen, die auch Allerweltswörter sind (groß nur als Name oder am Satzanfang)
_ALLERWELTS_NAMEN = {"lange", "lang", "klein", "groß", "gross", "kurz", "alt", "neu", "neumann", "jung", "frei",
                     "fromm", "stark", "schön", "gut", "schwarz", "weiß", "weiss", "braun", "roth", "rot", "grün",
                     "ernst", "froh", "heil", "hart", "kühn", "klug", "lieb", "wild", "bald", "gern", "gerne",
                     "sauer", "süß", "fein", "rau", "fest", "still", "laut", "kraus", "krause"}
_PERSONENKONTEXT_RE = re.compile(
    r"(?:Herrn?|Frau|Fräulein|Hr\.|Fr\.|Familie|Fam\.|Eheleute|Dr\.|Prof\.|Dipl\.-\w+\.?|gez\.|i\.\s?A\.|"
    r"i\.\s?V\.|ppa\.|Name:?|Nachname:?|Vorname:?)[\s,]*$")
_WORT_DAVOR_RE = re.compile(r"([^\W\d_][\w'’\-]*)[\s,]*$")
_WORT_DANACH_RE = re.compile(r"[\s,]*([^\W\d_][\w'’\-]*)")
_KLEINWORT_RE = re.compile(r"(?<![\w])[a-zäöüß][a-zäöüß]{2,}(?![\w])")
# E-Mail-Adressen und URLs; die Adresse beginnt nur am Wortanfang – ein langes Wort ohne "@" würde sonst von jeder
# seiner Stellen aus bis zum Ende durchsucht (quadratisch, Abnahme N10)
_ADRESSE_RE = re.compile(r"(?<![^\s@])[^\s@]+@[^\s@]+|(?:https?://|www\.)\S+", re.IGNORECASE)


def _titelwort_ist_name(roh: str, pos: int, anzahl: int) -> bool:
    """Ein Wort aus namen.TITEL bzw. den Namenszusätzen, das hier ein Name ist: groß geschrieben, ohne Punkt und als
    letztes Wort ein bekannter Nachname („Thomas Pastor“, „Ayşe Sen“) bzw. als erstes Wort vor einem weiteren ein
    bekannter Vorname („Phil Graf“, „Jun Kaplan“). „Pastor Müller“, „Dr. phil.“, „Max Müller sen.“ bleiben Titel."""
    kern = roh.strip(",;:()[]\"'")
    if not kern or kern.endswith(".") or not kern[0].isupper():
        return False
    wissen = _wissen_modul()
    if wissen is None:
        return False
    try:
        if pos == anzahl - 1 and wissen.ist_nachname(kern):
            return True
        return pos == 0 and anzahl >= 2 and bool(wissen.ist_vorname(kern))
    except Exception:
        return False


def _name_zerlegen(name: str) -> tuple:
    """(vornamen, nachname) aus einem Namen: Titel/Anreden/Partikel/Suffixe entfernt, 'Nachname, Vorname'
    erkannt, ein Geburtsname dahinter abgetrennt ("Anna Weber geb. Schulz" -> Anna, Weber). Bei einem einzelnen
    Wort ist nachname None und das Wort steht in vornamen (Rolle offen)."""
    name = geburtsname_teilen(name)[0]
    def tokens(teil):
        aus = []
        liste = teil.split()
        for pos, roh in enumerate(liste):
            t = roh.strip(".,;:()[]\"'")
            if not t:
                continue
            tl, rl = t.lower(), roh.lower()
            if tl in ANREDEN or rl in ANREDEN:
                continue
            if (tl in TITEL or rl in TITEL or rl in _NAMENSSUFFIXE) and not _titelwort_ist_name(roh, pos, len(liste)):
                continue
            if t.islower() and tl in PARTIKEL:
                continue
            aus.append(t)
        return aus
    if "," in name:
        links, rechts = name.split(",", 1)
        nach, vor = tokens(links), tokens(rechts)
        if nach and vor:
            return vor, nach[-1]
        rest = nach + vor
    else:
        rest = tokens(name)
    if not rest:
        return [], None
    if len(rest) == 1:
        return rest, None
    return rest[:-1], rest[-1]


def _schluessel(wort: str) -> str:
    return wort.casefold().replace("ß", "ss")


def _bestandteile(name: str) -> list:
    """Namensbestandteile: Mindestlänge 3, keine Titel/Partikel/Anreden; Doppelnamen zusätzlich in
    ihre Teile zerlegt ("Klein-Hoffmann" -> "Klein-Hoffmann", "Klein", "Hoffmann").

    Ein Wort der Namens-Stoppliste (Rollen- und Alltagswörter: „Kollegin“, „Halter“, „Fahrer“, „Kunde“) ist kein
    Bestandteil – außer an der Nachnamensstelle eines mehrteiligen Namens (Nachbesserung 11, Runde 5, V-TW5-02:
    „Kollegin Halter“ vom Modell, „Anna Fahrer“ von den Regeln): dort belegt der Namensfund selbst, dass das Wort in
    diesem Dokument ein Familienname ist (P3: auch Familienname, nie frei), und es wird wie jeder Nachname an seinen
    übrigen Stellen weitergegeben („Rückruf: Halter bittet …“). Die Ausschlüsse der Weitergabe (Bindestrich-Wort,
    Kalenderwort, mehrdeutiges Wort am Satzanfang ohne Personenkontext) gelten unverändert."""
    aus = []
    nachname = _name_zerlegen(name)[1]
    nachname_schl = _schluessel(nachname) if nachname else None
    # Position je Teil vor/nach einem Komma („Pastor, Thomas“: „Pastor“ ist dort das letzte Wort seines Teils)
    woerter = [(pos, len(teil), roh) for teil in (t.split() for t in name.split(","))
               for pos, roh in enumerate(teil)]
    for pos, anzahl, roh in woerter:
        t = roh.strip(".,;:()[]\"'")
        teile = [t] + ([x for x in t.split("-") if x] if "-" in t else [])
        for teil in teile:
            if len(teil) < 3:
                continue
            tl, rl = teil.lower(), roh.lower()
            als_name = teil == t and _titelwort_ist_name(roh, pos, anzahl)
            if (tl in TITEL or rl in TITEL or rl in _NAMENSSUFFIXE) and not als_name:
                continue
            if tl in ANREDEN or tl in PARTIKEL:
                continue
            if tl in NAMEN_STOPPLISTE and not (teil == t and nachname_schl and _schluessel(t) == nachname_schl):
                continue
            if any(c.isdigit() for c in teil):
                continue
            if teil.casefold() != name.casefold() and teil not in aus:
                aus.append(teil)
    return aus


def _neue_person(pos: int) -> dict:
    """Eintrag einer Person in _Personen: Varianten (Schlüssel -> erste Position), Vornamen, Geburtsnamen."""
    return {"varianten": {}, "vor": set(), "pos": pos, "texte": {}, "geburt": set()}


def _pseudonym(nummer: int) -> str:
    return f"[PERSON {chr(65 + nummer)}]" if nummer < 26 else f"[PERSON {nummer + 1}]"


def _familienpseudonym(nummer: int) -> str:
    return f"[FAMILIE {chr(65 + nummer)}]" if nummer < 26 else f"[FAMILIE {nummer + 1}]"


class _Personen:
    """Personen mit festen Pseudonymen aus den Namens-Treffern.

    - Varianten derselben Person (Dr. Max Mustermann / Mustermann, Max / MAX MUSTERMANN /
      Max Mustermanns) teilen sich ein Pseudonym (Schlüssel: erster Vorname + Nachname; Genitiv-s wird
      der Grundform zugeordnet – Gutachten EQ-10).
    - Buchstaben in der Reihenfolge des ersten Auftretens.
    - Einzelne Wörter: eindeutiger Nachname (auch als Teil genau eines Doppelnamens) -> diese Person;
      Nachname mehrerer Personen (Familie) -> [FAMILIE A]; Vorname -> erste Person damit; sonst eigene Person.
    - Bestandteile erben das Pseudonym ihrer Person (Nachname einer Familie -> [FAMILIE X]).
    - Geburtsname (Gruppe "Anna Weber geb. Schulz"): weiterer Nachname dieser Person – allein stehend ihr Pseudonym,
      trägt ihn auch eine andere Person (als Nach- oder Geburtsnamen), ist er ein Familienname ([FAMILIE X])."""

    def __init__(self, varianten: list):
        # varianten: [(schluessel, text, pos, gruppe)] nach Position sortiert
        self.ersatz: dict = {}              # Namensschlüssel -> Pseudonym
        self.bestandteile: list = []        # [(text, schluessel, pseudonym)]
        self.namensteile: set = set()       # _schluessel aller Vor-/Nachnamen (Personenkontext)
        personen: dict = {}
        einzel: list = []
        geburt_von: dict = {}               # Geburtsname -> einzelner Name davor ("Frau Weber geb. Schulz")
        for key, text, pos, gruppe in varianten:
            basis = gruppe or text
            name_davor, geburtsname = geburtsname_teilen(basis)
            vor, nach = _name_zerlegen(basis)
            if nach is None and gruppe:
                vor, nach = _name_zerlegen(text)
                if geburtsname and fund_schluessel(geburtsname, "name") == key and name_davor:
                    geburt_von[key] = fund_schluessel(name_davor, "name")
                geburtsname = None
            if nach is None:
                einzel.append((key, text, pos))
                continue
            schl = (_schluessel(vor[0]) if vor else "", _schluessel(nach))
            p = personen.setdefault(schl, _neue_person(pos))
            p["varianten"][key] = min(p["varianten"].get(key, pos), pos)
            p["texte"].setdefault(key, text)
            p["vor"].update(_schluessel(v) for v in vor)
            p["pos"] = min(p["pos"], pos)
            if geburtsname:
                p["geburt"].update(_schluessel(g) for g in geburtsname.split() if g.casefold() not in PARTIKEL)
        # Genitiv-Varianten ("Max Mustermanns Vertrag") mit der Grundform zusammenführen
        for schl in list(personen):
            vor, nach = schl
            basis = (vor, nach[:-1]) if nach.endswith("s") else None
            if basis and basis in personen and basis != schl:
                quelle, ziel = personen.pop(schl), personen[basis]
                for k, pos in quelle["varianten"].items():
                    ziel["varianten"][k] = min(ziel["varianten"].get(k, pos), pos)
                    ziel["texte"].setdefault(k, quelle["texte"][k])
                ziel["vor"] |= quelle["vor"]
                ziel["geburt"] |= quelle["geburt"]
                ziel["pos"] = min(ziel["pos"], quelle["pos"])
        nach_index: dict = {}
        vor_index: dict = {}
        for schl, p in personen.items():
            nach_index.setdefault(schl[1], set()).add(schl)
            for g in p["geburt"]:
                nach_index.setdefault(g, set()).add(schl)     # Geburtsname: weiterer Nachname der Person
            for v in p["vor"]:
                vor_index.setdefault(v, set()).add(schl)
        einzel_zuordnung: dict = {}          # key -> ("person", schl) | ("familie", nachname)
        for key, text, pos in einzel:
            s = _schluessel(text.strip(".,;:()"))
            ziel = einzel_zuordnung.get(geburt_von.get(key, ""))
            if ziel is not None and ziel[0] == "person" and s not in nach_index:
                # Geburtsname hinter einem einzelnen Namen ("Frau Weber geb. Schulz"): dieselbe Person
                schl = ziel[1]
                personen[schl]["varianten"].setdefault(key, pos)
                personen[schl]["texte"].setdefault(key, text)
                personen[schl]["geburt"].add(s)
                nach_index.setdefault(s, set()).add(schl)
                einzel_zuordnung[key] = ("person", schl)
                continue
            if s not in nach_index and s.endswith("s") and s[:-1] in nach_index:
                s = s[:-1]                    # Genitiv eines bekannten Nachnamens
            if s not in nach_index:
                doppel = [n for n in nach_index if "-" in n and s in n.split("-")]
                if len(doppel) == 1:          # Teil genau eines Doppelnamens (Gutachten EQ-10)
                    s = doppel[0]
            if s in nach_index:
                traeger = nach_index[s]
                if len(traeger) == 1:
                    schl = next(iter(traeger))
                    personen[schl]["varianten"].setdefault(key, pos)
                    personen[schl]["texte"].setdefault(key, text)
                    personen[schl]["pos"] = min(personen[schl]["pos"], pos)
                    einzel_zuordnung[key] = ("person", schl)
                else:
                    einzel_zuordnung[key] = ("familie", s)
            elif s in vor_index:
                schl = sorted(vor_index[s], key=lambda x: personen[x]["pos"])[0]
                personen[schl]["varianten"].setdefault(key, pos)
                personen[schl]["texte"].setdefault(key, text)
                personen[schl]["pos"] = min(personen[schl]["pos"], pos)
                einzel_zuordnung[key] = ("person", schl)
            else:
                schl = ("", s)
                p = personen.setdefault(schl, _neue_person(pos))
                p["varianten"].setdefault(key, pos)
                p["texte"].setdefault(key, text)
                p["pos"] = min(p["pos"], pos)
                nach_index.setdefault(s, set()).add(schl)
                einzel_zuordnung[key] = ("person", schl)
        reihenfolge = sorted(personen, key=lambda schl: personen[schl]["pos"])
        familien_namen = {n for n, traeger in nach_index.items() if n and len(traeger) > 1}
        # Zuordnung Namensschlüssel -> ("person", schl) | ("familie", nachname)
        self.zuordnung: dict = {}
        for key, (art, wert) in einzel_zuordnung.items():
            if art == "familie":
                self.zuordnung[key] = ("familie", wert)
        for schl in reihenfolge:
            p = personen[schl]
            for key in sorted(p["varianten"], key=lambda k: p["varianten"][k]):
                if key in self.zuordnung:
                    continue
                vor, nach = _name_zerlegen(p["texte"][key])
                if nach is None and vor and _schluessel(vor[0]) in familien_namen:
                    self.zuordnung[key] = ("familie", _schluessel(vor[0]))   # nackter Familienname
                else:
                    self.zuordnung[key] = ("person", schl)
            self.namensteile.add(schl[1])
            self.namensteile |= p["vor"] | p["geburt"]
        # Bestandteile (Personen in Reihenfolge des Auftretens; erster Träger gewinnt)
        for schl in reihenfolge:
            p = personen[schl]
            for key in sorted(p["varianten"], key=lambda k: p["varianten"][k]):
                for teil in _bestandteile(p["texte"][key]):
                    tkey = fund_schluessel(teil, "name")
                    if not tkey:
                        continue
                    self.namensteile.add(_schluessel(teil))
                    if tkey in self.zuordnung:
                        continue
                    s = _schluessel(teil)
                    self.zuordnung[tkey] = ("familie", s) if s in familien_namen else ("person", schl)
                    self.bestandteile.append((teil, tkey))
        self._pos = {schl: personen[schl]["pos"] for schl in personen}
        self._familie_pos = {}
        for schl in reihenfolge:
            for n in (schl[1], *sorted(personen[schl]["geburt"])):
                if n in familien_namen:
                    self._familie_pos.setdefault(n, personen[schl]["pos"])

    def pseudonyme(self, schluessel: list) -> dict:
        """Pseudonyme für die tatsächlich verwendeten Namensschlüssel: Buchstaben nur für Personen, die
        in der Fundliste vorkommen, in der Reihenfolge ihres ersten Auftretens im Dokument."""
        personen = set()
        familien = set()
        fremde = []
        for k in schluessel:
            art_wert = self.zuordnung.get(k)
            if art_wert is None:
                fremde.append(k)
            elif art_wert[0] == "person":
                personen.add(art_wert[1])
            else:
                familien.add(art_wert[1])
        buchstabe = {schl: _pseudonym(i) for i, schl in
                     enumerate(sorted(personen, key=lambda s: self._pos.get(s, 1 << 30)))}
        familie = {n: _familienpseudonym(i) for i, n in
                   enumerate(sorted(familien, key=lambda n: self._familie_pos.get(n, 1 << 30)))}
        ersatz = {}
        weitere = len(buchstabe)
        for k in schluessel:
            art_wert = self.zuordnung.get(k)
            if art_wert is None:
                ersatz[k] = _pseudonym(weitere)
                weitere += 1
            elif art_wert[0] == "person":
                ersatz[k] = buchstabe[art_wert[1]]
            else:
                ersatz[k] = familie[art_wert[1]]
        return ersatz


def _satzanfang(text: str, s: int) -> bool:
    """Steht die Stelle am Satzanfang (vorher nur Leerraum nach . ! ? : oder Textbeginn)?"""
    i = s - 1
    while i >= 0 and text[i].isspace():
        i -= 1
    return i < 0 or text[i] in ".!?:"


def _bindestrich_wort(text: str, s: int, e: int):
    """Das Bindestrich-Kompositum um eine Stelle ("Kraftfahrt-Versicherung" um "Kraftfahrt") oder None."""
    a, b = s, e
    while a >= 2 and text[a - 1] == "-" and text[a - 2].isalnum():
        a -= 1
        while a > 0 and text[a - 1].isalnum():
            a -= 1
    while b + 1 < len(text) and text[b] == "-" and text[b + 1].isalnum():
        b += 1
        while b < len(text) and text[b].isalnum():
            b += 1
    return None if (a, b) == (s, e) else text[a:b]


def _personenkontext(text: str, s: int, e: int, namensteile: set) -> bool:
    davor = text[max(0, s - 30):s]
    if _PERSONENKONTEXT_RE.search(davor):
        return True
    m = _WORT_DAVOR_RE.search(davor)
    if m and _schluessel(m.group(1)) in namensteile:
        return True
    m = _WORT_DANACH_RE.match(text, e)
    return bool(m and _schluessel(m.group(1)) in namensteile)


# ----------------------------------------------------------------------
# Kern der Analyse
# ----------------------------------------------------------------------
class _Kandidat(NamedTuple):
    start: int
    ende: int
    kategorie: str
    schluessel: tuple              # (Kategorie, Vergleichsschlüssel) = Fund-Identität
    quelle: str
    sicherheit: float
    art: int                       # 0 = Detektor, 1 = Weitergabe, 2 = Namensbestandteil


def _fund_bauen(dok, schluessel, kategorie, stellen_global, quellen, sicherheit, anzeige, ersatz, hinweis,
                ausgelassen=(), an=True):
    """Fund v2. `ausgelassen`: (start, ende, grund) bewusst nicht geschwärzter Vorkommen desselben Texts
    (NIE-Liste, mehrdeutig am Satzanfang, fremdes Bindestrich-Wort) – sie erscheinen als abgewählte Stellen
    (an: False, grund), damit Vorschau und Selbstkontrolle sie kennen und die Nutzerin sie anhaken kann.
    an=False: ein nur angebotener Fund (Hinweis-Kategorie der Schutzstufe) – alle Stellen abgewählt."""
    stellen = []
    for s, e in stellen_global:
        for nr, ls, le in dok.lokal(s, e):
            stellen.append({"seite": nr, "start": ls, "ende": le, "an": bool(an),
                            "text": dok.seiten[nr].text[ls:le]})
    s0, e0 = stellen_global[0]
    erste = stellen[0] if stellen else None
    text = erste["text"] if erste else dok.text[s0:e0]
    seiten = [] if dok.aus_text else sorted({st["seite"] + 1 for st in stellen})
    anzahl = max(1, len(stellen))
    for s, e, grund in ausgelassen:
        for nr, ls, le in dok.lokal(s, e):
            stellen.append({"seite": nr, "start": ls, "ende": le, "an": False, "grund": grund,
                            "text": dok.seiten[nr].text[ls:le]})
    if ausgelassen:
        stellen.sort(key=lambda st: (st["seite"], st["start"]))
    return {"id": "", "kategorie": kategorie, "anzeige": anzeige, "text": text, "ersatz": ersatz,
            "seiten": seiten, "anzahl": anzahl, "kontext": _kontext_text(dok.text, s0, e0),
            "stellen": stellen, "quellen": sorted(quellen), "sicherheit": round(float(sicherheit), 3),
            "hinweis": hinweis}


GRUND_NIE = "NIE-Liste"
GRUND_SATZANFANG = "mehrdeutiges Wort am Satzanfang"
GRUND_KOMPOSITUM = "Teil eines fremden Bindestrich-Worts"
GRUND_TITEL = "derselbe Titel bei einer anderen Person"
GRUND_KARTENPRUEFNUMMER = "dieselben Ziffern wie eine Kartenprüfnummer, aber ohne ihr Etikett (Betrag, Seitenzahl …)"
GRUND_NUR_ETIKETT = "derselbe kurze Wert wie eine PIN bzw. ein Kirchensteuermerkmal, aber ohne dessen Etikett"
GRUND_GEBURTSNAME_MEHRDEUTIG = "Geburtsname, der zugleich Ort oder Wort ist – hier ohne Personenbezug"
GRUND_KALENDERWORT = "Wochentag oder Monat als Datumsangabe (am Freitag, im Mai 2025)"


# ----------------------------------------------------------------------
# Titel ohne Namen (Formularfeld „Titel“: „Dipl.-Ing.“)
# ----------------------------------------------------------------------
ANZEIGE_TITEL = "Titel"
PLATZHALTER_TITEL = "[TITEL]"
HINWEIS_TITEL = "Titel ohne Namen – nur an dieser Stelle geschwärzt, keine eigene Person"
_TITEL_SCHLUESSEL = "\x00titel:"           # Fund-Schlüssel eines Titels: nie eine Person, nie weitergegeben
_TITEL_FELD_RE = re.compile(r"(?i)^\W*(?:akad(?:emischer|\.)?\s*)?(?:titel|grad|titel\s*/\s*grad|grad\s*/\s*titel)"
                            r"\W*$")


def _bekannter_name(wort: str, wissen) -> bool:
    """Kennt die Wissensbasis das Wort als Vor- oder Nachnamen („Graf“, „Ritter“, „Kaplan“, „Pastor“, „Phil“, „Şen“)?
    Abkürzungen mit Punkt („phil.“, „sen.“) sind nie Namen."""
    kern = wort.strip(",;:()[]\"'")
    if not kern or kern.endswith(".") or wissen is None:
        return False
    try:
        return bool(wissen.ist_nachname(kern) or wissen.ist_vorname(kern))
    except Exception:
        return False


def _nur_titel(text: str, wissen=None, feld: bool = False) -> bool:
    """Besteht der Text nur aus Titeln („Dipl.-Ing.“, „Dr. med.“, „Prof. Dr.“, auch mit Anrede: „Herrn Dr.“)?

    Nie, wenn ein Wort ein bekannter Vor- oder Nachname ist: „Graf“, „Ritter“, „Herzog“, „Kaplan“, „Fürst“, „Pastor“
    stehen in der Liste der Anreden und Titel, sind aber häufige Nachnamen – „Herr Graf“ oder „Frau Kaplan“ bleibt eine
    Person (Befund Punkt 9: sonst wurde der Nachname nur an einer Stelle geschwärzt). Erst die Namensprüfung, dann die
    Titel: namen.TITEL enthält auch „pastor“. Ein Treffer der Erkennung zählt nur mit den festen Titeln aus namen.TITEL
    und Titel-Abkürzungen mit Punkt; nur im Formularfeld „Titel“ (feld=True) auch die übrigen Titel der Wissensbasis
    („Mag. phil.“, „Dipl.-Ing. (FH)“, „Rechtsanwältin“). Reine Anreden ohne Titel („An Herrn“) sind kein Titel."""
    teile = [t for t in re.split(r"\s+", (text or "").strip()) if t]
    if not teile:
        return False
    titel = False
    for t in teile:
        tl = t.lower().rstrip(",;:")
        if tl in ANREDEN:
            continue
        if _bekannter_name(t, wissen):
            return False
        if tl in TITEL:
            titel = True
            continue
        try:
            wissens_titel = wissen is not None and wissen.ist_anrede_titel(t)
        except Exception:
            wissens_titel = False
        if wissens_titel and (feld or "." in tl or tl.startswith("(")):
            titel = True                  # Abkürzung („Dipl.Ing“, „Mag.“) – ein Name trägt keinen Punkt
            continue
        return False
    return titel


def _feldname_lesbar(name: str) -> str:
    n = re.sub(r"^(?:f|fld|feld|field|txt|text|tf)[_\-.]", "", name or "", flags=re.IGNORECASE)
    n = re.sub(r"[_\-.]\d+(?=[_\-.]|$)", "", n)
    return " ".join(re.sub(r"[_\-.\[\]\d]+", " ", n).split())


def _titel_felder(dok, wissen=None) -> list:
    """(start, ende) im Dokumenttext: Werte von Formularfeldern „Titel“ / „akad. Grad“, die nur aus Titeln bestehen.
    Ein Titel gehört zur Person des Formulars, ist aber selbst kein Name: er wird nur an dieser Stelle geschwärzt
    (Platzhalter [TITEL]) – nie als eigene Person, die dann die Titel anderer Personen mitnähme."""
    aus = []
    for feld in getattr(dok, "felder", None) or ():
        try:
            if feld.start < 0 or feld.ende <= feld.start or not (0 <= feld.seite < len(dok.seiten)):
                continue
            if not (_TITEL_FELD_RE.match((feld.etikett or "").strip())
                    or _TITEL_FELD_RE.match(_feldname_lesbar(feld.name))):
                continue
            seite_text = dok.seiten[feld.seite].text
            s, e = feld.start, feld.ende
            while s < e and seite_text[s].isspace():
                s += 1
            while e > s and seite_text[e - 1].isspace():
                e -= 1
            if e > s and _nur_titel(seite_text[s:e], wissen, feld=True):
                aus.append((dok.global_(feld.seite, s), dok.global_(feld.seite, e)))
        except Exception:
            continue
    return aus


# ----------------------------------------------------------------------
# Firmenanschriften der Strukturregeln: abgewählt angeboten
# ----------------------------------------------------------------------
HINWEIS_FIRMENANSCHRIFT = "vermutlich Firmenanschrift – nicht geschwärzt, bitte prüfen"
QUELLE_FIRMENANSCHRIFT = "struktur.firmenanschrift"
# Befund Punkt 6: Die Strukturregeln werten eine Webadresse oder „Bankverbindung“ im Briefkopf bzw. in der Fußzeile als
# Firmenbeleg – bei Selbständigen (Fotograf, Handwerker, Praxis) und in Privatbriefen ist das aber die Anschrift der
# Kundin bzw. des Kunden. Steht die Anschrift in einer Absenderzeile oder einem Absenderblock, der mit dem Namen einer
# Person beginnt („Max Mustermann · Hauptstraße 12 · 10115 Berlin“, „Max Mustermann · Fotografie“ darüber,
# „Vollmachtgeber: Max Mustermann, Hauptstraße 12 …“), wird sie wie jede Kundenanschrift geschwärzt.
HINWEIS_ABSENDER = "Anschrift einer Person im Absender bzw. Briefkopf – geschwärzt"
QUELLE_ABSENDER = "struktur.absender"
HINWEIS_LAUF_KUNDENANSCHRIFT = "in einem anderen Dokument dieses Laufs als Kundenanschrift geschwärzt"
_ABSENDER_ETIKETT_RE = re.compile(
    r"(?i)^\W*(?:(?:absender(?:in)?|von|vollmachtgeber(?:in)?|antragsteller(?:in)?|versicherungsnehmer(?:in)?|"
    r"kunde|kundin|name|inhaber(?:in)?|inh\.)\s*:?\s*)?(?:(?:herrn?|frau|dr\.|prof\.)\s+)*$")
_SEGMENT_TRENNER_RE = re.compile(r"\s+[·•|–—-]\s+|\s*[·•|,;\t]\s*")
_ABSENDER_ZEILEN_DARUEBER = 3
# Berufs- und Betriebswörter vor dem Namen im ersten Segment („Physiotherapie Anna Schmidt“, „Malermeister Max
# Mustermann“) sind erlaubt, Rollen in einer Firma nicht („Vorstand Dr. Hans Müller“, „Ansprechpartner Max Schmidt“)
_ROLLEN_RE = re.compile(r"(?i)vorstand|aufsicht|geschäftsf|vorsitz|ansprech|sachbearb|bearbeit|berater|prokur|"
                        r"direkt|leiter|kontakt|vertret|vermittl|makler|mitarbeit|team|abteilung|referent|sekretar")
# Befunde 8/58 der Domänen-Durchsicht: ein Personen-Etikett der Wissensbasis („Tierhalter:“, „Vermieter:“,
# „Geschädigte:“, „Rechnungsempfänger:“) oder ein Kunden-Anschrift-Etikett („Rechnungsanschrift:“) vor dem Namen
# macht die Zeile zur Kundenzeile wie die Absender-Etiketten – nicht aber Rollen des Ausstellers, eines Betriebs oder
# einer Behörde („Rechnungssteller:“, „Praxisanschrift:“, „Behandelnder Arzt:“, „Gutachter:“)
_ETIKETT_VOR_NAME_RE = re.compile(r"\W*(?P<etikett>[^\W\d_][^:\t\n]{2,60}?)[ \t]*:[ \t]*"
                                  r"(?:(?:herrn?|frau|dr\.|prof\.)[ \t]+)*", re.IGNORECASE)
_ANBIETER_ROLLE_RE = re.compile(r"(?i)aussteller|rechnungsstell|leistungserbring|arbeitgeber|auftragnehm|arzt|ärzt|"
                                r"praxis|klinik|therapeut|behandl|gutacht|sachverständig|werkstatt|händler|kanzlei|"
                                r"anwalt|anwält|notar|steuerberat|verwalt|bank|versicherer|gesellschaft|firm|"
                                r"unternehm|betrieb|geschäft|rücksend|behörde|amt\b|gericht|polizei")


def _kunden_etikett_davor(davor: str, wissen) -> bool:
    """Steht vor dem Namen nur ein Personen-Etikett der Wissensbasis oder ein Kunden-Anschrift-Etikett mit
    Doppelpunkt („Tierhalter: “, „Rechnungsanschrift: “), das keine Rolle des Ausstellers oder einer Firma ist?"""
    m = _ETIKETT_VOR_NAME_RE.fullmatch(davor)
    if m is None or wissen is None:
        return False
    etikett = m.group("etikett").strip()
    if _ROLLEN_RE.search(etikett) or _ANBIETER_ROLLE_RE.search(etikett):
        return False
    try:
        return bool(wissen.index("etiketten_person").eintrag_fuer(etikett)
                    or wissen.index("etiketten_adresse").eintrag_fuer(etikett))
    except Exception:
        return False


def _firmenbeleg(text: str) -> bool:
    """Firmenbeleg einer Zeile (Rechtsform, Organisationswort, Erlaubnisliste) – dieselbe Regel wie die Strukturregeln."""
    try:
        from .detektoren.struktur_adresse import firmen_beleg
        return bool(firmen_beleg(text))
    except Exception:
        return bool(re.search(r"(?<![\wäöüß])(?:GmbH|AG|KG|OHG|GbR|SE|eG|e\.V\.|VVaG|mbH|UG)(?![\wäöüß])", text))


def _person_vorn(seite, zeile, namen: list) -> bool:
    """Beginnt die Zeile mit dem Namen einer Person (angehakte Namensstelle) – höchstens nach einem Absender-Etikett
    („Absender:“, „Vollmachtgeber:“), einer Anrede oder bis zu drei Berufs-/Betriebswörtern („Physiotherapie“) – und
    endet das erste Segment (bis „·“, „,“, „|“) mit diesem Namen, ohne Ziffern und ohne Firmenbeleg? Rollen in einer
    Firma („Vorstand:“, „Ansprechpartner“) zählen nicht. namen: nach Anfang sortiert ([(start, ende)] der Seite)."""
    text = seite.text
    wissen = _wissen_modul()
    # nur Namen im ersten Segment der Zeile kommen in Frage: die erste Trennstelle der Zeile einmal gesucht und die
    # Namen ab dem Zeilenanfang über die sortierte Liste – nicht jeder Name der Seite mit der ganzen Zeile davor
    # (Abnahme 10, A10-LZ-01: eine lange Zeile mit vielen Namen und Anschriften wuchs quadratisch)
    erster = _SEGMENT_TRENNER_RE.search(text, zeile.start, zeile.ende)
    grenze = zeile.ende if erster is None else min(zeile.ende, erster.end())
    for s, e in namen[bisect_left(namen, (zeile.start, -1)):]:
        if s >= grenze:
            break                         # hinter dem ersten Trenner bzw. der Zeile: nicht im ersten Segment
        if not (zeile.start <= s < zeile.ende):
            continue
        if erster is not None and erster.start() < s and _SEGMENT_TRENNER_RE.search(text, zeile.start, s):
            continue                      # der Name steht nicht im ersten Segment
        if not any(_bekannter_name(w, wissen) for w in _BUCHSTABEN_WORT_RE.findall(text[s:e])):
            continue                      # kein bekannter Vor- oder Nachname (z. B. eine verlesene Firmenzeile)
        davor = text[zeile.start:s]
        if not _ABSENDER_ETIKETT_RE.match(davor) and not _kunden_etikett_davor(davor, wissen):
            woerter = davor.split()
            if (len(woerter) > 3 or any(c.isdigit() or c == ":" for c in davor) or _ROLLEN_RE.search(davor)
                    or not all(w[:1].isupper() for w in woerter)):
                continue
        m = _SEGMENT_TRENNER_RE.search(text, e, zeile.ende)
        segment_ende = m.start() if m else zeile.ende
        segment = text[zeile.start:segment_ende]
        if segment_ende - e > 2 or any(c.isdigit() for c in segment) or _firmenbeleg(segment):
            continue
        return True
    return False


def _zeilen_darueber(seite, zeile, anzahl: int) -> list:
    """Bis zu `anzahl` Zeilen direkt über der Zeile (gleiche Spalte, kleine Lücken), nächste zuerst."""
    aus, aktuell = [], zeile

    def passt(z, a) -> bool:
        h = max(a.rect.height, z.rect.height, 4.0)
        if z.id == a.id or z.rect.y1 > a.rect.y0 + 0.4 * h or a.rect.y0 - z.rect.y1 > 1.2 * h:
            return False
        if not (z.rect.x0 < a.rect.x1 and z.rect.x1 > a.rect.x0):
            return False
        mitte_z, mitte_a = (z.rect.x0 + z.rect.x1) / 2, (a.rect.x0 + a.rect.x1) / 2
        return abs(z.rect.x0 - a.rect.x0) <= 3 * h or abs(mitte_z - mitte_a) <= 3 * h   # bündig oder zentriert
    for _ in range(anzahl):
        oben = [z for z in seite.zeilen if passt(z, aktuell)]
        if not oben:
            break
        aktuell = max(oben, key=lambda z: z.rect.y1)
        aus.append(aktuell)
    return aus


def _absender_einer_person(dok, s: int, e: int, namen_je_seite: dict) -> bool:
    """Steht die Anschrift (globale Spanne) in einer Absenderzeile einer Person oder in einem Block, dessen Kopfzeile
    mit dem Namen einer Person beginnt (ohne Firmenzeile dazwischen)?"""
    for nr, ls, _le in dok.lokal(s, e):
        seite = dok.seiten[nr]
        namen = namen_je_seite.get(nr)
        if not namen:
            continue
        zeile = seite.zeile_von(ls)
        if zeile is None:
            continue
        if _person_vorn(seite, zeile, namen):
            return True
        for oben in _zeilen_darueber(seite, zeile, _ABSENDER_ZEILEN_DARUEBER):
            zeilentext = seite.text[oben.start:oben.ende]
            if _person_vorn(seite, oben, namen):
                return True
            if _firmenbeleg(zeilentext) or len(zeilentext.split()) > 8:
                break                     # Firmenzeile oder Satz: kein Absenderblock einer Person
    return False


def _firmenanschriften(dok, funde: list, aktive: set) -> list:
    """Firmenanschriften, die die Strukturregeln stehen lassen (dok.struktur_vorschlaege: Briefkopf, Fußzeile einer
    unbekannten Firma), als Funde mit lauter abgewählten Stellen: die Nutzerin sieht sie in der Liste und kann sie
    anhaken. Bleibt ein solcher Fund ganz abgewählt, gibt die Oberfläche ihn nicht an die Schwärzung
    (auftrag.auftrag_funde) – sieht die Anschrift nach Personendaten aus, meldet die Restrisiko-Prüfung sie deshalb
    meist weiter als Verdacht. Nur abgewählte Stellen eines angehakten Funds meldet sie nicht. Gewollt: bei
    Selbständigen ist der Verdacht in der Ausgabe oft der einzige Hinweis auf eine lesbare Privatanschrift – verlässlich
    ist er nicht: Unter einer Zeile, die die Prüfung als Namen einer Organisation liest („Mitglied der Handwerkskammer
    …“, restrisiko._org_name), gilt die Anschrift als Angabe dieser Organisation (org_kontext) und bleibt ohne Verdacht.
    Vorschläge, die eine vorhandene Stelle berühren, entfallen. Steht eine solche Anschrift im Absender einer Person
    (siehe _absender_einer_person), ist es die Anschrift der Kundin bzw. des Kunden: dann ein normaler, angehakter Fund
    (HINWEIS_ABSENDER)."""
    vorschlaege = getattr(dok, "struktur_vorschlaege", None) or []
    if not vorschlaege:
        return []
    belegt: dict = {}
    namen_je_seite: dict = {}
    for f in funde:
        person = (f.get("kategorie") == "namen" and f.get("anzeige") != ANZEIGE_TITEL)
        for st in f.get("stellen") or ():
            belegt.setdefault(st["seite"], []).append((st["start"], st["ende"]))
            if person and st.get("an", True):
                namen_je_seite.setdefault(st["seite"], []).append((st["start"], st["ende"]))
    for liste in belegt.values():
        liste.sort()
    for liste in namen_je_seite.values():
        liste.sort()                      # _person_vorn liest die Namen einer Zeile über die sortierte Liste
    gruppen: dict = {}
    for v in vorschlaege:
        try:
            kategorie, s, e = v.get("kategorie"), int(v["start"]), int(v["ende"])
        except (TypeError, ValueError, KeyError):
            continue
        if kategorie not in aktive or not (0 <= s < e <= len(dok.text)):
            continue
        if any(_ueberlappt(belegt, nr, ls, le) for nr, ls, le in dok.lokal(s, e)):
            continue
        schl = (kategorie, fund_schluessel(dok.text[s:e], modus_fuer(kategorie)))
        if schl[1]:
            gruppen.setdefault(schl, set()).add((s, e))
    neue = []
    for schl, spannen in gruppen.items():
        if any(_absender_einer_person(dok, s, e, namen_je_seite) for s, e in spannen):
            neue.append(_fund_bauen(dok, schl, schl[0], sorted(spannen), {QUELLE_ABSENDER}, 0.6, _anzeige(schl[0]),
                                    _platzhalter(schl[0]), HINWEIS_ABSENDER))
            continue
        neue.append(_fund_bauen(dok, schl, schl[0], sorted(spannen), {QUELLE_FIRMENANSCHRIFT}, 0.3,
                                _anzeige(schl[0]), _platzhalter(schl[0]), HINWEIS_FIRMENANSCHRIFT, an=False))
    return neue


# ----------------------------------------------------------------------
# Organe in den Pflichtangaben eines Unternehmens: lesbar (Entscheidung des Maklers vom 27.11., Nr. 6)
# ----------------------------------------------------------------------
HINWEIS_ORGAN = ("Organ eines Unternehmens (Vorstand, Aufsichtsrat, Geschäftsführung) in dessen Pflichtangaben – "
                 "öffentliche Angabe, lesbar gelassen; bei Bedarf anhaken")
QUELLE_ORGAN = "struktur.organ"
_ORGAN_NIE_QUELLEN = frozenset({"kundenliste", "immer"})   # Treffer der Kundenliste bzw. Immer-Liste: nie lesbar
_ORGAN_VERLESEN_MIN = 5          # Familiennamen ab dieser Länge: auf OCR-Seiten auch mit Editierabstand 1 gesucht
_ORGAN_TITEL = frozenset(t.rstrip(".") for t in TITEL) | {"vors", "vorsitzender", "vorsitzende", "stellv"}


def _organ_zeilen(text: str) -> list:
    """[(start, ende)] jeder Zeile mit einem Organ-Etikett („Vorstand:“, „Aufsichtsrat:“ …) samt ihrer Folgezeile (eine
    Aufzählung, die umbricht) – auch dort, wo die enge Form nicht gilt (Torverletzung V-NR6-01)."""
    text = text or ""
    anfaenge = [0] + [m.end() for m in re.finditer("\n", text)]        # Zeilenanfänge (einmal, linear)
    enden = [a - 1 for a in anfaenge[1:]] + [len(text)]
    nummern = sorted({bisect_right(anfaenge, m.start()) - 1 for m in personenkontext.ORGAN_ETIKETT_RE.finditer(text)})
    return [(anfaenge[i], enden[min(i + 1, len(enden) - 1)]) for i in nummern]


def _nur_organnamen(dok, funde: list, kundenliste=None, immer=(), alle: bool = False) -> set:
    """Abnahme 10, A10-UE-02: id() der angehakten Namensfunde, die nur als Organe in Pflichtangaben stehen – jede Stelle
    hinter einem Organ-Etikett einer Seite mit Pflichtangabe (Amtsgericht, HRB, Sitz …), in den Folgezeilen nur unter
    einer reinen Etikettzeile („Vorstand: ⇥ Aufsichtsrat:“) oder einer offen endenden Aufzählung –, auch wo sie
    geschwärzt bleiben, weil die enge Form der Nr. 6 nicht nachweisbar ist (Scan, mehrspaltig). Sie zählen für Nr. 2
    nicht als Personenbezug (wie die lesbaren Organe, GU-06). Die Zonen bestimmt wissen_kontext.organ_zonen (dieselben
    wie für die Gesundheitsdaten): eine andere Rolle oder Anrede beendet sie; nennt die Seite außerhalb die Rolle („Für
    den Geschäftsführer ist … versichert“) oder einen Nachnamen daraus oder trägt eine Zone ein Personenmerkmal (geb.,
    Anschrift …), zählen alle Namen. Treffer der Kunden- oder Immer-Liste zählen weiter.
    Zusammenführung der Nachbesserung 11 (Strang Namen): nur Organe eines Unternehmens (A10-P05,
    wissen_kontext.organ_zonen_unternehmen); steht ein Kunde oder ein Name der Immer-Liste im Organblock – auch in
    Kurzform („Dr. R. Danner“, A10-L01: dok.organ_gesperrt, _organ_kurzform_treffer; kundenliste, immer: die des
    Laufs) –, zählen alle Namen.
    alle (G1): auch abgewählte und angebotene Stellen – für den Personenbeleg zählt jeder Namensfund."""
    from .detektoren import wissen_kontext
    if getattr(dok, "organ_gesperrt", False):
        return set()
    zonen: dict = {}
    for nr, s in enumerate(getattr(dok, "seiten", None) or ()):
        text = s.text or ""
        if not personenkontext.ORGAN_ETIKETT_RE.search(text) or not personenkontext._PFLICHTANGABE_RE.search(text):
            continue
        seitenzonen = wissen_kontext.organ_zonen_unternehmen(text)
        if seitenzonen:
            zonen[nr] = seitenzonen
    if not zonen:
        return set()
    immer_namen = _immer_namen(immer)
    if any(_organ_kurzform_treffer(dok.seiten[nr].text or "", z, kundenliste, immer_namen) for nr, z in zonen.items()):
        return set()
    aus = set()
    for f in funde:
        if f.get("kategorie") not in _PERSONEN_KATEGORIEN or _ORGAN_NIE_QUELLEN & set(f.get("quellen") or ()):
            continue
        stellen = [st for st in f.get("stellen") or () if (alle or st.get("an", True)) and "start" in st]
        if stellen and all(any(a <= st["start"] and st["ende"] <= b for a, b in zonen.get(st.get("seite"), ()))
                           for st in stellen):
            aus.add(id(f))
    return aus


def _organ_ocr_zeilen(seite) -> list | None:
    """[(start, ende)] der Zeilen der Seite (Offsets in seite.text), die die Texterkennung gelesen hat – Scan-Seite
    oder Bildbereich einer Textseite; None: die ganze Seite stammt aus der Texterkennung.

    Nachbesserung 10, Runde 2 (Torverletzung V-T6-01): Auf solchen Zeilen gibt Nr. 6 keinen Organnamen frei. Die
    enge Form ist dort nicht nachweisbar: die Texterkennung liest mehrspaltige Fußzeilen zeilenweise über die Spalten
    (die Pflichtangabe steht dann nicht mehr neben dem Etikett) und verliest Namen („Ayse Gakır“, „Joäo“) – ob
    dieselbe Person anderswo im Dokument steht, lässt sich so nicht sicher prüfen. Die Namen bleiben geschwärzt wie
    vor der Entscheidung Nr. 6 (Rücknahme einer Freigabe, nur Verschärfung)."""
    if getattr(seite, "quelle", "text") == "ocr":
        return None
    ids = {zid for b in getattr(seite, "bloecke", None) or () if getattr(b, "quelle", "text") != "text"
           for zid in getattr(b, "zeilen", ()) or ()}
    if not ids:
        return []
    return [(z.start, z.ende) for z in getattr(seite, "zeilen", None) or () if z.id in ids]


def _organ_namensteile(text: str) -> tuple:
    """({Familienname und seine Doppelnamen-Teile}, {Vornamen}) eines Namens – ohne Titel, Initialen, Namenszusätze
    und Klammerzusatz („Dr. Hans-Jürgen Meier-Lindner (Vors.)“ -> {Meier-Lindner, Meier, Lindner}, {Hans-Jürgen})."""
    woerter = []
    for w in re.sub(r"\([^)]*\)", " ", text or "").split():
        w = w.strip(".,;:'’\"„“")
        if len(w) < 2 or w.casefold() in _ORGAN_TITEL or w.casefold() in PARTIKEL or not w[0].isalpha():
            continue
        woerter.append(w)
    if not woerter:
        return set(), set()
    familie = woerter[-1]
    teile = {familie} | {t for t in familie.split("-") if len(t) >= 2}
    return teile, set(woerter[:-1])


def _organ_person_anderswo(dok, gruppe: list, spannen: list) -> bool:
    """Steht dieselbe Person irgendwo im Dokument außerhalb der gültigen Organ-Aufzählungen (spannen: global) – in
    irgendeiner Schreibweise: Familienname (auch als Teil eines Doppelnamens, im Genitiv, in Versalien, über einen
    Zeilenumbruch, hinter einer Initiale, „Nachname, Vorname“), Vorname mit der Initiale des Familiennamens („Max B.“)
    und auf OCR-Seiten bzw. im Textmodell auch leicht verlesen („Baucr“)? Ohne erkennbaren Familiennamen: ja."""
    text = dok.text

    def in_spanne(a: int, b: int) -> bool:
        return any(s <= a and b <= e for s, e in spannen)
    teile, vornamen = set(), set()
    for f in gruppe:
        for t in {f.get("text") or ""} | {st.get("text") or "" for st in f.get("stellen") or ()}:
            n, v = _organ_namensteile(t)
            teile |= n
            vornamen |= v
    if not teile:
        return True
    for teil in teile:
        for m in re.finditer(rf"(?<![^\W\d_]){re.escape(teil)}(?:s|'s|’s)?(?![^\W\d_])", text, re.IGNORECASE):
            if not in_spanne(m.start(), m.end()):
                return True
    for vorname in vornamen:
        for teil in teile:
            for m in re.finditer(rf"(?<![^\W\d_]){re.escape(vorname)}\s+{re.escape(teil[0])}\.", text, re.IGNORECASE):
                if not in_spanne(m.start(), m.end()):
                    return True
    lange = [t.casefold() for t in teile if len(t) >= _ORGAN_VERLESEN_MIN]
    if not lange:
        return False
    for nr, seite in enumerate(dok.seiten):
        if not (dok.aus_text or getattr(seite, "quelle", "text") != "text"
                or any(getattr(b, "quelle", "text") != "text" for b in getattr(seite, "bloecke", None) or ())):
            continue                                    # Textebene: keine OCR-Verleser
        basis = dok.seiten_start[nr]
        for m in re.finditer(r"[^\W\d_]{4,}", seite.text):
            w = m.group(0).casefold()
            if not m.group(0)[0].isupper() or in_spanne(basis + m.start(), basis + m.end()):
                continue
            if any(abs(len(w) - len(t)) <= 1 and w != t and _abstand(w, t, 1) <= 1 for t in lange):
                return True
    return False


def _immer_namen(immer) -> list:
    """[(Familienname, {Vornamen})] der Einträge der Immer-Liste (Klartext der Nutzerin; ohne Titel, Initialen und
    Namenszusätze; „Rolf Danner“ -> ("danner", {"rolf"}), „Danner“ -> ("danner", set()))."""
    aus = []
    for eintrag in immer or ():
        n, v = _organ_namensteile(str(eintrag or ""))
        for f in n:
            aus.append((f.casefold(), {x.casefold() for x in v}))
    return aus


def _organ_kurzform_treffer(text: str, zeilen: list, kundenliste=None, immer_namen=()) -> bool:
    """Steht in einer Organzeile (zeilen: [(start, ende)] in text) ein Kunde der Kundenliste oder ein Name der
    Immer-Liste in Kurzform (Abnahme 10, A10-L01)? Treffer ist ein Familienname der Liste mit verträglichem Vornamen
    davor – keiner (Aufzählung, Etikett), nur Titel oder Namenszusatz („Dr. Danner“, „Prof. Dr. R. Danner“), eine
    Initiale („R. Danner“; bei der Kundenliste nicht prüfbar, gilt als verträglich; bei der Immer-Liste mit dem
    Anfangsbuchstaben eines Vornamens) oder derselbe Vorname. Ein anderer Vorname („Petra Danner“ zu „Rolf Danner“)
    ist kein Treffer."""
    kl = kundenliste if callable(getattr(kundenliste, "nachname_kunden", None)) \
        and not getattr(kundenliste, "attrappe", False) else None
    if kl is None and not immer_namen:
        return False
    for zs, ze in zeilen:
        for m in re.finditer(r"[^\W\d_][\w'’\-]*", text[zs:ze]):
            w = m.group(0).strip("'’-")
            if len(w) < 2 or not w[0].isupper() or w.casefold() in _ORGAN_TITEL or w.casefold() in PARTIKEL:
                continue
            kunden = kl.nachname_kunden(w) if kl is not None else set()
            vornamen_immer = [v for f, v in immer_namen if f == w.casefold()]
            if not kunden and not vornamen_immer:
                continue
            davor = text[zs:zs + m.start()].rstrip()
            while True:                                 # Titel und Namenszusätze vor dem Namen überspringen
                t = re.search(r"(\S+)$", davor)
                if not t or t.group(1).rstrip(".").casefold() not in (_ORGAN_TITEL | PARTIKEL) \
                        and not re.fullmatch(r"(?i)(?:dipl\.-?\w*\.?|h\.\s?c\.|dr\.-?\w*\.?)", t.group(1)):
                    break
                davor = davor[:t.start()].rstrip()
            t = re.search(r"(\S+)$", davor)
            vorher = t.group(1) if t else ""
            initiale = re.fullmatch(r"([^\W\d_])\.(?:-?[^\W\d_]\.)?", vorher)
            if not vorher or vorher[-1] in ",;:·|•(/&+-–" or not vorher[0].isupper():
                return True                             # kein Vorname davor (Aufzählung, Etikett, „und“)
            if initiale:
                if kunden or any(not v or any(x[:1] == initiale.group(1).casefold() for x in v)
                                 for v in vornamen_immer):
                    return True
                continue
            if (kunden and kl.vorname_passt(kunden, vorher)) or any(
                    not v or vorher.casefold() in v for v in vornamen_immer):
                return True
    return False


def _organe_lesbar(dok, funde: list, kundenliste=None, immer=()) -> None:
    """Entscheidung Nr. 6 (eng, Nachbesserung 10): Namen von Vorstand, Aufsichtsrat und Geschäftsführung in den
    Pflichtangaben eines Unternehmens bleiben lesbar – als abgewählt angebotene Funde (HINWEIS_ORGAN, Quelle
    struktur.organ; die Nutzerin kann sie anhaken), ohne Meldung. Nur wenn ALLES gilt: jede Stelle der Person steht in
    einer Organ-Aufzählung nach personenkontext.organ_spannen (Fuß-/Kopfzone, Pflichtangabe daneben, echtes
    Organ-Etikett), nicht in einem Formularfeld, nicht in einem Nebenkanal und nicht in einer Zeile der
    Texterkennung (_organ_ocr_zeilen); kein Treffer der Kundenliste oder der Immer-Liste; dieselbe Person steht in
    keiner Schreibweise anderswo im Dokument (_organ_person_anderswo). Steht ein Treffer der Kunden- oder Immer-Liste
    selbst in einer Organzeile des Dokuments (_organ_zeilen) – auch in Kurzform („R. Danner“, „Dr. Danner“ zu „Rolf
    Danner“, _organ_kurzform_treffer; kundenliste, immer: die des Laufs) –, gibt die Regel im ganzen Dokument nichts
    frei und vermerkt das am Dokument (dok.organ_gesperrt): die Selbstkontrolle behält dann auch dort ihren Verdacht
    (Abnahme 10, A10-L01). Sonst bleibt der Name angehakt geschwärzt."""
    if getattr(dok, "nebenkanal", False):
        return
    textmodell = bool(getattr(dok, "aus_text", False))
    organ_zeilen: dict = {}                     # Zeilen mit Organ-Etikett und ihre Folgezeile, je Seite (V-NR6-01)
    spannen: dict = {}                          # freigebbare Organ-Aufzählungen
    for nr, s in enumerate(dok.seiten):
        if not personenkontext.ORGAN_ETIKETT_RE.search(s.text or ""):
            continue
        organ_zeilen[nr] = _organ_zeilen(s.text)
        roh = personenkontext.organ_spannen(s.text, seite=s, textmodell=textmodell)
        if not roh:
            continue
        ocr_zeilen = _organ_ocr_zeilen(s)
        if ocr_zeilen is None:
            continue                                    # Scan-Seite: enge Form nicht nachweisbar (V-T6-01)
        felder = [(f.start, f.ende) for f in getattr(dok, "felder", None) or ()
                  if getattr(f, "seite", None) == nr and getattr(f, "start", -1) >= 0]
        sp = [(a, b) for a, b in roh
              if not any(fa < b and a < fb for fa, fb in felder)               # Wert eines Formularfelds: nie
              and not any(za < b and a < ze for za, ze in ocr_zeilen)]          # Bildbereich der Texterkennung: nie
        if sp:
            spannen[nr] = sp
    nie = [(st["seite"], st["start"], st["ende"]) for f in funde
           if _ORGAN_NIE_QUELLEN & set(f.get("quellen") or ()) for st in f.get("stellen") or ()]
    # Nachbesserung 10, Runde 2 (Torverletzung V-NR6-01): Steht ein Kunde (Kundenliste) oder ein Wert der Immer-Liste
    # selbst in einer Organzeile, betrifft der Organblock einen Kunden – mit den übrigen Organen und der Firma ließe er
    # sich wiederfinden. Dann gibt Nr. 6 im ganzen Dokument keinen Organnamen frei (Rücknahme der Freigabe, nur
    # Verschärfung); die Kundin selbst ist ohnehin überall geschwärzt (Nr. 6 Satz 2). Abnahme 10 (A10-L01): auch in
    # Kurzform („R. Danner“ zu „Rolf Danner“), und die Selbstkontrolle behält ihren Verdacht (dok.organ_gesperrt).
    immer_namen = _immer_namen(immer) if organ_zeilen else []
    if any(a < e and s < b for n, s, e in nie for a, b in organ_zeilen.get(n, ())) or any(
            _organ_kurzform_treffer(dok.seiten[n].text or "", z, kundenliste, immer_namen)
            for n, z in organ_zeilen.items()):
        try:
            dok.organ_gesperrt = True
        except AttributeError:                          # Modell ohne eigene Attribute (Attrappe): nur nichts frei
            pass
        return
    if not spannen:
        return
    global_spannen = [(dok.global_(nr, a), dok.global_(nr, b)) for nr, sp in spannen.items() for a, b in sp]

    def im_organ(st) -> bool:
        return any(a <= st["start"] and st["ende"] <= b for a, b in spannen.get(st["seite"], ()))

    personen: dict = {}
    for f in funde:
        if f.get("kategorie") == "namen" and f.get("stellen"):
            personen.setdefault(f.get("ersatz") or f.get("text"), []).append(f)
    for gruppe in personen.values():
        stellen = [st for f in gruppe for st in f["stellen"]]
        if not stellen or not all(im_organ(st) for st in stellen):
            continue
        if any(_ORGAN_NIE_QUELLEN & set(f.get("quellen") or ()) for f in gruppe) or any(
                n == st["seite"] and a < st["ende"] and st["start"] < b for n, a, b in nie for st in stellen):
            continue                                    # Kundenliste bzw. Immer-Liste: nie lesbar
        if _organ_person_anderswo(dok, gruppe, global_spannen):
            continue                                    # dieselbe Person auch anderswo: überall geschwärzt
        for f in gruppe:
            for st in f["stellen"]:
                st["an"] = False
            f["hinweis"] = _hinweise_verbinden(HINWEIS_ORGAN, f.get("hinweis"))
            f["quellen"] = sorted(set(f.get("quellen") or ()) | {QUELLE_ORGAN})


# ----------------------------------------------------------------------
# Weitere Vorkommen auf OCR-Seiten: leicht verlesene Werte
# ----------------------------------------------------------------------
AEHNLICH_MIN_ZEICHEN = 8         # nur Werte ab 8 Zeichen
AEHNLICH_TEILER = 7              # Editierabstand höchstens Länge/7 ('Birkanallea 40' für 'Birkenallee 40')
QUELLE_AEHNLICH = "weitergabe.aehnlich"
_RANDZEICHEN = ".,;:!?()[]{}<>\"'„“‚‘«»"


def _abstand(a: str, b: str, grenze: int) -> int:
    """Editierabstand (Levenshtein); grenze + 1, sobald er sicher größer als grenze ist."""
    if abs(len(a) - len(b)) > grenze:
        return grenze + 1
    vorher = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        jetzt = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            jetzt[j] = min(vorher[j] + 1, jetzt[j - 1] + 1, vorher[j - 1] + (ca != cb))
        if min(jetzt) > grenze:
            return grenze + 1
        vorher = jetzt
    return vorher[-1]


def _ocr_zeilen(dok):
    """(start, ende) im Dokumenttext aller Zeilen, die die OCR gelesen hat (Scan-Seiten und Bildbereiche)."""
    for nr, seite in enumerate(dok.seiten):
        ids = {zid for b in seite.bloecke if b.quelle != "text" for zid in b.zeilen}
        if not ids:
            continue
        basis = dok.seiten_start[nr]
        for z in seite.zeilen:
            if z.id in ids and z.ende > z.start:
                yield basis + z.start, basis + z.ende


def _aehnliche_stellen(dok, werte) -> dict:
    """Weitere Vorkommen bestätigter Werte in OCR-Zeilen, die die OCR leicht verlesen hat: gleiche Wortzahl, gleiche
    Ziffern, mindestens AEHNLICH_MIN_ZEICHEN Zeichen, Editierabstand höchstens Länge/AEHNLICH_TEILER (ohne Groß-/
    Kleinschreibung). Nur Werte mit Buchstaben und mindestens zwei Wörtern (oder E-Mail-Adressen): ein einzelnes
    Wort liegt zu oft nah an einem gewöhnlichen Wort („Schreiber“/„Schreiben“). werte: [(Schlüssel, Text)];
    Rückgabe {Schlüssel: [(start, ende)]}."""
    vorbereitet = []
    for schl, wert in werte:
        norm = " ".join(str(wert).split())
        grenze = len(norm) // AEHNLICH_TEILER
        anzahl = norm.count(" ") + 1
        if (len(norm) < AEHNLICH_MIN_ZEICHEN or grenze < 1 or sum(c.isalpha() for c in norm) < 4
                or (anzahl < 2 and "@" not in norm)):
            continue
        vorbereitet.append((schl, norm.casefold(), anzahl, re.sub(r"\D", "", norm), grenze))
    aus: dict = {}
    if not vorbereitet:
        return aus
    text = dok.text
    for zs, ze in _ocr_zeilen(dok):
        woerter = [(zs + m.start(), zs + m.end()) for m in re.finditer(r"\S+", text[zs:ze])]
        for schl, norm, anzahl, ziffern, grenze in vorbereitet:
            for i in range(len(woerter) - anzahl + 1):
                s, e = woerter[i][0], woerter[i + anzahl - 1][1]
                while s < e and text[s] in _RANDZEICHEN:
                    s += 1
                while e > s and text[e - 1] in _RANDZEICHEN:
                    e -= 1
                kandidat = " ".join(text[s:e].split()).casefold()
                if norm in kandidat or abs(len(kandidat) - len(norm)) > grenze:
                    continue                  # genaue Vorkommen findet schon die Ganzwort-Suche
                if re.sub(r"\D", "", kandidat) != ziffern:
                    continue
                if _abstand(kandidat, norm, grenze) <= grenze:
                    aus.setdefault(schl, []).append((s, e))
    return aus


def _analysiere_dokument(dok, aktive, whitelist, immer_schwaerzen, profil="hoch", kundenliste=None,
                         lauf=None, hinweise=None, warnungen=None, meldungen=None, angebote=True,
                         abbruch=None) -> list:
    """Kern der Analyse auf einem Seitenmodell. Liefert die Funde (Format v2).

    Hinweis-Kategorien der Schutzstufe (Gesundheitsdaten in „hoch“/„ausgewogen“, sofern nicht selbst angehakt)
    werden mit erkannt, ihre Funde aber nur angeboten: alle Stellen an: False, Hinweis HINWEIS_GESUNDHEIT und
    eine Meldung GESUNDHEITSDATEN je Dokument – vorsichtiger („möglicherweise“, HINWEIS_GESUNDHEIT_VERMUTET), wenn
    alle nur auf allgemeinen Fachbegriffen beruhen und das Dokument keine Person nennt (Tarifübersicht). In
    „maximal“ sind sie aktiv und werden normal geschwärzt – getrennt zusammengeführt, damit ein Name darin seine
    eigene Stelle behält.
    angebote=False (reine Text-Schnittstelle ohne Schutzstufe): nur die aktiven Kategorien, nichts angeboten.
    abbruch (threading.Event): zwischen den Erkennungsregeln gesetzt -> Abgebrochen (V-T8-01)."""
    hinweise = [] if hinweise is None else hinweise
    text = dok.text
    aktive = set(aktive)
    nur_hinweis = hinweis_kategorien(profil, aktive) if angebote else set()
    kontext = Kontext(aktive | nur_hinweis, profil, whitelist, immer_schwaerzen, wissen=_wissen_modul(),
                      kundenliste=kundenliste, lauf=lauf)
    fehler: list = []
    treffer = detektoren.alle_treffer(dok, kontext, fehler, abbruch=abbruch)
    treffer = _kammfelder.ohne_personenbezug(dok, treffer)     # Kammfeld-Werte ohne Personenbezug (Scans)
    for f in list(detektoren.LADEFEHLER) + fehler:
        _melde(meldungen, warnungen, "warnung", "ERKENNUNG_FEHLER",
               f"{f} – diese Regel hat nichts erkannt, Ergebnis bitte besonders sorgfältig prüfen!")

    # 1) NIE-Liste: Treffer in einer Schutzhülle entfallen (IMMER-Begriffe nicht); Namens-Treffer, die nur aus
    #    Diagnosen/Medikamenten bestehen, sind Fehltreffer (_gesundheitsbegriff_als_name)
    nie = _NieHuellen(dok, whitelist)
    behalten = []
    frei_spannen = set()
    nie_person = False                    # G1: eine Person, die nur die NIE-Liste freigab, nennt das Dokument trotzdem
    titel = []                            # (start, ende, Quelle, Sicherheit): Titel ohne Namen, keine Person
    for t in treffer:
        if t.kategorie != "begriff" and nie.umhuellt(t.start, t.ende):
            frei_spannen.add((t.start, t.ende))
            nie_person = nie_person or t.kategorie in _PERSONEN_KATEGORIEN
            continue
        if _gesundheitsbegriff_als_name(kontext.wissen, text, t):
            continue
        if t.kategorie == "namen" and _nur_titel(text[t.start:t.ende], kontext.wissen):
            titel.append((t.start, t.ende, t.quelle, t.sicherheit))
            continue
        behalten.append(t)
    if "namen" in aktive:
        titel += [(s, e, "struktur.formularfeld.titel", 0.8) for s, e in _titel_felder(dok, kontext.wissen)
                  if not nie.umhuellt(s, e)]
    freigegeben: dict = {}
    weitestes = -1
    for s, e in sorted(frei_spannen, key=lambda x: (x[0], -x[1])):
        if e <= weitestes:
            continue                  # Bruchstück einer freigegebenen Nummer: nicht eigens melden
        weitestes = e
        freigegeben.setdefault(_normalisiert(text[s:e]), None)
    for t in freigegeben:
        _melde(meldungen, hinweise, "hinweis", "NIE_FREIGABE", f"Durch NIE-Liste freigegeben: {t}")

    # 2) Personen und Pseudonyme aus den Namens-Treffern – ein bloßes KI-Angebot ist kein Beleg einer Person
    #    (Nachbesserung 11, OB-1: als Variante einer Person verdrängte es den Namensbestandteil der Regeln, „Anton Vogel“ ⏎
    #    „Vogel“ allein blieb lesbar)
    namen_treffer = sorted((t for t in behalten if t.kategorie == "namen" and t.quelle != _QUELLE_KI_ANGEBOT),
                           key=lambda t: t.start)
    roh_schluessel = {}
    for t in namen_treffer:
        roh_schluessel.setdefault(fund_schluessel(text[t.start:t.ende], "name"), t)

    def namensschluessel(k: str) -> str:
        if k.endswith("s") and k[:-1] in roh_schluessel:      # Genitiv -> Grundform
            return k[:-1]
        return k
    varianten, gesehen_var = [], set()
    for t in namen_treffer:
        k = namensschluessel(fund_schluessel(text[t.start:t.ende], "name"))
        if k and k not in gesehen_var:
            gesehen_var.add(k)
            varianten.append((k, text[t.start:t.ende], t.start, t.gruppe))
        elif k and t.gruppe:
            for i, v in enumerate(varianten):
                if v[0] == k and v[3] is None:
                    varianten[i] = (v[0], v[1], v[2], t.gruppe)
    personen = _Personen(varianten)
    # kleingeschriebene Wörter des Texts (Beleg für Mehrdeutigkeit) – ohne E-Mail-Adressen und URLs, dort ist
    # alles klein ("a.krause@…" macht "Krause" nicht mehrdeutig)
    kleinwoerter = set(_KLEINWORT_RE.findall(_ADRESSE_RE.sub(" ", text))) if namen_treffer else set()
    wissen = kontext.wissen

    def mehrdeutig(wort: str) -> bool:
        w = wort.casefold()
        if w in kleinwoerter or w in _ALLERWELTS_NAMEN:
            return True
        liste = getattr(wissen, "ALLERWELTSWOERTER", None) if wissen is not None else None
        return bool(liste) and w in liste

    # Geburtsnamen, die zugleich Ort oder Wort sind ("geb. Deutsch", "geb. Mainzer") und nur die Regel "geb." gefunden
    # hat: weitergegeben nur in Personenkontext (Befund 13 der Gegenprüfung 4d: "Korrespondenzsprache: Deutsch")
    quellen_je_name: dict = {}
    text_je_name: dict = {}
    for t in namen_treffer:
        k = namensschluessel(fund_schluessel(text[t.start:t.ende], "name"))
        quellen_je_name.setdefault(k, set()).add(t.quelle)
        text_je_name.setdefault(k, text[t.start:t.ende])
    geb_stellen = {(t.start, t.ende) for t in namen_treffer if t.quelle == GEBURTSNAME_QUELLE}
    mehrdeutige_geb = {k for k, q in quellen_je_name.items() if q == {GEBURTSNAME_QUELLE}
                       and _mehrdeutiger_geburtsname(text_je_name[k], q)}

    def ausschluss(s: int, e: int, wort: str):
        """Weitergabe eines einzelnen Namensworts: nicht als Teil eines fremden Bindestrich-Worts
        ("Kraftfahrt" in "Kraftfahrt-Versicherung"); mehrdeutige Wörter nicht am Satzanfang ohne
        Personenkontext; ein mehrdeutiger Geburtsname nur in Personenkontext. Liefert den Grund des Ausschlusses
        oder None."""
        if mehrdeutige_geb and (s, e) not in geb_stellen and \
                namensschluessel(fund_schluessel(wort, "name")) in mehrdeutige_geb and \
                not _personenkontext(text, s, e, personen.namensteile):
            return GRUND_GEBURTSNAME_MEHRDEUTIG
        kompositum = _bindestrich_wort(text, s, e)
        if kompositum is not None:
            andere = [p for p in kompositum.split("-") if p and _schluessel(p) != _schluessel(wort)]
            if (fund_schluessel(kompositum, "name") not in personen.zuordnung
                    and not any(_schluessel(p) in personen.namensteile for p in andere)):
                return GRUND_KOMPOSITUM
        if personenkontext.kalenderwort_als_datum(text, s, e):
            # Familienname "Freitag": "Rückruf am Freitag, 12.03." ist ein Tag – außer mit Personenkontext in derselben
            # Zeile ("Herrn Freitag am Montag"); die Zeile davor ("Frau Freitag," ⏎ "Freitag, den 14.03.") zählt nicht
            za = text.rfind("\n", 0, s) + 1
            ze = text.find("\n", e)
            zeile = text[za:ze if ze >= 0 else len(text)]
            if not _personenkontext(zeile, s - za, e - za, personen.namensteile):
                return GRUND_KALENDERWORT
        if not mehrdeutig(wort):
            return None
        if not _satzanfang(text, s) or _personenkontext(text, s, e, personen.namensteile):
            return None
        return GRUND_SATZANFANG

    # 3) Kandidaten: Detektor-Treffer, Weitergabe, Namensbestandteile
    kandidaten = []
    schluessel_je_treffer = {}
    for t in behalten:
        modus = modus_fuer(t.kategorie)
        roh = text[t.start:t.ende]
        k = fund_schluessel(roh, modus)
        if not k:
            continue
        if t.kategorie != "namen" and t.gruppe:
            # Bruchstück eines über zwei Zeilen umbrochenen Werts (Tabellenzelle: "Am Gänsbichl" ⏎ "4,"): ein Fund
            # des ganzen Werts; das Bruchstück selbst wird nicht weitergegeben – die Hausnummer "4" oder der Ort
            # allein stünden sonst überall im Dokument
            schl = (t.kategorie, fund_schluessel(t.gruppe, modus) or k)
            kandidaten.append(_Kandidat(t.start, t.ende, t.kategorie, schl, t.quelle, t.sicherheit, 0))
            continue
        if t.kategorie == "namen":
            k = namensschluessel(k)
        schl = (t.kategorie, k)
        schluessel_je_treffer[(t.kategorie, roh)] = schl
        kandidaten.append(_Kandidat(t.start, t.ende, t.kategorie, schl, t.quelle, t.sicherheit, 0))
    gesucht: dict = {}                     # (Kategorie, Text) -> Sicherheit
    for t in behalten:
        roh = text[t.start:t.ende]
        if (t.kategorie, roh) in schluessel_je_treffer:
            gesucht[(t.kategorie, roh)] = max(gesucht.get((t.kategorie, roh), 0.0), t.sicherheit)
    nach_modus: dict = {}
    for kategorie, roh in gesucht:
        nach_modus.setdefault(modus_fuer(kategorie), []).append(roh)
    vorkommen = {modus: ganzwort_stellen_viele(dok, texte, modus) for modus, texte in nach_modus.items()}
    ausgelassen = []                        # (start, ende, Fund-Schlüssel, Grund)
    for (kategorie, roh), sicherheit in gesucht.items():
        modus = modus_fuer(kategorie)
        schl = schluessel_je_treffer[(kategorie, roh)]
        einzelwort = modus == "name" and len(roh.split()) == 1 and "," not in roh
        kurz = _kartenpruefnummer(kategorie, roh) and any(
            _kartenpruefnummer(kategorie, roh, text[max(0, t.start - 40):t.start]) for t in behalten
            if t.kategorie == kategorie and text[t.start:t.ende] == roh)
        nur_etikett = _nur_am_etikett(kategorie, roh)
        for s, e in vorkommen[modus].get(roh, ()):
            if kategorie != "begriff" and nie.umhuellt(s, e):
                ausgelassen.append((s, e, schl, GRUND_NIE))
                continue
            if (kurz or nur_etikett) and not (nur_etikett and not kurz and _kurzwert_im_kontext(kategorie, text, s, e)):
                # Kartenprüfnummer, PIN, Kirchensteuermerkmal: nur hinter ihrem Etikett (Detektor-Treffer); gleiche
                # Zeichen anderswo bleiben als abgewählte Stelle bekannt – die Selbstkontrolle meldet sie dann nicht
                # als Rest; ein kurzer Ort bzw. eine Hausnummer im Ortskontext wird weitergegeben (A5-04)
                ausgelassen.append((s, e, schl, GRUND_KARTENPRUEFNUMMER if kurz else GRUND_NUR_ETIKETT))
                continue
            grund = ausschluss(s, e, roh) if einzelwort else None
            if grund:
                ausgelassen.append((s, e, schl, grund))
                continue
            kandidaten.append(_Kandidat(s, e, kategorie, schl, "weitergabe", sicherheit, 1))
    # Auf OCR-Seiten auch leicht verlesene Vorkommen ('Birkanallea 40' für 'Birkenallee 40')
    aehnlich = _aehnliche_stellen(dok, [((kategorie, roh), roh) for kategorie, roh in gesucht
                                        if not _kartenpruefnummer(kategorie, roh)
                                        and not _nur_am_etikett(kategorie, roh)])
    for (kategorie, roh), spannen in aehnlich.items():
        for s, e in spannen:
            if kategorie == "begriff" or not nie.umhuellt(s, e):
                kandidaten.append(_Kandidat(s, e, kategorie, schluessel_je_treffer[(kategorie, roh)], QUELLE_AEHNLICH,
                                            gesucht[(kategorie, roh)], 1))
    if "namen" in set(aktive) and personen.bestandteile:
        teile = ganzwort_stellen_viele(dok, [teil for teil, _ in personen.bestandteile], "name")
        for teil, tkey in personen.bestandteile:
            for s, e in teile.get(teil, ()):
                grund = GRUND_NIE if nie.umhuellt(s, e) else ausschluss(s, e, teil)
                if grund:
                    ausgelassen.append((s, e, ("namen", tkey), grund))
                    continue
                kandidaten.append(_Kandidat(s, e, "namen", ("namen", tkey), "bestandteil", 0.5, 2))
    # Titel ohne Namen: nur die eigene Stelle; dieselbe Zeichenfolge anderswo gehört zu anderen Personen und bleibt
    # (als abgewählte Stelle, damit die Selbstkontrolle sie nicht als Rest meldet)
    for s, e, quelle, sicherheit in titel:
        schl = ("namen", _TITEL_SCHLUESSEL + fund_schluessel(text[s:e], "begriff"))
        kandidaten.append(_Kandidat(s, e, "namen", schl, quelle, sicherheit, 0))
        for s2, e2 in ganzwort_stellen(dok, text[s:e], "begriff"):
            if (s2, e2) != (s, e):
                ausgelassen.append((s2, e2, schl, GRUND_TITEL))

    # 4) Überlappende Stellen zusammenführen – Gesundheits- und Hinweis-Kategorien getrennt (siehe
    #    Moduldokumentation): auch eine angehakte Diagnose („maximal“) schluckt keinen Namen, sonst bliebe er nach
    #    dem Abwählen der Diagnose ohne eigene Stelle und ohne Warnung lesbar. Ebenso behält ein Name in einer
    #    anderen Stelle (Arbeitgeber „Meier Bau GmbH“, Ort in „99423 Weimar“) seine eigene Stelle: wählt die Nutzerin
    #    die größere Stelle ab, bleibt der Name trotzdem nie lesbar.
    getrennt = nur_hinweis | (aktive & _gesundheit_kategorien())
    # Nachbesserung 11 (OB-1, Obermenge durch Bauart): die Regeln bilden ihre Stellen wie ohne KI, ein KI-Fund ergänzt nur.
    # Ein Schlüssel mit Beleg der Regeln (Treffer einer Regel, Namensbestandteil, Titel) behält alle seine Kandidaten –
    # auch Weitergabe und KI-Treffer desselben Werts – in den Stellen der Regeln (bei Schlüsselgleichheit gewinnt der Fund
    # der Regeln, angehakt). Schlüssel nur der KI werden je für sich zusammengeführt und liegen nur dort, wo keine Stelle
    # der Regeln sie ganz deckt: passende KI-Funde (angehakt) und bloße KI-Angebote (unpassende Gestalt: ganzer Satz, ganze
    # Seite, Hauptwort, Alltagswort; V-T8-03/04, nur angeboten). So verlängert, verdrängt, verkürzt oder wählt kein KI-Fund
    # eine Stelle der Regeln ab – vorher schluckte ein angebotener Satz die Weitergabe-Stelle eines Namens (lesbar), und
    # ein KI-Fund mit Etikett („Kennzeichen LA-QS 123“) änderte den Text eines Funds der Regeln für die Weitergabe.
    regel_schluessel = {k.schluessel for k in kandidaten
                        if k.quelle not in (_QUELLE_KI, _QUELLE_KI_ANGEBOT) and k.quelle not in _NEUTRALE_QUELLEN}
    passend_schluessel = {k.schluessel for k in kandidaten if k.quelle == _QUELLE_KI} - regel_schluessel
    angebot_schluessel = ({k.schluessel for k in kandidaten if k.quelle == _QUELLE_KI_ANGEBOT}
                          - regel_schluessel - passend_schluessel)
    ki_angebot = [k for k in kandidaten if k.schluessel in angebot_schluessel]
    ki_passend = [k for k in kandidaten if k.schluessel in passend_schluessel and k.kategorie not in getrennt]
    if ki_angebot or ki_passend:
        kandidaten = [k for k in kandidaten if k.schluessel not in angebot_schluessel
                      and not (k.schluessel in passend_schluessel and k.kategorie not in getrennt)]
    stellen = _zusammenfuehren([k for k in kandidaten if k.kategorie not in getrennt])
    if ki_passend:
        regel_belegt = sorted((s, e) for s, e, *_ in stellen)        # zusammengeführt: ohne Überlappung
        regel_anfaenge = [b[0] for b in regel_belegt]
        for st in _zusammenfuehren(ki_passend):
            i = bisect_right(regel_anfaenge, st[0])
            if not (i and regel_belegt[i - 1][1] >= st[1]):
                stellen.append(st)                                # ganz in einer Stelle der Regeln: schon geschwärzt
    stellen += _eingebettete_namen(stellen, [k for k in kandidaten + ki_passend if k.kategorie == "namen"],
                                   personen.zuordnung)
    belegte = sorted((s, e) for s, e, *_ in stellen)         # Stellen, die angehakt geschwärzt werden
    anfaenge = [b[0] for b in belegte]
    max_ende, m = [], -1
    for _, e1 in belegte:
        m = max(m, e1)
        max_ende.append(m)
    if getrennt:
        for st in _zusammenfuehren([k for k in kandidaten if k.kategorie in getrennt], angehakt=aktive):
            i = bisect_right(anfaenge, st[0])
            if i and belegte[i - 1][1] >= st[1]:
                continue                  # ganz in einer angehakten Stelle: wird ohnehin geschwärzt
            stellen.append(st)
    for st in _zusammenfuehren(ki_angebot) if ki_angebot else ():
        i = bisect_right(anfaenge, st[0])
        if not (i and belegte[i - 1][1] >= st[1]):
            stellen.append(st)

    # 5) Funde
    je_fund: dict = {}
    gesundheit_arten = getattr(dok, _GESUNDHEIT_ARTEN, None)
    gesundheit_kontext = getattr(dok, _GESUNDHEIT_KONTEXT, None) or frozenset()
    for s, e, schl, kategorie, quellen, sicherheit, arten, eigene in stellen:
        eintrag = je_fund.setdefault(schl, {"stellen": [], "quellen": set(), "sicherheit": 0.0, "arten": set(),
                                            "kategorie": kategorie, "eigene": set(), "klassen": set()})
        eintrag["stellen"].append((s, e))
        eintrag["quellen"] |= quellen
        eintrag["sicherheit"] = max(eintrag["sicherheit"], sicherheit)
        eintrag["arten"] |= arten
        eintrag["eigene"] |= eigene
        if _ist_gesundheit(kategorie):
            eintrag["klassen"].add(_gesundheit_klasse(eigene, gesundheit_arten, kategorie, s, e, gesundheit_kontext))
    aus_je_fund: dict = {}
    if ausgelassen:
        gesehen_aus = set()
        for s, e, schl, grund in sorted(ausgelassen, key=lambda a: (a[0], a[1])):
            if schl not in je_fund or (s, e) in gesehen_aus:
                continue
            i = bisect_right(anfaenge, e - 1)
            if i and max_ende[i - 1] > s:
                continue                      # liegt in einer Stelle, die ohnehin geschwärzt wird
            gesehen_aus.add((s, e))
            aus_je_fund.setdefault(schl, []).append((s, e, grund))
    funde = []
    reihenfolge = [schl[1] for schl, eintrag in sorted(je_fund.items(), key=lambda x: x[1]["stellen"][0])
                   if eintrag["kategorie"] == "namen" and not schl[1].startswith(_TITEL_SCHLUESSEL)]
    # nur angebotene KI-Namen (V-T8-03: Hauptwort statt Name, ganzer Satz) bekommen ihre Buchstaben hinter allen
    # anderen – ein nicht geschwärztes Wort verschiebt so nicht die Buchstaben der geschwärzten Namen (q11b „alltag“)
    ki_nur = {schl[1] for schl, eintrag in je_fund.items() if eintrag["kategorie"] == "namen" and profil != "maximal"
              and schl in angebot_schluessel and eintrag["eigene"] - _NEUTRALE_QUELLEN == {_QUELLE_KI_ANGEBOT}}
    namens_ersatz = personen.pseudonyme([k for k in reihenfolge if k not in ki_nur])
    if ki_nur:
        je_person = {personen.zuordnung.get(k): v for k, v in namens_ersatz.items() if personen.zuordnung.get(k)}
        belegt = set(namens_ersatz.values())
        for k in reihenfolge:
            if k not in ki_nur or k in namens_ersatz:
                continue
            person = personen.zuordnung.get(k)
            if person is not None and person in je_person:
                namens_ersatz[k] = je_person[person]
                continue
            i = 0
            while _pseudonym(i) in belegt:
                i += 1
            namens_ersatz[k] = _pseudonym(i)
            belegt.add(namens_ersatz[k])
            if person is not None:
                je_person[person] = namens_ersatz[k]
    angeboten = set()                       # Kategorien nur angebotener Funde (Hinweis-Kategorien)
    # Schutzstufe „hoch“: Gesundheitsdaten angehakt, nur vermutete Fachbegriffe ohne Personenbezug im Dokument und
    # Fachbegriffe in allgemeinem Zusammenhang bleiben angeboten (Option gesundheit_vermutet_anbieten; Entscheidung
    # des Maklers vom 27.11.; Gegenprüfung GU-05 bis GU-09) – eingeordnet nach den Organen (_gesundheit_einordnen)
    vermutet_anbieten = _muster.option(profil, "gesundheit_vermutet_anbieten")
    for schl, eintrag in je_fund.items():
        kategorie = eintrag["kategorie"]
        hinweis = None
        if kategorie == "namen" and schl[1].startswith(_TITEL_SCHLUESSEL):
            anzeige, ersatz, hinweis = ANZEIGE_TITEL, PLATZHALTER_TITEL, HINWEIS_TITEL   # keine Person
        elif kategorie == "namen":
            nur_bestandteil = eintrag["arten"] <= {2}
            anzeige = ANZEIGE_BESTANDTEIL if nur_bestandteil else ANZEIGE_NAME
            ersatz = namens_ersatz[schl[1]]
            if nur_bestandteil:
                hinweis = HINWEIS_BESTANDTEIL
        else:
            anzeige = _anzeige(kategorie)
            ersatz = _platzhalter(kategorie)
        nur_angeboten = kategorie in nur_hinweis
        # KI-Fund mit unpassender Gestalt (V-T8-03): nur angeboten – außer in „maximal“ (dort wird alles geschwärzt) und
        # außer der Schlüssel hat einen Beleg der Regeln oder einen passenden KI-Fund (OB-1: dann gewinnt dieser)
        ki_angeboten = profil != "maximal" and schl in angebot_schluessel \
            and eintrag["eigene"] - _NEUTRALE_QUELLEN == {_QUELLE_KI_ANGEBOT}
        if ki_angeboten:
            hinweis = _hinweise_verbinden(HINWEIS_KI_ANGEBOT, hinweis)
        gesund = _ist_gesundheit(kategorie)
        klasse = _fund_klasse(eintrag["klassen"]) if gesund else None
        vermutet = nur_angeboten and gesund and klasse != "sicher"
        if nur_angeboten and not gesund:
            angeboten.add(kategorie)
        hinweis = _hinweise_verbinden(_angebots_hinweis(kategorie, vermutet) if nur_angeboten else None, hinweis,
                                      *_quellen_hinweise(eintrag["eigene"]))
        funde.append(_fund_bauen(dok, schl, kategorie, sorted(eintrag["stellen"]), eintrag["quellen"],
                                 eintrag["sicherheit"], anzeige, ersatz, hinweis, aus_je_fund.get(schl, ()),
                                 an=not (nur_angeboten or ki_angeboten)))
        if gesund:
            funde[-1]["_klasse"] = klasse
            funde[-1]["_nur_ohne"] = eintrag["klassen"] - {"neutral"} == {"ohne"}
    if angebote:
        _organe_lesbar(dok, funde, kundenliste, immer_schwaerzen)   # Entscheidung Nr. 6: Organe lesbar – vor dem
        #                                              Personenbezug der Gesundheitsdaten (Organe zählen nicht, GU-06)
    # G1: hängt die Einordnung am Personenbezug (vermutet oder nur mangels Person allgemein), zählt jede Person, die
    # irgendein Detektor fand – ohne Organnamen eines Unternehmens (Nr. 6 eng) –, sonst das Rückfallnetz
    gesund_funde = any("_klasse" in f for f in funde)
    abhaengig = any(f.get("_klasse") in ("vermutet", _KLASSE_KONTEXT) for f in funde)
    funde, gesund_angeboten, sicher_angeboten, vermutet_beispiel, person_genannt = _gesundheit_einordnen(
        funde, vermutet_anbieten, bool(getattr(dok, _GESUNDHEIT_PERSON, False)),
        _nur_organnamen(dok, funde, kundenliste, immer_schwaerzen) if angebote else set(),
        organe=_nur_organnamen(dok, funde, kundenliste, immer_schwaerzen, alle=True) if angebote and gesund_funde
        else frozenset(), nie_person=nie_person, rueckfall=(lambda: _person_im_text(dok)) if abhaengig else None)
    angeboten |= gesund_angeboten
    if angebote:
        funde += _firmenanschriften(dok, funde, aktive)

    def erste_stelle(f):
        """Erste angehakte Stelle; bei nur angebotenen Funden die erste Stelle überhaupt (Dokumentreihenfolge)."""
        st = next((st for st in f["stellen"] if st.get("an", True)), None) or next(iter(f["stellen"]), None)
        return (st["seite"], st["start"]) if st else (0, 0)
    funde.sort(key=erste_stelle)
    for i, f in enumerate(funde, 1):
        f["id"] = f"f{i}"
    gesundheit = {k for k in angeboten if _ist_gesundheit(k)}
    if gesundheit:
        beispiel = None if sicher_angeboten or vermutet_beispiel is None else vermutet_beispiel
        _melde(meldungen, hinweise, "hinweis", "GESUNDHEITSDATEN", _gesundheit_meldungstext(gesundheit, beispiel,
                                                                                           person_genannt))
    if any(_ist_religion(k) for k in angeboten):
        _melde(meldungen, hinweise, "hinweis", "RELIGION", MELDUNG_RELIGION)
    return funde


def _person_im_text(dok) -> bool:
    """G1-Rückfallnetz: nennt der Text des Dokuments eine Person (wissen_kontext.person_im_text) – oder steht darin ein
    Wort, das ein Name sein kann, auch ohne Auslöser (namenswort_im_text, V-TW5-03)? Im Fehlerfall ja."""
    from .detektoren import wissen_kontext
    try:
        text = dok.text or ""
        return wissen_kontext.person_im_text(text) or wissen_kontext.namenswort_im_text(text)
    except Exception:  # im Zweifel eine Person: die Begriffe bleiben geschwärzt
        return True


def _personenfund(f: dict, organe) -> bool:
    """G1: belegt der Fund eine Person? Jeder Fund einer Personen-Kategorie jeder Quelle, angehakt, abgewählt oder nur
    angeboten (KI-Angebot, Namensbestandteil, Titel) – außer Organnamen eines Unternehmens (Nr. 6 eng: lesbar gelassen
    oder nur in dessen Organzonen, organe: id() aus _nur_organnamen(alle=True)).
    Nachbesserung 11, Runde 5 (V-TW5-03): auch eine E-Mail-Adresse, die nicht POSITIV ein Funktionspostfach ist
    („a.wimbauer@posteo.de“ nennt eine Person; „info@…“, „kundenservice.kfz@…“ nicht – _funktionspostfach)."""
    if f.get("kategorie") == "email":
        return not _funktionspostfach(f.get("text") or "")
    return f.get("kategorie") in _PERSONEN_KATEGORIEN and id(f) not in organe \
        and QUELLE_ORGAN not in (f.get("quellen") or ())


_EMAIL_AT_RE = re.compile(r"[ \t]*(?:@|[(\[{][ \t]*at[ \t]*[)\]}]|[ \t]at[ \t])[ \t]*", re.IGNORECASE)


def _funktionspostfach(adresse: str) -> bool:
    """V-TW5-03: ist der lokale Teil der E-Mail-Adresse POSITIV ein Funktionspostfach – jeder seiner Teile (getrennt an
    Punkt, Binde- oder Unterstrich, Plus; Ziffern zählen nicht) steht in der geschlossenen Liste der Restrisiko-Prüfung
    (restrisiko._FUNKTIONSPOSTFAECHER: info, service, schaden, kfz …)? Sonst nennt die Adresse eine Person."""
    from . import restrisiko
    liste = restrisiko._FUNKTIONSPOSTFAECHER
    kern = re.sub(r"\d+", "", _EMAIL_AT_RE.split(adresse.strip().casefold(), 1)[0]).strip("._-+")
    teile = [t for t in re.split(r"[._\-+]+", kern) if t]
    return kern in liste or (bool(teile) and all(t in liste for t in teile))   # „no-reply“ ganz oder je Teil


def _gesundheit_einordnen(funde: list, vermutet_anbieten: bool, person_text: bool = False,
                          nur_organe: set = frozenset(), organe=frozenset(), nie_person: bool = False,
                          rueckfall=None) -> tuple:
    """Gesundheitsfunde nach dem Personenbezug des Dokuments einordnen (angehakte Funde von Personen-Kategorien;
    Organe in Pflichtangaben sind schon abgewählt und zählen nicht – GU-06):
    - Fachbegriffe ganz ohne Zusammenhang (Klasse „ohne“) nur mit Personenbezug, sonst verworfen (GP-V02);
      Personenbezug ist auch hier jede Person, die das Dokument nennt – ein angehakter Personen-Fund oder eine Person
      laut Detektor (person_text), auch wenn die Namenserkennung den Namen nicht kennt („Mitglied Hinterstoißer“ ⏎
      „Ihr Tarif erstattet Logopädie …“: angeboten wie in 0.9.1, nicht verworfen – Nachbesserung 11, Runde 2);
    - „Hoch“ (vermutet_anbieten): allgemeiner Zusammenhang und Begriffe ohne Zusammenhang immer, vermutete ohne
      Personenbezug angeboten statt geschwärzt; sichere und mit Personenbezug vermutete bleiben angehakt;
    - nur angebotene vermutete Funde („Ausgewogen“) gelten mit Personenbezug als sichere Gesundheitsdaten;
    - Namen, die nur als Organe in Pflichtangaben stehen (nur_organe: id() aus _nur_organnamen), zählen nicht als
      Personenbezug, auch wenn sie geschwärzt bleiben (Abnahme 10, A10-UE-02);
    - nennt das Dokument eine Person (angehakter Personen-Fund oder person_text: der Detektor sah eine Personenzeile,
      ein Personenetikett oder einen Namen), sagt kein Hinweis „ohne Bezug zu einer Person“ (Abnahme 10, A10-P01).
    Nachbesserung 11, Runde 3 (G1, Grundsatz statt Einzelformen): ein Fachbegriff gilt nur dann als allgemein ohne
    Personenbezug (Ausnahme Nr. 2, angeboten), wenn das Dokument NACHWEISLICH keine Person nennt. Personenbeleg (belegt)
    ist jeder Fund einer Personen-Kategorie irgendeines Detektors, auch abgewählt oder nur angeboten (_personenfund;
    ohne Organnamen eines Unternehmens, organe), eine von der NIE-Liste freigegebene Person (nie_person) und – als
    Rückfallnetz, nur wenn sonst nichts belegt – eine Anrede, ein Gruß-, Rollen- oder Etikettwort vor einem Wort, das
    ein Name sein kann (rueckfall: wissen_kontext.person_im_text). Mit Beleg werden Stellen, die nur mangels Person
    „allgemein“ sind (_KLASSE_KONTEXT: Tarif-, Leistungs-, Bedingungs-, PIB-, Schulungstext, Fragetext mit „nein“,
    Briefkopf; seit Runde 4 auch ein Code in Klammern ohne Gesundheitsbezug, GU-07/V-TW4-03), und vermutete
    Fachbegriffe geschwärzt (nur HOCHGESTUFT, nie abgestuft); eine zweifelhafte Ableitung (A10-UE-01) bleibt angeboten.
    Liefert (Funde, Kategorien angebotener Gesundheitsfunde, eine davon sicher?, Text des ersten nur vermuteten,
    nennt das Dokument eine Person?)."""
    person = any(f["kategorie"] in _PERSONEN_KATEGORIEN and any(st.get("an", True) for st in f["stellen"])
                 and id(f) not in nur_organe for f in funde)        # Organe der Pflichtangaben: kein Bezug (UE-02)
    belegt = person or nie_person or any(_personenfund(f, organe) for f in funde)
    if not belegt and rueckfall is not None:
        belegt = bool(rueckfall())
    person_genannt = person or person_text or belegt
    behalten, kategorien, sicher, beispiele = [], set(), False, []
    for f in funde:
        if "_klasse" not in f:
            behalten.append(f)
            continue
        klasse = f.pop("_klasse")
        if klasse == _KLASSE_KONTEXT:
            klasse = "vermutet" if belegt else "allgemein"     # G1: mit Person nie „allgemein“
        if f.pop("_nur_ohne", False) and not person_genannt:
            continue
        eigene = [st for st in f["stellen"] if not st.get("grund")]
        angeboten = bool(eigene) and not any(st.get("an", True) for st in eigene)
        if vermutet_anbieten and not angeboten and klasse != "sicher" and (klasse != "vermutet" or not belegt):
            for st in f["stellen"]:
                st["an"] = False
            f["hinweis"] = _hinweise_verbinden(HINWEIS_GESUNDHEIT_VERMUTET, f.get("hinweis"))
            angeboten = True
        elif angeboten and belegt and klasse == "vermutet":
            # Personenbezug im Dokument: die Fachbegriffe gelten als sichere Gesundheitsdaten (Hinweis und Meldung)
            f["hinweis"] = _hinweise_verbinden(*(HINWEIS_GESUNDHEIT if h == HINWEIS_GESUNDHEIT_VERMUTET else h
                                                 for h in str(f.get("hinweis") or "").split("; ")))
        if person_genannt and HINWEIS_GESUNDHEIT_VERMUTET in str(f.get("hinweis") or "").split("; "):
            f["hinweis"] = _hinweise_verbinden(*(HINWEIS_GESUNDHEIT_VERMUTET_PERSON if h == HINWEIS_GESUNDHEIT_VERMUTET
                                                 else h for h in str(f.get("hinweis") or "").split("; ")))
        if angeboten:
            kategorien.add(f["kategorie"])
            if klasse == "sicher" or (klasse == "vermutet" and belegt):
                sicher = True
            else:
                st0 = min(f["stellen"], key=lambda st: (st["seite"], st["start"]))
                beispiele.append(((st0["seite"], st0["start"]), f.get("text") or ""))
        behalten.append(f)
    beispiel = min(beispiele)[1] if beispiele else None
    return behalten, kategorien, sicher, beispiel, person_genannt


def _eingebettete_namen(stellen: list, namen: list, zuordnung: dict) -> list:
    """Eigene Stellen für Namen, die beim Zusammenführen in einer Stelle einer ANDEREN Kategorie aufgegangen sind
    („Meier“ im Arbeitgeber „Meier Bau GmbH“, „Weimar“ in „99423 Weimar“, wenn eine Person so heißt). Beide Stellen
    werden geschwärzt (die Schwärzung fasst Überlappendes zusammen); wählt die Nutzerin die größere ab, bleibt der
    Name trotzdem geschwärzt – wie bei Namen in Gesundheitsangaben. Nur Namen einer Person, die auch außerhalb
    solcher Stellen vorkommt (zuordnung: Namensschlüssel -> Person): „Meier Bau“ als Namens-Treffer, der nur im
    Firmennamen steht, wird keine eigene Person. IMMER-Begriffe (ausdrücklicher Wunsch der Nutzerin) zählen wie
    Namensstellen."""
    if not namen:
        return []
    eigenstaendig = {zuordnung.get(schl[1]) for _s, _e, schl, kategorie, *_ in stellen if kategorie == "namen"}
    eigenstaendig.discard(None)
    namen = sorted((k for k in namen if zuordnung.get(k.schluessel[1]) in eigenstaendig),
                   key=lambda k: (k.start, -k.ende))
    anfaenge = [k.start for k in namen]
    eingebettet = []
    for s, e, _schl, kategorie, *_ in stellen:
        if kategorie in ("namen", "begriff"):
            continue
        i = bisect_left(anfaenge, s)
        while i < len(namen) and namen[i].start < e:
            if namen[i].ende <= e:
                eingebettet.append(namen[i])
            i += 1
    return _zusammenfuehren(eingebettet) if eingebettet else []


def _zusammenfuehren(kandidaten: list, angehakt=None) -> list:
    """Überlappende Kandidaten zu Stellen zusammenführen: die umfassende Stelle gewinnt, bei gleicher Spanne die
    Kategorie-Priorität. Liefert (start, ende, schluessel, kategorie, quellen, sicherheit, arten, eigene_quellen);
    eigene_quellen sind die Quellen der Kandidaten des Siegers (für Hinweise wie „Prüfziffer ungültig“ – ein
    unterlegenes Telefon-Bruchstück soll der IBAN keinen Hinweis vererben).
    Vor allem anderen (Befund KI-17, „nur verschärfen“): eine angehakte Kategorie (angehakt: Menge der angehakten
    Kategorien; None = alle) vor einer nur angebotenen – sonst verdrängte eine abgewählte Diagnose das angehakte
    Medikament derselben Stelle –, dann ein Fund der Regeln vor einem Fund der KI-Zweitprüfung: die KI ersetzt nie die
    Kategorie einer Schwärzung der Regeln, sie verlängert sie höchstens."""
    stellen = []
    gruppe, ende = [], -1

    def abschliessen(gruppe):
        u_s = min(k.start for k in gruppe)
        u_e = max(k.ende for k in gruppe)
        sieger = max(gruppe, key=lambda k: (angehakt is None or k.kategorie in angehakt, k.quelle != _QUELLE_KI,
                                           k.start == u_s and k.ende == u_e, -_rang(k.kategorie),
                                           k.ende - k.start, k.art == 0, k.sicherheit))
        eigene = [k for k in gruppe if k.schluessel == sieger.schluessel]
        stellen.append((u_s, u_e, sieger.schluessel, sieger.kategorie, {k.quelle for k in gruppe},
                        max(k.sicherheit for k in gruppe), {k.art for k in eigene}, {k.quelle for k in eigene}))
    for k in sorted(kandidaten, key=lambda k: (k.start, -k.ende)):
        if gruppe and k.start < ende:
            gruppe.append(k)
            ende = max(ende, k.ende)
        else:
            if gruppe:
                abschliessen(gruppe)
            gruppe, ende = [k], k.ende
    if gruppe:
        abschliessen(gruppe)
    return stellen


def _analysiere(text: str, aktive: set, whitelist: list, immer_schwaerzen: list, profil: str | None = None,
                meldungen: list | None = None) -> tuple:
    """Analyse eines reinen Texts. Liefert (funde, hinweise) (für Tests und Werkzeuge)."""
    hinweise: list = []
    dok = dokument_aus_text(text)
    funde = _analysiere_dokument(dok, set(aktive), whitelist, immer_schwaerzen, profil=profil or "hoch",
                                 hinweise=hinweise, meldungen=meldungen, angebote=profil is not None)
    return funde, hinweise


def analysiere_text(text: str, aktive: set[str], whitelist: list[str], immer_schwaerzen: list[str],
                    profil: str | None = None) -> list[dict]:
    """Durchsucht einen Text nach allen aktivierten Kategorien. Liefert Funde (seiten bleibt leer,
    stellen beziehen sich auf die eine Seite des Textmodells).

    Ohne `profil` (bisherige Schnittstelle) nur die aktivierten Kategorien; mit Schutzstufe ("hoch" …) wie
    analysiere_pdf, also zusätzlich die nur angebotenen Funde ihrer Hinweis-Kategorien (alle Stellen abgewählt)."""
    funde, _ = _analysiere(text, set(aktive), whitelist, immer_schwaerzen, profil=profil)
    return funde


# ----------------------------------------------------------------------
# Dateiart: nur echte PDFs (Gutachten R-01)
# ----------------------------------------------------------------------
# MuPDF erkennt Bilder, Webseiten, XPS … am Inhalt und öffnet sie auch mit der Endung .pdf – als Nicht-PDF
# (doc.is_pdf False, eine Seite). Seiten-Funktionen für PDFs (seite.xref) bringen PyMuPDF dann im C-Code zum
# Absturz (Speicherzugriffsfehler): kein try/except fängt das ab, das ganze Programm verschwindet ohne Meldung.
# Deshalb prüfen Analyse, Schwärzung und Vorschau die Art direkt nach dem Öffnen, vor jedem Seitenzugriff.
_BILD_FORMATE = {"image": "Bild", "jpeg": "JPEG", "jpg": "JPEG", "png": "PNG", "tiff": "TIFF", "gif": "GIF",
                 "bmp": "BMP", "jpx": "JPEG 2000", "jbig2": "JBIG2", "pnm": "PNM", "psd": "Photoshop", "svg": "SVG"}


def _dateianfang(pfad, laenge: int = 2048) -> bytes:
    try:
        with open(pfad, "rb") as f:
            return f.read(laenge)
    except (OSError, TypeError, ValueError):
        return b""


def _nicht_pdf_art(anfang: bytes, format_: str) -> tuple:
    """Art einer Datei, die keine PDF ist: ("bild", "JPEG") | ("web", "HTML") | ("andere", Formatname)."""
    bild = _nebenkanaele.bildart(anfang)
    if bild:
        return "bild", bild
    kopf = anfang.lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if _nebenkanaele.ist_html(anfang) or b"<html" in kopf:
        return "web", "HTML"
    fmt = (format_ or "").strip()
    klein = fmt.lower()
    if "html" in klein or "xhtml" in klein:
        return "web", "HTML"
    for schluessel, name in _BILD_FORMATE.items():
        if klein == schluessel or klein.startswith(schluessel + " "):
            return "bild", name
    return "andere", fmt or "unbekannt"


def keine_pdf_meldung(doc, pfad=None) -> str | None:
    """Meldung für die Nutzerin, wenn `doc` keine PDF ist (Bild, Webseite … mit der Endung .pdf), sonst None.
    MUSS direkt nach fitz.open und vor jedem Seitenzugriff geprüft werden (siehe oben, Gutachten R-01)."""
    try:
        if doc.is_pdf:
            return None
    except Exception:
        pass                                   # Art nicht bestimmbar: wie eine Nicht-PDF behandeln (kein Absturz)
    try:
        format_ = (doc.metadata or {}).get("format", "")
    except Exception:
        format_ = ""
    art, name = _nicht_pdf_art(_dateianfang(pfad) if pfad is not None else b"", format_)
    datei = f"»{Path(pfad).name}«" if pfad is not None else "Die Datei"
    if art == "bild":
        art_text = "ein Bild" if name == "Bild" else f"ein Bild ({name})"
        return (f"{datei} ist keine PDF, sondern {art_text} – sie trägt nur die Endung .pdf (z. B. ein umbenanntes "
                f"Handyfoto oder Fax). Bitte zuerst in eine echte PDF umwandeln: das Bild öffnen, „Drucken“ wählen "
                f"und als Drucker „Microsoft Print to PDF“ nehmen. Diese PDF dann hier hinzufügen.")
    if art == "web":
        return (f"{datei} ist keine PDF, sondern eine Webseite (HTML) – sie trägt nur die Endung .pdf (oft eine "
                f"Fehler- oder Anmeldeseite eines Portals statt des Dokuments). Bitte das Dokument erneut "
                f"herunterladen und prüfen, ob es sich als PDF öffnen lässt.")
    return (f"{datei} ist keine PDF, sondern eine Datei im Format {name} – sie trägt nur die Endung .pdf. Bitte "
            f"im Ursprungsprogramm als PDF speichern (oder über „Drucken“ → „Microsoft Print to PDF“) und diese "
            f"PDF hinzufügen.")


# ----------------------------------------------------------------------
# Beschädigte Dateien (Gutachten R-11)
# ----------------------------------------------------------------------
TEXT_REPARIERT = ("Die Datei war beschädigt und wurde repariert – Inhalte können fehlen, bitte das Original "
                  "prüfen")

# ----------------------------------------------------------------------
# Meldungs-Codes und ihre Wirkung auf die Ausgabe – EINE Regel für Analyse und Schwärzung (Gutachten R-07, Runde 3)
# ----------------------------------------------------------------------
# Jede Warnung ist entweder leckrelevant – ihre Ursache wirkt bis in die Ausgabe: Teile wurden nicht (sicher) geprüft,
# oder eine personenbezogene Angabe bleibt bekannt stehen; die Ausgabe ist dann _PRUEFEN mit verständlichem Grund –
# oder nicht (die Ursache ist in der Ausgabe behoben, oder andere Prüfungen decken sie ab). Jede Meldung der Art
# „fehler“ macht die Ausgabe _PRUEFEN oder verhindert sie. Codes, die in keiner Tabelle stehen, gelten als
# leckrelevant (im Zweifel prüfen). Zu jedem Code eine Zeile Begründung; tests/test_ausgabe_status.py prüft, dass
# jeder Code, den das Programm meldet, hier steht.
WARNUNGS_CODES = {
    # leckrelevant
    "BILD_BESCHAEDIGT": (True, "eine halb sichtbare Zeile an der Abbruchkante liest die OCR nicht, ein Mensch schon"),
    "BILDER_UNGEPRUEFT": (True, "Bildanalyse fehlgeschlagen oder keine OCR: Text in Bildern blieb ungeprüft"),
    "DATEI_REPARIERT": (True, "beschädigte Datei: Inhalte können fehlen oder anders gelesen worden sein"),
    "DREHUNG": (True, "Drehung nicht verlustfrei entfernbar: Lage der Fundstellen auf dieser Seite unsicher"),
    "ERKENNUNG_FEHLER": (True, "eine Erkennungsregel ist ausgefallen: ihre Kategorie wurde nicht gesucht"),
    "KAUM_LESBAR": (True, "Scan kaum lesbar (nach scan_kaum_lesbar): dort kann nichts erkannt werden"),
    "KEIN_TEXT": (True, "weder Textebene noch OCR lieferten Text: nichts wurde geprüft (auch kein heller Scan ist "
                        "ausgenommen; eine Datei nur aus leeren Seiten meldet stattdessen den Hinweis LEERE_SEITEN)"),
    "MODELL_ABWEICHUNG": (True, "die Datei liest sich beim Schwärzen anders als bei der Analyse"),
    "NAMEN_INAKTIV": (True, "Namenserkennung ohne Sprachmodell: Namen wurden nicht gesucht"),
    "NEBENKANAL_ENTFERNT": (True, "als Warnung: versteckte Teile ließen sich nur teilweise entfernen (als Hinweis "
                                  "zählt derselbe Code nur auf, was entfernt wurde)"),
    "NICHT_LOKALISIERT": (True, "ein angehakter Fund wurde nicht (ganz) gefunden: er steht vermutlich noch da"),
    "OCR_FEHLER": (True, "OCR fehlgeschlagen, mit zu geringer Auflösung oder ohne Text auf einer Seite, die nicht "
                         "nachweislich leer ist (seite_nachweislich_leer; ein Ausfall zählt immer)"),
    "OCR_UNPLAUSIBEL": (True, "OCR-Lesung ist Buchstabensalat bzw. Zeilenlage unsicher"),
    "RESTE": (True, "die Selbstkontrolle findet Fundtext in der Ausgabe"),
    "SCHLUESSELWORT_OHNE_FUND": (True, "Etikett (IBAN, Geburtsdatum …) ohne geschwärzten Wert: OCR-Verleser?"),
    "TEXT_ABGESCHNITTEN_REST": (True, "abgeschnittener Text ist nach dem Schwärzen noch in der Ausgabe (Nachprüfung)"),
    "TEXTEBENE_UNLESBAR": (True, "die unlesbare Textebene bleibt in der Ausgabe; keine Prüfung kann sie lesen, "
                                 "geprüft wurde nur das Seitenbild per OCR"),
    "VERDACHT": (True, "Restrisiko-Prüfung meldet Verdacht, ist ausgefallen oder fehlt"),
    "XFA": (True, "XFA-Formular: Feldinhalte lassen sich nicht prüfen"),
    # nicht leckrelevant
    "AUSGABE_PRUEFEN": (False, "fasst nur die Gründe einer ohnehin _PRUEFEN abgelegten Ausgabe zusammen"),
    # Lichtbilder (fotos.py): ob die AUSGABE ein Lichtbild zeigen kann, entscheidet die Schwärzung selbst nach dem,
    # was wirklich abgedeckt wurde (fotos.freigabe_gruende: abgewähltes oder unsicheres Lichtbild sichtbar, Ausweis-
    # kopie ohne abgedecktes Lichtbild -> _PRUEFEN mit eigenem Grund). Als Analyse-Warnung zählen sie deshalb nicht
    # noch einmal – sonst bliebe eine Ausgabe _PRUEFEN, obwohl das Lichtbild inzwischen abgedeckt ist.
    "AUSWEIS_OHNE_LICHTBILD": (False, "Ausweiskopie ohne gefundenes Lichtbild: die Schwärzung macht die Ausgabe "
                                      "_PRUEFEN, solange dort kein Lichtbild abgedeckt ist (fotos.freigabe_gruende)"),
    "LICHTBILD_UNSICHER": (False, "unsicheres Lichtbild nicht abgehakt angeboten: bleibt es stehen, macht die "
                                  "Schwärzung die Ausgabe _PRUEFEN (Lichtbild nicht abgedeckt), abgehakt wird es "
                                  "abgedeckt"),
    "FORMULAR_EINGEBRANNT": (False, "nicht eingebrannte Feldwerte entfernt die Ausgabe mit den Formularfeldern "
                                    "(Daten fehlen dann, sie gehen nicht hinaus)"),
    "KEIN_TREFFER": (False, "nur ältere Programmversionen: dort entstand keine Ausgabe"),
    "NEBENKANAL_FUND": (False, "die Ausgabe entfernt die Nebenkanäle (ohne Seitenfund: Grund NUR_NEBENKANAL)"),
    "OCR_GELESEN": (False, "Scan per OCR gelesen: Lesbarkeit, Kontroll-OCR und Restrisiko-Prüfung greifen je Seite"),
    "TEXT_ABGESCHNITTEN": (False, "wird beim Schwärzen entfernt und in der Ausgabe nachgeprüft (sonst Seite als "
                                  "Bild, sonst keine Ausgabe; bleibt etwas: TEXT_ABGESCHNITTEN_REST)"),
    "ZUORDNUNG": (False, "betrifft die Zuordnungsdatei, nicht die PDF; der Abschlussdialog nennt sie"),
}
# Meldungen der Art „fehler“: keine endet mit „fertig“ – entweder entsteht keine Ausgabe (False), oder sie ist _PRUEFEN
# mit diesem Grund (True)
FEHLER_CODES = {
    "ABGEBROCHEN": (False, "Lauf abgebrochen: keine Ausgabe"),
    "AUSGABE_FEHLER": (False, "Ausgabe oder Zwischenstand nicht schreibbar: keine Ausgabe"),
    "DATEI_REPARIERT": (False, "erst beim Schwärzen repariert (Schwärzungen könnten verloren sein): keine Ausgabe"),
    "FEHLER": (False, "Fehlertext einer älteren Engine (Oberfläche): dort entstand keine Ausgabe"),
    "KEIN_PDF": (False, "keine PDF (Bild, Webseite …): keine Ausgabe"),
    "KENNWORT": (False, "kennwortgeschützt ohne Kennwort: keine Ausgabe"),
    "NICHT_LESBAR": (False, "Datei lässt sich nicht öffnen: keine Ausgabe"),
    "NICHT_LOKALISIERT": (True, "Fundstellen der Analyse nicht wiedergefunden: Ausgabe _PRUEFEN, Texte genannt"),
    "SEITE_NICHT_SCHWAERZBAR": (False, "Seite weder schwärz- noch als Bild erzeugbar: keine Ausgabe"),
}
# Codes, die das Programm nur als Hinweis meldet – sie ändern den Status nie
HINWEIS_CODES = frozenset({
    "ABGEBROCHEN", "AUSGABE_PRUEFEN", "BILDER_ABGEDECKT", "BILDER_ENTFERNT", "BILDER_UNGEPRUEFT",
    "FORMULAR_EINGEBRANNT", "GESUNDHEITSDATEN", "KI_ZWEITPRUEFUNG", "LEERE_SEITEN", "LICHTBILD",
    "NACHBARWORT_BESCHAEDIGT", "NEBENKANAL_ENTFERNT", "NICHTS_GESCHWAERZT", "NIE_FREIGABE", "OCR_GELESEN",
    "OCR_UNPLAUSIBEL", "PLATZHALTER_GEKUERZT", "RELIGION", "SEITE_ALS_BILD", "VEKTORGRAFIK", "WENIG_TEXT",
    "ZUORDNUNG"})
# Analyse-Meldungen, deren Ursache bis in die Ausgabe wirkt (Gutachten R-07): die Schwärzung legt die Ausgabe dann
# als _PRUEFEN ab. Die Analyse vermerkt sie am Modell (dok.leckrelevant).
LECKRELEVANTE_CODES = frozenset(c for c, (leck, _) in WARNUNGS_CODES.items() if leck)


def ist_leckrelevant(meldung) -> bool:
    """Die zentrale Regel: Macht diese Meldung die Ausgabe _PRUEFEN? Jede Meldung der Art „fehler“, jede Warnung
    mit leckrelevantem oder unbekanntem Code; Hinweise nie."""
    if not isinstance(meldung, dict):
        return False
    art, code = meldung.get("art"), meldung.get("code")
    if art == "fehler":
        return True
    if art != "warnung":
        return False
    eintrag = WARNUNGS_CODES.get(code)
    return eintrag is None or eintrag[0]


def _leckrelevant_merken(dok, meldungen) -> None:
    """Am Modell für die Schwärzung: alle leckrelevanten Meldungen der Analyse (dok.leckrelevant) und alle Meldungen
    (dok.meldungen_analyse, z. B. für die Nachprüfung abgeschnittenen Texts). Am Ende jeder Analyse aufrufen – auch
    Meldungen der Erkennung (NAMEN_INAKTIV, ERKENNUNG_FEHLER, KEIN_TEXT) zählen."""
    if dok is None:
        return
    dok.leckrelevant = [dict(m) for m in meldungen if ist_leckrelevant(m)]
    dok.meldungen_analyse = [dict(m) for m in meldungen if isinstance(m, dict)]


def datei_repariert(doc) -> bool:
    """Hat MuPDF die Datei reparieren müssen (abgeschnittener Download, kaputte Querverweise)?"""
    try:
        return bool(getattr(doc, "is_repaired", False))
    except Exception:
        return False


def reparatur_erzwingen(doc) -> bool:
    """Lädt jedes Objekt der Datei einmal und liefert danach datei_repariert(doc).

    MuPDF repariert eine beschädigte Datei oft erst, wenn ein kaputtes Objekt zum ersten Mal gebraucht wird (falscher
    Versatz in der Querverweistabelle, ein mitten in der Datei zerstörter Block, ein kaputtes Strukturelement einer
    getaggten PDF) – und verwirft dabei ALLE Änderungen im Speicher: eine schon geschwärzte Seite stünde danach wieder
    im Klartext da (Gutachten R-11). Deshalb direkt nach dem Öffnen und vor jeder Änderung aufrufen: eine nötige
    Reparatur geschieht dann jetzt, solange noch nichts geändert ist. MuPDF repariert eine Datei nur einmal."""
    if datei_repariert(doc):
        return True
    try:
        anzahl = int(doc.xref_length())
    except Exception:
        return datei_repariert(doc)
    for xref in range(1, anzahl):
        try:
            doc.xref_get_keys(xref)
        except Exception:
            pass
        if datei_repariert(doc):
            break
    return datei_repariert(doc)


# ----------------------------------------------------------------------
# Beschädigte Bilder (Gutachten R-07, Fall scan_bild_defekt)
# ----------------------------------------------------------------------
BILD_MIN_PIXEL = 2500            # kleinere Bilder (Symbole, Linien) tragen keine lesbare Zeile
BILD_MAX_ANZAHL = 400            # so viele Bilder je Dokument werden höchstens geprüft


def bild_schaeden(pfad) -> dict:
    """Seiten (0-basiert) mit beschädigten Bildern: {Seite: Beschreibung}. Jedes Bild wird einmal dekodiert (in einem
    eigenen, frisch geöffneten Dokument – MuPDF merkt sich dekodierte Bilder und warnte beim zweiten Mal nicht mehr):
    bricht es mitten im Bild ab (MuPDF: „premature end of file in jpeg“, „padding truncated image“) und ist über der
    Abbruchkante etwas halb zu sehen, fehlen einem progressiven JPEG spätere Scans (überall unscharf) oder lässt es sich
    gar nicht dekodieren, gilt die Seite als nicht geprüft (Gutachten R-07: die halbe Zeile mit Geburtsdatum bzw. IBAN
    blieb lesbar, die OCR las sie nicht)."""
    schaeden: dict = {}
    try:
        doc = fitz.open(pfad)
    except Exception:
        return schaeden
    try:
        if not doc.is_pdf or doc.needs_pass:
            return schaeden
        geprueft: dict = {}
        for nr in range(len(doc)):
            try:
                bilder = doc[nr].get_images(full=True)
            except Exception:
                continue
            for eintrag in bilder:
                xref = int(eintrag[0])
                if xref not in geprueft:
                    if len(geprueft) >= BILD_MAX_ANZAHL:
                        break
                    breite, hoehe = int(eintrag[2] or 0), int(eintrag[3] or 0)
                    geprueft[xref] = (None if breite * hoehe < BILD_MIN_PIXEL
                                      else _bild_beschaedigt(doc, xref, str(eintrag[8] or "")))
                if geprueft[xref]:
                    schaeden.setdefault(nr, geprueft[xref])
    except Exception:
        return schaeden
    finally:
        doc.close()
    return schaeden


def _bild_beschaedigt(doc, xref: int, filter_name: str):
    """Beschreibung des Schadens eines Bild-XObjects oder None (bilder.bild_beschaedigt: abgebrochene Baseline- und
    progressive JPEGs, nicht dekodierbare Bilder; große JPEGs werden verkleinert dekodiert)."""
    from . import bilder as _bilder
    return _bilder.bild_beschaedigt(doc, xref, filter_name)


# ----------------------------------------------------------------------
# Kaum lesbare Scan-Seiten (Gutachten R-07, Befund Fehlalarm-Gründe): EINE Regel für die Warnung der Analyse und den
# _PRUEFEN-Grund der Schwärzung
# ----------------------------------------------------------------------
KAUM_LESBAR_WOERTER = 25        # eine Scan-Seite mit weniger OCR-Wörtern KANN kaum lesbar sein ...
# ... aber nur, wenn die OCR dort schlecht gelesen hat oder viel mehr Tinte auf der Seite ist, als die gelesenen Wörter
# erklären (eine gut lesbare Unterschriftsseite, ein Begleitschreiben mit 17 Wörtern oder „Seite 2 von 2“ ist nicht
# „kaum lesbar“). Tinte je Wortfläche gedruckter Schrift: höchstens etwa TINTE_JE_WORTFLAECHE.
TINTE_JE_WORTFLAECHE = 0.35
TINTE_FAKTOR = 4.0
TINTE_SOCKEL = 0.004            # Linien, Logo, Stempel, Unterschrift einer sonst lesbaren Seite


def tintenanteil(seite) -> float:
    """Anteil dunkler Pixel (grob gerendert): eine unlesbare Seite hat viele. Nur ein Maß für „viel Tinte“ – für „die
    Seite ist leer“ übersieht es hell gedruckten Text (dafür seite_nachweislich_leer). Gerendert wird ohne
    Strukturbaum (nur für diesen Aufruf ausgeblendet): an einem Zyklus darin hängt MuPDF 1.28 beim Rendern über zehn
    Minuten – hier im Dokument der Analyse bzw. der Schwärzung."""
    from contextlib import nullcontext
    ausgeblendet = getattr(_ocr, "strukturbaum_ausgeblendet", None)
    try:
        with ausgeblendet(seite.parent) if ausgeblendet is not None else nullcontext():
            daten = seite.get_pixmap(dpi=50, colorspace=fitz.csGRAY, alpha=False).samples
    except Exception:
        return 1.0
    return (len(daten) - len(bytes(daten).translate(None, bytes(range(180))))) / max(1, len(daten))


# ----------------------------------------------------------------------
# Leere Seiten (Befund Runde 3, „heller Scan“): EIN Maß dafür, dass auf einer Seite nachweislich nichts steht – für
# Analyse, Schwärzung (und die Restrisiko-Prüfung). tintenanteil (50 dpi, nur Pixel dunkler als Grau 180) hält hell
# gedruckten, für Menschen gut lesbaren Text für „keine Tinte“: fünf Zeilen in Grau 150 ergeben 0,0001, in Grau 160
# 0,00002. Hier zählt jedes Pixel, das deutlich dunkler ist als das Papier (Median der Seite), sofern ein Nachbarpixel
# (links oder darüber) es auch ist: einzelne Rauschpixel und Staubkörner zählen nicht, ein weißer Rand um ein graues
# Foto oder eine helle Bildkante am Seitenrand auch nicht.
# Kalibriert an synthetischen Scans (Messung im Bericht): leer bleiben Papier Grau 230–255 mit Rauschen und
# JPEG-Artefakten, Staub, ein Falz, Scannerstreifen und Durchschlag bis 20 Grauwerte; nicht leer sind Text bis Grau 230,
# ein einzelnes Wort in Grau 215 und eine Unterschrift in Bleistift (Grau 190). Lochung und dunkle Ränder (Pixel dunkler
# als Grau 180) gelten wie bisher nicht als leer.
# ----------------------------------------------------------------------
LEER_DPI = 100                   # Auflösung der Prüfung (Text-Striche sind dort 1–3 Pixel breit)
LEER_MAX_PIXEL = 4_000_000       # größere Seiten (Pläne, Riesenseiten) werden entsprechend gröber gerendert
LEER_ABSTAND_PAPIER = 20         # so viel dunkler als das Papier ist ein Pixel „Tinte“ (auf Weiß: ab Grau 234)
LEER_MAX_ANTEIL = 0.0001         # höchstens so viele Tintenpixel mit Tintennachbar hat eine leere Seite (A4: ~100)
LEER_DUNKEL = 180                # Pixel dunkler als dieser Grauwert …
LEER_DUNKEL_MAX = 0.0003         # … hat eine leere Seite höchstens so viele (wie bisher: Lochung, Ränder sind Tinte)


def _bits(zahl: int) -> int:
    zaehlen = getattr(zahl, "bit_count", None)
    return zaehlen() if zaehlen is not None else bin(zahl).count("1")


def seite_nachweislich_leer(seite) -> bool:
    """Steht auf der Seite nachweislich nichts – auch kein hell gedruckter Text, kein Bleistift? Nur dann ist „die OCR
    hat dort nichts gelesen“ kein Grund für _PRUEFEN (leere Rückseite eines Scans). Seiten ohne jeden gezeichneten
    Inhalt sind immer leer. Im Zweifel (Fehler beim Rendern): nein."""
    try:
        if not seite.get_bboxlog():
            return True
    except Exception:
        pass
    try:
        flaeche = max(1.0, float(abs(seite.rect)))
        dpi = LEER_DPI
        if flaeche * (dpi / 72) ** 2 > LEER_MAX_PIXEL:
            dpi = max(10, int(72 * (LEER_MAX_PIXEL / flaeche) ** 0.5))
        from contextlib import nullcontext
        ausgeblendet = getattr(_ocr, "strukturbaum_ausgeblendet", None)     # Strukturbaum-Zyklus: wie tintenanteil
        with ausgeblendet(seite.parent) if ausgeblendet is not None else nullcontext():
            pix = seite.get_pixmap(dpi=dpi, colorspace=fitz.csGRAY, alpha=False)
        breite, daten = int(pix.width), bytes(pix.samples)
    except Exception:
        return False
    n = len(daten)
    if not n or breite <= 0 or n % breite:
        return False
    if (n - len(daten.translate(None, bytes(range(LEER_DUNKEL))))) / n > LEER_DUNKEL_MAX:
        return False
    probe = sorted(daten[::7])
    papier = probe[len(probe) // 2]
    tabelle = bytes(1 if v < papier - LEER_ABSTAND_PAPIER else 0 for v in range(256))
    maske = int.from_bytes(daten.translate(tabelle), "big")
    mit_nachbar = (maske & (maske >> 8)) | (maske & (maske >> (8 * breite)))
    return _bits(mit_nachbar) <= LEER_MAX_ANTEIL * n


def nur_leere_seiten(doc) -> bool:
    """Ist auf KEINER Seite etwas gezeichnet (leeres Bounding-Box-Protokoll – kein Text, kein Bild, keine Linie)? Eine
    Scan-Seite trägt immer ihr Bild: ein Scan ist in diesem Sinn nie leer. Im Zweifel (Fehler): nein."""
    try:
        if not len(doc):
            return False
        for nr in range(len(doc)):
            if doc[nr].get_bboxlog():
                return False
        return True
    except Exception:
        return False


def scan_kaum_lesbar(seite, woerter) -> bool:
    """Eine Scan-Seite mit wenigen OCR-Wörtern ist nur dann „kaum lesbar“, wenn die OCR dort schlecht gelesen hat
    (keine plausible Lesung) oder auf der Seite viel mehr Tinte ist, als die gelesenen Wörter erklären (Handschrift,
    Kritzel, unscharfer Text). Eine kurze, gut lesbare Seite („Ort, Datum / Unterschrift Versicherungsnehmer“,
    „Seite 2 von 2“, ein Begleitschreiben) ist es nicht. Im Zweifel (Fehler beim Messen): kaum lesbar."""
    woerter = [w for w in woerter or () if len(w) >= 5 and str(w[4]).strip()]
    try:
        if not _ocr._plausibel(_ocr._lesung_bewerten([str(w[4]) for w in woerter])):
            return True
    except Exception:
        return True
    try:
        flaeche = abs(seite.rect) or 1.0
    except Exception:
        return True
    wortflaeche = 0.0
    for w in woerter:
        try:
            wortflaeche += max(0.0, float(w[2]) - float(w[0])) * max(0.0, float(w[3]) - float(w[1]))
        except (TypeError, ValueError):
            continue
    erwartet = TINTE_JE_WORTFLAECHE * min(1.0, wortflaeche / flaeche)
    return tintenanteil(seite) > TINTE_FAKTOR * erwartet + TINTE_SOCKEL


def _kaum_lesbar_nachpruefen(doc, ocr_cache: dict, meldungen: list, warnungen: list, hinweise: list) -> None:
    """Das Seitenmodell meldet jede Scan-Seite mit weniger als KAUM_LESBAR_WOERTER OCR-Wörtern als „kaum lesbar –
    Unbedingt manuell prüfen!“. Ist sie nach scan_kaum_lesbar gut lesbar, wird daraus ein Hinweis (WENIG_TEXT) – sonst
    hieße die Ausgabe „fertig“, während die Analyse noch vor ihr warnt."""
    for m in meldungen:
        nr = m.get("seite")
        if m.get("code") != "KAUM_LESBAR" or m.get("art") != "warnung" or not isinstance(nr, int):
            continue
        try:
            if scan_kaum_lesbar(doc[nr], ocr_cache.get(nr) or ()):
                continue
        except Exception:
            continue
        if m["text"] in warnungen:
            warnungen.remove(m["text"])
        m.update(art="hinweis", code="WENIG_TEXT",
                 text=f"Seite {nr + 1}: nur wenige Wörter gelesen, diese aber gut lesbar – bitte kurz selbst ansehen.")
        if m["text"] not in hinweise:
            hinweise.append(m["text"])


def bildschaden_meldungstext(nr: int, art: str) -> str:
    return (f"Seite {nr + 1}: Ein Bild ist beschädigt ({art}). Was an der Abbruchkante halb zu sehen ist, kann die "
            f"Texterkennung nicht lesen – ein Mensch oder eine KI womöglich schon. Ausgabe bitte selbst ansehen.")


def leere_seiten(doc) -> list:
    """Seiten (1-basiert) ohne jeden gezeichneten Inhalt – nach einer Reparatur ein Zeichen für fehlende Teile."""
    leer = []
    for nr in range(len(doc)):
        try:
            if not doc[nr].get_bboxlog():
                leer.append(nr + 1)
        except Exception:
            continue
    return leer


def reparatur_meldungstext(leer: list) -> str:
    """Text der Meldung DATEI_REPARIERT, mit den leeren Seiten, falls es welche gibt."""
    if not leer:
        return TEXT_REPARIERT + "."
    seiten = ", ".join(map(str, leer[:12])) + (" …" if len(leer) > 12 else "")
    return f"{TEXT_REPARIERT}. Leer sind Seite(n) {seiten} – dort fehlt vermutlich Inhalt."


# ----------------------------------------------------------------------
# Nebenkanäle: Dokumenteigenschaften, Lesezeichen, Anhänge, XFA (Gutachten R-04)
# ----------------------------------------------------------------------
NEBENKANAELE_LEER = {"metadaten": 0, "lesezeichen": 0, "anhaenge": 0, "xfa": False, "personenbezug": False}
# Kanal eines Eintrags -> Zähler im Ergebnis (vereinbarte Schlüssel; Skripte, Link-Ziele, Seitenbeschriftungen und
# Notizen zählen nur in „personenbezug“ und stehen in der Meldung)
_ZAEHLER_JE_KANAL = {"metadaten": "metadaten", "programm": "metadaten", "lesezeichen": "lesezeichen",
                     "anhaenge": "anhaenge"}


def _aufzaehlung(teile: list) -> str:
    return teile[0] if len(teile) == 1 else ", ".join(teile[:-1]) + " und " + teile[-1]


# ----------------------------------------------------------------------
# Nebenkanäle: Dateinamen-Schreibweise, Programmfelder, Standardtitel (Gutachten R-04, Befund NEBENKANAL_FUND)
# ----------------------------------------------------------------------
# Standardtitel von Programmen und Scanner-Apps, auch mit Zähler, Datum oder Uhrzeit dahinter („Dokument1“,
# „CamScanner 05-03-2024 10.11“, „Adobe Scan 03.05.2024“, „Scan_20240503_101112“, „WhatsApp Image 2024-05-03 at
# 10.11.12“): kein Personenbezug. Als Zahlen hinter dem Titel zählen nur ein Zähler, ein Datum (mit Trennern oder
# kompakt 20240503), eine Uhrzeit – eine Telefonnummer („Scan 0171 2345678“) passt nicht und wird weiter geprüft.
_STANDARD_ZEIT = r"(?:\d{1,4}[.\-/]\d{1,2}[.\-/]\d{2,4}|\d{1,2}[.:]\d{2}(?:[.:]\d{2})?|(?:19|20)\d{6}(?:[_\-]?\d{4,6})?)"
_STANDARDTITEL_RE = re.compile(
    r"(?i)^(?:microsoft\s+\w+\s*-\s*)?(?:unbenannt|untitled|ohne\s+titel|neues\s+dokument|dokument|document|"
    r"untitled\s+document|gescanntes\s+dokument|scan|scanned\s+document|bild|image|img|camscanner|adobe\s+scan|"
    r"genius\s+scan|tiny\s+scanner|scanbot|office\s+lens|microsoft\s+lens|whatsapp[\s\-](?:image|bild)|"
    r"screenshot|bildschirmfoto|foto|photo|dsc|dscn|pxl|dok|doc|kopie|fax|neuer\s+scan)"
    r"(?:[\s_\-]*\d{1,6}(?![.\-/:\d]))?(?:[\s_\-]+(?:at|um|vom|von)?[\s_\-]*" + _STANDARD_ZEIT + r")*"
    r"(?:\.[a-z0-9]{2,4})?$")
_DATEI_PRAEFIX_RE = re.compile(r"(?i)^\s*(?:microsoft\s*(?:®\s*)?(?:office\s+)?(?:word|excel|powerpoint|outlook)|"
                               r"libreoffice\s+\w+|openoffice\.org\s+\w+|word|excel)\s*[-–:]\s*")
_DATEI_ENDUNG_RE = re.compile(r"(?i)\.(?:docx?|docm|dotx?|xlsx?|xlsm|pptx?|pdf|odt|ods|odp|rtf|txt|csv|jpe?g|png|"
                              r"tiff?|gif|bmp|heic|eml|msg|zip|xml|html?)$")
_BUCHSTABEN_WORT_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")
# Wörter, mit denen Programm- und Gerätenamen enden („Crystal Reports“, „Genius Scan“, „Scanner Pro“): nie ein Nachname
_PROGRAMMWOERTER = frozenset(
    "reports report scan scanner scansnap pro plus lens notes pages preview writer editor creator printer office "
    "capture manager home utility library version inspire power create works studio suite cloud mobile app apps print "
    "viewer reader converter maker server service services edition express standard premium online desktop portal "
    "generator designer builder drucker druck export import tools toolkit engine framework system systems software "
    "pdf mill exstream context phantompdf finereader paperport acrobat distiller".split())
_EMAIL_RE = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
_IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){3,7}(?:[ ]?[A-Z0-9]{1,4})?\b")


def _dateinamen_lesart(text: str) -> str | None:
    """Lesart eines Werts in der Schreibweise eines Dateinamens („Microsoft Word - PIB_Hausrat_Mustermann_Max.docx“,
    „Scan_Mustermann_Max_2024-05-03“, „AntragThomasSchaefer“) als Wörter („PIB Hausrat Mustermann Max“) – die
    Namenserkennung findet Namen nur zwischen Leerzeichen. None, wenn der Wert nicht so aussieht."""
    t = " ".join(str(text or "").split())
    if not t or len(t) > 300:
        return None
    ohne_praefix = _DATEI_PRAEFIX_RE.sub("", t)
    kern = _DATEI_ENDUNG_RE.sub("", ohne_praefix)
    endung_oder_praefix = kern != ohne_praefix or ohne_praefix != t
    binnen = re.search(r"[a-zäöüß][A-ZÄÖÜ]", kern) is not None and " " not in kern
    if not ("_" in kern or endung_oder_praefix or binnen):
        return None
    neu = kern.replace("_", " ")
    neu = re.sub(r"(?<=[a-zäöüß])(?=[A-ZÄÖÜ])", " ", neu)                       # Binnenmajuskel
    neu = re.sub(r"(?<=[^\W\d_])-(?=[^\W\d_])", " ", neu)                         # Antrag-Thomas-Schaefer
    neu = " ".join(neu.split())
    return neu if neu and neu != t else None


def _lesarten(text: str) -> list:
    """Lesarten in Dateinamen-Schreibweise je Zeile (und des ganzen Werts), die noch nicht im Text stehen – ein
    Wert kann schon Zeilen in Wörtern mitbringen (nebenkanaele.dateiname_als_woerter)."""
    text = str(text or "")
    vorhanden = {" ".join(z.split()) for z in text.splitlines()}
    aus = []
    for kandidat in (text.splitlines() if "\n" in text else [text]):
        lesart = _dateinamen_lesart(kandidat)
        if lesart and lesart not in vorhanden and lesart not in aus:
            aus.append(lesart)
    return aus


def _nie_enthaelt(nie_woerter: list, woerter) -> bool:
    """Gehören die Wörter (zusammen) zu einem Eintrag der NIE-Liste (eigene Daten der Nutzerin)?"""
    gesucht = {w.casefold() for w in woerter}
    return any(gesucht <= eintrag for eintrag in nie_woerter)


def _nie_wortmengen(whitelist) -> list:
    return [{w.casefold() for w in _BUCHSTABEN_WORT_RE.findall(str(e or ""))} for e in whitelist or ()]


def _wort_ist(wissen, funktion: str, wort: str) -> bool:
    try:
        return bool(getattr(wissen, funktion)(wort))
    except Exception:
        return False


def _namensartig(wort: str) -> bool:
    """Großgeschriebenes Wort aus Buchstaben (mindestens 3), nicht ganz in Versalien („RICOH“, „PDF“)."""
    return len(wort) >= 3 and wort[0].isupper() and not wort.isupper() and wort.isalpha()


# Wörter typischer Seitenbeschriftungen, Dokumenttitel und Geräteangaben, die die Wissensbasis nicht als
# Allerweltswörter führt (Dateiformate, Scan-Einstellungen)
_ETIKETT_WOERTER = frozenset("abschnitt band hauptteil cover appendix part page section chapter kfz image img mappe "
                             "ordner dok doc ausweis pass lebenslauf seite seiten pdf tif tiff jpg jpeg png docx xlsx "
                             "pptx fax scan scans kopie farbe color colour duplex simplex mono".split())
_KLEINWOERTER_NAME = frozenset("von vom van de der den dem des die das und mit fuer für zum zur bei nach aus auf im am "
                               "an in zu".split())


def _gross_geschrieben(lesart: str) -> str:
    """Ganz klein geschriebene Werte („mustermann max“) wie Namen schreiben („Mustermann Max“) – nur für die
    Vorsicht-Regel, die namensartige Wörter an der Großschreibung erkennt (der Erkennung bleibt die Schreibweise)."""
    if any(c.isupper() for c in lesart):
        return lesart
    return " ".join(w[:1].upper() + w[1:] if len(w) >= 3 and w.isalpha() and w not in _KLEINWOERTER_NAME else w
                    for w in lesart.split())


def _name_im_dateinamen(text: str, wissen, nie_woerter: list, locker: bool = False, frei: bool = False) -> bool:
    """Vorsicht-Regel für Nebenkanäle, die die Erkennung nicht sicher liest: Steht in einem Wert in Dateinamen-
    Schreibweise ein bekannter Vorname neben einem namensartigen Wort („Mustermann_Max“, auch ganz klein geschrieben:
    „mustermann_max“) oder ein bekannter, nicht mehrdeutiger Nachname („Vollmacht_Schaefer“ … „Schäfer“), gelten
    Personendaten als nicht auszuschließen.
    frei=True (Dokumenteigenschaften, Namen von Anhängen): dieselbe Regel auch ohne Dateinamen-Schreibweise („Scan Max
    Mustermann“ – die Namenserkennung liest solche Titel nicht zuverlässig).
    locker=True (Seitenbeschriftungen – kurze Etiketten wie „Mustermann-1“, sonst „Anlage-“, „Teil I-“ – und der Rest
    einer Eigenschaft nach einem Gerätenamen): jedes namensartige Wort, das kein Allerweltswort ist, zählt – auch
    ohne Dateinamen-Schreibweise."""
    if wissen is None:
        return False
    lesart = _dateinamen_lesart(text)
    if lesart is None:
        if not (locker or frei):
            return False
        lesart = " ".join(str(text or "").replace("_", " ").replace("-", " ").split())
    woerter = _BUCHSTABEN_WORT_RE.findall(_gross_geschrieben(lesart))
    for i, w in enumerate(woerter):
        if not _namensartig(w) or _wort_ist(wissen, "ist_allerweltswort", w):
            continue
        if _wort_ist(wissen, "ist_allowlist", w) or _nie_enthaelt(nie_woerter, (w,)):
            continue
        if locker:
            if w.casefold() not in _ETIKETT_WOERTER:
                return True
            continue
        if _wort_ist(wissen, "ist_vorname", w):
            nachbarn = [woerter[j] for j in (i - 1, i + 1) if 0 <= j < len(woerter)]
            for n in nachbarn:
                if (_namensartig(n) and not _wort_ist(wissen, "ist_allerweltswort", n)
                        and not _nie_enthaelt(nie_woerter, (w, n))):
                    return True
        if _wort_ist(wissen, "ist_nachname", w) and not _wort_ist(wissen, "ist_mehrdeutig", w):
            return True
    return False


def _programm_mit_person(text: str, wissen, nie_woerter: list) -> bool:
    """Programm- und Gerätefelder (Creator, Producer, CreatorTool): Personenbezug nur bei einer E-Mail-Adresse, einer
    IBAN oder einem ausdrücklichen Personennamen – Vorname + bekannter Nachname („Thomas Schäfer“, „Schäfer, Thomas“)
    oder das ganze Feld ein Name aus zwei, drei Wörtern mit bekanntem Vornamen vorn („Max Mustermann“). Modell- und
    Programmnamen („RICOH MP C3004“, „Crystal Reports“, „Genius Scan“) zählen nicht; Kfz- und Kennungsmuster werden
    hier nicht angewandt."""
    t = " ".join(str(text or "").split())
    if not t:
        return False
    if _EMAIL_RE.search(t) or _IBAN_RE.search(t):
        return True
    if wissen is None:
        return False
    woerter = _BUCHSTABEN_WORT_RE.findall(t)
    for a, b in zip(woerter, woerter[1:]):
        if (_namensartig(a) and _namensartig(b) and _wort_ist(wissen, "ist_vorname", a)
                and _wort_ist(wissen, "ist_nachname", b) and not _nie_enthaelt(nie_woerter, (a, b))):
            return True
    m = re.fullmatch(r"([^\W\d_]+(?:-[^\W\d_]+)?)\s*,\s*([^\W\d_]+)", t)
    if (m and _namensartig(m.group(1).split("-")[0]) and _wort_ist(wissen, "ist_nachname", m.group(1))
            and _wort_ist(wissen, "ist_vorname", m.group(2)) and not _nie_enthaelt(nie_woerter, m.groups())):
        return True
    ganz = [w for w in t.replace("-", " ").split() if w.strip(".").casefold() not in TITEL]
    if (2 <= len(ganz) <= 3 and all(_namensartig(w) for w in ganz) and _wort_ist(wissen, "ist_vorname", ganz[0])
            and ganz[-1].casefold() not in _PROGRAMMWOERTER and not _wort_ist(wissen, "ist_allerweltswort", ganz[-1])
            and not _nie_enthaelt(nie_woerter, ganz)):
        return True
    return False


def _standardtitel(eintrag) -> bool:
    """„Unbenannt“, „Dokument1“, „Gescanntes Dokument“ … als Dokumenteigenschaft: kein Personenbezug."""
    return eintrag.kanal == "metadaten" and bool(_STANDARDTITEL_RE.match(" ".join(eintrag.text.split())))


def _personenbezug_fund(fund: dict) -> bool:
    """Zählt ein Fund im Nebenkanal als personenbezogen? Angehakte Funde und angebotene Gesundheitsdaten – nicht
    aber bloß vermutete Fachbegriffe ohne Personenbezug („Physiotherapie“ in einer Tarifübersicht)."""
    if any(st.get("an", True) for st in fund.get("stellen") or ()):
        return True
    hinweise = str(fund.get("hinweis") or "").split("; ")
    return HINWEIS_GESUNDHEIT in hinweise


_KANAL_NAMEN = {"metadaten": "Dateieigenschaften", "programm": "Dateieigenschaften", "lesezeichen": "Lesezeichen",
                 "xfa": "Formulardaten (XFA)", "kommentare": "Notizen/Kommentare", "skripte": "Skripte (JavaScript)",
                 "links": "Link-Ziele", "seitenbeschriftungen": "Seitenbeschriftungen", "anhaenge": "Namen von Anhängen"}


def _nebenkanal_meldungstext(gefunden: set, ungeprueft: list, vermutet: set = frozenset()) -> str:
    """gefunden: {(Kanal, Einheit)} mit personenbezogenen Daten; ungeprueft: [(Kanal, Art)] nicht lesbarer Teile;
    vermutet: {(Kanal, Einheit)} mit einem Namen in Dateinamen-Schreibweise (Vorsicht-Regel)."""
    def anzahl(*kanaele):
        return len({(k, e) for k, e in gefunden if k in kanaele})
    teile = []
    if anzahl("metadaten", "programm"):
        teile.append("in den Dateieigenschaften (z. B. Titel oder Autor)")
    if anzahl("lesezeichen"):
        teile.append(f"in {anzahl('lesezeichen')} Lesezeichen")
    if anzahl("anhaenge"):
        teile.append("in einer angehängten Datei" if anzahl("anhaenge") == 1
                     else f"in {anzahl('anhaenge')} angehängten Dateien")
    if anzahl("xfa"):
        teile.append("in den Formulardaten (XFA)")
    if anzahl("kommentare"):
        teile.append("in Notizen oder Kommentaren")
    if anzahl("skripte"):
        teile.append("in Skripten (JavaScript)")
    if anzahl("links"):
        teile.append("in Link-Zielen (z. B. einer E-Mail-Adresse hinter einem Link)")
    if anzahl("seitenbeschriftungen"):
        teile.append("in Seitenbeschriftungen")
    satz = []
    if teile:
        satz.append(f"Personenbezogene Daten stehen auch außerhalb der Seiten: {_aufzaehlung(teile)}.")
    if vermutet:
        wo = _aufzaehlung(list(dict.fromkeys(_KANAL_NAMEN.get(k, k) for k, _ in sorted(vermutet))))
        satz.append(f"In {wo} steht vermutlich ein Name (geschrieben wie ein Dateiname, z. B. „Antrag_Nachname_"
                    f"Vorname“) – personenbezogene Daten sind nicht auszuschließen.")
    anhaenge = [art for kanal, art in ungeprueft if kanal == "anhaenge"]
    sonst = [kanal for kanal, _ in ungeprueft if kanal != "anhaenge"]
    if anhaenge:
        arten = ", ".join(dict.fromkeys(anhaenge))
        wer = "Eine angehängte Datei konnte" if len(anhaenge) == 1 else f"{len(anhaenge)} angehängte Dateien konnten"
        satz.append(f"{wer} nicht geprüft werden ({arten}) und kann personenbezogene Daten enthalten.")
    if sonst:
        was = _aufzaehlung(list(dict.fromkeys(_KANAL_NAMEN.get(k, k) for k in sonst)))
        satz.append(f"{was} ließen sich nicht lesen und können personenbezogene Daten enthalten.")
    satz.append("Diese Teile sieht man beim Durchblättern nicht, sie werden aber mit hochgeladen. In der geschwärzten "
                "Ausgabe werden sie entfernt – bitte nur die Ausgabe weitergeben, nicht das Original.")
    return " ".join(satz)


def nebenkanaele_pruefen(doc, aktive, whitelist=(), immer_schwaerzen=(), profil: str = "hoch", kundenliste=None,
                         meldungen=None, warnungen=None) -> dict:
    """Prüft die Nebenkanäle eines geöffneten PDFs (vor bake) mit denselben Detektoren wie die Seiten:
    Dokumenteigenschaften (Info, XMP), Lesezeichen, Anhänge (Name, Beschreibung, Inhalt – Text, XML, Office, PDF
    rekursiv; Portfolio), XFA-Formulardaten, Notizen/Kommentare (nebenkanaele.nebenkanaele_lesen).

    Rückgabe {"metadaten": n, "lesezeichen": n, "anhaenge": n, "xfa": bool, "personenbezug": bool}: n = Anzahl der
    Einträge des Kanals (Eigenschaft, Lesezeichen, Anhang) mit personenbezogenen Daten; xfa = XFA-Formulardaten mit
    personenbezogenen Daten; personenbezug = irgendwo gefunden (auch in Skripten, Link-Zielen, Seitenbeschriftungen,
    Notizen) oder nicht auszuschließen (Anhang nicht lesbar, Name in Dateinamen-Schreibweise).
    Werte in Dateinamen-Schreibweise („Antrag_Mustermann_Max.docx“) werden zusätzlich als Wörter gelesen – in einem
    eigenen Durchgang der Erkennung (zusammen mit dem Originalwert las die Namenserkennung Bruchstücke als Person);
    Namen von Anhängen bringt nebenkanaele.py schon in Wörtern mit („Antrag.Schmidt.Peter.pdf“). Programm- und
    Gerätefelder (Creator, Producer, CreatorTool) und ein Gerätename am Anfang des Titels („RICOH MP C3004“) zählen
    nur mit einem ausdrücklichen Personennamen, einer E-Mail-Adresse oder IBAN; was im Titel nach dem Gerätenamen
    steht, wird vorsichtig geprüft (jedes namensartige Wort zählt). Standardtitel („Unbenannt“, „Dokument1“, „Scan
    2024-05-03“) zählen nie. Vorsicht-Regel (_name_im_dateinamen): ein bekannter Vorname neben einem namensartigen
    Wort oder ein bekannter, nicht mehrdeutiger Nachname zählt auch ohne Fund der Erkennung – in Dokumenteigenschaften
    und Anhangnamen auch ohne Dateinamen-Schreibweise („Scan Max Mustermann“).
    Bei personenbezug: Meldung NEBENKANAL_FUND (Warnung; analysiere_pdf macht daraus einen Hinweis, wenn auf den
    Seiten ohnehin geschwärzt wird) – die Ausgabe entfernt diese Teile, deshalb schreibt schwaerze_pdf dann auch ohne
    Fund auf den Seiten eine bereinigte Ausgabe (als _PRUEFEN)."""
    ergebnis = dict(NEBENKANAELE_LEER)
    try:
        eintraege = list(_nebenkanaele.nebenkanaele_lesen(doc))
    except Exception as e:  # nebenkanaele_lesen wirft eigentlich nie – sicherheitshalber: nicht auszuschließen
        eintraege = [_nebenkanaele.NebenkanalText("anhaenge", 0, f"Nebenkanäle ({type(e).__name__})", "", False)]
    eintraege = [e for e in eintraege if not _standardtitel(e)]
    wissen = _wissen_modul()
    nie_woerter = _nie_wortmengen(whitelist)
    betroffen: set = set()
    pruefbar = [e for e in eintraege if e.pruefbar and e.text.strip()]
    programm = [e for e in pruefbar if e.kanal == "programm"]
    inhalt, lesarten_alle = [], []
    for e in pruefbar:
        if e.kanal == "programm":
            continue
        inhalt.append(e)
        # Werte in Dateinamen-Schreibweise („Microsoft Word - Antrag_Mustermann_Max.docx“): ihre Lesarten in Wörtern
        # („Antrag Mustermann Max“) prüft die Erkennung in einem EIGENEN Durchgang – zusammen mit dem Originalwert las
        # die Namenserkennung „Vorlage Kündigung“ + „…Kündigung.docx“ als Person (Befund Runde 3: Fehlalarm im Titel)
        lesarten_alle.extend(e._replace(text=lesart) for lesart in _lesarten(e.text))
    try:
        betroffen = _nebenkanal_funde(inhalt, aktive, whitelist, immer_schwaerzen, profil, kundenliste)
        if lesarten_alle:
            betroffen |= _nebenkanal_funde(lesarten_alle, aktive, whitelist, immer_schwaerzen, profil, kundenliste)
        betroffen |= {(e.kanal, e.einheit) for e in programm if _programm_mit_person(e.text, wissen, nie_woerter)}
    except Exception:  # eine kaputte Regel darf die Analyse nicht abbrechen – dann gilt nichts als geprüft
        eintraege = [x._replace(pruefbar=False) if x in pruefbar else x for x in eintraege]
        pruefbar = []
    gefunden = set(betroffen)
    vermutet = set()                        # (Kanal, Einheit): Name in Dateinamen-Schreibweise (Vorsicht-Regel)
    for e in pruefbar:
        if e.kanal in ("programm", "xfa", "skripte") or (e.kanal, e.einheit) in gefunden:
            continue
        if e.kanal == "anhaenge" and e.art != "Name des Anhangs":
            continue                        # Inhalte von Anhängen prüft die Erkennung (Text, Tabelle, Office …)
        # locker: kurze Etiketten (Seitenbeschriftungen) und der Rest einer Eigenschaft nach einem Gerätenamen
        # („RICOH MP C3004 – Scan Mustermann“) – dort zählt jedes namensartige Wort, das kein Allerweltswort ist
        locker = e.kanal == "seitenbeschriftungen" or e.art.endswith(_nebenkanaele.ART_NACH_GERAET)
        # frei: Dokumenteigenschaften und Namen von Anhängen auch ohne Dateinamen-Schreibweise („Scan Max Mustermann“)
        frei = e.kanal in ("metadaten", "anhaenge")
        zeilen = e.text.splitlines() if "\n" in e.text else []
        if (_name_im_dateinamen(e.text, wissen, nie_woerter, locker=locker, frei=frei)
                or any(_name_im_dateinamen(z, wissen, nie_woerter, locker=locker, frei=frei) for z in zeilen)):
            vermutet.add((e.kanal, e.einheit))
    betroffen |= vermutet
    ungeprueft = []                         # (Kanal, Art) nicht lesbarer Teile, die nicht schon Funde haben
    for e in eintraege:
        if e.pruefbar:
            continue
        if (e.kanal, e.einheit) not in gefunden:
            ungeprueft.append((e.kanal, re.sub(r"^Inhalt des Anhangs \((.*)\)$", r"\1", e.art)))
        betroffen.add((e.kanal, e.einheit))
    for schluessel in ("metadaten", "lesezeichen", "anhaenge"):
        ergebnis[schluessel] = len({(k, e) for k, e in betroffen if _ZAEHLER_JE_KANAL.get(k) == schluessel})
    ergebnis["xfa"] = any(k == "xfa" for k, _ in betroffen)
    ergebnis["personenbezug"] = bool(betroffen)
    if ergebnis["personenbezug"]:
        _melde(meldungen, warnungen, "warnung", "NEBENKANAL_FUND",
               _nebenkanal_meldungstext(gefunden, ungeprueft, vermutet - gefunden))
    return ergebnis


def _nebenkanal_funde(pruefbar: list, aktive, whitelist, immer_schwaerzen, profil, kundenliste) -> set:
    """{(Kanal, Einheit)} der lesbaren Nebenkanal-Texte, in denen die Detektoren personenbezogene Daten finden.
    Alle Texte werden in EINEM Textmodell geprüft (durch Leerzeilen getrennt) und die Funde über die Rückabbildung
    des Modells ihren Einheiten zugeordnet."""
    betroffen: set = set()
    if pruefbar:
        teile, grenzen, pos = [], [], 0
        for e in pruefbar:
            t = e.text.strip()
            teile.append(t)
            grenzen.append((pos, pos + len(t), e))
            pos += len(t) + 2
        text = "\n\n".join(teile)
        dok = dokument_aus_text(text)
        dok.nebenkanal = True               # Organe nach Nr. 6 nie im Nebenkanal lesbar (_organe_lesbar)
        funde = _analysiere_dokument(dok, set(aktive), list(whitelist or ()), list(immer_schwaerzen or ()),
                                     profil=profil, kundenliste=kundenliste, hinweise=[], warnungen=[],
                                     meldungen=[])
        seite = dok.seiten[0]
        herkunft = [i for i, c in enumerate(text) if c != "\n"]
        abbildung = [herkunft[g] if 0 <= g < len(herkunft) else -1 for g in seite.abbildung]
        anfaenge = [g[0] for g in grenzen]
        for f in funde:
            if not _personenbezug_fund(f):
                continue
            for st in f.get("stellen") or ():
                for i in range(st["start"], st["ende"]):
                    j = abbildung[i] if 0 <= i < len(abbildung) else -1
                    if j < 0:
                        continue
                    k = bisect_right(anfaenge, j) - 1
                    if k >= 0 and grenzen[k][0] <= j < grenzen[k][1]:
                        betroffen.add((grenzen[k][2].kanal, grenzen[k][2].einheit))
                    break
    return betroffen


# ----------------------------------------------------------------------
# PDF-Analyse
# ----------------------------------------------------------------------
def _ocr_noetig(seite) -> str:
    """Vertrags-API ocr_noetig(seite) -> 'nein' | 'seite' | 'bilder' (mit Rückfall auf ist_scan_seite)."""
    if hasattr(_ocr, "ocr_noetig"):
        return _ocr.ocr_noetig(seite)
    return "seite" if _ocr.ist_scan_seite(seite) else "nein"


class _AlterOcrDienst:
    """Rückfall auf die alten Funktionen (ocr_textpage), wenn ocr.py noch keinen OcrDienst hat."""

    def __init__(self, doc):
        self.doc = doc

    def woerter(self, pdf_pfad, seite_nr0, dpi=300, clip=None):
        seite = self.doc[seite_nr0]
        tp, warnung = _ocr.ocr_textpage(seite)
        if tp is None:
            return [], warnung
        woerter = [(w[0], w[1], w[2], w[3], w[4]) for w in tp.extractWORDS()
                   if clip is None or fitz.Rect(w[:4]).intersects(clip)]
        return woerter, warnung

    def abbrechen(self):
        pass

    def schliessen(self):
        pass


def _woerter_zu_text(woerter) -> str:
    """OCR-Wörter (x0, y0, x1, y1, text) zu Zeilen zusammensetzen (dieselbe Zeilenbildung wie das Modell)."""
    return "\n".join(" ".join(str(w[4]) for w in zeile) for zeile in woerter_zu_zeilen(woerter))


def _hat_xfa(doc) -> bool:
    return hat_xfa(doc)


def _bildfunde(doc, dok, profil, ergebnis, warnungen, hinweise) -> list:
    """Bildfunde (fotos.py): Lichtbilder auf Ausweiskopien, in „maximal“ auch alle Bilder und Fotobereiche – samt
    Meldungen. Scheitert die Bildprüfung, wird das gemeldet und die Analyse geht ohne Bildfunde weiter."""
    try:
        from . import fotos as _fotos
        pruefung = _fotos.dokument_pruefen(doc, dok, profil, ergebnis.get("ocr_cache"))
    except Exception as e:
        _melde(ergebnis["meldungen"], warnungen, "warnung", "BILDER_UNGEPRUEFT",
               f"Bildprüfung fehlgeschlagen ({type(e).__name__}) – Fotos und Ausweiskopien bitte selbst ansehen.")
        return []
    for art, code, text, seite in pruefung["meldungen"]:
        _melde(ergebnis["meldungen"], warnungen if art == "warnung" else hinweise, art, code, text, seite)
    return list(pruefung["funde"])


_NER_VORLADEN: dict = {}                 # einmal je Prozess: {"faden": Thread} (_ner_vorladen)
_NER_VORLADEN_SPERRE = threading.Lock()


def _ner_laden_still() -> None:
    try:
        lade_ner()
    except Exception:  # noqa: BLE001 - ein Fehler zeigt sich beim Aufruf der Analyse (Meldung NAMEN_INAKTIV)
        pass


def _ner_vorladen(aktive) -> None:
    """Das Sprachmodell der Namenserkennung (beim ersten Dokument eines Prozesses rund 2 s) in einem Hilfsfaden laden,
    während das PDF gelesen wird und die KI antwortet (Torverletzungen V-T8-01/V-T8-02): die Ladezeit überlagert die
    Wartezeit, und „Abbrechen“ wirkt auch währenddessen (_ner_abwarten)."""
    if "namen" not in aktive:
        return
    with _NER_VORLADEN_SPERRE:
        if "faden" in _NER_VORLADEN:
            return
        faden = threading.Thread(target=_ner_laden_still, name="NER-Vorladen", daemon=True)
        _NER_VORLADEN["faden"] = faden
    faden.start()


def _ner_abwarten(abbruch) -> bool:
    """Wartet auf das Vorladen (_ner_vorladen) und sieht dabei alle 50 ms nach dem Abbruch; True = abgebrochen."""
    faden = _NER_VORLADEN.get("faden")
    while faden is not None and faden.is_alive():
        if abbruch is not None and abbruch.is_set():
            return True
        faden.join(0.05)
    return abbruch is not None and abbruch.is_set()


def analysiere_pdf(pdf_pfad: Path, aktive: set[str], whitelist: list[str], immer_schwaerzen: list[str],
                   melde=None, fortschritt=None, abbruch=None, ocr=None, profil: str = "hoch",
                   kundenliste=None, lauf=None) -> dict:
    """Öffnet ein PDF (liest Scans per OCR), baut das Seitenmodell und liefert alle Funde.

    melde(text): Fortschrittstext; fortschritt(seite_1basiert, seiten_gesamt); abbruch: threading.Event
    (bei is_set() sofort aufhören, fehler='Abgebrochen'); ocr: OcrDienst oder None (dann eigener Dienst).
    Rückgabe zusätzlich zu Phase 1: "modell" (Dokument, nur im Speicher), "felder", "profil", "meldungen",
    "text_lesbar"; Funde im Format v2 (id, stellen, quellen, sicherheit, hinweis); "nebenkanaele" (siehe
    nebenkanaele_pruefen: {"metadaten", "lesezeichen", "anhaenge", "xfa", "personenbezug"}).
    Keine PDF (Bild, Webseite … mit der Endung .pdf): fehler mit Erklärung, Meldung KEIN_PDF (R-01). Von MuPDF
    reparierte Datei: Warnung DATEI_REPARIERT (R-11). Personenbezogene Daten in Nebenkanälen: Warnung
    NEBENKANAL_FUND (R-04)."""
    pdf_pfad = Path(pdf_pfad)
    aktive = set(aktive)
    ergebnis = {"datei": pdf_pfad, "funde": [], "warnungen": [], "hinweise": [], "fehler": None,
                "seiten": 0, "ocr_seiten": 0, "ocr_cache": {}, "meldungen": [], "modell": None, "felder": [],
                "profil": profil, "text_lesbar": False, "nie": list(whitelist or []),
                "immer": list(immer_schwaerzen or []), "aktive": sorted(aktive),
                "nebenkanaele": dict(NEBENKANAELE_LEER)}
    warnungen, hinweise, meldungen = ergebnis["warnungen"], ergebnis["hinweise"], ergebnis["meldungen"]
    _ki.abbruch_merken(abbruch)            # auch eine Anfrage des KI-Detektors (Nebenkanäle) bricht sofort ab (KI-06)

    def abgebrochen():
        ergebnis["fehler"] = "Abgebrochen"
        _melde(meldungen, None, "fehler", "ABGEBROCHEN", "Abgebrochen")
        return ergebnis

    try:
        doc = fitz.open(pdf_pfad)
    except Exception as e:
        ergebnis["fehler"] = f"Konnte nicht geöffnet werden: {e}"
        _melde(meldungen, None, "fehler", "NICHT_LESBAR", ergebnis["fehler"])
        return ergebnis
    keine_pdf = keine_pdf_meldung(doc, pdf_pfad)       # vor jedem Seitenzugriff (R-01: sonst Absturz)
    if keine_pdf:
        doc.close()
        ergebnis["fehler"] = keine_pdf
        _melde(meldungen, None, "fehler", "KEIN_PDF", keine_pdf)
        return ergebnis
    eigener_dienst = None
    repariert = datei_repariert(doc)
    try:
        if doc.needs_pass:
            ergebnis["fehler"] = "Passwortgeschützt — übersprungen."
            _melde(meldungen, None, "fehler", "KENNWORT", ergebnis["fehler"])
            return ergebnis
        # vor jeder Änderung (bake, Drehung, Ebenen): eine nötige Reparatur jetzt auslösen (R-11, späte Reparatur)
        repariert = reparatur_erzwingen(doc)
        ergebnis["seiten"] = len(doc)
        ergebnis["nebenkanaele"] = nebenkanaele_pruefen(doc, aktive, whitelist, immer_schwaerzen, profil=profil,
                                                        kundenliste=kundenliste, meldungen=meldungen,
                                                        warnungen=warnungen)
        for nr, art in sorted(bild_schaeden(pdf_pfad).items()):
            _melde(meldungen, warnungen, "warnung", "BILD_BESCHAEDIGT", bildschaden_meldungstext(nr, art), nr)
        vorbereitung = dokument_vorbereiten(doc)
        if vorbereitung.get("dokument") is not None and vorbereitung["dokument"] is not doc:
            alt, doc = doc, vorbereitung["dokument"]          # Ebenen: neu geöffnete Fassung
            repariert = repariert or datei_repariert(alt)
            alt.close()
        if vorbereitung.get("xfa"):
            _melde(meldungen, warnungen, "warnung", "XFA", "XFA-Formular: Feldinhalte können nicht geprüft werden")
        if vorbereitung.get("bake_fehler"):
            _melde(meldungen, warnungen, "warnung", "FORMULAR_EINGEBRANNT",
                   f"Formularfelder konnten nicht eingebrannt werden: {vorbereitung['bake_fehler']}")
        elif vorbereitung["zaehler"].get("formularfelder"):
            _melde(meldungen, None, "hinweis", "FORMULAR_EINGEBRANNT",
                   f"{vorbereitung['zaehler']['formularfelder']} Formularfeld(er) gelesen – die Werte werden "
                   f"wie Seitentext geprüft.")
        _ner_vorladen(aktive)              # Sprachmodell im Hintergrund, während OCR und KI lesen (V-T8-01/02)
        dienst = ocr
        if dienst is None:
            if hasattr(_ocr, "OcrDienst"):
                try:
                    eigener_dienst = _ocr.OcrDienst()
                except Exception as e:
                    _melde(meldungen, warnungen, "warnung", "OCR_FEHLER", f"OCR-Dienst konnte nicht gestartet werden: {e}")
                    eigener_dienst = _AlterOcrDienst(doc) if hasattr(_ocr, "ocr_textpage") else None
            elif hasattr(_ocr, "ocr_textpage"):
                eigener_dienst = _AlterOcrDienst(doc)
            dienst = eigener_dienst
        try:
            dok = dokument_aufbauen(doc, pdf_pfad, ocr=dienst, ocr_cache=ergebnis["ocr_cache"], melde=melde,
                                    fortschritt=fortschritt, abbruch=abbruch, warnungen=warnungen,
                                    hinweise=hinweise, meldungen=meldungen, vorbereitung=vorbereitung)
        except Abgebrochen:
            return abgebrochen()
        _kaum_lesbar_nachpruefen(doc, ergebnis["ocr_cache"], meldungen, warnungen, hinweise)
        ergebnis["funde"] = bildfunde = _bildfunde(doc, dok, profil, ergebnis, warnungen, hinweise)
        # Ohne jeden Text: sind alle Seiten wirklich leer (nichts gezeichnet), gibt es nichts zu prüfen (unten)
        alle_seiten_leer = not dok.text.strip() and nur_leere_seiten(doc)
        # Netz: hat MuPDF trotzdem erst beim Lesen der Seiten repariert, gilt die Datei ebenso als repariert
        repariert = repariert or datei_repariert(doc)
        if repariert:
            _melde(meldungen, warnungen, "warnung", "DATEI_REPARIERT", reparatur_meldungstext(leere_seiten(doc)))
    finally:
        if eigener_dienst is not None:
            try:
                eigener_dienst.schliessen()
            except Exception:
                pass
        doc.close()

    dok.nie = list(whitelist or [])            # für Schwärzung/Restrisiko (eigene Daten der Nutzerin)
    dok.aktive = sorted(aktive)                # gewählte Kategorien (Restrisiko: Religion nur, wenn gewählt)
    # Meldungen, deren Ursache bis in die Ausgabe wirkt: die Schwärzung übernimmt sie mit dem Modell und legt die
    # Ausgabe dann als _PRUEFEN ab (R-07; ohne Modell stellt sie die Gründe aus Lesbarkeit und Zustand der Datei
    # selbst fest). Vor jeder Rückgabe neu vermerkt – auch Meldungen der Erkennung zählen (_leckrelevant_merken).
    _leckrelevant_merken(dok, meldungen)
    ergebnis["modell"] = dok
    ergebnis["felder"] = list(dok.felder)
    ergebnis["ocr_seiten"] = sum(1 for s in dok.seiten if s.ocr_modus == "seite" and s.ocr_woerter)
    if not dok.text.strip():
        if alle_seiten_leer:
            # Nichts gezeichnet – kein Text, kein Bild, keine Linie (Befund Runde 3): dort steht nachweislich nichts. Ein
            # Hinweis statt der Warnung KEIN_TEXT – die Ausgabe darf „fertig“ heißen, und die Oberfläche kündigt kein
            # „_PRUEFEN“ an. Ein Scan ist nie in diesem Sinn leer: er bleibt KEIN_TEXT (leckrelevant).
            _melde(meldungen, hinweise, "hinweis", "LEERE_SEITEN",
                   "Die Datei enthält nur leere Seiten – dort steht nichts, es gibt nichts zu schwärzen.")
        else:
            _melde(meldungen, warnungen, "warnung", "KEIN_TEXT", "Kein Text lesbar — weder direkt noch per OCR.")
        _leckrelevant_merken(dok, meldungen)
        return ergebnis
    ergebnis["text_lesbar"] = True
    if ergebnis["ocr_seiten"]:
        _melde(meldungen, warnungen, "warnung", "OCR_GELESEN",
               f"{ergebnis['ocr_seiten']} Seite(n) per OCR gelesen. OCR kann sich verlesen — Ergebnis bitte "
               f"besonders sorgfältig prüfen!")
    if abbruch is not None and abbruch.is_set():
        return abgebrochen()
    # KI-Zweitprüfung (nur eingeschaltet, nur LM Studio auf diesem Rechner): das Modell liest die Seiten hier – mit
    # Fortschritt und Abbruch –, der Detektor "ki.zweitpruefung" nimmt die Antworten aus dem Zwischenspeicher
    try:
        ki_text = _ki.vorab(dok, melde=melde, abbruch=abbruch)
    except _ki.KiAbbruch:
        return abgebrochen()
    if ki_text:
        _melde(meldungen, hinweise, "hinweis", "KI_ZWEITPRUEFUNG", ki_text)
    if melde:
        melde(f"   Erkennung läuft: {pdf_pfad.name} …")
    # „Abbrechen“ wirkt auch nach der KI (V-T8-01): beim Warten auf das Sprachmodell, zwischen den Erkennungsregeln und
    # danach – ein abgebrochenes Dokument hat keine (halben) Funde
    if _ner_abwarten(abbruch):
        return abgebrochen()
    try:
        funde = _analysiere_dokument(dok, aktive, whitelist, immer_schwaerzen, profil=profil,
                                     kundenliste=kundenliste, lauf=lauf, hinweise=hinweise,
                                     warnungen=warnungen, meldungen=meldungen, abbruch=abbruch)
    except Abgebrochen:
        return abgebrochen()
    if abbruch is not None and abbruch.is_set():
        return abgebrochen()
    ergebnis["funde"] = funde
    ergebnis["funde"] += bildfunde                  # Lichtbilder; „maximal“: Bilder und Fotobereiche (fotos.py)
    if any(any(st.get("an", True) for st in f.get("stellen") or ()) for f in ergebnis["funde"]):
        # Auf den Seiten wird ohnehin geschwärzt, die Ausgabe entfernt die Nebenkanäle sowieso: dann ist der Fund in
        # den Nebenkanälen keine Warnung (nichts zu tun), sondern ein Hinweis
        _zum_hinweis(meldungen, warnungen, hinweise, "NEBENKANAL_FUND")
    if lauf is not None and hasattr(lauf, "aufnehmen"):
        lauf.aufnehmen(ergebnis)
    if "namen" in aktive and lade_ner() is None:
        _melde(meldungen, warnungen, "warnung", "NAMEN_INAKTIV",
               "Namenserkennung inaktiv: " + (ner_fehler() or "Modell fehlt."))
    _leckrelevant_merken(dok, meldungen)
    return ergebnis


# ----------------------------------------------------------------------
# Weitergabe zwischen den Dokumenten eines Laufs
# ----------------------------------------------------------------------
def _belegte_stellen(funde) -> dict:
    belegt: dict = {}
    for f in funde:
        for st in f.get("stellen", []):
            belegt.setdefault(st["seite"], []).append((st["start"], st["ende"]))
    for liste in belegt.values():
        liste.sort()
    return belegt


def _ueberlappt(belegt: dict, seite: int, s: int, e: int) -> bool:
    liste = belegt.get(seite, [])
    i = bisect_right(liste, (s, float("inf")))
    for j in (i - 1, i):
        if 0 <= j < len(liste) and liste[j][0] < e and s < liste[j][1]:
            return True
    return any(a < e and s < b for a, b in liste[max(0, i - 3):i + 3])


def _naechstes_pseudonym(funde) -> str:
    vergeben = set()
    for f in funde:
        m = re.fullmatch(r"\[PERSON ([A-Z]|\d+)\]", str(f.get("ersatz") or ""))
        if m:
            w = m.group(1)
            vergeben.add(ord(w) - 65 if len(w) == 1 and w.isalpha() else int(w) - 1)
    i = 0
    while i in vergeben:
        i += 1
    return _pseudonym(i)


def _nur_angeboten(ergebnis: dict) -> set:
    """Hinweis-Kategorien eines Analyse-Ergebnisses (aus seiner Schutzstufe und seinen Kategorien)."""
    if "aktive" not in ergebnis:
        return set()
    return hinweis_kategorien(ergebnis.get("profil"), ergebnis.get("aktive") or ())


def _kundenanschriften_uebernehmen(ergebnisse: list) -> int:
    """Befund Punkt 6: Eine als „vermutlich Firmenanschrift“ abgewählt angebotene Anschrift, die ein anderes Dokument
    desselben Laufs als Kundenanschrift angehakt hat, ist die Anschrift der Kundin bzw. des Kunden (ihr eigener
    Briefkopf): ihre Stellen werden angehakt. Die Analyse hat sie selbst abgewählt, nicht die Nutzerin – der Lauf läuft
    vor jeder Entscheidung der Nutzerin. Rückgabe: Anzahl angehakter Stellen."""
    kunde = set()
    for e in ergebnisse:
        for f in e["funde"]:
            if (f["kategorie"] in ("strasse", "plzort") and QUELLE_FIRMENANSCHRIFT not in (f.get("quellen") or ())
                    and any(st.get("an", True) for st in f.get("stellen") or ())):
                kunde.add((f["kategorie"], fund_schluessel(f["text"], modus_fuer(f["kategorie"]))))
    neu = 0
    for e in ergebnisse:
        for f in e["funde"]:
            if QUELLE_FIRMENANSCHRIFT not in (f.get("quellen") or ()) or not _alle_abgewaehlt(f):
                continue
            if (f["kategorie"], fund_schluessel(f["text"], modus_fuer(f["kategorie"]))) not in kunde:
                continue
            for st in f["stellen"]:
                st["an"] = True
                neu += 1
            f["quellen"] = sorted((set(f["quellen"]) - {QUELLE_FIRMENANSCHRIFT}) | {"weitergabe"})
            f["hinweis"] = HINWEIS_LAUF_KUNDENANSCHRIFT
    return neu


def weitergabe_anwenden(ergebnisse: list) -> int:
    """Lauf-übergreifend: Namen und Kennungen aus allen Ergebnissen in allen anderen Dokumenten suchen
    (ganzwort_stellen auf deren Modell) und als neue Stellen/Funde ergänzen (quelle "weitergabe").

    Vorhandene Stellen bleiben unverändert (auch abgewählte: NIE-Liste, Satzanfang, Entscheidung der Nutzerin).
    Neue Stellen sind abgewählt, wenn ihre Kategorie im Ziel nur angeboten wird (Hinweis-Kategorie der
    Schutzstufe) oder der vorhandene Fund im Ziel ganz abgewählt ist – eine Weitergabe hakt nie etwas an, das
    die Nutzerin abgewählt hat. Stellen der Gesundheitskategorien (angeboten oder angehakt) und der übrigen
    Hinweis-Kategorien blockieren keine neue Stelle: ein Name in „Diabetes bei Herrn Meier“ wird trotzdem ergänzt
    (wie in der Analyse, Schritt 5). Rückgabe: Anzahl neuer Stellen."""
    gueltig = [e for e in ergebnisse or [] if e and e.get("modell") is not None and not e.get("fehler")]
    neu_gesamt = _kundenanschriften_uebernehmen(gueltig)
    for ziel in gueltig:
        dok = ziel["modell"]
        nie = _NieHuellen(dok, ziel.get("nie") or [])
        nur_hinweis = _nur_angeboten(ziel)
        getrennt = nur_hinweis | _gesundheit_kategorien()
        # Nachbesserung 11 (OB-1): ein bloßes KI-Angebot (abgewählt – eine Entscheidung des Programms, nicht der
        # Nutzerin) sperrt die Weitergabe eines geschwärzten Werts nicht: sonst blieb die Vertragsnummer aus Datei A in
        # Datei B lesbar, wo das Modell die ganze Zeile als Kennung nannte. Seine eigenen Stellen bleiben (keine Doppel)
        sperrend = [f for f in ziel["funde"] if not _nur_ki_angebot(f)]
        belegt = _belegte_stellen([f for f in sperrend if f["kategorie"] not in getrennt])
        belegt_angebot = _belegte_stellen([f for f in sperrend if f["kategorie"] in getrennt])
        # Namen blockiert nur eine Namens- oder IMMER-Stelle: in einer Stelle einer anderen Kategorie (Arbeitgeber,
        # Ort, E-Mail) bekommt ein Name seine eigene Stelle – wie in der Analyse (_eingebettete_namen)
        belegt_namen = _belegte_stellen([f for f in sperrend if f["kategorie"] in ("namen", "begriff")])
        vorhandene = {(f["kategorie"], fund_schluessel(f["text"], modus_fuer(f["kategorie"]))): f
                      for f in ziel["funde"]}
        for quelle in gueltig:
            if quelle is ziel:
                continue
            for fund in list(quelle["funde"]):
                kategorie = fund["kategorie"]
                modus = modus_fuer(kategorie)
                if kategorie == "begriff" or (kategorie != "namen" and modus != "kennung"):
                    continue
                if fund.get("anzeige") == ANZEIGE_BESTANDTEIL or _nicht_weitergeben(fund):
                    continue          # Bestandteile nur mit ihrer Person (Mehrdeutigkeit); Titel, Firmenanschriften
                schl = (kategorie, fund_schluessel(fund["text"], modus))
                ziel_fund = vorhandene.get(schl)
                angebot = kategorie in nur_hinweis
                if (ziel_fund is not None and not angebot and _nur_ki_angebot(ziel_fund)
                        and not _nur_ki_angebot(fund) and any(st.get("an", True) for st in fund.get("stellen", []))):
                    # Nachbesserung 10, Runde 2 (V-T8-04): ein bloßes KI-Angebot im Ziel (abgewählt, Entscheidung des
                    # Programms, nicht der Nutzerin) sperrt die Weitergabe eines geschwärzten Werts nicht – sonst
                    # bliebe der Name dort lesbar, den die Weitergabe ohne die KI-Zweitprüfung geschwärzt hätte
                    for st in ziel_fund.get("stellen", []):
                        st["an"] = True
                    ziel_fund["quellen"] = sorted(set(ziel_fund.get("quellen") or ()) | {"weitergabe"})
                    ziel_fund["hinweis"] = _hinweise_verbinden(
                        *[t for t in str(ziel_fund.get("hinweis") or "").split("; ") if t != HINWEIS_KI_ANGEBOT],
                        HINWEIS_WEITERGABE)
                    neu_gesamt += len(ziel_fund.get("stellen", []))
                an = not angebot and not (ziel_fund is not None and _alle_abgewaehlt(ziel_fund))
                ziel_belegt = (belegt_angebot if kategorie in getrennt
                               else belegt_namen if kategorie == "namen" else belegt)
                eigene_lagen = _belegte_stellen([ziel_fund]) if ziel_fund is not None else {}
                texte = list(dict.fromkeys([fund["text"]] + [st.get("text") or "" for st in fund.get("stellen", [])
                                                             if st.get("an", True)]))
                neue = []
                for t in texte:
                    if not t.strip():
                        continue
                    for s, e in ganzwort_stellen(dok, t, modus):
                        if nie.umhuellt(s, e):
                            continue
                        for nr, ls, le in dok.lokal(s, e):
                            if _ueberlappt(ziel_belegt, nr, ls, le) or _ueberlappt(eigene_lagen, nr, ls, le):
                                continue
                            neue.append({"seite": nr, "start": ls, "ende": le, "an": an,
                                         "text": dok.seiten[nr].text[ls:le]})
                            ziel_belegt.setdefault(nr, []).append((ls, le))
                            ziel_belegt[nr].sort()
                            if ziel_belegt is belegt_namen:      # eine neue Namensstelle blockiert auch Kennungen
                                belegt.setdefault(nr, []).append((ls, le))
                                belegt[nr].sort()
                if not neue:
                    continue
                neue.sort(key=lambda st: (st["seite"], st["start"]))
                if ziel_fund is None:
                    ersatz = fund.get("ersatz") or _platzhalter(kategorie)
                    if kategorie == "namen":
                        ersatz = _naechstes_pseudonym(ziel["funde"])
                    erste = neue[0]
                    g = dok.global_(erste["seite"], erste["start"])
                    ziel_fund = {"id": f"f{len(ziel['funde']) + 1}", "kategorie": kategorie,
                                 "anzeige": fund.get("anzeige") or _anzeige(kategorie), "text": erste["text"],
                                 "ersatz": ersatz, "seiten": [], "anzahl": 0,
                                 "kontext": _kontext_text(dok.text, g, g + len(erste["text"])),
                                 "stellen": [], "quellen": ["weitergabe"], "sicherheit": fund.get("sicherheit", 0.5),
                                 "hinweis": _hinweise_verbinden(_angebots_hinweis(kategorie) if angebot else None,
                                                                *_geerbte_hinweise(fund), HINWEIS_WEITERGABE)}
                    ziel["funde"].append(ziel_fund)
                    vorhandene[schl] = ziel_fund
                elif "weitergabe" not in ziel_fund.get("quellen", []):
                    ziel_fund["quellen"] = sorted(set(ziel_fund.get("quellen", [])) | {"weitergabe"})
                ziel_fund["stellen"] = sorted(ziel_fund.get("stellen", []) + neue,
                                              key=lambda st: (st["seite"], st["start"]))
                ziel_fund["anzahl"] = len(ziel_fund["stellen"])
                if not dok.aus_text:
                    ziel_fund["seiten"] = sorted({st["seite"] + 1 for st in ziel_fund["stellen"]})
                neu_gesamt += len(neue)
    return neu_gesamt
