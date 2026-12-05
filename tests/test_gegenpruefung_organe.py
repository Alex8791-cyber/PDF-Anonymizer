"""Nachbesserung 10 nach der Gegenprüfung (Strang Organe, Namen, Codes; Stand dad88a5).

Entscheidung des Maklers Nr. 6 in der engen Form: ein Organname (Vorstand, Aufsichtsrat, Geschäftsführung) bleibt nur
lesbar, wenn ALLES gilt – (a) Lage in der Fuß- oder Kopfzone (Textmodell: letzter bzw. erster Block), (b) Pflichtangabe
in derselben oder benachbarten Zeile, (c) direkt hinter einem echten Organ-Etikett bis Zeilenende/nächstem Etikett/
Rollenwort, (d) dieselbe Person steht in keiner Schreibweise anderswo, kein Treffer der Kundenliste oder Immer-Liste,
(e) sonst angehakt geschwärzt; lesbare Organnamen unterdrücken keine Meldung anderer Werte (GP-P01, GP-L01 … GP-L04,
GU-01 … GU-03). Dazu: Allerweltswort hinter Anrede + Amt (GP-P02/GP-L05), Personenlisten hinter einer Etikettzeile
(KI-16), Zugangscodes hinter „Zum Öffnen …“ (GP-V01), Privatanschrift hinter dem Namen einer Person (GP-V03).

Zustände je geheimem Wert wie in der Schwärzung: Analyse (mit Kundenliste/Immer-Liste), Ausgabe mit Platzhaltern,
Selbstkontrolle mit den abgewählten Stellen (Entscheidung der Nutzerin, kein Verdacht). Alle Namen, Firmen, Nummern,
Codes und Anschriften sind frei erfunden.
"""
import re

import fitz
import pytest

from anonymisierer import analyse, kennungsformen, personenkontext
from anonymisierer import auftrag as A
from anonymisierer.analyse import analysiere_pdf
from anonymisierer.restrisiko import pruefe_text
from anonymisierer.seitenmodell import dokument_aus_text
from conftest import braucht_modell

AKT = set(A.standard_kategorien())


# ----------------------------------------------------------------------
# Hilfsfunktionen
# ----------------------------------------------------------------------
def _kundenliste(tmp_path, paare):
    from anonymisierer.kundenliste import Kundenliste
    pfad = tmp_path / "kunden.csv"
    pfad.write_text("Vorname;Nachname;Kundennummer\n"
                    + "".join(f"{v};{n};KD-{900 + i}\n" for i, (v, n) in enumerate(paare)), encoding="utf-8")
    return Kundenliste.importieren(str(pfad))


def _funde(text, kundenliste=None, immer=()):
    kw = {"kundenliste": kundenliste} if kundenliste is not None else {}
    return analyse._analysiere_dokument(dokument_aus_text(text), set(AKT), [], list(immer), profil="hoch",
                                        angebote=True, **kw)


def _ausgabe(text, funde):
    an = sorted((st["start"], st["ende"], f.get("ersatz") or f"[{f['kategorie'].upper()}]")
                for f in funde for st in f["stellen"] if st.get("an", True) and "start" in st)
    teile, pos, ph = [], 0, set()
    for s, e, ers in an:
        if s < pos:
            pos = max(pos, e)
            continue
        teile += [text[pos:s], ers]
        ph.add(ers)
        pos = e
    teile.append(text[pos:])
    return "".join(teile), sorted(ph)


def _zustaende(text, werte, kundenliste=None, immer=(), abgewaehlt=True):
    """{Wert: weg | gemeldet | frei} wie über die Oberfläche (auftrag.auftrag_funde): ganz abgewählte Funde (Organe,
    Firmenanschriften) gehen nicht an die Schwärzung, die abgewählten Stellen angehakter Funde sperren den Verdacht."""
    funde = _funde(text, kundenliste, immer)
    aus, ph = _ausgabe(text, funde)
    abgew = sorted({st.get("text") or f.get("text") or "" for f in funde for st in f["stellen"]
                    if not st.get("an", True) and any(x.get("an", True) for x in f["stellen"])}) if abgewaehlt else []
    verdacht = pruefe_text(aus, platzhalter=ph, abgewaehlt=abgew, profil="hoch")
    ergebnis = {}
    for w in werte:
        stellen = [(m.start(), m.end()) for m in re.finditer(r"(?<![\wäöüß])" + re.escape(w) + r"(?![\wäöüß])", aus)]
        if not stellen:
            ergebnis[w] = "weg"
        elif any(v.start >= 0 and v.start < e and s < v.ende for v in verdacht for s, e in stellen):
            ergebnis[w] = "gemeldet"
        else:
            ergebnis[w] = "frei"
    return ergebnis


def _zustand(text, wert, **kw):
    return _zustaende(text, [wert], **kw)[wert]


BRIEF = ("Sehr geehrter Herr Seefeld,\nvielen Dank für Ihre Nachricht. Wir haben die Änderung vorgemerkt.\n"
         "Mit freundlichen Grüßen\nIhre Hanseatische Sachversicherung\n\n")
FUSS_REGISTER = "Hanseatische Sachversicherung AG · Sitz Hamburg · Amtsgericht Hamburg HRB 99120"


def _vers(fuss):
    return BRIEF + FUSS_REGISTER + "\n" + fuss


def _kunde_brief(signatur, fuss_organ, satz="hiermit kündigen wir den Vertrag zum 31.12.2026."):
    return ("Metallbau Kranich GmbH · Werkstraße 3 · 09111 Chemnitz\n\nMaklerbüro Seefeld\nDeichstraße 9\n"
            "28203 Bremen\n\nKündigung der Elektronikversicherung\nSehr geehrter Herr Seefeld,\n" + satz
            + "\nMit freundlichen Grüßen\n" + signatur + "\n\nMetallbau Kranich GmbH · Amtsgericht Chemnitz HRB 22914\n"
            + fuss_organ)


# ----------------------------------------------------------------------
# Nr. 6 gewollt: Organnamen in echten Pflichtangaben bleiben lesbar, ohne Meldung
# ----------------------------------------------------------------------
@braucht_modell
@pytest.mark.parametrize("text, organe", [
    # einzeilige Fußzeile (Etikett, Namen und Registerangabe in einer Zeile)
    (BRIEF + "Isar-Inn Versicherung AG · Vorstand: Dr. Hubertus Graml (Vors.), Karin Seidlmayer · Sitz München · "
             "Amtsgericht München HRB 123456", ["Graml", "Seidlmayer"]),
    # zweizeilige Fußzeile: Registerangabe in der Zeile darüber
    (_vers("Vorstand: Dr. Uwe Linke, Renate Kolbe"), ["Linke", "Kolbe"]),
    # zweizeilige Fußzeile: Registerangabe in der Zeile darunter
    (BRIEF + "Isartal Versicherung AG · Vorstand: Dr. Cornelius Waldhäusl (Vors.), Henrike Stadlmayr · Vorsitzender "
             "des Aufsichtsrats: Prof. Dr. Siegmund Ellerbrock\nSitz Freising · Amtsgericht München HRB 204412 · "
             "USt-IdNr. DE 287 445 119", ["Waldhäusl", "Stadlmayr", "Ellerbrock"]),
    # Maklerbrief einer GmbH, Geschäftsführung mit Registergericht
    ("Sehr geehrte Frau Kranich,\nanbei das Angebot.\n\nMaklerbüro Alpenblick GmbH · Geschäftsführer: Tobias "
     "Sonnleitner · Registergericht Augsburg HRB 4711", ["Sonnleitner"]),
    # mehrspaltige Fußzeile, Etikett und Namen in derselben Zeile (Spaltentrenner)
    (BRIEF + "Alpenland Versicherung AG\t\tVorstand: Dr. Bernd Wallner, Sabine Ortlieb\t\tAmtsgericht München "
             "HRB 12345", ["Wallner", "Ortlieb"]),
])
def test_organe_in_echten_pflichtangaben_bleiben_lesbar_ohne_meldung(text, organe):
    for abgewaehlt in (True, False):          # Schwärzung (mit abgewählten Stellen) und reine Selbstkontrolle
        z = _zustaende(text, organe + ["Seefeld"] if "Seefeld" in text else organe, abgewaehlt=abgewaehlt)
        assert all(z[o] == "frei" for o in organe), (abgewaehlt, z)
        assert z.get("Seefeld", "weg") == "weg", z


@braucht_modell
def test_persoenlich_haftende_gesellschafterin_bleibt_geschwaerzt():
    """Nachbesserung 11 (Abnahme 10, A10-P05): die persönlich haftende Gesellschafterin einer KG ist kein Organ nach
    Nr. 6 (Vorstand, Aufsichtsrat, Geschäftsführung) – geschwärzt wie auf 0.9.0 und 4925503. Bis Nachbesserung 10 stand
    dieser Fall unter den lesbaren Organen."""
    text = (BRIEF + "Huber Spedition GmbH & Co. KG · Amtsgericht Rosenheim HRA 5512\nPersönlich haftende "
                    "Gesellschafterin: Dr. Agnes Rautenberg")
    for abgewaehlt in (True, False):
        assert _zustaende(text, ["Rautenberg", "Seefeld"], abgewaehlt=abgewaehlt) == {"Rautenberg": "weg",
                                                                                      "Seefeld": "weg"}


@braucht_modell
def test_lesbarer_organname_ist_abgewaehlter_fund_mit_hinweis():
    namen = {f["text"]: f for f in _funde(_vers("Vorstand: Dr. Uwe Linke, Renate Kolbe")) if f["kategorie"] == "namen"}
    for n in ("Uwe Linke", "Renate Kolbe"):
        assert not any(st["an"] for st in namen[n]["stellen"])
        assert analyse.HINWEIS_ORGAN in namen[n]["hinweis"] and analyse.QUELLE_ORGAN in namen[n]["quellen"]


# ----------------------------------------------------------------------
# GP-L01 / GU-03: Organ-Etikett außerhalb der Pflichtangaben einer Fußzeile – geschwärzt wie auf 4925503
# ----------------------------------------------------------------------
@braucht_modell
@pytest.mark.parametrize("text, geheim", [
    # Unterschrift mit Organ-Etikett über der Fußzeile
    ("Spedition Nordwind GmbH · Am Hafen 4 · 28195 Bremen\n\nMaklerbüro Seefeld\nDeichstraße 9\n28203 Bremen\n\n"
     "Sehr geehrter Herr Seefeld,\nam 14.09.2026 wurde bei uns eine Palette beschädigt.\nMit freundlichen Grüßen\n"
     "Geschäftsführer: Tilo Wendsche\n\nSpedition Nordwind GmbH · Sitz Bremen · Amtsgericht Bremen HRB 30117",
     "Tilo Wendsche"),
    # dasselbe ohne Leerzeile: der Unterschriftsblock gehört zum letzten Block
    ("Sehr geehrter Herr Seefeld,\nanbei die Unterlagen.\n\nMit freundlichen Grüßen\nGeschäftsführer: Tilo Wendsche\n"
     "Spedition Nordwind GmbH · Sitz Bremen · Amtsgericht Bremen HRB 30117", "Tilo Wendsche"),
    # Anträge mit Registerangabe (Handelsregister, Vereinsregister, USt-IdNr.)
    ("Antrag auf Betriebshaftpflichtversicherung\nAngaben zum Antragsteller\nFirma: Kranzler Metallbau GmbH\n"
     "Registergericht: Amtsgericht Chemnitz, HRB 22914\nGeschäftsführerin: Hella Wirtz\nBetriebsart: Metallbau",
     "Hella Wirtz"),
    ("Antrag Firmen-Rechtsschutzversicherung\n\nVersicherungsnehmer: Holzbau Rottal GmbH\nRegistergericht: Amtsgericht "
     "Passau HRB 9932\nGeschäftsführerin: Walburga Eichhorner", "Eichhorner"),
    ("Antrag Vereinshaftpflicht\nVerein: Schützengesellschaft Edelweiß e.V.\nVereinsregister: Amtsgericht Traunstein "
     "VR 2087\nVorstand: Engelbert Zettlmeier, Hildegard Stöckl\nMitglieder: 212", "Zettlmeier"),
    ("Maklervollmacht\n\nAuftraggeber: Ziegelwerk Isental GmbH, USt-IdNr. DE 129 448 201\nGeschäftsführung: "
     "Margarethe Hinterseer", "Hinterseer"),
    # Schadenanzeige, Telefonnotiz, Protokoll, Fließtext
    ("Schadenanzeige Kraftfahrt\nUnfallgegner: Holzbau Ostwind GmbH (Amtsgericht Kiel HRB 4410)\n"
     "Geschäftsführer: Kai Ostrowski, wurde bei dem Auffahrunfall am Arm verletzt.", "Kai Ostrowski"),
    ("Telefonnotiz vom 12.11.2026\nAnruf der Lindgrün Gartenbau GmbH, Amtsgericht Hannover HRB 61822\n"
     "Geschäftsführer: Herr Sönke Habermann bittet um Rückruf.", "Habermann"),
    ("Protokoll der Gesellschafterversammlung\nGeschäftsführer: Jan Quast\nAufsichtsrat: Eva Prawitz\nTOP 1: Entlastung",
     "Prawitz"),
    ("Sehr geehrter Herr Seefeld,\nder Schaden wurde uns von der Sandner Elektro GmbH (HRB 7781, Amtsgericht Ulm) "
     "gemeldet. Ansprechpartner war deren Geschäftsführer: Herr Jonas Brüning, der den Vorfall bestätigte.",
     "Brüning"),
    ("Schadenmeldung Vereinshaftpflicht\nDer Schaden am Vereinsheim (Vereinsregister VR 2231, Amtsgericht Ulm) wurde "
     "vom Vorstand: Ingo Pfefferle am 12.10.2026 bemerkt.", "Pfefferle"),
    # Krankentagegeld: Name und Gesundheitsangabe
    ("Leistungsantrag Krankentagegeld\n\nFirma: Sandner Elektro GmbH, HRB 7781 Amtsgericht Ulm\n"
     "Geschäftsführer: Jonas Brüning, arbeitsunfähig seit 01.10.2026", "Brüning"),
    # Adressfeld mit Organ-Etikett
    ("Hanseatische Sachversicherung AG · Ballindamm 40 · 20095 Hamburg\n\nWeberei Lindt GmbH\n"
     "z. Hd. Geschäftsführerin: Frau Edda Lüttke\nTalstraße 4\n72764 Reutlingen\n\nSehr geehrte Damen und Herren,\n"
     "anbei die Police.\n\nHanseatische Sachversicherung AG · Amtsgericht Hamburg HRB 99120", "Lüttke"),
    # Kündigung eines Kunden, Kopf eines Kundenbriefs als einziger Block
    ("Kündigung der Betriebshaftpflicht\n\nNordlicht Bau GmbH, Amtsgericht Köln HRB 4711\nGeschäftsführer: Jan Quast\n"
     "Unterschrift", "Quast"),
    ("Nordlicht Bau GmbH · Geschäftsführer: Jan Quast · Amtsgericht Köln HRB 4711\nSehr geehrter Herr Hollatz,\n"
     "wir kündigen den Vertrag 4711-0815.\nMit freundlichen Grüßen\nJ. Quast", "Quast"),
    # Folgezeile ohne Etikett: nur bis zum Zeilenende
    (_vers("Vorstand: Dr. Hans Meier,\nPetra Schulz, Klaus Wendrich,\nJan Quast (Schadenregulierung)"), "Quast"),
    (_vers("Vorstand: Dr. Hans Meier,\nPetra Schulz, Klaus Wendrich"), "Wendrich"),
    # Geschäftsleitung, Verwaltungsrat und Inhaber sind keine Organe nach Nr. 6
    (BRIEF + "Gärtnerei Kranz · Geschäftsleitung: Rolf Quast · USt-IdNr. DE123456789", "Quast"),
    (BRIEF + "Helvetia Muster AG · Handelsregister CHE-123.456.789 · Verwaltungsratspräsident: Urs Quast", "Quast"),
    (BRIEF + "Malerbetrieb Kranz e.K. · Inhaber: Rolf Quast · Amtsgericht Köln HRA 4711", "Quast"),
    # Personenmerkmal in der Organzeile
    (_vers("Geschäftsführer: Max Bauer (geb. 01.02.1970)"), "Bauer"),
    (_vers("Geschäftsführer: Max Bauer, Tel. 0221 9876543"), "Bauer"),
])
def test_organ_ausserhalb_echter_pflichtangaben_bleibt_geschwaerzt(text, geheim):
    assert _zustand(text, geheim) == "weg"


@braucht_modell
@pytest.mark.parametrize("text", [
    # Nebenkanal-Probe: dieselbe Fußzeile im Textmodell nur als einziger Block -> kein Lagebeleg
    "Isar-Inn Versicherung AG · Vorstand: Dr. Hubertus Graml (Vors.), Karin Seidlmayer · Sitz München · Amtsgericht "
    "München HRB 123456",
    "Amtsgericht Freiburg HRB 16963\nVorstand: Anton Schulze",
])
def test_textmodell_ohne_zweiten_block_kein_lagebeleg(text):
    assert personenkontext.organ_spannen(text) == []


# ----------------------------------------------------------------------
# GP-L02 / GU-02: Rollen, die keine Organe sind – auch in derselben Zeile, mit und ohne Doppelpunkt
# ----------------------------------------------------------------------
@braucht_modell
@pytest.mark.parametrize("fuss, geheim, organ", [
    ("Geschäftsführer: Max Bauer, Prokurist Jan Quast", "Quast", "Bauer"),
    ("Geschäftsführer: Max Bauer · Ansprechpartnerin: Eva Quast", "Quast", "Bauer"),
    ("Geschäftsführer: Max Bauer | Prokurist: Florian Schwarzenböck", "Schwarzenböck", "Bauer"),
    ("Geschäftsführer: Max Bauer, Kundenbetreuer: Engelbert Zwickl", "Zwickl", "Bauer"),
    ("Geschäftsführung: Renate Kolbe und Datenschutzbeauftragte Frauke Tiedemann", "Tiedemann", "Kolbe"),
    ("Vorstand: Dr. Uwe Linke, Renate Kolbe · Prokuristin Lea Dachsberger", "Dachsberger", "Kolbe"),
    ("Vorstand: Dr. Uwe Linke · Ihre Sachbearbeiterin: Nina Pohlmann", "Pohlmann", "Linke"),
    ("Vorstand: Dr. Uwe Linke\nKundenbetreuer Timo Saathoff", "Saathoff", "Linke"),
    ("Vorstand: Dr. Uwe Linke · Ihr Berater Herr Wasser", "Wasser", "Linke"),
    ("Vorstand: Dr. Uwe Linke, ppa. Holm", "Holm", "Linke"),
    ("Vorstand: U. Linke, R. Kolbe · Sachbearbeiter Herr Brunnhuber", "Brunnhuber", "Kolbe"),
])
def test_nicht_organe_in_der_organzeile_bleiben_geschwaerzt_oder_gemeldet(fuss, geheim, organ):
    z = _zustaende(_vers(fuss), [geheim, organ])
    assert z[geheim] in ("weg", "gemeldet"), z
    assert z[organ] == "frei", z                # das echte Organ davor bleibt lesbar


def test_aufzaehlung_endet_an_rollenwort_etikett_trenner_und_zeilenende():
    t = _vers("Vorstand: Dr. Uwe Linke, Renate Kolbe · Prokuristin Lea Dachsberger")
    assert [t[a:b] for a, b in personenkontext.organ_spannen(t)] == [" Dr. Uwe Linke, Renate Kolbe"]
    t = _vers("Geschäftsführer: Max Bauer, Kundenbetreuer: Engelbert Zwickl, Amtsgericht Köln HRB 1")
    assert [t[a:b] for a, b in personenkontext.organ_spannen(t)] == [" Max Bauer"]
    t = _vers("Vorstand: Bitte Herrn Udo Quast als neuen Ansprechpartner eintragen.")
    assert personenkontext.organ_spannen(t) == []                  # Fließtext
    t = _vers("Vorstand:\nDr. Uwe Linke, Renate Kolbe")
    assert personenkontext.organ_spannen(t) == []                  # Etikett am Zeilenende, Namen darunter


# ----------------------------------------------------------------------
# GP-L03: dieselbe Person in anderer Schreibweise – überall geschwärzt
# ----------------------------------------------------------------------
@braucht_modell
@pytest.mark.parametrize("signatur, fuss, satz", [
    ("K. Wendsche\nGeschäftsführer", "Geschäftsführer: Konrad Wendsche", None),
    ("Konrad Wendsche-Albers", "Geschäftsführer: Konrad Wendsche", None),
    ("Johannes Wendsche", "Geschäftsführer: Hannes Wendsche", None),
    ("Dr. K. Wendsche", "Geschäftsführer: Dr. Konrad Wendsche", None),
    ("Wendsche, Konrad", "Geschäftsführer: Konrad Wendsche", None),
    ("KONRAD WENDSCHE", "Geschäftsführer: Konrad Wendsche", None),
    ("i. V. K. Wendsche", "Geschäftsführer: Konrad Wendsche", None),
    ("i. A. Buchhaltung", "Geschäftsführer: Konrad Wendsche", "Herr Wendsche kündigt hiermit den Vertrag."),
    ("i. A. Buchhaltung", "Geschäftsführer: Konrad Wendsche", "Herrn Wendsches Kündigung liegt bei."),
    ("i. A. Buchhaltung", "Geschäftsführer: Konrad Wendsche", "Bitte rufen Sie Konrad W. zurück."),
    ("i. A. Buchhaltung", "Geschäftsführer: Konrad Wendsche", "Herr Konrad\nWendsche kündigt den Vertrag."),
    ("Konrad Wendsohe", "Geschäftsführer: Konrad Wendsche", None),           # OCR-Verleser im Textmodell
    ("Konrad Wendsche", "Geschäftsführer: Konrad Wendsche", None),           # gleiche Schreibweise (Kontrolle)
])
def test_dieselbe_person_in_anderer_schreibweise_bleibt_geschwaerzt(signatur, fuss, satz):
    text = _kunde_brief(signatur, fuss, **({"satz": satz} if satz else {}))
    assert _zustand(text, "Wendsche") == "weg"


@braucht_modell
def test_gleicher_familienname_einer_kundin_macht_das_organ_nicht_lesbar():
    text = ("Herrn und Frau\nEva Bauer\nLindenweg 3\n80331 München\n\nSehr geehrte Frau Bauer,\nanbei Ihre Police.\n\n"
            "Allianza Versicherungs-AG · Sitz Köln · Amtsgericht Köln HRB 12345 · Geschäftsführer: Max Bauer")
    assert _zustand(text, "Max Bauer") == "weg"


# ----------------------------------------------------------------------
# GP-L04: Treffer der Kundenliste oder der Immer-Liste – nie lesbar
# ----------------------------------------------------------------------
@braucht_modell
def test_kundenliste_macht_organ_nie_lesbar(tmp_path):
    """Nachbesserung 10, Runde 2 (Torverletzung V-NR6-01): steht die Kundin selbst in der Organ-Aufzählung, gibt Nr. 6
    im ganzen Dokument keinen Organnamen frei – auch „Linke“ bleibt geschwärzt (vorher hier „frei“ erwartet)."""
    liste = _kundenliste(tmp_path, [("Renate", "Kolbe")])
    z = _zustaende(_vers("Vorstand: Dr. Uwe Linke, Renate Kolbe"), ["Kolbe", "Linke"], kundenliste=liste)
    assert z == {"Kolbe": "weg", "Linke": "weg"}, z


@braucht_modell
def test_kundenliste_geschaeftsfuehrer_der_kunden_gmbh(tmp_path):
    liste = _kundenliste(tmp_path, [("Konrad", "Wendsche")])
    text = _kunde_brief("i. A. Buchhaltung", "Geschäftsführer: Konrad Wendsche")
    assert _zustand(text, "Wendsche", kundenliste=liste) == "weg"


@braucht_modell
@pytest.mark.parametrize("immer", [["Renate Kolbe"], ["Kolbe"], ["KOLBE"]])
def test_immer_liste_macht_organ_nie_lesbar(immer):
    # Nachbesserung 10, Runde 2 (V-NR6-01): Treffer der Immer-Liste in der Organ-Aufzählung – im ganzen Dokument keine
    # Freigabe, „Linke“ bleibt geschwärzt (vorher hier „frei“ erwartet)
    z = _zustaende(_vers("Vorstand: Dr. Uwe Linke, Renate Kolbe"), ["Kolbe", "Linke"], immer=immer)
    assert z["Kolbe"] == "weg" and z["Linke"] == "weg", z


# ----------------------------------------------------------------------
# GU-01: Organ-Etikett in der Kopfspalte neben dem Anschriftfeld – der Kunde bleibt geschwärzt
# ----------------------------------------------------------------------
@braucht_modell
@pytest.mark.parametrize("text, geheim", [
    ("Alpenland Lebensversicherung AG · Postfach 1120 · 94032 Passau\t\tAlpenland Lebensversicherung AG\n"
     "Herrn\t\tVorstand:\nKorbinian Gstettenbauer\t\tDr. Irmgard Pfaffinger, Ludwig Haselsteiner\nMühlweg 4\t\t"
     "Registergericht Passau HRB 3391\n94469 Deggendorf\nPassau, 12.11.2026\nSehr geehrte Damen und Herren,\n"
     "die Überschussbeteiligung Ihrer Rentenversicherung für 2027 steht fest.", ["Gstettenbauer", "Mühlweg 4"]),
    ("Chiemsee Versicherung AG · Seestraße 1 · 83209 Prien\t\tChiemsee Versicherung AG\nFrau\t\tVorsitzende des "
     "Aufsichtsrats:\nHildegard Pfisterer\t\tDr. Ursula Brandmeier\nBergstraße 14\n83233 Bernau\n27.11.2026\t\t"
     "Amtsgericht Traunstein HRB 2209\nSehr geehrte Kundin, sehr geehrter Kunde,\ndie Dynamik erhöht die Summe.",
     ["Pfisterer", "Bergstraße 14"]),
    ("Alpenland Lebensversicherung AG · Postfach 1120 · 94032 Passau\nHerrn\nKorbinian Gstettenbauer\t\tVorstand: "
     "Dr. Irmgard Pfaffinger\nMühlweg 4\t\tLudwig Haselsteiner\n94469 Deggendorf\t\tRegistergericht Passau HRB 3391\n"
     "Sehr geehrte Damen und Herren,\ndie Überschussbeteiligung steht fest.", ["Gstettenbauer"]),
])
def test_kopfspalte_neben_dem_anschriftfeld(text, geheim):
    z = _zustaende(text, geheim)
    assert all(v == "weg" for v in z.values()), z


# ----------------------------------------------------------------------
# (e): lesbare Organnamen unterdrücken keine Meldung anderer Werte
# ----------------------------------------------------------------------
def test_selbstkontrolle_filtert_nur_enge_organ_aufzaehlungen():
    # Name in der Organzeile, der auch im Brieftext steht (dort nicht geschwärzt): der Verdacht bleibt
    text = ("Sehr geehrter Herr Ellerbrock,\nanbei die Police.\n\nIsartal Versicherung AG · Amtsgericht München "
            "HRB 204412\nVorstand: Dr. Siegmund Ellerbrock")
    fuss = text.rindex("Ellerbrock")
    assert any(v.start <= fuss < v.ende for v in pruefe_text(text))
    # ein Wert hinter einem Rollenwort in derselben Zeile bleibt Verdacht
    text = _vers("Vorstand: Dr. Uwe Linke · Ihr Berater Herr Wasser")
    assert any("Wasser" in v.text for v in pruefe_text(text))


# ----------------------------------------------------------------------
# PDF: Lage in der Fußzone (Seitenmodell), Unterschrift über der Fußzeile, Formularfeld, Nebenkanal
# ----------------------------------------------------------------------
FUSS_PDF = ["Isartal Versicherung AG · Sitz Freising · Amtsgericht München HRB 204411 · USt-IdNr. DE 287 445 118",
            "Vorstand: Dr. Cornelius Waldhäusl (Vorsitzender), Henrike Stadlmayr"]


def _pdf(pfad, oben, unten=(), y_unten=790, groesse_unten=7, felder=(), metadaten=None):
    doc = fitz.open()
    s = doc.new_page(width=595, height=842)
    y = 80
    for z in oben:
        s.insert_text((60, y), z, fontsize=11)
        y += 16
    y = y_unten
    for z in unten:
        s.insert_text((60, y), z, fontsize=groesse_unten)
        y += groesse_unten * 1.45
    for name, rect, wert in felder:
        w = fitz.Widget()
        w.field_name, w.field_type = name, fitz.PDF_WIDGET_TYPE_TEXT
        w.rect, w.field_value = fitz.Rect(*rect), wert
        w.text_fontsize = 7
        s.add_widget(w)
    if metadaten:
        doc.set_metadata(metadaten)
    doc.save(pfad)
    doc.close()
    return pfad


def _schwaerzen(tmp_path, pdf):
    from anonymisierer.schwaerzung import schwaerze_pdf
    e = analysiere_pdf(pdf, AKT, [], [], profil="hoch")
    funde = [f for f in e["funde"] if any(st["an"] for st in f["stellen"])]
    r = schwaerze_pdf(pdf, funde, ziel_ordner=tmp_path / "aus", profil="hoch", modell=e.get("modell"))
    with fitz.open(r["ausgabe"]) as d:
        text = "".join(seite.get_text() for seite in d)
    return e, r, text


BRIEF_PDF = ["Isartal Versicherung AG", "Marienplatz 1, 85354 Freising", "", "Herrn Quirin Sedlbauer", "Am Anger 3",
             "84028 Landshut", "", "Sehr geehrter Herr Sedlbauer,", "anbei Ihr Versicherungsschein.", "",
             "Mit freundlichen Grüßen", "Ihre Isartal Versicherung"]


@braucht_modell
def test_pdf_fusszone_lesbar_dieselbe_zeile_im_brieftext_geschwaerzt(tmp_path):
    _, r, text = _schwaerzen(tmp_path, _pdf(tmp_path / "fuss.pdf", BRIEF_PDF, FUSS_PDF))
    assert "Waldhäusl" in text and "Stadlmayr" in text and "Sedlbauer" not in text
    assert not r.get("verdacht"), r.get("verdacht")
    # dieselben zwei Zeilen mitten auf der Seite (kein Fuß): geschwärzt
    _, _, text = _schwaerzen(tmp_path, _pdf(tmp_path / "mitte.pdf", BRIEF_PDF, FUSS_PDF, y_unten=420,
                                            groesse_unten=11))
    assert "Waldhäusl" not in text and "Stadlmayr" not in text


@braucht_modell
def test_pdf_unterschrift_direkt_ueber_der_fusszeile_bleibt_geschwaerzt(tmp_path):
    unten = ["Mit freundlichen Grüßen", "Geschäftsführer: Tilo Wendsche",
             "Spedition Nordwind GmbH · Sitz Bremen · Amtsgericht Bremen HRB 30117"]
    _, _, text = _schwaerzen(tmp_path, _pdf(tmp_path / "u.pdf", ["Sehr geehrter Herr Seefeld,",
                                                                  "am 14.09.2026 wurde eine Palette beschädigt."],
                                            unten, y_unten=760, groesse_unten=9))
    assert "Wendsche" not in text


@braucht_modell
def test_pdf_formularfeld_mit_organzeile_bleibt_geschwaerzt(tmp_path):
    feld = ("Bemerkung", (60, 770, 540, 800), "Amtsgericht Köln HRB 4711 · Geschäftsführer: Max Quast")
    _, _, text = _schwaerzen(tmp_path, _pdf(tmp_path / "f.pdf", ["Schadenmeldung", "Bemerkung:"], felder=[feld]))
    assert "Quast" not in text


@braucht_modell
def test_nebenkanal_organzeile_zaehlt_als_personenbezug(tmp_path):
    meta = {"title": "Kündigung", "subject": "Isartal Versicherung AG · Amtsgericht München HRB 204411\n"
                                             "Vorstand: Dr. Cornelius Waldhäusl, Henrike Stadlmayr"}
    e = analysiere_pdf(_pdf(tmp_path / "n.pdf", ["Sehr geehrte Damen und Herren,", "anbei die Unterlagen."],
                            metadaten=meta), AKT, [], [], profil="hoch")
    assert e["nebenkanaele"]["personenbezug"], e["nebenkanaele"]


# ----------------------------------------------------------------------
# GP-P02 / GP-L05: Allerweltswort hinter Anrede + Amt mit Objekt-Zusammenhang
# ----------------------------------------------------------------------
@braucht_modell
@pytest.mark.parametrize("satz, wert", [
    ("Frau Rechtsanwältin Morgen die Vollmacht zugeschickt.", "Morgen"),
    ("Frau Steuerberaterin Morgen per E-Mail informiert.", "Morgen"),
    ("Am Montag wurde Herrn Notar Morgen der Entwurf vorgelegt.", "Morgen"),
    ("Mit Frau Rechtsanwältin Morgen für Freitag einen Termin vereinbart.", "Morgen"),
    ("Herrn Notar Kind den Kaufvertrag übersandt.", "Kind"),
    ("Herrn Rechtsanwalt Gruß die Vollmacht zugeschickt.", "Gruß"),
    ("Frau Notarin Nein die Unterlagen übermittelt.", "Nein"),
    ("Herrn Steuerberater Sitz die Belege geschickt.", "Sitz"),
])
def test_stoppwort_hinter_anrede_und_amt_wird_wieder_geschwaerzt(satz, wert):
    assert _zustand("Aktennotiz 12.11.2026\n" + satz, wert) == "weg"


@braucht_modell
@pytest.mark.parametrize("satz, wert", [
    ("Frau Rechtsanwältin Steuern die Vollmacht zugeschickt.", "Steuern"),
    ("Herrn Notar Telefonat und Vollmacht übermittelt.", "Telefonat"),
    ("Frau Notarin Abend die Unterlagen übersandt.", "Abend"),
])
def test_wort_hinter_anrede_und_amt_mindestens_gemeldet(satz, wert):
    assert _zustand("Aktennotiz 12.11.2026\n" + satz, wert) in ("weg", "gemeldet")


@braucht_modell
@pytest.mark.parametrize("satz, wert", [
    # auf dad88a5, 4925503 und 6f2d08f ohne Meldung lesbar: eigene Verdachtsregel ohne Ausnahme für Zeit-, Stopp- und
    # Personenwörter (Vorschlag GP-P02)
    ("Frau Steuerberaterin Morgen wegen der Belege angeschrieben.", "Morgen"),
    ("Herrn Notar Vater den Kaufvertrag übersandt.", "Vater"),
    ("Frau Steuerberaterin Mutter die Belege übermittelt.", "Mutter"),
    ("Herrn Rechtsanwalt Tag den Kaufvertrag übersandt.", "Tag"),
    ("Frau Rechtsanwältin Datum die Vollmacht zugeschickt.", "Datum"),
    ("Herrn Notar Anlagen und Vollmacht übersandt.", "Anlagen"),
])
def test_jedes_lesbare_wort_hinter_anrede_und_amt_wird_gemeldet(satz, wert):
    assert _zustand("Aktennotiz 12.11.2026\n" + satz, wert) in ("weg", "gemeldet")


@pytest.mark.parametrize("text, wort", [
    ("Sehr geehrte Frau Rechtsanwältin Dr. [NAMEN],", "Dr"),
    ("Herrn Rechtsanwalt Ihre Unterlagen übersandt.", "Ihre"),
])
def test_titel_und_pronomen_hinter_anrede_und_amt_ohne_meldung(text, wort):
    v = pruefe_text(text, platzhalter=["[NAMEN]"], profil="hoch")
    assert not any(text[x.start:x.ende].startswith(wort) for x in v), [(text[x.start:x.ende], x.grund) for x in v]


@braucht_modell
@pytest.mark.parametrize("satz, wert", [
    # Über-Proben der Abnahme 7 (A7U-05): Sachwörter bleiben ungeschwärzt (höchstens gemeldet)
    ("Wir haben Herrn Notar Unterlagen und Vollmacht übersandt.", "Unterlagen"),
    ("Wie mit Herrn Notar Termin vereinbart, kommen wir am Montag.", "Termin"),
    ("Wir haben Herrn Rechtsanwalt Unterlagen übermittelt.", "Unterlagen"),
    ("Heute Herrn Gutachter Fotos und Rechnung weitergeleitet.", "Fotos"),
    ("Wir haben Frau Notarin Grundbuchauszug übersandt.", "Grundbuchauszug"),
])
def test_sachwort_hinter_anrede_und_amt_nicht_geschwaerzt(satz, wert):
    assert _zustand(satz, wert) in ("frei", "gemeldet")


# ----------------------------------------------------------------------
# KI-16: Personenliste hinter einer Etikettzeile – die Werte bleiben Namen; das Etikett bleibt wie auf 4925503 am
# Eintrag davor (nie frei, P0)
# ----------------------------------------------------------------------
@braucht_modell
@pytest.mark.parametrize("text, werte", [
    ("Hausverwaltung Sonnenhang\nVertreten durch:\nFlorian Tiefenthaler\nVerwaltung: Nussbaum, Sommer\n"
     "Sprechzeiten nach Vereinbarung", ["Nussbaum", "Sommer"]),
    ("Datenschutzhinweis\nDatenschutzbeauftragte: Maria Wald\nErreichbar: Mo–Do, Nussbaum, Zimmer 3", ["Nussbaum"]),
    ("Geschäftsführer: Florian Tiefenthaler\nObjektbetreuung: Sommer, Winter", ["Sommer", "Winter"]),
    ("Verantwortlich: Sabine Moser\nFotos: Sommer, Nussbaum", ["Sommer", "Nussbaum"]),
    ("Geschäftsführer: Florian Tiefenthaler\nAnwesend: Sommer, Winter, Nussbaum", ["Sommer", "Winter", "Nussbaum"]),
    ("Prokurist: Josef Lechner\nVertretung: Wald, Sommer", ["Sommer"]),
    # die nächste Etikettzeile hängt sonst am letzten Eintrag („Fuchs⏎Datum der Besichtigung“ ist kein Name): auf
    # 4925503 blieb Fuchs ohne Meldung lesbar, auf dad88a5 gemeldet
    ("Schadenbesichtigung\nVertreten durch: Florian Tiefenthaler\nZeugen: Gruber, Winter, Fuchs\n"
     "Datum der Besichtigung: 12.03.2026", ["Gruber", "Winter", "Fuchs"]),
    ("Schadenbesichtigung\nVertreten durch: Florian Tiefenthaler\nZeugen: Rosa Hinterwimmer, Vogel\nBemerkung: keine",
     ["Vogel"]),
])
def test_personenliste_hinter_etikettzeile(text, werte):
    z = _zustaende(text, werte)
    assert all(v in ("weg", "gemeldet") for v in z.values()), z


@braucht_modell
@pytest.mark.parametrize("text, etikett", [
    ("Geschäftsführer: Tobias Sonnleitner\nAnsprechpartner: Frau Petra Lindner", "Ansprechpartner"),
    ("Geschäftsführer: Florian Tiefenthaler\nSprechzeiten: Mo–Fr 8–12 Uhr", "Sprechzeiten"),
    ("Vorstand: Dr. Hans Meier, Petra Schulz\nÖffnungszeiten: werktags", "Öffnungszeiten"),
    ("Hausverwaltung Sonnenhang\nVertreten durch:\nFlorian Tiefenthaler\nVerwaltung: Nussbaum, Sommer", "Verwaltung"),
])
def test_etikett_der_folgezeile_nie_frei(text, etikett):
    """Das Etikett der Folgezeile war auf 4925503 Teil des Eintrags davor und geschwärzt; frei wäre gegen 4925503 eine
    Lockerung (P0) – geschwärzt wie dort oder höchstens gemeldet."""
    assert _zustand(text, etikett) in ("weg", "gemeldet")


# ----------------------------------------------------------------------
# GP-V01: Zugangscodes hinter „Zum Öffnen …“, „Zum Zurücksetzen …“, „Zum Entsperren …“
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, wert", [
    ("Zum Öffnen der Garage: 4455", "4455"),
    ("Zum Öffnen des Briefkastens: 2580", "2580"),
    ("Zum Öffnen des Kellers: 9070", "9070"),
    ("Zum Öffnen der Haustür: 4711", "4711"),
    ("Zum Öffnen des Schlüsseltresors: 3907", "3907"),
    ("Zum Öffnen der Garagentür 6121 eingeben.", "6121"),
    ("Zum Öffnen des Spinds: 3344", "3344"),
    ("Zum Öffnen der Box: 7788", "7788"),
    ("Zur Öffnung des Tores: 2468", "2468"),
    ("zum oeffnen der kellertuer: 9071", "9071"),
    ("Hinweis für die Urlaubsvertretung: Zum Öffnen der Garage bitte 4455 eingeben.", "4455"),
    ("Zum Öffnen der Garage den Code 4455 eingeben.", "4455"),
])
def test_zugangscode_hinter_oeffnen_wird_geschwaerzt(text, wert):
    stellen = kennungsformen.zugangsdaten(text)
    assert any(text[a:b] == wert for a, b in stellen), stellen


@pytest.mark.parametrize("text, wert", [
    ("Zum Zurücksetzen des Routers: 9911", "9911"),
    ("Zum Entsperren des Tablets: 7766", "7766"),
    ("Zum Öffnen des Tresors: 1500 Euro", "1500"),
])
def test_wert_hinter_bedienung_ohne_sicheres_schloss_wird_gemeldet(text, wert):
    stellen = kennungsformen.zugangsdaten(text) + kennungsformen.zugangscode_verdacht(text)
    assert any(text[a:b] == wert for a, b in stellen), stellen


@pytest.mark.parametrize("text", [
    "Öffnungszeiten: 0800 bis 1800",
    "Zum Öffnen der Dose 2 Minuten warten.",
    "Zum Öffnen des Schlosses: 89 EUR",
    "Zum Öffnen der Filiale um 0800 Uhr bitte klingeln.",
    "Zum Öffnen der Filiale bitte um 0800 Uhr klingeln.",
    "Zum Öffnen der Dose bitte 2 Minuten warten.",
])
def test_oeffnungszeiten_mengen_preise_werden_nicht_geschwaerzt(text):
    assert kennungsformen.zugangsdaten(text) == []


# ----------------------------------------------------------------------
# GP-V03: Privatanschrift direkt hinter dem Namen einer Person – keine Firmenanschrift
# ----------------------------------------------------------------------
@braucht_modell
@pytest.mark.parametrize("zeile, wert", [
    ("Allianza Versicherungs-AG · Sitz Köln · Amtsgericht Köln HRB 12345 · Geschäftsführer: Max Bauer, Lindenallee 3, "
     "80331 München", "Lindenallee 3"),
    ("Nordlicht Bau GmbH · Geschäftsführerin: Edda Lüttke, wohnhaft Talstraße 4, 72764 Reutlingen", "Talstraße 4"),
    ("Nordlicht Bau GmbH · Herrn Max Bauer, Lindenallee 3, 80331 München", "Lindenallee 3"),
])
def test_privatanschrift_hinter_person_in_firmenzeile(zeile, wert):
    assert _zustand(BRIEF + zeile, wert) in ("weg", "gemeldet")


@braucht_modell
def test_firmenanschrift_im_fuss_bleibt_angeboten():
    text = BRIEF + "Allianza Versicherungs-AG · Hauptstraße 5 · 50667 Köln · Amtsgericht Köln HRB 12345"
    f = next(f for f in _funde(text) if f["text"].startswith("Hauptstraße"))
    assert not any(st["an"] for st in f["stellen"])


# ----------------------------------------------------------------------
# Alte Befunde (Abnahme 7, teilweise): nur zusätzliche Meldungen
# ----------------------------------------------------------------------
@braucht_modell
@pytest.mark.parametrize("satz, wert", [
    # A7-14: Hausname hinter "beim"/"vom" mit einem Wasser-, Einsturz- oder Brandschaden als Partizip
    ("Beim Bollesen ist der Keller vollgelaufen.", "Bollesen"),
    ("Beim Bollesen ist das Heizöl ausgelaufen.", "Bollesen"),
    ("Beim Bollesen ist die Garage eingestürzt.", "Bollesen"),
    ("Vom Bollesen ist der Baum umgestürzt.", "Bollesen"),
    ("Beim Bollesen ist die Scheune ausgebrannt.", "Bollesen"),
])
def test_a7_14_hausname_mit_schaden_partizip_gemeldet(satz, wert):
    assert _zustand("Schadenschilderung\n" + satz, wert) in ("weg", "gemeldet")


@braucht_modell
@pytest.mark.parametrize("satz, wert", [
    ("Beim Starkregen ist der Keller vollgelaufen.", "Starkregen"),
    ("Beim Hochwasser ist der Keller vollgelaufen.", "Hochwasser"),
    ("Beim Waschen ist das Wasser ausgelaufen.", "Waschen"),
    ("Beim Einparken ist der Pfosten umgestürzt.", "Einparken"),
    ("Beim Nachbarn ist der Keller vollgelaufen.", "Nachbarn"),
    ("Zum Glück ist nichts ausgelaufen.", "Glück"),
])
def test_a7_14_gegenproben_ereignis_taetigkeit_rolle_bleiben_frei(satz, wert):
    assert _zustand("Schadenschilderung\n" + satz, wert) == "frei"


@pytest.mark.parametrize("text, wert", [
    # A7-04: kurzer Wert aus Buchstaben und Ziffern direkt hinter "Code <Schloss>"
    ("Code Gartenhaus E75 – seit dem Ausfall der Klingel neu.", "E75"),
    ("Code Gartenhaus E75", "E75"),
    ("Code Garage E-75 seit der Störung neu.", "E-75"),
    ("Code Briefkasten B12 bitte nicht weitergeben.", "B12"),
])
def test_a7_04_kurzcode_hinter_code_und_schloss_mindestens_gemeldet(text, wert):
    stellen = kennungsformen.zugangsdaten(text) + kennungsformen.zugangscode_verdacht(text)
    assert any(text[a:b] == wert for a, b in stellen), stellen


@pytest.mark.parametrize("text", [
    "Code Garage E75 blinkt, Elektriker beauftragt.",
    "Code Kellertür F21 laut Display.",
    "Code Heizung E75 – seit dem Ausfall neu.",
    "Die Heizung zeigt Code E75 – Störung.",
    "Code Haustür 2x eingeben.",
])
def test_a7_04_gegenproben_geraeteanzeige_und_menge_ohne_meldung(text):
    assert kennungsformen.zugangsdaten(text) == [] and kennungsformen.zugangscode_verdacht(text) == []


@pytest.mark.parametrize("text, werte", [
    # A7-18: einzelne Buchstaben hinter einem Feldnamen, der die Buchstaben eines Namens verlangt
    ("Schadenmeldung\nKürzel des Fahrers\t\tK\t\tM", ["K", "M"]),
    ("Schadenmeldung\nHandzeichen des Sachbearbeiters\t\tR\t\tT", ["R", "T"]),
    ("Schadenmeldung\nInitialen des Versicherungsnehmers\t\tA\t\tB", ["A", "B"]),
    ("Initialen: A. B.", ["A", "B"]),
    ("Paraphe\t\tJ", ["J"]),
])
def test_a7_18_einzelne_buchstaben_hinter_namensfeld_gemeldet(text, werte):
    v = pruefe_text(text, platzhalter=[], profil="hoch")
    gemeldet = "".join(text[x.start:x.ende] for x in v)
    assert all(w in gemeldet for w in werte), [(text[x.start:x.ende], x.grund) for x in v]


@pytest.mark.parametrize("text", ["Länderkürzel\t\tD\t\tA", "Kfz-Kürzel\t\tM", "Tarifkürzel\t\tA", "Kürzel\t\tKFZ"])
def test_a7_18_gegenproben_sachkuerzel_ohne_meldung(text):
    assert not any("Kürzel-, Initialen" in x.grund for x in pruefe_text(text, platzhalter=[], profil="hoch"))


@pytest.mark.parametrize("zeile, erwartet", [
    # Ausgabe der Schwärzung: der Name ist geschwärzt, sein Platzhalter steht nicht (mehr) in der Zeile
    ("Geschäftsführer: \t\t, Lindenallee 3", True),
    ("Geschäftsführer: , Lindenallee 3", True),
    ("Geschäftsführer:\t\tLindenallee 3,", True),
    ("Geschäftsführer: [PERSON B], Lindenallee 3", True),
    ("Herrn Max Bauer, Lindenallee 3", True),
    ("Nordlicht Bau GmbH · wohnhaft Talstraße 4", True),
    # Gegenproben: Firmenanschrift ohne Person davor
    ("Allianza AG\t\tHauptstraße 5", False),
    ("Sitz: Köln\t\tHauptstraße 5", False),
    ("Anschrift:\t\tHauptstraße 5", False),
    ("Allianza AG, Hauptstraße 5", False),
    ("Allianza AG · Hauptstraße 5", False),
])
def test_person_vor_anschrift_auch_mit_geschwaerztem_namen(zeile, erwartet):
    from anonymisierer import restrisiko
    pos = max(zeile.find(s) for s in ("Linden", "Haupt", "Tal"))
    assert restrisiko._person_vor_anschrift(zeile, 0, pos) is erwartet


# ----------------------------------------------------------------------
# GU-10 (gewollt lesbar): auf Scans liest die Texterkennung den Mittelpunkt der Pflichtangaben als „ - “, „ : “ oder
# als Strich am letzten Namen – die Organe bleiben trotzdem lesbar (wie in der Textebene), die Gegenproben nicht
# ----------------------------------------------------------------------
_BRIEF_OCR = "Sehr geehrter Herr Lachhammer,\nanbei die Bestätigung.\nMit freundlichen Grüßen\nIsartal Versicherung AG\n\n"


@pytest.mark.parametrize("fuss, namen", [
    ("Isartal Versicherung AG - Vorstand: Dr. Cornelius Waldhäusl (Vors.), Henrike Stadlmayr : Vorsitzender des "
     "Aufsichtsrats: Prof. Dr. Siegmund Ellerbrock\nSitz Freising - Amtsgericht München HRB 204412 - USt-IdNr. "
     "DE 287 445 119 : www.isartal-versicherung.example",
     ["Dr. Cornelius Waldhäusl (Vors.), Henrike Stadlmayr", "Prof. Dr. Siegmund Ellerbrock"]),
    ("Schadenregulierung Süd GmbH - Geschäftsführung: Dr. Leopold Aschenbrenner, Vanessa Thalhammer- Sitz: Augsburg : "
     "Amtsgericht Augsburg HRB 33175", ["Dr. Leopold Aschenbrenner, Vanessa Thalhammer-"]),
    ("Donaumakler Passau GmbH - Geschäftsführer: Dr. Konstantin Lehrberger- Datenschutzbeauftragte: Mechthild "
     "Rauchenecker\nSitz Passau - Registergericht Passau HRB 9013", ["Dr. Konstantin Lehrberger-"]),
    ("Donaumakler Passau GmbH - Geschäftsführer: Dr. Konstantin Lehrberger : Datenschutzbeauftragte: Mechthild "
     "Rauchenecker\nSitz Passau - Registergericht Passau HRB 9013", ["Dr. Konstantin Lehrberger"]),
    ("Nordlicht Bau GmbH · Geschäftsführer: Anna Meier-Lindner, Jan Quast · Amtsgericht Köln HRB 1",
     ["Anna Meier-Lindner, Jan Quast"]),
])
def test_organ_spannen_mit_ocr_trennern(fuss, namen):
    text = _BRIEF_OCR + fuss
    assert [text[a:b].strip() for a, b in personenkontext.organ_spannen(text, textmodell=True)] == namen


@pytest.mark.parametrize("fuss", [
    "Isartal Versicherung AG - Ansprechpartner: Udo Bein : Amtsgericht München HRB 204412",
    "Unser Geschäftsführer - Max Bauer : Amtsgericht München HRB 204412",
    "Name : Max Bauer - Geschäftsführer: arbeitsunfähig seit 03.05.\nAmtsgericht Köln HRB 1",
])
def test_ocr_trenner_ohne_organ_aufzaehlung(fuss):
    text = _BRIEF_OCR + fuss
    assert personenkontext.organ_spannen(text, textmodell=True) == []
