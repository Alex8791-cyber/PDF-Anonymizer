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
ihre gültige Prüfziffer, ein Geburtsdatum Datumsgestalt (und kein Datum in der Zukunft), eine Kennung eine Ziffer.
Passt die Gestalt nicht, gilt der Wert, was seine Gestalt hergibt – sonst wird er wie ein Name geprüft. Die
Kategorie folgt der Gestalt bzw. dem Lexikon (Befund KI-17): Steuer-ID, SV-Nummer, IBAN, IP-Adresse, Kfz-Kennzeichen …
nach den Mustern der Regeln (auch mit dem Etikett davor im Text), Medikament gegenüber Diagnose nach der
Wissensbasis bzw. einer Dosis; ist diese Kategorie nicht angehakt, gilt die bisherige (Vertrag bzw. Diagnose).
Schutzregel (zerlegen): was die Zerlegung vor der Gestaltprüfung schwärzte, bleibt, außer es kann kein geheimer Wert
sein („Dienstag“, „Nr.“, „17“, ein Betrag) – lange Werte, Namen, Gesundheitsangaben und Codes bleiben also geschwärzt.

Beweislast (Nachbesserung 11, Runde 3, Grundsatz P1): jede Herabstufung eines KI-Funds – verworfen (Schutzregel) oder
nur angeboten (unpassende Gestalt UEB-1, Hauptwort hinter einem Artikel) – braucht den positiven Beleg, dass jedes Wort
harmlos ist (harmlos_belegt: geschlossene Listen der Wissensbasis und keine Namenslesart in irgendeiner Schreibweise).
Ein unbekanntes Wort, ein kurzes groß geschriebenes Wort („Do“, „Um“), eine Initiale, ein klein geschriebener Name
(„huber“), ein Wort mit Ziffer, Apostroph, Namenspartikel, in Versalien oder mit Großbuchstaben außerhalb des deutschen
Alphabets verhindert sie: der Fund bleibt geschwärzt wie in daa58e4. Bietet die Prüfung einen ganzen Satz an (V-T8-03),
bleiben darin an den Stellen des Satzes geschwärzt: im Satz als Kennung jedes nicht belegt harmlose Wort, im
Gesundheitssatz jeder Name und jede Zahl (K2).

Ist das Dokument vorab gelesen (ki.vorab, mit Fortschritt und Abbruch), nimmt der Detektor nur den Zwischenspeicher
und fragt selbst nie an (Befund KI-06: dort wirkte „Abbrechen“ nicht; nach einem Ausfall fragte er erneut an). Ist
LM Studio nicht erreichbar, liefert der Detektor nichts – die Analyse meldet das (Meldung KI_ZWEITPRUEFUNG).
"""

from __future__ import annotations

import datetime
import re

from .. import kennungsformen, ki, muster, wissen
from ..seitenmodell import ganzwort_stellen_viele, modus_fuer
from . import ALLE_PROFILE, Treffer, detektor

QUELLE = "ki.zweitpruefung"
# Ein ganzer Satz oder eine ganze Seite als Gesundheitsangabe oder Kennung (Gestalt passt nicht zur Art; Torverletzung
# V-T8-03): die Schutzregel behält den Wert, er wird aber nur ANGEBOTEN (abgewählt, eigener Prüfgrund der Ausgabe) –
# schwärzen -> melden; was die Regeln darin finden, bleibt geschwärzt
QUELLE_ANGEBOT = "ki.zweitpruefung.angebot"
SICHERHEIT = 0.6
KATEGORIEN = frozenset({"namen", "strasse", "plzort", "geburt", "telefon", "email", "iban", "vertrag", "kfz",
                        "diagnose", "medikament", "steuerid", "svnr", "kvnr", "kindergeld", "steuernr", "fin",
                        "kreditkarte", "ausweis", "mandat", "ip"})

# Anrede und Titel vor einem Namen gehören nicht zur Stelle ("Herr Dr. Thomas Meier" -> "Thomas Meier")
_VORSATZ_RE = re.compile(r"^(?:(?:Herrn?|Frau|Fr\.|Hr\.|Dr\.(?:\s?(?:med|rer\.\s?nat|jur|phil|dent)\.)?|Prof\.|"
                         r"Dipl\.-\w+\.?|Mag\.|Ing\.)\s+)+")
_NAMENSWORT_RE = re.compile(r"[^\W\d_][^\W\d_'’.-]*(?:[-'’][^\W\d_]+)*\.?")
_PARTIKEL = frozenset({"von", "van", "de", "der", "den", "di", "da", "del", "du", "le", "la", "zu", "zur", "vom",
                       "ten", "ter", "al", "el", "bin", "y", "della", "dello", "dalla", "delle", "dos"})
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
# Nachbesserung 11 (KI-17): eine Kennung direkt hinter einem Ausweiswort derselben Zeile („legte den Personalausweis
# L01X00T47 vor“, „Reisepass C01X00T47“) ist eine Ausweisnummer; eine Kennung in Gestalt einer amtlichen Ausweis-/
# Passnummer (9 Zeichen des amtlichen Zeichenvorrats, wahlweise mit Prüfziffer) wird als Ausweisnummer geschwärzt,
# wenn „Vertrags-/Kundennummern“ abgewählt ist (_angehakt) – vorher blieb sie dann ungeschwärzt
_AUSWEIS_WORT_RE = re.compile(r"(?i)\b(?:personalausweis|ausweis|reisepass|kinderreisepass|pass|passport|"
                              r"f(?:ü|ue)hrerschein|aufenthaltstitel|aufenthaltserlaubnis)(?:es)?\b[^\w\n]{0,6}$")
_AUSWEIS_WERT_RE = re.compile(r"(?=[A-Z0-9]*\d)[A-Z0-9]{6,14}")
_AUSWEIS_GESTALT_RE = re.compile(r"[CFGHJKLMNPRTVWXYZ][CFGHJKLMNPRTVWXYZ0-9]{8}\d?")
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


def _name(wert: str, bisher: bool = False) -> list:
    """[("namen", name, suchtext)] – der Name ohne Anrede/Titel; ein mehrdeutiges einzelnes Wort ("Wald") nur dort,
    wo es mit seiner Anrede steht (suchtext "Herr Wald"), sonst gar nicht – „im Wald“ bleibt stehen. Keine Namen:
    Abkürzungen ("Nr.", "Tel."), kurze Versalwörter ("EUR"), Organisationen ("Versicherungs AG"). bisher=True: ohne
    diese drei Ausschlüsse (Zerlegung vor der Gestaltprüfung, Grundlage der Schutzregel in zerlegen)."""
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
    if not echte or all(_kein_name(w) for w in echte) or (not bisher and _organisation(woerter)):
        return []
    if not bisher and len(echte) == 1 and ((echte[0].endswith(".") and len(echte[0].rstrip(".")) <= 4)
                                           or (echte[0].isupper() and len(echte[0]) <= 3)):
        return []                                      # Abkürzung ("Nr.", "Tel.") oder Kürzel ("EUR")
    if len(echte) == 1 and (_kein_name(echte[0]) or _mehrdeutig(echte[0])
                            or (not bisher and _nie_geheim_wort(echte[0], "name"))):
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
    Regeln (Kfz-Kennzeichen, Steuer-ID, SV-Nummer … – sonst Vertrags-/Kundennummer). Aus einem langen Wert (ein Satz,
    eine ganze Seite) nur die kennungsartigen Teile; den ganzen Wert behält die Schutzregel in zerlegen()."""
    if not any(ch.isdigit() for ch in wert) or sum(ch.isalnum() for ch in wert) < 4:
        return []
    if len(wert) <= 45 and len(wert.split()) <= 9:
        gestalt = _gestalt_kategorie(wert, umfeld)
        if gestalt is not None:
            return [(gestalt, wert, wert)]
        if _AUSWEIS_WORT_RE.search(umfeld) and _AUSWEIS_WERT_RE.fullmatch(wert):
            return [("ausweis", wert, wert)]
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
        datum = _DATUM_RE.fullmatch(wert.strip())
        if datum:                                     # ein Datum ist keine Kennung: höchstens ein Geburtsdatum
            return [("geburt", wert.strip(), wert.strip())] if _geburtsjahr_plausibel(datum) else []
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
    Muster der Regeln darin finden); PLZ + Ort nicht mit einem Alltagswort als Ort ("4180 Euro"). Was davon geheim
    sein kann, behält die Schutzregel in zerlegen() wie bisher."""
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
    "Nr."); aus einem längeren Text (mehr als 8 Wörter oder 80 Zeichen – ein Satz, eine Seite) die Begriffe der
    Wissensbasis. Den ganzen Wert behält die Schutzregel in zerlegen() (Art. 9: Alltagswörter wie „Brille“ bleiben)."""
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


def _zerlegen_bisher(art: str, wert: str) -> list:
    """Zerlegung vor der Gestaltprüfung (Stand vor Befund KI-11): Grundlage der Schutzregel in zerlegen()."""
    if art == "name":
        return _name(wert, bisher=True)
    if art == "anschrift":
        aus = []
        for teil in re.split(r"\s*[,;]\s*|\s+·\s+", wert):
            teil = teil.strip()
            if len(teil) < 4:
                continue
            if _PLZORT_RE.match(teil):
                aus.append(("plzort", teil, teil))
            elif _STRASSE_RE.search(teil):
                aus.append(("strasse", teil, teil))
        return aus
    if art == "kennung":
        if sum(ch.isalnum() for ch in wert) < 4:
            return []
        try:
            kfz = any(st.start == 0 and st.ende == len(wert) for st in muster.stellen("kfz", wert))
        except Exception:  # noqa: BLE001
            kfz = False
        return [("kfz" if kfz else "vertrag", wert, wert)]
    kategorie = ki.kategorie_fuer(art, wert)
    return [(kategorie, wert, wert)] if kategorie else []


_EIN_WORT_RE = re.compile(r"[^\W\d_]{2,}(?:[-'’][^\W\d_]+)*")
_KALENDER_RE = re.compile(r"(?i)^(?:montags?|dienstags?|mittwochs?|donnerstags?|freitags?|samstags?|sonnabends?|"
                          r"sonntags?|wochenendes?|" + _MONAT + r")$")
_WAEHRUNG_RE = re.compile(r"(?i)^(?:eur|euro|€|cent|ct|usd|chf|dm)$")
_BETRAG_IM_TEXT_RE = re.compile(r"(?i)(?<![\w.,])\d[\d.,]*[ \t]?(?:€|eur\b|euro\b)")
_ETIKETT_WORT_RE = re.compile(r"(?i)^[^\W\d_]+(?:nr\.?|nummer|kennzeichen|kennung|-id|-no\.)$")   # „Kundennr.“
# Nachbesserung 11, Runde 3 (K1/K2, Grundsatz P1 „Beweislast umkehren“): Jede Herabstufung eines KI-Funds (geschwärzt ->
# angeboten bzw. verworfen) braucht den positiven Beleg, dass JEDES Wort harmlos ist – vorher genügte es, dass kein Wort
# einer offenen Ausschlussliste („_KURZWOERTER“, Abkürzungsmuster, „groß geschrieben und unbekannt“ …) als Name erkannt
# wurde; „Do“, „Um“, „Mo“, „K.“, „huber“, „M3ier“, „d'Alessandro“, „Çelik“ fielen durch. Belegt harmlos ist ein Wort nur
# über geschlossene Listen der Wissensbasis (Funktionswort, nie ein Namenswert, Alltags-, Berufs-, Sach-, Etikettwort,
# Gerätekompositum, Kalenderwort in Datumsform; Zahl-, Datums- und Betragsformen nur, wo zahlen=True – im Anschrift-Zweig,
# dessen registrierte Beispiele sie brauchen) UND ohne Namenslesart (Vor- oder Familienname der Wissensbasis in
# irgendeiner Schreibweise, auch mehrdeutig). Jedes andere Wort verhindert die Herabstufung: unbekannt, groß geschrieben
# mit 1–3 Buchstaben, Initiale, klein außerhalb der Listen, mit Ziffer (jede Ziffer kann eine Lesart der Texterkennung
# sein), Apostroph, Namenspartikel, Versalien, Großbuchstabe außerhalb des deutschen Alphabets, Anrede/Titel.
_DATUM_DAVOR = frozenset({"am", "ab", "bis", "vom", "von", "seit", "zum", "zur", "im", "jeden", "jedem", "diesen",
                          "dieser", "diesem", "nächsten", "nächster", "nächstem", "kommenden", "kommender", "letzten",
                          "letzter", "vergangenen", "vergangener", "anfang", "mitte", "ende"})
_TAG_DAVOR_RE = re.compile(r"^\d{1,2}\.$")
_JAHR_DAHINTER_RE = re.compile(r"^\d{4}[.,;:!?)]*$")
_RAND_LINKS = "([{„“‚‘\"'«»"
_RAND_RECHTS = ",;:!?)]}„“‚‘\"'«»"
_WORTGESTALT_RE = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")          # nur Buchstaben, höchstens mit Bindestrich
_ZAHLFORM_RE = re.compile(r"\d+|\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+,\d{1,2}|\d{1,2}\.(?:\d{1,2}\.(?:\d{2}|\d{4})?)?")
_PRONOMEN = frozenset({"er", "sie", "es", "wir", "ihr"})
# Geschlossene Wortklassen, die in den Funktionswörtern der Wissensbasis fehlen: Präposition (auch mit Artikel
# verschmolzen), Konjunktion, Pronomen, Hilfs- und Modalverb, Zahlwort, Zeit- und Satzadverb. Klein geschrieben und ohne
# Namenslesart belegt harmlos („um“, „beim“, „wurde“, „gestern“); groß geschrieben gilt die Regel für kurze Wörter und
# die Namenslesart weiter („Um“, „Will“).
_GRAMMATIKWOERTER = frozenset("""
    um beim ins ans aufs durchs fürs ums übers unters vors hinters von zu wegen während per pro gemäß trotz statt anstatt
    außer binnen entlang innerhalb außerhalb oberhalb unterhalb seitens mittels samt nebst zwecks bezüglich hinsichtlich
    aber doch sondern denn weil dass daß ob obwohl obgleich damit sodass falls sofern soweit sobald solange bevor nachdem
    seitdem sowie sowohl weder entweder jedoch also
    ich du man sich mich dich mir dir uns euch ihm ihn ihnen dessen deren denen wer wen wem wessen was jemand niemand
    nichts etwas
    ist sind war waren wird werden wurde wurden worden gewesen geworden sei seien wäre wären hat haben hatte hatten habe
    hätte hätten kann können konnte konnten muss müssen musste mussten soll sollen sollte sollten will wollen wollte
    wollten darf dürfen durfte durften mag möchte möchten
    null eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf zwanzig dreißig hundert tausend erste ersten
    erster erstes zweite zweiten zweiter zweites dritte dritten dritter drittes nächste nächsten nächster nächstes letzte
    letzten letzter letztes
    heute gestern morgen vorgestern übermorgen bereits derzeit damals inzwischen jetzt bald sofort hier dort dann danach
    davor dabei daher darum deshalb dennoch trotzdem zudem außerdem ebenfalls leider nie immer wieder schon noch auch nur
    sehr nicht kein zwar etwa
""".split())


def namenslesart(wort: str) -> bool:
    """Kann das Wort in irgendeiner Schreibweise ein Vor- oder Familienname der Wissensbasis sein – auch ein mehrdeutiger
    („Keller“, „Mai“, „Do“, „An“), klein („huber“), in Versalien („HUBER“), in Umschrift („Mueller“) oder als Teil eines
    Bindestrich- oder Apostroph-Namens („Ng-Pfnürl“, „d'Alessandro“)? Im Zweifel (Wissensbasis beschädigt) ja."""
    w = str(wort or "").strip(_ANGEBOT_RAND)
    if not w:
        return False
    formen = [w] + [t for t in re.split(r"[-'’]", w) if len(t) >= 2 and t != w]
    try:
        return any(wissen.ist_vorname(f) or wissen.ist_nachname(f) or wissen.ist_mehrdeutig(f)
                   or wissen.ist_vorname_mehrdeutig(f) for f in formen)
    except Exception:  # noqa: BLE001 - Wissensbasis beschädigt: im Zweifel ein Name
        return True


def _namenslesart_sicher(wort: str) -> bool:
    """Ist das Wort in einer Schreibweise ein Vor- oder Familienname der Wissensbasis, der nicht zugleich ein Alltagswort
    ist („huber“, „meier“; nicht „starke“, „lange“, „braun“: mehrdeutig)? Im Zweifel (Wissensbasis beschädigt) ja."""
    w = str(wort or "").strip(_ANGEBOT_RAND)
    if not w:
        return False
    formen = [w] + [t for t in re.split(r"[-'’]", w) if len(t) >= 2 and t != w]
    try:
        return any((wissen.ist_vorname(f) or wissen.ist_nachname(f)) and not (
            wissen.ist_mehrdeutig(f) or wissen.ist_vorname_mehrdeutig(f) or wissen.ist_allerweltswort(f))
            for f in formen)
    except Exception:  # noqa: BLE001 - Wissensbasis beschädigt: im Zweifel ein Name
        return True


def _etikett_listen() -> tuple:
    return tuple(f"etiketten_{a}" for a in getattr(wissen, "ETIKETTEN_ARTEN", ("person",)))


def _in_etikett_liste(wort: str) -> bool:
    n = wissen.normalisieren(wort)
    return any(n in wissen.menge(liste) for liste in _etikett_listen())


def _abkuerzung_belegt(kern: str) -> bool:
    """Eine Abkürzung (ohne den Punkt, mindestens zwei Buchstaben – keine Initiale) der geschlossenen Listen: Etikett
    („Nr.“, „Tel.“, „geb.“, „Az.“), Funktionswort („bzw.“, „ggf.“, „lt.“) oder Abkürzung der Satzgrenzen-Liste
    („ca.“, „inkl.“, „zzgl.“)."""
    k = kern.casefold()
    if len(k) < 2:
        return False
    if kern[:1].isupper() and len(kern) <= 3:
        # „Nr.“, „Tel.“, „Az.“ – nicht ein groß geschriebenes Funktionswort mit Punkt („bei Im.“, „Am.“): dort kann ein
        # kurzer Name am Satzende stehen (Nachbesserung 11, Runde 3, Generator K3: „Rückfrage … bei Im.“)
        return k not in kennungsformen.FUNKTIONSWOERTER and (_in_etikett_liste(kern) or bool(_ABKUERZUNG_RE.match(k)))
    return (k in kennungsformen.FUNKTIONSWOERTER or k in kennungsformen.KEIN_NAMENSWERT
            or _in_etikett_liste(kern) or bool(_ABKUERZUNG_RE.match(k)))


def _in_liste(k: str) -> bool:
    """Steht das Wort in einer geschlossenen Liste harmloser Wörter: Funktionswort, nie ein Namenswert, Etikett-,
    Alltags-, Berufs- oder Sachwort der Wissensbasis, Gerätekompositum („Wasserkocher“)?"""
    kl = k.casefold()
    if kl in kennungsformen.FUNKTIONSWOERTER or kl in kennungsformen.KEIN_NAMENSWERT or _in_etikett_liste(k):
        return True
    if wissen.ist_allerweltswort(k) or wissen.ist_beruf(k) or wissen.normalisieren(k) in wissen.menge("sachnamen"):
        return True
    if k[:1].isupper():
        from .. import personenkontext
        return bool(personenkontext.geraete_kompositum(k))
    return False


def _in_datumsform(vor: str, nach: str) -> bool:
    """Steht ein Kalenderwort in Datumsform („bis Donnerstag“, „am 12. Mai“, „Juni 2026“)?"""
    v = str(vor or "").strip(_ANGEBOT_RAND.replace(".", ""))
    return v.casefold() in _DATUM_DAVOR or bool(_TAG_DAVOR_RE.match(v)) or bool(_JAHR_DAHINTER_RE.match(str(nach or "")))


def _anrede(wort: str) -> bool:
    w = str(wort or "").strip(_RAND_LINKS + _RAND_RECHTS)
    return bool(w) and (wissen.ist_anrede_titel(w) or wissen.ist_anrede_titel(w.rstrip(".")))


def _anrede_belegt(wort: str) -> bool:
    """Ist das Wort allein sicher nur eine Anrede bzw. ein Titel und kann deshalb kein geheimer Wert sein: „Herr“, „Frau“,
    „Prof.“ – ein kurzes Kürzel nur mit Punkt und ohne Namenslesart oder Namenspartikel („Dr.“, „Hr.“, „Fr.“)? Nicht
    „Di“, „Fr“, „Kd“ ohne Punkt und nicht „Di.“: ein groß geschriebenes Wort mit höchstens drei Buchstaben kann ein
    Name sein (K1)."""
    w = str(wort or "").strip(_RAND_LINKS + _RAND_RECHTS)
    if not _anrede(w):
        return False
    kern = w.rstrip(".")
    if len(kern) >= 4:
        return not namenslesart(kern)
    return w.endswith(".") and not namenslesart(kern) and not wissen.ist_partikel(kern)


def _harmloses_wort(k: str, punkt: bool, vor: str, nach: str, zahlen: bool, sachfremd: bool = False) -> bool:
    """harmlos_belegt für ein Wort aus Buchstaben (k ohne Satzzeichen; punkt: mit Punkt dahinter). sachfremd: das
    Wort steht im Dokument auch außerhalb einer Sachstelle (sachfremde_woerter)."""
    if len(k) < 2:
        return False                                  # Einzelbuchstabe/Initiale
    if k.islower() and (k in kennungsformen.FUNKTIONSWOERTER or k in kennungsformen.KEIN_NAMENSWERT):
        return True                                   # klein geschriebenes Funktionswort („an“, „das“, „vom“, „bitte“)
    if namenslesart(k):
        return False                                  # Wort mit Namenslesart („Keller“, „Do“, „huber“, „HUBER“)
    if k.islower() and k in _GRAMMATIKWOERTER:
        return True                                   # „um“, „beim“, „wurde“, „gestern“
    if _anrede(k):
        return False                                  # Anrede/Titel: zeigt eine Person an („Frau Regen“, „Dr.“)
    if punkt and len(k) <= 5 and _abkuerzung_belegt(k):
        return True                                   # „Nr.“, „Tel.“, „bzw.“, „ca.“
    if k.isupper():
        return zahlen and bool(_WAEHRUNG_RE.match(k))  # Versalien: nur die Währung eines Betrags („EUR“)
    if k[0].isupper() and len(k) <= 3:
        return False                                  # „Do“, „An“, „Um“, „Oh“, „Na“, „Im“, „Mo“, „Di“, „Du“, „Die“
    if _in_liste(k):
        # Runde 4 (V-T8-05): ein groß geschriebenes Wort einer offenen Wortklasse nur an einer Sachstelle
        return not (sachfremd and _offenes_listenwort(k))
    return bool(_KALENDER_RE.match(k)) and _in_datumsform(vor, nach)


def _offenes_listenwort(k: str) -> bool:
    """Ist das groß geschriebene Wort nur über eine offene Wortklasse belegt – Alltags-, Berufs-, Sach-, Etikett- oder
    Gerätewort, das zugleich ein Familienname sein kann („Halter“, „Garten“, „Feld“)? Nein bei einem Funktionswort
    („Bitte“, „Die“) und einem Wort, das nie ein Namenswert ist („Unbekannt“, „Entfällt“)."""
    kl = k.casefold()
    return k[:1].isupper() and kl not in kennungsformen.FUNKTIONSWOERTER and kl not in kennungsformen.KEIN_NAMENSWERT


def harmlos_belegt(wort: str, vor: str = "", nach: str = "", zahlen: bool = False,
                   gesperrt: frozenset = frozenset(), sachfremd: frozenset = frozenset()) -> bool:
    """Ist das Wort positiv als harmlos belegt (P1)? vor/nach: Nachbarwörter (Kalenderwort in Datumsform, Namensstelle);
    zahlen=True: auch Zahl-, Datums- und Betragsformen („1.250“, „00“, „4711“, „12.“) und die Währung („EUR“) – nur im
    Anschrift-Zweig von UEB-1. gesperrt: Wörter an Namensstellen des Dokuments (namensstellen, casefold). Satzzeichen
    allein sind harmlos. Nie belegt ist ein groß geschriebenes Wort an einer Namensstelle („Kunde Halter“, „Frau Regen“;
    Runde 4, V-T8-05). sachfremd: Wörter, die im Dokument auch außerhalb einer Sachstelle stehen (sachfremde_woerter,
    casefold) – ein groß geschriebenes Wort einer offenen Wortklasse („Halter“, „Regen“, „Garten“) ist dann nicht
    belegt (Runde 4, V-T8-05 ohne Etikett: „Halter wurde befragt.“, „die Morgen“)."""
    w = str(wort or "").strip().lstrip(_RAND_LINKS).rstrip(_RAND_RECHTS)
    if not any(ch.isalnum() for ch in w):
        return True
    kern = w.rstrip(".")
    if any(ch.isdigit() for ch in kern):
        return zahlen and bool(_ZAHLFORM_RE.fullmatch(w) or _ZAHLFORM_RE.fullmatch(kern))
    if not _WORTGESTALT_RE.fullmatch(kern):
        return False                                  # Apostroph („d'Alessandro“, „O'Neill“), Zeichen im Wort
    if _an_namensstelle(wort, vor, gesperrt):
        return False                                  # „Kunde Halter“, „Versicherungsnehmer: Regen“ (V-T8-05)
    if any(ch.isupper() and not ch.isascii() and ch not in "ÄÖÜ" for ch in kern):
        return False                                  # „Çelik“, „Łukasz“, „Øster“
    punkt = kern != w
    fremd = kern.casefold() in sachfremd
    if "-" in kern:
        if _harmloses_wort(kern, punkt, vor, nach, zahlen, fremd):
            return True
        return all(_harmloses_wort(t, False, "", "", zahlen, fremd) for t in kern.split("-"))
    return _harmloses_wort(kern, punkt, vor, nach, zahlen, fremd)


def alle_harmlos(text: str, zahlen: bool = False, gesperrt: frozenset = frozenset(),
                 sachfremd: frozenset = frozenset()) -> bool:
    """Ist jedes Wort des Texts positiv als harmlos belegt (harmlos_belegt)? Ein leerer Text nicht. Eine Namenspartikel
    vor einem groß geschriebenen Wort („von Regen“, „de Garage“) ist es nicht: sie kündigt einen Namen an. gesperrt:
    Wörter an Namensstellen des Dokuments (namensstellen); sachfremd: Wörter außerhalb einer Sachstelle
    (sachfremde_woerter)."""
    woerter = " ".join(str(text or "").split()).split()
    for i, w in enumerate(woerter):
        vor = woerter[i - 1] if i else ""
        nach = woerter[i + 1] if i + 1 < len(woerter) else ""
        if not harmlos_belegt(w, vor, nach, zahlen, gesperrt, sachfremd):
            return False
        if _ohne_rand(w) == w and w in _NAMENSPARTIKEL and _ohne_rand(nach)[:1].isupper():
            return False
    return bool(woerter)


def _nie_geheim_wort(wort: str, art: str, vor: str = "", gesperrt: frozenset = frozenset(),
                     sachfremd: frozenset = frozenset()) -> bool:
    """Kann dieses Wort kein Teil eines geheimen Werts sein? Nachbesserung 11, Runde 3 (P1, Beweislast umkehren): nur
    ein positiv belegtes Wort (harmlos_belegt: geschlossene Listen der Wissensbasis, keine Namenslesart in irgendeiner
    Schreibweise) sowie Anrede/Titel, Rechtsform, Währung, Kalenderwort und Organisation der Erlaubnisliste – jeweils
    ohne Namenslesart. Nie: ein Wort mit Ziffer (auch „17“, ein Betrag oder Datum: jede Ziffer kann Teil eines Werts
    sein), ein kurzes groß geschriebenes Wort („Mo“, „Um“), eine Initiale oder Abkürzung außerhalb der Listen („K.“,
    „Pfau.“), Versalien, Apostroph, Namenspartikel. Gesundheitsangaben (Art. 9: „Brille“, „Husten“): ohne Alltags-,
    Berufs- und Sachwörter. Runde 4 (V-T8-05): nie ein Wort an einer Namensstelle – direkt hinter Anrede, Titel oder
    Personen-Etikett (vor: das Wort davor) oder an einer Namensstelle des Dokuments (gesperrt: namensstellen) –, auch
    wenn es zugleich Alltags-, Rollen- oder Kalenderwort ist („Kunde Halter“ … „Halter wurde“); nie ein groß
    geschriebenes Wort einer offenen Wortklasse, das im Dokument auch außerhalb einer Sachstelle steht (sachfremd:
    „Halter wurde befragt.“, „Der Halter …“, „die Morgen“)."""
    w = wort.strip(",;()[]„“\"'!?")
    if not w or not any(ch.isalnum() for ch in w):
        return True
    if not any(ch.isalpha() for ch in w):
        return _zahl_nie_kennung(w)                       # wie daa58e4 (KI-11): „17“, „3.“, „1.250,00“, Zukunftsdatum
    if any(ch.isdigit() for ch in w):
        return False                                      # Buchstaben und Ziffern: Kennung oder OCR-Lesart („M3ier“)
    kern = w.rstrip(".:")
    if not kern or namenslesart(kern):
        return False                                      # Wörter, die auch Name sind, nie (P3)
    if _RECHTSFORM_RE.match(w) or _WAEHRUNG_RE.match(kern) or _ETIKETT_WORT_RE.match(w.rstrip(":")):
        return True                                       # „GmbH“, „e.V.“, „EUR“, „Kundennr.“
    if not _WORTGESTALT_RE.fullmatch(kern) or len(kern) < 2:
        return False                                      # Apostroph, Zeichen im Wort, Einzelbuchstabe/Initiale
    if _anrede_belegt(w):
        return True                                       # „Herr“, „Dr.“ – nicht „Di“, „Fr“
    if _an_namensstelle(wort, vor, gesperrt):
        return False                                      # „Kunde Halter“, „Frau Montag“ (Runde 4, V-T8-05)
    if _KALENDER_RE.match(kern) or wissen.ist_allowlist(kern):
        return True                                       # „Dienstag“, „Landgericht“
    if art == "gesundheit":
        k = kern.casefold()
        if w.endswith(".") and len(kern) <= 5 and _abkuerzung_belegt(kern):
            return True                                   # „Nr.“, „geb.“, „bzw.“
        return (kern.islower() and (k in kennungsformen.FUNKTIONSWOERTER or k in kennungsformen.KEIN_NAMENSWERT)) \
            or (wissen.normalisieren(kern) in wissen.menge("etiketten_person") and k not in sachfremd)
    return harmlos_belegt(w.rstrip(":"), vor, "", False, gesperrt, sachfremd)


def _nie_geheim(text: str, art: str, gesperrt: frozenset = frozenset(), sachfremd: frozenset = frozenset()) -> bool:
    """Kann der Text kein geheimer Wert sein (jedes Wort nach _nie_geheim_wort, mit dem Wort davor; Beträge „4180 Euro“
    zählen wie in daa58e4 nicht)? gesperrt: Wörter an Namensstellen des Dokuments (namensstellen); sachfremd: Wörter
    außerhalb einer Sachstelle (sachfremde_woerter)."""
    woerter = _BETRAG_IM_TEXT_RE.sub(" ", text).split()
    return all(_nie_geheim_wort(w, art, woerter[i - 1] if i else "", gesperrt, sachfremd)
               for i, w in enumerate(woerter))


def _zahl_nie_kennung(wort: str) -> bool:
    """Ist ein Wort ohne Buchstaben nie geheim: höchstens zweistellige Zahl („17“, „3.“), Betrag („1.250,00“) oder Datum
    in der Zukunft (wie daa58e4, KI-11)? Für die Schutzregel eines einzelnen Werts und die dokumentweite Suche kurzer
    Kennungen (kurze_kennung) – in einem Satz, den das Modell als Kennung nennt, bleibt jedes Wort mit Ziffer an den
    Stellen des Satzes geschwärzt (K2, satz_sperrwoerter)."""
    w = str(wort or "")
    if not w or any(ch.isalpha() for ch in w) or not any(ch.isdigit() for ch in w):
        return False
    if sum(ch.isdigit() for ch in w) <= 2 or re.fullmatch(r"\d{1,3}(?:\.\d{3})*,\d{2}", w):
        return True
    m = _DATUM_RE.fullmatch(w)
    jahr = next((g for g in m.groups() if g), None) if m else None
    return bool(jahr and len(jahr) == 4 and int(jahr) > datetime.date.today().year)


def zerlegen(art: str, wert: str, umfeld: str = "", namen: frozenset = frozenset(),
             sachfremd: frozenset = frozenset()) -> list:
    """[(kategorie, wert, suchtext)] eines Funds des Modells: Namen ohne Anrede, Anschriften je Teil (Straße |
    PLZ Ort), Daten nach ihrer Gestalt (Kategorie nach den Mustern der Regeln), Gesundheitsangaben als Medikament oder
    Diagnose. Geschwärzt wird wert an jeder Stelle, an der suchtext steht. umfeld: Text vor dem Wert (Etikett). namen:
    Wörter an Namensstellen des Dokuments (namensstellen); mit denen in umfeld und Wert nie geheim (Runde 4, V-T8-05).
    sachfremd: Wörter, die im Dokument auch außerhalb einer Sachstelle stehen (sachfremde_woerter, Runde 4).

    Schutzregel (Grundsatz „nur verschärfen“): Was die bisherige Zerlegung (vor der Gestaltprüfung) schwärzte, bleibt,
    es sei denn, der Rest nach Abzug der neuen Teile kann kein geheimer Wert sein (_nie_geheim: „Dienstag“, „Nr.“,
    „Tel. “ vor der Nummer, „17“ …). Ein einzelnes Alltagswort ohne Namenseintrag („Regen“) bleibt dann nur hinter einer
    Anrede geschwärzt („Frau Regen“). Die Gestaltprüfung senkt so nur die Über-Schwärzung durch nie geheime Werte."""
    wert = " ".join(str(wert or "").split())
    if len(wert) < 2:
        return []
    gesperrt = frozenset(namen) | namensstellen(f"{umfeld} {wert}")
    if art == "name":
        neu = _name(wert)
    elif art == "anschrift":
        neu = _anschrift(wert)
    elif art == "gesundheit":
        neu = _gesundheit(wert)
    elif art in ("telefon", "email", "iban", "geburtsdatum", "kennung"):
        neu = _daten(art, wert, umfeld)
    else:
        neu = []
    aus = list(neu)
    for kategorie, alt_wert, such in _zerlegen_bisher(art, wert):
        rest = such
        for _, _, such_neu in neu:
            rest = rest.replace(such_neu, " ")
        if not _nie_geheim(rest, art, gesperrt, sachfremd):
            if (kategorie, alt_wert, such) not in aus:
                aus.append((kategorie, alt_wert, such))
        elif (rest.strip() == such == alt_wert and _EIN_WORT_RE.fullmatch(alt_wert) and alt_wert[:1].isupper()
              and not alt_wert.isupper() and not _KALENDER_RE.match(alt_wert) and not _kein_name(alt_wert)):
            # nie geheim als Wort – als Name (kein Rollenwort) nur hinter einer Anrede
            for anrede in ("Herr", "Herrn", "Frau"):
                eintrag = ("namen", alt_wert, f"{anrede} {alt_wert}")
                if eintrag not in aus:
                    aus.append(eintrag)
    if art == "name":
        aus += [t for t in namen_ohne_herabstufung(wert, aus) if t not in aus]
    return aus


# Nachbesserung 11, Runde 3 (K1, P1/P3): nennt das Modell einen Namen, verwirft _name (wie daa58e4 und dad88a5) ein
# kurzes oder mehrdeutiges Wort ohne Anrede („Do“, „Oh“), eine Initiale („K.“), ein klein geschriebenes Wort („huber“,
# „d'Alessandro“) und ein Wort mit Ziffer („Pfnür1“) ganz – die Bezüge lassen es frei. Hat ein solches Wort die Gestalt
# eines Namens und ist es nicht positiv als harmlos belegt (harmlos_belegt, Währung, Rechtsform, Etikett, Organisation der
# Erlaubnisliste), bleibt es geschwärzt. Ein längeres mehrdeutiges Wort („Keller“) bietet nie_frei_anbieten weiter an
# (P2: mehrdeutig -> melden); ein unbekanntes Wort ohne Namensgestalt behandelt _name wie bisher.
def _namensgestalt_sicher(k: str) -> bool:
    """Hat das Wort (ohne Satzzeichen am Rand, Punkt einer Initiale erhalten) sicher die Gestalt eines Namens: Initiale
    oder groß geschriebenes Wort mit höchstens drei Buchstaben („K.“, „Do“, „Mo“), Buchstaben mit Ziffer als
    OCR-Lesart („Pfnür1“, „7ran“), Apostroph im Wort („d'Alessandro“), Großbuchstabe außerhalb des deutschen Alphabets
    („Çelmak“), Versalien mit Namenslesart („KELLER“) oder klein geschrieben mit sicherer Namenslesart („huber“)?"""
    kern = k.rstrip(".")
    if not re.search(r"[^\W\d_]", kern):
        return False
    if re.search(r"\d", kern):
        return True
    if re.search(r"[^\W\d_]['’][^\W\d_]", kern):
        return True
    if any(ch.isupper() and not ch.isascii() and ch not in "ÄÖÜ" for ch in kern):
        return True
    if kern[:1].isupper():
        return len(kern) <= 3 or (kern.isupper() and namenslesart(kern))
    kl = kern.casefold()
    return (_namenslesart_sicher(kern) and kl not in kennungsformen.FUNKTIONSWOERTER
            and kl not in kennungsformen.KEIN_NAMENSWERT and kl not in _GRAMMATIKWOERTER)


def namen_ohne_herabstufung(wert: str, teile: list) -> list:
    """[("namen", wort, wort)]: die Wörter eines Namensfunds des Modells, die zerlegen() nicht behält (teile), obwohl sie
    die Gestalt eines Namens haben (_namensgestalt_sicher) und nicht positiv als harmlos belegt sind – sie bleiben
    geschwärzt (K1)."""
    roh_wert = " ".join(str(wert or "").split())
    behalten = set()
    for _, w, s in teile:
        behalten |= {x.casefold() for x in re.findall(r"[^\W_]+", f"{w} {s}")}
    woerter = roh_wert.split()
    aus = []
    for i, roh in enumerate(woerter):
        k = _ohne_rand(roh)
        kern = k.rstrip(".")
        if not kern or all(x.casefold() in behalten for x in re.findall(r"[^\W_]+", kern)):
            continue
        vor = woerter[i - 1] if i else ""
        nach = woerter[i + 1] if i + 1 < len(woerter) else ""
        if harmlos_belegt(roh, vor, nach) or _WAEHRUNG_RE.match(kern) or _RECHTSFORM_RE.match(kern) \
                or _ETIKETT_WORT_RE.match(kern) or wissen.ist_allowlist(kern) \
                or (kern != k and len(kern) >= 2 and _abkuerzung_belegt(kern)):
            continue
        if _namensgestalt_sicher(k):
            such = k if len(kern) == 1 else kern
            if ("namen", such, such) not in aus:
                aus.append(("namen", such, such))
    return aus


# Nachbesserung 10, Runde 2 (Torverletzung V-T8-04): Die Schutzregel von zerlegen() verwirft Wörter, die als Alltags-,
# Sach-, Kalender- oder Rollenwort „kein geheimer Wert“ sein sollen, auch wenn das Modell sie als Wert nennt („Am Steuer
# saß die Morgen.“: „Morgen.“ als Telefonnummer; „Verwalter“ als Telefonnummer). Groß geschrieben kann ein solches Wort
# zugleich ein Familienname sein (P3: nie frei; P2: mehrdeutig -> melden). Es wird deshalb nicht verworfen, sondern als
# Name ANGEBOTEN (QUELLE_ANGEBOT: abgewählt, Prüfgrund KI_ANGEBOTEN, „Maximal“ schwärzt) – schwärzen -> melden
# gegenüber dem Stand vor der Gestaltprüfung, der solche Wörter überall schwärzte.
_ANGEBOT_WORT_RE = re.compile(r"[^\W\d_]{3,}(?:[-'’][^\W\d_]+)*")
_ANGEBOT_RAND = ",;:.!?()[]{}„“‚‘\"'«»"


def _name_moeglich(wort: str) -> bool:
    """Kann das groß geschriebene Wort zugleich ein Familienname sein? Nein bei Anrede oder Titel, Rechtsform, Währung,
    Etikett („Kundennr.“), Organisation der Erlaubnisliste, kurzem Versalkürzel („EUR“) und Wörtern unter 3 Buchstaben."""
    if not _ANGEBOT_WORT_RE.fullmatch(wort) or not wort[0].isupper() or (wort.isupper() and len(wort) <= 3):
        return False
    return not (wissen.ist_anrede_titel(wort) or _RECHTSFORM_RE.match(wort) or _WAEHRUNG_RE.match(wort)
                or _ETIKETT_WORT_RE.match(wort) or wissen.ist_allowlist(wort))


def _verworfene_woerter(wert: str, teile: list) -> list:
    """[(roh, wort, davor, danach)]: die Wörter eines KI-Funds, die zerlegen() verwirft – kein Wort eines Teils, den
    zerlegen() aus dem Wert selbst behält (teile; „Herr Wald“ vom Modell: nur dort). Ergänzt die Schutzregel nur die
    Anrede („Herr Regen“ für „Regen“), gilt das Wort allein als verworfen. Wie daa58e4 zählen nur die Buchstabenfolgen
    der behaltenen Teile: ein Bindestrich-Wort („Kaiser-Friedrich-Promenade“ einer behaltenen Straße) gilt als verworfen
    und wird so auch dort erfasst, wo es ohne Hausnummer steht."""
    roh_wert = " ".join(str(wert or "").split())
    behalten = set()
    for _, w, s in teile:
        if s and s in roh_wert:
            behalten |= {x.casefold() for x in re.findall(r"[^\W\d_]+", f"{w} {s}")}
    woerter = roh_wert.split()
    aus = []
    for i, roh in enumerate(woerter):
        w = roh.strip(_ANGEBOT_RAND)
        if w and w.casefold() not in behalten:
            aus.append((roh, w, woerter[i - 1] if i else "", woerter[i + 1] if i + 1 < len(woerter) else ""))
    return aus


def _verwerfen_belegt(roh: str, davor: str, danach: str, gesperrt: frozenset = frozenset(),
                      sachfremd: frozenset = frozenset()) -> bool:
    """Darf ein Wort, das zerlegen() verwirft, ohne Schwärzung bleiben (P1, Beweislast umkehren)? Nur mit positivem
    Beleg: harmlos_belegt (geschlossene Listen, keine Namenslesart), ein Wort ohne Buchstaben (Zahlen behandelt die
    Schutzregel wie daa58e4), Währung, Rechtsform, Etikettwort („Kundennr.“), Organisation der Erlaubnisliste, Anrede
    bzw. Titel allein (_anrede_belegt), Abkürzung der Listen („Tel.“, „Nr.“), Kalenderwort ohne Namenslesart. Nie: ein
    Wort hinter einer Namenspartikel („von Regen“) und (Runde 4, V-T8-05) ein Wort an einer Namensstelle („Kunde
    Halter“; gesperrt: Namensstellen des Dokuments) bzw. ein groß geschriebenes Wort einer offenen Wortklasse, das im
    Dokument auch außerhalb einer Sachstelle steht („Halter wurde befragt.“, „die Morgen“; sachfremd)."""
    k = _ohne_rand(roh)
    kern = k.rstrip(".")
    if not re.search(r"[^\W\d_]", kern):
        return True
    if _an_namensstelle(roh, davor, gesperrt):
        return False                                      # „Kunde Halter“, „Halter wurde“ (Namensstelle im Dokument)
    vor = _ohne_rand(davor)
    if vor in _NAMENSPARTIKEL and vor == davor and vor != "zu" and kern[:1].isupper() and not _KALENDER_RE.match(kern):
        return False                                      # „von Regen“, „de Garage“ – nicht „zu Hause“, „von Montag“
    if harmlos_belegt(roh, davor, danach, False, gesperrt, sachfremd):
        return True
    if any(ch.isdigit() for ch in kern):
        return False
    return bool(_WAEHRUNG_RE.match(kern) or _RECHTSFORM_RE.match(kern) or _ETIKETT_WORT_RE.match(kern)
                or wissen.ist_allowlist(kern) or _anrede_belegt(k)
                or (kern != k and len(kern) >= 2 and _abkuerzung_belegt(kern))
                or (_KALENDER_RE.match(kern) and not namenslesart(kern)))


def nie_frei_anbieten(wert: str, teile: list, gesperrt: frozenset = frozenset(),
                      sachfremd: frozenset = frozenset()) -> list:
    """[("namen", wort, wort)]: die groß geschriebenen Wörter eines KI-Funds, die zerlegen() verwirft und die zugleich
    ein Familienname sein können (_name_moeglich) – nur anbieten statt verwerfen (V-T8-04). Nachbesserung 11, Runde 3
    (K1, P1): nur ein Wort mit positivem Beleg (_verwerfen_belegt: „Morgen“, „Regen“, „Verwalter“, „Dienstag“); jedes
    andere verworfene Wort bleibt geschwärzt (verworfen_geschwaerzt: „Keller“, „Kreil-Abenthum“). Abkürzungen („Tel.“,
    „Nr.“) zählen nicht."""
    aus = []
    for roh, w, vor, nach in _verworfene_woerter(wert, teile):
        if roh.rstrip(_ANGEBOT_RAND.replace(".", "")).endswith(".") and len(w) <= 4:
            continue                                      # Abkürzung „Tel.“, „Nr.“, „Str.“
        if _name_moeglich(w) and _verwerfen_belegt(roh, vor, nach, gesperrt, sachfremd) and ("namen", w, w) not in aus:
            aus.append(("namen", w, w))
    return aus


# Nachbesserung 11, Runde 3 (K1, P1 „Beweislast umkehren“): verwirft zerlegen() ein Wort des KI-Funds (falsche Art,
# keine passende Gestalt), blieb es auf allen Bezügen frei oder wurde nur angeboten – auf daa58e4 schwärzte die
# Personenweitergabe immerhin die Teile eines angebotenen Bindestrich-Worts („Kreil-Abenthum“ -> „Kreil“, „Abenthum“).
# Jetzt bleibt jedes verworfene Wort ohne positiven Beleg (_verwerfen_belegt) geschwärzt: unbekannt („Beteiligt“),
# mit Namenslesart auch mehrdeutig („Keller“, „Mai“), kurz und groß („Di“, „Fr“), Initiale, klein außerhalb der Listen
# („huber“), mit Ziffer, Apostroph, hinter einer Namenspartikel, Versalien, Großbuchstabe außerhalb des deutschen
# Alphabets, Bindestrich-Wort mit einem solchen Teil („Wimbauer-Li“, „Kaiser-Friedrich-Promenade“).
def verworfen_geschwaerzt(wert: str, teile: list, gesperrt: frozenset = frozenset(),
                          sachfremd: frozenset = frozenset()) -> list:
    """[("namen", wort, wort)]: die Wörter eines KI-Funds, die zerlegen() verwirft und die nicht positiv als harmlos
    belegt sind (_verwerfen_belegt; gesperrt: Namensstellen, sachfremd: Wörter außerhalb einer Sachstelle des
    Dokuments) – sie bleiben im ganzen Dokument geschwärzt
    (Ausnahme wie bisher nur hinter einem unbestimmten Artikel: hauptwort_an_der_stelle, V-T8-03)."""
    aus = []
    for roh, w, vor, nach in _verworfene_woerter(wert, teile):
        if _verwerfen_belegt(roh, vor, nach, gesperrt, sachfremd):
            continue
        such = _ohne_rand(roh)
        such = such if len(such.rstrip(".")) == 1 else such.rstrip(".")      # Initiale „K.“ mit Punkt
        if such and ("namen", such, such) not in aus and not any(t[2] == such for t in teile):
            aus.append(("namen", such, such))
    return aus


def nur_anbieten(art: str, kategorie: str, such: str, roh: str) -> bool:
    """Ist der Wert ein ganzer Satz oder eine ganze Seite, die das Modell als Gesundheitsangabe (mehr als 8 Wörter oder
    80 Zeichen) bzw. als Kennung (mehr als 9 Wörter oder 45 Zeichen) meldet – und behält ihn nur die Schutzregel von
    zerlegen() (der ganze Wert des Modells)? Dann nur anbieten (QUELLE_ANGEBOT); die Teile mit passender Gestalt
    (Begriffe der Wissensbasis, Kennungen) bleiben eigene Funde."""
    if " ".join(str(roh or "").split()) != such:
        return False
    woerter = such.split()
    if art == "gesundheit" and kategorie in ("diagnose", "medikament"):
        return len(woerter) > 8 or len(such) > 80
    if art == "kennung":
        return len(woerter) > 9 or len(such) > 45
    return False


# Nachbesserung 11, Runde 1 (Torverletzung V-A10-06): nennt das Modell einen einzelnen Satz als Kennung („Die Sache
# 448812 wurde an den Regulierer weitergeleitet …“), wird der Satz nur angeboten (nur_anbieten), seine kennungsartigen
# Teile (mindestens fünf Ziffern bzw. Buchstaben mit mindestens zwei Ziffern; Datum und Betrag sind schon in _kennung
# keine Teile) aber geschwärzt wie in dad88a5. Eine ganze Seite (mehrere Sätze oder Zeilen, mehr als 30 Wörter oder 200
# Zeichen) bleibt ganz Angebot – auch ihre Teile (q11b ganze_seite_kennung: die KI schwärzt dort nichts, was die
# Regeln nicht schwärzen)
_SATZENDE_RE = re.compile(r"([^\s.!?;]+)([.!?;])[ \t]+(?=[A-ZÄÖÜ0-9])")
_ABKUERZUNG_RE = re.compile(r"(?i)^(?:[a-zäöü]|nr|dr|hr|fr|frl|tel|fax|ca|bzw|ggf|vgl|str|geb|inkl|zzgl|abs|ziff|"
                            r"prof|dipl|ing|med|jur|st|jr|sen|jun|mio|mrd|tsd|az|aktz|evtl|usw|etc|bspw|lfd|kw|"
                            r"verw|vers|kd|kto|blz|abt|zi|nachf|ehem|gem|lt)$")


def ein_satz(roh) -> bool:
    """Ist der Wert des Modells ein einzelner Satz: eine Zeile, höchstens 30 Wörter und 200 Zeichen, ohne Satzgrenze
    im Innern (Punkt, Ausrufe-/Fragezeichen oder Semikolon vor einem groß geschriebenen Wort oder einer Zahl – nicht
    hinter einer Tageszahl „12. Mai“ oder einer Abkürzung „Nr. 4711“)?"""
    text = str(roh or "").strip()
    if not text or "\n" in text or "\r" in text:
        return False
    ganz = " ".join(text.split())
    if len(ganz) > 200 or len(ganz.split()) > 30:
        return False
    for m in _SATZENDE_RE.finditer(ganz):
        vor, zeichen = m.group(1), m.group(2)
        if zeichen == "." and (re.fullmatch(r"\d{1,2}", vor) or _ABKUERZUNG_RE.match(vor)):
            continue                                       # „12. Mai“, „Nr. 4711“, „z. B. Herr …“
        if zeichen == "." and ganz[m.end():m.end() + 1].isdigit():
            # Runde 3 (K2): ein Punkt vor einer Zahl ist keine Satzgrenze („No. 77“, „Pos. 3“, „Ref. 12/34“) – im
            # Zweifel ein Satz: dann bleiben seine nicht harmlosen Wörter geschwärzt (satz_sperrwoerter)
            continue
        return False
    return True


def kennungsteil(such: str) -> bool:
    """Hat ein Teil eines Satzes die Gestalt einer Kennung: mindestens fünf Ziffern („448812“, „4471-208“) oder
    Buchstaben mit mindestens zwei Ziffern bei mindestens fünf Zeichen („WG-2027-30418“, „AB12C“)?"""
    ziffern = sum(ch.isdigit() for ch in such)
    buchstaben = sum(ch.isalpha() for ch in such)
    return ziffern >= 5 or (ziffern >= 2 and buchstaben >= 1 and ziffern + buchstaben >= 5)


# Nachbesserung 11 (UEB-1, Rest von KI-11): auch kurze Werte, deren Gestalt nicht zur genannten Art passt, nur anbieten
# (schwärzen -> anbieten, nie verwerfen): eine Gesundheitsangabe ohne jedes medizinische Wort (kein Begriff und keine
# Ableitung der Wissensbasis, keine Dosis, kein ICD-Code, kein Wort medizinischer Wortbildung – „Regen“, „Keller“,
# „Schadenmeldung vom 12. Mai 2026“, „Bitte Unterlagen bis Freitag senden.“) und eine Straße ohne Gestalt einer Straße
# (keine Straßen-Endung, keine Hausnummer hinter dem Namen – „Betrag 1.250“, „00 EUR“, „Rechnung Nr. 4 vom
# Installateur“). Was die Regeln dort finden, bleibt geschwärzt (Obermenge, OB-1).
_MEDIZIN_RE = re.compile(
    r"(?i)(?:itis|osen?|algien?|pathien?|ämien?|urie|plegie|parese|ektomie|tomie|skopie|therapien?|frakturen|"
    r"fraktur|ruptur|luxation|syndrome?|insuffizienz|stenosen?|karzinome?|sarkome?|tumore?n?|zysten?|infarkte?|"
    r"embolien?|thrombosen?|sklerosen?|allergien?|infektionen|infektion|entzündungen|entzündung|erkrankungen|"
    r"erkrankung|krankheiten|krankheit|leiden|störungen|störung|schmerzen|schmerz|beschwerden|verletzungen|"
    r"verletzung|lähmungen|lähmung|schwäche|sucht|traumata|trauma)\b"
    r"|krank|ärzt|arzt|klinik|therap|diagnos|befund|medikament|symptom|operation|operiert|patient|\breha|psych|"
    r"depress|diabet|krebs|demenz|epilep|asthma|husten|fieber|grippe|migräne|schwanger|behinder|pflegegrad|\bgdb\b|"
    r"prothese|implantat|rollstuhl|hörgerät|brille|morbus|zustand\s+nach|\bz\.\s?n\.|unfähig|blutdruck|herz|lunge|"
    r"niere|leber|wirbel|bandscheib|gelenk|knochen|zahn|zähne|impf|virus|viren|bakteri|tablette|spritze|infusion|"
    r"dialyse|chemo|bestrahl|leidet|litt\b|gebrochen|geprellt|verstaucht|blut")
_ICD_RE = re.compile(r"(?<![\w.])[A-TV-Z]\d{2}(?:\.\d{1,2})?(?![\w])")
_STRASSEN_ENDUNG_RE = re.compile(r"(?i)(?:stra(?:ss|ß)e|str\.?|weg|gasse|platz|allee|ring|damm|ufer|chaussee|steig|"
                                 r"pfad|markt|graben|zeile|anger|wall|kai|steg)(?![^\W\d_])")
_HAUSNUMMER_ENDE_RE = re.compile(r"^(?:[^\W\d_][\w'’.\-]*[ \t]+){1,5}\d{1,4}[ \t]?[a-zA-Z]?"
                                 r"(?:[ \t]*[-/][ \t]*\d{1,4}[ \t]?[a-zA-Z]?)?$")
_KEINE_STRASSE_RE = re.compile(r"(?i)(?<![^\W\d_])(?:nr|nummer|seite|betrag|summe|rechnung|vertrag|euro|eur|kunde|"
                               r"vorgang|akte|jahr|tag|monat)(?![^\W\d_])|€")


def _medizinisch(text: str) -> bool:
    """Hat der Wert die Gestalt einer Gesundheitsangabe: ein Begriff oder eine Ableitung der Wissensbasis, eine Dosis,
    ein ICD-Code oder ein Wort medizinischer Wortbildung (Endungen wie „-itis“, „-algie“, Wortteile wie „krank“,
    „schmerz“, „therap“)? Im Zweifel ja (der Wert bleibt dann geschwärzt wie bisher)."""
    try:
        if wissen.ist_diagnose(text) or wissen.ist_medikament(text):
            return True
        if _DOSIS_RE.search(text) or _ICD_RE.search(text) or _MEDIZIN_RE.search(text):
            return True
        return any(ki._gesundheit_abgeleitet(w) for w in re.findall(r"[^\W\d_]{5,}", text))
    except Exception:  # noqa: BLE001 - Wissensbasis beschädigt: wie bisher schwärzen
        return True


def _strassen_gestalt(text: str) -> bool:
    """Hat ein Anschriftteil die Gestalt einer Straße: eine Straßen-Endung, ein Treffer der Straßenregel der Muster über
    den Großteil des Werts oder Name(n) mit Hausnummer am Ende („Am Gries 7“, „An der Leiten 3b“) – ohne Betrag,
    Nummern-Etikett oder Zeitangabe?"""
    if _STRASSEN_ENDUNG_RE.search(text):
        return True
    try:
        if any(s.ende - s.start >= 0.6 * len(text) for s in muster.stellen("strasse", text)):
            return True
    except Exception:  # noqa: BLE001 - ein Muster darf die KI-Prüfung nie stören
        return True
    return bool(_HAUSNUMMER_ENDE_RE.match(text.strip())) and not _KEINE_STRASSE_RE.search(text) \
        and not _BETRAG_IM_TEXT_RE.search(text)


# Nachbesserung 11, Runden 1 und 2 (V-T8-N11-01..04, V-TW2-05..07) prüften in UEB-1, ob ein Wort ein Name sein KANN
# (name_im_wert mit _kurzform_name, _ocr_lesart_name, _KURZWOERTER, _bekanntes_wort) – eine offene Ausschlussliste:
# „Do“, „Um“, „Mo“, „K.“, „huber“, „M3ier“, „d'Alessandro“, „Çelik“ galten als harmlos (Torverletzungen V-TW3-04..06).
# Seit Runde 3 gilt P1 (harmlos_belegt oben): herabgestuft wird nur, was positiv belegt harmlos ist.


# Nachbesserung 11, Runde 2 (Torverletzung V-TW2-08/09): auch eine KURZE Kennung in einem einzelnen Satz, den das Modell
# als Kennung nennt („Die Akte 4471 wurde gestern an den Regulierer weitergeleitet.“, „Die Sache K-12 liegt beim
# Gutachter zur Prüfung vor.“), blieb nur Angebot – kennungsteil verlangt fünf Zeichen, _kennung vier; dad88a5 schwärzte
# den ganzen Satz. Jetzt bleibt jedes Wort des Satzes mit einer Ziffer geschwärzt, das eine Kennung sein kann: nicht eine
# höchstens zweistellige Zahl („Nr. 7“, „12.“), ein Betrag („1.250,00“, „800 EUR“) oder ein Datum in der Zukunft
# (_zahl_nie_kennung), nicht eine Zahl mit Tausenderpunkt oder Dezimalkomma („1.600“, „2,5“), ein Datum oder sein Teil
# („12.05.2026“, „12.03.“), eine Uhrzeit („14:30“), ein Prozentsatz („80%“), eine Fundstelle („§ 823“, „Abs. 113“) und
# eine Jahreszahl in einer Zeitangabe („12. Mai 2027“, „im Jahr 2027“, „seit 2019“) – eine Jahreszahl hinter einem
# anderen Wort („Akte 2027“) gilt als Kennung. Der Satz selbst bleibt Angebot (V-T8-03).
_UHRZEIT_RE = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?")
_DATUMSTEIL_RE = re.compile(r"\d{1,2}\.\d{1,2}\.?(?:\d{2}|\d{4})?|\d{4}-\d{2}(?:-\d{2})?|\d{1,2}/\d{1,2}(?:/\d{2,4})?")
_ZAHL_GEGLIEDERT_RE = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+,\d+")
_FUNDSTELLE_DAVOR = frozenset({"§", "§§", "art", "artikel", "abs", "absatz", "ziff", "ziffer", "satz", "s", "seite",
                               "seiten", "kap", "kapitel", "anlage", "tz", "rn", "randnummer"})
_JAHRESZAHL_RE = re.compile(r"(?:19|20)\d{2}")
_MONAT_WORT_RE = re.compile(r"(?i)^" + _MONAT + r"$")
_ZEITWORT_RE = re.compile(r"(?i)^(?:[^\W\d_]*jahr(?:e|es|s|gang|gangs)?|stand|anfang|mitte|ende|frühjahr|sommer|herbst|"
                          r"winter|um|circa|ca)$")


def kurze_kennung(wort: str, davor: str = "") -> bool:
    """Kann ein Wort mit Ziffer in einem Satz, den das Modell als Kennung nennt, eine Kennung sein („4471“, „K-12“,
    „A7“, „Akte 2027“)? davor: das Wort vor ihm im Satz (Zeitangabe vor einer Jahreszahl). Grundlage der Suche im ganzen
    Dokument; im Satz selbst bleibt seit Runde 3 jedes Wort mit Ziffer geschwärzt (satz_sperrwoerter)."""
    w = str(wort or "").strip(_ANGEBOT_RAND)
    if not w or not any(ch.isdigit() for ch in w) or _zahl_nie_kennung(w):
        return False
    if w.endswith("%") or _UHRZEIT_RE.fullmatch(w) or _DATUMSTEIL_RE.fullmatch(w) or _DATUM_RE.fullmatch(w) \
            or _ZAHL_GEGLIEDERT_RE.fullmatch(w):
        return False
    if str(davor or "").strip(_ANGEBOT_RAND).casefold() in _FUNDSTELLE_DAVOR:
        return False                                  # „§ 823“, „Abs. 113“
    if _JAHRESZAHL_RE.fullmatch(w):
        vor = str(davor or "").strip(_ANGEBOT_RAND.replace(".", ""))
        if _TAG_DAVOR_RE.match(vor) or _MONAT_WORT_RE.match(vor) or _ZEITWORT_RE.match(vor.rstrip(".")) \
                or vor.casefold() in _DATUM_DAVOR:
            return False                              # „12. Mai 2027“, „im Jahr 2027“, „seit 2019“
    return True


def kennungen_im_satz(satz: str) -> list:
    """Die Wörter eines Satzes, die eine Kennung sein können (kurze_kennung; Beträge mit Währung zählen nicht) – sie
    werden im ganzen Dokument geschwärzt."""
    aus, vor = [], ""
    for roh in _BETRAG_IM_TEXT_RE.sub(" ", " ".join(str(satz or "").split())).split():
        w = roh.strip(_ANGEBOT_RAND)
        if w and kurze_kennung(w, vor) and w not in aus:
            aus.append(w)
        vor = roh
    return aus


# Nachbesserung 11, Runde 3 (K2, Torverletzung V-TW3-07): nennt das Modell einen einzelnen Satz als Kennung, bleibt der
# Satz Angebot (V-T8-03), aber jedes Wort darin, das nicht positiv als harmlos belegt ist (harmlos_belegt), wird an den
# Stellen des Satzes geschwärzt – jedes Wort mit Ziffer („77“, „12/34“, „12.345“, „1.234.567“, „07/11“, „Nr. 77“, ein
# Datum, ein Jahr, ein Betrag: vorher nahm kurze_kennung zweistellige Zahlen, Daten, gegliederte Zahlen aus), jedes
# kennungsartige Wort ohne Ziffer („KX-AB“, „O“ in „4 O 12/24“), jeder Name und jedes unbekannte Wort. Angeboten wird nur
# der Rest („Die Akte“, „an den“, „zur Prüfung“). Über-Schwärzung von Daten und Beträgen im Satz wird hingenommen
# (dad88a5 schwärzte den ganzen Satz). Eine ganze Seite als Kennung bleibt ganz Angebot (q11b ganze_seite_kennung).
# Nur die gebeugten Formen (-e/-em/-en/-er/-es), kein beliebiger Wortrest: „Allergie“, „Meinung“, „Diesel“,
# „Jedermann“ sind keine Begleiter (Wiederaufnahme Runde 3).
_BESTIMMUNGSWORT_RE = re.compile(r"(?i)^(?:der|die|das|den|dem|des|ein|eine|einen|einem|einer|eines|dies|euer|"
                                 r"(?:kein|mein|dein|sein|ihr|unser)(?:e[mnrs]?)?|"
                                 r"(?:eur|dies|jen|jed|letzt|nächst|vergangen|kommend|vorig|erst|zweit|dritt|beid|all)"
                                 r"e[mnrs]?)$")
_NAMENSPARTIKEL = frozenset({"von", "van", "de", "di", "da", "del", "della", "dos", "du", "le", "la", "ten", "ter", "zu",
                             "al", "el", "bin", "ibn", "mac", "mc"})


def _ohne_rand(roh: str) -> str:
    return str(roh or "").lstrip(_RAND_LINKS).rstrip(_RAND_RECHTS)


def _anrede_davor(vor: str) -> bool:
    """Steht davor eine Anrede oder ein Titel („Frau“, „Herrn“, „Dr.“) – nicht ein Funktionswort, das die Wissensbasis
    auch als Anrede führt („an“, „An“: „An Herrn …“)?"""
    w = _ohne_rand(vor)
    return bool(w) and _anrede(w) and w.rstrip(".").casefold() not in kennungsformen.FUNKTIONSWOERTER


# Nachbesserung 11, Runde 4 (Torverletzung V-T8-05, „Telefonnotiz⏎Kunde Halter wurde befragt.“): ein Wort, das zugleich
# Alltags-, Rollen- oder Kalenderwort ist („Halter“, „Morgen“, „Regen“), galt als positiv harmlos belegt, auch wo es als
# Name steht – direkt hinter einem Personen-Etikett („Kunde Halter“, „Versicherungsnehmer: Morgen“) oder einer Anrede.
# Die Stelle selbst ist der Gegenbeleg: ein groß geschriebenes Wort an einer Namensstelle ist nie harmlos belegt, und
# zwar im ganzen Dokument (namensstellen: „Halter wurde“ an anderer Stelle). Keine Namensstelle: hinter Komma oder
# Satzende („Kunde, Halter“, „der Kunde. Morgen“); kein Name: Anrede/Titel, Abkürzung der Listen mit Punkt („Kunde
# Nr. 4711“), Wort mit Ziffer, Etikett mit Doppelpunkt („Name: Vorname:“) bzw. Etikettwort ohne Namenslesart
# („Kunde Vertragsnummer …“).
_TITEL_ZUSATZ = frozenset({"med.", "rer.", "nat.", "jur.", "phil.", "dent.", "vet.", "pol.", "oec.", "habil.", "h.c.",
                           "dipl.", "ing.", "dipl.-ing.", "univ.", "mag."})


def _namensstelle(vor: str) -> bool:
    """Steht hinter dem Wort vor ein Name: Anrede oder Titel („Frau“, „Herrn“, „Dr.“, „med.“) oder Personen-Etikett der
    Wissensbasis, auch mit Doppelpunkt („Kunde“, „Halter“, „Versicherungsnehmer:“, „Patientin“, „Fa.“)? Ein anderes
    Satzzeichen hinter dem Wort trennt („Kunde, Halter“; Punkt nur bei einem Kürzel bis drei Buchstaben: „Fa.“, nicht
    „der Kunde. Morgen“). Im Zweifel (Wissensbasis beschädigt) ja."""
    if _anrede_davor(vor):
        return True
    v = str(vor or "").lstrip(_RAND_LINKS)
    if v.endswith(":"):
        v = v[:-1]
    if not v or v[-1] in _RAND_RECHTS:
        return False
    if v.casefold() in _TITEL_ZUSATZ:
        return True
    kern = v.rstrip(".")
    if kern != v and len(kern) > 3:
        return False                                  # Satzende: „der Kunde. Morgen“
    if not _WORTGESTALT_RE.fullmatch(kern):
        return False
    try:
        return wissen.normalisieren(kern) in wissen.menge("etiketten_person")
    except Exception:  # noqa: BLE001 - Wissensbasis beschädigt: im Zweifel eine Namensstelle
        return True


def _namenskandidat(roh: str) -> str:
    """Der Kern eines Worts, das an einer Namensstelle ein Name sein kann: groß geschrieben, aus Buchstaben (auch mit
    Bindestrich oder Apostroph), ohne Ziffer – leer bei sicherer Anrede bzw. Titel („Herr“, „Dr.“, „med.“), Abkürzung
    der Listen mit Punkt („Nr.“, „Tel.“), Etikett mit Doppelpunkt („Vorname:“) und Etikettwort ohne Namenslesart
    („Vertragsnummer“, „Kundennr.“, „Geburtsdatum“, „Anschrift“; nicht ein Personen-Etikett wie „Halter“, das auch
    Familienname ist)."""
    w = str(roh or "").lstrip(_RAND_LINKS)
    if w.rstrip("“”‚‘\"'«»)]}").endswith(":"):
        return ""                                     # Etikett: „Vorname:“, „Halter:“
    w = w.rstrip(_RAND_RECHTS)
    kern = w.rstrip(".")
    if not kern or not kern[:1].isupper() or any(ch.isdigit() for ch in kern) or not re.search(r"[^\W\d_]", kern):
        return ""
    if w.casefold() in _TITEL_ZUSATZ or _anrede_belegt(w):
        return ""
    if kern != w and len(kern) <= 5 and _abkuerzung_belegt(kern):
        return ""                                     # „Kunde Nr. 4711“, „Kunde Tel. …“
    if (_ETIKETT_WORT_RE.match(w) or _sach_etikett(kern)) and not namenslesart(kern):
        return ""                                     # „Kunde Vertragsnummer 12“, „Name Geburtsdatum“
    return kern


def _sach_etikett(kern: str) -> bool:
    """Steht das Wort in einer Etikettliste der Wissensbasis außer der Personen-Etiketten („Geburtsdatum“, „Anschrift“,
    „Telefon“, „Kennzeichen“)? Im Zweifel (Wissensbasis beschädigt) nein."""
    try:
        n = wissen.normalisieren(kern)
        return any(n in wissen.menge(liste) for liste in _etikett_listen() if liste != "etiketten_person")
    except Exception:  # noqa: BLE001 - Wissensbasis beschädigt: kein Beleg
        return False


def _an_namensstelle(wort: str, vor: str = "", gesperrt: frozenset = frozenset()) -> bool:
    """Steht das Wort an einer Namensstelle: an einer Namensstelle des Dokuments (gesperrt: namensstellen, casefold –
    dann auch klein geschrieben) oder groß geschrieben direkt hinter Anrede, Titel oder Personen-Etikett (vor: das Wort
    davor, _namensstelle)? Runde 4, V-T8-05: ein solches Wort ist nie harmlos belegt."""
    kern = _namenskandidat(wort)
    if not kern:
        k = _ohne_rand(wort).rstrip(".")
        return bool(k) and bool(gesperrt) and k.casefold() in gesperrt
    return kern.casefold() in gesperrt or _namensstelle(vor)


def namensstellen(text: str) -> frozenset:
    """Die Wörter (casefold) an Namensstellen des Texts: ein Namenskandidat (_namenskandidat) direkt hinter Anrede,
    Titel oder Personen-Etikett (_namensstelle: „Kunde Halter“, „Frau Dr. med. Regen“, „Versicherungsnehmer: Morgen“)
    und die Wörter dahinter, solange das vorige ein Vorname ohne Satzzeichen ist („Kunde Max Halter“); bei Bindestrich-
    und Apostroph-Namen auch die Teile („Halter-Morgen“). Linear in der Länge des Texts."""
    woerter = str(text or "").split()
    aus = set()
    bis = 1
    for i in range(1, len(woerter)):
        if i < bis or not _namensstelle(woerter[i - 1]):
            continue
        j = i
        while j < len(woerter):
            roh = woerter[j]
            kern = _namenskandidat(roh)
            if not kern:
                break
            aus.add(kern.casefold())
            aus.update(t.casefold() for t in re.split(r"[-'’]", kern) if len(t) >= 2)
            j += 1
            try:
                weiter = roh.lstrip(_RAND_LINKS) == kern and wissen.ist_vorname(kern)
            except Exception:  # noqa: BLE001 - Wissensbasis beschädigt: die Kette endet
                weiter = False
            if not weiter:
                break
        bis = max(j, i + 1)
    return frozenset(aus)


def _namenswort(k: str) -> bool:
    """Hat ein groß geschriebenes Wort (ohne Satzzeichen) eine Namenslesart oder die Gestalt eines Namens und steht in
    keiner geschlossenen Liste harmloser Wörter („Keller“, „Mo“, „HUBER“, „Pfnürl“, „Brandstetter“)? Unbekannte Wörter
    ohne Namensgestalt („Hagelschauer“) nicht."""
    if not k:
        return False
    if namenslesart(k):
        return True
    if not _WORTGESTALT_RE.fullmatch(k) or len(k) < 2 or k.isupper():
        return True                                   # Apostroph, Ziffer, Initiale, Versalien
    if any(ch.isupper() and not ch.isascii() and ch not in "ÄÖÜ" for ch in k):
        return True                                   # „Çelik“
    if _in_liste(k) or _anrede(k):
        return False
    if len(k) <= 3:
        return True                                   # „Mo“, „Um“
    if _MUNDART_L_RE.search(k):
        return True                                   # „Pfnürl“
    try:
        from .. import personenkontext
        return bool(personenkontext.namensgestalt(k, wissen))
    except Exception:  # noqa: BLE001 - Wissensbasis beschädigt: im Zweifel ein Name
        return True


_HOEFLICHKEIT = frozenset({"sie", "ihr", "ihre", "ihren", "ihrem", "ihrer", "ihres", "ihnen"})


def _satzanfang(vor: str) -> bool:
    """Beginnt mit dem Wort ein Satz bzw. Satzteil: kein Wort davor oder davor ein Satzzeichen („.“, „:“, „;“ …) – nicht
    hinter einer Tageszahl („12.“) oder einer Abkürzung („Nr.“, „z.“)?"""
    v = str(vor or "").rstrip("“”\"'»)]}")
    if not v:
        return True
    if v[-1:] in ":;!?":
        return True
    if v[-1:] != ".":
        return False
    kern = v.rstrip(".").lstrip(_RAND_LINKS)
    return not (re.fullmatch(r"\d{1,2}", kern) or _ABKUERZUNG_RE.match(kern))


def _kurzwort_belegt(k: str, nach: str, vor: str = "") -> bool:
    """Ist ein groß geschriebenes Funktionswort („Am“, „Im“, „Die“, „An“, „Das“) im Satz positiv als solches belegt: am
    Anfang eines Satzes bzw. Satzteils (mitten im Satz ist ein groß geschriebenes Funktionswort keins – „Beteiligt waren
    Wir, …“, „zusammen mit Im“; nur die Höflichkeitsform „Sie“, „Ihnen“, „Ihr“ steht dort groß) und ein Pronomen ohne
    Namenslesart („Er“, „Sie“, „Es“) oder vor einem Bestimmungswort („An der“, „Im letzten“), einer Zahl („Am 12.“) oder
    einem groß geschriebenen Wort ohne Namenslesart und Namensgestalt („Am Dienstag“, „Die Akte“)? „Do musste“, „An
    musste“, „Im stürzte“: nein."""
    kl = k.casefold()
    if kl not in kennungsformen.FUNKTIONSWOERTER:
        return False
    if not _satzanfang(vor) and kl not in _HOEFLICHKEIT:
        return False
    if kl in _PRONOMEN and not namenslesart(k):
        return True
    n = _ohne_rand(nach)
    if not n:
        return False
    if n[:1].isdigit():
        return True
    if n[:1].islower():
        return bool(_BESTIMMUNGSWORT_RE.match(n))
    return not _namenswort(n.rstrip("."))


def _datumsteil(k: str, vor: str, nach: str) -> bool:
    """Ist ein Kalenderwort Teil eines Datums mit Ziffern („3. Mai“, „1. Juni 2026“, „Mai 2026“, „Montag, 12.03.“)? Im
    Satz, den das Modell als Kennung oder Gesundheitsangabe nennt, bleibt das ganze Datum geschwärzt (K2: ein Datum ist
    eine Zahl; die Über-Schwärzung des Monatsnamens wird wie in dad88a5 hingenommen)."""
    return bool(_KALENDER_RE.match(k)) and any(ch.isdigit() for ch in _ohne_rand(vor) + _ohne_rand(nach))


def _partikel_vor_namen(roh: str, nach: str) -> bool:
    """Ist das Wort eine Namenspartikel vor einem groß geschriebenen Wort, das ein Name sein kann („von Lohmken“, „de
    Vries“, „van Pfnürl“; „zu“ nur vor einem Wort mit Namenslesart oder -gestalt: nicht „zu Hause“)?"""
    kl = _ohne_rand(roh)
    n = _ohne_rand(nach).rstrip(".")
    if kl != roh or kl not in _NAMENSPARTIKEL or not n[:1].isupper() or _KALENDER_RE.match(n):
        return False                                  # nicht „von Montag“
    return _namenswort(n) or (kl != "zu" and not harmlos_belegt(nach))


def satz_sperrwoerter(satz: str, gesperrt: frozenset = frozenset(), sachfremd: frozenset = frozenset()) -> list:
    """[(index, art)] der Wörter eines Satzes (satz.split()), die an den Stellen des Satzes geschwärzt bleiben (K2): jedes
    Wort, das nicht positiv als harmlos belegt ist (harmlos_belegt; ein groß geschriebenes Funktionswort am Satzanfang
    mit Beleg wie „Die Akte“ zählt als harmlos), jedes Wort hinter Anrede/Titel, eine Namenspartikel vor ihrem Namen
    („von Lohmken“) und ein Kalenderwort in einem Datum mit Ziffern („12. Mai 2027“). art: "kennung" (Wort mit Ziffer),
    "namen" (Wort hinter Anrede, groß mit Namenslesart oder Namensgestalt, klein mit Namenslesart, Partikel) oder None
    (Kategorie des Satzes; auch der Monatsname eines Datums). gesperrt: Wörter an Namensstellen des Dokuments
    (namensstellen) – nie harmlos (Runde 4, V-T8-05); sachfremd: Wörter außerhalb einer Sachstelle (sachfremde_woerter)."""
    woerter = " ".join(str(satz or "").split()).split()
    aus = []
    for i, roh in enumerate(woerter):
        kern = _ohne_rand(roh)
        if not any(ch.isalnum() for ch in kern):
            continue
        vor = woerter[i - 1] if i else ""
        nach = woerter[i + 1] if i + 1 < len(woerter) else ""
        k = kern.rstrip(".") or kern
        if _datumsteil(k, vor, nach):
            aus.append((i, None))                     # „Mai“ in „12. Mai 2027“
            continue
        if _partikel_vor_namen(roh, nach):
            aus.append((i, "namen"))                  # „von“ in „der von Lohmken“
            continue
        hinter_anrede = _anrede_davor(vor) and k[:1].isupper() and not _anrede(k)
        if not hinter_anrede and (harmlos_belegt(roh, vor, nach, False, gesperrt, sachfremd)
                                  or (k[:1].isupper() and not _an_namensstelle(roh, vor, gesperrt)
                                      and _kurzwort_belegt(k, nach, vor))):
            continue
        if any(ch.isdigit() for ch in k):
            aus.append((i, "kennung"))
        elif hinter_anrede or (k[:1].isupper() and _namenswort(k)) or (k[:1].islower() and namenslesart(k)):
            aus.append((i, "namen"))
        else:
            aus.append((i, None))
    return aus


_BEGLEITER_KURZ = frozenset({"im", "am", "ins", "ans", "beim", "vom", "zum", "zur", "aufs", "durchs", "fürs", "ums",
                             "übers", "unters", "vors", "hinters"})
_MENGENWORT = frozenset({"zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf", "zwölf",
                         "einige", "einigen", "mehrere", "mehreren", "viele", "vielen", "wenige", "wenigen", "etliche",
                         "manche", "solche", "welche", "welcher", "welchen", "welches", "welchem"})
_BEIWORT_ENDUNG_RE = re.compile(r"(?:e|er|en|es|em)$")


def _begleiter_davor(woerter: list, i: int, zahl: bool = True) -> bool:
    """Weist ein Begleiter das groß geschriebene Wort an Stelle i als Hauptwort aus: Artikel, Pronomen- oder Zahlwort
    (_BESTIMMUNGSWORT_RE, _MENGENWORT: „ein Hagelschauer“, „das Carportdach“, „seine Schulter“, „drei Wochen“), mit dem
    Artikel verschmolzene Präposition („im Knie“, „beim Orthopäden“) oder Zahl („2 Tabletten“) – auch über höchstens
    zwei klein geschriebene gebeugte Beiwörter hinweg („ein heftiger Hagelschauer“)? Ein Satzzeichen davor beendet die
    Suche; eine Präposition ohne Artikel („bei Lohmken“, „mit Gips“) ist kein Beleg. zahl=False: eine Zahl ist kein
    Begleiter („seit dem 28.02. täglich“, „2 tabletten“)."""
    beiwoerter = 0
    j = i - 1
    while j >= 0:
        roh = woerter[j]
        w = _ohne_rand(roh)
        if not w:
            return False
        if any(ch.isdigit() for ch in w):
            return zahl and (roh.rstrip(_RAND_RECHTS) == roh or bool(re.fullmatch(r"\d{1,2}\.", w)))  # „2 Tabletten“
        if roh.rstrip(_RAND_RECHTS) != roh or w.endswith("."):
            return False                              # Satzzeichen: „Gesprächsnotiz: Lohmken“
        kl = w.casefold()
        if _BESTIMMUNGSWORT_RE.match(w) or kl in _BEGLEITER_KURZ or kl in _MENGENWORT:
            return True
        if (w.islower() and beiwoerter < 2 and _BEIWORT_ENDUNG_RE.search(kl)
                and kl not in kennungsformen.FUNKTIONSWOERTER and kl not in _GRAMMATIKWOERTER):
            beiwoerter += 1                           # „ein heftiger Hagelschauer“
            j -= 1
            continue
        return False
    return False


# K2 (Gesundheit): einen ganzen Satz bzw. Text, den das Modell als Gesundheitsangabe nennt (nur_anbieten, V-T8-03),
# bietet die Prüfung weiter an (q11b satz_gesundheit: kein Alltagswort geht verloren) – ein Name oder eine Zahl darin
# bleibt aber an den Stellen des Satzes geschwärzt: jedes Wort mit Ziffer und ein Kalenderwort in einem Datum mit Ziffern
# („3. Mai“, „1. Juni 2026“: das ganze Datum), Initiale („K.“), Apostroph („d'Alessandro“), Großbuchstabe außerhalb des
# deutschen Alphabets („Çelik“), Versalien („PFNÜRL“), jedes Wort hinter Anrede/Titel („Frau Regen“, auch klein: „Frau
# lohmken“) und eine Namenspartikel mit ihrem Namen („von Pfnürl“). Nachbesserung 11, Runde 3 (Wiederaufnahme, P1
# „Beweislast umkehren“): ein Wort bleibt nur mit positivem Beleg lesbar, nie mit einer Namenslesart in irgendeiner
# Schreibweise („Keller“, „bis Freitag“, „huber“, auch mehrdeutig: „starke“, „lange“). Belege für ein groß geschriebenes
# Wort: geschlossene Liste (Alltags-, Sach-, Berufs-, Etikett-, Funktionswort der Wissensbasis, Anrede,
# _GESUNDHEIT_ALLTAG, Begriff der Gesundheitsdaten und seine Ableitung), gebeugte Form eines Listenworts („Orthopäden“),
# Kalenderwort in Datumsform („am Dienstag“), Grammatikwort am Satzanfang („Gestern“), Zusammensetzung aus zwei
# Listenwörtern („Carportdach“) oder Hauptwort direkt hinter unbestimmtem Artikel bzw. „im/am/ins/ans“ mit den Sperren
# von hauptwort_an_der_stelle (Regel von daa58e4, V-T8-03: „ein Hagelschauer“, „im Knie“). Ein Begleiter allein („der
# Lohmken“, „unsere Lohmken“), eine Hauptwort-Endung oder ein Text aus mehreren Sätzen ist kein Beleg mehr (39b0004 ließ
# „Seit dem Unfall hat unsere Lohmken Schmerzen im Knie.“ ganz als Angebot; dad88a5 schwärzte den Satz). Klein
# geschrieben: Funktions- und Grammatikwort der Listen lesbar; ein unbekanntes Wort am Satzanfang, als Hauptwort hinter
# Begleiter oder Präposition („die lohmken hat“, „bei lohmken wurde“) oder in einem ganz klein geschriebenen Text
# geschwärzt (als Name). Nachbesserung 11, Runde 4 (V-TW4-01/02: „und lohmken“, „dass lohmken“, „leidet gstettner“,
# „unsere kreilbauer Schmerzen“): auch mitten im normal geschriebenen Satz bleibt ein klein geschriebenes Wort nur mit
# positivem Beleg lesbar – Form im Wortschatz des Sprachmodells („zog“, „bestätigte“, „mitteilte“) oder Partizip bzw.
# zu-Infinitiv eines Partikelverbs mit Rest im Wortschatz („eingedrückt“, „krankgeschrieben“; _kleinwort_belegt) –,
# sonst bleibt es an seiner Stelle geschwärzt (Kategorie des Satzes, keine Weitergabe als Name). Seltene Wörter
# außerhalb des Wortschatzes („verstaucht“, „geprellt“) werden so mitgeschwärzt; dad88a5 schwärzte den ganzen Satz. Ohne
# Sprachmodell gilt kein klein geschriebenes Wort außerhalb der Listen als belegt. Ein Wort an einer Namensstelle
# („Patientin Regen“, „Kunde Halter“; Runde 4, V-T8-05) bleibt geschwärzt.
_GESUNDHEIT_ALLTAG = frozenset("""
    tablette tabletten kapsel kapseln tropfen salbe salben spritze spritzen pflaster verband verbände medikament
    medikamente schmerzmittel antibiotikum antibiotika einheiten
    kopf hals nacken schulter schultern arm arme ellenbogen handgelenk hand hände finger rücken brust bauch hüfte
    hüften bein beine knie knöchel fuß füße zeh zehen auge augen ohr ohren
    sturz stürze
""".split())
_UNBESTIMMT_DAVOR = frozenset({"ein", "eine", "einen", "einem", "einer", "eines", "im", "am", "ins", "ans"})
_PRAEPOSITION = frozenset({"bei", "mit", "von", "vom", "für", "an", "nach", "seit", "ohne", "gegen", "über", "unter",
                           "vor", "hinter", "neben", "zwischen", "durch", "aus", "auf", "in", "zum", "zur", "beim",
                           "laut", "wegen", "trotz", "samt", "nebst"})
_FUGEN = ("", "s", "es", "n", "en", "e", "er")
_TAG_MONAT_RE = re.compile(r"\d{1,2}\.\d{1,2}\.")                    # „seit dem 28.02. täglich“: keine Satzgrenze
_BEUGUNG = ("en", "n", "es", "s")
# Verbpartikeln trennbarer Verben (geschlossene Liste, längste zuerst): „ein|gedrückt“, „hin|gefallen“, „krank|
# geschrieben“, „ab|zu|klären“
_VERBPARTIKEL = tuple(sorted(set("""
    zurück zusammen entgegen herunter hinunter voraus vorbei voran weiter wieder nieder empor heraus herein herauf
    heran herab herum hervor hinaus hinein hinauf hinab durch über unter fort heim fest los weg auf aus bei ein mit
    nach vor zu ab an um her hin dar krank frei kaputt tot gut schlecht hoch kurz wach warm kalt klar voll leer glatt
    offen statt teil wahr fern bereit
""".split()), key=lambda p: (-len(p), p)))


def _gesundheit_alltag(k: str) -> bool:
    """Steht das Wort in _GESUNDHEIT_ALLTAG oder ist es ein Ereigniswort (personenkontext.HOF_EREIGNIS_WETTER:
    „Unfall“, „Sturz“)? Die Namenslesart prüft der Aufrufer davor."""
    kl = k.casefold()
    if kl in _GESUNDHEIT_ALLTAG:
        return True
    try:
        from .. import personenkontext
        return kl in personenkontext.HOF_EREIGNIS_WETTER
    except Exception:  # noqa: BLE001 - Liste nicht verfügbar: kein Beleg
        return False


def _kleinwort_belegt(k: str) -> bool:
    """Ist ein klein geschriebenes Wort (ohne Namenslesart, außerhalb der Listen) positiv als gebräuchliches Wort
    belegt: Form im Wortschatz des Sprachmodells in genau dieser Schreibung (wissen_kontext._wortschatz_rang: „zog“,
    „leidet“, „bestätigte“) oder Partizip bzw. zu-Infinitiv eines Partikelverbs (_VERBPARTIKEL), dessen Rest im
    Wortschatz steht („eingedrückt“ = ein + gedrückt, „hingefallen“, „krankgeschrieben“, „abzuklären“ = ab + zu +
    klären)? Mit Bindestrich: jeder Teil. Ohne Sprachmodell nie (Runde 4, V-TW4-01/02: „lohmken“, „gstettner“,
    „feuchtl“ nicht)."""
    try:
        from . import wissen_kontext
        teile = k.split("-")
        if len(teile) > 1:
            return all(len(t) >= 2 and _kleinwort_belegt(t) for t in teile)
        if wissen_kontext._wortschatz_rang(k) is not None:
            return True
        for p in _VERBPARTIKEL:
            if len(k) <= len(p) + 4 or not k.startswith(p):
                continue
            rest = k[len(p):]
            if rest.startswith("ge") and wissen_kontext._wortschatz_rang(rest) is not None:
                return True                           # „eingedrückt“, „hingefallen“
            if rest.startswith("zu") and len(rest) >= 6 and wissen_kontext._wortschatz_rang(rest[2:]) is not None:
                return True                           # „abzuklären“, „einzureichen“
        return False
    except Exception:  # noqa: BLE001 - Wortschatz nicht lesbar: kein Beleg
        return False


# Nachbesserung 11, Runde 4 (V-T8-05, Generator nb4 ohne Etikett: „Halter wurde befragt.“, „Der Halter wurde …“, „Heute
# rief der Halter an.“): ein groß geschriebenes Alltags-, Rollen- oder Sachwort der Wissensbasis („Halter“, „Regen“,
# „Feld“) kann zugleich ein Familienname sein, den die Wissensbasis nicht kennt (P3). Die Liste allein ist deshalb kein
# Beleg mehr; belegt ist das Wort nur, wo der Satz es positiv als Sache ausweist (Sachstelle): hinter „im/am/ins/ans“,
# einem unbestimmten oder verneinenden Artikel („ein“, „kein“) oder einem Zahlwort („im Garten“, „ein Ofen“, „keine
# Rückfragen“, „zwei Fenster“, „3 Ziegel“) – auch über höchstens zwei klein geschriebene gebeugte Beiwörter des
# Wortschatzes hinweg („ein alter Schrank“) –, hinter einer Präposition mit bestimmtem Artikel oder mit solchem Beiwort
# („über den Ort“, „von der Leiter“, „bei starkem Regen“) und vor einem Zahlwort als Nummer („Seite eins der Akte“,
# „Seite zwei:“; nicht „Halter zwei Wochen …“). Ein Begleiter, der auch Pronomen sein kann („einer“, „keiner“, „viele“,
# „einige“, „welche“ …: „weil einer Halter sah“, „die Kundin, welche Halter anrief“), belegt nur hinter einer Präposition
# („bei einer Firma“, „mit vielen Ziegeln“) oder mit Beiwort („viele kaputte Ziegel“). Kein Beleg:
# bestimmter Artikel ohne Präposition, Pronomen, Possessiv („Der Halter …“, „rief der Halter an“, „seinen Halter“ –
# süddeutsch auch vor Familiennamen), „beim/vom/zum/zur“ (Hausnamen), Präposition ohne Artikel und Beiwort („mit
# Halter“, „laut Halter“), Satz- und Zeilenanfang, Stellung hinter einem Verb oder Satzzeichen. Für einen Wert des
# Modells zählt jedes Vorkommen im Dokument (sachfremde_woerter): ein Wort, das irgendwo außerhalb einer Sachstelle
# steht, ist nirgends belegt; im ganzen Gesundheitssatz des Modells zählt die Stelle im Satz (gesundheit_sperrwoerter).
# Für den Wert des Modells belegt ist auch ein Personen-Etikett direkt vor dem Namen, den es ankündigt (Etikettstelle,
# _etikettstelle: „Fahrerin Halter rief …“, „Zeugin: Hafen …“) – dieselbe Lesart, die das Wort dahinter zum Namen macht
# (namensstellen); nicht hinter einer Namensstelle („Herr Kunde Halter“) und nicht vor einem Wort, das kein Name sein
# kann („Kunde Vertragsnummer 12“) – und das Grundwort eines Organisationsnamens direkt hinter einer Organisation der
# Erlaubnisliste (Organisationsstelle, _organisationsstelle: „Allianz Versicherung“; nicht „Allianz Halter“).
_ZAHLWORT_NUMMER = frozenset({"eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf",
                              "zwölf"})
_SACHSTELLE_BEGLEITER = frozenset({"im", "am", "ins", "ans", "ein", "eine", "einen", "einem", "eines", "kein", "keine",
                                   "keinen", "keinem", "keines"}) | (_MENGENWORT & _ZAHLWORT_NUMMER)
_SACHSTELLE_BEGLEITER_PRONOMEN = frozenset({"einer", "keiner"}) | (_MENGENWORT - _ZAHLWORT_NUMMER)
_SACHSTELLE_PRAEPOSITION = _PRAEPOSITION - {"vom", "zum", "zur", "beim"}


def _sachstelle(woerter: list, i: int) -> bool:
    """Weist der Satz das groß geschriebene Wort an Stelle i positiv als Sache aus (siehe oben): „im Garten“, „ein
    Ofen“, „zwei Fenster“, „3 Ziegel“, „ein alter Schrank“, „bei starkem Regen“, „über den Ort“, „Seite eins der
    Akte“? Ein Satzzeichen zwischen den Wörtern beendet die Suche („Rückfrage: Halter“)."""
    if _zahlwort_dahinter(woerter, i):
        return True
    beiwoerter = 0
    j = i - 1
    while j >= 0:
        roh = woerter[j]
        w = _ohne_rand(roh)
        if not w or roh.rstrip(_RAND_RECHTS) != roh or w.endswith("."):
            return False
        kl = w.casefold()
        if re.fullmatch(r"\d+(?:[.,:/]\d+)*", w) or kl in _SACHSTELLE_BEGLEITER:
            return True                               # „3 Ziegel“, „10:30 Uhr“, „zwei Fenster“, „im Garten“
        if kl in _SACHSTELLE_BEGLEITER_PRONOMEN:      # auch Pronomen: nur mit Beiwort oder hinter einer Präposition
            return beiwoerter > 0 or _praeposition_davor(woerter, j)
        if (w.islower() and beiwoerter < 2 and _BEIWORT_ENDUNG_RE.search(kl) and kl not in kennungsformen.FUNKTIONSWOERTER
                and kl not in _GRAMMATIKWOERTER and _kleinwort_belegt(w)):
            beiwoerter += 1                           # „ein alter Schrank“, „bei starkem Regen“
            j -= 1
            continue
        if w.islower() and kl in _BESTIMMTER_ARTIKEL:
            return _praeposition_davor(woerter, j)    # „über den Ort“, „von der Leiter“
        return beiwoerter > 0 and kl in _SACHSTELLE_PRAEPOSITION
    return False


def _praeposition_davor(woerter: list, j: int) -> bool:
    """Steht direkt vor dem Wort an Stelle j (ohne Satzzeichen dazwischen) eine Präposition der Sachstelle (nicht
    „beim/vom/zum/zur“)?"""
    if j <= 0:
        return False
    vor_roh = woerter[j - 1]
    vor = _ohne_rand(vor_roh)
    return vor_roh.rstrip(_RAND_RECHTS) == vor_roh and vor.casefold() in _SACHSTELLE_PRAEPOSITION


def _zahlwort_dahinter(woerter: list, i: int) -> bool:
    """Folgt dem Wort an Stelle i (ohne Satzzeichen dazwischen) ein Zahlwort als Nummer – mit Satzzeichen oder vor einem
    klein geschriebenen Wort bzw. am Ende („Seite eins der Akte“, „Seite zwei: Bericht“), nicht als Begleiter eines
    Hauptworts („Halter zwei Wochen …“)?"""
    roh = woerter[i]
    if i + 1 >= len(woerter) or roh.rstrip(_RAND_RECHTS) != roh or _ohne_rand(roh).endswith("."):
        return False
    nach_roh = woerter[i + 1]
    nach = _ohne_rand(nach_roh)
    if nach.rstrip(".").casefold() not in _ZAHLWORT_NUMMER or not nach.islower():
        return False
    if nach_roh != nach or i + 2 >= len(woerter):
        return True                                   # „Seite zwei:“, „Seite drei“ am Ende
    return not _ohne_rand(woerter[i + 2])[:1].isupper()


def _etikettstelle(woerter: list, i: int) -> bool:
    """Steht das Wort an Stelle i als Personen-Etikett direkt vor einem Namenskandidaten („Fahrerin Halter rief …“,
    „Zeugin: Hafen …“) – nicht als Anrede, nicht selbst an einer Namensstelle („Herr Kunde Halter“) und nicht vor einem
    Wort, das kein Name sein kann („Kunde Vertragsnummer 12“, „Kunde, Halter“)?"""
    if i + 1 >= len(woerter) or _anrede_davor(woerter[i]) or not _namensstelle(woerter[i]):
        return False
    if i and _namensstelle(woerter[i - 1]):
        return False
    return bool(_namenskandidat(woerter[i + 1]))


# Grundwörter von Organisationsnamen: letzte Wörter der mehrteiligen Einträge der Erlaubnisliste mit der Endung eines
# Organisationsworts („Adam Riese Versicherung“, „Deutsche Bank“, „Techniker Krankenkasse“) – nicht „Morgen“, „Hof“
_ORG_GRUNDWORT_ENDUNG = ("versicherung", "versicherungen", "kasse", "kassen", "bank", "banken", "gruppe", "konzern",
                         "holding", "verband", "verein")
_ORG_GRUNDWOERTER: list = []


def _org_grundwort(wort: str) -> bool:
    """Ist das Wort (normalisiert) Grundwort eines mehrteiligen Organisationsnamens der Erlaubnisliste mit der Endung
    eines Organisationsworts („Versicherung“, „Krankenkasse“, „Bank“; nicht „Halter“, „Morgen“)?"""
    if not _ORG_GRUNDWOERTER:
        try:
            _ORG_GRUNDWOERTER.append(frozenset(
                e.split()[-1] for e in wissen.menge("versicherer_und_organisationen")
                if " " in e and e.split()[-1].endswith(_ORG_GRUNDWORT_ENDUNG)))
        except Exception:  # noqa: BLE001 - Wissensbasis beschädigt: kein Beleg
            return False
    try:
        return wissen.normalisieren(wort) in _ORG_GRUNDWOERTER[0]
    except Exception:  # noqa: BLE001 - Wissensbasis beschädigt: kein Beleg
        return False


def _organisationsstelle(woerter: list, i: int) -> bool:
    """Steht das Wort an Stelle i als Grundwort eines Organisationsnamens (_org_grundwort) direkt hinter einer
    Organisation der Erlaubnisliste ohne Namenslesart („Allianz Versicherung“, „Barmer Ersatzkasse“; T8 q11c)? Nicht
    hinter Satzzeichen, nicht hinter einem Wort, das auch Name ist („Nürnberger“), und nicht für ein anderes Wort
    („Allianz Halter“)."""
    if i == 0 or not _org_grundwort(_ohne_rand(woerter[i]).rstrip(".")):
        return False
    vor_roh = woerter[i - 1]
    vor = _ohne_rand(vor_roh)
    if not vor or vor_roh.rstrip(_RAND_RECHTS) != vor_roh or vor.endswith(".") or not vor[:1].isupper():
        return False
    try:
        return wissen.ist_allowlist(vor) and not namenslesart(vor)
    except Exception:  # noqa: BLE001 - Wissensbasis beschädigt: kein Beleg
        return False


def _belegte_stelle(woerter: list, i: int) -> bool:
    """Ist das groß geschriebene Wort an Stelle i durch seine Stelle positiv belegt: Sachstelle, Etikettstelle oder
    Organisationsstelle (siehe oben)?"""
    return _sachstelle(woerter, i) or _etikettstelle(woerter, i) or _organisationsstelle(woerter, i)


def sachfremde_woerter(text: str) -> frozenset:
    """Die groß geschriebenen Wörter (casefold, ohne Satzzeichen am Rand), die im Text mindestens einmal außerhalb einer
    Sachstelle (_sachstelle), Etikettstelle (_etikettstelle) bzw. Organisationsstelle (_organisationsstelle) stehen –
    für sie ist ein Alltags-, Rollen- oder Sachwort der Wissensbasis kein Beleg (harmlos_belegt). Linear in der Länge
    des Texts."""
    woerter = str(text or "").split()
    aus = set()
    for i, roh in enumerate(woerter):
        k = _ohne_rand(roh).rstrip(".")
        if len(k) >= 2 and k[:1].isupper() and not k.isupper() and k.casefold() not in aus \
                and not _belegte_stelle(woerter, i):
            aus.add(k.casefold())
    return frozenset(aus)


def unbelegte_woerter(wert: str, teile: list, gesperrt: frozenset = frozenset()) -> list:
    """[("namen", wort, wort)]: die Wörter eines KI-Funds an einer Namensstelle des Dokuments (gesperrt: „Kunde
    Halter“), die zerlegen() nur als Teil eines längeren Suchtexts behält („Kunde Halter“, „Halter wurde“) – sie bleiben
    auch an jeder anderen Stelle des Dokuments geschwärzt („Rückfrage: Halter …“; Runde 4, V-T8-05: 5099ea1 bot das
    Wort dort an, weil zerlegen() es verwarf), außer an einer Sachstelle („Herr Wald … im Wald“; der Detektor prüft die
    Stelle mit _an_sachstelle)."""
    if not gesperrt:
        return []
    schon = {s for _k, _w, s in teile}
    aus = []
    for roh in " ".join(str(wert or "").split()).split():
        kern = _namenskandidat(roh)
        if kern and kern.casefold() in gesperrt and kern not in schon and ("namen", kern, kern) not in aus:
            aus.append(("namen", kern, kern))
    return aus


def _medizinisch_belegt(k: str) -> bool:
    """Ist das Wort ein Begriff der Gesundheitsdaten der Wissensbasis (Diagnose, Medikament) oder dessen Ableitung bzw.
    gebeugte Form (wissen_kontext._ableitung: „Massagen“, „Diabetiker“) – nicht bloß ein Wort mit medizinischem
    Wortteil (_MEDIZIN_RE: auch „Herzberg“, „Krankenhagen“)? Im Zweifel nein."""
    try:
        if wissen.ist_diagnose(k) or wissen.ist_medikament(k):
            return True
        from . import wissen_kontext
        return len(k) >= 5 and wissen_kontext._ableitung(k) is not None
    except Exception:  # noqa: BLE001 - Wissensbasis beschädigt: kein Beleg
        return False


def _listenwort(k: str, grundwort: bool = False) -> bool:
    """Ist das groß geschriebene Wort ein Alltags- oder Sachwort der Wissensbasis, ein Wort aus _GESUNDHEIT_ALLTAG oder
    (nicht als Grundwort einer Zusammensetzung: „Steinmaurer“) ein Berufswort – ohne Namenslesart in irgendeiner
    Schreibweise („Carport“, „Dach“; nicht „Hagel“, „Schauer“, „Mann“)?"""
    if len(k) < 3 or "-" in k or not _WORTGESTALT_RE.fullmatch(k) or namenslesart(k):
        return False
    try:
        return bool(wissen.ist_allerweltswort(k) or wissen.normalisieren(k) in wissen.menge("sachnamen")
                    or _gesundheit_alltag(k) or (not grundwort and wissen.ist_beruf(k)))
    except Exception:  # noqa: BLE001 - Wissensbasis beschädigt: kein Beleg
        return False


def _gebeugt_belegt(k: str) -> bool:
    """Ist das Wort eine gebeugte Form (-n, -en, -s, -es) eines Listenworts (_listenwort), und hat weder das Wort noch
    die Grundform eine Namenslesart („Orthopäden“, „Gutachters“; nicht „Schneiders“: Schneider ist Familienname)?"""
    if namenslesart(k):
        return False
    return any(k.endswith(e) and len(k) - len(e) >= 4 and _listenwort(k[:-len(e)]) for e in _BEUGUNG)


def _kompositum_belegt(k: str) -> bool:
    """Ist das groß geschriebene Wort ohne Namenslesart eine Zusammensetzung aus zwei Listenwörtern (_listenwort; das
    Bestimmungswort auch mit Fuge -s, -es, -n, -en, -e, -er, kein Beruf als Grundwort): „Carportdach“ (Carport + Dach),
    „Kopfverletzung“? Nicht „Hagelschauer“ (Hagel, Schauer: Familiennamen), „Hausmann“ (Mann), „Lohmken“."""
    if len(k) < 7 or not k[:1].isupper() or "-" in k or not _WORTGESTALT_RE.fullmatch(k) or namenslesart(k):
        return False
    for i in range(3, len(k) - 2):
        if not _listenwort(k[i].upper() + k[i + 1:], grundwort=True):
            continue
        vorn = k[:i]
        if any(vorn.endswith(fuge) and _listenwort(vorn[:len(vorn) - len(fuge)]) for fuge in _FUGEN):
            return True
    return False


def _hauptwort_hinter_artikel(woerter: list, i: int, k: str, gesperrt: frozenset = frozenset()) -> bool:
    """Steht das groß geschriebene Wort k (Stelle i) direkt hinter einem unbestimmten Artikel oder „im/am/ins/ans“ (ohne
    Satzzeichen dazwischen) und besteht es die Sperren von hauptwort_an_der_stelle (_hauptwort_gestalt) – die Regel von
    daa58e4 (V-T8-03: „ein Hagelschauer“, „im Knie“)? Hinter einem bestimmten Artikel oder Pronomen („der Lohmken“,
    „unsere Lohmken“) und hinter „beim/vom/zum“ (Hausnamen) nicht."""
    if i == 0:
        return False
    roh = woerter[i - 1]
    w = _ohne_rand(roh)
    return w == roh and w.casefold() in _UNBESTIMMT_DAVOR and _hauptwort_gestalt(k, gesperrt)


def _klein_als_hauptwort(woerter: list, i: int) -> bool:
    """Steht ein klein geschriebenes Wort (Stelle i) wie ein Hauptwort: hinter einem Begleiter (_begleiter_davor) oder
    direkt hinter einer Präposition, ohne ein groß geschriebenes Wort dahinter – oder davor, aber ohne Beiwort-Endung
    (-e/-en/-er/-es/-em: „unsere starken Schmerzen“ ist ein Beiwort, „unsere wendrock Schmerzen“ nicht)? „die lohmken
    hat“, „bei lohmken wurde“, „mit lohmken.“"""
    if i == 0:
        return False
    vor_roh = woerter[i - 1]
    vor = _ohne_rand(vor_roh)
    if not (_begleiter_davor(woerter, i, zahl=False) or (vor == vor_roh and vor.casefold() in _PRAEPOSITION)):
        return False
    roh = woerter[i]
    if roh.rstrip(_RAND_RECHTS) != roh or roh.endswith(".") or i + 1 >= len(woerter):
        return True
    return not _ohne_rand(woerter[i + 1])[:1].isupper() or not _BEIWORT_ENDUNG_RE.search(_ohne_rand(roh).casefold())


def gesundheit_sperrwoerter(text: str, satz: bool = False, gesperrt: frozenset = frozenset()) -> list:
    """[(index, art)] der Wörter eines Gesundheitssatzes bzw. -texts (text.split()), die an seinen Stellen geschwärzt
    bleiben: art "namen" oder None (Zahl, Datum, Versalien, unbekanntes Wort ohne Beleg: Kategorie des Satzes). satz:
    der Text ist ein einzelner Satz (ein_satz) – seit der Wiederaufnahme von Runde 3 gilt für einen Text aus mehreren
    Sätzen dieselbe Regel. gesperrt: Wörter an Namensstellen des Dokuments (namensstellen; Runde 4). Ein groß
    geschriebenes Alltags-, Rollen- oder Sachwort der Wissensbasis bleibt nur an einer belegten Stelle lesbar
    (_belegte_stelle: „im Garten“, „bei starkem Regen“, „Kundin Halter klagt“ für „Kundin“; nicht „Halter klagt …“,
    „Der Halter klagt …“, „Die Kundin klagt …“; Runde 4, V-T8-05)."""
    woerter = " ".join(str(text or "").split()).split()
    klein = not any(ch.isupper() for w in woerter for ch in w)     # ganz klein geschrieben: kein Hauptwort erkennbar
    aus = {}
    for i, roh in enumerate(woerter):
        kern = _ohne_rand(roh)
        k = kern.rstrip(".") or kern
        if not any(ch.isalnum() for ch in k):
            continue
        vor = woerter[i - 1] if i else ""
        nach = woerter[i + 1] if i + 1 < len(woerter) else ""
        if any(ch.isdigit() for ch in k):
            aus[i] = None                             # Zahl, Datum, Alter, Betrag – oder ein Name mit Ziffer
            continue
        if re.search(r"[^\W\d_]['’][^\W\d_]", k) or (len(k) == 1 and k.isupper()) \
                or any(ch.isupper() and not ch.isascii() and ch not in "ÄÖÜ" for ch in k):
            aus[i] = "namen"                          # „d'Alessandro“, „K.“, „Çelik“
            continue
        if not re.search(r"[^\W\d_]", k):
            continue
        kl = k.casefold()
        if _anrede_davor(vor) and not _anrede(k) and not (
                k[:1].islower() and (kl in kennungsformen.FUNKTIONSWOERTER or kl in kennungsformen.KEIN_NAMENSWERT
                                     or kl in _GRAMMATIKWOERTER) and not namenslesart(k)):
            aus[i] = "namen"                          # hinter Anrede/Titel („Frau Regen“, „Frau lohmken“)
            continue
        if _an_namensstelle(roh, vor, gesperrt):
            aus[i] = "namen" if _namenswort(k) else None  # „Patientin Regen“, „Kunde Halter“ (Runde 4, V-T8-05)
            continue
        if _datumsteil(k, vor, nach):
            aus[i] = None                             # „Mai“ in „am 3. Mai“, „Juni“ in „1. Juni 2026“
            continue
        if k.isupper() and len(k) >= 2:
            if namenslesart(k):
                aus[i] = "namen"
            elif not (_WAEHRUNG_RE.match(k) or _RECHTSFORM_RE.match(k) or _medizinisch_belegt(k)):
                aus[i] = None                         # Versalien („PFNÜRL“): Kategorie des Satzes
            continue
        if k[:1].islower():
            if _partikel_vor_namen(roh, nach):
                aus[i] = aus[i + 1] = "namen"         # „von Pfnürl“, „de Vries“, „zu Guttenberg“
            elif kl in kennungsformen.FUNKTIONSWOERTER or kl in kennungsformen.KEIN_NAMENSWERT:
                pass                                  # „an“, „das“, „vom“, „bitte“ (wie harmlos_belegt)
            elif namenslesart(k):
                aus[i] = "namen"                      # „huber“ – auch mehrdeutig: „starke“, „lange“, „braun“ (P1)
            elif kl in _GRAMMATIKWOERTER or _in_liste(k) or _gesundheit_alltag(k) or _medizinisch_belegt(k):
                pass                                  # „wurde“, „gestern“, „unfall“, „knie“, „diabetes“
            elif klein or (_satzanfang(vor) and not _TAG_MONAT_RE.fullmatch(_ohne_rand(vor))) \
                    or _klein_als_hauptwort(woerter, i):
                aus[i] = "namen"                      # „die lohmken hat“, „bei lohmken wurde“; ganz klein geschrieben
            elif not _kleinwort_belegt(k):
                aus[i] = None                         # „und lohmken“, „leidet gstettner“ (Runde 4, V-TW4-01/02)
            continue
        # groß geschrieben
        if kl in kennungsformen.FUNKTIONSWOERTER:
            if not _kurzwort_belegt(k, nach, vor) and (len(k) <= 3 or namenslesart(k)):
                aus[i] = "namen"                      # „Im stürzte“, „An musste“, „waren Wir“
            continue
        if namenslesart(k):
            aus[i] = "namen"                          # „Keller“, „Li“, „Vu“, auch „bis Freitag“, „seit März“
            continue
        if _KALENDER_RE.match(k) and _in_datumsform(vor, nach):
            continue                                  # „am Dienstag“, „bis Donnerstag“
        if len(k) <= 3:
            if not (_in_liste(k) or _gesundheit_alltag(k)) or (
                    not _gesundheit_alltag(k) and _offenes_listenwort(k) and not _belegte_stelle(woerter, i)):
                aus[i] = "namen"                      # „Mo“, „Um“, „Der Hof klagt“ – nicht „am Tag“, „10 Uhr“, „Arm“
            continue
        if _anrede(k) or _gesundheit_alltag(k):
            continue
        if _in_liste(k):
            if _offenes_listenwort(k) and not _medizinisch_belegt(k) and not _belegte_stelle(woerter, i):
                aus[i] = "namen"                      # „Halter klagt …“, „Der Halter klagt …“ (Runde 4, V-T8-05)
            continue
        if _namenswort(k):
            aus[i] = "namen"                          # „Pfnürl“, „Brandstetter“
            continue
        if _medizinisch_belegt(k) or _gebeugt_belegt(k) or (_satzanfang(vor) and kl in _GRAMMATIKWOERTER) \
                or _kompositum_belegt(k) or _hauptwort_hinter_artikel(woerter, i, k, gesperrt):
            continue                                  # „Migräne“, „Orthopäden“, „Carportdach“, „ein Hagelschauer“
        aus[i] = None                                 # ohne Beleg: „unsere Lohmken“, „der Lohmken“, „Lohmken nimmt“
    return sorted(aus.items())


def gestalt_unpassend(art: str, kategorie: str, such: str, gesperrt: frozenset = frozenset(),
                      sachfremd: frozenset = frozenset()) -> bool:
    """Passt die Gestalt eines kurzen Werts nicht zur genannten Art (UEB-1)? Dann nur anbieten – Nachbesserung 11,
    Runde 3 (P1): nur, wenn JEDES Wort positiv als harmlos belegt ist (alle_harmlos). Gesundheit: kein medizinisches Wort
    und jedes Wort belegt harmlos ohne Zahlen („Regen“, „Garage“, „Bitte um einen Rückruf am Donnerstag.“; nicht
    „Keller“, „Do musste“, „K. musste“, „huber musste“, „Schadenmeldung vom 12. Mai 2026“). Anschrift: eine „Straße“ ohne
    Straßengestalt, jedes Wort belegt harmlos samt Zahl-, Betrags- und Datumsformen („Betrag 1.250“ in „über einen
    Betrag 1.250 EUR“; nicht mit einem Wort mit Namenslesart). Nie mit einem Wort an einer Namensstelle („Kunde
    Halter“; gesperrt: Namensstellen des Dokuments; Runde 4, V-T8-05) und nie mit einem groß geschriebenen Wort einer
    offenen Wortklasse, das im Dokument auch außerhalb einer Sachstelle steht („Halter wurde befragt.“; sachfremd).
    Sonst geschwärzt wie in daa58e4."""
    such = " ".join(str(such or "").split())
    if not such:
        return False
    if art == "gesundheit" and kategorie in ("diagnose", "medikament"):
        return not _medizinisch(such) and alle_harmlos(such, gesperrt=gesperrt, sachfremd=sachfremd)
    if art == "anschrift" and kategorie == "strasse":
        return not _strassen_gestalt(such) and alle_harmlos(such, zahlen=True, gesperrt=gesperrt, sachfremd=sachfremd)
    return False


# Nachbesserung 10, Runde 1 (Torverletzung V-T8-03, q11b „alltag“): ein einzelnes Wort, das das Modell als Namen
# nennt, steht direkt hinter einem unbestimmten Artikel oder „im/am/ins/ans“ („ein Hagelschauer“, „im Innendienst“) –
# dort ein Hauptwort. Ohne Vor- oder Familiennamen der Wissensbasis und ohne Gestalt eines Familiennamens (Endung,
# mundartlich „-l“) nur anbieten wie ein ganzer Satz (schwärzen -> melden); „beim/vom/zum“ (Hausnamen) zählen nicht.
# Nachbesserung 11, Runde 3 (P1): hinter einem bestimmten Artikel („die Glasvitrine“, UEB-1) nur ein positiv belegt
# harmloses Wort („das Gartenhaus“, „der Wasserkocher“); hinter dem unbestimmten Artikel bleibt die Regel von daa58e4
# (V-T8-03), verschärft um die Sperren von P1: Ziffer, Apostroph, Großbuchstabe außerhalb des deutschen Alphabets,
# Versalien, Initiale, kurzes Wort, Namenslesart in jeder Schreibweise
_HAUPTWORT_DAVOR_RE = re.compile(r"(?i)(?<![\wäöüß])(ein|eine|einen|einem|einer|eines|im|am|ins|ans|der|die|das|den|"
                                 r"dem|des)[ \t]+$")
_BESTIMMTER_ARTIKEL = frozenset({"der", "die", "das", "den", "dem", "des"})
_MUNDART_L_RE = re.compile(r"(?:[bcdfgkmnprstwxzß]|ch)l$")


def hauptwort_an_der_stelle(text: str, start: int, wert: str, gesperrt: frozenset = frozenset()) -> bool:
    """Steht der Einzelwort-Name wert bei start als Hauptwort im Satz (_HAUPTWORT_DAVOR_RE)? Immer nur ein Wort aus
    Buchstaben mit mindestens vier Zeichen, groß geschrieben (nicht in Versalien, kein Großbuchstabe außerhalb des
    deutschen Alphabets), ohne Namenslesart in irgendeiner Schreibweise, ohne Anrede und ohne Gestalt eines
    Familiennamens (wie daa58e4: Endung, mundartlich „-l“); hinter einem bestimmten Artikel außerdem nur ein positiv
    belegt harmloses Wort (harmlos_belegt: „das Gartenhaus“, „der Wasserkocher“; nicht „die Glasvitrine“). Nie ein Wort
    an einer Namensstelle des Dokuments (gesperrt: „Kunde Halter“ … „der Halter“; Runde 4, V-T8-05)."""
    w = (wert or "").strip()
    if not w or " " in w:
        return False
    m = _HAUPTWORT_DAVOR_RE.search(text, max(0, start - 12), start)
    if not m or not _hauptwort_gestalt(w, gesperrt):
        return False
    return m.group(1).casefold() not in _BESTIMMTER_ARTIKEL or harmlos_belegt(w, gesperrt=gesperrt)


def _hauptwort_gestalt(w: str, gesperrt: frozenset = frozenset()) -> bool:
    """Die Sperren von P1 für ein Hauptwort an der Stelle (hauptwort_an_der_stelle, _hauptwort_hinter_artikel): ein Wort
    aus Buchstaben mit mindestens vier Zeichen, groß geschrieben (nicht in Versalien, kein Großbuchstabe außerhalb des
    deutschen Alphabets), ohne Namenslesart in irgendeiner Schreibweise, ohne Anrede, ohne mundartliches „-l“, ohne
    Gestalt eines Familiennamens und nicht an einer Namensstelle des Dokuments (gesperrt, Runde 4); mit Bindestrich nur
    positiv belegt harmlos."""
    if not _WORTGESTALT_RE.fullmatch(w) or len(w) <= 3 or not w[:1].isupper() or w.isupper() \
            or any(ch.isupper() and not ch.isascii() and ch not in "ÄÖÜ" for ch in w) \
            or namenslesart(w) or _anrede(w) or _MUNDART_L_RE.search(w) or w.casefold() in gesperrt:
        return False
    if "-" in w and not harmlos_belegt(w):
        return False                                  # „ein Kreil-Abenthum“ (Runde 3: daa58e4 schwärzte die Teile)
    try:
        from .. import personenkontext
        return not personenkontext.namensgestalt(w, wissen)
    except Exception:  # pragma: no cover - Wissensbasis beschädigt: im Zweifel schwärzen
        return False


def _angehakt(kategorie: str, art: str, wert: str, aktive) -> str | None:
    """Die Kategorie nach Gestalt, wenn sie angehakt ist – sonst die bisherige der Art (Kennung: Vertrag, Gesundheit:
    Diagnose, Telefon …, auch wenn der Wert als Name umgedeutet wurde), wenn diese angehakt ist (nie weniger Schutz als
    bisher), sonst keine."""
    if kategorie in aktive:
        return kategorie
    bisher = ki.kategorie_fuer(art, wert)
    if bisher in aktive and bisher not in ("strasse", "plzort"):
        return bisher
    if kategorie == "vertrag" and "ausweis" in aktive and _AUSWEIS_GESTALT_RE.fullmatch(str(wert).strip()):
        return "ausweis"                              # KI-17: Gestalt einer amtlichen Ausweisnummer
    return None


def _an_sachstelle(text: str, s: int, e: int) -> bool:
    """Steht das Wort text[s:e] an einer Sachstelle (_sachstelle: „im Wald“, „ein Ofen“, „bei starkem Regen“)?"""
    woerter = text[max(0, s - 80):e].split()
    return bool(woerter) and _sachstelle(woerter, len(woerter) - 1)


def _innen_treffer(text: str, s: int, e: int, plan, aktive) -> list:
    """Treffer der gesperrten Wörter an der Stelle s..e eines angebotenen ganzen Satzes (K2). plan = (art, kategorie,
    [(index, art_des_worts)], wortzahl). Passen die Wörter der Stelle nicht zu denen des Satzes, bleibt die ganze Stelle
    geschwärzt (wie dad88a5)."""
    art, kategorie, sperren, wortzahl = plan
    token = list(re.finditer(r"\S+", text[s:e]))
    if len(token) != wortzahl:
        return [Treffer(s, e, kategorie, QUELLE, SICHERHEIT)]
    aus = []
    for i, wort_art in sperren:
        t = token[i]
        a, b = s + t.start(), s + t.end()
        while a < b and text[a] in _RAND_LINKS:
            a += 1
        while b > a and text[b - 1] in _RAND_RECHTS:
            b -= 1
        kern = text[a:b]
        ohne = kern.rstrip(".")
        if ohne != kern and len(ohne) >= 2 and not ohne[-1:].isdigit() and not _abkuerzung_belegt(ohne):
            b = a + len(ohne)                         # Satzpunkt („weitergeleitet.“), nicht „K.“, „12.“, „Nr.“
        if b <= a:
            continue
        wort = text[a:b]
        if wort_art == "kennung":
            kat = (_kennung(wort) or [("vertrag", wort, wort)])[0][0]
        else:
            kat = wort_art or kategorie
        aus.append(Treffer(a, b, _angehakt(kat, art, wort, aktive) or kategorie, QUELLE, SICHERHEIT))
    return aus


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
    gesucht: dict = {}                     # modus -> {suchtext: (kategorie, wert, angebot)}
    plaene: dict = {}                      # (modus, suchtext) -> (art, kategorie, gesperrte Wörter, Wortzahl)
    nur_namensstelle: dict = {}            # (modus, suchtext) -> nur aus unbelegte_woerter (nicht an Sachstellen)
    namen_dok = None                       # Wörter an Namensstellen des Dokuments (Runde 4, V-T8-05), je Dokument
    sach_dok = frozenset()                 # Wörter außerhalb einer Sachstelle des Dokuments (Runde 4), je Dokument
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
            if namen_dok is None:
                namen_dok = namensstellen(dok.text)
                sach_dok = sachfremde_woerter(dok.text)
            umfeld = _umfeld(dok.text, " ".join(str(roh).split()))
            teile = zerlegen(art, roh, umfeld, namen_dok, sach_dok)
            # ein unpassender Wert (ganzer Satz bzw. ganze Seite, V-T8-03): auch seine Teile nur anbieten – eine
            # unpassende Antwort schwärzt nichts, was die Regeln nicht schwärzen (q11b ganze_seite_kennung)
            unpassend = any(nur_anbieten(art, k, s, roh) for k, _w, s in teile)
            # ein einzelner Satz als Kennung (V-A10-06): seine kennungsartigen Teile bleiben geschwärzt
            satz = unpassend and art == "kennung" and ein_satz(roh)
            ganz = " ".join(str(roh).split())
            # K2 (Runde 3): im Satz als Kennung jedes nicht belegt harmlose Wort, im Gesundheitssatz bzw. -text jeder
            # Name und jede Zahl – an den Stellen des Satzes selbst
            sperren = satz_sperrwoerter(ganz, namen_dok, sach_dok) if satz else \
                gesundheit_sperrwoerter(ganz, ein_satz(roh), namen_dok) if unpassend and art == "gesundheit" else []
            # verworfene groß geschriebene Wörter, die auch ein Familienname sein können: nur anbieten (V-T8-04) – nur
            # mit positivem Beleg; jedes andere verworfene Wort bleibt geschwärzt (Runde 3, K1)
            angebote = nie_frei_anbieten(roh, teile, namen_dok, sach_dok)
            gesperrt = verworfen_geschwaerzt(roh, teile, namen_dok, sach_dok)
            # ein Wort an einer Namensstelle des Dokuments, das nur Teil eines behaltenen längeren Werts ist („Kunde
            # Halter“): auch an jeder anderen Stelle geschwärzt (Runde 4, V-T8-05) – nicht im ganzen Satz bzw. Text
            namensstelle = [t for t in unbelegte_woerter(roh, teile, namen_dok) if t not in gesperrt] \
                if not unpassend else []
            # behält die Schutzregel den Wert nur wegen der Namens- bzw. Sachstellen des Dokuments („den Wasser“ als
            # Geburtsdatum, „Wasser“ steht auch in „Das Wasser lief …“), bleiben die Wörter, die sie ohne diese Stellen
            # verworfen und angeboten hätte (wie daa58e4, V-T8-04), an jeder anderen Stelle mindestens angeboten (P3:
            # nie frei) – nur Wörter, die hier nicht schon Teil, Angebot oder geschwärzt sind (Runde 4, Weitergabe)
            if namen_dok or sach_dok:
                schon_hier = {s for _k, _w, s in teile + angebote + gesperrt + namensstelle}
                angebote += [t for t in nie_frei_anbieten(roh, zerlegen(art, roh, umfeld))
                             if t[2] not in schon_hier and t not in angebote]
            # im einzelnen Satz auch die kurzen Kennungen („4471“, „K-12“; V-TW2-08/09) – als eigene Teile im ganzen
            # Dokument, wo die Zerlegung sie nicht schon nennt (_kennung braucht vier Buchstaben oder Ziffern)
            kurz = kennungen_im_satz(ganz) if satz else []
            schon = {s for _k, _w, s in teile}
            zusatz = [z for w in kurz if w not in schon for z in (_kennung(w) or [("vertrag", w, w)])]
            # Herkunft: "teil" (zerlegen, Zusatz), "angebot" (nie_frei_anbieten), "gesperrt" (verworfen_geschwaerzt) –
            # Runde 3: ein Teil, den nie_frei_anbieten mit gleichem Text nennt („Kreil-Abenthum“), bleibt geschwärzt
            eintraege = [(t, "teil") for t in teile + zusatz] + [(t, "angebot") for t in angebote] \
                + [(t, "gesperrt") for t in gesperrt] + [(t, "namensstelle") for t in namensstelle]
            for (kategorie, wert, such), herkunft in eintraege:
                teil_im_satz = satz and such != ganz and herkunft != "angebot" and (kennungsteil(such) or such in kurz)
                angebot = herkunft == "angebot" or (herkunft == "teil" and (
                    (unpassend and not teil_im_satz) or nur_anbieten(art, kategorie, such, roh)
                    or gestalt_unpassend(art, kategorie, such, namen_dok, sach_dok)))
                kategorie = _angehakt(kategorie, art, wert, kontext.aktive)
                if kategorie:
                    modus = modus_fuer(kategorie)
                    je_such = gesucht.setdefault(modus, {})
                    # ein Wort nur von einer Namensstelle: an einer Sachstelle des Dokuments („im Wald“) nicht
                    nur_namensstelle[(modus, such)] = nur_namensstelle.get((modus, such), True) \
                        and herkunft == "namensstelle"
                    if such not in je_such or (je_such[such][2] and not angebot):
                        je_such[such] = (kategorie, wert, angebot)     # ein passender Fund desselben Texts gewinnt
                    if sperren and angebot and such == ganz and wert == ganz:
                        plaene[(modus, such)] = (art, kategorie, sperren, len(ganz.split()))
    treffer = []
    for modus, je_such in gesucht.items():
        for such, stellen in ganzwort_stellen_viele(dok, list(je_such), modus).items():
            kategorie, wert, angebot = je_such[such]
            plan = plaene.get((modus, such)) if angebot else None
            for s, e in stellen:
                if such != wert:                # "Herr Wald": nur der Name wird Stelle
                    i = dok.text[s:e].casefold().rfind(wert.casefold())
                    if i < 0:
                        continue
                    s, e = s + i, s + i + len(wert)
                if nur_namensstelle.get((modus, such)) and _an_sachstelle(dok.text, s, e):
                    continue                    # „Herr Wald … im Wald“: die Sache bleibt (Sachstelle, Runde 4)
                hier = angebot or (kategorie == "namen"
                                   and hauptwort_an_der_stelle(dok.text, s, wert, namen_dok or frozenset()))
                treffer.append(Treffer(s, e, kategorie, QUELLE_ANGEBOT if hier else QUELLE, SICHERHEIT))
                if plan:
                    treffer += _innen_treffer(dok.text, s, e, plan, kontext.aktive)
    # dieselbe Stelle aus zwei Suchtexten („Herr Wald“ und „Wald“ von einer Namensstelle): einmal
    return list(dict.fromkeys(treffer))
