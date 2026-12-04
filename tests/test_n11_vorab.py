"""Vorab-Nachbesserung der Nachbesserung 11 (0.9.2) auf dem zusammengeführten Stand.

V-A  Ein Code in Klammern bei einer Person ist ein Diagnoseschlüssel, auch wenn ihr Familienname zugleich eine
     Fahrzeugmarke ist („Mitarbeiter: Ole Lindner ⏎ Ihre Abwesenheit im März (F32)“): eine Marke zählt nur unmittelbar
     vor der Klammer in derselben Zeile (höchstens mit Modellangabe), und ein Wort, das Teil eines Personennamens ist
     (Vorname, Initiale, Anrede, Titel, Personenetikett oder Rolle davor; im Dokument als Name belegt), ist nie eine
     Marke. Die Gegenproben GU-07 (Baureihe, Gerät, Raum, Tarif) bleiben ohne Person im Dokument angeboten; mit Person
     seit Runde 4 (V-TW4-03) geschwärzt wie auf dad88a5.
V-B  Ein Kürzel aus zwei Großbuchstaben („MS“) ist in anderer Schreibweise an der Stelle einer Maßeinheit kein Kürzel
     („15,625 ms“, „114 ms je Aufruf“, „ms-Bereich“); echte Nennungen („MS“, „Diagnose: ms“) bleiben geschwärzt, längere
     Kürzel in jeder Schreibweise („copd“, „Aids“) wie auf allen Bezugsständen.
V-C  Ein Gruß- oder Dankeswort ist nie ein Allerwelts-Familienname der Form „Familienname, Vorname“ („Viele Grüße,
     Marit“: geschwärzt wird nur Marit, die Selbstkontrolle meldet „Grüße“ nicht); „Regen, Anna“ und „Huber, Max“
     bleiben ganz geschwärzt.
V-D  Großgeschriebene Wörter einer Aufzählung hinter einem Personenetikett (Zeugen, Beteiligte, Teilnehmer …) sind
     Namen – auch Gesundheits- und Alltagswörter („Zeugen: Krebs, Fieber“ vor einer Tarifübersicht mit Organfuß);
     hinter einem Gesundheitsetikett („Diagnosen: Krebs, Fieber“) bleiben sie Gesundheitsdaten, hinter einem
     Sachetikett („Zeugnisse: …“) und als Sachwort (Polizei, Keine, Fahrzeug) frei.
V-E  Auf Zeilen der Texterkennung meldet die Selbstkontrolle ein Versalwort hinter einem Rollen- oder Personenwort bzw.
     Etikett, das kein bekanntes Wort ist („Zeuge KINDL hat …“) – gemeldet, nie geschwärzt; bekannte Wörter
     (UNBEKANNT, POLIZEI, VERTRIEB) bleiben ohne Meldung.
Alle Namen, Codes, Anschriften und Werte sind frei erfunden."""

import fitz
import pytest

from anonymisierer import auftrag, muster, personenkontext, restrisiko, seitenmodell
from anonymisierer.analyse import analysiere_text
from anonymisierer.detektoren import wissen_kontext as wk
from anonymisierer.restrisiko import pruefe_text

ALLE = {k for k, _, _, _, an in muster.KATEGORIEN}


# ----------------------------------------------------------------------
# Hilfsfunktionen
# ----------------------------------------------------------------------
def _aktive(profil):
    if profil == "hoch":
        return auftrag.standard_kategorien()
    return auftrag.stufe_kategorien(auftrag.PROFILE, profil, ALLE)


def _funde(text, profil="hoch"):
    return analysiere_text(text, _aktive(profil), [], [], profil=profil)


def _stellen(funde, wert):
    """(Kategorie, angehakt) je Stelle, deren Text den Wert enthält."""
    return [(f["kategorie"], st.get("an", True)) for f in funde for st in f["stellen"]
            if wert in (st.get("text") or "")]


def _zustand_in(funde, wert) -> str:
    """„geschwaerzt“ (eine angehakte Stelle enthält den Wert), „angeboten“ (nur abgewählt) oder „frei“."""
    stellen = _stellen(funde, wert)
    if any(an for _, an in stellen):
        return "geschwaerzt"
    return "angeboten" if stellen else "frei"


def _uebersicht(funde):
    return [(f["kategorie"], [(st.get("text"), st.get("an", True)) for st in f["stellen"]]) for f in funde]


def _ocr_modell(zeilen):
    """Seitenmodell einer Seite der Texterkennung (je Zeile die Wörter mit Rahmen, Quelle „ocr“)."""
    doc = fitz.open()
    seite = doc.new_page(width=595, height=842)
    woerter = []
    for zi, inhalt in enumerate(zeilen):
        x, y = 72.0, 100.0 + 20 * zi
        for wi, w in enumerate(inhalt.split()):
            woerter.append((x, y, x + 5.0 * len(w), y + 9, w, zi, 0, wi))
            x += 5.0 * len(w) + 3
    m = seitenmodell.seite_aufbauen(seite, 0, ocr_woerter=woerter, ocr_quelle="ocr")
    doc.close()
    return m


# ----------------------------------------------------------------------
# V-A: Code in Klammern bei einer Person, deren Familienname eine Marke ist
# ----------------------------------------------------------------------
A10_GES_CODE = [
    # die fünf Werte der Differenzprobe A10 (Familie ges_code)
    ("Mitarbeiter: Ole Lindner\nIhre Abwesenheit im März (F32) haben wir erfasst.\n", "F32"),
    ("Mitarbeiter: Ole Lindner\nFehlzeit 2.3.–13.4. (F41)\n", "F41"),
    ("Mitarbeiter: Petra Lindner\nFrau Lindner (E11) hat den Termin abgesagt.\n", "E11"),
    ("Mitarbeiter: Sven Lindner\nFrau Lindner (J20) hat den Termin abgesagt.\n", "J20"),
    ("Mitarbeiter: Arne Lindner\nIhre Abwesenheit im März (M51) haben wir erfasst.\n", "M51"),
]


@pytest.mark.parametrize("text, code", A10_GES_CODE)
def test_va_a10_code_bei_person_mit_markennamen_geschwaerzt(text, code):
    funde = _funde(text)
    assert _zustand_in(funde, code) == "geschwaerzt", _uebersicht(funde)


_MARKEN_NAMEN = [("Jana", "Porsche"), ("Tim", "Benz"), ("Lea", "Opel"), ("Kai", "Ford"), ("Uwe", "Fendt"),
                 ("Ida", "Claas"), ("Ben", "Horch"), ("Ole", "Lindner")]
_CODES = ["F32", "F41", "E11", "J20", "M51", "G43", "K29", "F43"]
_FORMEN = {
    "etikett": "Mitarbeiterin: {vn} {nn}\nIhre Abwesenheit im März ({c}) haben wir erfasst.\n",
    "anrede": "Frau {nn} ({c}) hat den Termin abgesagt.\n",
    "titel": "Herr Dr. {nn} ({c}) fehlt seit Montag.\n",
    "vorname": "{vn} {nn} ({c}) ist seit 03.11. krankgeschrieben.\n",
    "initiale": "{i}. {nn} ({c}) ist seit 03.11. krankgeschrieben.\n",
    "rolle": "Kollegin {nn} ({c}) fehlt seit Montag.\n",
    "beleg": "Mitarbeiter: {vn} {nn}\n{nn} ({c}) fehlt seit Montag.\n",
    "beleg_vorname": "Mitarbeiter: {vn} {nn}\n{nn} {vn} ({c}) fehlt seit Montag.\n",
    "fehlzeit": "Mitarbeiter: {vn} {nn}\nFehlzeit {nn} 03.02.–14.02. ({c})\n",
}
VA_ABWANDLUNGEN = [pytest.param(form.format(vn=vn, nn=nn, i=vn[0], c=_CODES[k]), _CODES[k], id=f"{name}-{nn}")
                   for k, (vn, nn) in enumerate(_MARKEN_NAMEN) for name, form in _FORMEN.items()]


@pytest.mark.parametrize("text, code", VA_ABWANDLUNGEN)
def test_va_familienname_ist_marke_code_geschwaerzt(text, code):
    """Familienname = Marke der Wissensbasis (Porsche, Opel, Ford, Fendt, Claas, Lindner) oder nicht (Benz, Horch) –
    mit Etikett, Anrede, Titel, Vorname, Initiale, Rolle davor oder im Dokument als Name belegt."""
    funde = _funde(text)
    assert _zustand_in(funde, code) == "geschwaerzt", _uebersicht(funde)


@pytest.mark.parametrize("text, code", [
    # Familienname = Sachwort (Zimmer, Feld, Block, Haus): der Name davor zählt vor dem Sachwort
    ("Frau Zimmer (F32) hat den Termin abgesagt.\n", "F32"),
    ("Herr Max Feld (M54) kann am Montag nicht kommen.\n", "M54"),
    ("Mitarbeiterin: Eva Block\nIhre Abwesenheit im März (J06) haben wir erfasst.\n", "J06"),
    ("Herr Dr. Haus (F43) fehlt seit Montag.\n", "F43"),
    # die Marke steht in der Zeile davor bzw. weiter vorn in der Zeile, nicht direkt vor der Klammer
    ("Werkstatt Benz\nMitarbeiter Tim Kramer: Abwesenheit im März (F32)\n", "F32"),
    ("Firmenwagen Ford, Fahrer Kai Weber fehlt seit Montag (J20)\n", "J20"),
    ("Opel-Händler Tim Kramer, krank seit 03.11. (J20)\n", "J20"),
])
def test_va_sachwort_oder_marke_abseits_der_klammer(text, code):
    funde = _funde(text)
    assert _zustand_in(funde, code) == "geschwaerzt", _uebersicht(funde)


VA_GEGENPROBEN = [
    # registrierte GU-07-Tausche: Baureihe, Gerät, Raum, Tarif – ohne Person im Dokument
    ("Fahrzeug: BMW 320d Touring (G21), Erstzulassung 03/2021", "G21"),
    ("Ihr Tarif Komfort (T30) erstattet Brillen bis 300 EUR.", "T30"),
    ("Der Geschirrspüler meldet den Fehlercode (E24), ein Techniker kommt.", "E24"),
]

VA_MIT_PERSON = [
    # Nachbesserung 11, Runde 4 (V-TW4-03): dieselben Sachcodes mit Person im Dokument (auch deren Name eine Marke ist)
    # bleiben geschwärzt wie auf dad88a5 (G1)
    ("Sehr geehrter Herr Vogelsang,\nIhr BMW 320d Touring (G21) ist ab 01.01.2027 in Typklasse 18 eingestuft.", "G21"),
    ("Herr Max Huber, Fahrzeug BMW X5 xDrive30d (G05), Erstzulassung 06/2023", "G05"),
    ("Herr Max Huber, Schlepper Fendt 724 Vario (S45), Baujahr 2019", "S45"),
    ("Versicherungsnehmer: Rudolf Fendt\nMähdrescher Claas Lexion 760 (C76), Baujahr 2018", "C76"),
    ("Herr Ole Huber, Traktor Lindner Geotrac 84 (L84), Erstzulassung 05/2020", "L84"),
    ("Sehr geehrte Frau Brandl,\nIhr Opel Astra (K12) ist ab 01.01.2027 in Typklasse 17 eingestuft.", "K12"),
    ("Herr Tim Opel fährt einen Opel Astra (K12), Erstzulassung 2019", "K12"),
    ("Versicherungsnehmerin: Jana Porsche\nFahrzeug: Porsche 911 Carrera (P99), Erstzulassung 2020", "P99"),
    ("Versicherungsnehmer: Uwe Fendt\nSchlepper Fendt 724 Vario (S45), Baujahr 2019", "S45"),
    ("Versicherungsnehmer: Ottmar Schwaighofer\nBetroffen: Kühlschrank Liebherr (K22) und Waschmaschine Bosch (W46).",
     "K22"),
    ("Mitarbeiter Deniz Kaya – Büro im Zimmer (B12) des Erdgeschosses", "B12"),
]


@pytest.mark.parametrize("text, code", VA_GEGENPROBEN)
def test_va_gegenprobe_modellcode_bleibt_angeboten(text, code):
    """Nicht geheim (Baureihe, Gerät, Raum, Tarif): in „Hoch“ angeboten, in „Maximal“ geschwärzt."""
    funde = _funde(text)
    assert _zustand_in(funde, code) == "angeboten", _uebersicht(funde)
    assert _zustand_in(_funde(text, "maximal"), code) == "geschwaerzt"


@pytest.mark.parametrize("text, code", VA_MIT_PERSON)
def test_va_modellcode_bei_person_geschwaerzt(text, code):
    """Mit Person im Dokument (Brief, Antrag, Schadenmeldung): in „Hoch“ und „Maximal“ geschwärzt."""
    assert _zustand_in(_funde(text), code) == "geschwaerzt", _uebersicht(_funde(text))
    assert _zustand_in(_funde(text, "maximal"), code) == "geschwaerzt"


def test_va_marke_nur_in_derselben_zeile_direkt_vor_der_klammer():
    text = "Mitarbeiter: Ole Lindner\nIhre Abwesenheit im März (F32) haben wir erfasst.\n"
    s = text.index("F32")
    assert not wk._marke_davor(text, s)
    zeile = "Herr Ole Huber, Traktor Lindner Geotrac 84 (L84), Erstzulassung 05/2020"
    assert wk._marke_davor(zeile, zeile.index("L84"))
    anrede = "Frau Lindner (E11) hat den Termin abgesagt."
    assert not wk._marke_davor(anrede, anrede.index("E11"))


# ----------------------------------------------------------------------
# V-B: Kürzel aus zwei Großbuchstaben an der Stelle einer Maßeinheit
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, wert", [
    ("Diagnose: MS\nPatientin: Frau Erna Kollmannsberger\n", "MS"),
    ("Frau Kollmannsberger leidet seit 2019 an MS.\n", "MS"),
    ("Herr Brandl hatte im Oktober einen MS-Schub und war drei Wochen krankgeschrieben.\n", "MS"),
    ("Befund: seit 2019 MS, 2 MS-Schübe im letzten Jahr\nPatientin: Frau Erna Kollmannsberger\n", "MS"),
    ("Diagnose: ms\nPatient: Herr Quirin Hölzl\n", "ms"),
    ("Herr Brunnhuber leidet seit 2019 an ms.\n", "ms"),
    ("Medikation: ASS 100 mg täglich\nPatient: Herr Quirin Hölzl\n", "ASS"),
    ("Herr Brunnhuber leidet an KHK und COPD.\n", "COPD"),
    ("Herr Brunnhuber leidet seit 2019 an copd.\n", "copd"),
    ("Diagnose: khk\nPatient: Herr Quirin Hölzl\n", "khk"),
    ("Frau Lorch ist hiv-positiv, Erstdiagnose 2021.\n", "hiv"),
    ("Herr Huber leidet an Aids.\n", "Aids"),
    ("Frau Lorch ist an Covid-19 erkrankt und arbeitsunfähig bis 30.11.\n", "Covid-19"),
    ("Unser Sohn Ben hat ADHS und braucht eine Therapie.\n", "ADHS"),
])
def test_vb_kuerzel_echte_nennung_geschwaerzt(text, wert):
    funde = _funde(text)
    assert _zustand_in(funde, wert) == "geschwaerzt", _uebersicht(funde)


@pytest.mark.parametrize("text", [
    # T1 14034/14038: Millisekunden hinter einer Zahl
    "Befund der Gegenprüfung (Runde 3b): mit der Windows-Zählung der CPU-Zeit (GetProcessTimes zählt in Schritten von\n"
    "15,625 ms) las wachstum_messen ein wahres Wachstum von 1,2 als bis zu 1,6.\n",
    "Der Befund nachgestellt: gross braucht 0,5 bis 114 ms je Aufruf (die Muster-Tests 1,2 bis 114 ms), klein\n",
    "Diagnose der Störung: Laufzeit 12 ms statt 2 ms.\n",
    "Befund: Messung im ms-Bereich, keine Auffälligkeit der Anlage.\n",
    "Befund EKG: QRS 100 ms, PQ 160 ms, Sinusrhythmus.\n",
    "Befund der Messung: Antwortzeit in ms, Mittelwert 12.\n",
    "Befund: Auflösung 1 ms/Schritt, Latenz 15,6\u00a0ms im Mittel.\n",
])
def test_vb_millisekunden_sind_keine_diagnose(text):
    funde = _funde(text)
    assert _zustand_in(funde, "ms") == "frei", _uebersicht(funde)


@pytest.mark.parametrize("text, wert", [
    ("Arbeitsplatz von Frau Kaya: MS Office, zwei Bildschirme.\n", "MS"),
    ("Herr Brandl plant eine Kreuzfahrt mit der MS Amadea im Mai.\n", "MS"),
    ("Herr Brandl hatte noch ein Ass im Ärmel.\n", "Ass"),
    ("Ms. Taylor from the London office called.\n", "Ms"),
])
def test_vb_gegenprobe_kein_gesundheitsfund(text, wert):
    """Programm, Schiff, Spielkarte, Anrede: nie eine Diagnose oder ein Medikament."""
    funde = _funde(text)
    assert not [k for k, _ in _stellen(funde, wert) if k in muster.GESUNDHEIT], _uebersicht(funde)


def test_vb_schreibweise_regel():
    t = "Laufzeit 12 ms, im ms-Bereich; Diagnose: ms"
    a, b, c = t.index("ms"), t.index("ms-"), t.rindex("ms")
    assert not wk._schreibweise_passt("MS", "ms", t, a, a + 2)
    assert not wk._schreibweise_passt("MS", "ms", t, b, b + 2)
    assert wk._schreibweise_passt("MS", "ms", t, c, c + 2)
    assert wk._schreibweise_passt("MS", "MS", "12 MS", 3, 5)              # Versalien: immer das Kürzel
    assert wk._schreibweise_passt("COPD", "copd", "12 copd", 3, 7)        # längere Kürzel wie bisher
    assert wk._schreibweise_passt("Asthma", "asthma", "1 asthma", 2, 8)   # Einträge mit Kleinbuchstaben wie bisher


# ----------------------------------------------------------------------
# V-C: Gruß- und Dankeswörter sind kein Familienname der Form „Familienname, Vorname“
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, gruss, name", [
    ("Viele Grüße, Marit", "Grüße", "Marit"),
    ("Von: Kröger, Marit <marit.kroeger@web.de>\nBetreff: Zahnzusatz\nHallo Herr Steinbeis, anbei der HKP.\n"
     "Viele Grüße, Marit", "Grüße", "Marit"),
    ("Liebe Grüße, Ute", "Grüße", "Ute"),
    ("Beste Grüße, Jonas", "Grüße", "Jonas"),
    ("Herzliche Grüße, Bernd Krämer", "Grüße", "Bernd"),
    ("Danke, Anna", "Danke", "Anna"),
    ("Gruß, Heike\nTel. 0171 2345678", "Gruß", "Heike"),
])
def test_vc_grusswort_bleibt_lesbar_name_geschwaerzt(text, gruss, name):
    funde = _funde(text)
    assert _zustand_in(funde, name) == "geschwaerzt", _uebersicht(funde)
    assert _zustand_in(funde, gruss) == "frei", _uebersicht(funde)


@pytest.mark.parametrize("text, name", [
    # Gegenproben: Familienname, der zugleich Alltagswort ist, und gewöhnlicher Familienname
    ("Regen, Anna\nHauptstraße 3", "Regen"),
    ("Huber, Max\nHauptstraße 3", "Huber"),
    ("Kunde Wald, Petra (Versicherungsnehmerin)", "Wald"),
    # Kurzgruß am Zeilenanfang: Name geschwärzt wie auf allen Bezugsständen
    ("Vielen Dank für die Unterlagen.\nLG, Ute", "Ute"),
    ("Bis morgen.\nVG, Anna", "Anna"),
])
def test_vc_gegenprobe_familienname_geschwaerzt(text, name):
    funde = _funde(text)
    assert _zustand_in(funde, name) == "geschwaerzt", _uebersicht(funde)


@pytest.mark.parametrize("text, wort, gemeldet", [
    ("Mit freundlichen Grüßen\nViele Grüße, Anna", "Grüße", False),
    ("Viele Grüße, [PERSON A]", "Grüße", False),
    ("Danke, Anna Huber", "Danke", False),
    ("Schadenakte\nRegen, Anna\nHauptstraße 3", "Regen", True),
])
def test_vc_selbstkontrolle_meldet_grusswort_nicht(text, wort, gemeldet):
    lagen = [text[s:e] for s, e, _ in personenkontext.allerwelt_namenslagen(text)]
    assert (wort in lagen) is gemeldet, lagen


def test_vc_grusswort_regel():
    for w in ("Grüße", "Gruß", "Danke", "Dank", "Hallo", "Servus", "Moin"):
        assert personenkontext.grusswort(w), w
    for w in ("Regen", "Huber", "Wald", "Anna"):
        assert not personenkontext.grusswort(w), w


# ----------------------------------------------------------------------
# V-D: Aufzählung hinter einem Personenetikett
# ----------------------------------------------------------------------
T04V = ("Tarifübersicht Krankenzusatzversicherung Ambulant Plus\n"
        "Heilpraktiker: Akupunktur, Homöopathie und Osteopathie bis 800 EUR je Jahr.\n"
        "Sehhilfen: Brillen und Kontaktlinsen bis 250 EUR in zwei Jahren.\n"
        "Vorsorge: Schutzimpfungen und Krebsfrüherkennung zu 100 %.\n"
        "Psychotherapie: 20 Sitzungen je Kalenderjahr, Ergotherapie und Logopädie zu 80 %.\n\n"
        "Vorstand:\t\tAufsichtsrat:\t\tSitz der Gesellschaft:\n"
        "Dr. Henrike Lautenschlager\t\tProf. Dr. Gernot Wallisch\t\tNürnberg\n"
        "Quirin Abenthum\t\t(Vorsitzender)\t\tAmtsgericht Nürnberg HRB 30981")

VD_NAMEN = [
    ("Zeugen: Krebs, Fieber\n" + T04V, ["Krebs", "Fieber"]),
    ("Zeugen: Krebs, Fieber\n", ["Krebs", "Fieber"]),
    ("Zeugin: Frau Galle\nDer Unfall geschah am 03.11.2026 gegen 7 Uhr.\n", ["Galle"]),
    ("Beteiligte: Husten und Blase\nSchadenhergang: Auffahrunfall an der Ampel.\n", ["Husten", "Blase"]),
    ("Zeuge: Herr Krebs\nEr hat den Unfall beobachtet.\n", ["Krebs"]),
    ("Teilnehmer: Regen, Wald, Sonne\nProtokoll der Begehung am 12.10.2026\n", ["Regen", "Wald", "Sonne"]),
    ("Anwesende: Schnupfen, Herr Brandl, Frau Kerschbaum\n", ["Schnupfen", "Brandl", "Kerschbaum"]),
    ("Unfallgegner: Fieber\nFahrzeug: VW Golf, Kennzeichen unbekannt\n", ["Fieber"]),
    ("Geschädigte: Krebs\nSchaden: Glasbruch Küchenfenster\n", ["Krebs"]),
    ("Mitarbeiter: Galle, Husten\nAbteilung Vertrieb\n", ["Galle", "Husten"]),
    ("Fahrer: Regen\nSchadentag: 03.11.2026\n", ["Regen"]),
    ("Zeugen: Nachbarin Wald, Herr Sonne und Blase\n", ["Wald", "Sonne", "Blase"]),
    ("Teilnehmer: Regen, Wald und die Kollegen aus dem Innendienst\n", ["Regen", "Wald"]),
]


@pytest.mark.parametrize("text, werte", VD_NAMEN)
def test_vd_aufzaehlung_hinter_personenetikett_geschwaerzt(text, werte):
    funde = _funde(text)
    for wert in werte:
        assert _zustand_in(funde, wert) == "geschwaerzt", (wert, _uebersicht(funde))
        assert any(k == "namen" and an for k, an in _stellen(funde, wert)), (wert, _uebersicht(funde))


@pytest.mark.parametrize("text, werte", [
    ("Diagnosen: Krebs, Fieber\n", ["Krebs", "Fieber"]),
    ("Beschwerden: Husten, Fieber\n", ["Husten", "Fieber"]),
    ("Tarifübersicht Ambulant\nHeilpraktiker: Akupunktur, Homöopathie und Osteopathie bis 800 EUR je Jahr.\n",
     ["Akupunktur", "Homöopathie", "Osteopathie"]),
])
def test_vd_gegenprobe_gesundheitsetikett_bleibt_gesundheit(text, werte):
    """Hinter einem Gesundheits- oder Berufsetikett sind die Wörter Gesundheitsdaten bzw. Leistungen, keine Namen."""
    funde = _funde(text)
    for wert in werte:
        assert not any(k == "namen" for k, _ in _stellen(funde, wert)), (wert, _uebersicht(funde))
    if text.startswith("Diagnosen"):
        assert all(_zustand_in(funde, w) == "geschwaerzt" for w in werte), _uebersicht(funde)


@pytest.mark.parametrize("text, werte", [
    ("Zeugnisse: Abitur, Gesellenbrief\n", ["Abitur", "Gesellenbrief"]),
    ("Zeugen: Keine\nPolizei: nicht verständigt\n", ["Keine"]),
    ("Beteiligte: Fahrzeug A und Fahrzeug B\n", ["Fahrzeug"]),
    ("Teilnehmer: Polizei, Feuerwehr, Gutachter\n", ["Polizei", "Feuerwehr", "Gutachter"]),
    ("Versicherte Personen: Erwachsene, Kinder, Jugendliche\n", ["Erwachsene", "Kinder", "Jugendliche"]),
    ("Geschädigte: Stadtwerke Rosenheim\n", ["Stadtwerke", "Rosenheim"]),
    ("Anwesende: Vorstand, Betriebsrat\n", ["Vorstand", "Betriebsrat"]),
    ("Zeugen: Ja, siehe Anlage\n", ["Ja"]),
    # ein Satz statt einer Aufzählung, Mengen- und Verweiswörter, eine Firma mit Rechtsform
    ("Zeugen: Liegen nicht vor\nSchadentag: 03.11.2026\n", ["Liegen"]),
    ("Teilnehmer: Alle Mitarbeiter\nSchadentag: 03.11.2026\n", ["Alle", "Mitarbeiter"]),
    ("Beteiligte: Siehe Anlage\nSchadentag: 03.11.2026\n", ["Siehe", "Anlage"]),
    ("Gegner: Wohnbau GmbH\nSchadentag: 03.11.2026\n", ["Wohnbau"]),
])
def test_vd_gegenprobe_sachwoerter_frei(text, werte):
    funde = _funde(text)
    for wert in werte:
        assert _zustand_in(funde, wert) == "frei", (wert, _uebersicht(funde))


def test_vd_aufzaehlung_endet_an_der_anschrift():
    """Hinter dem Namen beginnt die Anschrift: die Straße bleibt eine Straße (kein Glied der Aufzählung)."""
    funde = _funde("Rechnungssteller: Dr. Hans Huber, Hauptstraße 1, 80331 München\n")
    assert not any(k == "namen" for k, _ in _stellen(funde, "Hauptstraße")), _uebersicht(funde)
    assert any(k == "strasse" for k, _ in _stellen(funde, "Hauptstraße 1")), _uebersicht(funde)


# ----------------------------------------------------------------------
# V-E: Versalwort hinter Rolle oder Anrede auf Zeilen der Texterkennung
# ----------------------------------------------------------------------
_W = None


def _wissen():
    global _W
    if _W is None:
        _W = restrisiko._Wissen(restrisiko._wissen_laden())
    return _W


def _ocr_verdacht(zeile):
    m = _ocr_modell(["Schadenmeldung Hausrat", zeile, "Der Wasserschaden entstand am 12.11.2026 im Keller."])
    return [v.text for v in restrisiko._seite_pruefen(m, _wissen())]


@pytest.mark.parametrize("zeile, wert", [
    ("Zeuge KINDL hat den Unfall gesehen.", "KINDL"),
    ("Zeuge: KINDL", "KINDL"),
    ("Kunde PFANZELT hat angerufen.", "PFANZELT"),
    ("Nachbar KREIL hat den Rauch gesehen.", "KREIL"),
    ("Versicherungsnehmer HUEBL", "HUEBL"),
    ("Herr KINDL hat angerufen.", "KINDL"),
    ("Zeugin HUBMER hat den Unfall gesehen.", "HUBMER"),
])
def test_ve_versalname_hinter_rolle_auf_ocr_zeile_gemeldet(zeile, wert):
    verdacht = _ocr_verdacht(zeile)
    assert any(wert in v for v in verdacht), verdacht


@pytest.mark.parametrize("zeile, wert", [
    ("Zeuge UNBEKANNT", "UNBEKANNT"),
    ("Zeuge KEINER", "KEINER"),
    ("Kunde SEIT 2019", "SEIT"),
    ("Mitarbeiter VERTRIEB", "VERTRIEB"),
    ("Zeuge POLIZEI", "POLIZEI"),
    ("Herr DOKTOR", "DOKTOR"),
    ("Kunde VERSICHERUNG", "VERSICHERUNG"),
    ("Fahrer UNFALL", "UNFALL"),
])
def test_ve_gegenprobe_bekanntes_versalwort_ohne_meldung(zeile, wert):
    verdacht = _ocr_verdacht(zeile)
    assert not any(wert in v for v in verdacht), verdacht


def test_ve_textebene_und_ocr_zeile_gleich():
    """Auf der Textebene meldete die Selbstkontrolle den Fall schon (Rolle davor); jetzt auch auf der OCR-Zeile."""
    text = "Schadenmeldung Hausrat\nZeuge KINDL hat den Unfall gesehen.\n"
    assert any("KINDL" in v.text for v in pruefe_text(text))
    assert "KINDL" in " ".join(_ocr_verdacht("Zeuge KINDL hat den Unfall gesehen."))
