"""Wissensbasierte Detektoren mit Personenkontext (Vertrag Abschnitt 3, Schutzstufen Abschnitt 9).

    wissen.gesundheit  Diagnosen, Medikamente (Listen der Wissensbasis), ICD-10-Codes und Körpermaße – nur mit
                       Gesundheitskontext (Diagnose:, leidet an, Medikation:, ICD-Code, Dosierung)
                       -> Kategorien "diagnose", "medikament". In „maximal“ geschwärzt; in „hoch“ erkennt die
                       Analyse sie als Hinweis (muster.hinweis_kategorien) und bietet sie abgewählt an.
                       Stützt sich ein Treffer nur auf allgemeine Wörter (Therapie, ambulant, Krankenhaus, Reha …),
                       die genauso in Tarif- und Leistungsübersichten stehen, ist er nur vermutet: Quelle
                       "wissen.gesundheit.vermutet", Sicherheit 0.5 (erkannt wird er trotzdem).
    wissen.beruf       Beruf hinter einem Etikett (Beruf:, ausgeübte Tätigkeit:) oder im Satz (arbeitet als,
                       ist … von Beruf), in der Spalte "Beruf"/"Tätigkeit" einer Personentabelle und unter dem
                       Etikett eines Kastenformulars ("Beruf (genaue Tätigkeit)" ⏎ "Pflegehelferin"), auch in einer
                       Formularzeile aus Feldbezeichnern mit der Wertzeile darunter (Scan: "Telefon ⇥⇥ Beruf" ⏎
                       "08631 98765 ⇥⇥ Pflegehelferin") -> "beruf"; die Nachbarzelle einer Kopfzeile ist kein Beruf
    org.arbeitgeber    Organisation hinter "Arbeitgeber:" oder im Satz (beschäftigt bei, arbeitet … bei der …)
                       -> "arbeitgeber"; Versicherer, Banken und Behörden der Erlaubnisliste bleiben IMMER stehen
    ort                Ort ohne PLZ: Ort-Datum-Zeilen ("St. Ingbert, 03.04.2025"), Geburts-/Wohnort hinter einem
                       Etikett oder "geboren in", "wohnhaft in" -> "ort"
    international      ausländische Anschriften (NL, PL, CZ, IT, FR, ES, HU, TR, DK/SE/NO, UK …) und Kennzeichen
                       hinter einem Etikett -> "international"
    wissen.geburt      Datum ohne Stichwort direkt hinter einem Namen ("Max Mustermann, 02.09.61"), Alter in
                       Klammern hinter einem Namen ("Anna Berg (54)"); im Familien- und Versichertenkontext
                       (personenkontext: "Kind 2: Bastian Leutgeb, 30.06.2018", Kinderliste unter "Kinder:") in jedem
                       Alter, nicht hinter Behandlern; in „maximal“ zusätzlich jedes plausible Geburtsdatum außerhalb
                       von Vertragsdaten -> "geburt"

Die Text-Funktionen (berufe_stellen, …) arbeiten auf normalisiertem Text und liefern [(start, ende)]; muster.py
nutzt sie für die Text-Schnittstelle (Formularfelder, Werkzeuge).
"""

from __future__ import annotations

import bisect
import datetime
import re

from .. import kennungsformen, muster, personenkontext, wissen
from . import ALLE_PROFILE, Treffer, detektor, entfernen

_GROSS = "A-ZÄÖÜÀ-ÖØ-ÞĀĂĄĆČĎĐĒĖĘĚĞĢĪĮİĶĹĻĽŁŃŅŇŌŐŒŔŘŚŞŠŢŤŪŮŰŲŹŻŽ"
_KLEIN = "a-zäöüßà-öø-ÿāăąćčďđēėęěğģīįıķĺļľłńņňōőœŕřśşšţťūůűųźżžșț"
_WORT_GROSS = f"[{_GROSS}][{_KLEIN}{_GROSS}'’\\-]*"
_ZEILENENDE_RE = re.compile(r"[\n]")


def _zeilen_grenzen(text: str, pos: int) -> tuple:
    a = text.rfind("\n", 0, pos) + 1
    e = text.find("\n", pos)
    return a, (len(text) if e < 0 else e)


def _zelle_ende(text: str, pos: int, grenze: int = 120) -> int:
    """Ende eines Werts ab pos: Zeilenende, Tabulator, zwei Leerzeichen oder Semikolon."""
    m = re.compile(r"\n|\t|[ ]{2,}|;").search(text, pos, min(len(text), pos + grenze))
    return m.start() if m else min(len(text), pos + grenze)


def _rstrip_stelle(text: str, s: int, e: int, zeichen: str = " \t.,;:") -> tuple:
    while e > s and text[e - 1] in zeichen:
        e -= 1
    while s < e and text[s] in " \t":
        s += 1
    return s, e


# ======================================================================
# Gesundheit
# ======================================================================
_ICD_RE = re.compile(r"(?<![\w.])([A-TV-Z][0-9]{2}(?:\.[0-9]{1,2}[A-Z!*+]?)?)(?:[ \t]?[GVZA])?(?:[ \t]?[LRB])?"
                     r"(?![\w.])")
_ICD_KONTEXT_RE = re.compile(r"(?i:icd(?:-?10(?:-gm)?)?|diagnose[n]?|dg\.|befund|diagnoseschlüssel)[ \t:.\-]*$")
# Gesundheits-Etikett, auch mit der Person zwischen Etikett und Doppelpunkt („Diagnosen Herr Quandel:“, „Medikation
# Frau Lorch:“; Gegenprüfung GP-V02)
_GESUNDHEIT_ETIKETT_RE = re.compile(
    r"(?im)^[ \t•·\-–*]*(?:\d+[.)][ \t]*)?(?:(?:Haupt|Neben|Entlassungs|Aufnahme|Verdachts|Einweisungs|Dauer)?"
    r"[Dd]iagnose[n]?|Befund[e]?|Anamnese|Vorerkrankung(?:en)?|Erkrankung(?:en)?|Beschwerden|"
    r"Behandlung(?:en)?(?:[ \t]*\([^)\n]{0,20}\))?|Gesundheitsfrage[n]?|Gesundheitszustand|Krankheit(?:en)?|"
    r"Medikation|Medikamente|Dauermedikation|Arzneimittel|Therapie|Procedere|Epikrise|Familienanamnese|"
    r"Labor(?:werte|befund)?|Blutwerte|Vitalwerte|Vitalparameter)"
    r"(?:[ \t]+(?:(?:für|von|bei)[ \t]+)?(?:Herrn?|Frau|Hr\.|Fr\.)[ \t]+[A-ZÄÖÜ][\wäöüß'’\-]+"
    r"(?:[ \t]+[A-ZÄÖÜ][\wäöüß'’\-]+)?)?"
    r"[ \t]*:")
_GESUNDHEIT_PROSA_RE = re.compile(
    r"(?i:leidet|litt|leiden|erkrankt|erkrankung|diagnose|diagnostiziert|befund|patient(?:in)?|behandelt|behandlung|"
    r"therapie|anamnese|zustand[ \t]+nach|z\.[ \t]?n\.|v\.[ \t]?a\.|verdacht[ \t]+auf|vorerkrankung|beschwerden|"
    r"symptom|arbeitsunfähig|krankgeschrieben|operiert|operation|eingenommen|verordnet|medikation|einnahme|"
    r"stationär|ambulant|klinik|krankenhaus|reha(?:bilitation)?|gesundheitsfrage|attest|arztbrief|facharzt|"
    r"hausarzt|ärztlich)")
# Wörter mit Bezug zu einer Person oder einem Krankheitsgeschehen (Teilmenge von _GESUNDHEIT_PROSA_RE) und eine
# Anrede mit Namen („Herr Meier“). Die übrigen Kontextwörter (Therapie, Behandlung, ambulant, stationär, Klinik,
# Krankenhaus, Reha, Operation, Erkrankung …) stehen genauso in Tarif- und Leistungsübersichten
# („Psychotherapie 30 Sitzungen, ambulant 100 %“). In Bedingungen und Produktinformationsblättern ohne Person gilt
# ein Fachbegriff als allgemein (_allgemein, GU-06), auch neben diesen Wörtern.
_GESUNDHEIT_PERSON_WORT = (
    r"(?i:leidet|litt|leiden|erkrankt|diagnose|diagnostiziert|befund|patient(?:in)?|behandelt|anamnese|"
    r"zustand[ \t]+nach|z\.[ \t]?n\.|v\.[ \t]?a\.|verdacht[ \t]+auf|vorerkrankung|beschwerden|symptom|"
    r"arbeitsunfähig|krankgeschrieben|operiert|eingenommen|verordnet|medikation|einnahme|attest|arztbrief)")
_GESUNDHEIT_PERSON_RE = re.compile(_GESUNDHEIT_PERSON_WORT + r"|(?<![\wäöüß])(?:Herrn?|Frau)[ \t]+[A-ZÄÖÜ]")
# dieselben Wörter ohne die Anrede: Gesundheitswort für einen Code in Klammern (Nachtrag GU-07) – eine Person allein
# macht „Sehr geehrter Herr Vogelsang, Ihr BMW 320d Touring (G21) …“ nicht zum Diagnoseschlüssel
_GESUNDHEIT_WORT_RE = re.compile(_GESUNDHEIT_PERSON_WORT)
QUELLE_GESUNDHEIT = "wissen.gesundheit"
QUELLE_GESUNDHEIT_VERMUTET = "wissen.gesundheit.vermutet"   # nur allgemeine Fachbegriffe, kein Personenbezug
# Art je Stelle am Dokument (Attribut ARTEN_ATTRIBUT, {(kategorie, start, ende): art}): „allgemein“ (Tarif- und
# Leistungsbeschreibung, Bedingungen, Fragetext mit Antwort „nein“, Briefkopf, Code in Klammern ohne Gesundheitsbezug)
# trägt die Quelle QUELLE_GESUNDHEIT_VERMUTET; die Analyse bietet solche Stellen in „Hoch“ auch mit Personenbezug im
# Dokument nur an (Gegenprüfung GU-05 bis GU-09)
ARTEN_ATTRIBUT = "gesundheit_arten"
# Fachbegriff ganz ohne Zusammenhang: nur in einem Dokument mit Personenbezug gemeldet (angeboten), sonst verworfen
# (Gegenprüfung GP-V02/GP-L06: „Prellung“ einer Geschädigten ohne Kontextwort blieb still)
QUELLE_GESUNDHEIT_OHNE_KONTEXT = "wissen.gesundheit.ohne_kontext"
_ART_RANG = {"allgemein": 0, "ohne": 1, "vermutet": 2, "sicher": 3}
_DOSIS_RE = re.compile(
    r"(?:[ \t]*-?(?:Spray|Tabletten?|Tbl\.?|Kapseln?|Kps\.?|Tropfen|Salbe|Creme|Gel|Retard|retard|forte|"
    r"comp\.?|Inhalat(?:or|ion)|Injektion|Pen|Pflaster|Saft|Lösung|Zäpfchen))?"
    r"(?:[ \t]*\d+(?:[.,]\d+)?[ \t]?(?:mg|µg|ug|mcg|g|ml|IE|I\.E\.|%|Hub|Hübe|E)(?![\w]))?"
    r"(?:[ \t]*(?:\d(?:[.,]5)?-\d(?:[.,]5)?-\d(?:[.,]5)?(?:-\d(?:[.,]5)?)?))?"
    r"(?:[ \t]*(?:bei[ \t]+Bedarf|täglich|tgl\.|morgens|abends|mittags|zur[ \t]+Nacht|wöchentlich|"
    r"\d[ \t]?x[ \t]?(?:täglich|tgl\.|wöchentlich)|nach[ \t]+Bedarf|b\.[ \t]?B\.))?")
# Stärke ohne Einheit direkt hinter dem Wirkstoff („Ibuprofen 600“, „ASS 100“) – keine Menge, kein Betrag, kein Jahr
_DOSIS_ZAHL_RE = re.compile(r"[ \t]+\d{2,4}(?!\d|[.,:/]\d|[ \t]*(?:%|EUR|Euro|€|Stück|Stk|km|Jahre?n?|Tage?n?|"
                            r"Monate?n?|Wochen?|Std|Uhr|Seiten?|x\b))")
_KOERPER_RE = re.compile(
    r"(?<!\d)(?:\d{3}[ \t]?cm[ \t]*/[ \t]*\d{2,3}(?:[.,]\d)?[ \t]?kg"
    r"|(?:Größe|Körpergröße)[ \t]*:?[ \t]*\d{3}[ \t]?cm(?:[ \t]*/[ \t]*\d{2,3}(?:[.,]\d)?[ \t]?kg)?"
    r"|(?:Gewicht|Körpergewicht)[ \t]*:?[ \t]*\d{2,3}(?:[.,]\d)?[ \t]?kg"
    r"|BMI[ \t]*:?[ \t]*\d{2}(?:[.,]\d{1,2})?)(?![\w])")
_DIAGNOSE_LINKS_RE = re.compile(f"(?:[{_GROSS}{_KLEIN}][{_KLEIN}]+(?:e|en|er|es|em)[ \t]+)$")
# Wörter, die wie ein Adjektiv enden, aber keins sind („wie Krebs“, „eine Depression“, „keine Allergie“): die Angabe
# wird nicht um sie nach links erweitert
_KEIN_DIAGNOSE_ADJEKTIV = {
    "wie", "die", "eine", "einer", "einem", "einen", "eines", "keine", "keiner", "keinem", "keinen", "keines",
    "seine", "seiner", "seinem", "seinen", "seines", "ihre", "ihrer", "ihrem", "ihren", "ihres", "meine", "meiner",
    "unsere", "unserer", "unserem", "unseren", "diese", "dieser", "diesem", "diesen", "dieses", "jede", "jeder",
    "jedem", "jeden", "jedes", "alle", "allen", "allem", "aller", "beide", "beiden", "andere", "anderen", "anderer",
    "einige", "einigen", "mehrere", "mehreren", "viele", "vielen", "welche", "welcher", "solche", "solcher",
    "oder", "aber", "unter", "über", "hinter", "wegen", "gegen", "sowie", "ohne", "habe", "hatte", "wurde",
    "werde", "leider", "wieder", "immer", "außer", "ferner", "früher", "später", "weiter", "bitte", "sehe"}
# Erweiterung nach rechts: Seite, Verlauf, Typ/Grad/Stadium, „mit/bei/des … + bis zu zwei Wörter“ (das zweite nur
# großgeschrieben: „bei Herrn Meier“, „des rechten Kniegelenks“ – nicht „nach Unfall bis“, „nach Unfall 2“)
_DIAGNOSE_RECHTS_RE = re.compile(
    r"(?:,?[ \t]+(?:links|rechts|beidseits|beidseitig|bds\.|li\.|re\.|chronisch|akut|rezidivierend|"
    r"mittelgradig|leichtgradig|schwer|leicht|primär|sekundär|paroxysmal|persistierend|"
    r"Typ[ \t]+(?:\d|I{1,3}|IV|V)[a-b]?|Grad[ \t]+(?:\d|I{1,3}|IV|V)|Stadium[ \t]+\w+|"
    r"(?:mit|ohne|bei|durch|des|der|nach)[ \t]+[\wäöüÄÖÜß\-]+(?:[ \t]+[A-ZÄÖÜ][\wäöüÄÖÜß\-]*)?|"
    r"[A-Z]\d(?:/[A-Z]?\d)?|[\wäöüÄÖÜß]+-[\wäöüÄÖÜß\-]+))*"
    r"(?:[ \t]*\((?:[A-TV-Z]\d{2}(?:\.\d{1,2})?[A-Z!*+]?(?:[ \t]?[GVZALRB])*)\))?")
# Grad einer Behinderung oder Pflegebedürftigkeit mit seinem Wert („GdB 50“, „GdB von 70“, „Pflegegrad 3“)
_GRAD_BEGRIFF_RE = re.compile(r"(?i)^(?:gdb|gds|mde|grad der behinderung|grad der schädigungsfolgen|pflegegrad|"
                              r"pflegestufe)$")
_GRAD_WERT_RE = re.compile(r"(?:[ \t]+(?:von|in[ \t]+Höhe[ \t]+von))?[ \t]*:?[ \t]*\d{1,3}(?:[ \t]*%)?(?!\d|[.,]\d)")


# ----------------------------------------------------------------------
# Satz und Personenbezug (Gegenprüfung GP-V02: „Frau Lorch hat Krebs.“ ohne Kontextwort blieb lesbar)
# ----------------------------------------------------------------------
_SATZ_MAX = 320
_SATZZEICHEN_RE = re.compile(r"[.!?;](?=[ \t\n]|$)")
# Punkte, die keinen Satz beenden: Abkürzungen, Initialen, Ordnungs- und Datumszahlen
_KEIN_SATZENDE_RE = re.compile(
    r"(?:(?<![\wäöüß])(?:Dr|Prof|Nr|geb|gest|bzw|ca|z|B|med|dent|Str|Abs|Hr|Fr|vgl|evtl|ggf|inkl|zzgl|usw|etc|Tel|Fa|"
    r"St|Jr|lt|gem|bzgl|bspw|sog|Dipl|Ing|Inh|Kap|Anm|li|re|bds|li|tgl|ca|Mio|Mrd|Tsd|o|u|a|d|i|v|n)"
    r"|(?<![\wäöüß])[A-ZÄÖÜ]|\d)\.$")
_ANREDEZEILE_RE = re.compile(r"(?i)^[ \t]*(?:sehr[ \t]+geehrte[rs]?|liebe[rs]?|hallo|guten[ \t]+(?:tag|morgen)|moin|"
                             r"servus|grüß[ \t]+gott)(?![\wäöüß])")
_GRUSS_DAVOR_RE = re.compile(r"(?i)(?:geehrte[rs]?|liebe[rs]?|hallo|guten[ \t]+tag|hi)[ \t]+$")
_NAMENSWORT = r"[A-ZÄÖÜ][\wäöüß'’\-]+"
_PS_ANREDE_RE = re.compile(r"(?<![\wäöüß])(?:Herrn?|Frau|Hr\.|Fr\.)[ \t]+(?:(?:Dr|Prof)\.(?:[ \t]*(?:med|dent)\.)?"
                           rf"[ \t]+)*{_NAMENSWORT}(?:[ \t]+{_NAMENSWORT})?")
# Rolle mit Namen („die Tochter Mia Gerstl“, „Versicherte Eva Lorch“) oder mit Besitzwort/Artikel („mein Mann“,
# „unsere Tochter“, „die Patientin“) – „die versicherte Person“ und „der Versicherte“ ohne Namen sind Bedingungssprache
_FAMILIE = r"Tochter|Sohn|Kind|Ehemann|Ehefrau|Mann|Mutter|Vater|Bruder|Schwester|Enkel(?:in)?|Partner(?:in)?"
_PS_ROLLE_NAME_RE = re.compile(
    rf"(?<![\wäöüß])(?:Patient(?:in)?|Versicherte[rn]?|Antragsteller(?:in)?|Kund(?:e|in)|{_FAMILIE})"
    rf"[ \t]+{_NAMENSWORT}(?:[ \t]+{_NAMENSWORT})?")
_PS_ROLLE_BESITZ_RE = re.compile(
    rf"(?<![\wäöüß])(?:(?:[Mm]ein|[Uu]nser|[Ii]hr|[Ss]ein|[Dd]ein)e?[ \t]+(?:{_FAMILIE})|"
    r"[Dd](?:er|ie)[ \t]+Patient(?:in)?)(?![\wäöüß])")
_PS_ICH_RE = re.compile(r"(?<![\wäöüß])(?:ich|Ich)(?![\wäöüß])")
# zwei großgeschriebene Wörter, überlappend („Physiotherapie Eva Lorch“: auch „Eva Lorch“)
_PS_ZWEI_WOERTER_RE = re.compile(rf"(?<![\wäöüß])({_NAMENSWORT})(?=[ \t]+({_NAMENSWORT}))")
# Verben, mit denen ein Satz einer Person einen Zustand, ein Leiden oder eine Behandlung zuschreibt
_ZUSTAND_VERB_RE = re.compile(
    r"(?<![\wäöüß])(?:hat|hatte|hätte|habe|haben|hatten|ist|war|wäre|bin|sind|waren|wird|wurde|wurden|leidet|litt|"
    r"leide|nimmt|nahm|nehme|nehmen|bekommt|bekam|bekomme|erhält|erhielt|erhalte|spritzt|spritzte|spritze|trägt|"
    r"trug|trage|braucht|brauchte|brauche|benötigt|benötigte|benötige|erlitt|erleidet|macht|machte|mache|befindet|"
    r"befand|starb|verstarb|geht|ging|kommt|kam|muss|musste|lebt)(?![\wäöüß])")
_VERB_DANACH_RE = re.compile(r"[ \t]+(?:[\wäöüß\-]+[ \t]+)?(?:ist|war|sei|wäre|hat|hatte|leidet|litt)(?![\wäöüß])")
_BEDINGUNG_RE = re.compile(r"(?i)(?<![\wäöüß])(?:wenn|falls|sofern|soweit|ob|sollte[n]?)(?![\wäöüß])")
_BESITZ_DAVOR_RE = re.compile(r"(?<![\wäöüß])(?:[Ii]hr|[Ss]ein|[Mm]ein|[Uu]nser|[Dd]ein|deren|dessen)(?:e[mnrs]?)?"
                              r"[ \t]+(?:[a-zäöü][\wäöüß\-]*(?:e|en|er|es|em)[ \t]+)?$")
_NOTIZ_TRENNER_RE = re.compile(r"[ \t]*(?:[:–—]|,|-(?=[ \t]))")
# Antwort „ja“ auf eine Gesundheitsfrage vor der Angabe in derselben Zeile („…? [X] ja, GdB 70“, „?  ja – Pantoprazol
# 20 mg“, „Wenn ja: Asthma bronchiale“, „Ja: Depression seit 2019“)
_ANTWORT_JA_DAVOR_RE = re.compile(r"(?i)(?:\?[^\n?]*?(?:\[[xX]\]|☒|☑)?[ \t]*(?<![\wäöüß])ja(?![\wäöüß])[ \t]*[,:–\-]"
                                  r"|^[ \t]*(?:(?:wenn|falls)[ \t]+)?ja[ \t]*:"
                                  r"|^[ \t]*(?:angaben|antwort|erläuterung(?:en)?|einzelheiten|grund|details?)"
                                  r"(?:[ \t]+[^\n:]{0,30})?[ \t]*:)[^\n]*$")


# notwendiger Anfang der beiden Formen am Zeilenanfang in _ANTWORT_JA_DAVOR_RE (Vorprüfung, _antwort_ja_davor)
_ANTWORT_JA_ANFANG_RE = re.compile(r"(?i)[ \t]*(?:(?:wenn|falls)[ \t]+)?ja[ \t]*:|[ \t]*(?:angaben|antwort|"
                                   r"erläuterung(?:en)?|einzelheiten|grund|details?)")


def _antwort_ja_davor(text: str, za: int, s: int) -> bool:
    """_ANTWORT_JA_DAVOR_RE in text[za:s]. Ohne Fragezeichen davor in der Zeile und ohne eine der Formen am
    Zeilenanfang kann sie nicht passen – die Zeile wird dann nicht je Begriff ganz durchsucht (bei sehr langen Zeilen
    quadratisch, Torverletzung V-T5-01)."""
    if text.find("?", za, s) < 0 and not _ANTWORT_JA_ANFANG_RE.match(text, za, s):
        return False
    return _ANTWORT_JA_DAVOR_RE.search(text[za:s]) is not None


def _fortsetzung(vorige: str, naechste: str) -> bool:
    """Setzt die Zeile `naechste` den Satz der Zeile `vorige` fort (Umbruch mitten im Satz)? Tabellenzeilen
    (Spaltentrenner), Anredezeilen und Zeilen mit Satzzeichen oder Doppelpunkt am Ende setzen keinen Satz fort."""
    v = vorige.rstrip()
    if not v or not naechste.strip() or _ANREDEZEILE_RE.match(vorige) or "\t" in v or "\t" in naechste:
        return False
    if v[-1] in ".!?:;":
        return False
    if v[-1] in ",(–-" or naechste[:1] in " (" or naechste.lstrip()[:1].islower():
        return True
    letztes = v.split()[-1]
    return letztes[:1].islower()               # „… eine kieferorthopädische“ ⏎ „Behandlung geplant?“ – kein Name


def _satz_grenzen(text: str, s: int, e: int) -> tuple:
    """Satz um text[s:e]: Zeilen, die ihn fortsetzen (höchstens drei davor und danach), darin von der letzten
    Satzgrenze vor s bis zur ersten nach e (Abkürzungen, Initialen und Ordnungszahlen beenden keinen Satz)."""
    a, b = _zeilen_grenzen(text, s)
    for _ in range(3):
        if a < 1:
            break
        va, vb = _zeilen_grenzen(text, a - 1)
        if not _fortsetzung(text[va:vb], text[a:_zeilen_grenzen(text, a)[1]]):
            break
        a = va
    _, b = _zeilen_grenzen(text, max(s, e - 1))
    for _ in range(3):
        if b >= len(text):
            break
        na, nb = _zeilen_grenzen(text, b + 1)
        if not _fortsetzung(text[_zeilen_grenzen(text, max(0, b - 1))[0]:b], text[na:nb]):
            break
        b = nb
    anfang = max(a, s - _SATZ_MAX)
    for m in _SATZZEICHEN_RE.finditer(text, anfang, s):
        if not _KEIN_SATZENDE_RE.search(text[max(0, m.start() - 12):m.end()]):
            anfang = m.end()
    ende = min(b, e + _SATZ_MAX)
    for m in _SATZZEICHEN_RE.finditer(text, e, ende):
        if not _KEIN_SATZENDE_RE.search(text[max(0, m.start() - 12):m.end()]):
            ende = m.end()
            break
    return anfang, ende


def _personen_in(text: str, a: int, b: int) -> list:
    """Personenangaben in text[a:b] als (start, ende): Anrede mit Namen (nicht in der Anrede eines Briefs: „Sehr
    geehrte Frau Meier,“), Rolle mit Namen oder Besitzwort, „ich“, Vor- und Nachname (Vorname der Wissensbasis)."""
    aus = []
    for rx in (_PS_ANREDE_RE, _PS_ROLLE_NAME_RE, _PS_ROLLE_BESITZ_RE, _PS_ICH_RE):
        for m in rx.finditer(text, a, b):
            if rx is _PS_ANREDE_RE and _GRUSS_DAVOR_RE.search(text[max(0, m.start() - 16):m.start()]):
                continue
            aus.append((m.start(), m.end()))
    for m in _PS_ZWEI_WOERTER_RE.finditer(text, a, b):
        try:
            vorname = wissen.ist_vorname(m.group(1)) and not wissen.ist_vorname_mehrdeutig(m.group(1))
        except Exception:  # Wissensbasis nicht lesbar: kein Vorname
            vorname = False
        if vorname and not _ist_gesundheitswort(m.group(2)):
            aus.append((m.start(), m.end(2)))
    return sorted(aus)


def _person_locker(text: str, a: int, b: int) -> bool:
    """Wie _personen_in, dazu Vor- und Nachname mit mehrdeutigem Vornamen („Max Quandel“, „Rosa Lindl“) – für die
    Entscheidung „allgemein“ (Tarif, Bedingungen): ein Name bedeutet dort im Zweifel Personenbezug (g_13
    „Leistungsübersicht Juni“ ⏎ „Depression bei Max Quandel“ blieb sonst nur angeboten)."""
    if _personen_in(text, a, b):
        return True
    for m in _PS_ZWEI_WOERTER_RE.finditer(text, a, b):
        try:
            name = wissen.ist_vorname(m.group(1)) and not wissen.ist_allerweltswort(m.group(2))
        except Exception:  # Wissensbasis nicht lesbar: im Zweifel eine Person
            return True
        if name and not _ist_gesundheitswort(m.group(2)):
            return True
    return False


def _personensatz(text: str, s: int, e: int, sa: int, sb: int) -> str | None:
    """Schreibt der Satz text[sa:sb] den Begriff text[s:e] einer Person zu? "stark": Person, dann ein Zustandsverb
    höchstens vier Wörter vor dem Begriff („Frau Lorch hat Krebs“, „Herr Mayr nimmt Marcumar“, „Bei Herrn Huber wurde
    C34.1 festgestellt“, „…, dass Herr Meier Diabetiker ist“) oder ein Besitzwort direkt davor („Ihre
    Wurzelbehandlung“); "schwach": Person und Zustandsverb weiter weg oder Notizform („Frau Lorch: Kaiserschnitt
    2024“, „Herr Quandel – F10.2 laut Arztbrief“); None ohne Personenbezug oder in einer Bedingung („wenn Sie …“)."""
    if _BESITZ_DAVOR_RE.search(text[max(sa, s - 40):s]):
        return "stark"
    za, _ = _zeilen_grenzen(text, s)
    if _antwort_ja_davor(text, za, s) or _frage_antwort(text, s, e, sa, sb) == "ja":
        return "stark"                           # Antwort „ja“ auf eine Gesundheitsfrage: Angabe über die Person
    personen = [p for p in _personen_in(text, sa, s) if p[1] <= s]
    if not personen:
        return None
    p_anfang, p_ende = personen[-1]
    if _BEDINGUNG_RE.search(text[sa:s]):
        return None
    zwischen = text[p_ende:s]
    verben = list(_ZUSTAND_VERB_RE.finditer(zwischen))
    if verben:
        rest = zwischen[verben[-1].end():]
        if len(rest.split()) <= 4 and not _TARIF_RE.search(rest):
            return "stark"
        return "schwach"
    if _VERB_DANACH_RE.match(text, e) and e <= sb:
        return "stark"
    if "\n" not in zwischen and _NOTIZ_TRENNER_RE.match(zwischen):
        return "schwach"
    return None


# ----------------------------------------------------------------------
# Allgemeiner Zusammenhang (Gegenprüfung GU-05, GU-07, GU-08, GU-09): Tarif- und Leistungsbeschreibung, Fragetext mit
# Antwort „nein“, Briefkopf einer Praxis, Fachgebiet eines Behandlers
# ----------------------------------------------------------------------
# Tarifwörter: Nomen (Tarif, Leistung, Wartezeit …) und Verben des Versicherungsschutzes (erstattet, übernimmt …)
_TARIF_NOMEN_RE = re.compile(
    r"(?i)(?<![\wäöüß])(?:tarif\w*|leistung(?:en)?|leistungs\w+|versicherungsschutz|wartezeit(?:en)?|"
    r"selbstbehalt\w*|selbstbeteiligung|höchstbetrag|höchstsatz|erstattungssatz|zahnstaffel|beitragsbefreiung|"
    r"versicherungsfall|leistungsfall|\w*tagegeld\w*)(?![\wäöüß])")
_TARIF_VERB_RE = re.compile(
    r"(?i)(?<![\wäöüß])(?:(?:mit|nicht[ \t]+)?versichert|erstatte[nt]?|erstattungsfähig\w*|übernimmt|übernehmen|"
    r"zahlt|zahlen|leistet|leisten|eingeschlossen|ausgeschlossen|anspruch)(?![\wäöüß])")
# Satz oder Grenze einer Leistung („zu 80 %“, „bis 1.000 EUR“, „je Kalenderjahr“, „50 Sitzungen je Jahr“, „ab
# Pflegegrad 2“, „ab dem 43. Tag“) und Aussagen über den Schutz („versichert“, „ausgeschlossen“)
_TARIF_GRENZE_RE = re.compile(
    r"(?i)\d+(?:[.,]\d+)?[ \t]*(?:%|prozent)|(?<![\wäöüß])bis[ \t]+(?:zu[ \t]+)?\d|(?<![\wäöüß])(?:je|pro|im)[ \t]+"
    r"(?:kalender)?jahr|sitzungen[ \t]+(?:je|pro)|(?<![\wäöüß])ab[ \t]+(?:pflegegrad|dem[ \t]+\d)|"
    r"(?<![\wäöüß])(?:(?:mit|nicht[ \t]+)?versichert|eingeschlossen|ausgeschlossen)(?![\wäöüß])")
_TARIF_RE = re.compile(_TARIF_NOMEN_RE.pattern + "|" + _TARIF_VERB_RE.pattern[4:])
# Leistungsgrenze je Zeitraum – auch ohne Tarifwort eine Leistungsbeschreibung („Zahnreinigung bis 120 EUR je
# Kalenderjahr“, „Psychotherapie 50 Sitzungen je Jahr“)
_TARIF_ZEITRAUM_RE = re.compile(r"(?i)(?<![\wäöüß])(?:je|pro)[ \t]+(?:kalender)?jahr|(?<![\wäöüß])im[ \t]+kalenderjahr|"
                                r"sitzungen[ \t]+(?:je|pro)")
# Ereignis statt Beschreibung: Datum, Betrag mit Cent, Vergangenheit („wurde … erstattet“), Rechnung mit Angabe
_EREIGNIS_RE = re.compile(
    r"(?<!\d)\d{1,2}\.\d{1,2}\.(?:\d{2,4})?(?!\d)|\d+,\d{2}[ \t]*(?:EUR|Euro|€)|(?<![\wäöüß])(?:wurde|wurden|hatte|"
    r"hatten|erhielt|erhielten|bekam|bekamen|war|waren|seit|seitdem)(?![\wäöüß])|Rechnung[ \t]+(?:vom|Nr|über)|"
    r"(?<![\d.,])(?:19|20)\d{2}(?![\d.,])")
# Dokumente über eine Person und ihre Behandlung: dort ist auch ein Tarifsatz kein allgemeiner („Hinweis:
# Physiotherapie wird nach Ihrem Tarif zu 80 % erstattet“ in einer Leistungsabrechnung)
_PERSOENLICHES_GESUNDHEITSDOKUMENT_RE = re.compile(
    r"(?im)^[ \t]*(?:ärztliche[rs]?[ \t]+)?(?:leistungsabrechnung|abrechnung|arztbrief|arztbericht|befundbericht|"
    r"entlassungsbericht|entlassungsbrief|behandlungsbericht|operationsbericht|heil-[ \t]*und[ \t]+kostenplan|"
    r"kostenplan|bescheinigung|arbeitsunfähigkeitsbescheinigung|au-bescheinigung|attest|krankmeldung|rezept|"
    r"laborbefund|liquidation|rechnung)(?![\wäöüß])|(?i:rechnung[ \t]+vom|rechnungsdatum|rechnungsnummer)")
# Bedingungen, Produktinformationsblätter, Leistungsbeschreibungen (Titel oder Gliederung): ein Fachbegriff ohne
# Person und ohne Ereignis ist dort eine Beschreibung des Versicherungsschutzes (GU-06: „Schwangerschaft“,
# „Psychotherapie“, „Entbindung“ in einem PIB; „Bandscheibenvorfall“, „Depression“ in AVB zur Berufsunfähigkeit)
_BEDINGUNGEN_RE = re.compile(
    r"(?im)^[ \t]*(?:allgemeine[ \t]+[\wäöüß\- ]{0,40}bedingungen|[\wäöüß\-]*bedingungen(?:[ \t]|$)|avb(?![\wäöüß])|"
    r"produktinformationsblatt|versicherungsinformationsblatt|informationsblatt[ \t]+zu|"
    r"(?:leistungs|tarif)(?:übersicht|beschreibung)|was[ \t]+ist[ \t]+(?:nicht[ \t]+)?versichert|"
    r"§[ \t]*\d+[a-z]?[ \t]+[A-ZÄÖÜ]|ziffer[ \t]+\d+(?:\.\d+)*[ \t:])")
_KAESTCHEN_RE = re.compile(r"[☐☒☑□■✓✔⊠]|\[[ xX]?\]|\([ xX]\)")
_KAESTCHEN_AN = set("☒☑■✓✔⊠")
_ANTWORT_TEXT_RE = re.compile(r"(?i)^[ \t:–\-]*(?:antwort[ \t]*:?[ \t]*)?(ja|nein)(?![\wäöüß])")
# die Antwort allein in ihrer Zeile bzw. Zelle („nein“, „Antwort: nein“, „Nein.“) – nichts weiter, keine Erläuterung
_ANTWORT_ALLEIN_RE = re.compile(r"(?i)[ \t:–\-]*(?:antwort[ \t]*:?[ \t]*)?(ja|nein)[ \t]*[.!]?[ \t]*")
# Teile einer Antwort: Kästchen (1), Beschriftung ja/nein (2), Trenner und Satzzeichen (3), anderer Text (4)
_ANTWORT_TEIL_RE = re.compile(r"(?i)([☐☒☑□■✓✔⊠]|\[[ xX]?\]|\([ xX]\))|(?<![\wäöüß])(ja|nein)(?![\wäöüß])|"
                              r"([\s/|,;:.!–\-]+)|([^\s/|,;:.!–\-☐☒☑□■✓✔⊠\[\]()]+|[\[\]()])")
# Erläuterung zu einer Frage in der Folgezeile („Erläuterung: …“, „Angaben zu Frage 4: …“, „Wenn ja: …“) und Verweise
# auf eine Fragenummer („zu Frage 4“, „Frage 4:“) – dann ist ein „nein“ nicht eindeutig (Gegenprobe GU-08)
_ERLAEUTERUNG_RE = re.compile(r"(?i)^[ \t•·\-–*]*(?:angaben|erläuterung(?:en)?|einzelheiten|details?|begründung|"
                              r"bemerkung(?:en)?|anmerkung(?:en)?|(?:wenn|falls)[ \t]+(?:ja|nein))(?![\wäöüß])")
_FRAGENUMMER_VERWEIS_RE = re.compile(r"(?i)(?<![\wäöüß])(?:(?:zu|bei|betr\.|betreffend)[ \t]+(?:(?:der[ \t]+)?"
                                     r"frage[ \t]+(?:nr\.?[ \t]*)?)?|frage[ \t]+(?:nr\.?[ \t]*)?)(\d{1,2})(?![\d.,])")
_FRAGENUMMER_RE = re.compile(r"(?m)^[ \t]*(\d{1,2})[.)][ \t]")
_PRAXIS_RE = re.compile(r"(?<![\wäöüß])(?:Gemeinschaftspraxis|Praxis|Zahnarztpraxis|Facharztpraxis|Klinik(?:um)?|"
                        r"Zentrum|MVZ|Fach(?:arzt|ärztin|ärzte)|Ärztin|Arzt|Abteilung|Institut|Ambulanz|"
                        r"Therapiezentrum|"
                        r"Physiotherapiepraxis)(?![a-zäöüß])")
_PERSONENZEILE_RE = re.compile(r"(?im)^[ \t]*(?:Patient(?:in)?|(?:Vor|Nach|Familien|Geburts)?name|Geburtsdatum|"
                               r"Versicherte[rn]?(?:[ \t]+Person)?|"
                               r"Antragsteller(?:in)?|zu[ \t]+versichernde[ \t]+Person|Herrn?|Frau)(?![\wäöüß])|"
                               r"(?i:sehr[ \t]+geehrte)")
# Ein Briefkopf steht oben: höchstens in den ersten Zeilen des Texts (ohne Personenzeile sonst das ganze Dokument –
# „Raucher/in“ unter „Behandelnder Arzt: …“ im Antrag war kein Briefkopf); eine Formularzeile „Feld: Wert“ ist keiner
_KOPF_ZEILEN = 12
_FELDZEILE_RE = re.compile(r"[ \t]*[^:\n]{1,40}:[ \t]")
_KEIN_BRIEFKOPF_RE = re.compile(r"(?i)(?<![\wäöüß])(?:wegen|seit|aufgrund|infolge|leidet|litt|behandelt|"
                                r"erkrankt|diagnos\w*|befund\w*|patient(?:in)?)(?![\wäöüß])")
# Trenner einer Leistungsaufzählung im Briefkopf („Orthopädie · Osteopathie · Akupunktur“, „Facharzt für
# Allgemeinmedizin – Chirotherapie – Sportmedizin“; auch „•“ und „ - “ mit Leerzeichen auf beiden Seiten – nicht
# „Physiotherapie- und Ergotherapiepraxis“); im Scan liest die OCR den Mittelpunkt auch als „ : “
_AUFZAEHLUNG_DAVOR_RE = re.compile(r"(?:[·•–—]|(?<=[ \t])-(?=[ \t]))[ \t]*$")
_AUFZAEHLUNG_DAHINTER_RE = re.compile(r"[ \t]*(?:[·•–—]|(?<=[ \t])-(?=[ \t]))")
_AUFZAEHLUNG_DAVOR_SCAN_RE = re.compile(r"(?:[·•–—]|(?<=[ \t])[-:](?=[ \t]))[ \t]*$")
_AUFZAEHLUNG_DAHINTER_SCAN_RE = re.compile(r"[ \t]*(?:[·•–—]|(?<=[ \t])[-:](?=[ \t]))")


def _antwort_teile(rest: str) -> list:
    """Teile einer Antwort: ("kaestchen", angekreuzt?), ("marke", "ja"/"nein"), ("text", Wort); Trenner fallen weg,
    ebenso das Wort „Antwort“."""
    teile = []
    for m in _ANTWORT_TEIL_RE.finditer(rest):
        if m.group(1):
            k = m.group(1)
            teile.append(("kaestchen", k in _KAESTCHEN_AN or "x" in k.lower()))
        elif m.group(2):
            teile.append(("marke", m.group(2).lower()))
        elif m.group(4) and m.group(4).casefold() != "antwort":
            teile.append(("text", m.group(4)))
    return teile


def _antwort_paare(teile: list) -> list | None:
    """Kästchen mit ihrer Beschriftung, wenn die Reihenfolge eindeutig ist: Kästchen vor der Beschriftung („☐ ja
    ☒ nein“, „[X] Nein“) oder dahinter („ja ☐ nein ☒“) – je Paar (angekreuzt?, "ja"/"nein"); sonst None."""
    if not teile or len(teile) % 2 or any(art == "text" for art, _ in teile):
        return None
    for kaestchen_zuerst in (True, False):
        k, m = (teile[0::2], teile[1::2]) if kaestchen_zuerst else (teile[1::2], teile[0::2])
        if all(a == "kaestchen" for a, _ in k) and all(a == "marke" for a, _ in m):
            return [(an, marke) for (_, an), (_, marke) in zip(k, m)]
    return None


def _ja_angekreuzt(teile: list) -> bool:
    """Steht ein angekreuztes Kästchen direkt neben der Beschriftung „ja“ (davor oder dahinter)? Für unklare
    Antworten: im Zweifel ist die Frage mit „ja“ beantwortet (die Begriffe bleiben geschwärzt)."""
    for i, (art, wert) in enumerate(teile):
        if art == "marke" and wert == "ja":
            nachbarn = teile[max(0, i - 1):i] + teile[i + 1:i + 2]
            if any(a == "kaestchen" and an for a, an in nachbarn):
                return True
    return False


def _antwort(rest: str, scan: bool = False) -> str | None:
    """Antwort auf eine Gesundheitsfrage in `rest` (dieselbe Zeile hinter dem Fragezeichen bzw. die Zellen hinter der
    Angabe einer Tabellenzeile; Gegenprobe GU-08):
    "nein" – nur eindeutig und ohne Erläuterung: „nein“ bzw. „Antwort: nein“ allein, oder Kästchen mit Beschriftung in
             eindeutiger Reihenfolge („☐ ja ☒ nein“, „[X] Nein“, „ja ☐ nein ☒“), genau das Nein-Kästchen angekreuzt,
             kein weiterer Text – Kästchen nur in der Textebene, nie im Scan (keine sichere Lesung);
    "ja"   – jede Antwort „ja“, auch mit Erläuterung („ja – Pantoprazol 20 mg“), ein angekreuztes Ja-Kästchen, im
             Zweifel ein angekreuztes Kästchen neben „ja“, unbeschriftet das erste von zwei Kästchen;
    "leer" – nichts oder nur leere Kästchen („☐ ja ☐ nein“): ein Vordruck (im Scan nie);
    None   – sonst (unbeschriftete Kästchen, „nein“ mit Erläuterung, widersprüchlich).
    Im Scan (scan=True) gilt jedes Kästchen und die Beschriftung „ja“ als „ja“ (keine sichere Lesung – die Begriffe
    bleiben geschwärzt), nur der Text „nein“ allein als „nein“."""
    if not rest.strip():
        return None if scan else "leer"
    m = _ANTWORT_ALLEIN_RE.fullmatch(rest)
    if m:
        return m.group(1).lower()
    teile = _antwort_teile(rest)
    m = _ANTWORT_TEXT_RE.match(rest)
    text_ja = m is not None and m.group(1).lower() == "ja"
    if scan:
        # Kästchen im Scan sind nicht sicher gelesen: ein Kästchen oder die Beschriftung „ja“ gilt als „ja“
        return "ja" if text_ja or any(art == "kaestchen" or wert == "ja" for art, wert in teile) else None
    paare = _antwort_paare(teile)
    if paare is not None:
        angekreuzt = {marke for an, marke in paare if an}
        if "ja" in angekreuzt:
            return "ja"
        if angekreuzt == {"nein"}:
            return "nein"
        return "leer" if not angekreuzt else None
    if text_ja or _ja_angekreuzt(teile):
        return "ja"                                    # „ja, seit 2019 …“, „ja – Pantoprazol 20 mg“, „☒ ja (…)“
    kaestchen = [an for art, an in teile if art == "kaestchen"]
    if not kaestchen or any(art != "kaestchen" for art, _ in teile):
        return None                                    # weiterer Text (Erläuterung) oder unklare Beschriftung
    if not any(kaestchen):
        return "leer"
    return "ja" if kaestchen[0] else None               # unbeschriftet: nur das erste Kästchen ist sicher „ja“


def _antwort_zellen(text: str, pos: int, ende: int) -> tuple:
    """(Antwort, weiterer Text dahinter?) in text[pos:ende]: die erste Zelle (Spaltentrenner Tabulator) und die
    folgenden Zellen, solange sie nur aus Kästchen und ja/nein bestehen („☐ ja ⇥⇥ ☒ nein“)."""
    zellen = [z for z in text[pos:ende].split("\t") if z.strip()]
    if not zellen:
        return "", False
    antwort, i = [zellen[0]], 1
    while i < len(zellen) and all(art != "text" for art, _ in _antwort_teile(zellen[i])):
        antwort.append(zellen[i])
        i += 1
    return " ".join(antwort), i < len(zellen)


def _erlaeuterung_folgt(text: str, fa: int, zb: int, dokument) -> bool:
    """Folgt der Frage (Anfang ihres Satzes fa, Ende ihrer Antwortzeile zb) eine Erläuterung: eine Folgezeile
    „Erläuterung: …“, „Angaben …“, „Wenn ja: …“ oder ein Verweis auf ihre Nummer („Angaben zu Frage 4“)?"""
    if zb < len(text):
        na, nb = _zeilen_grenzen(text, zb + 1)
        if _ERLAEUTERUNG_RE.match(text[na:nb]):
            return True
    nummern = list(_FRAGENUMMER_RE.finditer(text, _zeilen_grenzen(text, fa)[0], zb))
    if not nummern:
        return False
    return dokument.fragenummer_verweise().get(int(nummern[-1].group(1)), -1) > zb


def _fragenummer_verweise(text: str) -> dict:
    """{Fragenummer: Position des letzten Verweises} („zu Frage 4“, „Frage 4:“, „zu 4“)."""
    aus: dict = {}
    for m in _FRAGENUMMER_VERWEIS_RE.finditer(text):
        aus[int(m.group(1))] = m.start()
    return aus


def _frage_antwort(text: str, s: int, e: int, sa: int, sb: int, dokument=None) -> str | None:
    """Steht der Begriff im Fragetext einer Gesundheitsfrage („Leiden Sie an Diabetes?  nein“, Tabellenzeile
    „Herzinfarkt oder Schlaganfall ⇥⇥ ☐ ja ⇥⇥ ☒ nein“), und wie lautet die Antwort in DERSELBEN Zeile bzw. Zelle
    (_antwort)? "nein": keine Angabe über die Person (GU-08) – nur eindeutig und ohne Erläuterung, auch keine
    Erläuterung in der Folgezeile und kein Verweis auf die Nummer der Frage (dafür braucht es `dokument`); "ja": eine
    Angabe über sie (die Frage verrät die Diagnose) – auch als Antwort in der Folgezeile; "leer": keine Antwort (ein
    Vordruck); None: keine Frage oder keine eindeutige Antwort (der Begriff bleibt, was er ist – im Zweifel
    geschwärzt). Im Scan (OCR-Text) zählen Kästchen nicht. Ohne `dokument` nie "nein" (die Aufrufer ohne Dokument
    – _personensatz – fragen nur nach "ja")."""
    if text[sb - 1:sb] == "?":
        _, zb = _zeilen_grenzen(text, sb - 1)
        bereich, weiter = _antwort_zellen(text, sb, zb)
        scan = dokument is not None and dokument.im_scan(sb, zb)
        antwort = _antwort(bereich, scan)
        if antwort == "leer" and not bereich.strip() and zb < len(text):
            # nichts hinter dem Fragezeichen: eine Antwort „ja“ in der Folgezeile zählt, ein „nein“ dort ist dieser
            # Frage nicht eindeutig zugeordnet
            na, nb = _zeilen_grenzen(text, zb + 1)
            folge = _antwort(text[na:nb], scan or (dokument is not None and dokument.im_scan(na, nb)))
            if folge == "ja":
                return "ja"
            if folge != "leer" and (folge is not None or _KAESTCHEN_RE.search(text[na:nb])):
                return None
        frage_anfang = sa
    else:
        a, zb = _zeilen_grenzen(text, s)
        tab = text.find("\t", e, zb)
        if tab < 0:
            return None
        bereich, weiter = _antwort_zellen(text, tab, zb)
        antwort = _antwort(bereich, dokument is not None and dokument.im_scan(tab, zb))
        frage_anfang = a
    if antwort == "nein" and (dokument is None or weiter or _erlaeuterung_folgt(text, frage_anfang, zb, dokument)):
        return None
    return antwort


_FENSTER_DAVOR = 200                  # Zeichen vor einem Begriff, in denen die Regeln „am Ende davor“ suchen
_NICHT_LEER_RE = re.compile(r"\S")


def _fenster_davor(text: str, a: int, s: int) -> int:
    """Anfang eines Suchfensters in der Zeile vor s (höchstens _FENSTER_DAVOR Zeichen, nie mitten in einem Wort): die
    Regeln, die nur am Ende von text[a:s] passen (ein Wort mit Endung, ein Trenner mit Leerraum), finden dort dasselbe
    wie in der ganzen Zeile – linear statt quadratisch bei sehr langen Zeilen (Torverletzung V-T5-01, GT-05)."""
    f = max(a, s - _FENSTER_DAVOR)
    while f > a and not text[f - 1].isspace():
        f -= 1
    return f


def _aufzaehlungsglied(text: str, s: int, e: int, a: int, b: int, scan: bool = False) -> bool:
    """Ist text[s:e] (ggf. mit einem Adjektiv davor: „Manuelle Therapie“) ein reines Glied einer Aufzählung mit „·“
    oder „–“ in der Zeile text[a:b] – davor und dahinter nur ein Trenner oder der Zeilenrand, mindestens ein Trenner?
    scan: OCR-Text (der Mittelpunkt auch als „ : “ gelesen)."""
    links = _DIAGNOSE_LINKS_RE.search(text, _fenster_davor(text, a, s), s)
    if links and links.group(0).strip().casefold() not in _KEIN_DIAGNOSE_ADJEKTIV:
        s = links.start()
    davor = (_AUFZAEHLUNG_DAVOR_SCAN_RE if scan else _AUFZAEHLUNG_DAVOR_RE).search(text, _fenster_davor(text, a, s), s)
    dahinter = (_AUFZAEHLUNG_DAHINTER_SCAN_RE if scan else _AUFZAEHLUNG_DAHINTER_RE).match(text, e, b)
    if not (davor or dahinter):
        return False
    return (davor is not None or _NICHT_LEER_RE.search(text, a, s) is None) \
        and (dahinter is not None or _NICHT_LEER_RE.search(text, e, b) is None)


def _im_briefkopf(text: str, s: int, e: int, kopf_ende: int, dokument=None) -> bool:
    """Reine Leistungsaufzählung im Briefkopf einer Praxis oder Klinik („Praxis Dr. med. … · Orthopädie · Osteopathie
    · Akupunktur“, „Gemeinschaftspraxis …“ ⏎ „Sportmedizin · Chirotherapie · Akupunktur“): vor der ersten
    Personenzeile (Patient:, Name:, Anrede), in einer Zeile mit oder unter einem Praxiswort, ohne Ereignis oder
    Behandlung („wegen“, „seit“, „behandelt“), und der Begriff ist ein Glied der Aufzählung mit „·“ oder „–“
    (Gegenprobe GU-09). Nicht: ein Praxisname, der die Behandlungsart verrät („Gemeinschaftspraxis für Psychotherapie
    und Psychiatrie“), und eine Behandlerzeile („Therapeutin: Lena Feuchtl, Ergotherapie“ – in einem Bericht über
    einen Patienten seine Behandlung, Nr. 2). kopf_ende: Anfang der ersten Personenzeile im Text, höchstens Ende der
    ersten _KOPF_ZEILEN Zeilen; eine Formularzeile („Behandelnder Arzt: Dr. …“) ist kein Briefkopf."""
    a, b = _zeilen_grenzen(text, s)
    if a > kopf_ende:
        return False                             # hinter der ersten Personenzeile: kein Briefkopf mehr
    if not _briefkopf_zeile(text, a, b, dokument):
        return False
    return _aufzaehlungsglied(text, s, e, a, b, dokument is not None and dokument.im_scan(a, b))


def _briefkopf_zeile(text: str, a: int, b: int, dokument=None) -> bool:
    """Kann die Zeile text[a:b] eine Leistungsaufzählung im Briefkopf tragen: kein Zustandsverb, kein Ereignis oder
    keine Behandlung, keine Formularzeile, ein Praxiswort in ihr oder in der Zeile davor (ohne Formularzeile)? Einmal je
    Zeile (Zwischenspeicher am Dokument): für jeden Begriff die ganze Zeile zu durchsuchen war bei sehr langen Zeilen
    quadratisch (Torverletzung V-T5-01, GT-05: eine Tarifzeile ohne Umbruch)."""
    zwischen = getattr(dokument, "briefkopf_zeilen", None)
    if zwischen is not None and a in zwischen:
        return zwischen[a]
    zeile = text[a:b]
    vorige = text[_zeilen_grenzen(text, a - 1)[0]:a] if a else ""
    ja = not (_ZUSTAND_VERB_RE.search(zeile) or _KEIN_BRIEFKOPF_RE.search(zeile) or _FELDZEILE_RE.match(zeile)) \
        and bool(_PRAXIS_RE.search(zeile) or (_PRAXIS_RE.search(vorige) and not _FELDZEILE_RE.match(vorige)))
    if zwischen is not None:
        zwischen[a] = ja
    return ja


def _tarifsatz(text: str, s: int, e: int, sa: int, sb: int) -> bool:
    """Tarif- oder Leistungsbeschreibung: der Satz nennt Tarif, Leistung, Erstattung, Wartezeit … – ohne Ereignis
    (Datum, Betrag mit Cent, Vergangenheit, Rechnung) und ohne Person („Ihr Tarif erstattet Zahnersatz zu 80 %“,
    „Psychotherapie bis 50 Sitzungen je Kalenderjahr“)."""
    satz = text[sa:sb]
    nomen = _TARIF_NOMEN_RE.search(satz)
    tarif = (nomen or _TARIF_VERB_RE.search(satz)) and (nomen or _TARIF_GRENZE_RE.search(satz))
    if not (tarif or _TARIF_ZEITRAUM_RE.search(satz)):
        return False
    if _EREIGNIS_RE.search(satz):
        return False
    return not _person_locker(text, sa, sb)


def _bedingungssatz(text: str, sa: int, sb: int) -> bool:
    """Satz eines Bedingungstexts ohne Person und ohne Ereignis („Ist die versicherte Person sechs Monate
    ununterbrochen arbeitsunfähig krankgeschrieben …“, „- Arbeitsunfähigkeit während Mutterschutz und
    Schwangerschaft.“)."""
    return not _EREIGNIS_RE.search(text[sa:sb]) and not _person_locker(text, sa, sb)


def _allgemein(text: str, s: int, e: int, sa: int, sb: int, dokument) -> bool:
    """Allgemeiner Zusammenhang, in dem ein Fachbegriff keine Angabe über eine Person ist (GU-05, GU-06, GU-08,
    GU-09). dokument: _dokument_kontext."""
    if _frage_antwort(text, s, e, sa, sb, dokument) == "nein":
        return True
    if _im_briefkopf(text, s, e, dokument.kopf_ende, dokument):
        return True
    if dokument.persoenlich:
        return False
    return _tarifsatz(text, s, e, sa, sb) or (dokument.bedingungen and _bedingungssatz(text, sa, sb))


class _Dokumentkontext:
    """Einmal je Text (_dokument_kontext): Etikett-Bereiche; persönliches Gesundheitsdokument (Gesundheits-Etikett,
    Arztbericht, Leistungsabrechnung … als Titel); Anfang der ersten Personenzeile, höchstens Ende der ersten
    _KOPF_ZEILEN Zeilen (Ende des Briefkopfs); Bedingungen/Produktinformation; OCR-Bereiche (Scan); die geprüften
    ICD-Codes (Nachtrag GU-07) mit den Zeilen, in denen ein sicherer Code in Klammern steht."""

    def __init__(self, text: str, bereiche, persoenlich: bool, kopf_ende: int, bedingungen: bool,
                 personenzeile: bool, ocr=()):
        self.text = text
        self.bereiche = bereiche
        self.persoenlich = persoenlich
        self.kopf_ende = kopf_ende
        self.bedingungen = bedingungen
        self.personenzeile = personenzeile
        self.ocr = sorted(ocr or ())
        self._ocr_anfaenge = [x for x, _ in self.ocr]
        self._ohne_person = None
        self._verweise = None
        self.codes: list = []               # (start, ende, art) aller ICD-Codes (_icd_codes)
        self.codes_klammer: list = []       # (start, ende, art, Position der Klammer) der Codes in Klammern
        self.klammern: list = []            # (Position der Klammer, art) der Codes in Klammern, sortiert
        self.sichere_zeilen: set = set()    # Zeilenanfänge mit einem sicheren Code in Klammern
        self.briefkopf_zeilen: dict = {}    # Zeilenanfang -> kann Briefkopf-Aufzählung tragen (_briefkopf_zeile)

    def ohne_person(self) -> bool:
        """Weder eine Personenzeile (Patient:, Name:, Anrede …) noch ein Name im ganzen Text (_person_locker)."""
        if self._ohne_person is None:
            self._ohne_person = not self.personenzeile and not _person_locker(self.text, 0, len(self.text))
        return self._ohne_person

    def im_scan(self, a: int, b: int) -> bool:
        """Berührt text[a:b] einen OCR-Bereich (Scan oder Bild)?"""
        if not self.ocr:
            return False
        i = bisect.bisect_right(self._ocr_anfaenge, max(a, b - 1)) - 1
        while i >= 0 and self.ocr[i][1] > a:
            if self.ocr[i][0] < b:
                return True
            i -= 1
        return False

    def fragenummer_verweise(self) -> dict:
        if self._verweise is None:
            self._verweise = _fragenummer_verweise(self.text)
        return self._verweise

    def sicherer_code_folgt(self, a: int, b: int):
        """Erste Klammer eines SICHEREN Codes in text[a:b] (Position der Klammer) oder None."""
        i = bisect.bisect_left(self.klammern, (a, ""))
        while i < len(self.klammern) and self.klammern[i][0] < b:
            if self.klammern[i][1] == "sicher":
                return self.klammern[i][0]
            i += 1
        return None


def _dokument_kontext(text: str, etikett_bereiche, ocr=()) -> _Dokumentkontext:
    """Einmal je Text: siehe _Dokumentkontext. ocr: OCR-Bereiche [(start, ende)] des Texts (ocr_lesart.ocr_bereiche)."""
    persoenlich = bool(etikett_bereiche) or bool(_PERSOENLICHES_GESUNDHEITSDOKUMENT_RE.search(text))
    m = _PERSONENZEILE_RE.search(text)
    # Bedingungen und Produktinformationen: ohne jede Personenzeile und ohne Namen im Text
    bedingungen = m is None and bool(_BEDINGUNGEN_RE.search(text)) and not _person_locker(text, 0, len(text))
    kopf_ende = m.start() if m else len(text)
    pos = -1
    for _ in range(_KOPF_ZEILEN):
        pos = text.find("\n", pos + 1)
        if pos < 0:
            break
    if pos >= 0:
        kopf_ende = min(kopf_ende, pos)
    dok = _Dokumentkontext(text, etikett_bereiche, persoenlich, kopf_ende, bedingungen, m is not None, ocr)
    dok.codes = _icd_codes(text, etikett_bereiche, dok)
    for start, _ende, art, klammer in dok.codes_klammer:
        dok.klammern.append((klammer, art))
        if art == "sicher":
            dok.sichere_zeilen.add(_zeilen_grenzen(text, klammer)[0])
    dok.klammern.sort()
    return dok


def _gesundheitskontext_art(text: str, s: int, e: int, etikett_bereiche, dokument=None) -> str | None:
    """Gesundheitskontext einer Stelle:
    "sicher" – hinter einem Gesundheits-Etikett, ein sicherer ICD-Code in Klammern in der Zeile (GU-07: nicht ein
        Tarif-, Modell- oder Raumcode), im Satz einer Person zugeschrieben („Frau Lorch hat Krebs“, „Ihre
        Wurzelbehandlung“, Antwort „ja“) oder ein Wort mit Bezug zu einer erkrankten Person vor oder hinter der Stelle
        („leidet an“, „Patientin“, „diagnostiziert“, Anrede mit Namen);
    "allgemein" – Tarif- und Leistungsbeschreibung, Fragetext mit eindeutiger Antwort „nein“, Leistungsaufzählung im
        Briefkopf (GU-05, GU-08, GU-09);
    "vermutet" – nur allgemeine Wörter wie Therapie, ambulant, Krankenhaus, Reha, Diagnose, arbeitsunfähig (so stehen
        sie auch in Tarifübersichten und Bedingungen); ebenso der Fragetext eines leeren Vordrucks ohne Person (GU-08:
        „Leiden Sie an Migräne? ☐ ja ☐ nein“ – „leiden“ macht ihn nicht sicher);
    "ohne" – kein Gesundheitskontext (bis 4925503/dad88a5 gar nicht erkannt: Schranke); die Analyse meldet solche
        Begriffe nur in einem Dokument mit Personenbezug.
    dokument: _dokument_kontext (ohne: aus dem Text bestimmt) – in einem Dokument über eine Person und ihre Behandlung
    gilt ein Tarifsatz nicht als allgemein."""
    if any(a <= s < b for a, b in etikett_bereiche):
        return "sicher"
    if dokument is None:
        dokument = _dokument_kontext(text, etikett_bereiche)
    if _zeilen_grenzen(text, s)[0] in dokument.sichere_zeilen:
        return "sicher"
    sa, sb = _satz_grenzen(text, s, e)
    bezug = _personensatz(text, s, e, sa, sb)
    if bezug == "stark":
        return "sicher"
    if _allgemein(text, s, e, sa, sb, dokument):
        return "allgemein"
    if bezug == "schwach":
        return "sicher"
    fenster = text[max(0, s - 140):min(len(text), e + 100)]
    if not _GESUNDHEIT_PROSA_RE.search(fenster):
        return "ohne"                            # bis 4925503: Schranke – ohne Kontextwort nichts erkannt
    davor, danach = text[max(0, s - 140):s], text[e:min(len(text), e + 100)]
    if _GESUNDHEIT_PERSON_RE.search(davor) or _GESUNDHEIT_PERSON_RE.search(danach):
        if bezug is None and _frage_antwort(text, s, e, sa, sb, dokument) == "leer" and dokument.ohne_person():
            return "vermutet"                    # leerer Vordruck ohne Person: der Fragetext („Leiden Sie an …“)
        return "sicher"
    return "vermutet"


def _gesundheitskontext(text: str, s: int, e: int, etikett_bereiche) -> bool:
    return _gesundheitskontext_art(text, s, e, etikett_bereiche) not in (None, "ohne")


def _etikett_bereiche(text: str) -> list:
    """Bereiche hinter Gesundheits-Etiketten: Rest der Zeile und – bei Listen – die Folgezeilen bis zur
    nächsten Leerzeile oder dem nächsten Etikett ("Diagnosen:" ⏎ "- Lumboischialgie …")."""
    bereiche = []
    for m in _GESUNDHEIT_ETIKETT_RE.finditer(text):
        ende = text.find("\n", m.end())
        ende = len(text) if ende < 0 else ende
        # Folgezeilen (Aufzählung), höchstens 12
        pos = ende
        for _ in range(12):
            if pos >= len(text):
                break
            n = text.find("\n", pos + 1)
            n = len(text) if n < 0 else n
            zeile = text[pos + 1:n]
            if not zeile.strip() or re.match(r"[ \t]*[\wÄÖÜäöüß /\-]{2,40}:[ \t]*$", zeile) \
                    or re.match(r"[ \t]*[A-ZÄÖÜ][\wäöüß]+(?:[ \t]+[\wäöüß]+){0,3}:", zeile) and \
                    not re.match(r"[ \t]*[•·\-–*]|\d+[.)]", zeile):
                break
            if not re.match(r"[ \t]*(?:[•·\-–*]|\d+[.)])", zeile):
                break
            pos = n
        bereiche.append((m.start(), max(ende, pos)))
    return bereiche


# ----------------------------------------------------------------------
# ICD-10-Codes: Codegestalt im Gesundheitszusammenhang (GP-V02: „Befund Herr Quandel: C50.9“, „Frau Lorch: Z34.0
# laut Mutterpass“; GU-07: „BMW 320d Touring (G21)“, „Störung (E45)“ sind keine Diagnosen)
# ----------------------------------------------------------------------
_GESUNDHEIT_DOKWORT_RE = re.compile(
    r"(?<![\wäöüß/])(?:AU(?![\wäöüß])|AU-[\wäöüß]+|Arbeitsunfähigkeitsbescheinigung|Krankmeldung|Krankschreibung|"
    r"Mutterpass|Impfpass|Rezept|Attest|Arztbrief|Befundbericht|Laborbefund|Entlassungsbrief|ICD(?:-?10)?|"
    r"Diagnoseschlüssel)")
# Ein Code hinter einem Gegenstand oder Ordnungswort ist kein Diagnoseschlüssel („Zimmer B12“, „Artikel F43.1“, „Tarif
# T30“, „DIN EN 1090“, „§ 15“)
_OBJEKT_VOR_CODE_RE = re.compile(
    r"(?i)(?<![\wäöüß])(?:zimmer|raum|station|bett|platz|sitz(?:platz)?|reihe|typ|modell|baureihe|serie|artikel|"
    r"art\.?-?nr\.?|bestell-?nr\.?|nr\.|nummer|tarif\w*|klasse|gruppe|haus|gebäude|etage|ebene|block|kapitel|anlage|"
    r"formular|version|norm|din|en|iso|§|abs\.|ziffer|abschnitt|gleis|linie|flug|feld|spalte|zeile|seite|fach|halle|"
    r"tor|code|fehler(?:code)?|störung|programm|stufe|kategorie|bereich|position|pos\.)[ \t:.\-#]*$")
_CODE_LISTE_RE = re.compile(r"(?:^|[,;:–\-(]|wegen|laut|bei|und)[ \t]*$")


def _gesundheitswoerter_in(text: str, a: int, b: int) -> bool:
    """Steht in text[a:b] ein Begriff der Wissensbasis (Diagnose, Medikament), ein Gesundheitswort oder ein Wort eines
    Gesundheitsdokuments (AU, Mutterpass, Arztbrief …)?"""
    stueck = text[a:b]
    if _GESUNDHEIT_PROSA_RE.search(stueck) or _GESUNDHEIT_DOKWORT_RE.search(stueck):
        return True
    return any(len(v.text) > 4 and not v.text.isupper() for liste in ("diagnosen", "medikamente")
               for v in wissen.index(liste).finde(stueck))


def _marke_davor(text: str, s: int) -> bool:
    """Steht direkt vor dem Code eine Fahrzeugmarke mit Modell („BMW 320d Touring (G21)“, „VW Golf (5G)“)?"""
    davor = text[max(0, s - 40):s]
    return any(v.ende >= len(davor.rstrip(" \t(")) - 30 for v in wissen.index("fahrzeugmarken").finde(davor))


def _diagnose_direkt_davor(text: str, s: int) -> bool:
    """Steht direkt vor der Klammer des Codes an s ein Diagnosebegriff der Wissensbasis oder eine Ableitung davon,
    höchstens um Seite, Verlauf, Typ … erweitert (_DIAGNOSE_RECHTS_RE: „Lumbago (M54)“, „Lumboischialgie links
    (M54.4)“, „Koronare Herzkrankheit, Ein-Gefäß-Erkrankung (I25.11)“)?"""
    a = max(_zeilen_grenzen(text, s)[0], s - 90)
    klammer = text.rfind("(", a, s)
    if klammer < 0:
        return False
    for start, ende, _wort, _abgeleitet in reversed(_kandidaten(text[a:klammer], "diagnosen", "diagnose")):
        rechts = _DIAGNOSE_RECHTS_RE.match(text, a + ende)
        if rechts is not None and rechts.end() > s:
            return True
    return False


def _icd_klammer_sicher(text: str, m, a: int, b: int, sa: int, sb: int, dokument) -> bool:
    """Ist der Code in Klammern (Treffer m von _ICD_RE, Zeile a..b, Satz sa..sb) ein Diagnoseschlüssel (Nachtrag
    GU-07)? Ja in voller Form mit Nachkommastelle („(J06.9)“), mit einem Diagnosebegriff direkt davor, mit einem
    Gesundheitswort eines Krankheitsgeschehens oder Gesundheitsdokuments in der Zeile oder im Fenster („Befund“,
    „arbeitsunfähig“, „Patientin“, „AU“, „Arztbrief“ – nicht die Wörter einer Tarifübersicht) – oder mit einem
    allgemeinen Gesundheitswort bzw. einem Begriff der Wissensbasis in Zeile, Satz oder Fenster, wenn der Code nicht in
    einem allgemeinen Zusammenhang steht (Tarif- oder Leistungsbeschreibung, Bedingungen: „Tarif DentaKomfort (T30):
    Zahnersatz 80 %“ ist kein Diagnoseschlüssel). Sonst nicht (Baureihe, Gerät, Raum, Tarif: angeboten)."""
    s, e = m.start(1), m.end(1)
    if "." in m.group(1) or _diagnose_direkt_davor(text, s):
        return True
    fa, fb = min(a, max(0, s - 140)), max(b, min(len(text), e + 100))
    stueck = text[fa:fb]
    if _GESUNDHEIT_WORT_RE.search(stueck) or _GESUNDHEIT_DOKWORT_RE.search(stueck):
        return True
    if not _gesundheitswoerter_in(text, min(fa, sa), max(fb, sb)):
        return False
    return not _allgemein(text, s, e, sa, sb, dokument)


def _icd_codes(text: str, etikett_bereiche, dokument) -> list:
    """ICD-10-Codes als (start, ende, art): hinter einem ICD-Etikett oder in einem Gesundheits-Etikett "sicher"; in
    Klammern "sicher" nur als Diagnoseschlüssel (_icd_klammer_sicher), sonst "allgemein" (Baureihe, Gerät, Raum, Tarif:
    angeboten statt geschwärzt, GU-07); ohne Klammer und Etikett "sicher", wenn der Satz von Gesundheit handelt
    (Diagnose, Befund, AU, Mutterpass, Arztbrief, ein Begriff der Wissensbasis) oder den Code mit Punkt („F43.1“)
    einer Person zuschreibt – nie hinter einem Gegenstand oder Ordnungswort („Artikel F43.1“, „Zimmer B12“).
    dokument.codes_klammer erhält je Code in Klammern (start, ende, art, Position der Klammer)."""
    aus, klammern = [], []
    for m in _ICD_RE.finditer(text):
        s, e = m.start(1), m.end(1)
        davor = text[max(0, s - 25):s]
        klammer = s - 1 if s > 0 and text[s - 1] == "(" else (s - 2 if text[max(0, s - 2):s] == "( " else -1)
        if _ICD_KONTEXT_RE.search(davor) or any(a <= s < b for a, b in etikett_bereiche):
            aus.append((m.start(), m.end(), "sicher"))
            if klammer >= 0:
                klammern.append((m.start(), m.end(), "sicher", klammer))
            continue
        a, b = _zeilen_grenzen(text, s)
        sa, sb = _satz_grenzen(text, s, e)
        if klammer >= 0:
            art = "sicher" if _icd_klammer_sicher(text, m, a, b, sa, sb, dokument) else "allgemein"
            aus.append((m.start(), m.end(), art))
            klammern.append((m.start(), m.end(), art, klammer))
            continue
        gesund = _gesundheitswoerter_in(text, min(a, sa), max(b, sb))
        if _OBJEKT_VOR_CODE_RE.search(text[max(0, s - 20):s]) or _marke_davor(text, s):
            continue
        punkt = "." in m.group(1)
        if gesund and (punkt or _CODE_LISTE_RE.search(text[max(a, s - 12):s])):
            aus.append((m.start(), m.end(), "sicher"))
        elif punkt and _personensatz(text, s, e, sa, sb) is not None:
            aus.append((m.start(), m.end(), "sicher"))
    dokument.codes_klammer = klammern
    return aus


def _icd_stellen(text: str, etikett_bereiche, dokument=None) -> list:
    """ICD-10-Codes als (start, ende, art) – siehe _icd_codes."""
    if dokument is None:
        dokument = _dokument_kontext(text, etikett_bereiche)
    return list(dokument.codes)


# ----------------------------------------------------------------------
# Wortbildung (GP-V02): abgeleitete Formen und Zusammensetzungen von Begriffen der Wissensbasis – „Diabetiker“,
# „Epileptikerin“, „depressiv“, „zuckerkrank“, „magersüchtig“, „alkoholabhängig“, „querschnittsgelähmt“, „schwanger“,
# „dement“, „Antidepressiva“, „Nussallergie“, „Schwangerschaftswoche“, „Dialysepatient“
# ----------------------------------------------------------------------
_WORT_RE = re.compile(r"[A-Za-zÄÖÜäöüß]{5,}")
# Köpfe von Zusammensetzungen, die aus einem Begriff der Wissensbasis eine Angabe über die Person machen
_MEDIZINISCHE_KOEPFE = ("wochen", "woche", "patientinnen", "patientin", "patienten", "patient", "kranke", "kranken",
                        "kranker", "erkrankungen", "erkrankung", "behandlungen", "behandlung", "therapie", "anfall",
                        "anfalle", "schub", "schube", "episode", "verlauf", "symptome", "symptom", "beschwerden",
                        "diagnose", "test", "befund", "medikamente", "medikament", "medikation", "nachsorge", "rezidiv",
                        "leiden")
# Köpfe der Wissensbasis, die auch etwas anderes bedeuten („Versicherungsschwindel“)
_KOPF_MEHRDEUTIG = frozenset({"schwindel", "remission"})
_ABLEITUNG_KOPF_MIN = 7               # Kopf einer Zusammensetzung aus der Wissensbasis: mindestens 7 Buchstaben
_ABLEITUNG_VORSATZ_MIN = 4            # davor mindestens 4 Buchstaben („Nussallergie“, nicht „Desinfektion“)
_ADJEKTIV_ENDUNGEN = ("", "e", "en", "er", "es", "em")
# Mehrzahl und Beugung eines Begriffs der Wissensbasis (V-T7-01: „Massagen“, „Implantate“, „Physiotherapien“,
# „Tumoren“, „Inlays“, „Abszesse“, „des Implantats“; auch in Zusammensetzungen: „Zahnimplantate“): die Endung ab, der
# Rest ein Begriff (mindestens _BEUGUNG_GRUND_MIN Buchstaben) oder eine Ableitung davon – eine Regel der Wortbildung,
# keine Liste der Mehrzahlformen
_BEUGUNG_ENDUNGEN = ("en", "es", "n", "e", "s")
_BEUGUNG_GRUND_MIN = 5
_ABLEITUNG_CACHE: dict = {}           # Wort (klein) -> Kategorie oder None
_ABLEITUNG_CACHE_MAX = 200000
_ABLEITUNG_NORM_CACHE: dict = {}      # normalisiertes Wort -> Kategorie oder None (_ableitung)
_WISSEN_MENGEN: list = []             # einmal: (Einzelwörter, alle Wörter der Diagnosen, Einzelwörter Medikamente)


def _wissen_mengen() -> tuple:
    """(Einzelwörter der Diagnosen, alle Wörter der Diagnosen, Einzelwörter der Medikamente) – normalisiert."""
    if not _WISSEN_MENGEN:
        einzel, alle = set(), set()
        for eintrag in wissen.liste("diagnosen"):
            teile = wissen.normalisieren(eintrag).replace("-", " ").split()
            if len(teile) == 1:
                einzel.add(teile[0])
            alle.update(teile)
        med = {wissen.normalisieren(x) for x in wissen.liste("medikamente") if " " not in x.strip()}
        _WISSEN_MENGEN.append((frozenset(einzel), frozenset(alle), frozenset(med)))
    return _WISSEN_MENGEN[0]


def _basen(stamm: str) -> tuple:
    """Grundformen der Wissensbasis zu einem Stamm vor „-iker“/„-isch“ („diabet“ -> „diabetes“, „epilept“ ->
    „epilepsie“, „asthmat“ -> „asthma“, „alkohol“ -> „alkoholismus“, „psychot“ -> „psychose“, „spast“ -> „spastik“)."""
    aus = [stamm + "es", stamm + "ie", stamm + "ismus", stamm + "ik"]
    if stamm.endswith("t"):
        aus += [stamm[:-1] + "sie", stamm[:-1] + "se", stamm[:-1]]
    if stamm.endswith("eut"):
        aus.append(stamm[:-3] + "ie")             # „psychotherapeut-isch“ -> „Psychotherapie“
    return tuple(aus)


def _ableitung(wort: str) -> str | None:
    """Kategorie ("diagnose"/"medikament"), wenn `wort` eine Ableitung, Zusammensetzung oder gebeugte Form (Mehrzahl,
    Genitiv: „Massagen“, „Implantate“, „des Implantats“) eines Begriffs der Wissensbasis ist – sonst None. Nur Regeln
    der Wortbildung, keine Liste von Einzelwörtern."""
    w = wissen.normalisieren(wort)
    k = _ABLEITUNG_NORM_CACHE.get(w, False)
    if k is False:
        k = _ableitung_normalisiert(w)
        if len(_ABLEITUNG_NORM_CACHE) < _ABLEITUNG_CACHE_MAX:
            _ABLEITUNG_NORM_CACHE[w] = k
    return k


def _ableitung_normalisiert(w: str, gebeugt: bool = False) -> str | None:
    """_ableitung für ein normalisiertes Wort. gebeugt: `w` ist schon der Rest ohne Beugungsendung (keine zweite)."""
    einzel, alle, med = _wissen_mengen()
    if w in einzel or w in med or len(w) < 5:
        return None                                  # ein Eintrag selbst findet der Index
    art = _ableitung_wortbildung(w, einzel, alle, med)
    if art is not None or gebeugt:
        return art
    # Mehrzahl und Beugung: der Rest ist ein Begriff der Diagnosen oder eine Ableitung davon („Zahnimplantate“)
    for endung in _BEUGUNG_ENDUNGEN:
        if not w.endswith(endung) or len(w) - len(endung) < _BEUGUNG_GRUND_MIN:
            continue
        grund = w[:-len(endung)]
        if grund in einzel and grund not in _KOPF_MEHRDEUTIG:
            return "diagnose"
        if _ableitung_normalisiert(grund, gebeugt=True) == "diagnose":
            return "diagnose"
    return None


def _ableitung_wortbildung(w: str, einzel, alle, med) -> str | None:
    """Ableitungen und Zusammensetzungen (ohne Beugung) eines normalisierten Worts – siehe _ableitung."""
    # Wirkstoffgruppe „Anti…“ zu einer Diagnose („Antidepressiva“, „Antiepileptikum“, „Antidiabetika“)
    if w.startswith("anti"):
        for endung in ("iva", "ivum", "ika", "ikum"):
            if w.endswith(endung):
                stamm = w[4:-len(endung)]
                if stamm and any(b in einzel for b in (stamm + "ion",) + _basen(stamm)):
                    return "medikament"
    # Personen und Eigenschaften: „-iker(in)“, „-isch“, „-iv“, „-ist(in)“
    for endung in ("ikerinnen", "ikerin", "ikern", "ikers", "iker"):
        if w.endswith(endung) and any(b in einzel for b in _basen(w[:-len(endung)])):
            return "diagnose"
    for endung in ("isches", "ischem", "ischen", "ischer", "ische", "isch"):
        if w.endswith(endung) and any(b in einzel for b in _basen(w[:-len(endung)])):
            return "diagnose"
    for endung in ("iven", "iver", "ives", "ive", "iv"):
        if w.endswith(endung) and w[:-len(endung)] + "ion" in einzel:
            return "diagnose"
    for endung in ("istinnen", "istin", "isten", "ist"):
        if w.endswith(endung) and w[:-len(endung)] + "ismus" in einzel:
            return "diagnose"
    # Adjektive aus Zusammensetzungen: „-krank“, „-süchtig“, „-abhängig“, „-gelähmt“, „schwanger“, „dement“
    for endung in _ADJEKTIV_ENDUNGEN:
        grund = w[:-len(endung)] if endung else w
        if endung and not w.endswith(endung):
            continue
        for kopf, ersatz in (("krank", "krankheit"), ("suchtig", "sucht"), ("abhangig", "abhangigkeit"),
                             ("gelahmt", "lahmung")):
            if grund.endswith(kopf):
                stamm = grund[:-len(kopf)]
                if stamm + ersatz in einzel or stamm + ersatz in alle or (kopf == "krank" and stamm in einzel) \
                        or (kopf == "gelahmt" and not stamm and "lahmung" in einzel):
                    return "diagnose"
        if grund + "schaft" in einzel or (grund.endswith("ent") and grund[:-1] + "z" in einzel):
            return "diagnose"
    # Zusammensetzungen: Kopf aus der Wissensbasis („Nussallergie“, „Zahnimplantat“) …
    for i in range(_ABLEITUNG_VORSATZ_MIN, len(w) - _ABLEITUNG_KOPF_MIN + 1):
        kopf = w[i:]
        if kopf in einzel and kopf not in _KOPF_MEHRDEUTIG:
            return "diagnose"
    # … oder Begriff der Wissensbasis vorn, medizinischer Kopf hinten („Schwangerschaftswoche“, „Dialysepatient“)
    for kopf in _MEDIZINISCHE_KOEPFE:
        if w.endswith(kopf) and len(w) > len(kopf) + 4:
            vorn = w[:-len(kopf)]
            for stamm in (vorn, vorn[:-1] if vorn.endswith("s") else None):
                if stamm and len(stamm) >= 5 and stamm in einzel:
                    return "diagnose"
    return None


def _ableitungen(text: str, kategorie: str) -> list:
    """Vorkommen abgeleiteter Formen (siehe _ableitung) der Kategorie als Vorkommen-artige (start, ende, text)."""
    aus = []
    for m in _WORT_RE.finditer(text):
        wort = m.group(0)
        schluessel = wort.lower()
        k = _ABLEITUNG_CACHE.get(schluessel, False)
        if k is False:
            k = _ableitung(wort)
            if len(_ABLEITUNG_CACHE) < _ABLEITUNG_CACHE_MAX:
                _ABLEITUNG_CACHE[schluessel] = k
        if k == kategorie:
            aus.append((m.start(), m.end(), wort))
    return aus


def _ist_gesundheitswort(wort: str) -> bool:
    """Begriff der Wissensbasis oder Ableitung davon (ein Name ist es dann nicht: „Lena Diabetikerin“)."""
    try:
        return wissen.ist_diagnose(wort) is not None or wissen.ist_medikament(wort) is not None \
            or _ableitung(wort) is not None
    except Exception:  # Wissensbasis nicht lesbar
        return False


# ----------------------------------------------------------------------
# Angaben ohne Begriff der Wissensbasis (GP-V02): Messwerte mit medizinischer Einheit („Blutdruck 165/100 mmHg“),
# Laborwerte hinter einem Gesundheits-Etikett („Befund Herr Quandel: HbA1c 8,2 %“), prädikative Adjektive von
# Diagnosen („Herr Pichler ist bipolar.“), Fachgebiete als Ort einer Behandlung („war stationär in der Psychiatrie“) und
# umgangssprachliche Kurzformen („hat Zucker“ – mehrdeutig, auch Familienname: nur gemeldet, P2)
# ----------------------------------------------------------------------
# Einheit der Medizin – nicht bar, hPa, kW, mg/l, µg/l (Reifen, Wetter, Motor, Wasser)
_MESSWERT_RE = re.compile(
    r"(?<![\w.,/])\d{1,4}(?:[.,]\d{1,2})?(?:[ \t]?/[ \t]?\d{2,3})?[ \t]?"
    r"(?:mm[ \t]?Hg|mg/d[lL]|mmol/[lL]|[µu]mol/[lL]|g/d[lL]|m?U/[lL]|IU/[lL]|ng/m[lL]|pg/m[lL])(?![\w/])")
# Kürzel mit Ziffer oder aus Großbuchstaben, Zahl, Einheit oder Prozent („HbA1c 8,2 %“, „CRP 12 mg/l“, „RR 140/90
# mmHg“) – nur im Bereich eines Gesundheits-Etiketts
_LABORWERT_RE = re.compile(
    r"(?<![\wäöüß])(?:[A-Z][A-Za-z]{0,4}\d[A-Za-z\d]{0,4}|[A-Z]{2,5})[ \t]*:?[ \t]*\d{1,4}(?:[.,]\d{1,2})?"
    r"(?:[ \t]?/[ \t]?\d{2,3})?[ \t]?(?:%|mm[ \t]?Hg|[a-zµ][a-zA-Zµ]{0,3}/[a-zA-Z]{1,2})(?![\w/])")
_ADJEKTIV_SUFFIXE = ("isch", "iv", "al", "ar", "ell", "oid", "haft", "ig", "lich", "iert", "il")
_STOERUNG_KOEPFE = ("störung", "krankheit", "erkrankung", "episode", "syndrom", "psychose", "neurose")
_GRADWORT_MAX = 3                     # ein Adjektiv in mehr als drei Diagnosen ist ein Gradwort („chronisch“)
_KURZFORM_MIN = 5                     # kürzere Bestimmungswörter stehen in Redensarten („hat Herz“, „Darm“)
_SATZENDE_DANACH_RE = re.compile(r"[ \t]*(?:[.,;:!?)]|\n|$|(?:und|oder|sowie|seit|wegen)(?![\wäöüß]))")
_ORT_DAVOR_RE = re.compile(r"(?i)(?<![\wäöüß])(?:(?:in|auf|aus|von|zu|nach)[ \t]+(?:der|die|den|dem)|zur|zum|im|ins|"
                           r"vom)[ \t]+(?:[\wäöüß\-]+[ \t]+)?$")
# Beruf statt Behandlung („ist Oberarzt in der Chirurgie“, „arbeitet in der Radiologie“)
_BERUFSKONTEXT_RE = re.compile(
    r"(?i)(?<![\wäöüß])(?:tätig|arbeite\w*|beschäftigt|angestellt|dienst|stelle|\w*arzt|\w*ärztin|pfleger(?:in)?|"
    r"\w*schwester|praktikum|ausbildung|studium|studiert|weiterbildung|famulatur|kolleg(?:e|in)|leitet|leitung)"
    r"(?![\wäöüß])")
_HABEN_DAVOR_RE = re.compile(r"(?<![\wäöüß])(?:hat|hatte|habe|haben|hatten|hätte)(?:[ \t]+(?:auch|schon|wohl|wieder|"
                             r"leider|seit[ \t]+\S+(?:[ \t]+Jahren)?))*[ \t]+$")
_ZUSATZWORTE: list = []


def _wortregex(woerter) -> re.Pattern | None:
    if not woerter:
        return None
    teile = "|".join(sorted(map(re.escape, woerter), key=len, reverse=True))
    return re.compile(rf"(?i)(?<![\wäöüß])(?:{teile})(?![\wäöüß])")


def _zusatzworte() -> tuple:
    """Einmal aus der Wissensbasis, je als Regex: (prädikative Adjektive, Fachgebiete, umgangssprachliche Kurzformen).
    Adjektive aus Diagnosen der Form „<Adjektiv> <…störung|…krankheit|Episode|Syndrom|…>“ („bipolare Störung“ ->
    „bipolar“, „wahnhafte Störung“ -> „wahnhaft“; keine Gradwörter wie „chronisch“), Fachgebiete der Facharzt-Berufe
    („Facharzt für Psychiatrie und Psychotherapie“), Bestimmungswörter von „…krankheit“/„…leiden“ („Zuckerkrankheit“
    -> „Zucker“) – jeweils ohne Begriffe, die selbst in der Wissensbasis stehen."""
    if not _ZUSATZWORTE:
        zaehler, kurz, fach = {}, set(), set()
        for eintrag in wissen.liste("diagnosen"):
            teile = eintrag.casefold().replace("-", " ").split()
            if len(teile) >= 2 and teile[-1].endswith(_STOERUNG_KOEPFE):
                for wort in set(teile[:-1]):
                    for endung in ("en", "er", "es", "em", "e"):
                        stamm = wort[:-len(endung)]
                        if wort.endswith(endung) and len(stamm) >= 5 and stamm.endswith(_ADJEKTIV_SUFFIXE):
                            zaehler[stamm] = zaehler.get(stamm, 0) + 1
                            break
            for wort in teile:
                for kopf in ("krankheit", "leiden"):
                    if wort.endswith(kopf) and len(wort) - len(kopf) >= _KURZFORM_MIN:
                        kurz.add(wort[:-len(kopf)])
        for eintrag in wissen.liste("berufe"):
            m = re.match(r"(?i)fach(?:arzt|ärztin)[ \t]+für[ \t]+(.+)$", eintrag.strip())
            for teil in re.split(r"[ \t]+und[ \t]+|,", m.group(1)) if m else ():
                teil = teil.strip().casefold()
                if teil.isalpha() and len(teil) >= 8:
                    fach.add(teil)
        adjektive = {w for w, n in zaehler.items() if n <= _GRADWORT_MAX}
        ohne_eintrag = [{w for w in menge if wissen.ist_diagnose(w) is None and wissen.ist_medikament(w) is None}
                        for menge in (adjektive, fach, kurz)]
        _ZUSATZWORTE.append(tuple(_wortregex(m) for m in ohne_eintrag))
    return _ZUSATZWORTE[0]


def _zusatz_stellen(text: str, bereiche, dokument) -> list:
    """(start, ende, art) der Angaben ohne Begriff der Wissensbasis (siehe oben): Messwert mit der Art seines
    Zusammenhangs (_gesundheitskontext_art); Laborwert im Etikett-Bereich "sicher"; prädikatives Adjektiv am Satzende
    einer Person („ist bipolar.“) "sicher"; Fachgebiet als Ort („in der Psychiatrie“) im Satz einer Person, ohne
    Berufsbezug, "sicher"; Kurzform als Gegenstand von „hat“ am Satzende einer Person („hat Zucker und …“) "ohne"
    (nur gemeldet)."""
    aus = []
    for m in _MESSWERT_RE.finditer(text):
        art = _gesundheitskontext_art(text, m.start(), m.end(), bereiche, dokument)
        if art is not None:
            aus.append((m.start(), m.end(), art))
    for a, b in bereiche:
        for m in _LABORWERT_RE.finditer(text, a, b):
            aus.append((m.start(), m.end(), "sicher"))
    adjektive, fach, kurz = _zusatzworte()
    for rx, form in ((adjektive, "adjektiv"), (fach, "fach"), (kurz, "kurz")):
        for m in rx.finditer(text) if rx is not None else ():
            s, e = m.start(), m.end()
            if text[s].isupper() == (form == "adjektiv"):
                continue                        # Adjektiv klein, Fachgebiet und Kurzform groß
            if form != "fach" and not _SATZENDE_DANACH_RE.match(text, e):
                continue
            sa, sb = _satz_grenzen(text, s, e)
            if form == "kurz" and not _HABEN_DAVOR_RE.search(text[max(sa, s - 60):s]):
                continue
            if form == "fach" and (not _ORT_DAVOR_RE.search(text[max(sa, s - 50):s])
                                   or _BERUFSKONTEXT_RE.search(text[sa:sb])):
                continue
            bezug = _personensatz(text, s, e, sa, sb)
            if bezug == "stark" or (form == "fach" and bezug == "schwach"):
                aus.append((s, e, "ohne" if form == "kurz" else "sicher"))
    return aus


def _kandidaten(text: str, liste: str, kategorie: str) -> list:
    """Vorkommen der Wissensbasis und abgeleitete Formen, die keines überlappen: [(start, ende, text, abgeleitet)]."""
    aus = [(v.start, v.ende, v.text, False) for v in wissen.index(liste).finde(text)]
    belegt = sorted((s, e) for s, e, _, _ in aus)
    for s, e, wort in _ableitungen(text, kategorie):
        if not any(a < e and s < b for a, b in belegt):
            aus.append((s, e, wort, True))
    return sorted(aus)


def _diagnosen_mit_art(text: str, dokument=None) -> list:
    """Wie diagnosen_stellen, je Stelle mit Art: [(start, ende, art)] – art "sicher" (Etikett, ICD-Code, Körpermaß,
    Personenbezug), "vermutet", "allgemein" oder "ohne" (siehe _gesundheitskontext_art). dokument: _dokument_kontext
    (ohne: aus dem Text bestimmt)."""
    if not text:
        return []
    if dokument is None:
        dokument = _dokument_kontext(text, _etikett_bereiche(text))
    bereiche = dokument.bereiche
    aus = []
    for start, ende, wort, abgeleitet in _kandidaten(text, "diagnosen", "diagnose"):
        kurz = len(wort) <= 4 or wort.isupper()
        a, b = _zeilen_grenzen(text, start)
        # ein SICHERER Code in Klammern dahinter (geprüft wie in der Zeilenregel, GU-07: nicht „Tarif … (T30)“)
        klammer = dokument.sicherer_code_folgt(ende, min(b, ende + 70))
        icd_folgt = klammer is not None
        in_etikett = any(x <= start < y for x, y in bereiche)
        if in_etikett or icd_folgt:
            art = "sicher"
        else:
            art = _gesundheitskontext_art(text, start, ende, bereiche, dokument)
            if kurz and art != "sicher":
                continue                              # Kürzel („MS“, „ADHS“) nur mit Etikett, ICD oder Person
        if art is None:
            continue
        s, e = start, ende
        links = _DIAGNOSE_LINKS_RE.search(text, _fenster_davor(text, a, s), s)
        if links and links.group(0).strip().casefold() not in _KEIN_DIAGNOSE_ADJEKTIV:
            s = links.start()
        rechts = _DIAGNOSE_RECHTS_RE.match(text, e)
        if rechts and rechts.end() <= b:
            e = rechts.end()
        if _GRAD_BEGRIFF_RE.match(wort):
            grad = _GRAD_WERT_RE.match(text, e)
            if grad and grad.end() <= b:
                e = grad.end()
        if icd_folgt and e < klammer:
            # alles bis einschließlich der ICD-Klammer gehört zur Angabe ("Koronare Herzkrankheit,
            # Ein-Gefäß-Erkrankung (I25.11)")
            schluss = text.find(")", klammer, b)
            if schluss > 0:
                e = schluss + 1
        aus.append((s, e, art))
    aus.extend(dokument.codes)
    aus.extend(_zusatz_stellen(text, bereiche, dokument))
    for m in _KOERPER_RE.finditer(text):
        aus.append((m.start(), m.end(), "sicher"))
    return _vereinigen_mit_art(aus)


def diagnosen_stellen(text: str) -> list:
    """Diagnosen (Wissensbasis) mit Gesundheitskontext, auf die ganze Angabe erweitert ("Generalisierte
    Angststörung (F41.1)", "Lumboischialgie links (M54.4)"), ICD-10-Codes, Körpermaße, Mess- und Laborwerte,
    prädikative Adjektive und Fachgebiete als Behandlungsort (_zusatz_stellen). Begriffe ganz ohne
    Gesundheitskontext ("ohne") gehören nicht dazu – die meldet nur die Analyse, und nur mit Personenbezug."""
    return [(s, e) for s, e, art in _diagnosen_mit_art(text) if art != "ohne"]


def _medikamente_mit_art(text: str, dokument=None) -> list:
    """Wie medikamente_stellen, je Stelle mit Art (siehe _diagnosen_mit_art) – sicher = Dosierung (auch eine Stärke
    ohne Einheit: „Ibuprofen 600“), Etikett oder Personenbezug."""
    if not text:
        return []
    if dokument is None:
        dokument = _dokument_kontext(text, _etikett_bereiche(text))
    bereiche = dokument.bereiche
    aus = []
    for start, ende, wort, _abgeleitet in _kandidaten(text, "medikamente", "medikament"):
        dosis = _DOSIS_RE.match(text, ende)
        mit_dosis = dosis is not None and dosis.end() > ende and re.search(r"\d|Bedarf|täglich|Spray",
                                                                            dosis.group(0))
        zahl = None if mit_dosis else _DOSIS_ZAHL_RE.match(text, ende)
        in_etikett = any(x <= start < y for x, y in bereiche)
        if len(wort) < 3 or (len(wort) < 4 and not (wort.isupper() and (mit_dosis or zahl or in_etikett))):
            continue
        if mit_dosis or zahl or in_etikett:
            art = "sicher"
        else:
            art = _gesundheitskontext_art(text, start, ende, bereiche, dokument)
            if art is None:
                continue
        e = dosis.end() if mit_dosis else (zahl.end() if zahl else ende)
        s, e = _rstrip_stelle(text, start, e)
        aus.append((s, e, art))
    return _vereinigen_mit_art(aus)


def medikamente_stellen(text: str) -> list:
    """Medikamente (Wissensbasis) mit Dosierung oder im Medikationskontext ("Ibuprofen 600 mg bei Bedarf")."""
    return [(s, e) for s, e, art in _medikamente_mit_art(text) if art != "ohne"]


def _vereinigen(stellen: list) -> list:
    aus = []
    for s, e in sorted(stellen):
        if aus and s < aus[-1][1]:
            aus[-1] = (aus[-1][0], max(aus[-1][1], e))
        else:
            aus.append((s, e))
    return aus


def _vereinigen_mit_art(stellen: list) -> list:
    """Wie _vereinigen für (start, ende, art): eine vereinigte Stelle hat die stärkste Art ihrer Teile (sicher >
    vermutet > ohne > allgemein)."""
    aus = []
    for s, e, art in sorted(stellen):
        if aus and s < aus[-1][1]:
            alt = aus[-1][2]
            aus[-1] = (aus[-1][0], max(aus[-1][1], e), art if _ART_RANG[art] > _ART_RANG[alt] else alt)
        else:
            aus.append((s, e, art))
    return aus


def _ocr_bereiche(dok) -> list:
    """OCR-Bereiche des Dokuments (Scan, Bildbereiche): dort zählen Antwort-Kästchen nicht (GU-08); [] ohne OCR."""
    try:
        from .ocr_lesart import ocr_bereiche
        return list(ocr_bereiche(dok))
    except Exception:  # Textdokument ohne Seiten oder ohne Seitenmodell: keine OCR-Bereiche
        return []


@detektor("wissen.gesundheit", {"diagnose", "medikament"}, ALLE_PROFILE)
def gesundheit(dok, kontext):
    """Gesundheitsdaten (Art. 9 DSGVO): Diagnosen, ICD-10, Körpermaße -> diagnose; Medikamente -> medikament.
    Quelle je Art (siehe _gesundheitskontext_art): sicher QUELLE_GESUNDHEIT (0.7); vermutet und allgemein
    QUELLE_GESUNDHEIT_VERMUTET (0.5); ohne QUELLE_GESUNDHEIT_OHNE_KONTEXT (0.4, nur mit Personenbezug im Dokument
    gemeldet). Die Art jeder Stelle steht am Dokument (ARTEN_ATTRIBUT) – daran erkennt die Analyse „allgemein“."""
    text = dok.text
    treffer, arten = [], {}
    dokument = _dokument_kontext(text, _etikett_bereiche(text), _ocr_bereiche(dok))
    for kategorie, stellen in (("diagnose", _diagnosen_mit_art(text, dokument)),
                               ("medikament", _medikamente_mit_art(text, dokument))):
        for s, e, art in stellen:
            arten[(kategorie, s, e)] = art
            if art == "sicher":
                treffer.append(Treffer(s, e, kategorie, QUELLE_GESUNDHEIT, 0.7))
            elif art == "ohne":
                treffer.append(Treffer(s, e, kategorie, QUELLE_GESUNDHEIT_OHNE_KONTEXT, 0.4))
            else:
                treffer.append(Treffer(s, e, kategorie, QUELLE_GESUNDHEIT_VERMUTET, 0.5))
    try:
        setattr(dok, ARTEN_ATTRIBUT, arten)
    except AttributeError:      # Dokument ohne eigene Attribute: ohne „allgemein“ (bleibt vermutet – geschwärzt)
        pass
    return treffer


# ======================================================================
# Beruf und Arbeitgeber
# ======================================================================
# Genitiv hinter "Beruf": wessen Beruf ("Beruf des Ehepartners", "Beruf der versicherten Person", "Beruf der zu
# versichernden Person") – höchstens ein kleingeschriebenes Wort vor dem großgeschriebenen Rollenwort
_BERUF_GENITIV = r"(?:[ \t]+(?:des|der)(?:[ \t]+(?:zu[ \t]+)?[a-zäöüß]+)?[ \t]+[A-ZÄÖÜ][\wäöüß\-]*)"
_BERUF_ETIKETT_RE = re.compile(
    r"(?<![\wäöüß])(?i:(?:ausgeübte[rn]?|derzeitige[rn]?|jetzige[rn]?|erlernte[rn]?|aktuelle[rn]?|"
    r"zuletzt[ \t]+ausgeübte[rn]?)[ \t]+)?"
    rf"(?:Beruf{_BERUF_GENITIV}?|Berufsbezeichnung|Berufsstand|Berufsgruppe|(?i:Tätigkeit)|berufliche[ \t]+Tätigkeit|"
    r"Stellung[ \t]+im[ \t]+Beruf|"
    r"Occupation|Profession)(?P<ag>[ \t]*/[ \t]*(?:Tätigkeit|Arbeitgeber|Stellung|Branche))?(?![\wäöüß])"
    r"(?:[ \t]*\([^)\n]{1,20}\))?(?:[ \t]*:[ \t]*|\t+[ \t]*)")
_BERUF_VOR_RE = re.compile(
    # Verb und "als" mit bis zu vier Wörtern dazwischen ("arbeitet in Teilzeit als Hufschmiedin", "ist seit 2019 bei uns
    # als Monteur beschäftigt"; Nachprüfung NP-12) – der Beruf dahinter muss in der Wissensbasis stehen
    r"(?<![\wäöüß])(?:arbeitet(?:e)?|arbeiten|jobbt|beschäftigt|angestellt|eingestellt)"
    r"(?:[ \t]+[^\s.,;:!?]+){1,4}?[ \t]+als[ \t]+"
    r"|(?<![\wäöüß])(?:[Aa]rbeitet(?:e)?|[Aa]rbeiten|[Tt]ätig(?:[ \t]+(?:ist|war|sind))?|[Bb]eschäftigt|[Aa]ngestellt|"
    r"[Ee]ingestellt|[Ss]elbst(?:st)?ändig|[Ff]reiberuflich|[Aa]usgebildet(?:e[rn]?)?|Ausbildung|Tätigkeit|Arbeit|"
    r"Anstellung|Beschäftigung|Stelle|Job|Lehre|Umschulung|[Bb]eruflich|[Ee]hemals|[Ff]rüher)"
    r"[ \t]+(?:als|zum|zur)[ \t]+"
    r"|(?<![\wäöüß])(?:ist|war|bin|sind|wird|wurde|Beruf:?)[ \t]+"
    # Zeitangaben und Adverbien zwischen "ist"/"war" und dem Beruf ("Sie war früher Lehrerin", "Er ist seit 2015
    # Busfahrer", "Sie ist inzwischen Rentnerin"; Abnahme 5 A5-12)
    r"(?:(?:früher|frueher|damals|inzwischen|mittlerweile|jetzt|nun|bereits|schon|noch|zuletzt|wieder|seit[ \t]+"
    r"(?:\d{4}|Jahren|kurzem|langem)|lange|gelernte[rn]?|eigentlich)[ \t]+){0,2}(?:von[ \t]+Beruf[ \t]+)?"
    r"|(?<![\wäöüß])von[ \t]+Beruf[ \t]+"
    # weitere Satzstellungen (Abnahme 2 V3): "Von Beruf ist er Schreiner", "übt den Beruf der Floristin aus",
    # "hauptberuflich Zimmerer", "ist nebenberuflich als Kellner tätig"
    r"|(?<![\wäöüß])[Vv]on[ \t]+Beruf[ \t]+(?:ist|war|wird|wurde|bin|sind)[ \t]+(?:er|sie|ich|wir)[ \t]+"
    r"|(?<![\wäöüß])(?:übt|übte|üben|übten|ausübt|ausübte)(?:[ \t]+[^\s.,;:!?]+){0,3}?[ \t]+(?:den|einen|seinen|ihren)"
    r"[ \t]+Beruf[ \t]+"
    r"(?:der|des|eines|einer|als)[ \t]+"
    # "Er hat den Beruf des Bäckers erlernt.", "Sie lernt den Beruf der Floristin." (Abnahme 4 AB4-18); auch im Dativ
    # ("Im Beruf des Schreiners arbeitete Ihre Tochter zwölf Jahre."; Nachbesserung 9, Differenzprobe: auf 6c0c464
    # geschwärzt) – ohne Person im Satz gemeldet (beruf_des_ohne_person)
    r"|(?<![\wäöüß])(?:den|einen|seinen|ihren|[Ii]m|[Vv]om|[Zz]um|[Bb]eim|dem)[ \t]+Beruf[ \t]+(?:des|der|eines|einer)[ \t]+"
    r"|(?<![\wäöüß])(?:(?:[Hh]aupt|[Nn]eben)beruflich|[Nn]ebenbei|[Nn]ebenher)(?:[ \t]+als)?[ \t]+"
    # Lebensunterhalt ("Sie verdient ihr Geld als Hebamme"; Abnahme N3)
    r"|(?<![\wäöüß])(?:verdient(?:e)?|verdienen|bestreitet|bestritt)[ \t]+(?:ihr(?:en)?|sein(?:en)?|das|den)[ \t]+"
    r"(?:Geld|Lebensunterhalt|Unterhalt|Brot)[ \t]+als[ \t]+")
_BERUF_NEBENSATZ_RE = re.compile(r"(?<![\wäöüß])(?:er|sie|ich|Mann|Frau|Ehemann|Ehefrau|Sohn|Tochter|Vater|Mutter|"
                                 r"Partner(?:in)?|Lebensgefährt(?:e|in))[ \t]+(?=[A-ZÄÖÜ])")
_BERUF_RELATIVSATZ_RE = re.compile(r",[ \t]*(?:der|die)[ \t]+(?=[A-ZÄÖÜ])")
# Rollen in einem Vorgang, die im Relativsatz keine Berufsangabe sind ("Der Zeuge, der Fahrer war, …")
_ROLLE_IM_VORGANG = frozenset({"fahrer", "fahrerin", "beifahrer", "beifahrerin", "halter", "halterin", "zeuge",
                               "zeugin", "eigentümer", "eigentümerin", "mieter", "mieterin", "vermieter", "vermieterin"})
_NEBENSATZ_VERB_RE = re.compile(r"[ \t]+(?:ist|war|wurde|wird|geworden[ \t]+ist|gewesen[ \t]+ist)[ \t]*(?:[.,;!?)]|$)",
                                re.MULTILINE)
# "als <Beruf>" mit einem Verb der Erwerbstätigkeit dahinter ("ist als Dachdecker tätig", "war bis 2020 als Schreiner
# tätig", "hat als Monteur gearbeitet"; Abnahme N3) – ohne dieses Verb ist "als Fahrer" eine Rolle, kein Beruf
_ALS_RE = re.compile(r"(?<![\wäöüß])als[ \t]+")
_ERWERB_DANACH_RE = re.compile(r"(?:[ \t]+[^\s.,;:!?]+){0,4}?[ \t]+(?:tätig|beschäftigt|angestellt|eingestellt|"
                               r"gearbeitet|arbeitet|arbeitete|selbst(?:st)?ändig|verbeamtet)(?![\wäöüß])")
_BERUF_ADJEKTIV_RE = re.compile(
    r"(?:(?:eine?r?|selbst(?:st)?ändige[rn]?|angestellte[rn]?|freiberufliche[rn]?|leitende[rn]?|"
    r"verbeamtete[rn]?|gelernte[rn]?|ausgebildete[rn]?|staatlich[ \t]+anerkannte[rn]?|examinierte[rn]?|"
    r"approbierte[rn]?|niedergelassene[rn]?)[ \t]+)*")
_KLAMMER_RE = re.compile(r"[ \t]*\([^()\n]{1,30}\)")
# Berufe, die zugleich häufige Wörter in Versicherungstexten sind: nur hinter einem Etikett
_BERUF_ALLGEMEIN = {"arzt", "ärztin", "kunde", "kundin", "vermittler", "vermittlerin", "makler", "maklerin",
                    "berater", "beraterin", "inhaber", "inhaberin", "partner", "partnerin", "mitglied", "versicherer",
                    "versicherte", "versicherter", "sachbearbeiter", "sachbearbeiterin", "gutachter", "gutachterin",
                    "bevollmächtigter", "bevollmächtigte", "geschäftsführer", "geschäftsführerin", "vorstand",
                    "aufsichtsrat", "mitarbeiter", "mitarbeiterin", "rentner", "rentnerin", "student", "studentin"}


# Rollen statt Berufen im Satz: die eigene Rolle des Maklers, Vertretungs- und Verwaltungsrollen, Ehrenämter
# ("Wir sind als Versicherungsmakler für Sie tätig", "Die Kanzlei ist als Insolvenzverwalter tätig", "Der Sohn ist als
# Betreuer seiner Mutter tätig", "ist ehrenamtlich als Trainer tätig"; Abnahme 2 A2-03) – die Selbstkontrolle meldet
# sie, wenn der Satz von einer Person und ihrer Arbeit spricht
_ROLLE_ENDUNGEN = ("makler", "maklerin", "vermittler", "vermittlerin", "verwalter", "verwalterin", "betreuer",
                   "betreuerin", "bevollmächtigter", "bevollmächtigte", "veranstalter", "veranstalterin", "trainer",
                   "trainerin", "schiedsrichter", "schiedsrichterin", "sachverständiger", "sachverständige", "vormund",
                   "treuhänder", "treuhänderin", "testamentsvollstrecker", "testamentsvollstreckerin")
# Satz einer Organisation oder des Schreibers in der Mehrzahl: Subjekt am Satzanfang ("Wir sind …", "Die Kanzlei Dr.
# Reitmayr ist …", "Der Verein verdient sein Geld …", "Die GmbH …")
_ORG_SATZANFANG_RE = re.compile(
    r"(?:^|[.!?;:\n])[ \t]*(?:(?:[Ww]ir|[Uu]ns)(?![\wäöüß])|(?:(?:[Dd]er|[Dd]ie|[Dd]as|[Uu]nser\w{0,2}|[Ii]hr\w{0,2})[ \t]+)?"
    r"(?:Kanzlei|Verein|Gesellschaft|Firma|Betrieb|Unternehmen|Hausverwaltung|Verwaltung|Agentur|Büro|Praxis|"
    r"Genossenschaft|Stiftung|Gemeinde|Stadt|Behörde|Versicherung|Versicherer|Bank|Sparkasse|Gruppe|Holding|"
    r"GmbH|AG|KG|OHG|GbR|UG)(?![\wäöüß]))")
_EHRENAMT_RE = re.compile(r"(?i)(?<![\wäöüß])(?:ehrenamtlich\w{0,2}|im[ \t]+ehrenamt|unentgeltlich)(?![\wäöüß])")


# Abkürzungen mit Punkt beenden keinen Satz ("Die Kanzlei Dr. Reitmayr ist …", "Fa. Huber")
_ABKUERZUNG_VOR_PUNKT_RE = re.compile(r"(?<![\wäöüß])(?:Dr|Prof|Dipl|Ing|med|jur|rer|nat|Nr|Fa|St|Hr|Fr|Str|bzw|ca|"
                                      r"vgl|ggf|inkl|zzgl|evtl|usw|Mio|Tsd|Abs|Art|Ziff|Pos|Kfm|Gebr|Inh|[A-ZÄÖÜ])$")


def satz_anfang(text: str, pos: int, fenster: int = 200) -> int:
    """Anfang des Satzes, in dem pos steht: hinter dem letzten Satzzeichen bzw. Zeilenumbruch im Fenster davor –
    ein Punkt hinter einer Abkürzung zählt nicht."""
    anfang = max(0, pos - fenster)
    i = pos
    while i > anfang:
        i -= 1
        c = text[i]
        if c in "!?;\n" or (c == "." and not _ABKUERZUNG_VOR_PUNKT_RE.search(text, max(anfang, i - 6), i)):
            return i + 1
    return anfang


# Der Beruf direkt hinter "ist"/"war"/"von Beruf"/"hauptberuflich" ("Er ist Fitnesstrainer in Rosenheim.", "Sie ist von
# Beruf Versicherungsmaklerin.", "Sie ist hauptberuflich Kinderbetreuerin."): eine Berufsangabe, auch mit Rollen-Endung
# (Abnahme 4 AB4-06, AB4-18)
_BERUF_DIREKT_DAVOR_RE = re.compile(r"(?i)(?<![\wäöüß])(?:(?:ist|war|bin|sind|wird|wurde)[ \t]+(?:von[ \t]+Beruf[ \t]+)?|"
                                    r"von[ \t]+Beruf[ \t]+|(?:haupt|neben)beruflich[ \t]+)$")
_BERUFLICH_DAVOR_RE = re.compile(r"(?i)(?<![\wäöüß])(?:von[ \t]+Beruf|(?:haupt|neben)?beruflich)[ \t]+$")
# Person als Objekt im Satz einer Organisation ("Die Firma hat sie 2019 als Hebamme eingestellt.", "Die Stadt
# beschäftigt ihn seit 2015 als Schreiner."): der Beruf dieser Person (AB4-06)
_PERSON_OBJEKT_RE = re.compile(r"(?<![\wäöüß])(?:ihn|sie|ihm|ihr|Herrn|Frau|Herr)(?![\wäöüß])")


def rolle_allein(wort: str) -> bool:
    """Ist das Wort eine Rolle der Liste _ROLLE_ENDUNGEN ohne Bestimmungswort ("Trainer", "Betreuerin", "Verwalter")?
    Ein Kompositum mit Rollen-Endung ist eine Berufsbezeichnung ("Fitnesstrainer", "Kinderbetreuerin",
    "Vermögensverwalterin", "Insolvenzverwalter", "Immobilienmakler"; Abnahme 4 AB4-06)."""
    return (wort or "").casefold() in _ROLLE_ENDUNGEN


# "den Beruf des Bäckers erlernt", "übt den Beruf der Floristin aus": ein Verb des Erlernens oder Ausübens macht "Beruf
# des X" zum Beruf einer Person; ohne es ist der Satz eine allgemeine Einstufung ("Für den Beruf des Dachdeckers gilt
# die Gefahrengruppe B."; Abnahme 5 AB5U-07) – die Selbstkontrolle meldet ihn dann (Grundsatz P1)
_BERUF_DES_RE = re.compile(r"(?i)(?<![\wäöüß])(?:den|einen|seinen|ihren|vom|zum|im|dem)[ \t]+Beruf[ \t]+(?:des|der|eines|einer)[ \t]+$")
# Nachbesserung 8 (Abnahme 6 A6-06, AB6U-10): "hat" allein ist kein Verb des Erlernens ("Für den Beruf des Dachdeckers
# hat der Versicherer die Gefahrengruppe B festgelegt."); eine Person im Satz macht den Beruf zu ihrem ("Sein Sohn
# strebt den Beruf des Polizisten an.", "Ihr Sohn bewirbt sich auf den Beruf des Soldaten.")
_BERUF_LERNEN_RE = re.compile(r"(?i)(?<![\wäöüß])(?:\w*lern\w*|\w*übt\w*|\w*uebt\w*|ausgeübt|ausgeuebt|ergriffen|"
                              r"ergreift|ergreifen|studiert\w*|absolviert\w*|ausbildung\w*|ausgebildet\w*|gewechselt|"
                              r"wechselt\w*|wollte|will|möchte|moechte|ausüben|ausueben|strebt\w*|anstreb\w*|"
                              r"bewirbt|beworben|bewerb\w*|plant|plante|träumt\w*|traeumt\w*|gewählt|gewaehlt|wählt\w*|"
                              r"waehlt\w*|aufgegeben|aufgibt|beginnt|begonnen|begann|ausgeübt)(?![\wäöüß])")
_BERUF_DES_PERSON_RE = re.compile(r"(?<![\wäöüß])(?:[Ee]r|[Ss]ie|[Ii]ch|[Ss]ein(?:e|en|em|er|es)?|[Ii]hr(?:e|en|em|er|es)?|"
                                  r"[Mm]ein(?:e|en|em|er|es)?|Herr|Herrn|Frau|Sohn|Tochter|Ehemann|Ehefrau|Enkel|Enkelin|"
                                  r"Neffe|Nichte|Kind|Bruder|Schwester|Vater|Mutter)(?![\wäöüß])")
# Rolle direkt hinter "ist"/"war" mit einer Ergänzung im Genitiv oder mit Possessiv ("Er ist Trainer der F-Jugend.",
# "Sie ist Betreuerin ihrer Mutter."): ein Ehrenamt oder eine familiäre Rolle – gemeldet, nicht geschwärzt (AB5U-07)
_ROLLE_ERGAENZUNG_RE = re.compile(r"[ \t]+(?:der|des|ihrer|ihres|seiner|seines|meiner|meines|unserer|unseres|deren|"
                                  r"dessen|eurer)[ \t]+[\wÄÖÜäöüß]")


def beruf_des_ohne_person(text: str, m, start: int) -> bool:
    """Ist der Treffer von _BERUF_VOR_RE "den Beruf des X" ohne ein Verb des Erlernens oder Ausübens im Satz?"""
    if not _BERUF_DES_RE.search(m.group(0)):
        return False
    a = satz_anfang(text, start)
    hinten = re.search(r"[.!?;\n]", text[start:start + 200])
    ende = start + (hinten.start() if hinten else min(200, len(text) - start))
    lernen = [x.group(0).casefold() for x in _BERUF_LERNEN_RE.finditer(text, a, ende)]
    # ein Pronomen vor "Beruf des" ist der Satzgegenstand ("Er bereitet sich auf den Beruf des Chirurgen vor."), eines
    # dahinter kann die Berufsgruppe oder den Tarif meinen ("…, sie wird jährlich überprüft.")
    stark = any(x.group(0).casefold() not in ("er", "sie", "es") or x.start() < start
                for x in _BERUF_DES_PERSON_RE.finditer(text, a, ende))
    # "beginnt/begann/begonnen" (Nachbesserung 8) belegt eine Person nur mit einer bestimmten Person im Satz – "Für den
    # Beruf des Physiotherapeuten gilt der Grundtarif, er beginnt bei 120 EUR." ist eine Einstufung (Nachbesserung 9,
    # Abnahme 7 A7U-07: gemeldet statt geschwärzt)
    if any(v not in ("beginnt", "begann", "begonnen") for v in lernen) or (lernen and stark):
        return False
    # Nachbesserung 9 (Abnahme 7 A7U-07): ein bloßes Pronomen ("er", "sie") oder ein Personenwort in der Mehrzahl
    # ("Kunden") kann auch die Berufsgruppe oder den Tarif meinen ("Für den Beruf des Spenglers gilt die Berufsgruppe 4,
    # sie wird jährlich überprüft.") – dann nicht geschwärzt, sondern gemeldet (restrisiko: "Beruf hinter „Beruf des“";
    # P2, schwärzen -> melden). Eine bestimmte Person (Herr, Frau, Sohn, sein/ihr …, ein Personenwort in der Einzahl)
    # bleibt ein Beleg.
    if stark:
        return False
    return not any(personenkontext.ist_personenwort(w) and personenkontext._PERSONENWORT_EINZAHL_RE.fullmatch(w)
                   for w in re.findall(r"[A-ZÄÖÜ][a-zäöüß]+", text[a:ende]))


def rolle_mit_ergaenzung(text: str, start: int, ende: int) -> bool:
    """Ist text[start:ende] eine Rolle ohne Bestimmungswort (rolle_allein) mit einer Ergänzung dahinter?"""
    return rolle_allein(text[start:ende]) and _ROLLE_ERGAENZUNG_RE.match(text, ende) is not None


def beruf_satz_ausgenommen(text: str, start: int, ende: int) -> bool:
    """Ist der Beruf text[start:ende] in seinem Satz eine Rolle statt des Berufs einer Person: eine Rolle der Liste
    _ROLLE_ENDUNGEN ohne Bestimmungswort (rolle_allein) – außer direkt hinter "ist", "von Beruf", "hauptberuflich" –,
    ein Ehrenamt ("ist ehrenamtlich als Kassiererin im Verein tätig"; die Selbstkontrolle meldet ihn, wenn der Satz von
    einer Person spricht) oder der Satz einer Organisation bzw. des
    Schreibers ("Wir sind als Versicherungsmakler für Sie tätig") ohne Person als Objekt ("Die Firma hat sie als
    Hebamme eingestellt" ist der Beruf dieser Person)? Für die Sätze der Erkennung (nicht hinter einem Etikett) und die
    Selbstkontrolle."""
    wort = text[start:ende]
    direkt = bool(_BERUF_DIREKT_DAVOR_RE.search(text, max(0, start - 40), start))
    # "von Beruf" bzw. "haupt-/nebenberuflich" direkt davor: die Rolle ist der Beruf einer Person, auch mit Ergänzung
    # ("Er ist von Beruf Trainer der F-Jugend."; Nachbesserung 8 nach Abnahme 6 A6-05)
    beruflich = bool(_BERUFLICH_DAVOR_RE.search(text, max(0, start - 40), start))
    if rolle_allein(wort) and (not direkt or (rolle_mit_ergaenzung(text, start, ende) and not beruflich)):
        return True
    satz_anfang_ = satz_anfang(text, start)
    hinten = re.search(r"[.!?;\n]", text[ende:ende + 200])
    satz_ende = ende + (hinten.start() if hinten else min(200, len(text) - ende))
    if _EHRENAMT_RE.search(text, satz_anfang_, satz_ende):
        return True                             # Ehrenamt: die Selbstkontrolle meldet den Beruf einer Person (AB4-06)
    return org_satz(text, satz_anfang_, start) and not _PERSON_OBJEKT_RE.search(text, satz_anfang_ + 1, start)


def org_satz(text: str, satz_anfang_: int, bis: int) -> bool:
    """Beginnt der Satz ab satz_anfang_ mit einer Organisation oder "wir" als Subjekt?"""
    return bool(_ORG_SATZANFANG_RE.match(text, max(0, satz_anfang_ - 1), bis))


# Grundwort einer Tätigkeit, die in der Wissensbasis fehlen kann ("Putzfrau", "Putzkraft", "Paketbote",
# "Reinigungsfachkraft") – nur hinter einem Wort der Erwerbstätigkeit ("arbeitet als", "ist als … tätig"; Abnahme 3
# AB3-06)
_TAETIGKEIT_GRUNDWORT_RE = re.compile(r"[A-ZÄÖÜ][a-zäöüß]{2,30}(?:frau|mann|kraft|bote|botin|hilfe|helfer|helferin)"
                                      r"(?![\wäöüß\-])")
# Erwerbstätigkeit im Satzteil vor "als" ("arbeitet als", "ist als … tätig", "jobbt als")
_ERWERB_IM_TREFFER_RE = re.compile(r"(?i)arbeit|jobbt|beschäftigt|angestellt|eingestellt|tätig|verdien")
# Tätigkeit, die eine Person ausübt, nach ihrem Grundwort ("Bürokraft", "Packhelfer", "Putzfrau", "Eilbote") – eine
# "-hilfe" nur, wenn ihr Bestimmungswort das Arbeitsfeld eines Berufs der Wissensbasis ist ("Lagerhilfe": Lagerarbeiter,
# "Montagehilfe": Montagearbeiter), nicht die Hilfe als Aufgabe einer Sache ("Eingabehilfe", "Einstiegshilfe",
# "Auskunftshilfe"; Abnahme 4 AB3-06, Abnahme 6 AB6U-10 b, Abnahme 7 A7-19)
_TAETIGKEIT_PERSON_RE = re.compile(r"([A-ZÄÖÜ][a-zäöüß]{2,30}?)(kraft|helfer|helferin|frau|mann|bote|botin|hilfe)")
_ARBEITSFELD_ENDUNGEN = ("hilfe", "helfer", "helferin", "kraft", "hilfskraft", "arbeiter", "arbeiterin")


def personen_taetigkeit(wort: str) -> bool:
    """Ist das Wort eine Tätigkeit, die eine Person ausübt (_TAETIGKEIT_PERSON_RE), auch wenn der Satzgegenstand eine
    Sache ist ("Die Kunden-App arbeitet als Bürokraft.")? Nachbesserung 10, Runde 1 (Tor T1, Satz G „sach_subjekt“):
    was die Erkennung dort wegen _sache_als_subjekt stehen lässt, meldet die Selbstkontrolle
    (restrisiko._beruf_hinter_als) – schwärzen -> melden, nie frei."""
    m = _TAETIGKEIT_PERSON_RE.fullmatch(wort or "")
    if m is None:
        return False
    if m.group(2) != "hilfe":
        return True
    stamm = m.group(1)
    staemme = (stamm, stamm[:-1]) if stamm.endswith("s") and len(stamm) > 4 else (stamm,)
    return any(wissen.ist_beruf(st + endung) for st in staemme for endung in _ARBEITSFELD_ENDUNGEN)


def sache_als_subjekt(text: str, pos: int) -> bool:
    """Beginnt der Satz vor pos mit einer Sache als Satzgegenstand (_sache_als_subjekt; für die Selbstkontrolle)?"""
    return _sache_als_subjekt(text, pos)


def _beruf_gebeugt_stelle(text: str, p: int, ende_zelle: int):
    """(start, ende) eines gebeugten Berufs der Wissensbasis direkt ab p ("des Schreiners", "des Bäckers", "dem
    Maurern"; Abnahme 3 AB3-06) oder None."""
    m = re.match(r"[A-ZÄÖÜ][a-zäöüß]+(?:-[A-ZÄÖÜ][a-zäöüß]+)*", text[p:ende_zelle])
    if m is None:
        return None
    wort = m.group(0)
    for endung in ("es", "s", "en", "n"):
        if wort.endswith(endung) and len(wort) - len(endung) >= 4 and wissen.ist_beruf(wort[:-len(endung)]):
            if wort[:-len(endung)].casefold() in _BERUF_ALLGEMEIN:
                return None
            return p, p + len(wort)
    return None


# Satzgegenstand aus Artikel und Hauptwort ("Die Software arbeitet als Eingabehilfe …"): nur ein Programm, Gerät, eine
# Anlage oder ein System nach seinem Grundwort ist eine Sache – eine Tätigkeit nach ihrem Grundwort ("-hilfe", "-kraft")
# ist dann kein Beruf (Abnahme 4, Altbefund AB3-06). Jeder andere Satzgegenstand kann eine Person sein, auch ein
# substantiviertes Beiwort oder eine Rolle ("Der Verletzte arbeitet als Lagerhilfe.", "Die Bevollmächtigte arbeitet als
# Bürokraft.", "Der Beifahrer …"; Abnahme 5 A5-03)
_SACH_SUBJEKT_RE = re.compile(r"[ \t]*(?:Der|Die|Das|Dieser|Diese|Dieses|Unser|Unsere|Ihr|Ihre)[ \t]+"
                              r"([A-ZÄÖÜ][\wäöüß\-]{2,40})[ \t]")
# "bot" nur als Programm ("Chatbot", "Bots") – nicht "-bote" ("Der Eilbote arbeitet als Lagerhilfe."; Abnahme 6 A6-09)
_SACH_SUBJEKT_GRUNDWORT_RE = re.compile(r"(?i)(?P<vor>[\wäöüß\-]*?)(?:software|programm|app|anwendung|tool|system|modul|"
                                        r"funktion|plattform|gerät|geraet|maschine|anlage|roboter|automat|sensor|"
                                        r"steuerung|computer|rechner|server|algorithmus|schnittstelle|"
                                        r"technik|lösung|loesung|datenbank|maske|oberfläche|oberflaeche|"
                                        r"vorlage|formular|"
                                        # Hilfsmittel und Hebezeuge ("Die Rampe arbeitet als Einstiegshilfe …", "Die
                                        # Hebebühne arbeitet als Montagehilfe …"; Abnahme 6 AB6U-10 b)
                                        r"rampe|hebebühne|hebebuehne|bühne|buehne|lift|aufzug|kran|stapler|rollator|"
                                        r"rollstuhl|treppenlift|gerüst|geruest|vorrichtung|halterung|schiene|"
                                        r"hilfsmittel|werkzeug|fahrzeug|pumpe|kamera|drohne)(?:e|en|s|n)?|"
                                        # "Bot" nur allein, als "Chatbot" oder hinter Bindestrich ("KI-Bot") – nicht
                                        # "Talbot" (Nachbesserung 9, Abnahme 7 A7-19)
                                        r"(?P<vorbot>(?:[\wäöüß]+-)?)(?:chat)?bots?")


def _sach_grundwort(w: str) -> bool:
    """Ist das Wort ein Programm, Gerät, eine Anlage oder ein Hilfsmittel nach seinem Grundwort
    (_SACH_SUBJEKT_GRUNDWORT_RE) – das Grundwort allein oder mit einem Bestimmungswort von mindestens drei Buchstaben
    ("Buchungssoftware", "Kunden-App", "Hebebühne")? Ein kürzerer Vorsatz macht aus dem Grundwort keinen Sachbegriff:
    "Lapp", "Happ" (L+app), "Clift" (C+lift) können Familiennamen sein (Nachbesserung 9, Abnahme 7 A7-08/A7-19)."""
    m = _SACH_SUBJEKT_GRUNDWORT_RE.fullmatch(w or "")
    if m is None:
        return False
    vor = (m.group("vor") or "").rstrip("-")
    return not vor or len(vor) >= 3


def _sache_als_subjekt(text: str, pos: int) -> bool:
    """Beginnt der Satz vor pos mit Artikel und einem Programm, Gerät, einer Anlage oder einem System nach seinem
    Grundwort (_SACH_SUBJEKT_GRUNDWORT_RE: "Die Software …", "Das Programm …")?"""
    m = _SACH_SUBJEKT_RE.match(text, satz_anfang(text, pos), pos)
    if m is None:
        return False
    w = m.group(1)
    return _sach_grundwort(w) and not (
        personenkontext.ist_personenwort(w) or wissen.ist_beruf(w) or wissen.ist_nachname(w) or wissen.ist_vorname(w))


def _beruf_wert(text: str, pos: int, etikett: bool, grundwort: bool = False):
    """(start, ende) eines Berufs ab pos (Adjektive davor erlaubt) oder None. Hinter einem Etikett zählt auch ein
    unbekannter Beruf (Wert der Zelle), im Satz nur ein Eintrag der Wissensbasis – auch gebeugt ("des Schreiners") –
    und mit grundwort hinter einem Wort der Erwerbstätigkeit eine Tätigkeit nach ihrem Grundwort ("arbeitet als
    Putzfrau")."""
    adj = _BERUF_ADJEKTIV_RE.match(text, pos)
    p = adj.end() if adj else pos
    ende_zelle = _zelle_ende(text, p, 80)
    ausschnitt = text[p:ende_zelle]
    treffer = [v for v in wissen.index("berufe").finde(ausschnitt) if v.start <= 25]
    if not treffer and not etikett:
        gebeugt = _beruf_gebeugt_stelle(text, p, ende_zelle)
        if gebeugt is not None:
            return gebeugt
        if grundwort:
            g = _TAETIGKEIT_GRUNDWORT_RE.match(text, p, ende_zelle)
            if g is not None and not wissen.ist_vorname(g.group(0)) and not wissen.ist_nachname(g.group(0)) \
                    and not _sache_als_subjekt(text, pos):
                return g.span()
    if treffer:
        v = min(treffer, key=lambda v: v.start)
        vor = ausschnitt[:v.start]
        if vor and not re.fullmatch(r"[\wäöüÄÖÜß]+-?|[\wäöüÄÖÜß]+-[\wäöüÄÖÜß]*", vor):
            if not etikett:
                return None
        else:
            if not etikett and v.text.casefold() in _BERUF_ALLGEMEIN:
                return None
            s, e = p, p + v.ende
            k = _KLAMMER_RE.match(text, e)
            if k and k.end() <= ende_zelle:
                e = k.end()
            return (pos if etikett else s), e
    if not etikett:
        return None
    # Etikett: Wert bis Komma/Zellenende, 1–6 Wörter, beginnt mit einem Buchstaben
    komma = text.find(",", p, ende_zelle)
    e = komma if komma >= 0 else ende_zelle
    s, e = _rstrip_stelle(text, pos, e)
    wert = text[s:e]
    if not wert or not wert[0].isalpha() or len(wert.split()) > 6 or len(wert) < 3:
        return None
    if wert.casefold() in {"ja", "nein", "keine", "keine angabe", "entfällt", "ohne", "k. a.", "k.a."}:
        return None
    return s, e


_ZELLE_RE = re.compile(r"[^\t\n]+")
# Kopfzeile einer Personentabelle: eine Zelle für den Namen der Person
_PERSONEN_KOPF_RE = re.compile(r"(?i)(?<![\wäöüß])(?:name|vorname|nachname|versicherte[rn]?|mitarbeiter(?:in)?|"
                               r"person|teilnehmer(?:in)?)(?![\wäöüß])")
# Berufsangabe allein auf ihrer Zeile, der Wert in der Zeile darunter (Kastenformular: "Beruf (genaue Tätigkeit)" ⏎
# "Pflegehelferin")
_BERUF_KOPF_ZEILE_RE = re.compile(
    r"(?m)^[ \t]*(?i:(?:ausgeübte[rn]?|derzeitige[rn]?|jetzige[rn]?|erlernte[rn]?|aktuelle[rn]?)[ \t]+)?"
    rf"(?:Beruf{_BERUF_GENITIV}?|Berufsbezeichnung|(?i:Tätigkeit)|berufliche[ \t]+Tätigkeit)"
    r"(?:[ \t]*\([^)\n]{1,30}\))?[ \t]*\n"
    r"[ \t]*(?=[^\W\d_])")


def _zellen(zeile: str, versatz: int) -> list:
    """(start, ende, text) der Zellen einer Zeile (getrennt durch Tabulatoren)."""
    return [(versatz + z.start(), versatz + z.end(), z.group(0).strip()) for z in _ZELLE_RE.finditer(zeile)
            if z.group(0).strip()]


def _feldbezeichner(wert: str) -> bool:
    """Ist der Text ein Feldbezeichner der Wissensbasis ("Telefon", "Arbeitgeber", "PLZ", "Geburtsdatum")?"""
    try:
        return any(wissen.index(f"etiketten_{art}").eintrag_fuer(wert) for art in wissen.ETIKETTEN_ARTEN)
    except Exception:
        return False


# Anweisung an den Ausfüllenden in der Zeile unter einem Beruf-Feld ("Kaufmann reicht nicht, bitte genau", "Arzt
# bitte Fachrichtung angeben"; Abnahme 2 A2-08) – nur Wörter einer Aufforderung, kein "nicht" oder "kein" (die stehen
# auch in einem Wert: "Lehrerin, nicht verbeamtet")
_ANWEISUNG_RE = re.compile(r"(?i)(?<![\wäöüß])(?:bitte|angeben|anzugeben|eintragen|einzutragen|ankreuzen|nennen|"
                           r"reicht[ \t]+nicht|z\.[ \t]?b\.|zum[ \t]+beispiel)(?![\wäöüß])")


def _kein_beruf(wert: str) -> bool:
    """Ziffern, Ankreuzwerte, Feldbezeichner, eine Ausfüllanweisung oder mehr als fünf Wörter: kein Beruf."""
    if not wert or not wert[0].isalpha() or any(c.isdigit() for c in wert) or len(wert.split()) > 5:
        return True
    if _ANWEISUNG_RE.search(wert):
        return True
    if wert.casefold() in {"ja", "nein", "keine", "keine angabe", "entfällt", "ohne", "k. a.", "k.a.", "-"}:
        return True
    return _feldbezeichner(wert)


_KOPF_NACHBAR_RE = re.compile(r"(?i)^(?:arbeitgeber(?:in)?|tätigkeit|beruf|branche|stellung|firma|betrieb)\b")
# Nachbarkopf eines Betriebs und Kennzahlen eines Betriebs in der Kopfzeile: eine Betriebstabelle ("Tätigkeit ⇥⇥ Firma
# ⇥⇥ Umsatz") – die Tätigkeit beschreibt dort den Betrieb, nicht den Beruf einer Person (Nachprüfung B/NP-12)
_KOPF_BETRIEB_RE = re.compile(r"(?i)^(?:branche|firma|betrieb|unternehmen)\b")
_BETRIEBS_KENNZAHL_RE = re.compile(
    r"(?i)(?<![\wäöüß])(?:(?:jahres|gesamt|honorar|netto|brutto)?umsatz\w*|umsätze|lohnsumme\w*|gehaltssumme\w*|"
    r"(?:anzahl[ \t]+)?(?:mitarbeiter|beschäftigte)(?:zahl|anzahl)?|betriebsart|betriebsgröße|rechtsform|"
    r"gründungsjahr|filialen|standorte)(?![\wäöüß])")


def _bekannter_beruf(wert: str) -> bool:
    """Ist die ganze Zelle ein Beruf der Wissensbasis ("Spieleentwickler", "Zahnärztin")?"""
    try:
        return any(v.start == 0 and v.ende == len(wert) for v in wissen.index("berufe").finde(wert))
    except Exception:
        return False


def _beruf_spalte(text: str, m):
    """Steht das Beruf-Etikett als ganze Zelle in der Kopfzeile einer Tabelle? In einer Personentabelle ("Name, Vorname
    ⇥⇥ Geb.-Datum ⇥⇥ Beruf ⇥⇥ Eintritt") jede Zelle dieser Spalte in den Zeilen darunter (Befund 87 der Domänen-
    Durchsicht); in einer anderen Kopfzeile – die Nachbarzelle ist selbst ein Feldbezeichner ("Angaben zur Tätigkeit ⇥⇥
    Tätigkeit ⇥⇥ Arbeitgeber") – die Berufe der Wissensbasis darunter (Gegenprüfung LK-15); sonst None. Die
    Nachbarzelle der Kopfzeile ist kein Beruf. In einer Betriebstabelle (Nachbarkopf Firma/Betrieb/Branche und eine
    Kennzahl des Betriebs wie Umsatz in der Kopfzeile) beschreibt die Tätigkeit den Betrieb: keine Stelle."""
    if ":" in text[m.start():m.end()] or "\t" not in text[m.start():m.end()]:
        return None
    za = text.rfind("\n", 0, m.start()) + 1
    ze = text.find("\n", m.start())
    ze = len(text) if ze < 0 else ze
    kopf = _zellen(text[za:ze], za)
    nr = next((i for i, (a, b, _) in enumerate(kopf) if a <= m.start() < b), None)
    if nr is None or len(kopf) < 2 or any(c.isdigit() for c in text[za:ze]):
        return None
    personen = len(kopf) >= 3 and any(_PERSONEN_KOPF_RE.search(t) for _, _, t in kopf)
    if not personen:
        nachbar = kopf[nr + 1][2] if nr + 1 < len(kopf) else ""
        if nachbar and (_KOPF_BETRIEB_RE.match(nachbar) or _BETRIEBS_KENNZAHL_RE.match(nachbar)) \
                and any(_BETRIEBS_KENNZAHL_RE.search(t) for _, _, t in kopf):
            return []                              # Betriebstabelle: "Tätigkeit ⇥⇥ Firma ⇥⇥ Umsatz" – Kopfzeile,
                                                   # aber kein Beruf darunter (und die Nachbarzelle kein Wert)
        if not nachbar or not (_feldbezeichner(nachbar) or _KOPF_NACHBAR_RE.match(nachbar)):
            return None                            # "Beruf ⇥⇥ Schreiner": Etikett und Wert in einer Zeile
    aus = []
    pos = ze + 1
    while pos < len(text):
        ende = text.find("\n", pos)
        ende = len(text) if ende < 0 else ende
        zellen = _zellen(text[pos:ende], pos)
        if len(zellen) != len(kopf):
            break
        a, b, wert = zellen[nr]
        if not _kein_beruf(wert) and (personen or _bekannter_beruf(wert)):
            s0 = a + (len(text[a:b]) - len(text[a:b].lstrip()))
            aus.append((s0, s0 + len(wert)))
        pos = ende + 1
    return aus


def _beruf_unter_etikett(text: str) -> list:
    """Kastenformular: Beruf-Etikett allein auf seiner Zeile, der Wert als ganze Zeile darunter – ein Eintrag der
    Berufsliste oder ein kurzer Wert ohne Ziffern, der kein Feldbezeichner ist ("Arbeitgeber" bei leerem Feld)."""
    aus = []
    for m in _BERUF_KOPF_ZEILE_RE.finditer(text):
        ende = text.find("\n", m.end())
        ende = len(text) if ende < 0 else ende
        wert = text[m.end():ende].strip()
        if "\t" in wert or _kein_beruf(wert):
            continue
        aus.append((m.end(), m.end() + len(wert)))
    return aus


# Beruf-Etikett als ganze Zelle einer Formularzeile ("Telefon ⇥⇥ Beruf (genaue Tätigkeit)")
_BERUF_ZELLE_RE = re.compile(
    r"(?i:(?:ausgeübte[rn]?|derzeitige[rn]?|jetzige[rn]?|erlernte[rn]?|aktuelle[rn]?)[ \t]+)?"
    rf"(?:Beruf{_BERUF_GENITIV}?|Berufsbezeichnung|(?i:Tätigkeit)|berufliche[ \t]+Tätigkeit)"
    r"(?:[ \t]*\([^)\n]{1,30}\))?[ \t]*:?")


def _beruf_in_formularzeile(text: str) -> list:
    """Kastenformular mit mehreren Feldern je Zeile, wie die OCR es vom Scan liest: eine Zeile nur aus
    Feldbezeichnern ("Telefon ⇥⇥ Beruf (genaue Tätigkeit)"), darunter die Werte in gleich vielen Zellen
    ("08631 98765 ⇥⇥ Pflegehelferin"). Die Zelle unter einem Beruf-Etikett ist der Beruf (Befund 87), auch unter
    mehreren ("Beruf des Ehepartners ⇥⇥ Beruf" ⏎ "Erzieherin ⇥⇥ Pflegehelferin"). Ist eine andere Kopfzelle kein
    Feldbezeichner oder passt die Zellenzahl nicht (leeres Feld), gilt nichts. Unter dem mehrdeutigen „Tätigkeit“
    (auch eine Arbeit: „Datum ⇥⇥ Tätigkeit“ ⏎ „12.03.2026 ⇥⇥ Beratung“) muss der Wert einen Beruf der Wissensbasis
    enthalten."""
    aus = []
    zeilen = text.split("\n")
    anfang = 0
    for i, zeile in enumerate(zeilen[:-1]):
        za, anfang = anfang, anfang + len(zeile) + 1
        if "\t" not in zeile or not _BERUF_ZELLE_RE.search(zeile):
            continue
        kopf = _zellen(zeile, za)
        nr = [k for k, (_, _, t) in enumerate(kopf) if _BERUF_ZELLE_RE.fullmatch(t)]
        if len(kopf) < 2 or not nr:
            continue
        if not all(_feldbezeichner(t.rstrip(":").strip()) for k, (_, _, t) in enumerate(kopf) if k not in nr):
            continue
        werte = _zellen(zeilen[i + 1], anfang)
        if len(werte) != len(kopf):
            continue
        for k in nr:
            a, b, wert = werte[k]
            if _kein_beruf(wert):
                continue
            etikett = re.sub(r"\([^)]*\)", "", kopf[k][2])
            if not re.search(r"(?i)beruf", etikett) and not wissen.index("berufe").finde(wert):
                continue                               # "Tätigkeit": nur mit Beruf der Wissensbasis
            s0 = a + (len(text[a:b]) - len(text[a:b].lstrip()))
            aus.append((s0, s0 + len(wert)))
    return aus


def berufe_stellen(text: str) -> list:
    """Berufsangaben hinter einem Etikett ("Beruf: Verkäuferin", "Ausgeübter Beruf:⇥⇥Pharmareferentin") oder
    im Satz ("arbeitet als Zahnärztin", "ist von Beruf Schreiner", "Schreiner von Beruf")."""
    if not text:
        return []
    aus = []
    for m in _BERUF_ETIKETT_RE.finditer(text):
        spalte = _beruf_spalte(text, m)
        if spalte is not None:
            aus += spalte                          # Spaltenkopf einer Tabelle: die Werte stehen darunter
            continue
        w = _beruf_wert(text, m.end(), True)
        if w:
            aus.append(w)
    aus += _beruf_unter_etikett(text)
    aus += _beruf_in_formularzeile(text)
    for m in _BERUF_VOR_RE.finditer(text):
        grundwort = "als" in m.group(0) and bool(_ERWERB_IM_TREFFER_RE.search(m.group(0)))
        w = _beruf_wert(text, m.end(), False, grundwort=grundwort)
        if w and not beruf_satz_ausgenommen(text, w[0], w[1]) and not beruf_des_ohne_person(text, m, w[0]):
            aus.append(w)
    if "als" in text:
        for m in _ALS_RE.finditer(text):
            w = _beruf_wert(text, m.end(), False, grundwort=True)
            if w and _ERWERB_DANACH_RE.match(text, w[1], min(len(text), w[1] + 80)) \
                    and not beruf_satz_ausgenommen(text, w[0], w[1]):
                aus.append(w)
    # Nebensatz mit dem Beruf vor dem Verb ("seit sie Lehrerin ist", "deren Mann Polizist ist", "weil er Beamter war";
    # Abnahme 2 V3), auch als Relativsatz ("Ihr Mann, der Polizist ist, …"; Abnahme 3 AB3-06): Person bzw. Relativ-
    # pronomen, Beruf der Wissensbasis, "ist"/"war"/"wurde" am Ende des Satzteils
    for m in list(_BERUF_NEBENSATZ_RE.finditer(text)) + list(_BERUF_RELATIVSATZ_RE.finditer(text)):
        w = _beruf_wert(text, m.end(), False)
        if w and _NEBENSATZ_VERB_RE.match(text, w[1]) and not beruf_satz_ausgenommen(text, w[0], w[1]) \
                and not (m.group(0).startswith(",") and text[w[0]:w[1]].casefold() in _ROLLE_IM_VORGANG):
            aus.append(w)
    for m in re.finditer(r"[ \t]+von[ \t]+Beruf(?![\wäöüß])", text):
        a = text.rfind("\n", 0, m.start()) + 1
        vor = [v for v in wissen.index("berufe").finde(text[a:m.start()]) if a + v.ende == m.start()]
        if vor:
            aus.append((a + vor[-1].start, a + vor[-1].ende))
    return _vereinigen(aus)


_RECHTSFORM = (r"(?:GmbH[ \t]*&[ \t]*Co\.?[ \t]*KG(?:aA)?|gGmbH|GmbH|mbH|AG|KGaA|KG|OHG|GbR|UG(?:[ \t]*\(haftungsbeschränkt\))?|"
               r"e\.[ \t]?K\.|e\.[ \t]?Kfm\.|e\.[ \t]?Kfr\.|e\.[ \t]?V\.|eG|SE|Ltd\.?|Inc\.?|S\.A\.|S\.p\.A\.|B\.V\.|"
               r"PartG(?:mbB)?|Stiftung)")
_ORG_KOPF = (r"(?:Bäckerei|Metzgerei|Fleischerei|Konditorei|Autohaus|Kfz-Werkstatt|Werkstatt|Kita|Kindergarten|"
             r"Kindertagesstätte|Klinikum|Klinik|Krankenhaus|Praxis|Gemeinschaftspraxis|Zahnarztpraxis|Arztpraxis|"
             r"Physiotherapie|Apotheke|Stadtwerke|Spedition|Brauerei|Maschinenfabrik|Fabrik|Logistikzentrum|Pflegedienst|"
             r"Pflegeheim|Altenheim|Seniorenstift|Seniorenheim|Grundschule|Gesamtschule|Realschule|Gymnasium|Schule|"
             r"Hochschule|Universität|Softwarehaus|Metallbau|Elektro|Dachbau|Bauunternehmen|Baugesellschaft|"
             r"Kanzlei|Rechtsanwaltskanzlei|Steuerbüro|Steuerberatung|Ingenieurbüro|Architekturbüro|Malerbetrieb|"
             r"Schreinerei|Tischlerei|Zimmerei|Friseursalon|Salon|Restaurant|Gasthaus|Hotel|Supermarkt|Markt|"
             r"Stadtverwaltung|Gemeindeverwaltung|Landratsamt|Rathaus|Firma|Fa\.|Gärtnerei|Druckerei|Reinigung|"
             r"Sanitätshaus|Optiker|Hörgeräte|Fahrschule|Taxiunternehmen|Reisebüro|Agentur|Handwerksbetrieb|Betrieb|"
             r"Werk|Lager|Logistik|Transporte|Bau|Holzbau|Gartenbau|Landschaftsbau|Pflege|Sozialstation|Diakonie|"
             r"Caritas|Lebenshilfe)")
_ORG_RE = re.compile(
    rf"(?:{_ORG_KOPF}|[{_GROSS}][\w&\-.'’]*)(?:[ \t]+(?:&|und|am|an[ \t]+der|im|in|für|zum|zur|der|des|"
    rf"{_RECHTSFORM}|[{_GROSS}][\w&\-.'’]*|\d{{1,4}})){{0,6}}")
_AG_ETIKETT_RE = re.compile(
    r"(?<![\wäöüß])(?i:(?:derzeitige[rn]?|jetzige[rn]?|aktuelle[rn]?|letzte[rn]?|früherer?)[ \t]+)?"
    r"(?:Arbeitgeber(?:in)?|Arbeitgeber(?:\(in\)|/in|/-in)|Dienstherr|Beschäftigungsbetrieb|Ausbildungsbetrieb|"
    r"Arbeitsstelle|Beschäftigungsstelle|Dienststelle|Employer|Firma[ \t]+des[ \t]+Arbeitgebers|"
    r"Name[ \t]+des[ \t]+Arbeitgebers)(?![\wäöüß])(?:[ \t]*:[ \t]*|\t+[ \t]*)")
_AG_PROSA_RE = re.compile(r"(?<![\wäöüß])(?:bei|beim)[ \t]+(?:(?:der|dem|den|die|einer|einem)[ \t]+)?")
_AG_VERB_RE = re.compile(
    r"(?<![\wäöüß])(?i:arbeitet|arbeitete|arbeiten|tätig|beschäftigt|angestellt|eingestellt|mitarbeiter(?:in)?|"
    r"angestellte[rn]?|beschäftigte[rn]?|ausbildung|lehre|praktikum|gekündigt|arbeitsverhältnis|arbeitgeber|"
    r"dienstverhältnis|beschäftigungsverhältnis)(?![\wäöüß])")


_ABKUERZUNG_PUNKT = {"Gebr.", "Inh.", "Co.", "Fa.", "St.", "Dr.", "Prof.", "Ing.", "Kfm.", "Nachf.", "Gesch."}


def _org_wert(text: str, pos: int, etikett: bool):
    m = _ORG_RE.match(text, pos)
    if not m:
        return None
    s, e = _rstrip_stelle(text, m.start(), m.end())
    # nicht über das Zellen-/Zeilenende hinaus
    e = min(e, _zelle_ende(text, s, 120))
    # nicht über ein Satzende hinaus ("… Versicherungs-AG. Ihr Vertrag"): ein Wort mit Schlusspunkt, das keine
    # Abkürzung ist, beendet die Organisation
    for t in re.finditer(r"\S+", text[s:e]):
        wort = t.group(0)
        if wort.endswith(".") and len(wort) > 4 and wort not in _ABKUERZUNG_PUNKT \
                and not re.fullmatch(r"(?:\w\.){2,}", wort):
            e = s + t.end()
            break
    s, e = _rstrip_stelle(text, s, e)
    wert = text[s:e]
    if len(wert) < 3:
        return None
    woerter = wert.split()
    if not etikett:
        hat_form = re.search(rf"(?<![\w]){_RECHTSFORM}(?![\w])", wert) is not None
        hat_kopf = re.match(_ORG_KOPF + r"(?![\wäöüß])", wert) is not None
        if not (hat_form or hat_kopf) or len(woerter) < 2:
            return None
    try:
        if wissen.ist_allowlist(wert) or wissen.ist_allowlist(re.sub(rf"[ \t]+{_RECHTSFORM}$", "", wert)):
            return None                                   # Versicherer, Banken, Behörden bleiben stehen
    except Exception:
        pass
    return s, e


def arbeitgeber_stellen(text: str) -> list:
    """Arbeitgeber hinter "Arbeitgeber:" (beliebige Organisation) oder im Satz ("arbeitet als Zahnärztin bei der
    Bäckerei Hofmeister", "beschäftigt bei der Autohaus Lindner GmbH") – nur mit Rechtsform oder typischem
    Betriebswort. Versicherer, Banken und Behörden der Erlaubnisliste bleiben stehen."""
    if not text:
        return []
    aus = []
    for m in _AG_ETIKETT_RE.finditer(text):
        if re.search(r"/[ \t]*$", text[max(0, m.start() - 4):m.start()]):
            continue                                       # "Beruf / Arbeitgeber:" – unten getrennt behandelt
        w = _org_wert(text, m.end(), True)
        if w:
            aus.append(w)
    for m in _AG_PROSA_RE.finditer(text):
        satz_anfang = max(text.rfind(".", 0, m.start() - 1), text.rfind("\n\n", 0, m.start()), m.start() - 120)
        if not _AG_VERB_RE.search(text[max(0, satz_anfang):m.start()]):
            continue
        w = _org_wert(text, m.end(), False)
        if w:
            aus.append(w)
    # "Beruf / Arbeitgeber: Polier, Esposito Bau GmbH": zweiter Teil ist der Arbeitgeber
    for m in _BERUF_ETIKETT_RE.finditer(text):
        if m.group("ag") and "arbeitgeber" in m.group("ag").lower():
            ende = _zelle_ende(text, m.end(), 120)
            komma = text.find(",", m.end(), ende)
            if komma > 0:
                w = _org_wert(text, komma + 1 + (len(text[komma + 1:ende]) - len(text[komma + 1:ende].lstrip())),
                              True)
                if w:
                    aus.append(w)
    return _vereinigen(aus)


# Scan mit einer Spalte aus Feldnamen: "6 ⇥⇥ Beruf" allein in seiner Zeile, der Wert rechts daneben in einer eigenen
# Zeile derselben Höhe – so liest die Texterkennung Formulare mit Kästchen um die Werte (Nachprüfung A s01: "6 ⇥⇥ Beruf"
# | "Hufschmiedin selbständig"); auf der Textebene stehen Etikett und Wert in einer Zeile (berufe_stellen)
_BERUF_ALLEIN_RE = re.compile(
    r"(?m)^[ \t]*(?:\d{1,2}(?:\.\d{1,2})*[.)]?[ \t]+)?(?P<etikett>(?i:(?:ausgeübte[rn]?|derzeitige[rn]?|jetzige[rn]?|"
    r"erlernte[rn]?|aktuelle[rn]?)[ \t]+)?(?:Beruf|Berufsbezeichnung|berufliche[ \t]+Tätigkeit))[ \t]*:?[ \t]*$")


# Ausfüllhinweis statt eines Werts rechts neben dem Feldnamen ("Kaufmann reicht nicht, bitte genau", "Angestellte bitte
# Arbeitgeber nennen", "z. B. Dachdecker")
_AUSFUELLHINWEIS_RE = re.compile(r"(?i)(?<![\wäöüß])(?:bitte|nennen|angeben|eintragen|ankreuzen|reicht|genau|"
                                 r"z\.[ \t]?b\.|zum[ \t]+beispiel|beispiel\w{0,2}|etwa|nicht|kein\w{0,2}|ggf\.|"
                                 r"falls|wenn)(?![\wäöüß])")


class _Stelle:
    """Anfang eines Feldnamens für struktur._zelle_rechts_daneben (braucht nur .start)."""
    __slots__ = ("start",)

    def __init__(self, start: int):
        self.start = start


def beruf_rechts_daneben(dok) -> list:
    """(start, ende) im Dokumenttext: ein Beruf der Wissensbasis am Anfang der Zelle rechts neben einem Beruf-Etikett,
    das allein in seiner OCR-Zeile steht (höchstens eine Feldnummer davor). Nur auf gescannten Zeilen; auf der
    Textebene stehen Etikett und Wert in einer Zeile."""
    from . import struktur
    aus = []
    berufe = wissen.index("berufe")
    for nr, seite in enumerate(dok.seiten):
        text = seite.text
        if "eruf" not in text or berufe is None:
            continue
        lg = None
        kandidaten = []
        for m in _BERUF_ALLEIN_RE.finditer(text):
            lg = lg or struktur.lage(seite)
            zelle = lg.zelle_bei(m.start("etikett"))
            if zelle is None or not lg.zeilen_ocr.get(zelle.zeile):
                continue
            z = struktur._zelle_rechts_daneben(lg, _Stelle(m.start("etikett")))
            if z is None or not lg.zeilen_ocr.get(z.zeile):
                continue
            inhalt = text[z.start:z.ende]
            # "Kaufmann reicht nicht, bitte genau" (Abnahme 2 A2-08)
            kandidaten.append((z, inhalt, len(inhalt.split()) > 5 or bool(_AUSFUELLHINWEIS_RE.search(inhalt))))
        # Hinweisspalte: steht in derselben Spalte rechts neben einem anderen Beruf-Feld ein Ausfüllhinweis, sind
        # auch die übrigen Zellen dieser Spalte Hinweise ("Landwirt mit Fläche in Hektar" unter "Arzt bitte
        # Fachrichtung angeben"; ein eingetragener Wert steht näher am Feldnamen, im Kästchen)
        hinweis_x = [z.x0 for z, _, hinweis in kandidaten if hinweis]
        for z, inhalt, hinweis in kandidaten:
            if hinweis or any(abs(z.x0 - x) <= 12 for x in hinweis_x):
                continue
            vorn = len(inhalt) - len(inhalt.lstrip())
            treffer = [v for v in berufe.finde(inhalt) if v.start == vorn]
            if treffer:
                v = max(treffer, key=lambda v: v.ende)
                aus.append((dok.global_(nr, z.start + v.start), dok.global_(nr, z.start + v.ende)))
    return aus


@detektor("wissen.beruf", {"beruf"}, ALLE_PROFILE)
def beruf(dok, kontext):
    """Beruf bei Personen (Etikett oder Satz; auf Scans auch rechts neben dem Feldnamen)."""
    return [Treffer(s, e, "beruf", "wissen.beruf", 0.6) for s, e in berufe_stellen(dok.text) + beruf_rechts_daneben(dok)]


@detektor("org.arbeitgeber", {"arbeitgeber"}, ALLE_PROFILE)
def arbeitgeber(dok, kontext):
    """Arbeitgeber bei Personen (Etikett oder Satz); Erlaubnisliste bleibt stehen."""
    return [Treffer(s, e, "arbeitgeber", "org.arbeitgeber", 0.6) for s, e in arbeitgeber_stellen(dok.text)]


# ======================================================================
# Orte ohne PLZ
# ======================================================================
_ORTSNAME = (rf"(?:(?:Bad|St\.|Sankt|Groß|Klein|Neu|Alt|Hohen|Ober|Unter|Nieder)[ \t]+)?[{_GROSS}][{_KLEIN}]+"
             rf"(?:-[{_GROSS}][{_KLEIN}]+){{0,3}}"
             rf"(?:[ \t]+(?:am|an[ \t]+der|im|ob[ \t]+der|bei|in[ \t]+der|v\.[ \t]?d\.|a\.[ \t]?d\.|i\.[ \t]?d\.|"
             rf"vor[ \t]+der)[ \t]+[{_GROSS}][{_KLEIN}]+(?:[ \t]+[{_GROSS}][{_KLEIN}]+)?)?"
             rf"(?:[ \t]*\([{_GROSS}][{_KLEIN}]+\))?")
_DATUM_KURZ = r"\d{1,2}\.[ \t]?(?:\d{1,2}\.|[A-ZÄÖÜa-zäöü]{3,9}\.?)[ \t]?(?:19|20)?\d{2}"
_ORT_JUNK = "[ \\t'\"‚‘’|.:;=_\\-]{0,4}"           # OCR-Reste vor dem Ort ("' Bremerhaven, 17.08.2025")
_ORT_DATUM_RE = re.compile(rf"(?:^|(?<=\t)|(?<=[ ]{{2}})|(?<=\d{{2}}[ ])){_ORT_JUNK}({_ORTSNAME})[ \t]*,[ \t]*"
                           rf"(?:den[ \t]+|am[ \t]+|im[ \t]+)?{_DATUM_KURZ}(?!\d)", re.MULTILINE)
_ORT_ETIKETT_RE = re.compile(
    rf"(?<![\wäöüß])(?:Geburtsort|Wohnort|Wohnsitz|Geburtsstadt|Ort|Stadt|Gemeinde|Heimatort)"
    rf"(?:[ \t]*/[ \t]*(?:Land|Staat|Kreis))?(?![\wäöüß])[ \t]*(?::[ \t]*|\t+[ \t]*)({_ORTSNAME})(?![\wäöüß])")
_ORT_SATZ_RE = re.compile(rf"(?<![\wäöüß])(?:geboren|geb\.|wohnhaft|wohnt|lebt|aufgewachsen|ansässig)[ \t]+"
                          rf"(?:(?:am[ \t]+{_DATUM_KURZ}[ \t]+)?in|in)[ \t]+({_ORTSNAME})(?![\wäöüß])")
_KEIN_ORT = {"datum", "stand", "ort", "unterschrift", "montag", "dienstag", "mittwoch", "donnerstag", "freitag",
             "samstag", "sonntag", "januar", "februar", "märz", "april", "mai", "juni", "juli", "august",
             "september", "oktober", "november", "dezember", "rechnung", "antrag", "hinweis", "beginn", "ende",
             "ablauf", "gültig", "heute", "kündigung", "vertrag", "schreiben", "mitteilung", "eingang", "ausgang",
             "druck", "gedruckt", "erstellt", "geändert", "angelegt", "ausgestellt", "vom", "seit", "bis", "ab",
             "zahlung", "fällig", "termin", "frist", "stichtag", "unfall", "schaden", "schadentag", "geboren",
             "zugang", "versand", "einzug", "lastschrift", "abbuchung", "zahlbar", "beitrag", "ausgabe", "seite",
             "bescheid", "hamburg-mannheimer", "nachtrag", "änderung", "stornierung", "vorgang", "bearbeitet",
             "geprüft", "freigegeben", "gesendet", "empfangen", "versandt", "ausgefertigt", "unterschrieben",
             "im", "am", "in", "und", "der", "die", "das",
             # Präpositionen am Feldanfang ("Ort: Zum Stögerbauer", "Ort: Hinter der Scheune") sind kein Ortsname
             "zum", "zur", "beim", "bei", "vor", "hinter", "neben", "unter", "über", "ueber", "an", "auf", "ins",
             "ans", "nach", "aus", "gegenüber", "gegenueber", "zwischen", "von", "mit"}


def _ort_ok(name: str) -> bool:
    erstes = name.split()[0].strip(".,").casefold()
    return erstes not in _KEIN_ORT and name.casefold() not in _KEIN_ORT and len(name) >= 3


_FIRMA_RE = re.compile(rf"(?<![\w]){_RECHTSFORM}(?![\w])|(?<![\wäöüß])(?:\w*[Vv]ersicherung(?:en|s-?AG)?|Versicherer|Bank|"
                       r"Sparkasse|\w*[Kk]asse|Rentenversicherung|Amt|Gericht|Behörde|Finanzamt|Agentur|Klinikum|"
                       r"Krankenhaus|Universität|Hochschule|Stadtverwaltung|Landratsamt|Postfach)(?![\wäöüß])")


def _ort_schluessel(name: str) -> str:
    return " ".join(name.replace("-", " ").casefold().split())


def _firmenorte(text: str) -> set:
    """Orte, die nur in Firmenanschriften vorkommen (Briefkopf/Fußzeile des Versicherers: Zeile mit Rechtsform,
    Versicherungs-/Bankwort oder Erlaubnislisten-Namen in der Anschrift oder bis zu zwei Zeilen davor)."""
    firma, person = set(), set()
    for s, e in muster.finde_plz_ort_stellen(text):
        stadt = _ort_schluessel(re.sub(r"^\D*\d{4,5}\s*", "", text[s:e]))
        if not stadt:
            continue
        a = s
        for _ in range(3):
            a = text.rfind("\n", 0, max(0, a - 1))
            if a < 0:
                a = 0
                break
        z = text.find("\n", e)
        block = text[a:z if z >= 0 else len(text)]
        ist_firma = bool(_FIRMA_RE.search(block))
        if not ist_firma:
            try:
                ist_firma = bool(wissen.index("versicherer_und_organisationen").finde(block))
            except Exception:  # pragma: no cover
                ist_firma = False
        (firma if ist_firma else person).add(stadt)
    return firma - person


def orte_stellen(text: str) -> list:
    """Orte ohne PLZ: Ort-Datum-Zeilen ("St. Ingbert, 03.04.2025", auch zweispaltig hinter einem Tabulator),
    Ort/Wohnort/Geburtsort hinter einem Etikett und "geboren in X", "wohnhaft in X". Ort-Datum-Zeilen mit dem Ort
    einer Firmenanschrift (Briefdatum des Versicherers: "Stuttgart, 14.03.2025") bleiben stehen."""
    if not text:
        return []
    aus = []
    firmenorte = None
    for m in _ORT_DATUM_RE.finditer(text):
        if not _ort_ok(m.group(1)):
            continue
        if firmenorte is None:
            firmenorte = _firmenorte(text)
        if _ort_schluessel(m.group(1)) in firmenorte:
            continue
        aus.append((m.start(1), m.end(1)))
    for regex in (_ORT_ETIKETT_RE, _ORT_SATZ_RE):
        for m in regex.finditer(text):
            if not _ort_ok(m.group(1)) or wissen.ist_allerweltswort(m.group(1).split()[0]):
                continue
            a, b = _zeilen_grenzen(text, m.start())
            zeile = text[a:b]
            if ":" not in text[m.start():m.start(1)] and zeile.count("\t\t") >= 2 and not any(
                    c.isdigit() for c in zeile):
                continue                                   # Kopfzeile einer Tabelle "PLZ / Ort ⇥ Sparte ⇥ …"
            aus.append((m.start(1), m.end(1)))
    return _vereinigen([_rstrip_stelle(text, s, e) for s, e in aus])


@detektor("ort", {"ort"}, ALLE_PROFILE)
def ort(dok, kontext):
    """Orte ohne PLZ in Ort-Datum-Zeilen, hinter Etiketten und als Geburts-/Wohnort im Satz."""
    return [Treffer(s, e, "ort", "wissen.ort", 0.6) for s, e in orte_stellen(dok.text)]


# ======================================================================
# Ausland
# ======================================================================
_CAP = rf"[{_GROSS}][{_KLEIN}{_GROSS}'’\-]+"
_STADT = rf"{_CAP}(?:[ \t]+(?:{_CAP}|\d{{1,2}}))?"
_AUSLAND_RE = re.compile(
    r"(?<![\w\-/])(?:"
    # Postleitzahl + Ort: NL "1016 GV Amsterdam", PL "00-590 Warszawa", CZ/SK "120 00 Praha 2"
    rf"\d{{4}}[ \t]?[A-Z]{{2}}[ \t]+{_STADT}"
    rf"|\d{{2}}-\d{{3}}[ \t]+{_STADT}"
    rf"|\d{{3}}[ \t]\d{{2}}[ \t]+{_STADT}"
    # Straßen: FR/BE/CH "12 rue de la Paix", "Rue du Rhône 42"
    rf"|(?:\d{{1,4}}(?:[ \t]?(?:bis|ter))?,?[ \t]+)?(?:[Rr]ue|[Aa]venue|[Bb]oulevard|Bd\.|[Pp]lace|[Cc]hemin|[Aa]llée|"
    rf"[Qq]uai|[Ii]mpasse)"
    rf"[ \t]+(?:(?:de[ \t]+la|de[ \t]+l'|du|des|de|d')[ \t]*)?{_CAP}(?:[ \t]+{_CAP}){{0,2}}(?:[ \t]+\d{{1,4}}[a-z]?)?"
    # IT "Via Roma 15", ES "Calle Mayor 8", PT "Rua Augusta 10"
    rf"|(?:Via|Viale|Piazza|Piazzale|Corso|Largo|Vicolo|Calle|Avenida|Avda\.|Plaza|Paseo|Carrer|Camino|Rua|Praça|"
    rf"Travessa)[ \t]+(?:(?:de[ \t]+la|de[ \t]+los|de[ \t]+las|del|de|da|do|dos|das|della|delle|dei)[ \t]+)?"
    rf"{_CAP}(?:[ \t]+{_CAP}){{0,2}},?[ \t]+\d{{1,4}}(?:[ \t]?[a-zA-Z](?![\w]))?"
    # PL "ul. Marszałkowska 10/12"
    rf"|(?:ul\.|ulica|al\.|aleja|pl\.|plac|os\.)[ \t]+{_CAP}(?:[ \t]+{_CAP})?[ \t]+\d{{1,4}}(?:/\d{{1,4}})?"
    # HU "Váci utca 21"
    rf"|{_CAP}[ \t]+(?:utca|út|tér|körút)[ \t]+\d{{1,4}}(?:/[A-Za-z0-9]{{1,4}})?"
    # NL "Prinsengracht 263", "Coolsingel 40"
    rf"|{_CAP}(?:straat|gracht|laan|plein|kade|singel|dijk|steeg)[ \t]+\d{{1,4}}(?:[ \t]?[a-zA-Z](?![\w]))?"
    # TR "Atatürk Cad. No: 12"
    rf"|{_CAP}[ \t]+(?:Cad\.|Caddesi|Sok\.|Sokak|Sk\.|Bulvarı|Blv\.)(?:[ \t]+No:?[ \t]*\d{{1,4}}(?:/\d{{1,4}})?)?"
    # DK/SE/NO "Østergade 12", "Storgatan 5"
    rf"|{_CAP}(?:vej|gade|gatan|vägen|veien|gata)[ \t]+\d{{1,4}}[a-zA-Z]?"
    # UK/IE "10 Downing Street"
    rf"|\d{{1,4}}[ \t]+{_CAP}(?:[ \t]+{_CAP})?[ \t]+(?:Street|Road|Avenue|Lane|Drive|Close|Square|Crescent|Terrace)"
    r")(?![\w])")
# Länderhinweis im Umkreis einer Anschrift (dieselbe Liste wie die Selbstkontrolle)
_LAND_RE = kennungsformen.LAND_RE
_KENNZEICHEN_ETIKETT_RE = re.compile(
    r"(?<![\wäöüß])(?i:amtl(?:iches|\.)?[ \t]+)?(?i:Kfz-?)?(?i:Kennzeichen|Kennz\.|Nummernschild|Plate)"
    r"(?:[ \t]*\((?P<land>[A-Z]{1,3})\))?(?:[ \t]+des[ \t]+\w+)?[ \t]*(?::[ \t]*|\t+[ \t]*)"
    r"(?P<wert>[A-Z0-9ÄÖÜ]{1,4}(?:[ \t\-·.][A-Z0-9ÄÖÜ]{1,6}){0,3})(?:[ \t]*\((?P<land2>[A-Z]{1,3})\))?(?![\w])")
_DEUTSCHES_KENNZEICHEN_RE = re.compile(r"[A-ZÄÖÜ]{1,3}[-\s][A-Z]{1,2}[ \t]?\d{1,4}[EH]?")


def ausland_stellen(text: str) -> list:
    """Ausländische Anschriften (Straße und PLZ+Ort typischer Nachbarländer) und ausländische Kennzeichen hinter
    einem Etikett ("Kennzeichen: 67-BDK-1", "LU 946067") bzw. mit Länderhinweis im Fließtext ("ein polnischer
    Sattelzug (Zugmaschine WGM 4471K)"). Runde 5: Straßen mit vorangestelltem Straßentyp ("Str. Memorandumului nr.
    27", "bul. Vitosha 15"), sechsstellige PLZ mit Länderhinweis ("400114 Cluj-Napoca, Rumänien") und vierstellige PLZ
    hinter einer Straße beliebiger Form bzw. mit einem Ort der Nachbarländer ("Seestrasse 12, 8002 Zürich", "aus 4040
    Linz") – dieselben Formen wie in der Selbstkontrolle (kennungsformen)."""
    if not text:
        return []
    aus = []
    for m in _AUSLAND_RE.finditer(text):
        wert = m.group(0)
        if re.fullmatch(r"\d{3}[ \t]\d{2}[ \t]+.*", wert) and not _LAND_RE.search(
                text[max(0, m.start() - 120):m.end() + 60]):
            continue                                       # "120 00 Praha" nur mit Länderhinweis
        aus.append((m.start(), m.end()))
    aus += kennungsformen.strassen_vorn(text)
    aus += kennungsformen.plz6_mit_land(text)
    # vierstellige PLZ (A, CH, LI, BE, DK, HU, LU, NO …) hinter einer ausländischen oder deutsch geformten Straße, vor
    # einer Straße in Klammern, mit Länderhinweis oder mit einem Ort der Nachbarländer (kennungsformen.plz4_ausland)
    strassen = list(aus) + muster.finde_strasse_stellen(text)
    for s, e in kennungsformen.plz4_ausland(text, strassen):
        stadt = re.sub(r"^\S*\d{4}[ \t]+", "", text[s:e])
        if stadt.split()[0].casefold() in _KEIN_ORT:
            continue
        aus.append((s, e))
    for m in _KENNZEICHEN_ETIKETT_RE.finditer(text):
        wert = m.group("wert")
        if not any(c.isdigit() for c in wert) or sum(c.isalnum() for c in wert) < 4:
            continue
        if _DEUTSCHES_KENNZEICHEN_RE.fullmatch(wert) and not (m.group("land") or m.group("land2")):
            continue                                       # deutsches Kennzeichen: Kategorie kfz
        sp = kennungsformen.kfz_wert(text, m.start("wert"), m.end("wert"))
        if sp is None:
            continue                                       # "Kennzeichen: 100 EUR": keine Kennzeichenform
        aus.append(sp)
    # ausländisches Kennzeichen im Fließtext direkt hinter einem Fahrzeugwort, mit Länderhinweis im Satz
    aus += [(s, e) for s, e, mit_land in kennungsformen.kennzeichen_im_satz(text) if mit_land]
    return _vereinigen(aus)


@detektor("international", {"international"}, ALLE_PROFILE)
def international(dok, kontext):
    """Ausländische Anschriften und Kennzeichen (Telefonnummern mit +Vorwahl erkennt muster.telefon)."""
    return [Treffer(s, e, "international", "international", 0.65) for s, e in ausland_stellen(dok.text)]


# ======================================================================
# Geburtsdaten ohne Stichwort
# ======================================================================
_DATUM_RE = re.compile(r"(?<![\d.])\d{1,2}\.[ \t]?\d{1,2}\.[ \t]?(?:19|20)?\d{2}(?![\d])"
                       r"|(?<![\d.])\d{1,2}\.[ \t]?(?:Januar|Februar|März|April|Mai|Juni|Juli|August|September|"
                       r"Oktober|November|Dezember|Jan\.|Feb\.|Mrz\.|Apr\.|Jun\.|Jul\.|Aug\.|Sep\.|Okt\.|Nov\.|Dez\.)"
                       r"[ \t]?(?:19|20)\d{2}(?!\d)")
_NAME_VOR_RE = re.compile(rf"((?:{_WORT_GROSS})(?:[ \t]+(?:von|van|de|der|den|zu|vom)?[ \t]*{_WORT_GROSS}){{1,3}})"
                          r"[ \t]*(?:,|\*|\()[ \t]*$")
# nur am Wortanfang (sonst auf einer Zeile aus Tausenden "Ab-Ab-…" an jeder Stelle neu, quadratisch – L3)
_ALTER_RE = re.compile(rf"(?<![{_KLEIN}{_GROSS}'’\-])((?:{_WORT_GROSS})(?:[ \t]+{_WORT_GROSS}){{1,3}})[ \t]*"
                       rf"(?:\([ \t]*(\d{{1,3}})"
                       r"(?:[ \t]*(?:J\.|Jahre|Jahren|jährig))?[ \t]*\)|,[ \t]*(\d{1,3})[ \t]+(?:Jahre|J\.)(?:[ \t]+alt)?"
                       r"(?=[,.;\n]))")
_VERTRAGSDATUM_RE = re.compile(
    r"(?i:beginn|ablauf|stand|datum|vom|ab|seit|bis|gültig|fällig|rechnung|zahlung|termin|frist|eingang|"
    r"schreiben|kündigung|unterschrift|antrag|policierung|zugang|versicherungsbeginn|laufzeit|ende|abschluss|"
    r"änderung|erstellt|gedruckt|druck|schadentag|unfalltag|schaden|unfall|geschehen|ausgestellt|erteilt|"
    r"heute|am|den|zum|per|vertrag|police|leistung|auszahlung|überweisung|buchung|stichtag)(?![\wäöüß])")


# Name direkt vor dem Datum: "Vorname Nachname," / "Nachname, Vorname," / "Name (" / "Name *" / "Name ⇥"
# (Familien-/Versichertenkontext, personenkontext.py)
_FAMILIE_NAME_RE = re.compile(
    rf"(?P<name>(?:{_WORT_GROSS},[ \t]*)?{_WORT_GROSS}(?:[ \t]+(?:(?:von|van|de|der|den|zu|vom)[ \t]+)?{_WORT_GROSS})"
    r"{0,2})(?:[ \t]*(?:,|\(|\*)[ \t]*|[ \t]*\t[ \t]*|[ \t]+[-–][ \t]+)$")


def _familien_name(name: str, listeneintrag: bool = False, kinderliste: bool = False) -> bool:
    """Kann `name` ("Liv Ostermeier", "Brenner, Lina", "Ben") eine Person sein: keine Allerwelts-, Etikett- oder
    Rollenwörter, mindestens ein Vor- oder Nachname der Wissensbasis (ein einzelnes Wort: ein eindeutiger Vorname –
    am Anfang eines Listeneintrags unter "Kinder:" auch ein mehrdeutiger: "Max, 05.09.2016", Gegenprüfung LK-13)?"""
    woerter = [w for w in re.split(r"[ \t,]+", name) if w and w[0].isupper()]
    if not woerter or len(woerter) > 3:
        return False
    if kinderliste and len(woerter) == 1 and len(name.split()) == 1:
        # Listeneintrag direkt unter "Kinder:": auch ein Vorname, der ein Monat, ein Ort oder unbekannt ist ("- Juni,
        # 30.06.2022", "Paris, 02.02.2011", "Dakota, 2019"; Nachprüfung NP-06, Ü-NP-17) – nicht "Aschaffenburg,
        # 10.07.2025" über der Unterschrift (personenkontext.kinderliste_direkt)
        return personenkontext.kinderlisten_vorname(woerter[0], wissen)
    for w in woerter:
        if wissen.ist_allerweltswort(w) or personenkontext.FAMILIE_RE.fullmatch(w) or wissen.ist_anrede_titel(w) \
                or wissen.ist_allowlist(w) or wissen.index("etiketten_person").eintrag_fuer(w) is not None:
            return False
    if len(woerter) == 1:
        return wissen.ist_vorname(woerter[0]) and (listeneintrag or not wissen.ist_vorname_mehrdeutig(woerter[0]))
    return any(wissen.ist_vorname(w) or wissen.ist_nachname(w) for w in woerter)


def _ist_name(teile: str) -> bool:
    """Mindestens zwei großgeschriebene Wörter, keines ist ein Allerweltswort, und entweder ein Wort ist ein
    eindeutiger Vor-/Nachname der Wissensbasis oder das erste ein (auch mehrdeutiger) Vorname ("Max Mustermann")."""
    woerter = [w for w in re.split(r"[ \t]+", teile) if w and w[0].isupper()]
    if len(woerter) < 2:
        return False
    if any(wissen.ist_allerweltswort(w) for w in woerter):
        return False
    if wissen.ist_vorname(woerter[0]):
        return True
    return any((wissen.ist_vorname(w) and not wissen.ist_vorname_mehrdeutig(w))
               or (wissen.ist_nachname(w) and not wissen.ist_mehrdeutig(w)) for w in woerter)


def _jahre_her(datum: str):
    teile = muster._datum_zerlegen(datum)
    if not teile:
        return None
    t, mo, j = teile
    try:
        d = datetime.date(j, mo, t)
    except ValueError:
        return None
    return (datetime.date.today() - d).days / 365.25


def geburt_ohne_stichwort(text: str, alle: bool = False, namen: list | None = None) -> list:
    """[(start, ende, sicherheit)]: Datum direkt hinter einem Namen ("Max Mustermann, 02.09.61") mit plausiblem
    Geburtsjahr (mindestens 10 Jahre her – ein Unterschriftsdatum ist jünger), Alter hinter einem Namen
    ("Anna Berg (54)"); mit alle=True (Schutzstufe „maximal“) jedes Datum, das mindestens 14 Jahre zurückliegt
    und nicht hinter Vertragsvokabular steht. In `namen` (falls übergeben) die Namen der Listeneinträge unter
    "Kinder:" (start, ende) – auch ein Vorname, den sonst keine Regel kennt ("- Juni, 30.06.2022")."""
    if not text:
        return []
    aus = []
    for m in _DATUM_RE.finditer(text):
        datum = m.group(0)
        if not muster.geburtsdatum_plausibel(datum):
            continue
        jahre = _jahre_her(datum)
        if jahre is None:
            continue
        a = text.rfind("\n", 0, m.start()) + 1
        davor = text[a:m.start()]
        n = _NAME_VOR_RE.search(davor)
        f = _FAMILIE_NAME_RE.search(davor)
        name_start = (f.start("name") if f else n.start(1) if n else len(davor))
        if personenkontext.behandlungsdatum(davor[:name_start], text, m.end()):
            continue                    # "Dr. Ute Kranzfelder, 03.11.2012: Meniskusoperation" – ein Behandlungsdatum
        if n and jahre >= 10 and _ist_name(n.group(1)) and not _VERTRAGSDATUM_RE.search(davor[n.end(1):]):
            aus.append((m.start(), m.end(), 0.65))
            continue
        # Familien-/Versichertenkontext: das Datum direkt an einem Namen ist ein Geburtsdatum in jedem Alter ("Kind 2:
        # Bastian Leutgeb, 30.06.2018", "Kinder: Ben (02.05.2019)", "Brenner, Lina, 05.05.2019", Kinderliste mit
        # Tabstopps unter "Kinder:") – in einer Liste unter einer Überschrift nur ohne Betrag in der Zeile
        listeneintrag = f is not None and not davor[:f.start("name")].strip(" \t-–•*·")
        kinderliste = listeneintrag and personenkontext.kinderliste_direkt(text, a)
        if f and _familien_name(f.group("name"), listeneintrag, kinderliste) \
                and personenkontext.familien_kontext(text, a, a + f.start("name")):
            gleiche_zeile = personenkontext.familien_rolle_in_zeile(text, a, a + f.start("name"))
            zeile_ende = text.find("\n", m.end())
            zeile = text[a:len(text) if zeile_ende < 0 else zeile_ende]
            if gleiche_zeile or not personenkontext.BETRAG_IN_ZEILE_RE.search(zeile):
                aus.append((m.start(), m.end(), 0.6))
                if namen is not None and kinderliste:
                    namen.append((a + f.start("name"), a + f.start("name") + len(f.group("name").rstrip(" ,\t"))))
                continue
        if alle and jahre >= 14:
            fenster = text[max(a, m.start() - 40):m.start()]
            satz = re.search(r"[.!?;][ \t]+(?=[^.!?;]*$)", fenster)
            if satz:
                fenster = fenster[satz.end():]                 # nur der eigene Satz zählt
            if not _VERTRAGSDATUM_RE.search(fenster):
                aus.append((m.start(), m.end(), 0.45))
    for m in _ALTER_RE.finditer(text):
        alter = m.group(2) or m.group(3)
        if alter and 0 < int(alter) <= 110 and _ist_name(m.group(1)):
            g = 2 if m.group(2) else 3
            aus.append((m.start(g), m.end(g), 0.55))
    return aus


@detektor("wissen.geburt", {"geburt", "namen"}, ALLE_PROFILE)
def geburt(dok, kontext):
    """Geburtsdaten ohne Stichwort in Personenkontext; in „maximal“ alle plausiblen Geburtsdaten. Dazu die Vornamen
    der Listeneinträge unter "Kinder:" ("- Juni, 30.06.2022")."""
    alle = muster.option(kontext.profil, "alle_geburtsdaten")
    namen: list = []
    aus = [Treffer(s, e, "geburt", "wissen.geburt", si) for s, e, si in geburt_ohne_stichwort(dok.text, alle, namen)]
    return aus + [Treffer(s, e, "namen", "wissen.geburt", 0.6) for s, e in namen]


# ----------------------------------------------------------------------
# klassisch.py hängt für jede Kategorie mit Text-Funktion einen Muster-Detektor ein; für die Wissens-Kategorien
# liefern die Detektoren dieses Moduls die Stellen (sonst würde jeder Fundtext an allen Ganzwort-Stellen gesucht)
# ----------------------------------------------------------------------
for _k in ("beruf", "arbeitgeber", "diagnose", "medikament", "ort", "international"):
    entfernen(f"muster.{_k}")
