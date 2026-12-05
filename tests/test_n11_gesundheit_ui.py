"""Nachbesserung 11 (Version 0.9.2), Strang Gesundheitsdaten (Entscheidung Nr. 2) und Prüfgründe in der Oberfläche –
Befunde der Abnahme 10.

A10-P01  Ein Tarif-, Leistungs- oder Bedingungssatz ist nicht „allgemein“, wenn er einen Fall oder Bescheid einer Person
         beschreibt (beantragt, verordnet, Kostenzusage, Bescheid, wegen, infolge, Vorerkrankung, Leistungsausschluss …);
         der Hinweis „ohne … Bezug zu einer Person“ erscheint nie, wenn das Dokument eine Person nennt.
A10-P02  Ein Code in Klammern ist mit Person oder Abwesenheits-/Krankheitswort in Satz oder Zeile ein Diagnoseschlüssel –
         außer direkt hinter Marke/Modell oder Sach-/Ordnungswort.
A10-P03  Die Leistungsaufzählung im Briefkopf einer Praxis wird nur ohne Personenbezug im Dokument angeboten.
A10-P04  „nein“ ist nur eindeutig, wenn die nächste Zeile wieder eine Frage ist bzw. der Block endet und keine Bemerkung
         und kein Klammerzusatz den Begriff oder ein Zeit-, Arzt-, Behandlungs- oder Diagnosewort nennt.
A10-LK-01 Medikamente und Behandlungen in Abrechnung, Rezept, Heil- und Kostenplan einer genannten Person sind sicher.
A10-V01  Fachgebiete, Abkürzungen, Organ-Zusammensetzungen, gebeugte Mehrwort-Diagnosen, Laborwerte ohne Einheit, „hat
         Zucker“ mit Behandlung, Person hinter dem Begriff – mit nicht geheimen Gegenproben.
A10-UE-01/PA-01 Wortbildung nur an echter Wortfuge, Alltagswörter höchstens angeboten, Spanne nur das Wort.
A10-UE-02 Organnamen der Pflichtangaben sind kein Personenbezug für Nr. 2, auch wenn sie geschwärzt bleiben.
A10-LZ-01 tarif_code_klammer und frage_nein wachsen linear; die Zwischenspeicher ändern kein Ergebnis.
Alle Namen, Nummern, Diagnosen und Anschriften sind frei erfunden."""

import random
import re

import pytest

from anonymisierer import analyse, auftrag, muster
from anonymisierer.analyse import analysiere_text
from anonymisierer.detektoren import wissen_kontext as wk

ALLE = {k for k, _, _, _, an in muster.KATEGORIEN}
OHNE_BEZUG = "ohne Etikett „Diagnose:“, ICD-Code oder Bezug zu einer Person"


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
    """„geschwaerzt“ (eine angehakte Stelle enthält den Wert), „angeboten“ (nur abgewählt) oder „frei“."""
    if any(wert in (st.get("text") or "") for f in funde for st in f["stellen"] if st.get("an", True)):
        return "geschwaerzt"
    if any(wert in (st.get("text") or "") for f in funde for st in f["stellen"] if not st.get("an", True)):
        return "angeboten"
    return "frei"


def _zustand(text, wert, profil="hoch") -> str:
    return _zustand_in(_funde(text, profil), wert)


def _gesund(funde):
    return [(f["kategorie"], f["text"], [st.get("an", True) for st in f["stellen"]], f.get("hinweis"))
            for f in funde if f["kategorie"] in muster.GESUNDHEIT]


def _geschwaerzt(text, werte):
    funde = _funde(text)
    for wert in werte:
        assert _zustand_in(funde, wert) == "geschwaerzt", (wert, _gesund(funde))


def _angeboten(text, werte):
    funde = _funde(text)
    for wert in werte:
        assert _zustand_in(funde, wert) == "angeboten", (wert, _gesund(funde))
        assert _zustand(text, wert, "maximal") == "geschwaerzt", wert


# ----------------------------------------------------------------------
# A10-P01: Fall oder Bescheid einer Person ist kein allgemeiner Tarifsatz
# ----------------------------------------------------------------------
P01_FAELLE = [
    # Prüferfälle (Abnahme 10, n2_text) …
    ("Hanseatische Krankenversicherung AG\nLeistungsabteilung\n\nFrau\nDeniz Kaya\nLindenweg 7\n22041 Hamburg\n\n"
     "Kostenzusage vom 12.11.2026\n\nSehr geehrte Frau Kaya,\n"
     "für die beantragte Psychotherapie übernehmen wir die Kosten bis 50 Sitzungen je Kalenderjahr.\n",
     ["Psychotherapie"]),
    ("Sehr geehrter Herr Brettschneider,\n\nwir haben Ihre Unterlagen geprüft.\n"
     "Für die verordnete Physiotherapie erstatten wir 80 % der Kosten.\n"
     "Für die Lymphdrainage übernehmen wir die Kosten bis 600 EUR je Kalenderjahr.\n", ["Physiotherapie",
                                                                                   "Lymphdrainage"]),
    ("Ihr Antrag auf Kostenübernahme\nVersicherungsnehmer: Jonas Brettschneider\n\n"
     "Die stationäre Rehabilitation nach Hüftoperation ist versichert und wird zu 100 % erstattet.\n"
     "Die Anschlussheilbehandlung übernehmen wir bis 21 Tage je Kalenderjahr.\n",
     ["Hüftoperation", "Anschlussheilbehandlung"]),
    ("Sehr geehrte Frau Lindqvist,\n\nvielen Dank für Ihre Anfrage.\nHörgeräte erstatten wir bis 1.500 EUR je Ohr.\n"
     "Die Tinnitus-Retraining-Therapie ist mitversichert.\n", ["Tinnitus"]),
    ("Versicherungsschein Nr. KV-4471209\nVersicherungsnehmer: Deniz Kaya\n\nTarif AmbuPlus\n"
     "Leistungsausschluss wegen Vorerkrankung: Bandscheibenvorfall und dessen Folgen.\n", ["Bandscheibenvorfall"]),
    ("Tarifübersicht\nVN: KAYA DENIZ  Vers.-Nr. 44-1234567\n\n"
     "Leistungsausschluss wegen Vorerkrankung: Lumbalgie\n", ["Lumbalgie"]),
    ("Gruppenvertrag Huber Bau GmbH – Tarifübersicht\nMitarbeiter: Kaya / Personal-Nr. 0815\n\n"
     "Krankentagegeld ab dem 43. Tag, Leistungsausschluss wegen Vorerkrankung: Bandscheibenvorfall\n",
     ["Bandscheibenvorfall"]),
    ("Beihilfebescheid\nBeihilfeberechtigter: Malte Ohlendorf\n\n"
     "Aufwendungen für Psychotherapie sind beihilfefähig bis 50 Sitzungen je Kalenderjahr.\n", ["Psychotherapie"]),
    ("Sehr geehrter Herr Ohlendorf,\nfür Lena übernehmen wir die Ergotherapie wegen ADHS zu 80 %.\n",
     ["Ergotherapie", "ADHS"]),
    ("Sehr geehrter Herr Ohlendorf,\nwährend der Reha wegen Burnout zahlen wir Krankentagegeld bis 78 Wochen.\n",
     ["Burnout"]),
    # … und Abwandlungen (Gegenprüfung g_gesund, eigene)
    ("Sehr geehrter Herr Feldmann,\nfür die beantragte Ergotherapie übernehmen wir die Kosten zu 70 %.\n"
     "Mit freundlichen Grüßen\nIhre Krankenversicherung", ["Ergotherapie"]),
    ("Sehr geehrte Frau Albers,\nfür die verordnete Logopädie erstatten wir 80 % der Kosten.\nMit freundlichen Grüßen",
     ["Logopädie"]),
    ("Berufsunfähigkeitsversicherung\nVersicherte Person: Marco Lenz\nAusgeschlossen sind Leistungen infolge Migräne.",
     ["Migräne"]),
    ("Kostenzusage für Frau Hanna Seidel\nDie Psychotherapie wird bis 25 Sitzungen je Kalenderjahr übernommen.",
     ["Psychotherapie"]),
    ("Bewilligung\nVersicherte Person: Deniz Kaya\n"
     "Eine Mutter-Kind-Kur wegen Erschöpfungssyndrom wird übernommen; Zuzahlung 10 EUR je Tag.\n",
     ["Erschöpfungssyndrom"]),
    ("Sehr geehrte Frau Weinzierl,\naufgrund Ihrer Depression zahlen wir das Krankentagegeld ab dem 43. Tag.",
     ["Depression"]),
]


@pytest.mark.parametrize("text, werte", P01_FAELLE)
def test_p01_fall_oder_bescheid_einer_person_bleibt_geschwaerzt(text, werte):
    _geschwaerzt(text, werte)


@pytest.mark.parametrize("wert", ["Zahnersatz", "Wurzelbehandlung", "Psychotherapie"])
def test_p01_reine_tarifbeschreibung_an_person_geschwaerzt(wert):
    """Nachbesserung 11, Runde 1 (Torverletzung V-A10-01): auch die reine Tarifbeschreibung ohne Fall ist an eine
    genannte Person nicht „allgemein“ – geschwärzt wie auf dad88a5 (offene Maklerfrage GU-05: schützende
    Voreinstellung; bis 679aaea als GU-05-Tausch angeboten)."""
    text = ("Sehr geehrte Frau Wimmersberger,\nwie besprochen fasse ich die Leistungen Ihres neuen Tarifs zusammen:\n"
            "Ihr Tarif erstattet Zahnersatz zu 80 % der Rechnung.\n"
            "Zahnbehandlung und Wurzelbehandlung werden zu 100 % erstattet.\n"
            "Psychotherapie ist bis 20 Sitzungen je Kalenderjahr versichert.")
    funde = _funde(text)
    assert _zustand_in(funde, wert) == "geschwaerzt", _gesund(funde)
    fund = next(f for f in funde if f["kategorie"] in muster.GESUNDHEIT and wert in f["text"])
    assert OHNE_BEZUG not in (fund.get("hinweis") or ""), fund.get("hinweis")


def test_p01_meldung_ohne_bezug_nur_ohne_person():
    """Die Meldung GESUNDHEITSDATEN sagt „ohne erkennbaren Bezug zu einer Person“ nur, wenn keine Person im Dokument
    steht; mit Person fordert sie zur Prüfung auf."""
    meldungen = []
    analyse._analysiere("Leistungsübersicht Tarif VitalPlus\nErgotherapie wird bis 20 Sitzungen je Kalenderjahr zu "
                        "80 % erstattet.", _aktive("hoch"), [], [], profil="hoch", meldungen=meldungen)
    ohne = next(m["text"] for m in meldungen if m["code"] == "GESUNDHEITSDATEN")
    assert "ohne erkennbaren Bezug zu einer Person" in ohne
    meldungen = []
    analyse._analysiere("Sehr geehrte Frau Wimmersberger,\nIhr Tarif erstattet Zahnersatz zu 80 %.", _aktive("hoch"),
                        [], [], profil="hoch", meldungen=meldungen)
    mit = next(m["text"] for m in meldungen if m["code"] == "GESUNDHEITSDATEN")
    assert "ohne erkennbaren Bezug" not in mit and "nennt aber eine Person" in mit, mit


@pytest.mark.parametrize("text, wert", [
    # ohne Person bleibt die Tarif- und Bedingungsbeschreibung angeboten (registrierte Tausche GU-05/GU-06)
    ("Leistungsübersicht Tarif VitalPlus\nErgotherapie wird bis 20 Sitzungen je Kalenderjahr zu 80 % erstattet.",
     "Ergotherapie"),
    ("Produktinformationsblatt Krankentagegeld\nWas ist nicht versichert?\n"
     "- Arbeitsunfähigkeit während Mutterschutz und Schwangerschaft.", "Schwangerschaft"),
])
def test_p01_gegenprobe_ohne_person_angeboten(text, wert):
    _angeboten(text, [wert])
    fund = next(f for f in _funde(text) if wert in f["text"])
    assert OHNE_BEZUG in fund["hinweis"]


def test_p01_personenetikett_mit_wert_ist_person():
    """„VN: KAYA DENIZ“, „Mitarbeiter: Kaya“: das Dokument nennt eine Person (auch ohne erkannten Vor- und Nachnamen);
    ein leeres Feld zählt nicht."""
    assert wk._PERSONENETIKETT_RE.search("VN: KAYA DENIZ  Vers.-Nr. 44-1234567")
    assert wk._PERSONENETIKETT_RE.search("Mitarbeiter: Kaya / Personal-Nr. 0815")
    assert wk._PERSONENETIKETT_RE.search("Kontoinhaber Beitragseinzug: Ohlendorf, Malte")
    assert not wk._PERSONENETIKETT_RE.search("Versicherungsnehmer: ______")
    assert not wk._PERSONENETIKETT_RE.search("Ihr Kundenservice berät Sie gern")


# ----------------------------------------------------------------------
# A10-P02: Code in Klammern bei Person, Fehlzeit, Abwesenheit
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, werte", [
    ("Fehlzeitenübersicht 2026\nMitarbeiter: Deniz Kaya\n\nFehlzeit 03.02.–14.02. (F32)\nFehlzeit 10.06.–12.06. (J06)\n",
     ["F32", "J06"]),
    ("Sehr geehrter Herr Brettschneider,\nIhre Abwesenheit vom 3. bis 14. Februar (F43) haben wir erfasst.\n", ["F43"]),
    ("Schadenmeldung Krankentagegeld\nVersicherte Person: Mira Lindqvist\n"
     "Ausfallzeiten: 12 Tage (M54), 5 Tage (J20), 20 Tage (F33)\n", ["M54", "J20", "F33"]),
    ("Frau Kaya (F41) hat den Termin abgesagt.\n", ["F41"]),
    ("Frau Kaya: MS seit 2019 (G35)\n", ["G35", "MS"]),
    ("Mitarbeiterin: Sabine Roth\nFehlzeit 10.03.–21.03. (M54)", ["M54"]),
    ("Herr Tobias Engel (F32) kann am Montag nicht kommen.", ["F32"]),
    ("Abwesenheiten Januar\nKlaus Berger 03.01.–07.01. (J11)\nMarta Kovac 10.01.–12.01. (K52)", ["J11", "K52"]),
    ("Krankmeldung Herr Quirin Hölzl, arbeitsunfähig bis Freitag (S93)", ["S93"]),
    ("Reha vom 02.03. bis 23.03. (F43)", ["F43"]),
])
def test_p02_code_bei_person_oder_abwesenheit_bleibt_geschwaerzt(text, werte):
    _geschwaerzt(text, werte)


@pytest.mark.parametrize("text, code", [
    # registrierte GU-07-Tausche (Baureihe, Gerät, Raum, Tarif) – nur ohne Person im Dokument (Runde 4, V-TW4-03)
    ("Fahrzeug: BMW 320d Touring (G21), Erstzulassung 03/2021", "G21"),
    ("Lagerhalle (H03) und Werkstatt (H04) sind gegen Leitungswasser und Einbruchdiebstahl versichert.", "H03"),
    ("Der Geschirrspüler meldet den Fehlercode (E24), ein Techniker kommt.", "E24"),
    ("Ihr Tarif Komfort (T30) erstattet Brillen bis 300 EUR.", "T30"),
])
def test_p02_gegenprobe_sachcode_bleibt_angeboten(text, code):
    funde = _funde(text)
    assert _zustand_in(funde, code) in ("angeboten", "frei"), _gesund(funde)


def test_p02_sachcode_neben_moeglichem_namen_geschwaerzt():
    """Nachbesserung 11, Runde 5 (V-TW5-03): „Sturm“ und „Hagel“ sind auch Familiennamen der Wissensbasis und stehen
    nicht an einer Sachstelle – das Dokument kann eine Person nennen, der Code wird geschwärzt (vorher angeboten; Schutz
    steigt, wie dad88a5). Mit „Leitungswasser und Einbruchdiebstahl“ bleibt er angeboten (oben)."""
    text = "Lagerhalle (H03) und Werkstatt (H04) sind gegen Sturm und Hagel versichert."
    funde = _funde(text)
    assert _zustand_in(funde, "H03") == "geschwaerzt", _gesund(funde)


@pytest.mark.parametrize("text, code", [
    # Nachbesserung 11, Runde 4 (V-TW4-03): mit Person im Dokument bleibt der Code geschwärzt wie auf dad88a5 (G1),
    # auch direkt hinter Marke oder Sachwort
    ("Sehr geehrter Herr Vogelsang,\nIhr BMW 320d Touring (G21) ist ab 01.01.2027 in Typklasse 18 eingestuft.", "G21"),
    ("Herr Max Huber, Fahrzeug BMW X5 xDrive30d (G05), Erstzulassung 06/2023", "G05"),
    ("Mitarbeiter Deniz Kaya – Büro im Zimmer (B12) des Erdgeschosses", "B12"),
])
def test_p02_sachcode_bei_person_geschwaerzt(text, code):
    funde = _funde(text)
    assert _zustand_in(funde, code) == "geschwaerzt", _gesund(funde)


# ----------------------------------------------------------------------
# A10-P03: Briefkopf einer Praxis
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, werte", [
    ("Praxis Dr. med. Anna Weber · Psychiatrie · Psychotherapie · Suchtmedizin\nBahnhofstraße 3 · 80335 München\n\n"
     "Herrn\nMalte Ohlendorf\nRosenweg 4\n81245 München\n\nRechnung Nr. 2026-117 vom 03.11.2026\n"
     "Für die Behandlung im Oktober berechne ich 412,30 EUR.\n", ["Psychotherapie", "Psychiatrie", "Suchtmedizin"]),
    ("Praxis Dr. med. Jonas Kern · Psychiatrie · Psychotherapie\nFrau Ute Becker\nAhornweg 3\n12345 Musterstadt\n"
     "Rechnung Nr. 2025-118\nFür die Behandlung im September berechnen wir 120,00 EUR.", ["Psychotherapie"]),
    ("Gemeinschaftspraxis Lindner · Suchtmedizin · Allgemeinmedizin\nHerrn Paul Ott\nBirkenstraße 9\n"
     "54321 Beispielstadt\nIhr nächster Termin: 14.10. um 9 Uhr", ["Suchtmedizin"]),
    ("Zentrum für Seelische Gesundheit · Psychotherapie · Traumatherapie\nSehr geehrte Frau Marlene Vogt,\n"
     "anbei erhalten Sie Ihren Bericht.", ["Traumatherapie"]),
    ("Gemeinschaftspraxis für Innere Medizin\nOnkologie · Hämatologie · Palliativmedizin\n\n"
     "Frau\nDeniz Kaya\nLindenweg 7\n22041 Hamburg\n\nIhr nächster Termin: 14.12.2026, 9:30 Uhr\n",
     ["Onkologie", "Palliativmedizin"]),
    ("Kinderwunschzentrum Süd\nReproduktionsmedizin – Gynäkologische Endokrinologie – Andrologie\n\n"
     "Frau Mira Lindqvist\nSchulstraße 1\n70173 Stuttgart\n\nBehandlungsplan für den Zyklus Januar\n",
     ["Reproduktionsmedizin"]),
    ("Fachklinik am See\nSuchtmedizin · Entwöhnung · Psychosomatik\n\nAufnahmebestätigung\nPatient: Malte Ohlendorf\n"
     "Aufnahme am 02.01.2027\n", ["Suchtmedizin", "Entwöhnung"]),
])
def test_p03_briefkopf_im_schreiben_an_patienten_geschwaerzt(text, werte):
    _geschwaerzt(text, werte)


@pytest.mark.parametrize("text, werte", [
    ("Praxis Dr. med. Jonas Kern · Orthopädie · Akupunktur\nUnsere Sprechzeiten: Mo–Fr 8–12 Uhr", ["Akupunktur"]),
])
def test_p03_gegenprobe_briefkopf_ohne_personenbezug_angeboten(text, werte):
    _angeboten(text, werte)


# Nachbesserung 11, Runde 1 (Torverletzung V-A10-02): nennt das Dokument erkennbar eine Person (hier die Ärztin bzw.
# den Arzt mit vollem Namen), ist die Aufzählung im Briefkopf nie „allgemein“ – geschwärzt (offene Maklerfrage
# Praxis-Briefkopf: schützende Voreinstellung; bis 679aaea angeboten)
@pytest.mark.parametrize("text, werte", [
    ("Dr. med. Benedikt Ostermaier – Facharzt für Allgemeinmedizin – Chirotherapie – Akupunktur\n"
     "Bahnhofstraße 12, 83395 Freilassing\nSchadenmeldung Praxisinventarversicherung\n"
     "Einbruch in die Praxisräume am 12.11.2026, entwendet: Laptop, Ultraschallgerät, Kasse mit 340 EUR.",
     ["Chirotherapie", "Akupunktur"]),
    # Trennerregel ohne Patient (vorher in test_nachtrag_gesundheit mit Patient geprüft)
    ("Praxis Dr. med. Ines Holzner - Osteopathie - Akupunktur\nSchadenmeldung Inhaltsversicherung", ["Osteopathie",
                                                                                                   "Akupunktur"]),
])
def test_p03_briefkopf_mit_person_geschwaerzt(text, werte):
    _geschwaerzt(text, werte)


def test_p03_gegenprobe_trenner_ohne_patient():
    """Die Trennerregel der Aufzählung bleibt: „Physiotherapie- und Ergotherapie“ ist kein Glied (geschwärzt) – ohne
    Patient im Dokument. Nachbesserung 11, Runde 3 (G1): „Praxis Huber“ nennt eine Person (Namensfund „Huber“); jeder
    Personenfund schließt „allgemein“ aus, daher sind auch die Glieder hinter „·“ geschwärzt (bis 5335c81 angeboten).
    Ohne Namen („Praxis für …“) bleiben sie angeboten (tests/test_n11_nb3_gl.py)."""
    text = ("Praxis Huber für Physiotherapie- und Ergotherapie · Lymphdrainage · Fango\n"
            "Schadenmeldung Inhaltsversicherung: Wasserschaden im Behandlungsraum")
    funde = _funde(text)
    assert _zustand_in(funde, "Lymphdrainage") == "geschwaerzt", _gesund(funde)
    assert _zustand_in(funde, "Physiotherapie") == "geschwaerzt", _gesund(funde)


# ----------------------------------------------------------------------
# A10-P04: „nein“ mit Erläuterung
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, wert", [
    ("Antrag auf Krankenversicherung\nAntragsteller: Deniz Kaya\n\n3. Leiden Sie an Diabetes?  nein\n\n"
     "Bemerkungen des Vermittlers: Kunde hat seit 2019 einen Diabetes Typ 1, eingestellt.\n", "Diabetes"),
    ("Antrag – Gesundheitsangaben der zu versichernden Person Malte Ohlendorf\n"
     "Leiden Sie an Migräne? nein\nseit Mai 2024 in Behandlung bei Dr. Weber\n", "Migräne"),
    ("Gesundheitsangaben der zu versichernden Person Tobias Wendt\nLeiden Sie an Epilepsie? nein\n"
     "seit März 2023 in Behandlung bei Dr. Lang", "Epilepsie"),
    ("Gesundheitsfragen\nVersicherte Person: Klara Moos\nWurden Sie wegen Asthma behandelt? nein\nSonstiges\n"
     "Bemerkungen des Vermittlers: Kundin nutzt seit 2018 ein Spray", "Asthma"),
    ("Antrag Risikolebensversicherung\nZu versichernde Person: Felix Haas\nLeiden Sie an Diabetes? nein\n"
     "(Ausnahme: Schwangerschaftsdiabetes 2021, ausgeheilt)", "Diabetes"),
    # Abwandlungen: Bemerkung nennt nur den Begriff; Klammerzusatz weiter unten; Anmerkung mit Arztwort
    ("Gesundheitsfragen\nAntragstellerin: Lea Brunner\n1. Leiden Sie an Rheuma?  nein\n2. Rauchen Sie?  nein\n\n"
     "Bemerkung: Rheuma bei der Mutter", "Rheuma"),
    ("Gesundheitsfragen\nAntragsteller: Jonas Pfeiffer\n1. Leiden Sie an Gicht?  nein\n2. Leiden Sie an Asthma?  nein\n"
     "\n(Hausarzt informiert)", "Gicht"),
])
def test_p04_nein_mit_erlaeuterung_bleibt_geschwaerzt(text, wert):
    funde = _funde(text)
    assert _zustand_in(funde, wert) == "geschwaerzt", _gesund(funde)


@pytest.mark.parametrize("text, werte", [
    # registrierter GU-08-Tausch ohne Person: Fragen mit „nein“, die nächste Zeile ist wieder eine Frage oder das Ende
    ("Gesundheitsfragen\nLeiden Sie an Epilepsie? nein\nLeiden Sie an Asthma? nein", ["Epilepsie", "Asthma"]),
])
def test_p04_gegenprobe_eindeutiges_nein_bleibt_angeboten(text, werte):
    _angeboten(text, werte)


# Nachbesserung 11, Runde 1 (Torverletzung V-A10-02): mit einer Person im Dokument ist auch der Fragetext mit
# eindeutigem „nein“ nie „allgemein“ – geschwärzt wie auf dad88a5 (offene Maklerfrage GU-08: schützende
# Voreinstellung; bis 679aaea als GU-08-Tausch angeboten)
@pytest.mark.parametrize("text, werte", [
    ("Antrag Krankheitskostenversicherung\nName, Vorname: Gernreiter, Sophia\n"
     "4. Leiden Sie an Tinnitus?  nein\n5. Rauchen Sie?  ja\nAngaben zu Frage 5: 10 Zigaretten täglich", ["Tinnitus"]),
    ("Gesundheitsfragen\nAntragsteller: Jonas Brettschneider\n"
     "Herzrhythmusstörungen\t\t☐ ja\t\t☒ nein\nBluthochdruck\t\t☐ ja\t\t☒ nein\n", ["Herzrhythmusstörungen"]),
    # Ende des Frageblocks: Leerzeile, danach keine Erläuterung
    ("Gesundheitsfragen\nAntragstellerin: Lea Brunner\n1. Leiden Sie an Rheuma?  nein\n\nUnterschrift Antragstellerin",
     ["Rheuma"]),
])
def test_p04_eindeutiges_nein_mit_person_geschwaerzt(text, werte):
    _geschwaerzt(text, werte)


# ----------------------------------------------------------------------
# A10-LK-01: Abrechnung, Rezept, Heil- und Kostenplan einer genannten Person
# ----------------------------------------------------------------------
L01 = ("Leistungsabrechnung Krankenversicherung\n"
       "Versicherungsnehmer: Herr Rupert Haindl, Versicherungsnummer KV 4410 2290 18\n"
       "Abrechnung vom 15.11.2026 zu Ihrer Einreichung vom 02.11.2026\nRechnungssteller\t\tBetrag\t\tErstattung\n"
       "Dr. med. Agnes Steininger (Kardiologie)\t\t412,80 EUR\t\t412,80 EUR\n"
       "Apotheke am Dom (Bisoprolol)\t\t24,35 EUR\t\t24,35 EUR\n"
       "Erstattungsbetrag 437,15 EUR wird auf Ihr Konto überwiesen.")
L02 = ("Heil- und Kostenplan – Zahnärztliche Behandlung\n"
       "Patientin: Frau Waltraud Ertl, geb. 14.01.1969, Zusatzversicherung ZZ-55180\n"
       "Befund: 16 fehlt, 15 und 17 überkronungsbedürftig, Parodontitis generalisiert\n"
       "Geplante Leistungen: Brücke 15-17, zwei Implantate Regio 36/37, Knochenaufbau\n"
       "Voraussichtliche Kosten 7.840,00 EUR, Eigenanteil nach Tarif 1.568,00 EUR")


@pytest.mark.parametrize("text, werte", [
    (L01, ["Bisoprolol", "Kardiologie"]),
    (L02, ["Knochenaufbau", "Implantate", "Parodontitis"]),
    ("Rezept\nPatient: Herr Ludwig Brandl, geb. 01.02.1955\nPantoprazol\nIbuprofen", ["Pantoprazol", "Ibuprofen"]),
])
def test_lk01_abrechnung_rezept_hkp_einer_person_geschwaerzt(text, werte):
    _geschwaerzt(text, werte)
    assert not any(OHNE_BEZUG in str(f.get("hinweis")) for f in _funde(text)), _gesund(_funde(text))


# ----------------------------------------------------------------------
# A10-V01: Erkennungslücken
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, wert", [
    ("Berufsunfähigkeitsversicherung – Annahme mit Ausschluss\nVersicherte Person: Herr Malte Ohlendorf\n\n"
     "Nicht versichert ist eine Berufsunfähigkeit infolge psychischer Erkrankungen.\n", "psychischer Erkrankungen"),
    ("Kostenerstattung Krankenzusatzversicherung\nVersicherte: Frau Mira Lindqvist\n\n"
     "Leistung: Heilpraktiker-Behandlungen bis 1.000 EUR je Kalenderjahr\n", "Heilpraktiker-Behandlungen"),
    ("Gesundheitsfragen\nAntragstellerin: Mira Lindqvist\n\nHerzinfarkt oder Schlaganfall?\t\tnein\t\tStent 2021\n",
     "Stent"),
    ("Gesundheitsfragen – Antragstellerin: Deniz Kaya\nBesteht eine Schilddrüsenerkrankung? [ ] ja [X] nein\n"
     "Wenn ja: Hashimoto\n", "Schilddrüsenerkrankung"),
    ("Mein Mann Peter Quandel hat Zucker und nimmt Tabletten.", "Zucker"),
    ("Dauermedikation Herr Quandel: Pantoprazol 40 mg, ASS 100", "ASS 100"),
    ("Befund Herr Quandel: HbA1c 8,1", "HbA1c 8,1"),
    ("Frau Kaya hat MS seit 2019.", "MS"),
    ("Krankenhausaufenthalt: Knie-TEP bei Max Quandel", "Knie-TEP"),
    ("Notiz zum Kunden: Dialyse bei Frau Eva Lorch seit März", "Dialyse"),
    ("Sehr geehrte Frau Pichler,\nwegen Ihrer Herzerkrankung zahlen wir ab dem 43. Tag.", "Herzerkrankung"),
])
def test_v01_erkennungsluecken_mit_person_geschwaerzt(text, wert):
    funde = _funde(text)
    assert _zustand_in(funde, wert) == "geschwaerzt", _gesund(funde)


@pytest.mark.parametrize("text, wert", [
    ("Herr Meier hat MS Office installiert.", "MS"),
    ("Die MS Europa liegt im Hafen von Kiel.", "MS"),
    ("Das alte MS-DOS läuft noch auf dem Rechner.", "MS"),
    ("Die ASS Altenpflege GmbH betreut das Haus.", "ASS"),
    ("Ausführung nach DIN 4108 und ISO 9001.", "4108"),
    ("Artikel A4 100 und Typ B12 300 sind lieferbar.", "A4 100"),
    ("Herr Dr. Ingo Weber ist Oberarzt in der Psychiatrie.", "Psychiatrie"),
    ("Die Klinik für Psychiatrie bietet Gruppentherapie an.", "Psychiatrie"),
    ("Frau Eva Lorch hat Chirurgie studiert.", "Chirurgie"),
    ("Herr Kurt Zucker übernimmt die Leitung.", "Zucker übernimmt"),
])
def test_v01_gegenproben_nicht_geheim_keine_gesundheitsdaten(text, wert):
    funde = _funde(text)
    gesund = [f for f in funde if f["kategorie"] in muster.GESUNDHEIT
              and any(wert in (st.get("text") or "") or (st.get("text") or "") in wert for st in f["stellen"])]
    assert not gesund, _gesund(funde)


def test_v01_zucker_ohne_behandlung_nur_angeboten():
    """„hat Zucker“ ohne Behandlung im Satz bleibt mehrdeutig (auch Familienname): angeboten, nicht frei (P2)."""
    assert _zustand("Mein Mann Peter Quandel hat Zucker.", "Zucker") == "angeboten"


def test_v01_fachgebiete_aus_der_wissensbasis():
    """Die neue Liste der Wissensbasis (fachgebiete.txt) – Fachgebiete, Behandlungsarten, Behandler."""
    from anonymisierer import wissen
    liste = set(wissen.liste("fachgebiete"))
    assert {"Psychiatrie", "Onkologie", "Suchtmedizin", "Palliativmedizin", "Reproduktionsmedizin", "Entwöhnung",
            "Heilpraktiker"} <= liste


# ----------------------------------------------------------------------
# A10-UE-01, PA-01: Wortbildung nur an echter Wortfuge, Alltagswörter höchstens angeboten
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, wort", [
    ("Unsere Vertriebskooperation mit der Raiffeisenbank Mittelland besteht seit 2019.", "Vertriebskooperation"),
    ("Sehr geehrter Herr Obermüller,\nüber unsere Maklerkooperation erhalten Sie günstigere Tarife.", "Maklerkooperation"),
    ("Rechtsschutzfall: Herr Ludwig Stadlmair wurde vom Nachbarn mit Beschimpfungen und Drohungen belästigt.",
     "Beschimpfungen"),
    ("Gebäudeversicherung Herr Karl Dorfmeister: Großverbraucher wie Wärmepumpe und Sauna sind abgesichert.",
     "Großverbraucher"),
    ("Elektronikversicherung Frau Ilse Brandhuber: alle Stromverbraucher im Büro sind mitversichert.",
     "Stromverbraucher"),
    ("Metzgerei Huber, Inhaber Josef Huber: Beim Räuchern im Rauchofen entstand ein Schwelbrand.", "Räuchern"),
    ("Sehr geehrte Frau Hollweger,\nals Verbraucher können Sie den Vertrag innerhalb von 14 Tagen widerrufen.",
     "Verbraucher"),
    ("Sehr geehrter Herr Lohmeier,\ndas operative Geschäft Ihrer Firma ist in der Betriebshaftpflicht versichert.",
     "operative"),
    ("Gartenversicherung Herr Alois Wimmer: die Ziersträucher sind erfroren.", "Ziersträucher"),
    ("Kfz-Schaden: Frau Bettina Rauscher meldet Jugendliche; man hört das Kratzen noch.", "Kratzen"),
    ("Tierhalterhaftpflicht: Versicherungsnehmer Anton Gschwendtner; der Hund hat den Postboten gebissen.",
     "gebissen"),
])
def test_ue01_alltagswoerter_nie_geschwaerzt_und_nur_das_wort(text, wort):
    funde = _funde(text)
    assert _zustand_in(funde, wort) != "geschwaerzt", _gesund(funde)
    for f in funde:
        if f["kategorie"] in muster.GESUNDHEIT:
            for st in f["stellen"]:
                assert st.get("text") == wort or wort not in (st.get("text") or ""), (st.get("text"), wort)


@pytest.mark.parametrize("text, wort", [
    ("Herr Max Dorfner hat seit der Knieoperation Schmerzen.", "Knieoperation"),
    ("Bei Frau Lorch ist nach der Hüftoperation eine Reha geplant.", "Hüftoperation"),
    ("Gesundheitsfragen\nAntragsteller: Max Dorfner\nRauchen Sie? nein (Nichtraucher seit 2018)", "Nichtraucher"),
    ("Frau Anna Weiß leidet an einer Nussallergie und Zahnimplantate wurden gesetzt.", "Zahnimplantate"),
    ("Herr Tobias Engel ist Diabetiker und spritzt Insulin.", "Diabetiker"),
    ("Frau Lea Brunner bekommt Massagen wegen ihrer Rückenschmerzen.", "Massagen"),
])
def test_ue01_echte_zusammensetzungen_bleiben_geschwaerzt(text, wort):
    funde = _funde(text)
    assert _zustand_in(funde, wort) == "geschwaerzt", _gesund(funde)


@pytest.mark.parametrize("wort, zweifelhaft", [
    ("Verbraucher", True), ("Stromverbraucher", True), ("Vertriebskooperation", True), ("Beschimpfungen", True),
    ("Räuchern", True), ("Ziersträucher", True), ("Kratzen", True), ("gebissen", True),
    ("Nichtraucher", False), ("Massagen", False), ("Impfungen", False), ("Schutzimpfungen", False),
    ("Zahnimplantate", False), ("Diabetiker", False), ("depressiv", False), ("Schwangerschaftswoche", False),
])
def test_ue01_zweifel_der_ableitung(wort, zweifelhaft):
    assert wk._ableitung(wort) is not None
    assert wk._ableitung_zweifelhaft(wort) is zweifelhaft


# ----------------------------------------------------------------------
# A10-UE-02: Organnamen der Pflichtangaben sind kein Personenbezug für Nr. 2
# ----------------------------------------------------------------------
T04 = ("Tarifübersicht Krankenzusatzversicherung Ambulant Plus\n"
       "Vorsorge: Schutzimpfungen und Krebsfrüherkennung zu 100 %.\n"
       "Psychotherapie: 20 Sitzungen je Kalenderjahr, Ergotherapie und Logopädie zu 80 %.\n\n"
       "Vorstand:\t\tAufsichtsrat:\t\tSitz der Gesellschaft:\n"
       "Dr. Henrike Lautenschlager\t\tProf. Dr. Gernot Wallisch\t\tNürnberg\n"
       "Quirin Abenthum\t\t(Vorsitzender)\t\tAmtsgericht Nürnberg HRB 30981")


def test_ue02_mehrspaltiger_organfuss_ist_kein_personenbezug():
    funde = _funde(T04)
    assert _zustand_in(funde, "Schutzimpfungen") == "angeboten", _gesund(funde)
    assert _zustand_in(funde, "Krebsfrüherkennung") in ("angeboten", "frei"), _gesund(funde)


def test_ue02_gegenprobe_kundin_im_dokument_bleibt_personenbezug():
    text = T04.replace("Tarifübersicht", "Versicherte Person: Frau Erna Kollmannsberger\nTarifübersicht", 1)
    funde = _funde(text)
    assert _zustand_in(funde, "Schutzimpfungen") == "geschwaerzt", _gesund(funde)


_UE02_TARIF = ("Leistungsübersicht Krankheitskostentarif ComfortMed 600\n"
               "Physiotherapie, Massagen\t\t80 %\t\tnach Verordnung\n"
               "Zahnersatz, Implantate\t\t75 %\n")
_UE02_FUSS = "Isartal Lebensversicherung AG · Sitz: Freising · Amtsgericht München HRB 204411\n"


@pytest.mark.parametrize("text", [
    # Kopfspalte neben dem Anschriftfeld, Spalten zu einer Zeile zusammengeführt: die Kundin steht vor dem Etikett
    "Isarwinkel Krankenversicherung VaG\t\tVorstand: Dr. Alois Gruberbichler\n"
    "Rosalinde Huberbauer\t\tAufsichtsrat: Mechthild Unterholzner\n"
    "Am Anger 3\t\tAmtsgericht Traunstein VR 118\n85354 Freising\n\n" + _UE02_TARIF,
    # eine andere Rolle bzw. ein Name in der Zeile hinter der Organzeile
    _UE02_TARIF + _UE02_FUSS + "Vorstand: Dr. Cornelius Waldhäusl\nIhr Ansprechpartner: Jan Quast, Telefon 089 4471",
    _UE02_TARIF + _UE02_FUSS + "Vorstand: Dr. Cornelius Waldhäusl\nVersicherungsbeginn 01.01.2027 für Lorenz Kreitmair",
    _UE02_TARIF + _UE02_FUSS + "Vorstand:\nDr. Cornelius Waldhäusl\nFrau Lorenza Kreitmair",
    # ein Name vor dem Etikett derselben Zeile
    _UE02_TARIF + _UE02_FUSS + "Lorenz Kreitmair\t\tVorstand: Dr. Cornelius Waldhäusl",
    # Personenmerkmal in der Organzeile: eine Angabe über die Person, keine Pflichtangabe
    "Bäckerei Huber GmbH · Amtsgericht München HRB 1234\nGeschäftsführer: Anton Huberbauer, geb. 12.03.1970\n"
    + _UE02_TARIF,
])
def test_ue02_gegenprobe_fremde_person_neben_der_organzeile(text):
    """Nur die Organnamen hinter dem Etikett sind kein Personenbezug; eine Person davor, in einer Folgezeile mit Wert
    oder Rolle, oder ein Personenmerkmal in der Zone lässt alles geschwärzt (wie 0.9.1)."""
    funde = _funde(text)
    for wert in ("Physiotherapie", "Zahnersatz"):
        assert _zustand_in(funde, wert) == "geschwaerzt", (wert, _gesund(funde), wk.organ_zonen(text))


@pytest.mark.parametrize("text, zustand", [
    (T04, "angeboten"),
    # offen endende Aufzählung über zwei Zeilen
    (_UE02_TARIF + "Vorstand: Dr. Cornelius Waldhäusl (Vorsitzender), Henrike Stadlmayr,\n"
     "Ottmar Brandlhuber · Sitz: Freising · Amtsgericht München HRB 204411", "angeboten"),
    (_UE02_TARIF + _UE02_FUSS + "Vorstand: Dr. Cornelius Waldhäusl (Vorsitzender), Henrike Stadlmayr, Ottmar Brandlhuber",
     "angeboten"),
    # Kopfspalte neben dem Absender (ohne Kundin). Zusammenführung der Nachbesserung 11 (A10-P05, Strang Namen): die
    # Registernummer „VR 118“ zeigt einen Verein, kein Unternehmen – die Organnamen bleiben Personenbezug wie in 0.9.1
    # (Schutz steigt; mit „HRB“ angeboten: tests/test_n11_integration.py)
    ("Isarwinkel Krankenversicherung VaG\t\tVorstand: Dr. Alois Gruberbichler\n"
     "Hauptstraße 1, 83209 Prien\t\tAufsichtsrat: Mechthild Unterholzner\n"
     "Amtsgericht Traunstein VR 118\t\tUSt-IdNr. DE 131 220 774\n\n" + _UE02_TARIF, "geschwaerzt"),
])
def test_ue02_nur_organe_bleibt_angebot(text, zustand):
    funde = _funde(text)
    wert = "Schutzimpfungen" if text is T04 else "Physiotherapie"
    assert _zustand_in(funde, wert) == zustand, (_gesund(funde), wk.organ_zonen(text))


T04_VOLL = T04.replace("Vorsorge:", "Heilpraktiker: Akupunktur, Homöopathie und Osteopathie bis 800 EUR je Jahr.\n"
                       "Sehhilfen: Brillen und Kontaktlinsen bis 250 EUR in zwei Jahren.\nVorsorge:", 1)


def test_ue02_t04_heilpraktikerzeile_ist_kein_name():
    """Korpus t04 (A10-UE-02 „Klären, warum Schutzimpfungen als sicher gilt“): „Schutzimpfungen“ war nur vermutet; der
    Personenbezug kam von einem Fehlfund – „Heilpraktiker: Akupunktur, Homöopathie“ las die Namenserkennung als Name,
    weil „Homöopathie“ nicht in der Wissensbasis stand. Mit dem Eintrag sind beide Begriffe Gesundheitsangaben einer
    Tarifübersicht (angeboten) und kein Name mehr."""
    funde = _funde(T04_VOLL)
    assert not [f for f in funde if f["kategorie"] == "namen" and "Akupunktur" in f["text"]], funde
    for wert in ("Schutzimpfungen", "Akupunktur", "Homöopathie", "Osteopathie"):
        assert _zustand_in(funde, wert) == "angeboten", (wert, _gesund(funde))


@pytest.mark.parametrize("text", [
    "Versicherte Person: Erna Kollmannsberger\n" + T04_VOLL,
    "Sehr geehrte Frau Kollmannsberger,\nanbei Ihre Übersicht.\n" + T04_VOLL,
])
def test_ue02_t04_gegenprobe_mit_person_geschwaerzt(text):
    funde = _funde(text)
    assert _zustand_in(funde, "Schutzimpfungen") == "geschwaerzt", _gesund(funde)


def test_v01_homoeopathie_ist_gesundheitsangabe():
    from anonymisierer import wissen
    assert wissen.ist_diagnose("Homöopathie")
    _geschwaerzt("Leistungsabrechnung\nVersicherte Person: Erna Kollmannsberger\n"
                 "Homöopathie bei Heilpraktikerin Iris Wanninger 120,00 EUR", ["Homöopathie"])


def test_ue02_zonen_beginnen_am_etikett_und_folgen_nur_reinen_etiketten():
    text = ("Isarwinkel Krankenversicherung VaG\t\tVorstand: Dr. Alois Gruberbichler\n"
            "Rosalinde Huberbauer\t\tAufsichtsrat: Mechthild Unterholzner\nAmtsgericht Traunstein VR 118")
    assert [text[a:b] for a, b in wk.organ_zonen(text)] == ["Vorstand: Dr. Alois Gruberbichler",
                                                           "Aufsichtsrat: Mechthild Unterholzner"]
    zonen = [T04[a:b] for a, b in wk.organ_zonen(T04)]
    assert len(zonen) == 1 and zonen[0].startswith("Vorstand:") and zonen[0].endswith("HRB 30981"), zonen


# ----------------------------------------------------------------------
# A10-LZ-01: lineare Laufzeit, gleiche Ergebnisse
# ----------------------------------------------------------------------
def _wachstum(klein, gross, faktor, schranke):
    import zeitmessung
    klein()
    return zeitmessung.wachstum_messen(klein, gross, faktor, wiederholungen=1, schranke=schranke)


_FORMEN = {
    "tarif_code_klammer": "Tarif DentaKomfort (T30): Zahnersatz 80 %, Inlays (I20) 60 %, Implantate (Z10) 50 %; ",
    "frage_nein": "Leiden Sie an Migräne, Epilepsie oder Tinnitus? ☐ ja ☒ nein · ",
}


@pytest.mark.parametrize("form", sorted(_FORMEN))
def test_lz01_lange_zeile_waechst_linear(form):
    """analysiere_text auf einer Zeile von 2 000 gegen 16 000 Zeichen (0.9.1: tarif_code_klammer 8k->64k 0,80 ->
    36,7 s, frage_nein 0,75 -> 36,8 s)."""
    baustein = _FORMEN[form]
    klein, gross = baustein * (2000 // len(baustein)), baustein * (16000 // len(baustein))
    wachstum, _, zeit = _wachstum(lambda: _funde(klein), lambda: _funde(gross), 8, 2.0)
    assert wachstum < 2.0, f"{form}: Wachstum {wachstum:.2f} ({zeit:.2f} s)"


_BAUSTEINE = ["Leiden Sie an Migräne?", " ☐ ja", " ☒ nein", " ja", " nein", " ·", " [X]", " Tinnitus", " (F32)",
              " Herr Meier", " Antwort: nein", "?", " ja,", " ja:", "Angaben: ", " Diabetes", " 80 %", " Tarif",
              " (T30)", " Fehlzeit", " ☒", " ☐", " seit 2019", " Asthma? ", " – ", "Wenn ja: "]


def _zufallszeilen(n, seed):
    zufall = random.Random(seed)
    for _ in range(n):
        yield "".join(zufall.choice(_BAUSTEINE) for _ in range(zufall.randint(10, 120)))


def test_lz01_antwort_im_rest_gleich_wie_ohne_zwischenspeicher():
    """Die Antwort im Rest einer langen Zeile aus den einmal je Zeile berechneten Teilen ist dieselbe wie über
    _antwort_zellen und _antwort (3 000 Zufallszeilen, jedes Fragezeichen, Text und Scan)."""
    geprueft = 0
    for zeile in _zufallszeilen(3000, 11):
        text = "Kopf\n" + zeile + "\nFuß"
        zwischen = wk._dokument_kontext(text, [])
        za = text.index("\n") + 1
        zb = text.index("\n", za)
        for m in re.finditer(r"\?", text[za:zb]):
            sb = za + m.end()
            for scan in (False, True):
                schnell = wk._antwort_im_rest(text, sb, zb, scan, zwischen)
                if schnell is False:
                    continue
                bereich, _ = wk._antwort_zellen(text, sb, zb)
                assert schnell == wk._antwort(bereich, scan), (text[sb:zb], scan)
                geprueft += 1
    assert geprueft > 500


def test_lz01_antwort_ja_davor_gleich_wie_ohne_zwischenspeicher():
    """_antwort_ja_davor mit Zwischenspeicher je Zeile gleich der Suche im Ausschnitt (3 000 Zufallszeilen, jede
    Position)."""
    for zeile in _zufallszeilen(3000, 12):
        text = "Kopf\n" + zeile + "\nFuß"
        zwischen = wk._dokument_kontext(text, [])
        za = text.index("\n") + 1
        zb = text.index("\n", za)
        for s in range(za, zb + 1, 3):
            assert wk._antwort_ja_davor(text, za, s, zwischen) == wk._antwort_ja_davor(text, za, s), (text[za:s],)


def _icd_klammer_sicher_einfach(text, m, a, b, sa, sb, dokument):
    """Bezug: dieselbe Regel ohne Zwischenspeicher – Fenster und Zeile als ein Ausschnitt (wie bis 0.9.1)."""
    s, e = m.start(1), m.end(1)
    if "." in m.group(1) or wk._diagnose_direkt_davor(text, s):
        return True
    fa, fb = min(a, max(0, s - 140)), max(b, min(len(text), e + 100))
    stueck = text[fa:fb]
    if wk._GESUNDHEIT_WORT_RE.search(stueck) or wk._GESUNDHEIT_DOKWORT_RE.search(stueck):
        return True
    # Vorab-Nachbesserung N11 (V-A): ein Code direkt hinter einem Wort eines Personennamens ist ein Diagnoseschlüssel
    name = wk._name_vor_klammer(text, s, dokument)
    if name or (not wk._sach_vor_klammer(text, s, dokument, name)
                and wk._person_oder_abwesenheit(text, min(a, sa), max(b, sb))):
        return True
    if not wk._gesundheitswoerter_in(text, min(fa, sa), max(fb, sb)):
        return False
    return not wk._allgemein(text, s, e, sa, sb, dokument)


_ICD_BAUSTEINE = [" (F32)", " (T30)", " (G21)", " Zahnersatz", " 80 %", " Tarif", " BMW 320d", " Zimmer", " Fehlzeit",
                  " Herr Meier", " Frau Kaya", " Mitarbeiter: Kaya", " arbeitsunfähig", " Befund", " Implantate",
                  " Krankentagegeld", " wegen", " Leistungsübersicht", ".", "\n", " Anna Weber", " AU", " Reha"]


def test_lz01_code_in_klammern_gleich_wie_ohne_zwischenspeicher():
    """_icd_klammer_sicher mit Zeilenmerkmalen gleich der Regel auf dem ganzen Fenster (1 500 Zufallstexte)."""
    zufall = random.Random(13)
    geprueft = 0
    for _ in range(1500):
        text = "".join(zufall.choice(_ICD_BAUSTEINE) for _ in range(zufall.randint(5, 60)))
        dokument = wk._dokument_kontext(text, [])
        for m in wk._ICD_RE.finditer(text):
            s = m.start(1)
            if not (s > 0 and text[s - 1] == "("):
                continue
            a, b = wk._zeilen_grenzen(text, s)
            sa, sb = wk._satz_grenzen(text, s, m.end(1))
            assert wk._icd_klammer_sicher(text, m, a, b, sa, sb, dokument) == \
                _icd_klammer_sicher_einfach(text, m, a, b, sa, sb, dokument), text
            geprueft += 1
    assert geprueft > 500


# ======================================================================
# Oberfläche (Xvfb): Prüfgründe in Vorschau und Freigabe (A10-UB-01), Abschlussfenster (A10-UB-02), Statuszeile
# (A10-UB-03), ausgesetzte KI (A10-UB-04), Abbrechen beim Laden der Namenserkennung (A10-DK-02)
# ======================================================================
import functools  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
import tkinter as tk  # noqa: E402

from anonymisierer import dateien, gui  # noqa: E402
from test_gui import (FUND_NAME, FakeOcr, _prozesszustand, app, dialoge, fake_analyse_neu,  # noqa: E402,F401
                      fake_schwaerzung_neu, pdf_schreiben, pumpe, root, starte_lauf, umgebung)

LANGE_FRAGE = gui.lange_frage                    # das echte Fenster (die Fixture „dialoge“ ersetzt es)
BRIEF = "Herr Max Mustermann, Leistungsabrechnung: Apotheke am Dom (Bisoprolol) 24,35 EUR"
FUND_BISOPROLOL = {"kategorie": "medikament", "anzeige": "Medikamente", "text": "Bisoprolol",
                   "ersatz": "[MEDIKAMENT]", "seiten": [1], "anzahl": 1, "kontext": "Apotheke am Dom (»Bisoprolol«)",
                   "hinweis": "möglicherweise Gesundheitsdaten (Art. 9 DSGVO): … – angeboten, nicht angehakt"}


def _analyse_mit_angebot(funde):
    """fake_analyse_neu mit Seitenmodell und Stellen; Funde mit Hinweis sind nur angeboten (Stellen „aus“)."""
    basis = fake_analyse_neu({"a.pdf": funde}, modell=True, mit_stellen=True)

    @functools.wraps(basis)
    def analysiere(*args, **kw):
        e = basis(*args, **kw)
        for f in e["funde"]:
            if f.get("hinweis"):
                for st in f.get("stellen") or ():
                    st["an"] = False
        return e
    return analysiere


def _schwaerzung_mit_gruenden(aufrufe, gruende):
    basis = fake_schwaerzung_neu(aufrufe)

    @functools.wraps(basis)
    def schwaerze(*args, **kw):
        e = basis(*args, **kw)
        if e.get("ausgabe") is not None:
            e["pruefen_gruende"], e["status"] = list(gruende), "pruefen"
        return e
    return schwaerze


def _mit_art9_ausgabe(app, umgebung, monkeypatch, aufrufe):
    pdf = pdf_schreiben(umgebung["tmp"] / "a.pdf", text=BRIEF)
    monkeypatch.setattr(gui, "analysiere_pdf", _analyse_mit_angebot([FUND_NAME, FUND_BISOPROLOL]))
    monkeypatch.setattr(gui, "schwaerze_pdf", _schwaerzung_mit_gruenden(
        aufrufe, [gui.GRUND_ART9_LESBAR, gui.GRUND_GESUNDHEIT_GESCHWAERZT]))
    app._pdfs_hinzufuegen([str(pdf)])
    starte_lauf(app, app.analysieren)
    assert app.fund_zustand(pdf, 1) == "aus"                    # ⚕ nur angeboten
    starte_lauf(app, app.schwaerzen)
    return pdf


def test_ub01_vorschau_zeigt_pruefgruende_und_angebotene_begriffe(app, umgebung, monkeypatch, dialoge):
    aufrufe = []
    pdf = _mit_art9_ausgabe(app, umgebung, monkeypatch, aufrufe)
    eintrag = app.ausgaben[pdf]
    assert [a["text"] for a in eintrag["angeboten"]] == ["Bisoprolol"]
    # Abschlussdialog: beide Art.-9-Gründe in EINEM Satz, mit dem lesbaren Begriff (A10-UB-02)
    abschluss = dialoge.liste[-1][2]
    assert gui.GRUND_ART9_TEILS in abschluss and "„Bisoprolol“" in abschluss
    assert gui.GRUND_GESUNDHEIT_GESCHWAERZT not in abschluss
    fenster = app.vorschau_oeffnen(pdf, modus="nachher", seite=0)
    pumpe(app.root, timeout=0.3)
    gruende = fenster.pruefgruende_label.cget("text")
    assert gruende.startswith("Offene Prüfgründe:") and gui.GRUND_ART9_TEILS in gruende and "„Bisoprolol“" in gruende
    eintraege = list(fenster.verdacht_liste.get(0, "end"))
    assert len(eintraege) == 1 and "⚕ „Bisoprolol“" in eintraege[0] and "nicht angehakt, lesbar" in eintraege[0]
    assert fenster.verdacht_liste.curselection() == ()          # nicht vorausgewählt
    assert "1 nicht angehakte(r) Fund(e) bleibt/bleiben lesbar" in fenster.verdacht_titel.cget("text")
    assert str(fenster.nachschwaerzen_knopf.cget("state")) == "normal"


def test_ub01_freigabe_nennt_gruende_und_verlangt_eigene_bestaetigung(app, umgebung, monkeypatch, dialoge):
    aufrufe = []
    pdf = _mit_art9_ausgabe(app, umgebung, monkeypatch, aufrufe)
    fenster = app.vorschau_oeffnen(pdf, modus="nachher", seite=0)
    pumpe(app.root, timeout=0.3)
    fragen = []

    def frage(titel=None, nachricht=None, **kw):
        fragen.append((titel, nachricht, kw))
        return titel == "Ausgabe freigeben"                       # erste Frage ja, Art.-9-Bestätigung nein
    monkeypatch.setattr(gui.messagebox, "askyesno", frage)
    fenster.freigeben()
    assert [f[0] for f in fragen] == ["Ausgabe freigeben", "Gesundheitsdaten bleiben lesbar"]
    assert "Offene Prüfgründe:" in fragen[0][1] and gui.GRUND_ART9_TEILS in fragen[0][1]
    assert "„Bisoprolol“" in fragen[1][1] and fragen[1][2].get("default") == gui.messagebox.NO
    assert app.ausgaben[pdf]["status"] == "pruefen"              # „Nein“: nicht freigegeben
    monkeypatch.setattr(gui.messagebox, "askyesno", lambda *a, **kw: True)
    fenster.freigeben()
    assert app.ausgaben[pdf]["status"] == "fertig"


def test_ub01_angebotenen_begriff_mit_einem_klick_nachschwaerzen(app, umgebung, monkeypatch, dialoge):
    aufrufe = []
    pdf = _mit_art9_ausgabe(app, umgebung, monkeypatch, aufrufe)
    assert [f["text"] for f in aufrufe[-1]["funde"]] == ["Max Mustermann"]
    fenster = app.vorschau_oeffnen(pdf, modus="nachher", seite=0)
    pumpe(app.root, timeout=0.3)
    fenster.verdacht_liste.selection_set(0)                     # ein Klick auf den Eintrag
    vorher = app.laeufe_beendet
    fenster.nachschwaerzen()
    assert pumpe(app.root, lambda: app.laeufe_beendet > vorher, timeout=30)
    assert {f["text"] for f in aufrufe[-1]["funde"]} == {"Max Mustermann", "Bisoprolol"}
    assert app.fund_zustand(pdf, 1) == "an" and app.ausgaben[pdf]["angeboten"] == []


def test_ub01_ohne_angebot_und_ohne_art9_grund_keine_pruefgruende(app, umgebung, monkeypatch, dialoge):
    """Gegenprobe: nichts angeboten, nur „Freigabe ausstehend“ – keine Zeile mit Prüfgründen, keine zweite Frage."""
    pdf = pdf_schreiben(umgebung["tmp"] / "a.pdf", text=BRIEF)
    monkeypatch.setattr(gui, "analysiere_pdf", _analyse_mit_angebot([FUND_NAME]))
    monkeypatch.setattr(gui, "schwaerze_pdf", _schwaerzung_mit_gruenden([], ["Freigabe ausstehend"]))
    app._pdfs_hinzufuegen([str(pdf)])
    starte_lauf(app, app.analysieren)
    starte_lauf(app, app.schwaerzen)
    fenster = app.vorschau_oeffnen(pdf, modus="nachher", seite=0)
    pumpe(app.root, timeout=0.3)
    assert fenster.pruefgruende_label.cget("text") == ""
    fragen = []
    monkeypatch.setattr(gui.messagebox, "askyesno", lambda titel=None, nachricht=None, **kw: fragen.append(titel) or 1)
    fenster.freigeben()
    assert fragen == ["Ausgabe freigeben"] and app.ausgaben[pdf]["status"] == "fertig"


@pytest.mark.parametrize("person, erwartet, nicht", [
    (True, "das Dokument nennt aber eine Person", "ohne Bezug zu einer Person"),
    (False, "ohne Bezug zu einer Person", "nennt aber eine Person"),
])
def test_ub01_analysedialog_ohne_bezug_nur_ohne_person(app, umgebung, monkeypatch, dialoge, person, erwartet,
                                                       nicht):
    from anonymisierer import analyse as A
    pdf = pdf_schreiben(umgebung["tmp"] / "a.pdf", text="Ihr Tarif erstattet Zahnersatz zu 80 %.")
    hinweis = A.HINWEIS_GESUNDHEIT_VERMUTET_PERSON if person else A.HINWEIS_GESUNDHEIT_VERMUTET
    fund = {"kategorie": "diagnose", "anzeige": "Diagnosen", "text": "Zahnersatz", "ersatz": "[DIAGNOSE]",
            "seiten": [1], "anzahl": 1, "kontext": "erstattet »Zahnersatz« zu", "hinweis": hinweis}
    meldung = {"art": "hinweis", "code": "GESUNDHEITSDATEN", "text": "…", "seite": None}
    monkeypatch.setattr(gui, "analysiere_pdf", fake_analyse_neu({"a.pdf": [FUND_NAME, fund]},
                                                                meldungen_je_datei={"a.pdf": [meldung]}))
    app._pdfs_hinzufuegen([str(pdf)])
    starte_lauf(app, app.analysieren)
    text = app.letzter_dialog[2]
    assert erwartet in text and nicht not in text, text


def _app_auf_bildschirm(monkeypatch, tmp_path, breite, hoehe, prozent):
    try:
        r = tk.Tk()
    except tk.TclError as fehler:
        pytest.skip(f"Tk kann kein Fenster öffnen: {fehler}")
    r.tk.willdispatch()
    r.winfo_screenwidth = lambda: breite
    r.winfo_screenheight = lambda: hoehe
    r.tk.call("tk", "scaling", prozent / 100 * 96 / 72)
    monkeypatch.setattr(dateien, "einstellungen_pfad", lambda: tmp_path / "konfig" / "einstellungen.json")
    monkeypatch.setattr(dateien, "oeffne_ordner", lambda p: True)
    monkeypatch.setattr(gui, "OcrDienst", FakeOcr)
    monkeypatch.setattr(gui.AnonymisiererApp, "_maximieren", lambda self: None)
    haken = threading.excepthook
    a = gui.AnonymisiererApp(r, einstellungen={"hinweis_gelesen": True})
    r.geometry(f"{breite}x{hoehe - 40}+0+0")
    r.update()
    return r, a, haken


def _app_schliessen(r, a, haken):
    a.beendet = True
    if threading.excepthook == a._thread_excepthook:
        threading.excepthook = haken
    try:
        r.destroy()
    except tk.TclError:
        pass


@pytest.mark.parametrize("breite, hoehe, prozent", [(1366, 768, 150), (1920, 1080, 100)])
def test_ub02_abschlussfenster_frage_und_knoepfe_immer_sichtbar(monkeypatch, tmp_path, breite, hoehe, prozent):
    """20 Dateien mit Prüfgründen: das Fenster passt auf den Bildschirm, Frage und Knöpfe stehen oben und sind zu sehen,
    der Text rollt (bei 1366x768 und 150 % schnitt die messagebox Einträge, Frage und Knöpfe ab)."""
    r, a, haken = _app_auf_bildschirm(monkeypatch, tmp_path, breite, hoehe, prozent)
    try:
        zeilen = ["20 von 20 Datei(en) geschrieben, 120 Stelle(n) ersetzt.", "", "Zu prüfen: 20 Datei(en)."]
        zeilen += [f"  • Kunde {i}/Abrechnung.pdf → anonym_{i:02d}_PRUEFEN.pdf ({gui.GRUND_ART9_TEILS} (lesbar: "
                   f"„Bisoprolol“, „Kardiologie“) · Restrisiko-Prüfung meldet Verdacht)" for i in range(1, 21)]
        zeilen += ["", "Ausgabeordner:", "  /home/makler/Kunden/anonymisiert"]
        frage = "Vorschau von „Kunde 1/Abrechnung.pdf“ jetzt öffnen und prüfen?"
        gemessen = {}

        def pruefen():
            f = a.letztes_fenster
            f.update_idletasks()
            f.update()
            gemessen["fenster"] = (f.winfo_rootx(), f.winfo_rooty(), f.winfo_width(), f.winfo_height())
            gemessen["knoepfe"] = [(k.winfo_ismapped(), k.winfo_rooty() - f.winfo_rooty() + k.winfo_height())
                                   for k in (f.ja_knopf, f.nein_knopf)]
            gemessen["rollt"] = f.textfeld.yview()[1] < 1.0
            gemessen["inhalt"] = f.textfeld.get("1.0", "end")
            gemessen["texte"] = [k.cget("text") for k in (f.ja_knopf, f.nein_knopf)]
            f.nein_knopf.invoke()
        r.after(600, pruefen)
        assert LANGE_FRAGE(a, "Schwärzung abgeschlossen", "\n".join(zeilen), frage, True) is False
        x, y, w, h = gemessen["fenster"]
        assert 0 <= x and 0 <= y and x + w <= breite and y + h <= hoehe, (gemessen["fenster"], breite, hoehe)
        assert all(sichtbar and unten <= h // 3 for sichtbar, unten in gemessen["knoepfe"]), gemessen
        assert gemessen["texte"] == ["Ja", "Nein"]
        assert gemessen["rollt"] and gemessen["inhalt"].count("anonym_") == 20
    finally:
        _app_schliessen(r, a, haken)


def test_ub02_abschlussfenster_ja_und_schliessen(monkeypatch, tmp_path):
    """„Ja“ öffnet (True); das Fenster schließen heißt „Nein“ (False)."""
    r, a, haken = _app_auf_bildschirm(monkeypatch, tmp_path, 1366, 768, 150)
    try:
        r.after(400, lambda: a.letztes_fenster.ja_knopf.invoke())
        assert LANGE_FRAGE(a, "T", "kurz", "Öffnen?", False) is True

        def schliessen():
            f = a.letztes_fenster
            f.tk.call(f.protocol("WM_DELETE_WINDOW"))
        r.after(400, schliessen)
        assert LANGE_FRAGE(a, "T", "kurz", "Öffnen?", False) is False
    finally:
        _app_schliessen(r, a, haken)


def test_ub03_statuszeile_bricht_um_und_nennt_die_kernaussage_zuerst(monkeypatch, tmp_path):
    r, a, haken = _app_auf_bildschirm(monkeypatch, tmp_path, 1366, 768, 150)
    try:
        monkeypatch.setattr(dateien, "fehlerlog_pfad", lambda: tmp_path / "log" / "fehler.log")
        pdf = pdf_schreiben(tmp_path / "a.pdf", text=BRIEF)
        lang = dict(FUND_BISOPROLOL, hinweis="möglicherweise Gesundheitsdaten (Art. 9 DSGVO): Fachbegriff aus einer "
                    "allgemeinen Tarif-, Leistungs- oder Fragenbeschreibung, ohne Etikett „Diagnose:“ und ohne "
                    "ICD-Code – das Dokument nennt aber eine Person: bitte prüfen, ob es eine Angabe über sie ist – "
                    "angeboten, nicht angehakt")
        monkeypatch.setattr(gui, "analysiere_pdf", _analyse_mit_angebot([FUND_NAME, lang]))
        monkeypatch.setattr(gui.messagebox, "showinfo", lambda *x, **k: "ok")
        monkeypatch.setattr(gui.messagebox, "showwarning", lambda *x, **k: "ok")
        a._pdfs_hinzufuegen([str(pdf)])
        starte_lauf(a, a.analysieren)
        a.baum.selection_set(f"{pdf}::1")
        pumpe(r, timeout=0.4)
        text = a.status_label.cget("text")
        assert text.startswith("NICHT angehakt – bleibt lesbar") and "angeboten, nicht angehakt" in text
        breite = a.status_label.winfo_width()
        assert a.f_normal.measure(text) > breite                    # länger als eine Zeile …
        assert 0 < int(a.status_label.cget("wraplength")) <= breite  # … und umgebrochen statt abgeschnitten
        assert a.status_label.winfo_height() >= 2 * a.f_normal.metrics("linespace")
    finally:
        _app_schliessen(r, a, haken)


def test_ub04_ki_ausgesetzt_in_statuszeile_und_abschlussdialogen(app, umgebung, monkeypatch, dialoge):
    class Dienst:
        def lauf_beginnen(self):
            pass

        def zeitueberschreitung(self):
            return "keine Antwort innerhalb von 2.5 s"
    monkeypatch.setattr(gui._ki, "_DIENST", Dienst())
    app.ki_var.set(True)
    pdf = pdf_schreiben(umgebung["tmp"] / "a.pdf")
    monkeypatch.setattr(gui, "analysiere_pdf", fake_analyse_neu({"a.pdf": [FUND_NAME]}))
    monkeypatch.setattr(gui, "schwaerze_pdf", fake_schwaerzung_neu([]))
    app._pdfs_hinzufuegen([str(pdf)])
    starte_lauf(app, app.analysieren)
    assert "in diesem Lauf ausgesetzt" in app.ki_status.cget("text")
    assert "KI-Zweitprüfung in diesem Lauf ausgesetzt" in app.letzter_dialog[2]
    starte_lauf(app, app.schwaerzen)
    assert "KI-Zweitprüfung in diesem Lauf ausgesetzt" in dialoge.liste[-1][2]


def test_ub04_gegenprobe_ohne_zeitueberschreitung_kein_hinweis(app, umgebung, monkeypatch, dialoge):
    class Dienst:
        def lauf_beginnen(self):
            pass

        def zeitueberschreitung(self):
            return None
    monkeypatch.setattr(gui._ki, "_DIENST", Dienst())
    app.ki_var.set(True)
    pdf = pdf_schreiben(umgebung["tmp"] / "a.pdf")
    monkeypatch.setattr(gui, "analysiere_pdf", fake_analyse_neu({"a.pdf": [FUND_NAME]}))
    monkeypatch.setattr(gui, "schwaerze_pdf", fake_schwaerzung_neu([]))
    app._pdfs_hinzufuegen([str(pdf)])
    starte_lauf(app, app.analysieren)
    starte_lauf(app, app.schwaerzen)
    assert "ausgesetzt" not in app.ki_status.cget("text")
    assert not any("ausgesetzt" in str(d[2]) for d in dialoge.liste)


def test_dk02_abbrechen_waehrend_die_namenserkennung_laedt(app, umgebung, monkeypatch, dialoge):
    """Die Namenserkennung lädt 3 s: „Abbrechen“ beendet den Lauf trotzdem in weniger als 1 s (vorher 3,3–3,6 s)."""
    pdf = pdf_schreiben(umgebung["tmp"] / "a.pdf")
    monkeypatch.setattr(gui, "lade_ner", lambda: time.sleep(3.0))
    monkeypatch.setattr(gui, "analysiere_pdf", fake_analyse_neu({"a.pdf": [FUND_NAME]}))
    app._pdfs_hinzufuegen([str(pdf)])
    assert app.kategorie_vars["namen"].get()
    vorher = app.laeufe_beendet
    app.analysieren()
    assert app.laeuft
    pumpe(app.root, timeout=0.4)
    beginn = time.monotonic()
    app.abbrechen()
    assert pumpe(app.root, lambda: app.laeufe_beendet > vorher, timeout=10)
    dauer = time.monotonic() - beginn
    assert dauer < 1.0, f"Abbrechen dauerte {dauer:.2f} s"
    assert pdf not in app.analyse_ergebnisse or app.analyse_ergebnisse[pdf].get("fehler")


def test_pruefgruende_anzeige_fasst_art9_zusammen():
    beide = [gui.GRUND_ART9_LESBAR, gui.GRUND_GESUNDHEIT_GESCHWAERZT, "Freigabe ausstehend", "Scan kaum lesbar"]
    assert gui.pruefgruende_anzeige(beide, ["Bisoprolol", "Bisoprolol", "Kardiologie"]) == [
        f"{gui.GRUND_ART9_TEILS} (lesbar: „Bisoprolol“, „Kardiologie“)", "Scan kaum lesbar"]
    assert gui.pruefgruende_anzeige([gui.GRUND_GESUNDHEIT_GESCHWAERZT]) == [gui.GRUND_GESUNDHEIT_GESCHWAERZT]
    assert gui.pruefgruende_anzeige([gui.GRUND_ART9_LESBAR], [f"B{i}" for i in range(6)], 4)[0].endswith(
        "„B3“ und 2 weitere)")
