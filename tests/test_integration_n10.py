"""Zusammenführung der Nachbesserung 10 (Stränge Organe, Gesundheitsdaten, KI-Zweitprüfung): die Stellen, an denen
sich die Stränge berühren.

(a) „Organnamen zählen nicht als Personenbezug“ (Strang Gesundheit, GU-06) nutzt die engen Organ-Spannen des Strangs
    Organe (Nr. 6 eng): Ein Kunde, den die alte, breite Regel als Organ las – Antrag mit „Geschäftsführer: <Kunde>“ und
    HRB, Unterschriftsblock, Prokurist in der Fußzeile, Kunde in anderer Schreibweise, Kunde in der Kundenliste –, ist
    ein Personenbezug: seine Gesundheitsdaten bleiben in „Hoch“ geschwärzt (die breite Regel bot sie nur an).
(b) Geschlossene Liste der Verdachtsgründe, die die KI entlasten darf (ki.KI_MEHRDEUTIG): je neuem bzw. neu belegtem
    Grund der Stränge Organe und Gesundheit die Entscheidung – unbekannte Gründe bleiben immer gemeldet.
(c) Mit KI ist jede Stelle mindestens so geschwärzt wie ohne KI – auch mit der neuen Gesundheitslogik (Tarif-, Frage-
    und Briefkopf-Zusammenhang, „Diagnosen ab, Medikamente an“), auch wenn ein KI-Fund zwei Stellen der Regeln verbindet.
(e) Der Gesundheits-Prüfgrund gilt im Weg des Maklers: Die Oberfläche ist der einzige Aufrufer der Schwärzung im
    Programm und reicht „gesundheit_geschwaerzt“ über auftrag.schwaerz_parameter bis schwaerze_pdf durch – auch mit
    der KI („KI: unbedenklich“) und mit Markierungen aus der Vorschau.
Alle Namen, Firmen, Nummern und Diagnosen sind frei erfunden.
"""
import ast
import functools
import os
import sys
from pathlib import Path

import fitz
import pytest

from anonymisierer import analyse, ki, muster, schwaerzung
from anonymisierer import auftrag as A
from anonymisierer.analyse import analysiere_text
from anonymisierer.restrisiko import Verdacht, pruefe_text
from anonymisierer.seitenmodell import dokument_aus_text
from conftest import braucht_modell
from test_gegenpruefung_gesundheit import ANTRAG_FRAGEN, ARZTBERICHT_KOPF, KUNDENBRIEF_TARIF
from test_gegenpruefung_ki import lms  # noqa: F401 (Fixture: nachgebautes LM Studio)
from test_gui import ARZTBERICHT, pdf_schreiben, starte_lauf
from test_gui import _prozesszustand, app, dialoge, root, umgebung  # noqa: F401,F811 (Fixtures)

WURZEL = Path(__file__).resolve().parents[1]
ALLE = {k for k, _, _, _, an in muster.KATEGORIEN}
KEIN_DISPLAY = not os.environ.get("DISPLAY") and sys.platform != "win32"
GRUND_GESUNDHEIT = "Gesundheitsdaten (Art. 9 DSGVO) geschwärzt – weitere Gesundheitsangaben im Dokument prüfen"
GRUND_KI = "von der KI als unbedenklich eingestuft"


def _aktive(profil="hoch", ohne=()):
    aktive = A.standard_kategorien() if profil == "hoch" else A.stufe_kategorien(A.PROFILE, profil, ALLE)
    return set(aktive) - set(ohne)


def _funde(text, profil="hoch", kundenliste=None, ohne=()):
    kw = {"kundenliste": kundenliste} if kundenliste is not None else {}
    return analyse._analysiere_dokument(dokument_aus_text(text), _aktive(profil, ohne), [], [], profil=profil,
                                        angebote=True, **kw)


def _zustand(funde, wert) -> str:
    """„geschwaerzt“ (eine angehakte Stelle enthält den Wert), „angeboten“ (nur abgewählt angeboten) oder „frei“."""
    if any(wert in (st.get("text") or "") for f in funde for st in f["stellen"] if st.get("an", True)):
        return "geschwaerzt"
    if any(wert in (st.get("text") or "") for f in funde for st in f["stellen"] if not st.get("an", True)):
        return "angeboten"
    return "frei"


# ----------------------------------------------------------------------
# (a) GU-06 mit den engen Organ-Spannen
# ----------------------------------------------------------------------
GESUNDHEIT = "Ambulante Physiotherapie nach Verordnung"           # vermutet: geschwärzt nur mit Personenbezug
TARIF = "Leistungsübersicht Krankheitskostentarif ComfortMed 600\n" + GESUNDHEIT + "\n"
FUSS = "\nIsartal Lebensversicherung AG · Sitz Freising · Amtsgericht München HRB 204411\n"
VORSTAND = "Vorstand: Dr. Cornelius Waldhäusl (Vorsitzender), Henrike Stadlmayr"


@braucht_modell
def test_a_kontrolle_organe_im_fussblock_sind_kein_personenbezug():
    """Nr. 6 eng (eigener Fußblock, Pflichtangabe in der Nachbarzeile): Organe lesbar, und der nur vermutete
    Gesundheitsbegriff wird angeboten (Tausch GU-06a) – die Kontrolle zu den Fällen unten."""
    funde = _funde(TARIF + FUSS + VORSTAND)
    assert {w: _zustand(funde, w) for w in ("Waldhäusl", "Stadlmayr", "Physiotherapie")} == {
        "Waldhäusl": "angeboten", "Stadlmayr": "angeboten", "Physiotherapie": "angeboten"}
    assert _zustand(_funde(TARIF + FUSS + VORSTAND, "maximal"), "Physiotherapie") == "geschwaerzt"


@braucht_modell
@pytest.mark.parametrize("text, kunde", [
    # Antrag: „Geschäftsführer: <Kunde>“ mit Handelsregister (die breite Regel: Organ, ±400 Zeichen um eine HRB)
    ("Antrag Krankentagegeldversicherung für Selbständige\nAntragsteller: Isarhaus Haustechnik GmbH\n"
     "Handelsregister: Amtsgericht Landshut HRB 8874\nGeschäftsführer: Anton Kundinger\n" + GESUNDHEIT, "Kundinger"),
    # derselbe Antrag, Firmenblock als letzter Block (Formularfelder: keine Pflichtangaben eines Geschäftsbriefs)
    ("Antrag Krankentagegeldversicherung für Selbständige\n" + GESUNDHEIT + "\n\nAntragsteller: Isarhaus Haustechnik "
     "GmbH\nHandelsregister: Amtsgericht Landshut HRB 8874\nGeschäftsführer: Anton Kundinger", "Kundinger"),
    # Unterschriftsblock über der Fußzeile mit Registerangabe
    ("Sehr geehrte Damen und Herren,\nanbei die Unterlagen.\n" + GESUNDHEIT + "\nMit freundlichen Grüßen\n"
     "Geschäftsführer: Jan Quast\n\nNordlicht Metallbau GmbH · Amtsgericht Hamburg HRB 98765", "Quast"),
    # Prokurist in der Fußzeile hinter dem Vorstand (Rollenwort beendet die Aufzählung)
    (TARIF + FUSS + "Vorstand: Dr. Cornelius Waldhäusl, Prokurist Jan Quast", "Quast"),
    # dieselbe Person in anderer Schreibweise: Teil eines Doppelnamens, kleingeschrieben
    (TARIF + "Spende an die Waldhäusl-Stiftung\n" + FUSS + VORSTAND, "Cornelius Waldhäusl"),
    (TARIF + "ablage waldhäusl\n" + FUSS + VORSTAND, "Cornelius Waldhäusl"),
])
def test_a_kunde_als_organ_der_alten_regel_bleibt_personenbezug(text, kunde):
    """Die alte, breite Regel bot den Gesundheitsbegriff hier nur an (Organ = kein Personenbezug); mit den engen
    Organ-Spannen bleibt der Kunde geschwärzt und damit ein Personenbezug – der Begriff bleibt geschwärzt."""
    funde = _funde(text)
    assert _zustand(funde, kunde) == "geschwaerzt", [(f["text"], [st.get("an") for st in f["stellen"]])
                                                     for f in funde if f["kategorie"] == "namen"]
    assert _zustand(funde, "Physiotherapie") == "geschwaerzt", [f for f in funde if f["kategorie"] == "diagnose"]


@braucht_modell
def test_a_organ_ist_auch_kunde_laut_kundenliste(tmp_path):
    from anonymisierer.kundenliste import Kundenliste
    pfad = tmp_path / "kunden.csv"
    pfad.write_text("Vorname;Nachname;Kundennummer\nHenrike;Stadlmayr;KD-901\n", encoding="utf-8")
    funde = _funde(TARIF + FUSS + VORSTAND, kundenliste=Kundenliste.importieren(str(pfad)))
    # Nachbesserung 10, Runde 2 (V-NR6-01): die Kundin steht selbst in der Organ-Aufzählung – im ganzen Dokument keine
    # Freigabe nach Nr. 6, auch „Waldhäusl“ bleibt geschwärzt (vorher hier „angeboten“ erwartet)
    assert _zustand(funde, "Stadlmayr") == "geschwaerzt" and _zustand(funde, "Waldhäusl") == "geschwaerzt"
    assert _zustand(funde, "Physiotherapie") == "geschwaerzt"


# ----------------------------------------------------------------------
# (b) Geschlossene Liste der KI-entlastbaren Verdachtsgründe
# ----------------------------------------------------------------------
GRUND_AMT = "Wort hinter Anrede und Amt (Name oder Sache)"
GRUND_BUCHSTABE = "Buchstabe hinter einem Kürzel-, Initialen- oder Handzeichen-Feld (Teil eines Namens?)"
GRUND_HOF = "möglicher Hausname hinter beim/vom/zum"
GRUND_ZUGANGSCODE = "Zugangscode (Ziffern hinter „Code“ oder einem Schloss)"
GRUND_ANSCHRIFT = "Anschrift (Straße + Hausnummer)"
GRUND_ZUGANGSDATEN = "Zugangsdaten (Benutzer, Kennwort, PIN, Code)"
GRUND_RELIGION = "Religion/Konfession (Art. 9 DSGVO)"
GRUND_ALLTAG = "möglicher Name hinter einem Personenwort (zugleich gewöhnliches Wort)"


def _gruende_restrisiko() -> set:
    """Alle Grundtexte der Selbstkontrolle (restrisiko.py) vollständig – auch über mehrere Zeilen verteilte."""
    baum = ast.parse((WURZEL / "anonymisierer" / "restrisiko.py").read_text(encoding="utf-8"))
    aus = set()
    for knoten in ast.walk(baum):
        if isinstance(knoten, ast.Call):
            name = getattr(knoten.func, "attr", None) or getattr(knoten.func, "id", None)
            arg = (knoten.args[2] if name == "neu" and len(knoten.args) >= 3 else
                   knoten.args[4] if name == "Verdacht" and len(knoten.args) >= 5 else None)
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                aus.add(arg.value)
    return aus


def _verdacht(text, grund, platzhalter=()):
    v = [x for x in pruefe_text(text, platzhalter=list(platzhalter), profil="hoch") if x.grund == grund]
    assert v, [(text[x.start:x.ende], x.grund) for x in pruefe_text(text, platzhalter=list(platzhalter))]
    return v[0]


def test_b_neue_gruende_stehen_woertlich_in_restrisiko_und_nicht_in_der_liste():
    gruende = _gruende_restrisiko()
    assert {GRUND_AMT, GRUND_BUCHSTABE} <= gruende
    assert set(ki.KI_MEHRDEUTIG) <= gruende                    # kein Grund der Liste umbenannt
    literale = {k.value for k in ast.walk(ast.parse((WURZEL / "anonymisierer" / "restrisiko.py").read_text(
        encoding="utf-8"))) if isinstance(k, ast.Constant) and isinstance(k.value, str)}
    for grund in (GRUND_AMT, GRUND_BUCHSTABE, GRUND_ZUGANGSCODE, GRUND_ANSCHRIFT, GRUND_ZUGANGSDATEN, GRUND_RELIGION):
        assert grund in literale, grund                            # Wortlaut der Selbstkontrolle (auch in Tupeln)
        assert grund not in ki.KI_MEHRDEUTIG
        assert ki.mehrdeutigkeit(Verdacht(0, 5, 10, "Regen", grund, [])) is None, grund


@pytest.mark.parametrize("satz, wort", [
    # Amt + Allerweltswort / Amt-Objekt ungeschwärzt (Strang Organe, GP-P02/GP-L05): an dieser Stelle steht fast
    # immer ein Name – die Anrede-Sperre der KI kennt „Herrn Notar“ nicht, deshalb nie in der Liste
    ("Aktennotiz\nHerrn Notar Vater den Kaufvertrag übersandt.", "Vater"),
    ("Aktennotiz\nFrau Rechtsanwältin Datum die Vollmacht zugeschickt.", "Datum"),
])
def test_b_wort_hinter_anrede_und_amt_nie_entlastet(lms, satz, wort):
    v = _verdacht(satz, GRUND_AMT)
    assert satz[v.start:v.ende] == wort
    assert ki.mehrdeutigkeit(v) is None and ki.mehrdeutigkeit(v, satz, v.start) is None
    bleibt, weg = ki.verdacht_filtern([v], {0: satz})
    assert weg == [] and bleibt == [v] and lms.urteilsanfragen() == []


def test_b_namensbuchstaben_nie_entlastet(lms):
    text = "Schadenmeldung\nKürzel des Fahrers\t\tK\t\tM"
    v = _verdacht(text, GRUND_BUCHSTABE)
    assert ki.mehrdeutigkeit(v) is None
    assert ki.verdacht_filtern([v], {0: text})[1] == [] and lms.chat == []


@pytest.mark.parametrize("text, grund", [
    ("Code Gartenhaus E75 – seit dem Ausfall der Klingel neu.", GRUND_ZUGANGSCODE),      # Kurzcode hinter Schloss
    ("Geschäftsführer: [PERSON A], Lindenallee 3, 80331 München", GRUND_ANSCHRIFT),       # Anschrift hinter Person
])
def test_b_kurzcode_und_anschrift_hinter_person_nie_entlastet(lms, text, grund):
    v = _verdacht(text, grund, platzhalter=["[PERSON A]"])
    assert ki.mehrdeutigkeit(v) is None
    assert ki.verdacht_filtern([v], {0: text})[1] == [] and lms.chat == []


@braucht_modell
def test_b_hof_schadenwort_ist_die_erlaubte_art_hof_oder_familienname(lms):
    """Hof-Schadenwörter (Strang Organe, A7-14) melden mit dem bisherigen Grund der Liste („möglicher Hausname hinter
    beim/vom/zum“, Art Hof- oder Familienname): entlastbar nur ohne Anrede/Vorname davor – wie jeder Hofname."""
    text = "Schadenschilderung\nBeim Bollesen ist der Keller vollgelaufen."
    v = _verdacht(text, GRUND_HOF)
    assert text[v.start:v.ende] == "Bollesen"
    # Nachbesserung 11 (NR7-1): entlastbar ist nur echte Mehrdeutigkeit – ein Wort ohne Alltags-, Sach-, Berufs-,
    # Marken-, Tier- oder Gerätebedeutung („Bollesen“) bleibt gemeldet (vorher mit Urteil „nein“ entlastet); die Art
    # Hof- oder Familienname gilt weiter für Hofnamen mit Alltagsbedeutung (tests/test_n11_ki.py)
    assert ki.mehrdeutigkeit(v, text, v.start) is None
    bleibt, weg = ki.verdacht_filtern([v], {0: text})
    assert weg == [] and bleibt == [v] and lms.urteilsanfragen() == []


@pytest.mark.parametrize("wort", ["Diabetiker", "Epileptikerin", "depressiv", "zuckerkrank", "Antidepressiva",
                                  "Nussallergie", "Dialysepatient"])
def test_b_gesundheitswoerter_der_wortbildung_nie_entlastet(lms, wort):
    """Art. 9 nie: auch abgeleitete Formen, die erst die Wortbildung des Strangs Gesundheit erkennt (nicht nur
    Einträge der Wissensbasis) – unter jedem Grund der Liste."""
    satz = f"Laut Nachbarin {wort} war die Tür offen."
    for grund in ki.KI_MEHRDEUTIG:
        assert ki.mehrdeutigkeit(Verdacht(0, 15, 15 + len(wort), wort, grund, []), satz, 15) is None, (grund, wort)
    assert ki.verdacht_filtern([Verdacht(0, 15, 15 + len(wort), wort, GRUND_ALLTAG, [])], {0: satz})[1] == []
    assert lms.chat == []


def test_b_gegenprobe_alltagswort_bleibt_entlastbar(lms):
    satz = "Laut Nachbarin Regen war die Tür offen."
    v = Verdacht(0, 15, 20, "Regen", GRUND_ALLTAG, [])
    assert ki.mehrdeutigkeit(v, satz, 15) == ki.MEHRDEUTIG_ALLTAGSWORT
    assert [x.text for x in ki.verdacht_filtern([v], {0: satz})[1]] == ["Regen"]


# ----------------------------------------------------------------------
# (c) Obermenge: mit KI mindestens so geschwärzt wie ohne KI – mit der neuen Gesundheitslogik
# ----------------------------------------------------------------------
FAELLE_C = {"tarif": KUNDENBRIEF_TARIF, "frage": ANTRAG_FRAGEN, "briefkopf": ARZTBERICHT_KOPF,
            "tarif_und_diagnose": ("Leistungsübersicht Tarif ComfortMed 600\n"
                                   "Psychotherapie ist bis 20 Sitzungen je Kalenderjahr versichert.\n"
                                   "Diagnose: Depression\nMedikation: Ibuprofen 600 mg bei Bedarf")}


def _angehakt(funde) -> set:
    return {i for f in funde for st in f["stellen"] if st.get("an", True) and "start" in st
            for i in range(st["start"], st["ende"])}


def _gegner_funde(text) -> list:
    """Gegnerisches Modell: jedes Wort und jede Zeile als Gesundheitsangabe, Wortpaare als Name, dazu ein Fund über
    zwei Stellen der Regeln hinweg (verbindet einen Tarifsatz mit einer Diagnose)."""
    woerter = text.split()
    zeilen = [z.strip() for z in text.splitlines() if z.strip()]
    funde = [{"text": w.strip(".,:;?()"), "art": "gesundheit", "sicher": True} for w in woerter if len(w) > 3]
    funde += [{"text": z, "art": "gesundheit", "sicher": True} for z in zeilen]
    funde += [{"text": f"{a} {b}", "art": "name", "sicher": True} for a, b in zip(woerter, woerter[1:])][:40]
    funde += [{"text": " ".join(zeilen[i:i + 2]), "art": "gesundheit", "sicher": True} for i in range(len(zeilen) - 1)]
    return funde


@pytest.mark.parametrize("fall", sorted(FAELLE_C))
@pytest.mark.parametrize("profil, ohne", [("hoch", ()), ("hoch", ("diagnose",)), ("ausgewogen", ()),
                                          ("maximal", ())])
@pytest.mark.parametrize("modell", ["leer", "gegner"])
def test_c_mit_ki_mindestens_so_geschwaerzt_wie_ohne(lms, fall, profil, ohne, modell):
    text = FAELLE_C[fall]
    aktive = _aktive(profil, ohne)
    lms.funde = [] if modell == "leer" else _gegner_funde(text)
    mit = _angehakt(analysiere_text(text, aktive, [], [], profil=profil))
    ki.EINSTELLUNG["aktiv"] = False
    ohne_ki = _angehakt(analysiere_text(text, aktive, [], [], profil=profil))
    fehlt = sorted(ohne_ki - mit)
    assert not fehlt, (text[fehlt[0]:fehlt[-1] + 1], profil, ohne)


@pytest.mark.parametrize("kopf, teile", [
    ("Leistungsübersicht Tarif ComfortMed 600", ("Psychotherapie ist bis 20 Sitzungen je Kalenderjahr versichert.",
                                                 "Medikation: Ibuprofen 600 mg bei Bedarf")),
    ("Produktinformationsblatt Krankentagegeld Tarif KT", ("Ihr Tarif erstattet Zahnersatz zu 80 % der Rechnung.",
                                                           "Diagnose: Depression")),
    ("Sehr geehrte Frau Wimmersberger,", ("Marcumar 3 mg täglich",
                                          "Professionelle Zahnreinigung bis 120 EUR je Kalenderjahr.")),
])
@pytest.mark.parametrize("trenner", ["\n", "; "])
@pytest.mark.parametrize("ohne", [(), ("diagnose",), ("medikament",)])
def test_c_ki_fund_ueber_zwei_stellen_nimmt_nichts_weg(lms, kopf, teile, trenner, ohne):
    """Ein KI-Fund, der einen Tarifsatz (allgemein: in „Hoch“ nur angeboten) und eine sichere Angabe (Medikation,
    Diagnose hinter „Diagnose:“) zu einer Stelle verbindet: Die Regel gewinnt die Kategorie (KI-17), die Stelle bleibt
    mindestens so geschwärzt wie ohne KI – auch mit „Diagnosen ab, Medikamente an“ und umgekehrt."""
    text = kopf + "\n" + teile[0] + trenner + teile[1]
    lms.funde = [{"text": " ".join((teile[0] + trenner + teile[1]).split()), "art": "gesundheit", "sicher": True}]
    aktive = _aktive("hoch", ohne)
    mit = _angehakt(analysiere_text(text, aktive, [], [], profil="hoch"))
    ki.EINSTELLUNG["aktiv"] = False
    ohne_ki = _angehakt(analysiere_text(text, aktive, [], [], profil="hoch"))
    fehlt = sorted(ohne_ki - mit)
    assert not fehlt, (text[fehlt[0]:fehlt[-1] + 1], ohne) if fehlt else None


# ----------------------------------------------------------------------
# (e) Der Gesundheits-Prüfgrund im Weg des Maklers
# ----------------------------------------------------------------------
def _aufrufer_schwaerze_pdf() -> dict:
    """{Datei: [Zeile, …]} aller Aufrufe von schwaerze_pdf(...) im Programm und in den Werkzeugen (ohne tests/)."""
    aus = {}
    for pfad in sorted(WURZEL.rglob("*.py")):
        rel = pfad.relative_to(WURZEL).as_posix()
        if rel.startswith(("tests/", ".")) or "/." in rel:
            continue
        try:
            baum = ast.parse(pfad.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        for knoten in ast.walk(baum):
            if isinstance(knoten, ast.Call):
                f = knoten.func
                name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else None)
                erstes = knoten.args[0] if knoten.args else None
                gerufen = name == "schwaerze_pdf" or (name == "_rufe" and (getattr(erstes, "attr", None) or
                                                                          getattr(erstes, "id", None)) == "schwaerze_pdf")
                if gerufen:
                    aus.setdefault(rel, []).append(knoten.lineno)
    return aus


def test_e_einziger_aufruf_der_schwaerzung_im_programm_ist_die_oberflaeche():
    """Im Programm (anonymisierer/, Startskript) ruft nur die Oberfläche die Schwärzung – mit schwaerz_parameter aus
    dem Auftrag. Alle übrigen Aufrufer sind Mess- und Prüfwerkzeuge (Benchmark, Domänen-Probe, Selbsttest)."""
    aufrufer = _aufrufer_schwaerze_pdf()
    programm = {d for d in aufrufer if not d.startswith("werkzeuge/")}
    assert programm == {"anonymisierer/gui.py"}, aufrufer
    assert set(aufrufer) - programm <= {"werkzeuge/benchmark/bewertung.py", "werkzeuge/domaenenprobe/e2e.py",
                                        "werkzeuge/selbsttest.py"}, aufrufer
    quelle = (WURZEL / "anonymisierer" / "gui.py").read_text(encoding="utf-8").splitlines()
    (zeile,) = aufrufer["anonymisierer/gui.py"]
    davor = "\n".join(quelle[max(0, zeile - 20):zeile])
    assert "schwaerz_parameter(auftrag, freigabe, profil, schwaerze_pdf)" in davor


def _mitschnitt(funktion, aufrufe: list):
    @functools.wraps(funktion)
    def mit(*args, **kwargs):
        ergebnis = funktion(*args, **kwargs)
        aufrufe.append({"args": args, "kwargs": kwargs, "ergebnis": ergebnis})
        return ergebnis
    return mit


GESUNDHEITSBRIEF = ("Arztbericht\nPatient: Konrad Wendsche, geb. 14.02.1961\n" + ARZTBERICHT.split("\n", 1)[1]
                    + "Der Fink meldete den Brand.\n")


@braucht_modell
@pytest.mark.skipif(KEIN_DISPLAY, reason="kein Display (DISPLAY nicht gesetzt)")
@pytest.mark.parametrize("variante", ["ohne_ki", "ki_nein", "markierungen", "ki_und_markierungen"])
def test_e_oberflaeche_reicht_gesundheit_geschwaerzt_bis_zur_schwaerzung(lms, app, umgebung, dialoge, monkeypatch,
                                                                         variante):
    from anonymisierer import gui
    aufrufe = []
    monkeypatch.setattr(gui, "schwaerze_pdf", _mitschnitt(schwaerzung.schwaerze_pdf, aufrufe))
    mit_ki = variante.startswith("ki")
    app.ki_var.set(mit_ki)
    app._ki_umgeschaltet(still=True)
    assert ki.aktiv() is mit_ki
    pdf = pdf_schreiben(Path(umgebung["tmp"]) / "Kunde" / "Arztbericht.pdf", GESUNDHEITSBRIEF)
    app._pdfs_hinzufuegen([str(pdf)])
    starte_lauf(app, app.analysieren, timeout=120)
    ergebnis = app.analyse_ergebnisse[pdf]
    gesund = sorted({f["kategorie"] for i, f in enumerate(ergebnis["funde"])
                     if f["kategorie"] in muster.GESUNDHEIT and app.fund_zustand(pdf, i) != "aus"})
    assert gesund, [(f["kategorie"], f["text"]) for f in ergebnis["funde"]]
    if "markierungen" in variante:
        seite = ergebnis["modell"].seiten[0]
        s = seite.text.index("Brand")
        assert app.manuell_hinzufuegen(pdf, {"art": "stelle", "seite": 0, "start": s, "ende": s + 5, "text": "Brand",
                                             "rechtecke": [fitz.Rect(t[1]) for t in seite.rechtecke(s, s + 5)]})
        assert app.manuell_hinzufuegen(pdf, {"art": "bereich", "seite": 0, "rechtecke": [fitz.Rect(300, 700, 420, 760)],
                                             "text": ""})
    dialoge.antwort = False
    starte_lauf(app, app.schwaerzen, timeout=120)
    (aufruf,) = aufrufe
    kw = aufruf["kwargs"]
    assert kw["gesundheit_geschwaerzt"] == gesund
    assert ("manuelle_stellen" in kw and "manuelle_bereiche" in kw) is ("markierungen" in variante)
    e = aufruf["ergebnis"]
    assert GRUND_GESUNDHEIT in e["pruefen_gruende"], e["pruefen_gruende"]
    assert any(GRUND_KI in g for g in e["pruefen_gruende"]) is mit_ki, e["pruefen_gruende"]
    assert [v.text for v in e.get("ki_entfallen") or []] == (["Fink"] if mit_ki else [])
    eintrag = app.ausgaben[pdf]
    assert eintrag["status"] == "pruefen" and GRUND_GESUNDHEIT in eintrag["grund"]
    with fitz.open(eintrag["pfad"]) as d:
        aus = "\n".join(s.get_text() for s in d)
    assert "Lumboischialgie" not in aus and "Ibuprofen" not in aus and "Wendsche" not in aus


@braucht_modell
@pytest.mark.skipif(KEIN_DISPLAY, reason="kein Display (DISPLAY nicht gesetzt)")
def test_e_gegenprobe_abgewaehlte_gesundheitsdaten_ohne_grund_geschwaerzt(app, umgebung, dialoge, monkeypatch):
    """Wählt die Nutzerin alle Gesundheitsfunde ab, geht kein „gesundheit_geschwaerzt“ mit, sondern „art9_abgewaehlt“
    (die Ausgabe nennt die lesbaren Art.-9-Daten als Grund)."""
    from anonymisierer import gui
    aufrufe = []
    monkeypatch.setattr(gui, "schwaerze_pdf", _mitschnitt(schwaerzung.schwaerze_pdf, aufrufe))
    pdf = pdf_schreiben(Path(umgebung["tmp"]) / "Arztbericht.pdf", GESUNDHEITSBRIEF)
    app._pdfs_hinzufuegen([str(pdf)])
    starte_lauf(app, app.analysieren, timeout=120)
    ergebnis = app.analyse_ergebnisse[pdf]
    for i, f in enumerate(ergebnis["funde"]):
        if f["kategorie"] in muster.GESUNDHEIT and app.fund_zustand(pdf, i) != "aus":
            app._umschalten(f"{pdf}::{i}")
    dialoge.antwort = False
    starte_lauf(app, app.schwaerzen, timeout=120)
    (aufruf,) = aufrufe
    assert "gesundheit_geschwaerzt" not in aufruf["kwargs"]
    assert aufruf["kwargs"]["art9_abgewaehlt"]
    assert GRUND_GESUNDHEIT not in aufruf["ergebnis"]["pruefen_gruende"]
