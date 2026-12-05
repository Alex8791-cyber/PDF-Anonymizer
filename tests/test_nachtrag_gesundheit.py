"""Nachtrag der Gegenprüfung, Strang Gesundheitsdaten (zweite Gegenprobe „Über“: GU-07 bis GU-11, GT-06, Nebenbefund
NB-ORGAN-DO-ANTRAG).

Maßstab: nur verschärfen – gegenüber dad88a5 und 4925503 ist jeder Kandidat mindestens so geschützt; gegen
Über-Schwärzung nur „schwärzen → melden“ (in „Hoch“ angeboten mit Art.-9-Prüfgrund der Ausgabe, „Maximal“ schwärzt).
GU-07  Ein Code in Klammern ist nur mit Gesundheitskontext ein Diagnoseschlüssel (ICD-/Diagnose-Etikett, Etikettbereich,
       Diagnosebegriff direkt davor, Gesundheitswort in Zeile oder Fenster) oder in voller Form mit Nachkommastelle
       („(J06.9)“); sonst angeboten. Dieselbe geprüfte Erkennung gilt in der Zeilenregel und hinter einem Begriff: eine
       Tarifzeile mit „(T30)“ macht ihre Fachbegriffe nicht sicher.
GU-08  Der Fragetext einer Gesundheitsfrage wird nur gemeldet, wenn die Antwort in derselben Zeile/Zelle eindeutig
       „nein“ ist (Text oder beschriftetes, in der Textebene angekreuztes Kästchen, ohne Erläuterung) oder bei einem
       leeren Vordruck ohne Person; bei „ja“ und bei Kästchen im Scan bleibt er geschwärzt, bei fehlender oder
       unklarer Antwort zählt der Zusammenhang wie ohne Frage (im Zweifel geschwärzt). Nachbesserung 11, Runde 1
       (V-A10-02): auch bei „nein“ nur ohne Person im Dokument; im Antrag einer genannten Person geschwärzt wie auf
       dad88a5 (offene Maklerfrage GU-08: schützende Voreinstellung).
GU-09  Angeboten werden nur reine Leistungsaufzählungen (· oder –) im Briefkopf einer Praxis oder Klinik;
       Behandlerzeilen und Praxisnamen, die die Behandlungsart verraten, bleiben geschwärzt.
GU-11  Die Meldungen „Präposition + Artikel“ und „beim/vom/zum“ bleiben ohne KI gemeldet; nur die KI darf sie nach
       Nr. 7 entlasten (geschlossene Liste ki.KI_MEHRDEUTIG).
GT-06  CHANGELOG und Beschreibung von „Maximal“ geben Nr. 2 richtig wieder.
NB     Organ-Etiketten ohne Pflichtangabe (D&O-Antrag, Schadenmeldung) machen keine Organe lesbar.
Alle Namen, Nummern, Diagnosen, Firmen und Anschriften sind frei erfunden."""

from pathlib import Path

import pytest

from anonymisierer import analyse, auftrag, ki, muster
from anonymisierer.analyse import analysiere_text
from anonymisierer.detektoren import wissen_kontext as wk
from anonymisierer.restrisiko import pruefe_text
from anonymisierer.seitenmodell import dokument_aus_text
from conftest import braucht_modell
from test_gegenpruefung_ki import lms  # noqa: F401 (Fixture: nachgebautes LM Studio)

WURZEL = Path(__file__).resolve().parents[1]
ALLE = {k for k, _, _, _, an in muster.KATEGORIEN}
GRUND_PRAEPOSITION = "möglicher Familienname hinter Präposition und Artikel"
GRUND_HOF = "möglicher Hausname hinter beim/vom/zum"


# ----------------------------------------------------------------------
# Hilfsfunktionen
# ----------------------------------------------------------------------
def _aktive(profil):
    if profil == "hoch":
        return auftrag.standard_kategorien()
    return auftrag.stufe_kategorien(auftrag.PROFILE, profil, ALLE)


def _funde(text, profil="hoch"):
    return analysiere_text(text, _aktive(profil), [], [], profil=profil)


def _zustand_in(funde, wert) -> str:
    """„geschwaerzt“ (eine angehakte Stelle enthält den Wert), „angeboten“ (nur abgewählt angeboten) oder „frei“."""
    if any(wert in (st.get("text") or "") for f in funde for st in f["stellen"] if st.get("an", True)):
        return "geschwaerzt"
    if any(wert in (st.get("text") or "") for f in funde for st in f["stellen"] if not st.get("an", True)):
        return "angeboten"
    return "frei"


def _zustand(text, wert, profil="hoch") -> str:
    return _zustand_in(_funde(text, profil), wert)


def _art9_pruefgrund(funde) -> bool:
    """Bekommt die Ausgabe den Prüfgrund „Gesundheitsdaten … nicht geschwärzt – lesbar“ (Auftrag der Oberfläche)?"""
    zustaende = [auftrag.zustand_aus_stellen(f["stellen"]) for f in funde]
    return bool(auftrag.auftrag_bauen({"funde": funde}, zustaende, True)["art9_abgewaehlt"])


def _angeboten_mit_grund(text, werte):
    """Jeder Wert in „Hoch“ angeboten (nicht geschwärzt, nicht frei) mit Art.-9-Prüfgrund, in „Maximal“ geschwärzt."""
    funde = _funde(text)
    for wert in werte:
        assert _zustand_in(funde, wert) == "angeboten", (wert, [(f["kategorie"], f["text"], f.get("hinweis"))
                                                                for f in funde])
        assert _zustand(text, wert, "maximal") == "geschwaerzt", wert
    assert _art9_pruefgrund(funde)


def _geschwaerzt(text, werte):
    funde = _funde(text)
    for wert in werte:
        assert _zustand_in(funde, wert) == "geschwaerzt", (wert, [(f["kategorie"], f["text"], f.get("hinweis"))
                                                                  for f in funde])


# ----------------------------------------------------------------------
# GU-07: Codes in Klammern
# ----------------------------------------------------------------------
CODES_OHNE_KONTEXT = [
    # Gegenprobe icd_klammer_pruefer, gu07_codes und E2E g07a–c: Baureihe, Gerät, Störung, Raum, Tarif, Objekt
    ("Fahrzeug: BMW 320d Touring (G21), Erstzulassung 03/2021, Kilometerstand 48.200", "G21"),
    ("Vorschaden am BMW 118i (F40): Delle an der Heckklappe, Reparatur 1.240 EUR", "F40"),
    ("Die Wärmepumpe zeigte die Störung (E45), der Kundendienst kommt am Montag.", "E45"),
    ("Gestohlen wurde ein Fernseher Samsung QE65 (Q80), Kaufpreis 1.199 EUR, Rechnung liegt bei.", "Q80"),
    ("Wasserschaden im Besprechungsraum (B12) des Erdgeschosses, Trocknung beauftragt.", "B12"),
    ("Ihr Tarif Komfort (T30) erstattet Brillen bis 300 EUR.", "T30"),
    ("Objektbeschreibung Betriebsgebäude\nHalle (H12) mit Brandmeldeanlage, Büro (B07) im "
     "Obergeschoss\nLagerplatz (A30) unbewacht, Zaunhöhe 2,20 m", "H12"),
]

CODES_OHNE_KONTEXT_MOEGLICHER_NAME = [
    # Nachbesserung 11, Runde 5 (V-TW5-03): ein Wort, das nicht positiv kein Name ist – „Kratzer“ (Familienname der
    # Wissensbasis), „Gewerbepark“, „Sprinkleranlage“, „Außenlager“ (Bestimmungswort nicht im Wortschatz) –, kann eine
    # Person nennen: geschwärzt (vorher angeboten; Schutz steigt, wie dad88a5). Belegte Fassungen oben bleiben angeboten.
    ("Vorschaden am BMW 118i (F40): Kratzer an der Heckklappe, Reparatur 1.240 EUR", "F40"),
    ("Objektbeschreibung Betriebsgebäude Gewerbepark Süd\nHalle (H12) mit Sprinkleranlage, Büro (B07) im "
     "Obergeschoss\nAußenlager (A30) unbewacht, Zaunhöhe 2,20 m", "H12"),
]

CODES_OHNE_KONTEXT_MIT_PERSON = [
    # Nachbesserung 11, Runde 4 (V-TW4-03): dieselben Sachcodes mit Person im Dokument – geschwärzt wie auf dad88a5 (G1)
    ("Kfz-Versicherung – Fahrzeugwechsel zum 01.01.2027\nVersicherungsnehmerin: Rosalie Hinterstoisser, Kirchplatz 3, "
     "83607 Holzkirchen\nNeues Fahrzeug: BMW X5 xDrive30d (G05), Erstzulassung 06/2023", "G05"),
    ("Schadenmeldung Hausrat – Überspannung nach Blitzschlag\nVersicherungsnehmer: Ottmar Schwaighofer\n"
     "Betroffen: Kühlschrank Liebherr (K22) und Waschmaschine Bosch (W46).", "W46"),
    ("Sehr geehrter Herr Vogelsang,\nIhr BMW 320d Touring (G21) ist ab 01.01.2027 in Typklasse 18 eingestuft.", "G21"),
]


@pytest.mark.parametrize("text, code", CODES_OHNE_KONTEXT)
def test_gu07_code_ohne_gesundheitskontext_angeboten(text, code):
    _angeboten_mit_grund(text, [code])


@pytest.mark.parametrize("text, code", CODES_OHNE_KONTEXT_MIT_PERSON)
def test_gu07_code_ohne_gesundheitskontext_bei_person_geschwaerzt(text, code):
    _geschwaerzt(text, [code])


@pytest.mark.parametrize("text, code", CODES_OHNE_KONTEXT_MOEGLICHER_NAME)
def test_gu07_code_ohne_gesundheitskontext_bei_moeglichem_namen_geschwaerzt(text, code):
    _geschwaerzt(text, [code])


@pytest.mark.parametrize("text, code", [
    # Gegenprobe: echte Codes mit Kontext (Etikett, Etikettbereich, Gesundheitsdokument, Begriff davor)
    ("Diagnose: Lumbago (M54) seit 03/2026, Patientin arbeitsunfähig bis 30.11.2026.", "M54"),
    ("Befund: Hypertonie (I10); Patient Herr Brunnhuber, geb. 12.03.1958", "I10"),
    ("Arbeitsunfähigkeitsbescheinigung: Frau Kerstin Obermaier, (J06.9), voraussichtlich bis 04.12.2026", "J06.9"),
    ("Generalisierte Angststörung (F41.1), Erstdiagnose 2025", "F41.1"),
    # volle Form mit Nachkommastelle ohne jedes weitere Gesundheitswort (bis e0344a6 nur angeboten)
    ("Kostenübernahme für Herrn Brandl (J06.9) bis zum 04.12.2026", "J06.9"),
    ("Vermerk zum Vorgang 2026-118: (M54.5)", "M54.5"),
    # Diagnosebegriff direkt davor, auch mit Seite oder Verlauf dazwischen
    ("Lumbago links (M54) seit dem Umzug im Mai", "M54"),
    # Gesundheitswort nicht in der Zeile, aber im Fenster davor (bis e0344a6 nur angeboten)
    ("Befundbericht\nKniegelenk rechts (M17)", "M17"),
    ("Arbeitsunfähigkeitsbescheinigung\nVersicherte: Eva Lorch\nErstbescheinigung (M54)", "M54"),
])
def test_gu07_code_mit_gesundheitskontext_geschwaerzt(text, code):
    _geschwaerzt(text, [code])


TARIF_MIT_CODES = ("Leistungsübersicht Zahnzusatztarif\n"
                   "Tarif DentaKomfort (T30): Zahnersatz 80 %, Implantat 70 %, Wurzelbehandlung 100 %\n"
                   "Tarif DentaBasis (T10): Zahnersatz 50 %")
BAUSTEIN_MIT_CODE = ("Leistungsübersicht Krankenzusatz\n"
                     "Baustein Ambulant (A20): Heilpraktiker 80 %, Psychotherapie 20 Sitzungen, Brillen 300 EUR")


@pytest.mark.parametrize("text, werte", [
    (TARIF_MIT_CODES, ["T30", "T10", "Zahnersatz", "Implantat", "Wurzelbehandlung"]),
    (BAUSTEIN_MIT_CODE, ["A20", "Psychotherapie"]),
    # derselbe Tarif als Satz: der Code steht hinter dem Begriff (bis e0344a6 machte „icd_folgt“ ihn sicher)
    ("Leistungsübersicht Zahnzusatztarif\nZahnersatz und Implantate erstattet der Tarif DentaKomfort (T30) zu 80 %.",
     ["Zahnersatz", "T30"]),
])
def test_gu07_tarifzeile_mit_code_macht_fachbegriffe_nicht_sicher(text, werte):
    """Gegenprobe GU-07 (4): ohne den Code werden die Begriffe nur angeboten (Nr. 2) – mit „(T30)“ in der Zeile
    schwärzte dad88a5 sie (Zeilenregel und „icd_folgt“ ohne Prüfung des Codes)."""
    _angeboten_mit_grund(text, werte)
    ohne_code = text.replace(" (T30)", "").replace(" (T10)", "").replace(" (A20)", "")
    _angeboten_mit_grund(ohne_code, [w for w in werte if w not in ("T30", "T10", "A20")])


@pytest.mark.parametrize("text, werte", [
    # ein sicherer Code macht die Begriffe seiner Zeile weiter sicher (Zeilenregel)
    ("Leistungsabrechnung vom 12.11.2026\nHerr Quandel: Lumbago (M54), Physiotherapie 6 x 25,00 EUR",
     ["Lumbago", "M54", "Physiotherapie"]),
    ("Kniegelenksarthrose rechts, Kostenvoranschlag Physiotherapie (M17.1)", ["M17.1", "Physiotherapie"]),
    # dieselbe Tarifzeile in einem Dokument über eine Person und ihre Behandlung (Leistungsabrechnung)
    ("Leistungsabrechnung für Herrn Florian Aigner\nRechnung vom 03.11.2026\n"
     "Tarif DentaKomfort (T30): Zahnersatz 80 %, Implantat 70 %", ["Zahnersatz", "Implantat"]),
])
def test_gu07_gegenproben_sicherer_code_und_persoenliches_dokument(text, werte):
    _geschwaerzt(text, werte)


# ----------------------------------------------------------------------
# GU-08: Fragetexte von Gesundheitsfragen
# ----------------------------------------------------------------------
B01_NEIN_TAB = (
    "Antrag auf Berufsunfähigkeitsversicherung\nZu versichernde Person: Theresa Wimbauer, geb. 14.09.1990\n"
    "Gesundheitsfragen\n"
    "1. Wurden Sie in den letzten 5 Jahren wegen Krankheiten des Herzens oder Kreislaufs (z. B. "
    "Herzrhythmusstörungen, Herzinsuffizienz, Bluthochdruck) untersucht, beraten oder behandelt?\t\tnein\n"
    "2. Bestehen oder bestanden in den letzten 10 Jahren Erkrankungen der Wirbelsäule (z. B. Bandscheibenvorfall, "
    "Skoliose) oder Rheuma?\t\tnein\n"
    "3. Wurden Sie in den letzten 10 Jahren wegen psychischer Erkrankungen (z. B. Depression, Essstörung, "
    "Alkoholabhängigkeit) behandelt?\t\tnein\n"
    "4. Leiden Sie an Migräne, Epilepsie, Tinnitus oder Morbus Crohn?\t\tnein\n"
    "5. Wurde bei Ihnen eine HIV-Infektion festgestellt?\t\tnein")
B02_KAESTCHEN = (
    "Antrag Krankenzusatzversicherung Zahn\nVersicherte Person: Leonhard Strasser, geb. 02.02.1984\n"
    "Fehlen Zähne, die noch nicht ersetzt sind?   ☐ ja   ☒ nein\n"
    "Ist eine Wurzelbehandlung, Parodontosebehandlung oder ein Implantat angeraten oder geplant?   ☐ ja   ☒ nein\n"
    "Tragen Sie eine Zahnspange oder ist eine kieferorthopädische Behandlung geplant?   ☐ ja   ☒ nein")
B03_ANTWORT_NEIN = (
    "Antrag Risikolebensversicherung\nVersicherte Person: Sabine Gruberbauer\n"
    "Leiden oder litten Sie in den letzten 5 Jahren an Diabetes, Asthma, Neurodermitis oder "
    "Schilddrüsenunterfunktion? Antwort: nein")
B04_JA = (
    "Antrag Berufsunfähigkeitsversicherung\nZu versichernde Person: Markus Haslbeck\n"
    "Leiden Sie an Migräne, Epilepsie oder Tinnitus?\t\tja\n"
    "Angaben zu Frage 4: Migräne seit 2019, ambulant behandelt durch den Hausarzt, beschwerdefrei seit 2024.")
B05_VORDRUCK = (
    "Gesundheitsfragen (Vordruck)\n"
    "Leiden Sie an Migräne, Epilepsie, Tinnitus oder Morbus Crohn?\t\t☐ ja ☐ nein\n"
    "Bestehen Erkrankungen der Wirbelsäule (z. B. Bandscheibenvorfall, Skoliose) oder Rheuma?\t\t☐ ja ☐ nein")
G08C_GEMISCHT = (
    "Antrag Risikolebensversicherung – Gesundheitsangaben\nVersicherte Person: Markus Haslbeck, geb. 08.08.1979\n"
    "Leiden Sie an Asthma oder Neurodermitis?  Antwort: nein\nLeiden Sie an Diabetes oder Gicht?  Antwort: ja\n"
    "Erläuterung: Gicht seit 2021, Allopurinol 300 mg täglich")


_WERTE_B01 = ["Herzrhythmusstörungen", "Herzinsuffizienz", "Bluthochdruck", "Bandscheibenvorfall", "Skoliose", "Rheuma",
              "Depression", "Essstörung", "Alkoholabhängigkeit", "Epilepsie", "Tinnitus", "Morbus Crohn",
              "HIV-Infektion"]
_WERTE_B02 = ["Wurzelbehandlung", "Parodontosebehandlung", "Implantat", "Zahnspange", "kieferorthopädische Behandlung"]
_WERTE_B03 = ["Asthma", "Neurodermitis", "Schilddrüsenunterfunktion"]


@pytest.mark.parametrize("text, werte", [
    # Nachbesserung 11, Runde 1 (V-A10-02): eindeutiges „nein“ im Antrag einer genannten Person – geschwärzt wie auf
    # dad88a5 (bis 679aaea als GU-08-Tausch angeboten); ohne Person angeboten (Gegenprobe unten)
    (B01_NEIN_TAB, _WERTE_B01),
    (B02_KAESTCHEN, _WERTE_B02),
    (B03_ANTWORT_NEIN, _WERTE_B03),
    (G08C_GEMISCHT, ["Asthma", "Neurodermitis"]),
])
def test_gu08_fragetext_bei_eindeutigem_nein_mit_person_geschwaerzt(text, werte):
    _geschwaerzt(text, werte)


@pytest.mark.parametrize("text, werte", [
    # Gegenprobe zu V-A10-02: dieselben Anträge ohne Personenzeile – eindeutiges „nein“ bleibt angeboten
    (B01_NEIN_TAB.replace("Zu versichernde Person: Theresa Wimbauer, geb. 14.09.1990\n", ""), _WERTE_B01),
    # Kästchen in der Textebene: ☐ ja ☒ nein (bis e0344a6 als „ja ☒“ gelesen und geschwärzt); Kopfzeile ohne „Zahn“
    # (Namensfund, Nachbesserung 11, Runde 3: test_gu08_kaestchen_ohne_personenzeile_mit_namensfund_geschwaerzt)
    (B02_KAESTCHEN.replace("Versicherte Person: Leonhard Strasser, geb. 02.02.1984\n", "")
     .replace("Antrag Krankenzusatzversicherung Zahn", "Antrag Zahnzusatzversicherung"), _WERTE_B02),
    (B03_ANTWORT_NEIN.replace("Versicherte Person: Sabine Gruberbauer\n", ""), _WERTE_B03),
    (G08C_GEMISCHT.replace("Versicherte Person: Markus Haslbeck, geb. 08.08.1979\n", ""), ["Asthma", "Neurodermitis"]),
    # leerer Vordruck ohne Person (bis e0344a6 machte „Leiden“ die Begriffe sicher)
    (B05_VORDRUCK, ["Migräne", "Epilepsie", "Tinnitus", "Morbus Crohn", "Bandscheibenvorfall", "Skoliose", "Rheuma"]),
])
def test_gu08_fragetext_bei_eindeutigem_nein_ohne_person_oder_leerem_vordruck_angeboten(text, werte):
    assert not any(p in text for p in ("Wimbauer", "Strasser", "Gruberbauer", "Haslbeck"))
    _angeboten_mit_grund(text, werte)


def test_gu08_kaestchen_ohne_personenzeile_mit_namensfund_geschwaerzt():
    """Nachbesserung 11, Runde 3 (G1): Kopfzeile „Antrag Krankenzusatzversicherung Zahn“ – die Namenserkennung meldet
    „Zahn“ (auch ein Familienname) als Namen und schwärzt ihn; jeder Personenfund schließt „allgemein“ aus: die Begriffe
    werden geschwärzt (bis 5335c81 angeboten). Ohne Namensfund bleiben sie angeboten (oben)."""
    text = B02_KAESTCHEN.replace("Versicherte Person: Leonhard Strasser, geb. 02.02.1984\n", "")
    funde = _funde(text)
    assert any(f["kategorie"] == "namen" and f["text"] == "Zahn" for f in funde), [
        (f["kategorie"], f["text"]) for f in funde]
    _geschwaerzt(text, _WERTE_B02)


def test_gu08_gegenprobe_ja_ohne_person_bleibt_geschwaerzt():
    """Ohne Person bleibt die Antwort „ja“ mit ihrer Erläuterung geschwärzt."""
    text = G08C_GEMISCHT.replace("Versicherte Person: Markus Haslbeck, geb. 08.08.1979\n", "")
    _geschwaerzt(text, ["Diabetes", "Gicht", "Allopurinol"])


@pytest.mark.parametrize("text, werte", [
    (B04_JA, ["Migräne", "Epilepsie", "Tinnitus"]),
    (G08C_GEMISCHT, ["Diabetes", "Gicht", "Allopurinol"]),
    # derselbe Vordruck mit einer Person: keine Antwort – geschwärzt
    ("Name, Vorname: Gernreiter, Sophia\n" + B05_VORDRUCK, ["Migräne", "Epilepsie", "Tinnitus", "Bandscheibenvorfall"]),
])
def test_gu08_ja_und_vordruck_mit_person_bleiben_geschwaerzt(text, werte):
    _geschwaerzt(text, werte)


PERSON = "Antrag Krankheitskostenversicherung\nName, Vorname: Gernreiter, Sophia\n"


_NEIN_ZEILEN = [
    # eindeutig „nein“: Text allein, beschriftete Kästchen in beiden Reihenfolgen, Tabellenzellen
    "Leiden Sie an Tinnitus?  ☐ ja  ☒ nein",
    "Leiden Sie an Tinnitus?  ja ☐  nein ☒",
    "Leiden Sie an Tinnitus?  [ ] ja  [X] nein",
    "Leiden Sie an Tinnitus?  [X] Nein",
    "Leiden Sie an Tinnitus?  Nein.",
    "Tinnitus oder Hörsturz\t\t☐ ja\t\t☒ nein",
]


@pytest.mark.parametrize("zeile", _NEIN_ZEILEN)
def test_gu08_gegenprobe_eindeutiges_nein_ohne_person_angeboten(zeile):
    """Gegenprobe zu V-A10-02: ohne Person im Dokument bleibt der Fragetext bei eindeutigem „nein“ angeboten."""
    _angeboten_mit_grund("Antrag Krankheitskostenversicherung\n" + zeile, ["Tinnitus"])


@pytest.mark.parametrize("zeile, zustand", [
    # Nachbesserung 11, Runde 1 (V-A10-02): eindeutig „nein“ mit Person – geschwärzt wie auf dad88a5 (bis 679aaea
    # angeboten); die Tabellenzeile ohne Frage („Tinnitus oder Hörsturz“) bleibt angeboten (dad88a5: frei)
    ("Leiden Sie an Tinnitus?  ☐ ja  ☒ nein", "geschwaerzt"),
    ("Leiden Sie an Tinnitus?  ja ☐  nein ☒", "geschwaerzt"),
    ("Leiden Sie an Tinnitus?  [ ] ja  [X] nein", "geschwaerzt"),
    ("Leiden Sie an Tinnitus?  [X] Nein", "geschwaerzt"),
    ("Leiden Sie an Tinnitus?  Nein.", "geschwaerzt"),
    ("Tinnitus oder Hörsturz\t\t☐ ja\t\t☒ nein", "angeboten"),
    # „ja“, widersprüchlich, unbeschriftet, mit Erläuterung, Antwort nicht in derselben Zeile: geschwärzt
    ("Leiden Sie an Tinnitus?  ☒ ja  ☐ nein", "geschwaerzt"),
    ("Leiden Sie an Tinnitus?  ja ☒  nein ☐", "geschwaerzt"),
    ("Leiden Sie an Tinnitus?  ☒ ja  ☒ nein", "geschwaerzt"),
    ("Leiden Sie an Tinnitus?\t\t☐\t\t☒", "geschwaerzt"),
    ("Leiden Sie an Tinnitus?  nein, seit 2019 beschwerdefrei", "geschwaerzt"),
    ("Leiden Sie an Tinnitus?  nein\t\tsiehe Anlage", "geschwaerzt"),
    ("Leiden Sie an Tinnitus?  ☐ ja  ☒ nein (Hörsturz 2019)", "geschwaerzt"),
    ("Leiden Sie an Tinnitus?\nnein", "geschwaerzt"),
    ("Leiden Sie an Tinnitus?  ☐ ja  ☐ nein", "geschwaerzt"),
    ("Leiden Sie an Tinnitus?", "geschwaerzt"),
])
def test_gu08_antwort_in_derselben_zeile_entscheidet(zeile, zustand):
    text = PERSON + zeile
    assert _zustand(text, "Tinnitus") == zustand, _funde(text)


@pytest.mark.parametrize("text", [
    # Erläuterung in der Folgezeile, Verweis auf die Nummer der Frage
    PERSON + "4. Leiden Sie an Migräne oder Tinnitus?  nein\nErläuterung: nur einmal 2019 beim Hausarzt",
    PERSON + "4. Leiden Sie an Tinnitus?  nein\n5. Rauchen Sie?  nein\nAngaben zu Frage 4: einmalig 2019",
    PERSON + "4. Leiden Sie an Tinnitus?  nein\nWenn ja: seit wann?",
])
def test_gu08_nein_mit_erlaeuterung_bleibt_geschwaerzt(text):
    assert _zustand(text, "Tinnitus") == "geschwaerzt", _funde(text)


def test_gu08_andere_nummer_ohne_verweis_mit_person_geschwaerzt():
    """Nachbesserung 11, Runde 1 (V-A10-02): mit Person geschwärzt (bis 679aaea angeboten)."""
    text = PERSON + "4. Leiden Sie an Tinnitus?  nein\n5. Rauchen Sie?  ja\nAngaben zu Frage 5: 10 Zigaretten täglich"
    assert _zustand(text, "Tinnitus") == "geschwaerzt", _funde(text)


def test_gu08_gegenprobe_andere_nummer_ohne_verweis_ohne_person_bleibt_angeboten():
    text = ("Antrag Krankheitskostenversicherung\n4. Leiden Sie an Tinnitus?  nein\n5. Rauchen Sie?  ja\n"
            "Angaben zu Frage 5: 10 Zigaretten täglich")
    assert _zustand(text, "Tinnitus") == "angeboten", _funde(text)


@pytest.mark.parametrize("rest, scan, antwort", [
    ("  ☐ ja  ☒ nein", False, "nein"),
    ("  ja ☐  nein ☒", False, "nein"),
    ("  ☐ ja  ☒ nein", True, "ja"),            # Kästchen im Scan: keine sichere Lesung – wie „ja“ (geschwärzt)
    ("  [X] Nein", True, "ja"),
    ("  ja  nein", True, "ja"),                # Kästchen verloren, nur die Beschriftung gelesen
    ("  ☒ ja  ☐ nein", True, "ja"),
    ("  Antwort: nein", True, "nein"),         # Text allein zählt auch im Scan
    ("", True, None),                          # nichts gelesen ist im Scan kein leerer Vordruck
    ("", False, "leer"),
    ("  ☐ ja  ☐ nein", False, "leer"),
    ("  ☐ ja  ☐ nein", True, "ja"),
    ("\t\t☐\t\t☒", False, None),             # unbeschriftet: nicht eindeutig
    ("\t\t☒\t\t☐", False, "ja"),
    ("  nein, seit 2019 beschwerdefrei", False, None),
    ("  ja, seit 2019", False, "ja"),
])
def test_gu08_antwort_kaestchen_nur_in_der_textebene(rest, scan, antwort):
    assert wk._antwort(rest, scan) == antwort


@braucht_modell
def test_gu08_kaestchen_im_scan_bleiben_geschwaerzt(monkeypatch):
    """Dieselbe Zeile wie oben, aber als OCR-Text (Scan): das angekreuzte Nein-Kästchen zählt nicht – geschwärzt.
    Nachbesserung 11, Runde 1 (V-A10-02): mit Person ist schon die Textebene geschwärzt (bis 679aaea angeboten); ohne
    Person zeigt erst der Scan den Unterschied."""
    aktive = _aktive("hoch")
    for text, textebene in ((PERSON + "Leiden Sie an Tinnitus?  ☐ ja  ☒ nein", "geschwaerzt"),
                            ("Antrag Krankheitskostenversicherung\nLeiden Sie an Tinnitus?  ☐ ja  ☒ nein", "angeboten")):
        funde = analyse._analysiere_dokument(dokument_aus_text(text), aktive, [], [], profil="hoch", angebote=True)
        assert _zustand_in(funde, "Tinnitus") == textebene, (text, funde)
        with monkeypatch.context() as m:
            m.setattr(wk, "_ocr_bereiche", lambda dok: [(0, len(dok.text))])
            funde = analyse._analysiere_dokument(dokument_aus_text(text), aktive, [], [], profil="hoch", angebote=True)
        assert _zustand_in(funde, "Tinnitus") == "geschwaerzt", (text, funde)


# ----------------------------------------------------------------------
# GU-09: Briefkopf, Behandlerzeile, Praxisname
# ----------------------------------------------------------------------
G09A_PRAXIS_KOPF = ("Praxis Dr. med. Viktoria Ambrosch · Orthopädie · Osteopathie · Akupunktur\n"
                    "Marktplatz 3 · 83278 Traunstein\n\nÄrztliche Bescheinigung zur Vorlage beim Versicherer\n"
                    "Patientin: Hannelore Zwickl, geb. 04.05.1961\n"
                    "Die Patientin befindet sich seit 09/2026 in meiner Behandlung.\nTraunstein, 19.11.2026")


# Abnahme 10, A10-P03 (verschärft): die Aufzählung wird nur ohne Personenbezug im Dokument angeboten; in Attest,
# Bescheinigung und Bericht an einen genannten Patienten verrät sie seine Behandlung und wird geschwärzt (bis 0.9.1
# angeboten – die registrierten GU-09-Tausche mit Patient sind zurückgenommen)
@pytest.mark.parametrize("text, werte, zustand", [
    (G09A_PRAXIS_KOPF, ["Osteopathie", "Akupunktur"], "geschwaerzt"),
    ("Dr. med. Benedikt Ostermaier – Facharzt für Allgemeinmedizin – Chirotherapie – Sportmedizin\n"
     "Attest für Herrn Valentin Stöckl: arbeitsunfähig vom 10.11. bis 21.11.2026", ["Chirotherapie"], "geschwaerzt"),
    # Nachbesserung 11, Runde 1 (V-A10-02): der Briefkopf nennt den Arzt mit Namen – Personenbezug, geschwärzt wie auf
    # dad88a5 (offene Maklerfrage Praxis-Briefkopf: schützende Voreinstellung; bis 679aaea angeboten)
    ("Dr. med. Benedikt Ostermaier – Facharzt für Allgemeinmedizin – Chirotherapie – Akupunktur\n"
     "Bahnhofstraße 12, 83395 Freilassing\nSchadenmeldung Praxisinventarversicherung\n"
     "Einbruch in die Praxisräume am 12.11.2026, entwendet: Laptop, Ultraschallgerät, Kasse mit 340 EUR.",
     ["Chirotherapie", "Akupunktur"], "geschwaerzt"),
    # Gegenprobe: derselbe Briefkopf ohne Namen – angeboten
    ("Praxis für Allgemeinmedizin – Chirotherapie – Akupunktur\n"
     "Bahnhofstraße 12, 83395 Freilassing\nSchadenmeldung Praxisinventarversicherung\n"
     "Einbruch in die Praxisräume am 12.11.2026, entwendet: Laptop, Ultraschallgerät, Kasse mit 340 EUR.",
     ["Chirotherapie", "Akupunktur"], "angeboten"),
    ("Gemeinschaftspraxis Dr. Brandhuber\nManuelle Therapie · Chirotherapie\nPatient: Jaroslav Wendtland",
     ["Chirotherapie"], "geschwaerzt"),
])
def test_gu09_leistungsaufzaehlung_im_briefkopf_angeboten(text, werte, zustand):
    if zustand == "angeboten":
        _angeboten_mit_grund(text, werte)
    else:
        _geschwaerzt(text, werte)


@pytest.mark.parametrize("text, werte", [
    # Behandlerzeilen in Patientenberichten (Gegenprobe gu09_kopf B3, Differenztexte id 1562/1568, E2E g09b)
    ("Therapiebericht\nPatient: Jonas Eibl, geb. 30.01.2017\nBehandelnde Therapeutin: Mareike Sedlmair, Logopädie\n"
     "Therapeut: Quirin Hölzl, Ergotherapie", ["Logopädie", "Ergotherapie"]),
    ("Entlassungsbericht – Unfallversicherung, Krankenhaustagegeld\nPatientin: Irmgard Haslbeck\n"
     "Behandelnder Arzt: Dr. Klaus Brennauer, Unfallchirurgie\nTherapeutin: Lena Feuchtl, Ergotherapie\n"
     "Stationärer Aufenthalt vom 03.02.2025 bis 10.02.2025 (8 Tage)", ["Ergotherapie"]),
    ("Therapeutin: Lena Feuchtl, Ergotherapie", ["Ergotherapie"]),
    ("Bericht an die Unfallversicherung – Heilbehandlung\nVersicherte: Johanna Eibl, Schadennummer UV-2026-30417\n"
     "Behandelnder Arzt: Dr. Lorenz Wastlhuber, Chirurgie\nTherapeut: Quirin Hölzl, Ergotherapie\n"
     "Kostenübernahme für 10 Termine erbeten.", ["Ergotherapie"]),
    # Praxisname, der die Behandlungsart verrät (gu09_kopf B4) – auch mit Aufzählung dahinter
    ("Gemeinschaftspraxis für Psychotherapie und Psychiatrie\nDr. Anselm Kronawitter · Dipl.-Psych. Ruth Wagenhuber\n"
     "Terminbestätigung für Frau Elfriede Mooslechner", ["Psychotherapie"]),
    ("Praxis für Osteopathie und Physiotherapie Dr. Hanna Wiesmeier · Lymphdrainage\nPatient: Jonas Eibl",
     ["Osteopathie"]),
    ("Physiotherapie am Kirchplatz – Krankengymnastik · Manuelle Therapie · Lymphdrainage\n"
     "Kirchplatz 7, 84453 Mühldorf\nRechnung Nr. 2026-0817 für Herrn Florian Aigner\n"
     "6 x KG à 25,00 EUR = 150,00 EUR", ["Krankengymnastik"]),
    # Aufzählung unter der Personenzeile: kein Briefkopf
    ("Praxis Dr. med. Viktoria Ambrosch\nPatientin: Hannelore Zwickl\nOrthopädie · Osteopathie · Akupunktur",
     ["Osteopathie"]),
])
def test_gu09_behandlerzeile_und_praxisname_bleiben_geschwaerzt(text, werte):
    _geschwaerzt(text, werte)


@pytest.mark.parametrize("text, angeboten, geschwaerzt", [
    # Praxisname mit Bindestrich-Ergänzung: kein Aufzählungsglied („Physiotherapie- und …“), dahinter eine Aufzählung
    # (Abnahme 10, A10-P03, verschärft: mit Patient im Dokument auch die Aufzählung geschwärzt – die Trennerregel ohne
    # Patient prüft tests/test_n11_gesundheit_ui.py)
    ("Praxis Huber für Physiotherapie- und Ergotherapie · Lymphdrainage · Fango\nPatient: Jonas Eibl\n"
     "Behandlung seit 03/2026", [], ["Lymphdrainage", "Physiotherapie", "Ergotherapie"]),
    # Trenner „ - “ nur mit Leerzeichen auf beiden Seiten
    ("Praxis Dr. med. Ines Holzner - Osteopathie - Akupunktur\nPatientin: Hannelore Zwickl\nin meiner Behandlung",
     [], ["Osteopathie", "Akupunktur"]),
])
def test_gu09_aufzaehlungsglied_nur_mit_trennern(text, angeboten, geschwaerzt):
    funde = _funde(text)
    for wert in angeboten:
        assert _zustand_in(funde, wert) == "angeboten", (wert, funde)
    for wert in geschwaerzt:
        assert _zustand_in(funde, wert) == "geschwaerzt", (wert, funde)


@braucht_modell
def test_gu09_mittelpunkt_im_scan_als_doppelpunkt_gelesen(monkeypatch):
    """Die OCR liest den Mittelpunkt des Briefkopfs auch als „ : “ (E2E g09a, Scan 200 dpi): im Scan ist das ein
    Trenner der Aufzählung, in der Textebene nicht (dort bleibt der Begriff geschwärzt)."""
    text = ("Praxis Dr. med. Viktoria Ambrosch - Orthopädie : Osteopathie - Akupunktur\n"
            "Marktplatz 3 : 83278 Traunstein\n"
            "Ärztliche Bescheinigung zur Vorlage beim Versicherer\nPatientin: Hannelore Zwickl, geb. 04.05.1961\n"
            "Die Patientin befindet sich seit 09/2026 in meiner Behandlung.")
    aktive = _aktive("hoch")
    # Abnahme 10, A10-P03 (verschärft): die Bescheinigung nennt eine Patientin – Text und Scan geschwärzt (bis 0.9.1
    # im Scan angeboten); die Trennerregel ohne Patientin prüft tests/test_n11_gesundheit_ui.py
    funde = analyse._analysiere_dokument(dokument_aus_text(text), aktive, [], [], profil="hoch", angebote=True)
    assert _zustand_in(funde, "Osteopathie") == "geschwaerzt" and _zustand_in(funde, "Akupunktur") == "geschwaerzt"
    monkeypatch.setattr(wk, "_ocr_bereiche", lambda dok: [(0, len(dok.text))])
    funde = analyse._analysiere_dokument(dokument_aus_text(text), aktive, [], [], profil="hoch", angebote=True)
    assert _zustand_in(funde, "Osteopathie") == "geschwaerzt" and _zustand_in(funde, "Akupunktur") == "geschwaerzt"


# ----------------------------------------------------------------------
# GU-11: „Präposition + Artikel“ und „beim/vom/zum“ – ohne KI gemeldet, mit KI nach Nr. 7 entlastbar
# ----------------------------------------------------------------------
GU11_SAETZE = [
    ("Beim Hagelschauer am 22.06. wurde das Dachfenster beschädigt.", "Hagelschauer", GRUND_HOF),
    ("Beim Transport des Sofas wurde die Haustür beschädigt.", "Transport", GRUND_HOF),
    ("Beim Aushub wurde die Gasleitung beschädigt.", "Aushub", GRUND_HOF),
    ("Vom Kran fiel eine Palette und beschädigte das Vordach.", "Kran", GRUND_HOF),
    # Gegenproben der Gegenprüfung (A7-15, A7U-03): ohne KI nie „frei“
    ("Neben dem Waltig parkte der Lieferwagen.", "Waltig", GRUND_PRAEPOSITION),
    ("Laut dem Pfanzelt hat der Nachbar den Unfall verursacht.", "Pfanzelt", GRUND_PRAEPOSITION),
]


@pytest.mark.parametrize("satz, wort, grund", GU11_SAETZE)
def test_gu11_ohne_ki_gemeldet_mit_ki_nur_ueber_die_geschlossene_liste(satz, wort, grund):
    assert grund in ki.KI_MEHRDEUTIG                          # Nr. 7: die KI darf diese Klasse entlasten
    verdacht = [v for v in pruefe_text(satz, profil="hoch") if v.text == wort]
    assert [v.grund for v in verdacht] == [grund], pruefe_text(satz, profil="hoch")
    # Nachbesserung 11 (NR7-1, Schutz steigt): entlastbar ist nur ein Wort mit Alltags-, Sach-, Geräte-, Marken-, Tier-
    # oder Rollenbedeutung der Wissensbasis; diese Wörter haben keine („Waltig“, „Pfanzelt“ sind Familiennamen, die die
    # Wissensbasis nicht kennt) – die Stelle bleibt auch mit KI gemeldet (0.9.1: Klasse der KI, mit „nein“ entlastet)
    assert ki.mehrdeutigkeit(verdacht[0], satz, verdacht[0].start) is None


@pytest.mark.parametrize("satz, wort, grund", GU11_SAETZE[:2] + GU11_SAETZE[4:5])
def test_gu11_mit_ki_entfaellt_die_meldung_sichtbar(lms, satz, wort, grund):
    """0.9.1: mit KI (Urteil „nein“) entfiel die Meldung (als „KI: unbedenklich“ sichtbar). Nachbesserung 11 (NR7-1,
    Schutz steigt): diese Wörter haben keine Alltagsbedeutung der Wissensbasis – die Meldung bleibt auch mit KI; echt
    mehrdeutige Wörter („Beim Bauer …“) entlastet die KI weiter (tests/test_n11_ki.py)."""
    verdacht = [v for v in pruefe_text(satz, profil="hoch") if v.text == wort]
    bleibt, weg = ki.verdacht_filtern(verdacht, {verdacht[0].seite: satz})
    assert weg == [] and [v.text for v in bleibt] == [wort]


@pytest.mark.parametrize("satz, wort", [
    ("Beim Hagelschauer wurde Herrn Waltig das Dachfenster beschädigt.", "Waltig"),
    ("Laut Frau Pfanzelt hat der Nachbar den Unfall verursacht.", "Pfanzelt"),
])
def test_gu11_gegenprobe_name_mit_anrede_nie_entlastbar(satz, wort):
    verdacht = [v for v in pruefe_text(satz, profil="hoch") if v.text == wort]
    assert all(ki.mehrdeutigkeit(v, satz, v.start) is None for v in verdacht)


# ----------------------------------------------------------------------
# GT-06: CHANGELOG und Beschreibung von „Maximal“
# ----------------------------------------------------------------------
def test_gt06_changelog_und_maximal_geben_nr2_wieder():
    changelog = " ".join((WURZEL / "CHANGELOG.md").read_text(encoding="utf-8").split())
    assert "Diagnosen und Medikamente stehen nicht angehakt in der Fundliste" not in changelog
    assert ("Diagnosen und Medikamente sind angehakt und werden geschwärzt; nur allgemeine Fachbegriffe ohne "
            "Personenbezug stehen nicht angehakt in der Fundliste (⚕).") in changelog
    maximal = muster.PROFILE["maximal"]["beschreibung"]
    assert "Zusätzlich: Diagnosen, Medikamente," not in maximal
    assert "Zusätzlich: Konfession, Diagnosen, Medikamente ohne Personenbezug," in maximal
    # „Hoch“ schwärzt Diagnosen und Medikamente schon, „Maximal“ nur zusätzlich die allgemeinen Fachbegriffe
    assert muster.GESUNDHEIT <= muster.PROFILE["hoch"]["aktive"]
    text = "Leistungsübersicht Krankenzusatz\nPsychotherapie bis 20 Sitzungen je Kalenderjahr versichert."
    assert _zustand(text, "Psychotherapie") == "angeboten"
    assert _zustand(text, "Psychotherapie", "maximal") == "geschwaerzt"


# ----------------------------------------------------------------------
# NB-ORGAN-DO-ANTRAG: Organ-Etiketten ohne Pflichtangabe
# ----------------------------------------------------------------------
@braucht_modell
@pytest.mark.parametrize("text, namen", [
    ("Antrag auf Vermögensschaden-Haftpflichtversicherung für Organe (D&O)\n"
     "Versicherungsnehmerin: Beispiel Maschinenbau GmbH, Industriestraße 5, 70173 Stuttgart\n"
     "Versicherte Personen:\nGeschäftsführer: Dr. Konrad Pfeifer, Sabine Lindner\nAufsichtsrat: Helmut Brandstätter\n"
     "Gewünschte Versicherungssumme: 2.000.000 EUR\n", ["Pfeifer", "Lindner", "Brandstätter"]),
    ("Schadenmeldung Betriebshaftpflicht\nGeschädigte Firma: Lindner Bau GmbH\nVorstand: Wilfried Kastner\n"
     "Aufsichtsrat: Renate Obermüller\nSchadentag: 03.11.2026, Schadenort: Baustelle Lindenweg\n",
     ["Kastner", "Obermüller"]),
])
def test_nb_organ_etiketten_ohne_pflichtangabe_bleiben_geschwaerzt(text, namen):
    _geschwaerzt(text, namen)


@braucht_modell
def test_nb_gegenprobe_organe_in_den_pflichtangaben_lesbar():
    text = ("Mit freundlichen Grüßen\nIhre Beispiel Versicherung AG\n\n"
            "Beispiel Versicherung AG · Sitz München · Amtsgericht München HRB 123456 · "
            "Vorstand: Dr. Klaus Ebner (Vors.), Petra Haslinger · Aufsichtsrat: Georg Wimmer\n")
    for name in ("Ebner", "Haslinger", "Wimmer"):
        assert _zustand(text, name) == "angeboten", name


# ----------------------------------------------------------------------
# Laufzeit: die neuen Prüfungen wachsen linear (Verhältnis groß/klein, Schranke 2,0)
# ----------------------------------------------------------------------
def test_nachtrag_gesundheit_waechst_linear():
    import zeitmessung
    block = ("Leistungsübersicht Zahnzusatztarif\n"
             "Tarif DentaKomfort (T30): Zahnersatz 80 %, Implantat 70 %, Wurzelbehandlung 100 %\n"
             "4. Leiden Sie an Migräne oder Tinnitus?  ☐ ja  ☒ nein\n"
             "Herzinfarkt oder Schlaganfall\t\t☐ ja\t\t☒ nein\n"
             "Angaben zu Frage 4: keine\n"
             "Praxis Dr. med. Ines Holzner · Orthopädie · Osteopathie · Akupunktur\n"
             "Befund: Lumbago (M54) seit 03/2026, Fahrzeug BMW 320d Touring (G21)\n")
    klein, gross = block * 20, block * 160

    def lauf(text):
        return lambda: (wk._diagnosen_mit_art(text), wk._medikamente_mit_art(text))
    lauf(klein)()
    wachstum, _, zeit = zeitmessung.wachstum_messen(lauf(klein), lauf(gross), 8, wiederholungen=1, schranke=2.0)
    assert wachstum < 2.0, (wachstum, zeit)
