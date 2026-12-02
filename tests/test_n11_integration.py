"""Nachbesserung 11 (Version 0.9.2), Zusammenführung der drei Stränge Namen, Gesundheit/Oberfläche und KI.

Semantischer Konflikt der Stränge: Der Strang Gesundheit zählt Organnamen der Pflichtangaben für Nr. 2 nicht als
Personenbezug (A10-UE-02, wissen_kontext.organ_zonen, analyse._nur_organnamen) – mit dem Organ-Begriff von 0.9.1. Der
Strang Namen hat Nr. 6 auf Organe eines Unternehmens beschränkt (A10-P05: Verein, Genossenschaft, Partnerschaft und
persönlich haftende Gesellschafter sind keine Organe) und sperrt Nr. 6, wenn ein Kunde oder ein Name der Immer-Liste in
Kurzform im Organblock steht (A10-L01). Zusammengeführt gilt beides auch für Nr. 2: Vorstände eines Vereins oder einer
Genossenschaft und ein Organblock mit Kunden bleiben Personenbezug, die Gesundheitsbegriffe bleiben geschwärzt wie auf
0.9.1 (daa58e4). Die Organe eines Unternehmens ohne Kunden bleiben kein Personenbezug (UE-02-Tausch, Gegenproben).
Alle Namen, Firmen und Registernummern sind frei erfunden."""

import pytest

from anonymisierer import analyse, auftrag
from anonymisierer.detektoren import wissen_kontext as wk
from anonymisierer.seitenmodell import dokument_aus_text

AKT = set(auftrag.standard_kategorien())

KOPF = ("Tarifübersicht Krankenzusatzversicherung Ambulant Plus\n"
        "Vorsorge: Schutzimpfungen und Krebsfrüherkennung zu 100 %.\n"
        "Psychotherapie: 20 Sitzungen je Kalenderjahr, Ergotherapie und Logopädie zu 80 %.\n\n")


def _mehrspaltig(sitz: str, erste: str, register: str) -> str:
    """Mehrspaltiger Organfuß wie Korpus t04 – dort gibt Nr. 6 nichts frei (mehrspaltig), die Namen bleiben geschwärzt."""
    return (KOPF + f"Vorstand:\t\tAufsichtsrat:\t\t{sitz}:\n{erste}\t\tProf. Dr. Gernot Wallisch\t\tNürnberg\n"
            f"Quirin Abenthum\t\t(Vorsitzender)\t\t{register}")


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


def _zustand_in(funde, wert) -> str:
    """„geschwaerzt“ (eine angehakte Stelle enthält den Wert), „angeboten“ (nur abgewählt) oder „frei“."""
    if any(wert in (st.get("text") or "") for f in funde for st in f["stellen"] if st.get("an", True)):
        return "geschwaerzt"
    if any(wert in (st.get("text") or "") for f in funde for st in f["stellen"] if not st.get("an", True)):
        return "angeboten"
    return "frei"


def _gesund(funde):
    return [(f["kategorie"], f["text"], [st.get("an", True) for st in f["stellen"]]) for f in funde
            if f["kategorie"] in ("diagnose", "medikament")]


# ----------------------------------------------------------------------
# A10-P05 x A10-UE-02: Verein, Genossenschaft, Partnerschaft – keine Organe eines Unternehmens
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text", [
    _mehrspaltig("Sitz des Vereins", "Dr. Henrike Lautenschlager", "Amtsgericht Nürnberg VR 30981"),
    _mehrspaltig("Sitz des Vereins", "Dr. Henrike Lautenschlager", "Vereinsregister Amtsgericht Nürnberg"),
    _mehrspaltig("Sitz der Genossenschaft", "Dr. Henrike Lautenschlager",
                 "Amtsgericht Nürnberg GnR 309 · Raiffeisenbank Nürnberg eG"),
    _mehrspaltig("Sitz", "Dr. Henrike Lautenschlager", "Amtsgericht Nürnberg PR 456 · Lautenschlager & Partner PartG mbB"),
    # einzeilige Fußzeile eines Vereins unter dem Tarif
    KOPF + "Sportverein Isartal e. V. · Vereinsregister VR 1234 · Amtsgericht München\n"
    "Vorstand: Dr. Henrike Lautenschlager, Quirin Abenthum",
])
def test_vereinsvorstand_bleibt_personenbezug_fuer_gesundheitsdaten(text):
    funde = _funde(text)
    assert _zustand_in(funde, "Lautenschlager") == "geschwaerzt"
    assert _zustand_in(funde, "Schutzimpfungen") == "geschwaerzt", (_gesund(funde), wk.organ_zonen_unternehmen(text))
    assert wk.organ_zonen_unternehmen(text) == []


@pytest.mark.parametrize("text", [
    _mehrspaltig("Sitz der Gesellschaft", "Dr. Henrike Lautenschlager", "Amtsgericht Nürnberg HRB 30981"),
    # ein Verein im Text, der Fußblock trägt die Rechtsform eines Unternehmens (Brief eines Versicherers an einen Verein)
    "An den Sportverein Isartal e. V.\n" + _mehrspaltig("Sitz der Gesellschaft", "Dr. Henrike Lautenschlager",
                                                         "Amtsgericht Nürnberg HRB 30981"),
    # Versicherungsverein auf Gegenseitigkeit mit Handelsregister: ein Unternehmen wie eine AG
    _mehrspaltig("Sitz", "Dr. Henrike Lautenschlager", "Isarwinkel Lebensversicherung VVaG · Amtsgericht Nürnberg HRB 30981"),
    "Isarwinkel Krankenversicherung VaG\t\tVorstand: Dr. Alois Gruberbichler\n"
    "Hauptstraße 1, 83209 Prien\t\tAufsichtsrat: Mechthild Unterholzner\n"
    "Amtsgericht Traunstein HRB 118\t\tUSt-IdNr. DE 131 220 774\n\n" + KOPF,
])
def test_gegenprobe_organe_eines_unternehmens_bleiben_kein_personenbezug(text):
    """Der registrierte UE-02-Tausch (Korpus t04, mehrspaltiger Organfuß) bleibt: nur angeboten."""
    funde = _funde(text)
    assert _zustand_in(funde, "Schutzimpfungen") == "angeboten", (_gesund(funde), wk.organ_zonen_unternehmen(text))
    assert wk.organ_zonen_unternehmen(text) == wk.organ_zonen(text) != []


# ----------------------------------------------------------------------
# A10-L01 x A10-UE-02: Kunde oder Name der Immer-Liste in Kurzform im Organblock
# ----------------------------------------------------------------------
@pytest.mark.parametrize("erste", ["Dr. R. Danner", "Prof. Dr. R. Danner", "Dr. Danner", "R. Danner"])
def test_kunde_in_kurzform_im_organblock_bleibt_personenbezug(tmp_path, erste):
    text = _mehrspaltig("Sitz der Gesellschaft", erste, "Amtsgericht Nürnberg HRB 30981")
    kl = _kundenliste(tmp_path, [("Rolf", "Danner")])
    funde = _funde(text, kundenliste=kl)
    assert _zustand_in(funde, "Danner") == "geschwaerzt"
    assert _zustand_in(funde, "Schutzimpfungen") == "geschwaerzt", _gesund(funde)


@pytest.mark.parametrize("erste", ["Dr. R. Danner", "Prof. Dr. R. Danner", "Dr. Danner", "Dr. Rolf Danner"])
def test_immer_liste_im_organblock_bleibt_personenbezug(erste):
    text = _mehrspaltig("Sitz der Gesellschaft", erste, "Amtsgericht Nürnberg HRB 30981")
    funde = _funde(text, immer=["Rolf Danner"])
    assert _zustand_in(funde, "Danner") == "geschwaerzt"
    assert _zustand_in(funde, "Schutzimpfungen") == "geschwaerzt", _gesund(funde)


def test_kunde_in_kurzform_in_der_dritten_zeile_des_organblocks(tmp_path):
    """Die Zone reicht über die Zeilen hinaus, die Nr. 6 als Organzeilen prüft (Etikett + Folgezeile): auch dort zählt
    ein Kunde in Kurzform."""
    text = (KOPF + "Vorstand:\t\tAufsichtsrat:\t\tSitz der Gesellschaft:\n"
            "Dr. Henrike Lautenschlager\t\tProf. Dr. Gernot Wallisch\t\tNürnberg\n"
            "Dr. R. Danner\t\t(Vorsitzender)\t\tAmtsgericht Nürnberg HRB 30981")
    kl = _kundenliste(tmp_path, [("Rolf", "Danner")])
    funde = _funde(text, kundenliste=kl)
    assert _zustand_in(funde, "Schutzimpfungen") == "geschwaerzt", _gesund(funde)


def test_gegenprobe_anderer_vorname_ist_kein_kunde(tmp_path):
    """„Petra Danner“ ist nicht der Kunde „Rolf Danner“ (Strang Namen): der Organfuß bleibt kein Personenbezug."""
    text = _mehrspaltig("Sitz der Gesellschaft", "Dr. Petra Danner", "Amtsgericht Nürnberg HRB 30981")
    kl = _kundenliste(tmp_path, [("Rolf", "Danner")])
    funde = _funde(text, kundenliste=kl)
    assert _zustand_in(funde, "Schutzimpfungen") == "angeboten", _gesund(funde)


def test_gegenprobe_ohne_kundenliste_bleibt_angebot():
    text = _mehrspaltig("Sitz der Gesellschaft", "Dr. R. Danner", "Amtsgericht Nürnberg HRB 30981")
    funde = _funde(text)
    assert _zustand_in(funde, "Schutzimpfungen") == "angeboten", _gesund(funde)


# ----------------------------------------------------------------------
# organ_zonen_unternehmen: Block einer Zone (Zeilen und Nachbarzeilen bis zur Leerzeile)
# ----------------------------------------------------------------------
def test_zonen_block_endet_an_der_leerzeile():
    """Ein Verein im Fließtext, durch eine Leerzeile vom Fuß getrennt, und ein Fuß mit Unternehmensmerkmal: Zone bleibt.
    Ohne Unternehmensmerkmal im Block zählt der Verein auf der Seite: keine Zone."""
    mit = ("Mitglied im Sportverein Isartal e. V. seit 2019.\n\nIsartal Versicherung AG · Amtsgericht München HRB 1\n"
           "Vorstand: Dr. Henrike Lautenschlager")
    ohne = ("Mitglied im Sportverein Isartal e. V. seit 2019.\n\nAmtsgericht München\n"
            "Vorstand: Dr. Henrike Lautenschlager")
    assert [mit[a:b] for a, b in wk.organ_zonen_unternehmen(mit)] == ["Vorstand: Dr. Henrike Lautenschlager"]
    assert wk.organ_zonen(ohne) != [] and wk.organ_zonen_unternehmen(ohne) == []


@pytest.mark.parametrize("fuss", [
    "Turnverein Bergheim e. V. · Sitz Bergheim · Amtsgericht Köln",
    "Lautenschlager & Abenthum Steuerberater PartG mbB · Amtsgericht München",
    "Raiffeisen Lagerhaus eG · Amtsgericht Passau",
    "Amtsgericht München · Genossenschaftsregister GnR 77",
])
def test_zonen_eines_vereins_einer_genossenschaft_oder_partnerschaft_entfallen(fuss):
    text = KOPF + fuss + "\nVorstand: Dr. Henrike Lautenschlager"
    assert wk.organ_zonen(text) != [] and wk.organ_zonen_unternehmen(text) == []


def test_zonen_ohne_organ_bleiben_leer():
    assert wk.organ_zonen_unternehmen("Leistungsübersicht\nPhysiotherapie zu 80 %.") == []
    assert wk.organ_zonen_unternehmen("") == []
