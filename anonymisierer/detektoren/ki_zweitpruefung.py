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


def _nie_geheim_wort(wort: str, art: str) -> bool:
    """Kann dieses Wort kein Teil eines geheimen Werts sein? Familien- und Vornamen (auch in Versalien) nie; sonst nur
    Kalenderwörter, Abkürzungen, kurze Funktionswörter, Anreden, Etiketten, Rechtsformen, Wörter der Erlaubnisliste,
    höchstens zweistellige Zahlen, Beträge und Daten in der Zukunft – und, außer bei Gesundheitsangaben (Art. 9:
    „Brille“, „Husten“), Alltags-, Berufs- und Sachwörter ohne Namenseintrag."""
    w = wort.strip(",;()[]„“\"'!?")
    if not w or not any(ch.isalnum() for ch in w):
        return True
    if not any(ch.isalpha() for ch in w):
        if sum(ch.isdigit() for ch in w) <= 2 or re.fullmatch(r"\d{1,3}(?:\.\d{3})*,\d{2}", w):
            return True                                   # „17“, „3.“, Betrag „1.250,00“
        m = _DATUM_RE.fullmatch(w)
        jahr = next((g for g in m.groups() if g), None) if m else None
        return bool(jahr and len(jahr) == 4 and int(jahr) > datetime.date.today().year)   # Datum in der Zukunft
    kern = w.rstrip(".:")
    for form in {kern, kern.title()}:
        if wissen.ist_nachname(form) or wissen.ist_vorname(form) or wissen.ist_mehrdeutig(form) \
                or wissen.ist_vorname_mehrdeutig(form):
            return False                                  # Wörter, die auch Name sind, nie (P3)
    if any(ch.isdigit() for ch in w):
        return False                                      # Buchstaben und Ziffern: eine Kennung
    if _RECHTSFORM_RE.match(w) or _KALENDER_RE.match(kern) or _WAEHRUNG_RE.match(kern) \
            or _ETIKETT_WORT_RE.match(w.rstrip(":")):
        return True
    if w.endswith(".") and len(kern) <= 4 and kern.isalpha():
        return True                                       # Abkürzung „Nr.“, „Tel.“, „geb.“
    if art != "gesundheit" and kern.isalpha() and (kern.islower() and len(kern) <= 4
                                                   or not kern.isupper() and len(kern) <= 3):
        return True                                       # Funktionswort „im“, „und“, „Am“ (nicht Initialen „MM“)
    if wissen.ist_anrede_titel(w) or wissen.ist_allowlist(kern) \
            or wissen.normalisieren(kern) in wissen.menge("etiketten_person"):
        return True
    if art == "gesundheit":
        return False
    return wissen.ist_allerweltswort(kern) or any(wissen.normalisieren(kern) in wissen.menge(liste)
                                                  for liste in ("berufe", "sachnamen"))


def _nie_geheim(text: str, art: str) -> bool:
    """Kann der Text kein geheimer Wert sein (jedes Wort nach _nie_geheim_wort; Beträge „4180 Euro“ zählen nicht)?"""
    return all(_nie_geheim_wort(w, art) for w in _BETRAG_IM_TEXT_RE.sub(" ", text).split())


def zerlegen(art: str, wert: str, umfeld: str = "") -> list:
    """[(kategorie, wert, suchtext)] eines Funds des Modells: Namen ohne Anrede, Anschriften je Teil (Straße |
    PLZ Ort), Daten nach ihrer Gestalt (Kategorie nach den Mustern der Regeln), Gesundheitsangaben als Medikament oder
    Diagnose. Geschwärzt wird wert an jeder Stelle, an der suchtext steht. umfeld: Text vor dem Wert (Etikett).

    Schutzregel (Grundsatz „nur verschärfen“): Was die bisherige Zerlegung (vor der Gestaltprüfung) schwärzte, bleibt,
    es sei denn, der Rest nach Abzug der neuen Teile kann kein geheimer Wert sein (_nie_geheim: „Dienstag“, „Nr.“,
    „Tel. “ vor der Nummer, „17“ …). Ein einzelnes Alltagswort ohne Namenseintrag („Regen“) bleibt dann nur hinter einer
    Anrede geschwärzt („Frau Regen“). Die Gestaltprüfung senkt so nur die Über-Schwärzung durch nie geheime Werte."""
    wert = " ".join(str(wert or "").split())
    if len(wert) < 2:
        return []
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
        if not _nie_geheim(rest, art):
            if (kategorie, alt_wert, such) not in aus:
                aus.append((kategorie, alt_wert, such))
        elif (rest.strip() == such == alt_wert and _EIN_WORT_RE.fullmatch(alt_wert) and alt_wert[:1].isupper()
              and not alt_wert.isupper() and not _KALENDER_RE.match(alt_wert) and not _kein_name(alt_wert)):
            # nie geheim als Wort – als Name (kein Rollenwort) nur hinter einer Anrede
            for anrede in ("Herr", "Herrn", "Frau"):
                eintrag = ("namen", alt_wert, f"{anrede} {alt_wert}")
                if eintrag not in aus:
                    aus.append(eintrag)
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


def nie_frei_anbieten(wert: str, teile: list) -> list:
    """[("namen", wort, wort)]: die groß geschriebenen Wörter eines KI-Funds, die zerlegen() verwirft und die zugleich
    ein Familienname sein können (_name_moeglich) – nur anbieten, nie schwärzen (V-T8-04). Verworfen heißt: kein Wort
    eines Teils, den zerlegen() aus dem Wert selbst behält (teile; „Herr Wald“ vom Modell: nur dort). Ergänzt die
    Schutzregel nur die Anrede („Herr Regen“ für „Regen“), gilt das Wort allein als verworfen. Abkürzungen („Tel.“,
    „Nr.“) zählen nicht."""
    roh_wert = " ".join(str(wert or "").split())
    behalten = set()
    for _, w, s in teile:
        if s and s in roh_wert:
            # auch das ganze Bindestrich-Wort eines behaltenen Teils („Kaiser-Friedrich-Promenade 4“): es ist nicht
            # verworfen (Nachbesserung 11, Gegenprobe zu OB-1: es wurde sonst zusätzlich als Name angeboten)
            behalten |= {x.casefold() for x in re.findall(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*", f"{w} {s}")}
            behalten |= {x.casefold() for x in re.findall(r"[^\W\d_]+", f"{w} {s}")}
    aus = []
    for roh in roh_wert.split():
        w = roh.strip(_ANGEBOT_RAND)
        if roh.rstrip(_ANGEBOT_RAND.replace(".", "")).endswith(".") and len(w) <= 4:
            continue                                      # Abkürzung „Tel.“, „Nr.“, „Str.“
        if w and w.casefold() not in behalten and _name_moeglich(w) and ("namen", w, w) not in aus:
            aus.append(("namen", w, w))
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


# Nachbesserung 11, Runde 1 (Torverletzung V-T8-N11-01..04): UEB-1 bot auch Werte nur an, in denen ein Name steht –
# mehrere Wörter ohne medizinisches Wort („Lohmken Blitzschlag“, „Pfnürl musste“, „Kreidimayr weggezogen“ aus der
# Texterkennung) und ein einzelnes Wort, das zugleich Familienname ist („Fink.“); daa58e4 und dad88a5 schwärzten sie
# (die KI nimmt nie eine Schwärzung weg). Ein Wort, das ein Name sein kann, hält den Wert jetzt geschwärzt: ein Vor- oder
# Familienname der Wissensbasis (auch mehrdeutig; ein Kalenderwort nur außerhalb eines Datums – „bis Freitag“, „12. Mai
# 2026“ sind Daten) oder ein groß geschriebenes Wort, das die Wissensbasis weder als Alltags-, Berufs-, Sach-,
# Etikett-, Kalender- noch als Funktionswort kennt (auch Zusammensetzungen und Orte: „Huberbauer“ ist aus zwei
# Wörtern gebildet und doch ein Familienname). Nur Werte ganz aus bekannten Wörtern bleiben Angebot (UEB-1: „Garage“,
# „Bitte Rückruf bis Donnerstag.“)
_DATUM_DAVOR = frozenset({"am", "ab", "bis", "vom", "von", "seit", "zum", "zur", "im", "jeden", "jedem", "diesen",
                          "dieser", "diesem", "nächsten", "nächster", "nächstem", "kommenden", "kommender", "letzten",
                          "letzter", "vergangenen", "vergangener", "anfang", "mitte", "ende"})
_TAG_DAVOR_RE = re.compile(r"^\d{1,2}\.$")
_JAHR_DAHINTER_RE = re.compile(r"^\d{4}[.,;:!?)]*$")


def _auch_name(wort: str) -> bool:
    """Ist das Wort ein Vor- oder Familienname der Wissensbasis (auch ein mehrdeutiges Wort: „Fink“, „Keller“)?"""
    return bool(wissen.ist_vorname(wort) or wissen.ist_nachname(wort) or wissen.ist_mehrdeutig(wort)
                or wissen.ist_vorname_mehrdeutig(wort))


def _bekanntes_wort(wort: str) -> bool:
    """Kennt die Wissensbasis das Wort als Alltags-, Berufs-, Sach-, Etikett-, Kalender- oder Funktionswort?"""
    k = wort.casefold()
    return bool(k in kennungsformen.FUNKTIONSWOERTER or k in kennungsformen.KEIN_NAMENSWERT
                or _KALENDER_RE.match(wort) or wissen.ist_allerweltswort(wort) or wissen.ist_beruf(wort)
                or any(wissen.normalisieren(wort) in wissen.menge(liste)
                       for liste in ("sachnamen", "etiketten_person", "berufe")))


# Nachbesserung 11, Runde 2 (Torverletzung V-TW2-05..07): name_im_wert übersprang jedes Wort, das _name_moeglich nicht
# prüft (mindestens drei Buchstaben, keine Ziffer) – kurze Namen („Xu musste“, „Ng klagt“), Namen mit kurzem Teil vor dem
# Apostroph („O'Neill stürzte“) und die Lesart der Texterkennung mit Ziffer statt Buchstabe („Pfnür1 musste“: 1 statt l;
# „5chmidt“, „0'Neill“). daa58e4 und dad88a5 schwärzten solche Werte (die KI nimmt nie eine Schwärzung weg). Ein solches
# Wort kann jetzt ebenso ein Name sein (_kurzform_name): ein Vor- oder Familienname der Wissensbasis jeder Länge, auch
# in Versalien („XU“), außer einem deutschen Kurzwort aus zwei Buchstaben („Du“, „Na“, „Am“, „Do“ als Wochentag); ein
# Wort aus Groß- und Kleinbuchstaben mit zwei Buchstaben, das kein Kurzwort, keine Abkürzung, kein Namenspartikel und
# kein bekanntes Wort ist („Oz“); ein Wort mit Apostroph, dessen Teil nach dem Apostroph groß beginnt („D'Arcy“); ein
# Wort mit höchstens zwei Ziffern im Wortinnern oder am Rand, die die Texterkennung für Buchstaben liest (0 o, 1 l, 2 z,
# 4 a, 5 s, 6 b, 8 b), das so gelesen die Gestalt eines Namens hat – nicht neben einem Bindestrich („3-Zimmer-Wohnung“,
# „10-jährige“) und nicht ein bekanntes Wort mit Zahl dahinter („Stufe2“). Nie Anrede, Rechtsform, Währung, Etikett,
# Abkürzung oder Organisation der Erlaubnisliste.
_KURZWOERTER = frozenset({"ab", "am", "an", "da", "du", "ei", "er", "es", "im", "in", "ja", "je", "na", "ob", "oh", "so",
                          "um", "wo", "zu", "öl", "mo", "di", "mi", "do", "fr", "sa"})
_APOSTROPH_NAME_RE = re.compile(r"[^\W\d_]{1,3}['’][A-ZÄÖÜ][^\W\d_]+(?:-[^\W\d_]+)*")
_OCR_ZIFFER_BUCHSTABE = {"0": "o", "1": "l", "2": "z", "4": "a", "5": "s", "6": "b", "8": "b"}
_NAMENSGESTALT_RE = re.compile(r"[A-ZÄÖÜ](?:['’][A-ZÄÖÜ])?[a-zäöüß]{2,}(?:-[A-ZÄÖÜ][a-zäöüß]+)*")


def _ocr_lesart_name(w: str) -> bool:
    """Ist ein Wort mit Ziffern die Lesart der Texterkennung eines Namens („Pfnür1“, „5chmidt“, „0'Neill“)?"""
    ziffern = [ch for ch in w if ch.isdigit()]
    if not ziffern or len(ziffern) > 2 or sum(ch.isalpha() for ch in w) < 3 or re.search(r"\d-|-\d", w) \
            or any(ch not in _OCR_ZIFFER_BUCHSTABE for ch in ziffern):
        return False
    stamm = w.rstrip("0123456789")
    if stamm != w and _bekanntes_wort(stamm):
        return False                                  # „Stufe2“, „Tarif1“
    gelesen = "".join((_OCR_ZIFFER_BUCHSTABE[ch].upper() if i == 0 else _OCR_ZIFFER_BUCHSTABE[ch])
                      if ch.isdigit() else ch for i, ch in enumerate(w))
    return bool(_NAMENSGESTALT_RE.fullmatch(gelesen))


def _kurzform_name(wort: str) -> bool:
    """Kann ein Wort, das _name_moeglich wegen seiner Gestalt nicht prüft, ein Name sein (V-TW2-05..07)?"""
    w = str(wort or "")
    if not w or wissen.ist_anrede_titel(w) or _RECHTSFORM_RE.match(w) or _WAEHRUNG_RE.match(w) \
            or _ETIKETT_WORT_RE.match(w) or _ABKUERZUNG_RE.match(w) or wissen.ist_allowlist(w):
        return False
    if any(ch.isdigit() for ch in w):
        return _ocr_lesart_name(w)
    if not w[:1].isupper() or (len(w) == 2 and w.casefold() in _KURZWOERTER):
        return False
    if _auch_name(w):
        return True                                   # „Xu“, „Ng“, „O'Neill“, „XU“
    if re.fullmatch(r"[A-ZÄÖÜ][a-zäöüß]", w):
        return not _bekanntes_wort(w) and not wissen.ist_partikel(w)
    return bool(_APOSTROPH_NAME_RE.fullmatch(w)) and not _bekanntes_wort(w)


def name_im_wert(such: str) -> bool:
    """Steht im Wert ein groß geschriebenes Wort, das ein Name sein kann (V-T8-N11)? Ein Vor- oder Familienname der
    Wissensbasis (ein Kalenderwort nicht in einem Datum: „bis Freitag“, „am Mittwoch“, „12. Mai 2026“) oder ein Wort,
    das die Wissensbasis nicht als bekanntes Wort ohne Namen kennt (_bekanntes_wort); dazu kurze Namen, Namen mit
    Apostroph und Lesarten der Texterkennung mit Ziffer (_kurzform_name: „Xu“, „Ng“, „O'Neill“, „Pfnür1“; V-TW2-05..07)."""
    woerter = " ".join(str(such or "").split()).split()
    for i, roh in enumerate(woerter):
        w = roh.strip(_ANGEBOT_RAND)
        if w and not _name_moeglich(w) and _kurzform_name(w):
            return True
        if not w or not w[:1].isupper() or not _name_moeglich(w):
            continue
        if _KALENDER_RE.match(w):
            vor = woerter[i - 1].strip(_ANGEBOT_RAND.replace(".", "")) if i > 0 else ""
            nach = woerter[i + 1] if i + 1 < len(woerter) else ""
            if vor.casefold() in _DATUM_DAVOR or _TAG_DAVOR_RE.match(vor) or _JAHR_DAHINTER_RE.match(nach):
                continue                                  # ein Datum („bis Freitag“, „12. Mai 2026“)
        if _auch_name(w) or not _bekanntes_wort(w):
            return True
    return False


# Nachbesserung 11, Runde 2 (Torverletzung V-TW2-08/09): auch eine KURZE Kennung in einem einzelnen Satz, den das Modell
# als Kennung nennt („Die Akte 4471 wurde gestern an den Regulierer weitergeleitet.“, „Die Sache K-12 liegt beim
# Gutachter zur Prüfung vor.“), blieb nur Angebot – kennungsteil verlangt fünf Zeichen, _kennung vier; dad88a5 schwärzte
# den ganzen Satz. Jetzt bleibt jedes Wort des Satzes mit einer Ziffer geschwärzt, das eine Kennung sein kann: nicht eine
# höchstens zweistellige Zahl („Nr. 7“, „12.“), ein Betrag („1.250,00“, „800 EUR“) oder ein Datum in der Zukunft
# (_nie_geheim_wort), nicht eine Zahl mit Tausenderpunkt oder Dezimalkomma („1.600“, „2,5“), ein Datum oder sein Teil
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
    „A7“, „Akte 2027“)? davor: das Wort vor ihm im Satz (Zeitangabe vor einer Jahreszahl)."""
    w = str(wort or "").strip(_ANGEBOT_RAND)
    if not w or not any(ch.isdigit() for ch in w) or _nie_geheim_wort(w, "kennung"):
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
    """Die Wörter eines Satzes, die eine Kennung sein können (kurze_kennung; Beträge mit Währung zählen nicht)."""
    aus, vor = [], ""
    for roh in _BETRAG_IM_TEXT_RE.sub(" ", " ".join(str(satz or "").split())).split():
        w = roh.strip(_ANGEBOT_RAND)
        if w and kurze_kennung(w, vor) and w not in aus:
            aus.append(w)
        vor = roh
    return aus


def gestalt_unpassend(art: str, kategorie: str, such: str) -> bool:
    """Passt die Gestalt eines kurzen Werts nicht zur genannten Art (UEB-1)? Dann nur anbieten. Gesundheit: kein
    medizinisches Wort, kein Wort, das ein Name sein kann (name_im_wert: „Pfnürl musste“, „Fink.“ bleiben geschwärzt), und
    entweder ein einzelnes Alltags-, Sach-, Orts-, Berufs- oder Etikettwort oder mehrere Wörter. Anschrift: eine „Straße“
    ohne Straßengestalt."""
    such = " ".join(str(such or "").split())
    if not such:
        return False
    if art == "gesundheit" and kategorie in ("diagnose", "medikament"):
        if _medizinisch(such):
            return False
        woerter = such.split()
        if len(woerter) > 1:
            return not name_im_wert(such)
        w = woerter[0].strip(_ANGEBOT_RAND)
        if not w or _auch_name(w):
            return False                              # „Fink.“: zugleich Familienname – geschwärzt (V-T8-N11-03)
        return bool(wissen.ist_allerweltswort(w) or wissen.ist_ort(w)
                    or bool(wissen.ist_beruf(w)) or bool(_KALENDER_RE.match(w))
                    or wissen.normalisieren(w) in wissen.menge("sachnamen")
                    or wissen.normalisieren(w) in wissen.menge("etiketten_person"))
    if art == "anschrift" and kategorie == "strasse":
        return not _strassen_gestalt(such)
    return False


# Nachbesserung 10, Runde 1 (Torverletzung V-T8-03, q11b „alltag“): ein einzelnes Wort, das das Modell als Namen
# nennt, steht direkt hinter einem unbestimmten Artikel oder „im/am/ins/ans“ („ein Hagelschauer“, „im Innendienst“) –
# dort ein Hauptwort. Ohne Vor- oder Familiennamen der Wissensbasis und ohne Gestalt eines Familiennamens (Endung,
# mundartlich „-l“) nur anbieten wie ein ganzer Satz (schwärzen -> melden); „beim/vom/zum“ (Hausnamen) zählen nicht.
# Nachbesserung 11 (UEB-1): ebenso hinter einem bestimmten Artikel („die Glasvitrine“) – ein Name mit Artikel
# („der Brandstetter“, „die Huber“, „der Zettl“) hat dort seinen Beleg und bleibt geschwärzt
_HAUPTWORT_DAVOR_RE = re.compile(r"(?i)(?<![\wäöüß])(?:ein|eine|einen|einem|einer|eines|im|am|ins|ans|der|die|das|den|"
                                 r"dem|des)[ \t]+$")
_MUNDART_L_RE = re.compile(r"(?:[bcdfgkmnprstwxzß]|ch)l$")


def hauptwort_an_der_stelle(text: str, start: int, wert: str) -> bool:
    """Steht der Einzelwort-Name wert bei start als Hauptwort im Satz (_HAUPTWORT_DAVOR_RE) und ist er weder ein Vor-
    oder Familienname der Wissensbasis noch von der Gestalt eines Familiennamens?"""
    w = (wert or "").strip()
    if not w or " " in w or not _HAUPTWORT_DAVOR_RE.search(text, max(0, start - 12), start):
        return False
    if wissen.ist_vorname(w) or wissen.ist_nachname(w) or _MUNDART_L_RE.search(w):
        return False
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
            teile = zerlegen(art, roh, _umfeld(dok.text, " ".join(str(roh).split())))
            # ein unpassender Wert (ganzer Satz bzw. ganze Seite, V-T8-03): auch seine Teile nur anbieten – eine
            # unpassende Antwort schwärzt nichts, was die Regeln nicht schwärzen (q11b ganze_seite_kennung)
            unpassend = any(nur_anbieten(art, k, s, roh) for k, _w, s in teile)
            # ein einzelner Satz als Kennung (V-A10-06): seine kennungsartigen Teile bleiben geschwärzt
            satz = unpassend and art == "kennung" and ein_satz(roh)
            ganz = " ".join(str(roh).split())
            # verworfene groß geschriebene Wörter, die auch ein Familienname sein können: nur anbieten (V-T8-04)
            angebote = nie_frei_anbieten(roh, teile)
            # im einzelnen Satz auch die kurzen Kennungen („4471“, „K-12“; V-TW2-08/09) – als eigene Teile, wo die
            # Zerlegung sie nicht schon nennt (_kennung braucht vier Buchstaben oder Ziffern)
            kurz = kennungen_im_satz(ganz) if satz else []
            schon = {s for _k, _w, s in teile}
            zusatz = [z for w in kurz if w not in schon for z in (_kennung(w) or [("vertrag", w, w)])]
            for kategorie, wert, such in teile + angebote + zusatz:
                teil_im_satz = satz and such != ganz and (kategorie, wert, such) not in angebote \
                    and (kennungsteil(such) or such in kurz)
                angebot = (unpassend and not teil_im_satz) or (kategorie, wert, such) in angebote \
                    or nur_anbieten(art, kategorie, such, roh) or gestalt_unpassend(art, kategorie, such)
                kategorie = _angehakt(kategorie, art, wert, kontext.aktive)
                if kategorie:
                    je_such = gesucht.setdefault(modus_fuer(kategorie), {})
                    if such not in je_such or (je_such[such][2] and not angebot):
                        je_such[such] = (kategorie, wert, angebot)     # ein passender Fund desselben Texts gewinnt
    treffer = []
    for modus, je_such in gesucht.items():
        for such, stellen in ganzwort_stellen_viele(dok, list(je_such), modus).items():
            kategorie, wert, angebot = je_such[such]
            for s, e in stellen:
                if such != wert:                # "Herr Wald": nur der Name wird Stelle
                    i = dok.text[s:e].casefold().rfind(wert.casefold())
                    if i < 0:
                        continue
                    s, e = s + i, s + i + len(wert)
                hier = angebot or (kategorie == "namen" and hauptwort_an_der_stelle(dok.text, s, wert))
                treffer.append(Treffer(s, e, kategorie, QUELLE_ANGEBOT if hier else QUELLE, SICHERHEIT))
    return treffer
