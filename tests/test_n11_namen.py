"""Nachbesserung 11 (0.9.2), Strang Namen, Organe, Selbstkontrolle, Laufzeit und Robustheit (Befunde der Abnahme 10).

- A10-P05: Nr. 6 nur für Vorstand, Aufsichtsrat und Geschäftsführung eines Unternehmens – persönlich haftende
  Gesellschafter, Vereine (e. V., VR), Genossenschaften (eG, GnR) und Partnerschaftsgesellschaften (PartG, PR) bleiben
  geschwärzt wie in 0.9.0; die Selbstkontrolle meldet sie.
- A10-P06: Endzeichen eines Worts in Versalien („PERSONAJ“, „ORTI“) gelten nur dann als verlesene Klammer eines
  Platzhalters, wenn das Wort aus der Texterkennung stammt und an eine Schwärzung oder einen Platzhalter grenzt.
- A10-L01: ein Kunde (Kundenliste) oder ein Name der Immer-Liste in Kurzform im Organblock („R. Danner“, „Dr. Danner“)
  sperrt Nr. 6 im ganzen Dokument; die Selbstkontrolle behält dann ihren Verdacht (organe=False).
- Familiennamen, die zugleich Alltagswörter sind (Regen, Wald, Morgen, Wasser): in belegter Lage geschwärzt, in
  namenstypischer Lage gemeldet, sonst frei; Anschrift mit Hausnummer in der Folgezeile; Zugangscode in der Folgezeile.
- Laufzeit: A10-LZ-01 (gf_anschrift_komma), GT-03-Restform („Vorstand ( ):Huber, “), A10-LZ-02 (abgeschnittener Text
  eines Formularfelds je Lauf statt je Glyphe) – Wachstum und Gleichheit mit dem bisherigen Ablauf.
- A10-RB-01: _pool_beenden wartet auf den Verwaltungsfaden des Pools (vor shutdown() gemerkt).

Wachstumstests lastunabhängig über zeitmessung.wachstum_messen (n gegen 8n bzw. 4n). Alle Namen, Firmen, Nummern und
Anschriften sind frei erfunden."""
import random
import re
import threading
import time

import fitz
import pytest

from anonymisierer import analyse, kennungsformen, namen, ocr, personenkontext, restrisiko, schwaerzung, seitenmodell
from anonymisierer import auftrag as A
from anonymisierer.analyse import analysiere_pdf, analysiere_text
from anonymisierer.detektoren import struktur_adresse, struktur_brief
from anonymisierer.restrisiko import pruefe_text
from conftest import braucht_modell
from test_gegenpruefung_organe import BRIEF, FUSS_REGISTER, _kundenliste, _zustaende

AKT = set(A.standard_kategorien())


def _verdacht(text, **kw) -> list:
    return [v.text for v in pruefe_text(text, **kw)]


def _gemeldet(text, wert, **kw) -> bool:
    return any(wert in v or (len(v) >= 3 and v in wert) for v in _verdacht(text, **kw))


def _wachstum(klein, gross, faktor, schranke):
    import zeitmessung
    klein()
    return zeitmessung.wachstum_messen(klein, gross, faktor, wiederholungen=1, schranke=schranke)


# ----------------------------------------------------------------------
# A10-P05: persönlich haftende Gesellschafter, Vereine, Genossenschaften und Partnerschaften sind nicht Nr. 6
# ----------------------------------------------------------------------
P05_GESCHWAERZT = {
    "phg_person": (BRIEF + "Brettschneider Logistik KG · Sitz Kiel · Amtsgericht Kiel HRA 4410\nPersönlich haftender "
                           "Gesellschafter: Jonas Brettschneider", ["Brettschneider"]),
    "verein_vr": (BRIEF + "Sportverein Blau-Weiß Moosach e. V. · Amtsgericht München VR 20155\nVorstand: Dieter "
                          "Kranzberger, Ute Hollerbach", ["Kranzberger", "Hollerbach"]),
    "genossenschaft_gnr": (BRIEF + "Raiffeisenbank Ampertal eG · Amtsgericht München GnR 1234\nVorstand: Markus "
                                   "Pfisterer, Sabine Lindmayr · Aufsichtsratsvorsitzender: Georg Haslbeck",
                           ["Pfisterer", "Lindmayr", "Haslbeck"]),
    "partnerschaft_pr": (BRIEF + "Steuerkanzlei Hollweck & Partner PartG mbB · Amtsgericht München PR 1234\n"
                                 "Geschäftsführung: Florian Hollweck, Andrea Seiderer", ["Hollweck", "Seiderer"]),
    # Verein im Briefkopf, im Fuß nur „Amtsgericht“ ohne Rechtsform eines Unternehmens
    "verein_kopf": ("Förderverein Grundschule Haunstetten e. V.\n\nSehr geehrter Herr Seefeld,\nvielen Dank für Ihre "
                    "Nachricht.\nMit freundlichen Grüßen\n\nVorstand: Klaus Brandstetter, Maria Obermeier · "
                    "Amtsgericht Augsburg", ["Brandstetter", "Obermeier"]),
    # Verein ohne Kürzel, nur das Register ausgeschrieben
    "vereinsregister": (BRIEF + "Kleingartenfreunde Lechhausen · Vereinsregister Amtsgericht Augsburg\nVorstand: "
                                "Hubert Seitlinger, Monika Brunnhuber", ["Seitlinger", "Brunnhuber"]),
}
P05_LESBAR = {
    # Versicherungsverein auf Gegenseitigkeit: ein Unternehmen (Handelsregister B)
    "vvag_hrb": (BRIEF + "Isar Versicherungsverein a. G. · Sitz München · Amtsgericht München HRB 5510\nVorstand: Dr. "
                         "Bernhard Kolbinger, Ines Wachtl", ["Kolbinger", "Wachtl"]),
    # Brief eines Versicherers (AG, HRB) an einen Verein: der Fuß gehört dem Unternehmen
    "verein_als_kunde": ("Turnverein Bergheim e. V.\nz. Hd. Herrn Seefeld\nGartenweg 4\n50126 Bergheim\n\nSehr geehrter "
                         "Herr Seefeld,\nanbei die Police für Ihren Verein.\nMit freundlichen Grüßen\nIhre Hanseatische "
                         "Sachversicherung\n\n" + FUSS_REGISTER + "\nVorstand: Dr. Uwe Linke, Renate Kolbe",
                         ["Linke", "Kolbe"]),
    "gmbh": ("Sehr geehrte Frau Kranich,\nanbei das Angebot.\n\nMaklerbüro Alpenblick GmbH · Geschäftsführer: Tobias "
             "Sonnleitner · Registergericht Augsburg HRB 4711", ["Sonnleitner"]),
}


@braucht_modell
@pytest.mark.parametrize("fall", sorted(P05_GESCHWAERZT))
def test_p05_organe_ohne_unternehmen_bleiben_geschwaerzt(fall):
    text, werte = P05_GESCHWAERZT[fall]
    for abgewaehlt in (True, False):
        z = _zustaende(text, werte + ["Seefeld"], abgewaehlt=abgewaehlt)
        assert set(z.values()) == {"weg"}, (fall, z)


@braucht_modell
@pytest.mark.parametrize("fall", sorted(P05_LESBAR))
def test_p05_gegenprobe_organe_eines_unternehmens_bleiben_nr6(fall):
    """Die enge Nr. 6 bleibt für Unternehmen (AG, GmbH, VVaG mit Handelsregister) – die Rücknahme betrifft nur pHG,
    Vereine, Genossenschaften und Partnerschaften."""
    text, werte = P05_LESBAR[fall]
    z = _zustaende(text, werte)
    assert set(z.values()) == {"frei"}, (fall, z)


@pytest.mark.parametrize("etikett", ["Persönlich haftende Gesellschafterin:", "persönlich haftender Gesellschafter:",
                                     "Komplementärin:", "Komplementär-GmbH:", "Inhaber:", "Prokura:"])
def test_p05_kein_organ_etikett(etikett):
    assert not personenkontext.ORGAN_ETIKETT_RE.search(etikett + " Jonas Brettschneider")


@pytest.mark.parametrize("etikett", ["Vorstand:", "Vorsitzender des Aufsichtsrats:", "Geschäftsführerin:",
                                     "Geschäftsführung (gemeinsam):"])
def test_p05_organ_etikett_bleibt(etikett):
    assert personenkontext.ORGAN_ETIKETT_RE.search(etikett + " Jonas Brettschneider")


@pytest.mark.parametrize("zeile", ["Amtsgericht München VR 20155", "GnR 1234", "PR 1234", "Partnerschaftsregister",
                                   "VR-Nr. 4433"])
def test_p05_registerkuerzel_keine_pflichtangabe(zeile):
    """Wie in 0.9.0: VR, GnR, PR mit Nummer und das Partnerschaftsregister machen eine Zeile nicht zur Pflichtangabe
    (das Amtsgericht davor schon)."""
    ohne_gericht = zeile.replace("Amtsgericht München ", "")
    assert not personenkontext._PFLICHTANGABE_RE.search(ohne_gericht), zeile


@pytest.mark.parametrize("text", ["Sportverein Moosach e. V.", "Sportverein Moosach e.V.", "Raiffeisenbank Ampertal eG",
                                  "VR 20155", "GnR 1234", "PR 77", "Vereinsregister", "Genossenschaftsregister",
                                  "Partnerschaftsregister", "PartG mbB", "eingetragener Verein", "Turnverein",
                                  "Wohnungsbaugenossenschaft", "Partnerschaftsgesellschaft"])
def test_p05_merkmal_kein_unternehmen(text):
    assert personenkontext._ORGAN_KEIN_UNTERNEHMEN_RE.search(text), text


@pytest.mark.parametrize("text", ["Isar Versicherungsverein a. G.", "Vereinbarung vom 3. März", "PR-Abteilung",
                                  "Vorstand: Dr. Uwe Linke", "Hanseatische Sachversicherung AG", "VRB 12", "Prag 1"])
def test_p05_merkmal_kein_unternehmen_gegenproben(text):
    assert not personenkontext._ORGAN_KEIN_UNTERNEHMEN_RE.search(text), text


@braucht_modell
@pytest.mark.parametrize("fall", ["phg_person", "verein_vr", "genossenschaft_gnr", "partnerschaft_pr"])
def test_p05_selbstkontrolle_meldet_ungeschwaerzte_namen(fall):
    """Die Selbstkontrolle nimmt diese Namen nicht mehr als Organ aus: stünden sie ungeschwärzt in der Ausgabe, meldet
    sie sie (vorher filterte organ_spannen sie still weg)."""
    text, werte = P05_GESCHWAERZT[fall]
    for w in werte:
        assert _gemeldet(text, w), (fall, w, _verdacht(text))


# ----------------------------------------------------------------------
# A10-L01: Kunde bzw. Immer-Liste in Kurzform im Organblock
# ----------------------------------------------------------------------
def _vers_organe(organe):
    return BRIEF + FUSS_REGISTER + "\nVorstand: Dr. Uwe Linke, " + organe


@braucht_modell
@pytest.mark.parametrize("organe", ["R. Danner", "Dr. R. Danner", "Prof. Dr. R. Danner", "Dr. Danner", "Rolf Danner"])
def test_l01_kurzform_eines_kunden_sperrt_nr6(tmp_path, organe):
    text = _vers_organe(organe)
    kl = _kundenliste(tmp_path, [("Rolf", "Danner")])
    assert _zustaende(text, ["Linke", "Danner"], kundenliste=kl) == {"Linke": "weg", "Danner": "weg"}
    assert _zustaende(text, ["Linke", "Danner"], immer=["Rolf Danner"]) == {"Linke": "weg", "Danner": "weg"}
    # ohne Liste: Nr. 6 wie bisher
    assert _zustaende(text, ["Linke", "Danner"]) == {"Linke": "frei", "Danner": "frei"}


@braucht_modell
def test_l01_gegenproben_anderer_vorname(tmp_path):
    """Ein anderer Vorname ist eine andere Person: „Petra Danner“ zum Kunden „Rolf Danner“, „P. Danner“ zum Eintrag
    „Rolf Danner“ der Immer-Liste (deren Vornamen sind bekannt; die Kundenliste kennt nur Prüfwerte, dort zählt jede
    Initiale als verträglich)."""
    kl = _kundenliste(tmp_path, [("Rolf", "Danner")])
    assert _zustaende(_vers_organe("Petra Danner"), ["Linke", "Danner"], kundenliste=kl) == {"Linke": "frei",
                                                                                           "Danner": "frei"}
    assert _zustaende(_vers_organe("P. Danner"), ["Linke", "Danner"], immer=["Rolf Danner"]) == {"Linke": "frei",
                                                                                                "Danner": "frei"}
    assert _zustaende(_vers_organe("P. Danner"), ["Linke", "Danner"], kundenliste=kl) == {"Linke": "weg",
                                                                                         "Danner": "weg"}


@pytest.mark.parametrize("zeile, treffer", [
    ("Vorstand: R. Danner, Petra Kolbe", True),
    ("Vorstand: Dr. Danner (Vors.), Petra Kolbe", True),
    ("Vorstand: Prof. Dr. R. Danner", True),
    ("Vorstand: Rolf Danner", True),
    ("Vorstand: Danner, Kolbe", True),
    ("Vorstand: P. Danner, Petra Kolbe", False),
    ("Vorstand: Petra Danner", False),
    ("Vorstand: Dr. Uwe Linke, Renate Kolbe", False),
])
def test_l01_kurzform_treffer_immer_liste(zeile, treffer):
    immer = analyse._immer_namen(["Rolf Danner"])
    assert analyse._organ_kurzform_treffer(zeile, [(0, len(zeile))], None, immer) is treffer, zeile


@braucht_modell
def test_l01_selbstkontrolle_behaelt_verdacht_bei_gesperrter_nr6():
    """organe=False (Analyse hat Nr. 6 gesperrt): die Organnamen bleiben verdächtig; organe=True wie bisher."""
    text = _vers_organe("R. Danner")
    assert not _gemeldet(text, "Linke")
    assert _gemeldet(text, "Linke", organe=False) and _gemeldet(text, "Danner", organe=False), _verdacht(text,
                                                                                                    organe=False)


def _organ_brief_pdf(pfad, organe):
    doc = fitz.open()
    s = doc.new_page(width=595, height=842)
    zeilen = ["Maklerbüro Seefeld", "Deichstraße 9", "28203 Bremen", "", "Sehr geehrter Herr Seefeld,",
              "vielen Dank für Ihre Nachricht. Wir haben die Änderung vorgemerkt.", "Mit freundlichen Grüßen",
              "Ihre Hanseatische Sachversicherung"]
    for i, z in enumerate(zeilen):
        s.insert_text((60, 90 + 16 * i), z, fontsize=10, fontname="helv")
    s.insert_text((60, 790), FUSS_REGISTER, fontsize=7, fontname="helv")
    s.insert_text((60, 800), "Vorstand: Dr. Uwe Linke, " + organe, fontsize=7, fontname="helv")
    doc.save(pfad)
    doc.close()
    return pfad


@braucht_modell
def test_l01_schwaerzung_uebergibt_organe_false(tmp_path, monkeypatch):
    """Der Vermerk der Analyse (Modell.organ_gesperrt) erreicht die Selbstkontrolle der Ausgabe: restrisiko_pruefen
    bekommt organe=False, ohne Kurzform-Treffer nicht."""
    gesehen = []
    original = schwaerzung._restrisiko.restrisiko_pruefen

    def mitschreiben(*args, **kw):
        gesehen.append(kw.get("organe", True))
        return original(*args, **kw)
    monkeypatch.setattr(schwaerzung._restrisiko, "restrisiko_pruefen", mitschreiben)
    kl = _kundenliste(tmp_path, [("Rolf", "Danner")])
    for organe, kunden, erwartet in (("R. Danner", kl, False), ("Petra Danner", kl, True)):
        pdf = _organ_brief_pdf(tmp_path / f"brief_{erwartet}.pdf", organe)
        e = analysiere_pdf(pdf, AKT, [], [], profil="hoch", kundenliste=kunden)
        assert not e.get("fehler"), e.get("fehler")
        assert bool(getattr(e["modell"], "organ_gesperrt", False)) is not erwartet
        au, _ = A.standard_auftrag(dict(e, funde=list(e["funde"])), schwaerzung.schwaerze_pdf)
        par = A.schwaerz_parameter(au, A.STANDARD_FREIGABE, A.STANDARD_PROFIL, schwaerzung.schwaerze_pdf)
        gesehen.clear()
        out = schwaerzung.schwaerze_pdf(str(pdf), au["funde"], ziel_ordner=str(tmp_path / "aus"), **par)
        assert out.get("fehler") is None, out
        assert gesehen == [erwartet], (organe, gesehen)


# ----------------------------------------------------------------------
# A10-P06: Endzeichen nur bei Wörtern der Texterkennung an einer Schwärzung bzw. einem Platzhalter abschneiden
# ----------------------------------------------------------------------
@pytest.mark.parametrize("wort", ["PERSONAJ", "ORTI", "KREIL", "PERL", "MANDL", "KINDL"])
def test_p06_ohne_abschneiden_kein_bruchstueck(wort):
    assert not restrisiko._platzhalter_bruchstueck(wort, abschneiden=False)
    assert not restrisiko._platzhalter_bruchstueck(wort, abschneiden=lambda: False)


@pytest.mark.parametrize("wort", ["PERS", "PERSONA", "STEUER-ID", "[PLZ", "ORT]"])
def test_p06_genauer_anfang_eines_platzhalters_bleibt_bruchstueck(wort):
    aufgerufen = []
    assert restrisiko._platzhalter_bruchstueck(wort, abschneiden=lambda: aufgerufen.append(1) or False)
    assert not aufgerufen or wort.endswith("]")          # die Lage wird nur bei möglichem Abschneiden geprüft


@pytest.mark.parametrize("wort", ["ORTMANN", "FINK", "STEUERNAGEL"])
def test_p06_korrektur_ortmann_fink_bleibt(wort):
    for abschneiden in (True, False):
        assert not restrisiko._platzhalter_bruchstueck(wort, abschneiden=abschneiden)


@pytest.mark.parametrize("text, wert", [
    ("Die Familie KREIL wohnt seit 2019 in der Wohnung.", "KREIL"),
    ("Sachbearbeiter: PERL\nTelefon 0821 44 55", "PERL"),
    ("Mit freundlichen Grüßen\nMANDL", "MANDL"),
    ("Versicherungsnehmer: KINDL, Anna", "KINDL"),
])
def test_p06_versalnamen_der_textebene_werden_gemeldet(text, wert):
    assert _gemeldet(text, wert), _verdacht(text)


def _ocr_modell(zeilen):
    doc = fitz.open()
    seite = doc.new_page(width=595, height=842)
    woerter = []
    for zi, (x0, y, inhalt) in enumerate(zeilen):
        x = x0
        for wi, w in enumerate(inhalt.split()):
            woerter.append((x, y, x + 5.0 * len(w), y + 9, w, zi, 0, wi))
            x += 5.0 * len(w) + 3
    m = seitenmodell.seite_aufbauen(seite, 0, ocr_woerter=woerter, ocr_quelle="ocr")
    doc.close()
    return m, woerter


def test_p06_ocr_bruchstueck_an_schwaerzung_ja_frei_stehend_nein():
    """Auf einer Seite der Texterkennung: „PERSONAJ“ auf einer Schwärzung (verlesener Platzhalter) bleibt ohne Meldung;
    dasselbe Wort ohne Schwärzung daneben und „KREIL“ werden gemeldet."""
    m, woerter = _ocr_modell([(72, 100, "Sehr geehrte Damen und Herren,"),
                              (72, 120, "Herr PERSONAJ hat am 3. März angerufen."),
                              (72, 140, "Die Familie KREIL wohnt seit 2019 in der Wohnung."),
                              (72, 160, "Herr PERSONAJ meldete den Schaden.")])
    w = restrisiko._Wissen(restrisiko._wissen_laden())
    b = [x for x in woerter if x[4] == "PERSONAJ"][0]
    schwaerzung_rechteck = fitz.Rect(b[0] - 1, b[1] - 1, b[2] + 1, b[3] + 1)
    verdacht = restrisiko._seite_pruefen(m, w, platzhalter=["[PERSON A]"], schwaerzungen=[schwaerzung_rechteck])
    zeilen_y = {v.text: [r.y0 for r in v.rechtecke] for v in verdacht}
    assert "KREIL" in zeilen_y, verdacht
    personaj = [v for v in verdacht if v.text == "PERSONAJ"]
    assert len(personaj) == 1 and all(r.y0 > 150 for r in personaj[0].rechtecke), [(v.text, v.rechtecke)
                                                                                   for v in verdacht]
    ohne = restrisiko._seite_pruefen(m, w, platzhalter=["[PERSON A]"], schwaerzungen=[])
    assert sum(v.text == "PERSONAJ" for v in ohne) == 2


# ----------------------------------------------------------------------
# Familiennamen, die zugleich Alltagswörter sind (KI aus)
# ----------------------------------------------------------------------
K = "Schadenakte Hausrat 2026\n"
ALLTAG_WEG = [
    ("A. Regen hat am Telefon den Schaden gemeldet.", "Regen"),
    ("B. Morgen hat den Antrag unterschrieben.", "Morgen"),
    ("Anna Regen hat am Telefon den Schaden gemeldet.", "Regen"),
    ("Gestern rief Petra Wald wegen des Schadens an.", "Wald"),
    ("Versicherte Personen:\nRegen, Anna\nRegen, Paul", "Regen"),
    ("Wald, Petra (Versicherungsnehmerin)", "Wald"),
    ("Kunde Morgen, Anna meldete den Wasserschaden.", "Morgen"),
    ("Mieterin Wald, Petra meldete den Schaden am 3. März.", "Wald"),
    ("Mitversicherte Personen:\nWasser, Lukas\nWasser, Emma", "Wasser"),
    ("Wohnhaft:\nAm Gries\n7, 84028 Landshut", "Gries"),
]
ALLTAG_GEMELDET = [
    ("Kreszenz Regen hat am Telefon den Schaden gemeldet.", "Regen"),
    ("Familie Regen ist am 3. März umgezogen.", "Regen"),
    ("Wir bitten um Rückmeldung.\nMit freundlichen Grüßen\nRegen", "Regen"),
    ("Der Schlüssel liegt beim Wald im Stall.", "Wald"),
    ("Gestern Kunde Morgen per Post zugeschickt.", "Morgen"),
    ("Danach Kunde Regen zur Prüfung übergeben.", "Regen"),
    ("Heute Mieterin Wald zur Unterschrift vorgelegt.", "Wald"),
]
ALLTAG_FREI = [
    ("Gestern Regen, heute Sonne.", ["Regen", "Sonne"]),
    ("Familie und Beruf lassen sich gut vereinbaren.", ["Familie", "Beruf"]),
    ("Am Morgen war der Keller nass.", ["Morgen"]),
    ("Der Gutachter kommt morgen früh um 8 Uhr.", ["morgen"]),
    ("Der Regen hat den Keller überflutet.", ["Regen"]),
    ("Der Baum im Wald ist auf das Dach gestürzt.", ["Wald"]),
    ("Schäden durch Naturereignisse, z. B. Regen oder Hagel, sind versichert.", ["Regen"]),
    ("A. Leistungen\nB. Beitrag\nC. Anlage", ["Beitrag", "Anlage"]),
    ("Regen, Sonne und Wind wechselten sich ab.", ["Regen", "Sonne"]),
    ("Beim Einparken in der Garage entstand ein Kratzer.", ["Einparken"]),
]


@braucht_modell
@pytest.mark.parametrize("text, wert", ALLTAG_WEG)
def test_alltagsname_in_belegter_lage_geschwaerzt(text, wert):
    assert _zustaende(K + text, [wert]) == {wert: "weg"}


@braucht_modell
@pytest.mark.parametrize("text, wert", ALLTAG_GEMELDET)
def test_alltagsname_in_namenstypischer_lage_mindestens_gemeldet(text, wert):
    assert _zustaende(K + text, [wert])[wert] in ("weg", "gemeldet")


@braucht_modell
@pytest.mark.parametrize("text, werte", ALLTAG_FREI)
def test_alltagswort_gegenproben_frei(text, werte):
    z = _zustaende(K + text, werte)
    assert set(z.values()) == {"frei"}, z


@braucht_modell
@pytest.mark.parametrize("text, wert", [
    ("Unterlagen: 1. Antrag 2. Vollmacht, Birgit unterschreibt", "Vollmacht"),   # Aufzählung, dahinter ein neuer Satz
    ("Versicherte Personen:\n1. Regen, Anna\n2. Regen, Paul", "Regen"),             # Laufnummer: mehrdeutig
    ("Regen, Anna hat angerufen.", "Regen"),                                         # kein eigener Eintrag
])
def test_alltagsname_mehrdeutige_komma_lage_gemeldet_nicht_geschwaerzt(text, wert):
    """„Allerweltswort, Vorname“ wird nur als eigener Eintrag geschwärzt (Zeilen-/Zellenanfang oder hinter einem
    Etikett, der Vorname schließt den Eintrag ab) bzw. hinter einem Personenwort; in einer Aufzählung hinter einer
    Laufnummer oder vor einem neuen Satz meldet die Selbstkontrolle (Grundsatz P2; tests/test_personen_domaene.py
    test_befund_10_laufnummer_gegenproben)."""
    assert _zustaende(K + text, [wert]) == {wert: "gemeldet"}


@pytest.mark.parametrize("wort, erwartet", [("Regen", True), ("Wald", True), ("Morgen", True), ("Wasser", True),
                                            ("Sonne", False), ("Gries", False), ("Leistungen", False),
                                            ("Wasserschaden", False), ("REGEN", False), ("regen", False)])
def test_allerwelt_familienname(wort, erwartet):
    assert personenkontext.allerwelt_familienname(wort) is erwartet


@pytest.mark.parametrize("text, wort, gemeldet", [
    ("Familie Regen ist umgezogen.", "Regen", True),
    ("Familie Regen: Antrag liegt vor", "Regen", False),
    ("Regen, [PERSON A]", "Regen", True),
    ("Kunde Wald, Petra", "Wald", True),
    ("Der Schlüssel liegt beim Wald im Stall.", "Wald", True),
    ("Beim Einparken im Stall entstand ein Kratzer.", "Einparken", False),
    ("Mit freundlichen Grüßen\n\nMorgen", "Morgen", True),
    ("A. Leistungen\nB. Beitrag", "Beitrag", False),
    ("Schäden durch z. B. Regen oder Hagel", "Regen", False),     # Abkürzung, keine Initiale
    ("vgl. A. Regen 2019", "Regen", True),                         # Zitat: der Name einer Person
    ("Gestern Regen, heute Sonne.", "Regen", False),
])
def test_allerwelt_namenslagen(text, wort, gemeldet):
    lagen = [text[s:e] for s, e, _ in personenkontext.allerwelt_namenslagen(text)]
    assert any(wort in x for x in lagen) is gemeldet, lagen


def test_alltagsname_auf_ocr_zeilen_gemeldet():
    """Dieselben Lagen auf einer Seite der Texterkennung (Wörter der OCR): gemeldet, Gegenproben nicht."""
    m, _ = _ocr_modell([(72, 100, "Schadenakte Hausrat 2026"), (72, 120, "Familie Regen ist am 3. März umgezogen."),
                        (72, 140, "Der Schlüssel liegt beim Wald im Stall."),
                        (72, 160, "Gestern Regen, heute Sonne."), (72, 180, "Am Morgen war der Keller nass.")])
    w = restrisiko._Wissen(restrisiko._wissen_laden())
    texte = [(v.text, round(v.rechtecke[0].y0)) for v in restrisiko._seite_pruefen(m, w) if v.rechtecke]
    assert any(t == "Regen" and y < 130 for t, y in texte), texte
    assert any(t == "Wald" for t, _ in texte), texte
    assert not any(y > 150 for _, y in texte), texte


@pytest.mark.parametrize("text, erwartet", [
    ("Wohnhaft:\nAm Gries\n7, 84028 Landshut", ["Am Gries", "7"]),
    ("Anschrift:\nIm Winkel\n12a, 93047 Regensburg", ["Im Winkel", "12a"]),
    ("Wohnhaft:\nAm Gries\n7, [PLZ ORT]", ["Am Gries", "7"]),
])
def test_anschrift_hausnummer_in_der_folgezeile(text, erwartet):
    gefunden = [text[s:e] for s, e in kennungsformen.strasse_folgezeile(text)]
    assert gefunden == erwartet, gefunden


@pytest.mark.parametrize("text", ["Am Ende\n3 Monate Wartezeit", "Im Anhang\n2, 3 und 4", "Am Morgen\n7 Uhr",
                                  "Am Gries 7, 84028 Landshut"])
def test_anschrift_folgezeile_gegenproben(text):
    assert kennungsformen.strasse_folgezeile(text) == []


@braucht_modell
def test_anschrift_folgezeile_geschwaerzt_und_gemeldet():
    text = K + "Wohnhaft:\nAm Gries\n7, 84028 Landshut"
    assert _zustaende(text, ["Gries"]) == {"Gries": "weg"}
    assert _gemeldet("Wohnhaft:\nAm Gries\n7, [PLZ ORT]", "Gries", platzhalter=["[PLZ ORT]"])


# ----------------------------------------------------------------------
# GP-V01-Rest: Zugangscode hinter „Zum Öffnen …:“ in der Folgezeile
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, wert", [("Zum Öffnen der Garage:\n4455", "4455"),
                                        ("Zum Öffnen der Garage: 4455", "4455"),
                                        ("Zum Entsperren des Tores:\n  7319", "7319")])
def test_v01_code_in_der_folgezeile(text, wert):
    assert [m.group("wert") for m in kennungsformen._BEDIENUNG_WERT_RE.finditer(text)] == [wert]


def test_v01_ohne_doppelpunkt_keine_folgezeile():
    assert not list(kennungsformen._BEDIENUNG_WERT_RE.finditer("Zum Öffnen der Garage\n4455"))


@braucht_modell
def test_v01_folgezeile_geschwaerzt_wie_in_derselben_zeile():
    for text in ("Hinweise für den Handwerker\nZum Öffnen der Garage:\n4455", "Hinweise für den Handwerker\nZum "
                                                                           "Öffnen der Garage: 4455"):
        assert _zustaende(text, ["4455"]) == {"4455": "weg"}, text


# ----------------------------------------------------------------------
# Laufzeit A10-LZ-01 (gf_anschrift_komma) und GT-03-Restform: Wachstum und Gleichheit
# ----------------------------------------------------------------------
def _zeile(baustein, n):
    return baustein * max(1, n // len(baustein))


@braucht_modell
@pytest.mark.parametrize("baustein", ["Geschäftsführer: Max Bauer, Lindenallee 3, 80331 München, ",
                                      "Vorstand ( ):Huber, "])
def test_lz01_lange_zeile_waechst_linear(baustein):
    """8k gegen 64k Zeichen in einer Zeile (daa58e4: gf_anschrift_komma 0,66 -> 29,6 s, GT-03-Restform Wachstum 2,42).
    Den Rest bis 60 000 Zeichen trägt der Parser von spaCy (eine Zeile ist ein Satz), ab da Stücke."""
    def lauf(n):
        return analysiere_text(_zeile(baustein, n), AKT, [], [], profil="hoch")

    wachstum, _, zeit = _wachstum(lambda: lauf(8000), lambda: lauf(64000), 8, 2.0)
    assert wachstum < 2.0, f"{baustein!r}: Wachstum {wachstum:.2f} ({zeit:.2f} s bei 64k)"


@pytest.mark.parametrize("baustein", ["Vorstand ( ):Huber, ",
                                      "Geschäftsführer: Max Bauer, Lindenallee 3, 80331 München, ",
                                      "Beruf: Polier, Tarif / Komfort: Basis, Marke: Opel, "])
def test_lz01_lange_zeile_waechst_linear_sachetikett(baustein):
    """Nachbesserung 11, Runde 4 (V-T5-02): die Prüfung auf ein Sachetikett vor einem Namen (namen._sachetikett_davor)
    allein, ohne Sprachmodell – je groß geschriebenem Wort einer langen Zeile ein Aufruf, 8k gegen 64k Zeichen. Liest
    jeder Aufruf wieder die ganze Zeile (wie vor A10-LZ-01, nachgebaut als Eingriff LZ01_sachetikett_ganze_zeile),
    wächst das quadratisch; über die ganze Analyse (Test oben) lag das Wachstum damit nur bei 1,97 bis 2,10."""
    def zeile(n):
        text = _zeile(baustein, n)
        return text, [m.start() for m in re.finditer(r"(?<![\wäöüß])[A-ZÄÖÜ]", text)]

    klein, gross = zeile(8000), zeile(64000)

    def lauf(text_anfaenge):
        text, anfaenge = text_anfaenge
        return [namen._sachetikett_davor(text, 0, s) for s in anfaenge]

    text, anfaenge = klein
    assert lauf(klein) == [namen._SACHETIKETT_RE.search(text[:s]) is not None for s in anfaenge]
    wachstum, _, zeit = _wachstum(lambda: lauf(klein), lambda: lauf(gross), 8, 2.0)
    assert wachstum < 2.0, f"{baustein!r}: Wachstum {wachstum:.2f} ({zeit:.4f} s bei 64k)"


def test_lz01_privat_davor_gleich_wie_bisher():
    r = random.Random(1102)
    teile = ["wohnhaft", "privat", "Privatanschrift", "unbewohnt", "wohnt", "Wohnsitz", "x", "Firma", " ", " ", "·",
             "|", ";", "\t", ",", "privatadresse", "Heimanschrift", "1", "-", "Meldeanschrift", "privatx", "Wort" * 8]
    for _ in range(1500):
        zeile = "".join(r.choice(teile) + r.choice(["", " "]) for _ in range(r.randint(1, 25)))
        vor = r.choice(["", "x\n", "Wort"])
        text = vor + zeile + r.choice(["", "\n", "Nach"])
        a, e = len(vor), len(vor) + len(zeile)
        idx = struktur_adresse._PrivatZeile(text, a, e)
        for pos in range(a, e + 1):
            alt = struktur_adresse._PRIVAT_DAVOR_RE.search(re.split(r"[·|;\t]", text[a:pos])[-1]) is not None
            assert struktur_adresse._privat_davor(text, a, pos, idx) is alt, (text, a, pos)


def test_lz01_sachetikett_davor_gleich_wie_bisher():
    r = random.Random(1103)
    teile = ["Beruf", "Tarif", "Typ", "Berufsbezeichnung", "Status", "Bausteine", "xBeruf", "Max", " ", "  ", "\t",
             ":", ":", "/", "/", "Wort", "ä", "1", "_", ",", "-", "Modell", "abc" * 5, " " * 30, "Wort" * 12]
    for _ in range(1500):
        zeile = "".join(r.choice(teile) for _ in range(r.randint(1, 18)))
        vor = r.choice(["", "x\n", "Ende\n"])
        text = vor + zeile + r.choice(["", "Max"])
        za = len(vor)
        for start in range(za, len(text) + 1):
            alt = namen._SACHETIKETT_RE.search(text[za:start]) is not None
            assert namen._sachetikett_davor(text, za, start) is alt, (text, za, start)


def _person_vorn_alt(seite, zeile, liste) -> bool:
    """analyse._person_vorn in der Fassung von daa58e4 (Bezug für die Gleichheit)."""
    text = seite.text
    wissen = analyse._wissen_modul()
    for s, e in liste:
        if not (zeile.start <= s < zeile.ende):
            continue
        if not any(analyse._bekannter_name(w, wissen) for w in analyse._BUCHSTABEN_WORT_RE.findall(text[s:e])):
            continue
        davor = text[zeile.start:s]
        if analyse._SEGMENT_TRENNER_RE.search(davor):
            continue
        if not analyse._ABSENDER_ETIKETT_RE.match(davor) and not analyse._kunden_etikett_davor(davor, wissen):
            woerter = davor.split()
            if (len(woerter) > 3 or any(c.isdigit() or c == ":" for c in davor) or analyse._ROLLEN_RE.search(davor)
                    or not all(w[:1].isupper() for w in woerter)):
                continue
        m = analyse._SEGMENT_TRENNER_RE.search(text, e, zeile.ende)
        segment_ende = m.start() if m else zeile.ende
        segment = text[zeile.start:segment_ende]
        if segment_ende - e > 2 or any(c.isdigit() for c in segment) or analyse._firmenbeleg(segment):
            continue
        return True
    return False


def _namen_ueber_rollen_alt(seite, lg) -> list:
    """struktur_brief._namen_ueber_rollen in der Fassung von daa58e4 (Bezug für die Gleichheit)."""
    text = seite.text
    aus = []
    ets = [et for et in struktur_brief.etiketten(seite) if "person" in et.arten and not getattr(et, "unscharf", False)]
    if not ets:
        return aus
    for et in ets:
        zelle = lg.zelle_bei(et.start)
        if zelle is None:
            continue
        rest = text[zelle.start:zelle.ende]
        if len(rest.split()) > 4 or any(c.isdigit() for c in rest) or re.search(r":[ \t]*\S", rest):
            continue
        h = max(zelle.hoehe, 4.0)
        for zid in lg.zeilen_darueber(zelle.zeile, 2.2 * h):
            for c in lg.zellen_je_zeile.get(zid, ()):
                if struktur_brief.ueberlappung(c.x0, c.x1, zelle.x0 - h, zelle.x1 + h) <= 0:
                    continue
                inhalt = text[c.start:c.ende].strip()
                if not inhalt or any(ch.isdigit() for ch in inhalt) or struktur_brief.firmen_beleg(inhalt):
                    continue
                sp = struktur_brief.namen_spanne(text, c.start, c.ende)
                if sp and sp.ende - sp.start >= 0.6 * len(inhalt) and (sp.bekannt or sp.woerter >= 2):
                    aus.append((sp.start, sp.ende, "namen", text[sp.start:sp.ende] if sp.woerter > 1 else None))
            break
    return aus


GLEICHHEIT_TEXTE = [
    _zeile("Geschäftsführer: Max Bauer, Lindenallee 3, 80331 München, ", 3000),
    _zeile("Geschäftsführer: Max Bauer, wohnhaft Lindenallee 3, 80331 München · ", 3000),
    _zeile("Vorstand ( ):Huber, ", 2500),
    _zeile("Inhaberin Frau Lena Kurz, wohnhaft Birkenweg 7, 94032 Passau, ", 3000),
    ("Anna Weber · Lindenallee 3 · 80331 München\nMax Bauer, Lindenallee 3, 80331 München\n\nSehr geehrte Damen und "
     "Herren,\nBeruf: Polier, Tarif: Komfort, Marke / Modell: Opel\nGeschäftsführer: Max Bauer, privat Fichtenstr. 9, "
     "94032 Passau\nMit freundlichen Grüßen\n\nAnna Weber\t\tMax Bauer\nVersicherungsnehmer\t\tVermittler\n"
     "Unterschrift Versicherungsnehmer\n"),
    ("Den Schaden hat Zsófia Ballarò am Montag gemeldet.\nTarif: Komfort Plus\nHersteller: Vaillant\n"
     "Ansprechpartnerin ist Ingrid Kvistgaard aus der Schadenabteilung."),
]

ROLLEN_TEXTE = [
    "Mit freundlichen Grüßen\n\nAnna Weber\t\tMax Bauer\nVersicherungsnehmer\t\tVermittler\n",
    "Ort, Datum\n\nKreszenz Ballarò\nUnterschrift Versicherungsnehmerin\n",
    "Jonas Kvistgaard\t\tIngrid Brettschneider\n(Mandant)\t\t(Makler)\n",
    _zeile("Vorstand ( ):Huber, ", 2000) + "\nAnna Weber\nVersicherungsnehmer\n",
    "Versicherungsnehmer: Theodor Weber\nDiebstahlanzeige Kfz\n",
]


def test_gt03_namen_ueber_rollen_gleich_wie_bisher():
    """Ergebnis je Zelle (struktur_brief._namen_ueber_zelle) gegen die Fassung von daa58e4 – auch die Wiederholungen
    für mehrere Rollen in derselben Zelle."""
    from anonymisierer.detektoren.struktur import lage
    nicht_leer = 0
    for text in ROLLEN_TEXTE:
        seite = seitenmodell.dokument_aus_text(text).seiten[0]
        lg = lage(seite)
        neu = struktur_brief._namen_ueber_rollen(seite, lg)
        assert neu == _namen_ueber_rollen_alt(seite, lg), text[:60]
        nicht_leer += bool(neu)
    assert nicht_leer >= 2


def _stellen_menge(text) -> list:
    return sorted((st.get("seite"), st["start"], st["ende"], f["kategorie"], bool(st.get("an", True)))
                  for f in analysiere_text(text, AKT, [], [], profil="hoch") for st in f["stellen"] if "start" in st)


@braucht_modell
def test_lz01_gt03_gleiches_ergebnis_wie_bisher(monkeypatch):
    """Die vier beschleunigten Stellen (Zeilenindex für „wohnhaft/privat“, Sach-Etikett vor dem Namen, Ergebnis je
    Zelle unter Rollen, Namen im ersten Segment) liefern dieselben Funde wie die Fassungen von daa58e4."""
    neu = [_stellen_menge(t) for t in GLEICHHEIT_TEXTE]
    monkeypatch.setattr(struktur_adresse, "_privat_davor", lambda text, za, pos, index=None: (
        struktur_adresse._PRIVAT_DAVOR_RE.search(re.split(r"[·|;\t]", text[za:pos])[-1]) is not None))
    monkeypatch.setattr(namen, "_sachetikett_davor",
                        lambda text, za, start: namen._SACHETIKETT_RE.search(text[za:start]) is not None)
    monkeypatch.setattr(struktur_brief, "_namen_ueber_rollen", _namen_ueber_rollen_alt)
    monkeypatch.setattr(analyse, "_person_vorn", _person_vorn_alt)
    alt = [_stellen_menge(t) for t in GLEICHHEIT_TEXTE]
    for t, a, n in zip(GLEICHHEIT_TEXTE, alt, neu):
        assert a == n, t[:80]
    assert any(n for n in neu)


# ----------------------------------------------------------------------
# A10-LZ-02: abgeschnittener Text eines Formularfelds je Lauf einer Zeile statt je Glyphe
# ----------------------------------------------------------------------
class _Lauf:
    def __init__(self, doc):
        self.doc, self.abgeschnitten_seiten, self.meldungen = doc, set(), []

    def melden(self, art, code, text, nr=None):
        self.meldungen.append(code)


_BAUSTEIN_FELD = "Tarif DentaKomfort (T30): Zahnersatz 80 %, Inlays (I20) 60 %, Implantate (Z10) 50 %; "


def _feld_pdf_daten(n, hoehe=60) -> bytes:
    doc = fitz.open()
    s = doc.new_page(width=595, height=842)
    s.insert_text((50, 70), "Antrag Zahnzusatzversicherung - Anlage Bemerkungen", fontsize=11)
    w = fitz.Widget()
    w.field_name, w.field_type = "Bemerkungen", fitz.PDF_WIDGET_TYPE_TEXT
    w.rect = fitz.Rect(50, 100, 545, 100 + hoehe)
    w.field_value = (_BAUSTEIN_FELD * (n // len(_BAUSTEIN_FELD) + 1))[:n]
    w.text_fontsize, w.field_flags = 8, fitz.PDF_TX_FIELD_IS_MULTILINE
    s.add_widget(w)
    vorbereitet = fitz.open("pdf", doc.tobytes())
    seitenmodell.dokument_vorbereiten(vorbereitet)
    return vorbereitet.tobytes()


def _entfernen(daten) -> tuple:
    doc = fitz.open("pdf", daten)
    lauf = _Lauf(doc)
    _, als_bild = schwaerzung._abgeschnittenen_text_entfernen(lauf, 0, doc[0], fitz.Matrix(1, 1))
    return doc, als_bild, lauf.meldungen


def test_lz02_gleich_oder_mehr_entfernt_nie_sichtbares(monkeypatch):
    """Gegen den bisherigen Ablauf (je Glyphe eine Anmerkung): dieselben sichtbaren Wörter, kein abgeschnittener Rest,
    die übrigen Zeichen eine Teilfolge der bisherigen (zusätzlich fallen nur unsichtbare Leerzeichen zwischen
    abgeschnittenen Wörtern weg)."""
    daten = _feld_pdf_daten(1500)
    assert len(schwaerzung._abgeschnittene_glyphen(fitz.open("pdf", daten)[0])[0]) > 300
    neu, bild_neu, meld_neu = _entfernen(daten)
    monkeypatch.setattr(schwaerzung, "_glyphen_streifen", lambda rechtecke, f: [fitz.Rect(r) for r in rechtecke])
    alt, bild_alt, meld_alt = _entfernen(daten)
    assert not bild_neu and not bild_alt and "NEBENKANAL_ENTFERNT" in meld_neu and "NEBENKANAL_ENTFERNT" in meld_alt
    assert [w[4] for w in neu[0].get_text("words")] == [w[4] for w in alt[0].get_text("words")]
    assert not schwaerzung._abgeschnittene_glyphen(neu[0])[0]
    z_neu = "".join(chr(c[0]) for sp in neu[0].get_texttrace() for c in sp["chars"])
    z_alt = "".join(chr(c[0]) for sp in alt[0].get_texttrace() for c in sp["chars"])
    i, extra = 0, []
    for ch in z_alt:
        if i < len(z_neu) and z_neu[i] == ch:
            i += 1
        else:
            extra.append(ch)
    assert i == len(z_neu) and all(ch.isspace() for ch in extra), "".join(extra)[:80]


def _zelle_mit_sichtbarem_wort_in_der_luecke() -> bytes:
    """Abgeschnittener Zellinhalt mit breiter Lücke; ein sichtbares Wort (außerhalb der Beschneidung) steht genau in
    dieser Lücke derselben Zeile."""
    doc = fitz.open()
    s = doc.new_page(width=595, height=842)
    s.insert_text((72, 80), "Antrag Hausrat – Kontoangaben", fontsize=11)
    doc = fitz.open("pdf", doc.tobytes())
    s = doc[0]
    fx = doc.get_new_xref()
    doc.update_object(fx, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    art, w = doc.xref_get_key(s.xref, "Resources")
    if art == "xref":
        doc.xref_set_key(int(w.split()[0]), "Font/FX1", f"{fx} 0 R")
    else:
        doc.xref_set_key(s.xref, "Resources/Font/FX1", f"{fx} 0 R")
    luecke = " " * 30
    inhalt = (f"q 72 506 40 14 re W n BT /FX1 9 Tf 74 509 Td (Kontoinhaber Erika{luecke}Musterfrau IBAN DE02) Tj ET Q\n"
              f"BT /FX1 9 Tf 160 509 Td (Status) Tj ET\n").encode("latin-1")
    c = doc.get_new_xref()
    doc.update_object(c, "<<>>")
    doc.update_stream(c, inhalt)
    doc.xref_set_key(s.xref, "Contents", "[" + " ".join(f"{x} 0 R" for x in s.get_contents()) + f" {c} 0 R]")
    return doc.tobytes()


def test_lz02_streifen_ueberspringt_sichtbares_wort_in_der_luecke():
    daten = _zelle_mit_sichtbarem_wort_in_der_luecke()
    vorher = fitz.open("pdf", daten)
    abgeschnitten, sichtbar = schwaerzung._abgeschnittene_glyphen(vorher[0])
    assert abgeschnitten and "Status" in [w[4] for w in vorher[0].get_text("words")]
    ruehrt = schwaerzung._sichtbar_beruehrt(sichtbar)
    rechtecke = [b + (0.15 * b.width, 0.2 * b.height, -0.15 * b.width, -0.2 * b.height) for b in abgeschnitten]
    streifen = schwaerzung._glyphen_streifen(rechtecke, ruehrt)
    assert len(streifen) >= 2 and not any(ruehrt(s) for s in streifen), streifen
    doc, als_bild, meldungen = _entfernen(daten)
    assert not als_bild and "NEBENKANAL_ENTFERNT" in meldungen
    assert "Status" in [w[4] for w in doc[0].get_text("words")]
    rest = "".join(chr(c[0]) for sp in doc[0].get_texttrace() for c in sp["chars"])
    assert "Musterfrau" not in rest and "DE02" not in rest and "Erika" not in rest, rest


def test_lz02_sichtbar_beruehrt_wie_alle_glyphen():
    r = random.Random(2511)
    sichtbar = [fitz.Rect(x, y, x + r.uniform(2, 9), y + r.uniform(5, 12))
                for x, y in ((r.uniform(0, 500), r.uniform(0, 800)) for _ in range(400))]
    ruehrt = schwaerzung._sichtbar_beruehrt(sichtbar)
    for _ in range(3000):
        x, y = r.uniform(-10, 520), r.uniform(-10, 820)
        q = fitz.Rect(x, y, x + r.uniform(0.5, 40), y + r.uniform(0.5, 14))
        assert ruehrt(q) is any(q.intersects(v) for v in sichtbar)


def test_lz02_formularfeld_waechst_linear():
    """4k gegen 16k Zeichen in einem überlangen Formularfeld (daa58e4/dad88a5: 16k 439 s, quadratisch in der Zahl der
    Anmerkungen)."""
    klein_daten, gross_daten = _feld_pdf_daten(4000), _feld_pdf_daten(16000)

    def lauf(daten):
        doc, als_bild, meldungen = _entfernen(daten)
        assert not als_bild and "NEBENKANAL_ENTFERNT" in meldungen

    wachstum, _, zeit = _wachstum(lambda: lauf(klein_daten), lambda: lauf(gross_daten), 4, 2.0)
    assert wachstum < 2.0, f"Wachstum {wachstum:.2f} ({zeit:.2f} s bei 16k)"


# ----------------------------------------------------------------------
# A10-RB-01: _pool_beenden wartet auf den Verwaltungsfaden (vor shutdown() gemerkt)
# ----------------------------------------------------------------------
class _PoolAttrappe:
    """Wie ProcessPoolExecutor: shutdown() weckt den Verwaltungsfaden und setzt _executor_manager_thread auf None
    (CPython 3.12 concurrent/futures/process.py) – der Faden braucht danach noch einen Moment."""

    def __init__(self, nachlauf=0.3, ziel=None):
        self.geweckt = threading.Event()
        self._processes = {}

        def verwalten():
            self.geweckt.wait(10)
            if ziel is not None:
                ziel()
            time.sleep(nachlauf)
        self._executor_manager_thread = threading.Thread(target=verwalten, daemon=True)
        self._executor_manager_thread.start()

    def shutdown(self, wait=True, cancel_futures=False):
        self.geweckt.set()
        if wait and self._executor_manager_thread is not None:
            self._executor_manager_thread.join()
        self._executor_manager_thread = None


@pytest.mark.parametrize("hart", [True, False])
def test_rb01_pool_beenden_wartet_auf_den_verwaltungsfaden(hart):
    pool = _PoolAttrappe()
    faden = pool._executor_manager_thread
    ocr._pool_beenden(pool, hart=hart)
    assert not faden.is_alive()


def test_rb01_aus_dem_verwaltungsfaden_selbst_kein_warten():
    fertig = threading.Event()
    pool_ref = []

    def im_faden():
        ocr._pool_beenden(pool_ref[0], hart=True)       # darf sich nicht selbst abwarten
        fertig.set()
    pool = _PoolAttrappe(nachlauf=0.0, ziel=im_faden)
    pool_ref.append(pool)
    pool.geweckt.set()
    assert fertig.wait(5), "_pool_beenden aus dem Verwaltungsfaden blockiert"


def test_rb01_wartezeit_ist_begrenzt(monkeypatch):
    monkeypatch.setattr(ocr, "POOL_VERWALTUNG_WARTEN_S", 0.2)
    pool = _PoolAttrappe(nachlauf=3.0)
    anfang = time.monotonic()
    ocr._pool_beenden(pool, hart=True)
    assert time.monotonic() - anfang < 2.0


def test_rb01_dienst_schliessen_beendet_den_verwaltungsfaden():
    dienst = ocr.OcrDienst(prozesse=1)
    try:
        pool = dienst._pool_holen()
        if pool is None:
            pytest.fail("Prozess-Pool ließ sich nicht starten: " + str(dienst._pool_fehler))
        pool.submit(abs, -1).result(timeout=120)
        faden = pool._executor_manager_thread
        assert faden is not None and faden.is_alive()
    finally:
        dienst.schliessen()
    assert not faden.is_alive()
