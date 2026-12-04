"""Nachbesserung 11, Runde 3, Zusammenführung: G1 (Gesundheit mit Person, Strang Gesundheit/Laufzeit) und K1/K2
(KI-Zweitprüfung mit umgekehrter Beweislast, Strang KI) im selben Dokument.

Beide Regeln wirken unabhängig; die Schwärzung vereinigt sie Stelle für Stelle (eine angehakte Stelle gewinnt):
- G1 zählt jeden KI-Fund einer Personen-Kategorie als Personenbeleg, auch einen nur angebotenen (KI-Angebot „Hauptwort
  statt Name“): ein allgemeiner Leistungsbegriff im selben Dokument wird dann geschwärzt statt angeboten (Matrix,
  test_g1_zaehlt_ki_angebot_als_personenbeleg). Ohne KI gilt G1 allein: der Begriff ist genau dann geschwärzt, wenn
  eine Erkennung die Person findet.
- G1 stuft nur Fachbegriffe der Wissensbasis hoch, deren Einordnung am Personenbezug hängt. Ein KI-Angebot nach K1
  (UEB-1, kein medizinisches Wort: „der Wasserkocher“, „Regen“; Tauschzeilen #N11-ki) bleibt angeboten, auch wenn das
  Dokument eine Person nennt – es ist mit oder ohne Person keine Gesundheitsangabe.
- Ein KI-Fund ohne Personen-Kategorie (Kennung, Alltagswort, Gesundheit) belegt keine Person – gleich, ob K1 ihn
  schwärzt oder anbietet.
- Ein KI-Gesundheitswert, den K2 ganz schwärzt oder als ganzen Satz anbietet, und ein G1-Begriff im selben Satz: jede
  angehakte Stelle bleibt geschwärzt, nichts wird durch das KI-Angebot lesbar.
- G1 stuft KI-Angebote nicht hoch: ein ganzer Gesundheitssatz, den die KI meldet und K2 nach V-T8-03 anbietet (ab 9
  Wörtern, Prüfgrund KI_ANGEBOTEN), bleibt auch bei genannter Person angeboten wie auf 0.9.1 (daa58e4) und f715299
  (0.9.0 schwärzte ihn; registrierter Tausch V-T8-03). Begriffe der Wissensbasis im selben Satz und im übrigen
  Dokument schwärzt G1 bei genannter Person.
- Ein KI-Gesundheitsfund, in dem K1/K2 ein mögliches Namenswort geschwärzt lässt („huber musste“, „Do musste“, Sperrwort
  im angebotenen Satz), hat die Kategorie Gesundheit und zählt für G1 nicht als Personenbeleg: der allgemeine Begriff
  im Tarifsatz bleibt angeboten wie auf 0.9.1 und 0.9.0 – nie frei (offener Punkt der Zusammenführung; der Test
  erlaubt eine spätere Verschärfung auf geschwärzt).
Alle Namen, Nummern und Beträge sind frei erfunden."""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from anonymisierer import auftrag, ki
from anonymisierer.analyse import analysiere_text

AKT = set(auftrag.standard_kategorien())


def _funde(text, profil="hoch"):
    return analysiere_text(text, AKT, [], [], profil=profil)


def _zustand(funde, text, wert) -> str:
    """Zustand des Werts an jeder seiner Stellen (als ganzes Wort): „geschwaerzt“ (jedes Vorkommen liegt ganz in einer
    angehakten Stelle), „angeboten“ (jedes Vorkommen ist mindestens abgewählt gedeckt) oder „frei“ (wie
    tests/test_n11_nb3_ki.py)."""
    stellen = [(st["start"], st["ende"], st.get("an", True)) for f in funde for st in f["stellen"] if "start" in st]
    vorkommen = [m.start() for m in re.finditer(r"(?<!\w)" + re.escape(wert) + r"(?!\w)", text)]
    assert vorkommen, (wert, text)
    zustaende = set()
    for a in vorkommen:
        b = a + len(wert)
        if any(s <= a and b <= e and an for s, e, an in stellen):
            zustaende.add("geschwaerzt")
        elif any(s <= a and b <= e for s, e, _an in stellen):
            zustaende.add("angeboten")
        else:
            zustaende.add("frei")
    for z in ("frei", "angeboten", "geschwaerzt"):
        if z in zustaende:
            return z
    return "frei"  # pragma: no cover


def _uebersicht(funde):
    return [(f["kategorie"], sorted(f.get("quellen") or ()), [(st.get("text"), st.get("an", True))
                                                              for st in f["stellen"]]) for f in funde]


# Nachgebautes LM Studio auf 127.0.0.1 (wie tests/test_n11_nb3_ki.py): Funde als feste Liste, Urteile immer „nein“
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
    monkeypatch.delenv("PDFA_KI", raising=False)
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


def _mit_ki(lms, text, funde, profil="hoch"):
    lms.funde = [{"text": w, "art": a, "sicher": True} for w, a in funde]
    ki.zuruecksetzen()
    return _funde(text, profil)


def _ohne_ki(monkeypatch, text, profil="hoch"):
    monkeypatch.delenv("PDFA_KI", raising=False)
    monkeypatch.setitem(ki.EINSTELLUNG, "aktiv", False)
    ki.zuruecksetzen()
    try:
        return _funde(text, profil)
    finally:
        ki.zuruecksetzen()


# ----------------------------------------------------------------------
# G1 zählt den KI-Fund einer Person: allgemeiner Leistungsbegriff × Name nur von der KI × Stellung des Namens
# ----------------------------------------------------------------------
SAETZE = [("Leistungsübersicht Tarif Komfort: Ergotherapie wird zu 80 % erstattet.", "Ergotherapie"),
          ("Ihr Tarif erstattet Physiotherapie bis 600 Euro im Jahr.", "Physiotherapie"),
          ("Der Tarif erstattet Zahnreinigung zweimal im Jahr.", "Zahnreinigung"),
          ("Laut Bedingungen sind Massagen bis 300 Euro mitversichert.", "Massagen")]
NAMEN = ["Xu", "Ng", "Li", "Vu", "Pfnürl", "Kreidlmayr"]
RAHMEN = ["Rückfrage bei {x}.", "Kopie an {x}.", "{x} ruft morgen zurück."]
MATRIX = [(s, b, x, r) for s, b in SAETZE for x in NAMEN for r in RAHMEN]


@pytest.mark.parametrize("satz, begriff, name, rahmen", MATRIX,
                         ids=[f"{b}-{x}-{i % len(RAHMEN)}" for i, (_s, b, x, _r) in enumerate(MATRIX)])
def test_g1_zaehlt_ki_personenfund(lms, monkeypatch, satz, begriff, name, rahmen):
    text = satz + " " + rahmen.format(x=name)
    erg = _mit_ki(lms, text, [(name, "name")])
    assert _zustand(erg, text, name) == "geschwaerzt", _uebersicht(erg)
    assert _zustand(erg, text, begriff) == "geschwaerzt", _uebersicht(erg)      # G1: Person belegt -> nie allgemein
    # Gegenprobe ohne KI (Vorgabe): G1 allein – geschwärzt genau dann, wenn eine Erkennung den Namen selbst findet
    ohne = _ohne_ki(monkeypatch, text)
    name_ohne = _zustand(ohne, text, name)
    assert name_ohne in ("geschwaerzt", "frei"), _uebersicht(ohne)
    assert _zustand(ohne, text, begriff) == ("geschwaerzt" if name_ohne == "geschwaerzt" else "angeboten"), \
        _uebersicht(ohne)


@pytest.mark.parametrize("satz, begriff", SAETZE, ids=[b for _s, b in SAETZE])
def test_g1_zaehlt_ki_angebot_als_personenbeleg(lms, monkeypatch, satz, begriff):
    """Kehrseite (Strang Gesundheit/Laufzeit, G1 Regel 1): auch ein nur angebotener KI-Name zählt – das Wort selbst
    bleibt nach K1 angeboten (Hauptwort hinter Artikel, Tausch #N11-ki), der Leistungsbegriff wird geschwärzt."""
    text = satz + " Die Garage ist mitversichert."
    erg = _mit_ki(lms, text, [("Garage", "name")])
    assert _zustand(erg, text, "Garage") == "angeboten", _uebersicht(erg)
    assert _zustand(erg, text, begriff) == "geschwaerzt", _uebersicht(erg)
    ohne = _ohne_ki(monkeypatch, text)
    assert _zustand(ohne, text, begriff) == "angeboten", _uebersicht(ohne)
    assert _zustand(ohne, text, "Garage") == "frei", _uebersicht(ohne)


# ----------------------------------------------------------------------
# K1-Angebote (UEB-1) und KI-Funde ohne Person: G1 ändert nichts
# ----------------------------------------------------------------------
ANREDEN = ["Sehr geehrte Frau Wimbauer,", "Hallo Herr Çelik,", "Liebe Frau Şahin,"]


# Nachbesserung 11, Runde 4 (V-T8-05): „Regen“ an einer Sachstelle („bei starkem Regen“) statt „bei Regen“ – ohne
# Artikel und ohne Beiwort ist „bei Regen“ keine Sachstelle und bleibt geschwärzt (Test darunter; Schutz steigt)
@pytest.mark.parametrize("anrede", ANREDEN)
@pytest.mark.parametrize("stelle, ki_wert, wort", [("der Wasserkocher", "der Wasserkocher", "Wasserkocher"),
                                                   ("starkem Regen", "Regen", "Regen")])
def test_ki_angebot_ueb1_bleibt_bei_genannter_person(lms, anrede, stelle, ki_wert, wort):
    text = f"{anrede}\nbei {stelle} ist der Schaden gemeldet. Ihr Tarif erstattet Ergotherapie zu 80 %."
    erg = _mit_ki(lms, text, [(ki_wert, "gesundheit")])
    name = anrede.split()[-1].rstrip(",")
    assert _zustand(erg, text, name) == "geschwaerzt", _uebersicht(erg)
    assert _zustand(erg, text, wort) == "angeboten", _uebersicht(erg)          # UEB-1, nie frei
    assert _zustand(erg, text, "Ergotherapie") == "geschwaerzt", _uebersicht(erg)   # G1 mit Person


# Nachbesserung 11, Runde 4 (V-T8-05, P1): „bei Regen“ (Präposition ohne Artikel und Beiwort) ist keine Sachstelle –
# „Regen“ bleibt geschwärzt wie auf dad88a5 (vorher Fall von test_ki_angebot_ueb1_bleibt_bei_genannter_person,
# angeboten; Schutz steigt, Rücknahme UEB-1 1075)
@pytest.mark.parametrize("anrede", ANREDEN)
@pytest.mark.parametrize("stelle", ["Regen", "Hagel"])
def test_ki_wert_ohne_sachstelle_bei_genannter_person_geschwaerzt(lms, anrede, stelle):
    text = f"{anrede}\nbei {stelle} ist der Schaden gemeldet. Ihr Tarif erstattet Ergotherapie zu 80 %."
    erg = _mit_ki(lms, text, [(stelle, "gesundheit")])
    assert _zustand(erg, text, anrede.split()[-1].rstrip(",")) == "geschwaerzt", _uebersicht(erg)
    assert _zustand(erg, text, stelle) == "geschwaerzt", _uebersicht(erg)
    assert _zustand(erg, text, "Ergotherapie") == "geschwaerzt", _uebersicht(erg)   # G1 mit Person


@pytest.mark.parametrize("zweiter_satz, ki_funde, wert, wert_zustand", [
    ("Die Akte 4471 wurde weitergeleitet.", [("Die Akte 4471 wurde weitergeleitet.", "kennung")], "4471", "geschwaerzt"),
    # Nachbesserung 11, Runde 4 (V-T8-05, P1): „Bei Regen“ ist keine Sachstelle -> geschwärzt wie auf dad88a5 (vorher
    # angeboten; Schutz steigt); „Bei starkem Regen“ ist eine und bleibt angeboten
    ("Bei Regen bleibt die Praxis geöffnet.", [("Regen", "gesundheit")], "Regen", "geschwaerzt"),
    ("Bei starkem Regen bleibt die Praxis geöffnet.", [("Regen", "gesundheit")], "Regen", "angeboten"),
    # K1: ohne positiven Beleg (in keiner geschlossenen Liste) bleibt das KI-Wort geschwärzt (Rücknahme #N11-ki 1081)
    ("Die Glasvitrine ist mitversichert.", [("Glasvitrine", "gesundheit")], "Glasvitrine", "geschwaerzt"),
])
@pytest.mark.parametrize("satz, begriff", SAETZE, ids=[b for _s, b in SAETZE])
def test_ki_fund_ohne_person_belegt_keine_person(lms, satz, begriff, zweiter_satz, ki_funde, wert, wert_zustand):
    text = satz + " " + zweiter_satz
    erg = _mit_ki(lms, text, ki_funde)
    assert _zustand(erg, text, wert) == wert_zustand, _uebersicht(erg)
    assert _zustand(erg, text, begriff) == "angeboten", _uebersicht(erg)        # Nr. 2: ohne Person angeboten


# ----------------------------------------------------------------------
# KI-Gesundheitswert (K2) und G1-Begriff im selben Text: angehakte Stellen gewinnen
# ----------------------------------------------------------------------
@pytest.mark.parametrize("anrede", ANREDEN)
def test_ki_gesundheitssatz_und_g1_mit_person(lms, anrede):
    text = f"{anrede}\nIhr Tarif erstattet Ergotherapie zu 80 %. Seit dem Sturz hat sie Schmerzen im Knie."
    erg = _mit_ki(lms, text, [("Seit dem Sturz hat sie Schmerzen im Knie.", "gesundheit")])
    for wert in (anrede.split()[-1].rstrip(","), "Ergotherapie", "Schmerzen", "Knie", "Sturz"):
        assert _zustand(erg, text, wert) == "geschwaerzt", (wert, _uebersicht(erg))


@pytest.mark.parametrize("kopf, person", [("Hallo Frau Çelik,", "Çelik"), ("Sehr geehrter Herr Wimbauer,", "Wimbauer"),
                                          ("Sehr geehrte Damen und Herren,", None), ("Tarifinformation", None)])
def test_ki_wert_ist_g1_satz(lms, monkeypatch, kopf, person):
    """Die KI meldet den Tarifsatz selbst als Gesundheitsangabe: der KI-Wert ist kurz (kein ganzer Satz nach V-T8-03)
    und wird geschwärzt – mit und ohne Person; ohne KI entscheidet G1 (mit Person geschwärzt, sonst angeboten)."""
    satz = "der Tarif erstattet Ergotherapie zu 80 %."
    text = f"{kopf}\n{satz}"
    erg = _mit_ki(lms, text, [(satz, "gesundheit")])
    for wert in ("Ergotherapie", "80 %", "Tarif"):
        assert _zustand(erg, text, wert) == "geschwaerzt", (wert, _uebersicht(erg))
    ohne = _ohne_ki(monkeypatch, text)
    assert _zustand(ohne, text, "Ergotherapie") == ("geschwaerzt" if person else "angeboten"), _uebersicht(ohne)
    if person:
        assert _zustand(ohne, text, person) == "geschwaerzt", _uebersicht(ohne)


_LANGSATZ = "Seit dem Unfall im Mai hat sie starke Schmerzen im rechten Knie und humpelt."
_LEISTUNGSSATZ = "Nach dem Unfall im Mai bekam sie zwölfmal Physiotherapie und Massagen bei uns."


@pytest.mark.parametrize("anrede", ANREDEN)
def test_ki_ganzer_gesundheitssatz_angeboten_g1_stuft_nicht_hoch(lms, monkeypatch, anrede):
    """V-T8-03 × G1: das KI-Angebot (ganzer Satz) bleibt bei genannter Person angeboten, nie frei; der Tarifbegriff im
    selben Dokument ist nach G1 geschwärzt. Ohne KI findet keine Regel die Wörter des Satzes (Vorgabe: KI aus).
    Nachbesserung 11, Runde 4 (V-T8-05): „Schmerzen“ hinter „sie starke“ steht an keiner Sachstelle und bleibt
    geschwärzt wie auf dad88a5 (vorher angeboten; Schutz steigt). Runde 4 (V-TW4-01/02): das klein geschriebene
    „humpelt“ steht in keiner geschlossenen Liste und nicht im Wortschatz (_kleinwort_belegt) und bleibt geschwärzt
    (vorher angeboten; Schutz steigt)."""
    text = f"{anrede}\n{_LANGSATZ} Ihr Tarif erstattet Ergotherapie bis 600 Euro im Jahr."
    erg = _mit_ki(lms, text, [(_LANGSATZ, "gesundheit")])
    assert _zustand(erg, text, anrede.split()[-1].rstrip(",")) == "geschwaerzt", _uebersicht(erg)
    for wert in ("Unfall", "Knie"):
        assert _zustand(erg, text, wert) == "angeboten", (wert, _uebersicht(erg))
    for wert in ("Schmerzen", "humpelt"):
        assert _zustand(erg, text, wert) == "geschwaerzt", (wert, _uebersicht(erg))
    assert _zustand(erg, text, "Ergotherapie") == "geschwaerzt", _uebersicht(erg)
    ohne = _ohne_ki(monkeypatch, text)
    assert _zustand(ohne, text, "Ergotherapie") == "geschwaerzt", _uebersicht(ohne)


@pytest.mark.parametrize("anrede", ANREDEN)
def test_ki_ganzer_satz_mit_wissensbegriffen_bei_person(lms, anrede):
    """Im angebotenen KI-Satz bleiben die Begriffe der Wissensbasis bei genannter Person geschwärzt (G1), der Rest des
    Satzes ist angeboten. Nachbesserung 11, Runde 4 (V-TW4-01): ein klein geschriebenes Wort in keiner geschlossenen
    Liste („zwölfmal“) belegt nichts und bleibt geschwärzt (vorher angeboten; Schutz steigt)."""
    text = f"{anrede}\n{_LEISTUNGSSATZ}"
    erg = _mit_ki(lms, text, [(_LEISTUNGSSATZ, "gesundheit")])
    for wert in ("Physiotherapie", "Massagen", "zwölfmal"):
        assert _zustand(erg, text, wert) == "geschwaerzt", (wert, _uebersicht(erg))
    for wert in ("Unfall", "bekam"):
        assert _zustand(erg, text, wert) == "angeboten", (wert, _uebersicht(erg))


# ----------------------------------------------------------------------
# Offener Punkt: mögliches Namenswort nur im KI-Gesundheitsfund – Name geschwärzt, Begriff nie frei
# ----------------------------------------------------------------------
NAMENSWERTE = [("Notiz: huber musste nach dem unfall ins krankenhaus.", "huber musste", "huber"),
               ("Notiz: Do musste nach dem Unfall ins Krankenhaus.", "Do musste", "Do"),
               ("Gesprächsvermerk: Oh klagt seit dem Sturz über Schmerzen.", "Oh klagt", "Oh"),
               ("Telefonnotiz: M3ier musste operiert werden.", "M3ier musste", "M3ier"),
               ("Notiz: d'Alessandro musste nach dem Unfall ins Krankenhaus.", "d'Alessandro musste", "d'Alessandro"),
               ("Seit dem Unfall hat unsere Lohmken Schmerzen im Knie.",
                "Seit dem Unfall hat unsere Lohmken Schmerzen im Knie.", "Lohmken")]


@pytest.mark.parametrize("notiz, ki_wert, name", NAMENSWERTE, ids=[n for _t, _w, n in NAMENSWERTE])
@pytest.mark.parametrize("satz, begriff", SAETZE, ids=[b for _s, b in SAETZE])
def test_namenswort_im_ki_gesundheitsfund_nie_frei(lms, satz, begriff, notiz, ki_wert, name):
    text = notiz + "\n" + satz
    erg = _mit_ki(lms, text, [(ki_wert, "gesundheit")])
    assert _zustand(erg, text, name) == "geschwaerzt", _uebersicht(erg)        # K1/K2: Namenslesart bleibt geschwärzt
    assert _zustand(erg, text, begriff) in ("angeboten", "geschwaerzt"), _uebersicht(erg)   # nie frei
