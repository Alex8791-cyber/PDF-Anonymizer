"""Nachbesserung 11, Runde 1: Torverletzungen auf 679aaea (nur verschärfen gegenüber daa58e4, dad88a5 und 4925503).

V-T4-N11-01  Ein Personenetikett als Ergänzung eines Hauptworts („Schaden am Gegner: Kotflügel und Scheinwerfer“,
             „Kosten der Zeugen: …“) leitet keine Namensaufzählung ein: die Sachwörter bleiben lesbar wie auf allen
             Bezugsständen. Ein Etikett, das das Feld selbst anführt („Zeugen:“, „Namen der Zeugen:“, „Angaben zum
             Unfallgegner:“), schwärzt seine Aufzählung weiter.
V-T8-N11     Ein KI-Wert ohne medizinisches Wort wird nur dann bloß angeboten (UEB-1), wenn kein Wort darin ein Name
             sein kann: „Lohmken ⇥⇥ Blitzschlag“, „Kreidimayr weggezogen“, „Pfnürl musste“ und „Fink.“ (zugleich
             Familienname) bleiben geschwärzt wie auf daa58e4/dad88a5; „Regen“, „Garage“ und Sätze aus bekannten Wörtern
             („Schadenmeldung vom 12. Mai 2026“) bleiben Angebot.
V-A10-06     Nennt das Modell einen einzelnen Satz als Kennung, wird der Satz angeboten, seine kennungsartigen Teile
             („448812“, „4471-208“) aber geschwärzt wie auf dad88a5; eine ganze Seite als Kennung bleibt ganz Angebot
             (die KI schwärzt dort nichts, was die Regeln nicht schwärzen).
V-A10-01/02  Mit einer Person im Dokument (Anrede, Antragsteller, versicherte Person) ist eine Gesundheitsangabe in einem
             Tarifsatz oder einer mit „☒ nein“ beantworteten Gesundheitsfrage nie „allgemein“: geschwärzt wie auf dad88a5
             (offene Maklerfragen GU-05/GU-08: schützende Voreinstellung). Ohne Person bleibt sie Angebot (Ausnahme Nr. 2).
V-A10-05     Ein Wort in Versalien ist nur dann Bruchstück eines Platzhalters, wenn es dessen Anfang ist oder – ohne bis zu
             zwei als Klammer gelesene Endzeichen – ein ganzer Platzhaltertext („ORTI“, „PERSONAJ“); „KENJI“, „MANDL“,
             „MANI“, „PERL“ gehen durch die Namensregeln der Selbstkontrolle (wie auf dad88a5 und 4925503).
Alle Namen, Nummern, Beträge und Anschriften sind frei erfunden."""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from anonymisierer import auftrag, ki, restrisiko, wissen
from anonymisierer.analyse import analysiere_text
from anonymisierer.detektoren import ki_zweitpruefung as kd

AKT = set(auftrag.standard_kategorien())


# ----------------------------------------------------------------------
# Hilfsfunktionen
# ----------------------------------------------------------------------
def _funde(text):
    return analysiere_text(text, AKT, [], [], profil="hoch")


def _zustand_in(funde, wert) -> str:
    """„geschwaerzt“ (eine angehakte Stelle enthält den Wert), „angeboten“ (nur abgewählte Stellen) oder „frei“."""
    stellen = [st.get("an", True) for f in funde for st in f["stellen"] if wert in (st.get("text") or "")]
    if any(stellen):
        return "geschwaerzt"
    return "angeboten" if stellen else "frei"


def _uebersicht(funde):
    return [(f["kategorie"], [(st.get("text"), st.get("an", True)) for st in f["stellen"]]) for f in funde]


# Nachgebautes LM Studio auf 127.0.0.1: Funde als feste Liste, Urteile immer „nein“
class _Lms(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.modelle = {"models": [{"type": "llm", "key": "probe-llm", "loaded_instances": [{"id": "probe-llm"}]}]}
        self.funde = []

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_address[1]}"


_STELLE_RE = re.compile(r"(?m)^(\d+)\. Text: «")


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _senden(self, code, daten):
        roh = json.dumps(daten).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(roh)))
        self.end_headers()
        self.wfile.write(roh)

    def do_GET(self):
        self._senden(200 if self.path == "/api/v1/models" else 404,
                     self.server.modelle if self.path == "/api/v1/models" else {"error": "unbekannt"})

    def do_POST(self):
        daten = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        anfrage = (daten.get("messages") or [{}])[-1].get("content", "")
        if "Beurteile jede Stelle" in anfrage:
            inhalt = {"urteile": [{"nr": int(m.group(1)), "urteil": "nein"} for m in _STELLE_RE.finditer(anfrage)]}
        else:
            inhalt = {"funde": self.server.funde}
        self._senden(200, {"choices": [{"message": {"role": "assistant", "content": json.dumps(inhalt)}}]})


@pytest.fixture
def lms(monkeypatch):
    server = _Lms()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("PDFA_KI_URL", server.url)
    monkeypatch.setitem(ki.EINSTELLUNG, "aktiv", True)
    monkeypatch.setitem(ki.EINSTELLUNG, "nur_schalter", False)
    ki.zuruecksetzen()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        ki.zuruecksetzen()


def _mit_ki(lms, text, funde):
    lms.funde = [dict(f, sicher=True) for f in funde]
    ki.zuruecksetzen()
    return _funde(text)


# ----------------------------------------------------------------------
# V-T4-N11-01: Personenetikett als Ergänzung eines Hauptworts – keine Namensaufzählung
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, woerter", [
    ("Unfallmeldung Fahrschule\nSchaden am Gegner: Kotflügel und Scheinwerfer, 2.860 EUR.\n",
     ["Kotflügel", "Scheinwerfer"]),
    ("Unfallort: Rosenheim\tSchaden am Gegner: Kotflügel, Scheinwerfer\n", ["Kotflügel", "Scheinwerfer"]),
    ("Schaden beim Gegner: Stoßstange und Motorhaube\n", ["Stoßstange", "Motorhaube"]),
    ("Kosten der Zeugen: Fahrtkosten und Verdienstausfall\n", ["Fahrtkosten", "Verdienstausfall"]),
    ("Fahrzeug des Beteiligten: Kombi, Anhänger\n", ["Kombi", "Anhänger"]),
    ("Vorschaden am Gegner: Kotflügel und Scheinwerfer\n", ["Kotflügel", "Scheinwerfer"]),
    ("Fahrschulwagen\nSchaden am Fahrzeug des Gegners: Kotflügel und Scheinwerfer, 1.940 EUR.\n",
     ["Kotflügel", "Scheinwerfer"]),
])
def test_vt4_sachwoerter_hinter_ergaenztem_personenetikett_bleiben_lesbar(text, woerter):
    funde = _funde(text)
    for wort in woerter:
        assert _zustand_in(funde, wort) == "frei", (wort, _uebersicht(funde))


@pytest.mark.parametrize("text, woerter", [
    ("Zeugen: Krebs, Fieber\n", ["Krebs", "Fieber"]),
    ("Weitere Zeugen: Krebs, Fieber\n", ["Krebs", "Fieber"]),
    ("Namen der Zeugen: Regen, Wald\n", ["Regen", "Wald"]),
    ("Unfallort: Rosenheim\tZeugen: Regen, Wald\n", ["Regen", "Wald"]),
    ("Angaben zum Unfallgegner: Fieber\n", ["Fieber"]),
    ("Schaden am Gegner: Kotflügel\nGegner: Husten und Blase\n", ["Husten", "Blase"]),
    ("Name des Gegners: Krebs, Fieber\n", ["Krebs", "Fieber"]),
])
def test_vt4_gegenprobe_etikett_fuehrt_das_feld_an_bleibt_geschwaerzt(text, woerter):
    funde = _funde(text)
    for wort in woerter:
        assert _zustand_in(funde, wort) == "geschwaerzt", (wort, _uebersicht(funde))


# ----------------------------------------------------------------------
# V-T8-N11-01..04: KI-Wert mit einem möglichen Namen bleibt geschwärzt (UEB-1 nur ohne Namen)
# ----------------------------------------------------------------------
@pytest.mark.parametrize("wert", [
    "Lohmken\t\tBlitzschlag", "Kreidimayr weggezogen", "Kreidlmayr weggezogen", "Pfnürl musste", "Fink.",
    "Zwicknagl kam", "Obermoser\tHagel", "der Gschwendtner", "Huberbauer musste", "Keller", "Fink",
])
def test_vt8_wert_mit_moeglichem_namen_passt(wert):
    assert kd.gestalt_unpassend("gesundheit", "diagnose", wert) is False
    assert not kd.alle_harmlos(wert)          # Runde 3 (P1): statt name_im_wert – nicht jedes Wort belegt harmlos


@pytest.mark.parametrize("wert, soll", [
    ("Regen", True), ("Garage", True), ("Wasser", True), ("Dachrinne", True), ("am Mittwoch", True),
    # Nachbesserung 11, Runde 3 (P1): Ziffern bzw. Wörter ohne Beleg in den geschlossenen Listen („senden“, „Die“,
    # „dauert“) -> geschwärzt wie auf daa58e4 (vorher angeboten; Schutz steigt)
    ("Schadenmeldung vom 12. Mai 2026", False), ("Bitte Unterlagen bis Freitag senden.", False),
    ("Die Prüfung dauert zwei Wochen.", False),
])
def test_vt8_gegenprobe_bekannte_woerter_bleiben_unpassend(wert, soll):
    assert kd.gestalt_unpassend("gesundheit", "diagnose", wert) is soll
    assert kd.alle_harmlos(wert) is soll      # Runde 3 (P1): statt name_im_wert – jedes Wort belegt harmlos


@pytest.mark.parametrize("text, wert, name", [
    ("Unfallbericht\nAm Steuer saß der Fink.", "Fink.", "Fink"),
    ("Nachbarschaftsstreit\nSeit dem Kreidimayr weggezogen ist, steht das Haus leer.", "Kreidimayr weggezogen",
     "Kreidimayr"),
    ("Schadenort\t\tUrsache\nbeim Lohmken\t\tBlitzschlag in die Scheune", "Lohmken\t\tBlitzschlag", "Lohmken"),
    ("Schadenakte 2026/4471\nSehr geehrte Damen und Herren,\nwegen der Pfnürl musste die Feuerwehr zweimal kommen.",
     "Pfnürl musste", "Pfnürl"),
    # Abwandlungen (andere Namen, andere Folgewörter)
    ("Unfallbericht\nAm Steuer saß der Zwicknagl.", "Zwicknagl.", "Zwicknagl"),
    ("Hausrat\nSeit der Obermoser ausgezogen ist, steht die Wohnung leer.", "Obermoser ausgezogen", "Obermoser"),
    ("Schadenort\t\tUrsache\nbeim Gschwandtl\t\tSturm am Dach", "Gschwandtl\t\tSturm", "Gschwandtl"),
])
def test_vt8_ki_diagnose_mit_namen_bleibt_geschwaerzt(lms, text, wert, name):
    funde = _mit_ki(lms, text, [{"text": wert, "art": "gesundheit"}])
    assert _zustand_in(funde, name) == "geschwaerzt", _uebersicht(funde)


@pytest.mark.parametrize("text, wert, soll", [
    ("Bei starkem Regen lief Wasser in den Keller.", "Regen", "angeboten"),
    # Nachbesserung 11, Runde 4 (V-T8-05, P1): „Die Garage“ (bestimmter Artikel ohne Präposition) ist keine Sachstelle
    # -> geschwärzt wie auf dad88a5 (vorher angeboten; Schutz steigt); an einer Sachstelle weiter angeboten
    ("Die Garage stand nach dem Unwetter unter Wasser.", "Garage", "geschwaerzt"),
    ("In der Garage stand nach dem Unwetter Wasser.", "Garage", "angeboten"),
    # Nachbesserung 11, Runde 3 (P1): Ziffern -> geschwärzt wie auf daa58e4 (vorher angeboten; Schutz steigt)
    ("Schadenmeldung vom 12. Mai 2026\nDer Monteur kommt.", "Schadenmeldung vom 12. Mai 2026", "geschwaerzt"),
])
def test_vt8_gegenprobe_ki_wert_ohne_namen_nur_angeboten(lms, text, wert, soll):
    funde = _mit_ki(lms, text, [{"text": wert, "art": "gesundheit"}])
    assert _zustand_in(funde, wert) == soll, _uebersicht(funde)


# ----------------------------------------------------------------------
# V-A10-06: einzelner Satz als Kennung – Kennungsteile geschwärzt, ganze Seite bleibt Angebot
# ----------------------------------------------------------------------
@pytest.mark.parametrize("roh, soll", [
    ("Die Sache 448812 wurde an den Regulierer weitergeleitet und dort heute abschließend geprüft.", True),
    ("Wir haben 7734512 heute an den Regulierer weitergeleitet, er prüft den Vorgang weiter.", True),
    ("Laut Telefonnotiz vom 14. Mai meldete Herr Nr. 7 den Schaden 48812 selbst.", True),
    ("Der Vorgang 4471-208 ist erledigt. Bitte ablegen.", False),
    ("Erste Zeile 448812\nzweite Zeile", False),
    (" ".join(["Wort"] * 31), False),
])
def test_va10_06_ein_satz(roh, soll):
    assert kd.ein_satz(roh) is soll


@pytest.mark.parametrize("such, soll", [
    ("448812", True), ("4471-208", True), ("WG-2027-30418", True), ("AB12C", True),
    ("2027", False), ("Regulierer", False), ("Nr. 7", False), ("12", False),
])
def test_va10_06_kennungsteil(such, soll):
    assert kd.kennungsteil(such) is soll


@pytest.mark.parametrize("satz, nummer", [
    ("Die Sache 448812 wurde an den Regulierer weitergeleitet und dort heute abschließend geprüft.", "448812"),
    ("Wir haben 7734512 heute an den Regulierer weitergeleitet, er prüft den Vorgang weiter.", "7734512"),
    ("Den Vorgang 4471-208 hat der Regulierer heute übernommen und prüft ihn noch diese Woche.", "4471-208"),
    ("Die Akte 5528190 liegt seit gestern beim Sachbearbeiter der Regulierung vor.", "5528190"),
])
def test_va10_06_kennung_im_einzelnen_satz_geschwaerzt(lms, satz, nummer):
    funde = _mit_ki(lms, "Interne Notiz\n" + satz, [{"text": satz, "art": "kennung"}])
    assert _zustand_in(funde, nummer) == "geschwaerzt", _uebersicht(funde)
    # Nachbesserung 11, Runde 3 (K2): der Satz selbst bleibt Angebot; darin bleibt jedes nicht belegt harmlose Wort
    # geschwärzt („Regulierer“, „weitergeleitet“ – vorher lesbar; Schutz steigt)
    assert any(not st.get("an", True) and (st.get("text") or "").rstrip(".") == satz.rstrip(".")
               for f in funde for st in f["stellen"]), _uebersicht(funde)


_SEITE_A = ["Schadenmeldung Wohngebäude, Vorgang WG-2027-30418",
            "Versicherungsnehmerin: Hiltrud Gschwendtner, Mühlbachstraße 7, 83109 Großkarolinenfeld",
            "Am Dienstag zog ein Hagelschauer über den Ort; das Carportdach ist eingedrückt.",
            "Der Gutachter Quastelmeier hat den Schaden am Freitag besichtigt.",
            "Interne Ablage laut Bestand 66-1093-27 bitte im System nachtragen.",
            "Rückfragen bitte an Huberbauer im Innendienst."]


def test_va10_06_gegenprobe_ganze_seite_als_kennung_bleibt_angebot(lms):
    text = "\n".join(_SEITE_A)
    ki.EINSTELLUNG["aktiv"] = False
    ki.zuruecksetzen()
    ohne = _zustand_in(_funde(text), "66-1093-27")
    ki.EINSTELLUNG["aktiv"] = True
    funde = _mit_ki(lms, text, [{"text": " ".join(" ".join(_SEITE_A).split()), "art": "kennung"}])
    assert ohne != "geschwaerzt"
    assert _zustand_in(funde, "66-1093-27") != "geschwaerzt", _uebersicht(funde)


# ----------------------------------------------------------------------
# V-A10-01/02: Gesundheitsangabe bei einer Person ist nie „allgemein“
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, wert", [
    ("Sehr geehrter Herr Bohnsack,\ndie Ergotherapie ist bis 1600 EUR je Kalenderjahr versichert.", "Ergotherapie"),
    ("Gesundheitsfragen\nAntragsteller: Jonas Brettschneider\nHerzrhythmusstörungen\t\t☐ ja\t\t☒ nein\n"
     "Bandscheibenvorfall\t\t☒ ja\t\t☐ nein", "Herzrhythmusstörungen"),
    # Abwandlungen
    ("Sehr geehrte Frau Pfisterer,\ndie Ergotherapie ist bis 800 EUR je Kalenderjahr versichert.", "Ergotherapie"),
    ("Sehr geehrter Herr Wendelin,\nIhr Tarif erstattet Ergotherapie bis 1.200 EUR im Jahr.", "Ergotherapie"),
    ("Gesundheitsfragen\nVersicherte Person: Lena Aigner\nHerzrhythmusstörungen\t\t☐ ja\t\t☒ nein", "Herzrhythmusstörungen"),
    ("Gesundheitsfragen\nVersicherte Person: Lena Aigner\nLogopädie\t\t☐ ja\t\t☒ nein", "Logopädie"),
])
def test_va10_01_02_gesundheit_bei_person_geschwaerzt(text, wert):
    funde = _funde(text)
    assert _zustand_in(funde, wert) == "geschwaerzt", _uebersicht(funde)


@pytest.mark.parametrize("text, wert", [
    ("Tarifübersicht Ambulant\nDie Ergotherapie ist bis 1600 EUR je Kalenderjahr versichert.", "Ergotherapie"),
    ("Leistungsübersicht\nDie Logopädie ist bis 800 EUR je Kalenderjahr versichert.", "Logopädie"),
])
def test_va10_01_02_gegenprobe_ohne_person_angeboten(text, wert):
    funde = _funde(text)
    assert _zustand_in(funde, wert) == "angeboten", _uebersicht(funde)


# ----------------------------------------------------------------------
# V-A10-05: Platzhalter-Bruchstück nur als Anfang oder ganzer Platzhaltertext
# ----------------------------------------------------------------------
@pytest.mark.parametrize("wort", ["KENJI", "MANDL", "MANI", "PERL", "KREIL", "KINDL", "FAMILJ", "PERSL"])
def test_va10_05_versalname_ist_kein_bruchstueck(wort):
    assert not restrisiko._platzhalter_bruchstueck(wort)
    # auch neben einer Schwärzung: ohne die Endzeichen bleibt kein ganzer Platzhaltertext
    assert not restrisiko._platzhalter_bruchstueck(wort, abschneiden=lambda: True)


@pytest.mark.parametrize("wort", ["PERSONAJ", "PERSONA1", "ORTI", "PLZORTI", "PERSON27I", "FAMILIECJ",
                                  "KENNZEICHENJ", "GEB-DATUMJ", "STEUER-IDJ", "VERTRAGS-NRI", "E-MAILJ"])
def test_va10_05_gegenprobe_ganzer_platzhalter_mit_klammer_bleibt_bruchstueck(wort):
    assert restrisiko._platzhalter_bruchstueck(wort, abschneiden=lambda: True)
    assert not restrisiko._platzhalter_bruchstueck(wort, abschneiden=lambda: False)


def test_va10_05_namenslisten_in_versalien():
    """Wie das Tor A10 (lecks_audit_bruch): ein Vor- oder Familienname der Wissensbasis gilt nur als Bruchstück, wenn
    er der Anfang eines Platzhaltertexts ist oder ohne als Klammer gelesene Endzeichen ein ganzer Platzhaltertext."""
    ganz = set(restrisiko._PLATZHALTER_KOMPAKT)
    abweichend = []
    for liste in ("nachnamen", "vornamen"):
        for eintrag in wissen.liste(liste):
            for teil in str(eintrag).split():
                if not (teil.isalpha() and len(teil) >= 3):
                    continue
                for w in (teil, teil.upper()):
                    if not restrisiko._platzhalter_bruchstueck(w):
                        continue
                    kern = w.rstrip(restrisiko._KLAMMER_OCR)
                    if not (any(p.startswith(w) for p in ganz) or kern in ganz or w[:-1] in ganz):
                        abweichend.append(w)
    assert not abweichend, abweichend[:20]
    for wort in ("KENJI", "MANDL", "MANI", "PERL"):
        assert not restrisiko._platzhalter_bruchstueck(wort)
