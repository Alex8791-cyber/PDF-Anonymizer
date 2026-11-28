"""Detektor "ki.zweitpruefung": zweite Erkennung durch das in LM Studio geladene Sprachmodell (nur eigener Rechner).

Läuft nur bei eingeschalteter KI-Zweitprüfung (anonymisierer.ki.aktiv()). Das Modell liest jede Seite (lange Seiten
in Teilen) und nennt personenbezogene Werte. Übernommen wird nur, was es als eindeutig („sicher“) einstuft, was
wörtlich im Text steht und dessen Gestalt zur Art passt – dann an jeder Ganzwort-Stelle im Dokument (Quelle
"ki.zweitpruefung", Sicherheit 0.6).

Die Regeln bleiben maßgeblich: die KI ergänzt nur, sie nimmt nie eine Schwärzung weg (Grundsatz „nur verschärfen“;
die Analyse lässt bei überlappenden Stellen die angehakte Kategorie und den Regel-Fund vor dem KI-Fund gewinnen).
Geschwärzt wird nur in angehakten Kategorien (alle_treffer filtert). Ein einzelnes Wort als Name zählt nur, wenn es
groß beginnt und keine Ziffer enthält; Orte ohne Postleitzahl übernimmt die KI nicht (zu unscharf).

Gestalt je Art (Befund KI-11): eine Telefonnummer braucht mindestens 6 Ziffern, eine E-Mail-Adresse ein @, eine IBAN
ihre gültige Prüfziffer, ein Geburtsdatum Datumsgestalt (und kein Datum in der Zukunft), eine Kennung eine Ziffer;
ein langer Wert wird auf seine kennungsartigen Teile beschränkt. Passt die Gestalt nicht, gilt der Wert, was seine
Gestalt hergibt – sonst wird er wie ein Name geprüft (Alltagswörter, Etiketten und Rollen fallen dort heraus). Die
Kategorie folgt der Gestalt bzw. dem Lexikon (Befund KI-17): Steuer-ID, SV-Nummer, IBAN, IP-Adresse, Kfz-Kennzeichen …
nach den Mustern der Regeln (auch mit dem Etikett davor im Text), Medikament gegenüber Diagnose nach der
Wissensbasis bzw. einer Dosis; ist diese Kategorie nicht angehakt, gilt die bisherige (Vertrag bzw. Diagnose).

Ist das Dokument vorab gelesen (ki.vorab, mit Fortschritt und Abbruch), nimmt der Detektor nur den Zwischenspeicher
und fragt selbst nie an (Befund KI-06: dort wirkte „Abbrechen“ nicht; nach einem Ausfall fragte er erneut an). Ist
LM Studio nicht erreichbar, liefert der Detektor nichts – die Analyse meldet das (Meldung KI_ZWEITPRUEFUNG).
"""

from __future__ import annotations

import datetime
import re

from .. import ki, muster, wissen
from ..seitenmodell import ganzwort_stellen_viele, modus_fuer
from . import ALLE_PROFILE, Treffer, detektor

QUELLE = "ki.zweitpruefung"
SICHERHEIT = 0.6
KATEGORIEN = frozenset({"namen", "strasse", "plzort", "geburt", "telefon", "email", "iban", "vertrag", "kfz",
                        "diagnose", "medikament", "steuerid", "svnr", "kvnr", "kindergeld", "steuernr", "fin",
                        "kreditkarte", "ausweis", "mandat", "ip"})

# Anrede und Titel vor einem Namen gehören nicht zur Stelle ("Herr Dr. Thomas Meier" -> "Thomas Meier")
_VORSATZ_RE = re.compile(r"^(?:(?:Herrn?|Frau|Fr\.|Hr\.|Dr\.(?:\s?(?:med|rer\.\s?nat|jur|phil|dent)\.)?|Prof\.|"
                         r"Dipl\.-\w+\.?|Mag\.|Ing\.)\s+)+")
_NAMENSWORT_RE = re.compile(r"[^\W\d_][^\W\d_'’.-]*(?:[-'’][^\W\d_]+)*\.?")
_PARTIKEL = frozenset({"von", "van", "de", "der", "den", "di", "da", "del", "du", "le", "la", "zu", "zur", "vom",
                       "ten", "ter", "al", "el", "bin", "y"})
_ARTIKEL = frozenset({"der", "den", "dem", "die", "das", "des"})     # nie am Anfang eines Namens ("der Kunde")
_PLZORT_RE = re.compile(r"^\d{4,5}\s+\S")
_STRASSE_RE = re.compile(r"\d|(?i:stra(?:ss|ß)e|str\.|weg|gasse|platz|allee|ring|damm|ufer|chaussee)")
# Rechtsformen und Firmenzusätze: ein „Name“ mit ihnen ist eine Organisation ("Versicherungs AG")
_RECHTSFORM_RE = re.compile(r"(?i)^(?:gmbh|ag|kg|ohg|gbr|mbh|se|kgaa|ug|e\.?v\.?|e\.?k\.?|eg|vvag|inc\.?|ltd\.?|"
                            r"llc|plc|co\.?|&)$")

# Gestalt der Daten-Arten
_TELEFON_RE = re.compile(r"\+?\(?\d[\d \t/().\-]{4,}\d")
_EMAIL_RE = re.compile(r"(?i)[\w.+\-]+\s*(?:@|[(\[]\s*at\s*[)\]])\s*[\w\-]+(?:\s*(?:\.|[(\[]\s*(?:dot|punkt)\s*[)\]])"
                       r"\s*[\w\-]+)+")
_IBAN_RE = re.compile(r"(?i)\b[A-Z]{2}\s?\d{2}(?:\s?[A-Z0-9]){10,30}\b")
_MONAT = r"(?:jan(?:uar)?|j[aä]n(?:ner)?|feb(?:ruar)?|m[aä]r(?:z)?|apr(?:il)?|mai|jun[i]?|jul[i]?|aug(?:ust)?|" \
         r"sep(?:t(?:ember)?)?|okt(?:ober)?|nov(?:ember)?|dez(?:ember)?)\.?"
_DATUM_RE = re.compile(r"(?i)\b(?:\d{1,2}\.\s?\d{1,2}\.\s?(\d{4}|\d{2})|\d{1,2}\.\s?" + _MONAT + r"\s?(\d{4})|"
                       r"(\d{4})-\d{2}-\d{2}|\d{1,2}/\d{1,2}/(\d{4}))(?!\d)")
_IPV4_RE = re.compile(r"^(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)$")
_DOSIS_RE = re.compile(r"(?i)\b\d+(?:[.,]\d+)?\s?(?:mg|µg|mcg|g|ml|i\.?\s?e\.?|ie|tbl\.?|tabletten?|tropfen|hub|"
                       r"kapseln?|einheiten)\b")
# Reihenfolge der Kategorien nach Gestalt (die spezifischere zuerst, wie muster.KATEGORIE_PRIORITAET)
_GESTALT_KATEGORIEN = ("iban", "steuerid", "svnr", "kvnr", "kindergeld", "steuernr", "fin", "kreditkarte", "ausweis",
                       "mandat", "email", "kfz", "telefon")
_KENNUNG_TEIL_RE = re.compile(r"(?<![\w])(?=[\w./\-]*\d)[\w][\w./\-]*(?:[ \t](?=[\w./\-]*\d)[\w][\w./\-]*)*")
_BETRAG_RE = re.compile(r"^\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?$|^\d+,\d{2}$")


def _kein_name(wort: str) -> bool:
    """Rollen-, Berufs- und Etikettwörter, Anreden und Organisationen sind keine Namen ("Versicherungsnehmer")."""
    w = wissen.normalisieren(wort.rstrip("."))
    return (wissen.ist_anrede_titel(wort) or wissen.ist_allowlist(wort)
            or any(w in wissen.menge(liste) for liste in ("etiketten_person", "berufe", "sachnamen")))


def _mehrdeutig(wort: str) -> bool:
    """Ein Wort, das auch ein Alltagswort ist ("Regen", "Wald"): als Name nur mit Anrede davor."""
    return wissen.ist_allerweltswort(wort) or wissen.ist_mehrdeutig(wort)


def _organisation(woerter: list) -> bool:
    """Ein Wort des „Namens“ ist eine Rechtsform oder eine Organisation der Erlaubnisliste (und kein bekannter Vor- oder
    Familienname): "Versicherungs AG", "Allianz Versicherung" sind keine Personen (Befund KI-11)."""
    for w in woerter:
        if _RECHTSFORM_RE.match(w):
            return True
        if wissen.ist_allowlist(w) and not (wissen.ist_nachname(w) or wissen.ist_vorname(w)):
            return True
    return False


def _name(wert: str) -> list:
    """[("namen", name, suchtext)] – der Name ohne Anrede/Titel; ein mehrdeutiges einzelnes Wort ("Wald") nur dort,
    wo es mit seiner Anrede steht (suchtext "Herr Wald"), sonst gar nicht – „im Wald“ bleibt stehen. Keine Namen:
    Abkürzungen ("Nr.", "Tel."), kurze Versalwörter ("EUR"), Organisationen ("Versicherungs AG")."""
    kern = _VORSATZ_RE.sub("", wert).strip(" ,;:")
    woerter = kern.split()
    if not woerter or len(woerter) > 5 or len(kern) > 60 or any(ch.isdigit() for ch in kern):
        return []
    if woerter[0].casefold() in _ARTIKEL:
        return []
    echte = []
    for w in woerter:
        if w.casefold() in _PARTIKEL:
            continue
        if not _NAMENSWORT_RE.fullmatch(w) or not w[0].isupper() or len(w.rstrip(".")) < 2 and len(woerter) == 1:
            return []
        echte.append(w)
    if not echte or all(_kein_name(w) for w in echte) or _organisation(woerter):
        return []
    if len(echte) == 1 and ((echte[0].endswith(".") and len(echte[0].rstrip(".")) <= 4)
                            or (echte[0].isupper() and len(echte[0]) <= 3)):
        return []                                      # Abkürzung ("Nr.", "Tel.") oder Kürzel ("EUR")
    if len(echte) == 1 and (_kein_name(echte[0]) or _mehrdeutig(echte[0])):
        anrede = wert[:len(wert) - len(kern)].strip() if wert.endswith(kern) else ""
        if not anrede:
            return []
        varianten = [anrede]
        if anrede.split()[0] in ("Herr", "Herrn"):          # „Herr Wald“ steht auch als „Herrn Wald“ im Text
            rest = anrede.split()[1:]
            varianten = [" ".join([a, *rest]) for a in ("Herr", "Herrn")]
        return [("namen", kern, f"{v} {kern}") for v in varianten]
    return [("namen", kern, kern)]


def _iban_gueltig(wert: str) -> bool:
    roh = re.sub(r"\s+", "", wert).upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{10,30}", roh):
        return False
    zahl = "".join(str(int(c, 36)) for c in roh[4:] + roh[:4])
    return int(zahl) % 97 == 1


def _geburtsjahr_plausibel(treffer) -> bool:
    """Ein Geburtsdatum liegt nicht in der Zukunft und nicht mehr als 125 Jahre zurück (zweistellige Jahre: offen)."""
    jahr = next((g for g in treffer.groups() if g), None)
    if jahr is None or len(jahr) != 4:
        return True
    heute = datetime.date.today().year
    return heute - 125 <= int(jahr) <= heute


def _umfeld(text: str, wert: str) -> str:
    """Text derselben Zeile vor dem ersten Vorkommen des Werts (für das Etikett: „Ausweis-Nr.: T22000129“)."""
    muster_wert = r"\s+".join(re.escape(t) for t in wert.split())
    m = re.search(muster_wert, text or "") if muster_wert else None
    if m is None:
        return ""
    vorn = text[max(0, m.start() - 40):m.start()]
    return vorn.rsplit("\n", 1)[-1]


def _gestalt_kategorie(wert: str, umfeld: str = "") -> str | None:
    """Kategorie, deren Muster (der Regeln) den ganzen Wert erfasst – allein oder mit dem Etikett davor."""
    if _IPV4_RE.fullmatch(wert):
        return "ip"
    for kategorie in _GESTALT_KATEGORIEN:
        # eine IBAN mit falscher Prüfziffer (verlesen) bleibt eine IBAN – wie bei den Regeln (Hinweis „Prüfziffer“)
        streng = kategorie != "iban"
        try:
            if any(s.start == 0 and s.ende == len(wert) and (getattr(s, "streng", True) or not streng)
                   for s in muster.stellen(kategorie, wert)):
                return kategorie
            if umfeld:
                text = umfeld + wert
                if any(s.start <= len(umfeld) and s.ende >= len(text) and (getattr(s, "streng", True) or not streng)
                       for s in muster.stellen(kategorie, text)):
                    return kategorie
        except Exception:  # noqa: BLE001 - ein Muster darf die KI-Prüfung nie stören
            continue
    return None


def _kennung(wert: str, umfeld: str = "") -> list:
    """Kennung nach Gestalt: braucht eine Ziffer und mindestens 4 Buchstaben/Ziffern; Kategorie nach den Mustern der
    Regeln (Kfz-Kennzeichen, Steuer-ID, SV-Nummer … – sonst Vertrags-/Kundennummer). Ein langer Wert (ein Satz, eine
    ganze Seite) zählt nur mit seinen kennungsartigen Teilen (Befund KI-11: sonst [VERTRAGS-NR] über die ganze Seite)."""
    if not any(ch.isdigit() for ch in wert) or sum(ch.isalnum() for ch in wert) < 4:
        return []
    if len(wert) <= 45 and len(wert.split()) <= 9:
        gestalt = _gestalt_kategorie(wert, umfeld)
        if gestalt is not None:
            return [(gestalt, wert, wert)]
        woerter = wert.split()
        if len(woerter) > 1 and re.search(r"[.:]$", woerter[0]) and not any(ch.isdigit() for ch in woerter[0]):
            return _kennung(" ".join(woerter[1:]), umfeld + woerter[0] + " ")   # Etikett davor: "Kundennr. 4711"
        if _DATUM_RE.fullmatch(wert) or _BETRAG_RE.match(wert):
            return []                                 # ein Datum oder Betrag ist keine Kennung
        return [("vertrag", wert, wert)]
    aus = []
    for m in _KENNUNG_TEIL_RE.finditer(wert):
        teil = m.group(0).strip(" .,;:")
        if teil != wert and len(teil) <= 45:
            aus += [z for z in _kennung(teil) if z not in aus]
    return aus


def _daten(art: str, wert: str, umfeld: str = "") -> list:
    """Telefon, E-Mail, IBAN, Geburtsdatum, Kennung: nach der Gestalt der Art, sonst nach der Gestalt, die der Wert hat;
    ohne Ziffer und ohne @ wird er wie ein Name geprüft."""
    if art == "email":
        m = _EMAIL_RE.search(wert)
        if m:
            return [("email", m.group(0), m.group(0))]
    elif art == "iban":
        m = _IBAN_RE.search(wert)
        if m and _iban_gueltig(m.group(0)):
            return [("iban", m.group(0), m.group(0))]
    elif art == "telefon":
        m = _TELEFON_RE.search(wert)
        if m and sum(ch.isdigit() for ch in m.group(0)) >= 6 and not _DATUM_RE.fullmatch(m.group(0).strip()):
            gestalt = _gestalt_kategorie(m.group(0).strip(), umfeld)
            kategorie = gestalt if gestalt in ("iban", "kreditkarte", "steuerid", "svnr", "kvnr") else "telefon"
            return [(kategorie, m.group(0).strip(), m.group(0).strip())]
    elif art == "geburtsdatum":
        m = _DATUM_RE.search(wert)
        if m and len(wert.replace(m.group(0), " ").split()) <= 2:
            datum = m.group(0)
            return [("geburt", datum, datum)] if _geburtsjahr_plausibel(m) else []
    if any(ch.isdigit() for ch in wert):
        if _DATUM_RE.fullmatch(wert.strip()):
            return []                                 # ein Datum ist keine Kennung (Geburtsdatum s. o.)
        email = _EMAIL_RE.search(wert)
        if email and email.group(0) == wert:
            return [("email", wert, wert)]
        return _kennung(wert, umfeld)
    if "@" in wert:
        return []
    # Umdeutung: ein Wert ohne Ziffer ist keine Kennung, Nummer oder Datum – höchstens ein Name, den das Modell falsch
    # eingeordnet hat ("Sedlbauer" als Kennung): er wird wie ein Name geprüft; ein bekannter Familienname bleibt auch
    # ohne Anrede geschwärzt (wie bisher unter der falschen Art – Wörter, die auch Familienname sind, nie frei)
    namen = _name(wert)
    if not namen and len(wert.split()) == 1 and wert[:1].isupper() and wissen.ist_nachname(wert.rstrip(".")):
        namen = [("namen", wert.rstrip("."), wert.rstrip("."))]
    return namen


def _anschrift(wert: str) -> list:
    """Anschrift je Teil (Straße | PLZ Ort): ein Teil höchstens 6 Wörter (längere nur mit den Anschriften, die die
    Muster der Regeln darin finden); PLZ + Ort nicht mit einem Alltagswort als Ort ("4180 Euro")."""
    aus = []
    for teil in re.split(r"\s*[,;]\s*|\s+·\s+", wert):
        teil = teil.strip()
        if len(teil) < 4:
            continue
        if len(teil.split()) > 6:
            for kategorie in ("strasse", "plzort"):
                try:
                    stellen = muster.stellen(kategorie, teil)
                except Exception:  # noqa: BLE001
                    stellen = []
                for s in stellen:
                    stueck = teil[s.start:s.ende].strip()
                    if len(stueck) >= 4 and (kategorie, stueck, stueck) not in aus:
                        aus.append((kategorie, stueck, stueck))
            continue
        if _PLZORT_RE.match(teil):
            ort = teil.split(None, 1)[1].split()
            erstes = ort[0] if ort else ""
            if len(ort) > 4 or not erstes[:1].isupper() or (
                    (wissen.ist_allerweltswort(erstes) or erstes.isupper()) and not wissen.ist_ort(" ".join(ort))
                    and not any(s.start == 0 and s.ende >= len(teil) for s in muster.stellen("plzort", teil))):
                continue
            aus.append(("plzort", teil, teil))
        elif _STRASSE_RE.search(teil) and re.search(r"[^\W\d_]{2,}", teil):
            aus.append(("strasse", teil, teil))
    return aus


def _gesundheit(wert: str) -> list:
    """Gesundheitsangabe: Medikament (Wissensbasis oder Dosis) oder Diagnose. Ein einzelnes Alltags-, Etikett-, Sach-,
    Orts- oder Berufswort und eine Abkürzung ohne Eintrag der Wissensbasis sind keine Gesundheitsangabe ("Dienstag",
    "Nr."); ein längerer Text (mehr als 8 Wörter oder 80 Zeichen – ein Satz, eine Seite) zählt nur mit den Begriffen
    der Wissensbasis darin."""
    woerter = wert.split()
    diagnose, medikament = wissen.ist_diagnose(wert), wissen.ist_medikament(wert)
    if len(woerter) > 8 or len(wert) > 80:
        aus = []
        if diagnose:
            aus.append(("diagnose", diagnose, diagnose))
        if medikament:
            aus.append(("medikament", medikament, medikament))
        return aus
    if len(woerter) == 1 and not (diagnose or medikament):
        w = woerter[0]
        if wissen.ist_nachname(w.rstrip(".")):
            pass                                      # auch ein Familienname: bleibt (nie frei)
        elif not any(ch.isalpha() for ch in w) or (w.endswith(".") and len(w.rstrip(".")) <= 4) \
                or (w.isupper() and len(w) <= 3) or wissen.ist_allerweltswort(w) or wissen.ist_allowlist(w) \
                or wissen.ist_ort(w) or wissen.ist_beruf(w) or wissen.ist_anrede_titel(w) \
                or any(wissen.normalisieren(w.rstrip(".")) in wissen.menge(liste)
                       for liste in ("etiketten_person", "sachnamen")):
            return []
    kategorie = "medikament" if (medikament or _DOSIS_RE.search(wert)) and not (
        diagnose and not medikament) else "diagnose"
    return [(kategorie, wert, wert)]


def zerlegen(art: str, wert: str, umfeld: str = "") -> list:
    """[(kategorie, wert, suchtext)] eines Funds des Modells: Namen ohne Anrede, Anschriften je Teil (Straße |
    PLZ Ort), Daten nach ihrer Gestalt (Kategorie nach den Mustern der Regeln), Gesundheitsangaben als Medikament oder
    Diagnose. Geschwärzt wird wert an jeder Stelle, an der suchtext steht. umfeld: Text vor dem Wert (Etikett)."""
    wert = " ".join(str(wert or "").split())
    if len(wert) < 2:
        return []
    if art == "name":
        return _name(wert)
    if art == "anschrift":
        return _anschrift(wert)
    if art == "gesundheit":
        return _gesundheit(wert)
    if art in ("telefon", "email", "iban", "geburtsdatum", "kennung"):
        return _daten(art, wert, umfeld)
    return []


def _angehakt(kategorie: str, art: str, wert: str, aktive) -> str | None:
    """Die Kategorie nach Gestalt, wenn sie angehakt ist – sonst die bisherige der Art (Kennung: Vertrag, Gesundheit:
    Diagnose), wenn diese angehakt ist (nie weniger Schutz als bisher), sonst keine."""
    if kategorie in aktive:
        return kategorie
    bisher = ki.kategorie_fuer(art, wert)
    if bisher in aktive and kategorie != "namen" and bisher not in ("strasse", "plzort"):
        return bisher
    return None


@detektor("ki.zweitpruefung", KATEGORIEN, ALLE_PROFILE)
def ki_zweitpruefung(dok, kontext):
    """Personenbezogene Werte, die das lokale Sprachmodell eindeutig erkennt (nur mit eingeschalteter KI)."""
    if not ki.aktiv():
        return []
    d = ki.dienst()
    if d is None:
        return []
    schluessel = ki.dokument_schluessel(dok)
    nur_speicher = d.vorab_gelesen(schluessel)
    if not nur_speicher and d.modell() is None:
        return []
    gesucht: dict = {}                     # modus -> {suchtext: (kategorie, wert)}
    for teil in ki.teile(dok):
        try:
            funde = d.personendaten(teil, dokument=schluessel, nur_zwischenspeicher=nur_speicher,
                                    abbruch=None if nur_speicher else ki.aktueller_abbruch())
        except ki.KiAbbruch:
            return []                           # abgebrochen: die Analyse hört gleich selbst auf
        except ki.KiFehler as e:
            d.fehler.append(str(e))
            break
        for f in funde or ():
            if not f.get("sicher"):
                continue
            art, roh = f.get("art", ""), f.get("text", "")
            for kategorie, wert, such in zerlegen(art, roh, _umfeld(dok.text, " ".join(str(roh).split()))):
                kategorie = _angehakt(kategorie, art, wert, kontext.aktive)
                if kategorie:
                    gesucht.setdefault(modus_fuer(kategorie), {}).setdefault(such, (kategorie, wert))
    treffer = []
    for modus, je_such in gesucht.items():
        for such, stellen in ganzwort_stellen_viele(dok, list(je_such), modus).items():
            kategorie, wert = je_such[such]
            for s, e in stellen:
                if such != wert:                # "Herr Wald": nur der Name wird Stelle
                    i = dok.text[s:e].casefold().rfind(wert.casefold())
                    if i < 0:
                        continue
                    s, e = s + i, s + i + len(wert)
                treffer.append(Treffer(s, e, kategorie, QUELLE, SICHERHEIT))
    return treffer
