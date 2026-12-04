"""Nachbesserung 11, Runde 2: Torverletzungen auf 5e74691 (nur verschärfen gegenüber daa58e4, dad88a5 und 4925503).

V-TW2-01..04  Eine Person im Schreiben ist auch die Grußzeile mit Namen („Hallo Frau Wimbauer,“, „Guten Tag Herr
              Kreitmair,“, „Servus Quirin,“) und ein Rollenwort mit Namen ohne Doppelpunkt („Versicherungsnehmer
              Achleitner“, „VN Huberbauer“): eine Gesundheitsangabe ist dann nie „allgemein“ und bleibt geschwärzt wie auf
              dad88a5. Ohne Namen („Hallo zusammen,“, „Liebe Kolleginnen und Kollegen,“, „Lieber Kunde,“,
              „Versicherungsnehmer und versicherte Person“, „Tarif Familie Komfort“) bleibt sie Angebot (Ausnahme Nr. 2).
              Ein Begriff ganz ohne Kontextwort („Logopädie“) bleibt in einem Schreiben mit Person – auch mit einem
              Namen, den die Namenserkennung nicht kennt („Mitglied Hinterstoißer“), oder nach „Sehr geehrte Damen und
              Herren,“ – Angebot wie auf daa58e4 und wird nicht verworfen (Selbstprüfung); ohne Person bleibt er frei.
V-TW2-05..07  Ein KI-Wert ohne medizinisches Wort bleibt auch dann geschwärzt, wenn sein möglicher Name kurz ist („Xu
              musste“, „Ng klagt“), einen Apostroph hat („O'Neill stürzte“) oder von der Texterkennung mit einer Ziffer
              gelesen wurde („Pfnür1 musste“, „5chmidt kam“) – wie auf daa58e4/dad88a5. Deutsche Kurzwörter („Am Montag“,
              „Da war Regen“, „Do kam der Monteur“) und Wörter mit Zahl („3-Zimmer-Wohnung“, „Stufe2“) bleiben Angebot.
V-TW2-08/09   Nennt das Modell einen einzelnen Satz als Kennung, bleiben auch seine kurzen Kennungen geschwärzt („Akte
              4471“, „Sache K-12“); Beträge, Daten, Uhrzeiten, Prozentsätze, Fundstellen und Jahreszahlen in Zeitangaben
              nicht. Der Satz selbst und eine ganze Seite als Kennung bleiben Angebot.
Alle Namen, Nummern, Beträge und Anschriften sind frei erfunden."""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from anonymisierer import auftrag, ki, muster
from anonymisierer.analyse import analysiere_text
from anonymisierer.detektoren import ki_zweitpruefung as kd
from anonymisierer.detektoren import wissen_kontext as wk

AKT = set(auftrag.standard_kategorien())
ALLE = {k for k, _, _, _, an in muster.KATEGORIEN}


# ----------------------------------------------------------------------
# Hilfsfunktionen (wie tests/test_n11_nb1.py)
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
# V-TW2-01..04: Grußzeile mit Namen und Rollenwort mit Namen nennen eine Person
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, wert", [
    # die vier Proben des Torwarts
    ("Hallo Frau Wimbauer,\nIhr Tarif erstattet Ergotherapie bis 1.600 EUR je Kalenderjahr.", "Ergotherapie"),
    ("Guten Tag Herr Kreitmair,\ndie Physiotherapie ist bis 800 EUR versichert.", "Physiotherapie"),
    ("Versicherungsnehmer Achleitner\nIhr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Servus Quirin, die Ergotherapie zahlt dein Tarif bis 1.600 EUR.", "Ergotherapie"),
    # Abwandlungen: andere Grußformeln, Titel, Vornamen, Rollenwörter
    ("Liebe Frau Dr. Hirschvogel,\nIhr Tarif erstattet Ergotherapie bis 1.200 EUR.", "Ergotherapie"),
    ("Moin Herr Brüggemeier,\ndie Physiotherapie zahlt Ihr Tarif bis 900 EUR.", "Physiotherapie"),
    ("Grüß Gott Frau Pichlmair,\ndie Ergotherapie ist bis 1.600 EUR versichert.", "Ergotherapie"),
    ("Hallo Theresa,\ndein Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Hallo, Herr Zankl\nIhr Tarif erstattet Physiotherapie bis 800 EUR.", "Physiotherapie"),
    ("Lieber Vinzenz,\ndie Physiotherapie zahlt dein Tarif bis 800 EUR.", "Physiotherapie"),
    ("Hi Xaver,\ndie Ergotherapie zahlt dein Tarif bis 1.600 EUR.", "Ergotherapie"),
    ("VN Huberbauer\nIhr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Versicherungsnehmerin Frau Lechner-Gruber\nIhr Tarif erstattet Physiotherapie bis 800 EUR.", "Physiotherapie"),
    ("Kontoinhaber Moosrainer\nErstattung Ergotherapie bis 1.600 EUR", "Ergotherapie"),
    ("Familie Koch\nIhr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Versicherte Person Gstettner\nDie Ergotherapie ist bis 1.600 EUR versichert.", "Ergotherapie"),
])
def test_vtw2_01_04_gesundheit_bei_gruss_oder_rolle_mit_namen_geschwaerzt(text, wert):
    funde = _funde(text)
    assert _zustand_in(funde, wert) == "geschwaerzt", _uebersicht(funde)


@pytest.mark.parametrize("text, wert", [
    ("Hallo zusammen,\nder Tarif erstattet Ergotherapie bis 1.600 EUR je Kalenderjahr.", "Ergotherapie"),
    ("Liebe Kolleginnen und Kollegen,\ndie Physiotherapie ist im Tarif bis 800 EUR versichert.", "Physiotherapie"),
    ("Guten Tag,\nder Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Liebe Kundinnen und Kunden,\nder Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Tarifinformation\nVersicherungsnehmer und versicherte Person erhalten Ergotherapie bis 1.600 EUR.",
     "Ergotherapie"),
    ("Mitglied Nr. 4711\nDer Tarif erstattet Physiotherapie bis 800 EUR.", "Physiotherapie"),
    ("Hallo Team,\ndie Physiotherapie ist bis 800 EUR versichert.", "Physiotherapie"),
    ("Tarif Familie Komfort\nDie Ergotherapie ist bis 1.600 EUR versichert.", "Ergotherapie"),
    ("Lieber Kunde,\nIhr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Liebe Versicherte,\nder Tarif erstattet Physiotherapie bis 800 EUR.", "Physiotherapie"),
    ("Leistungsübersicht\nVersicherungsnehmer Daten siehe Antrag\nDie Ergotherapie ist bis 1.600 EUR versichert.",
     "Ergotherapie"),
    ("Liebe Grüße\nDie Ergotherapie ist bis 1.600 EUR versichert.", "Ergotherapie"),
])
def test_vtw2_01_04_gegenprobe_ohne_namen_angeboten(text, wert):
    funde = _funde(text)
    assert _zustand_in(funde, wert) == "angeboten", _uebersicht(funde)


@pytest.mark.parametrize("text, wert, name", [
    ("Liebe Patientinnen und Patienten,\ndie Ergotherapie erstattet der Tarif bis 1.600 EUR.", "Ergotherapie",
     "Patientinnen"),
    ("Moin Moin,\ndie Ergotherapie ist bis 1.600 EUR versichert.", "Ergotherapie", "Moin Moin"),
    ("Hallo Mitarbeitende,\ndie Physiotherapie ist bis 800 EUR versichert.", "Physiotherapie", "Mitarbeitende"),
    ("Liebe Leserinnen und Leser,\ndie Ergotherapie ist bis 1.600 EUR versichert.", "Ergotherapie", "Leserinnen"),
])
def test_vtw2_01_04_gegenprobe_mit_namensfund_geschwaerzt(text, wert, name):
    """Nachbesserung 11, Runde 3 (G1): bis 5335c81 Gegenproben „ohne Namen“ (angeboten). Die Namenserkennung meldet hier
    selbst einen Namen (Grußregel bzw. Namenserkennung; der Fund wird geschwärzt) – jeder Personenfund schließt
    „allgemein“ aus, der Gesundheitsbegriff wird geschwärzt (Schutz steigt)."""
    funde = _funde(text)
    assert any(f["kategorie"] == "namen" and f["text"] == name for f in funde), _uebersicht(funde)
    assert _zustand_in(funde, wert) == "geschwaerzt", _uebersicht(funde)


@pytest.mark.parametrize("text", [
    "Hallo Frau Wimbauer,", "Guten Tag Herr Kreitmair,", "Servus Quirin,", "Liebe Anna,", "Hi Xu,",
    "Grüß Gott Frau Pichler,", "Guten Abend, Herr Dr. Ostler", "Versicherungsnehmer Achleitner", "VN Huberbauer",
    "VP Brandlhuber", "Kundin Frau Lorch", "Patient Mustermann", "Familie Koch", "Eheleute Huber",
    "Mitglied Hinterstoißer", "Beihilfeberechtigter Zehetmair",
])
def test_vtw2_01_04_person_gegruesst_oder_mit_rolle(text):
    assert wk._person_gegruesst_oder_mit_rolle(text, 0, len(text))


@pytest.mark.parametrize("text", [
    "Hallo zusammen,", "Liebe Kolleginnen und Kollegen,", "Guten Tag,", "Liebe Kundinnen und Kunden,",
    "Versicherungsnehmer und versicherte Person", "Mitglied Nr. 4711", "Liebe Patientinnen und Patienten,",
    "Hallo Mitarbeitende,", "Familie Komfort", "Familie Bschorr ohne Namen der Wissensbasis",
    "Liebe Grüße", "Moin Moin,", "Hallo Team,", "Lieber Kunde,", "Liebe Versicherte,", "Liebe Eltern,",
    "Guten Morgen Deutschland", "Versicherungsnehmer: Achleitner", "Versicherte Person Daten",
    "Liebe Bürgerinnen und Bürger,", "Hallo Euch,", "Sehr geehrte Damen und Herren,",
])
def test_vtw2_01_04_gegenprobe_keine_person(text):
    """„Familie“ und „Eheleute“ nur mit einem Namen der Wissensbasis (sonst auch Tarifnamen); „Versicherungsnehmer:“
    mit Doppelpunkt ist ein Etikett (eigene Regeln), keine Rolle im Fließtext."""
    assert not wk._person_gegruesst_oder_mit_rolle(text, 0, len(text))


# Selbstprüfung Runde 2: ein Begriff der Wissensbasis ganz ohne Kontextwort (Klasse „ohne“, „Logopädie“, „Massage“ –
# kein „…therapie“) in einem Schreiben, das eine Person nennt, deren Namen die Namenserkennung nicht kennt
# („Mitglied Hinterstoißer“), war auf daa58e4 „allgemein“ und angeboten. Mit der Personenregel ist er nicht mehr
# „allgemein“; er bleibt Angebot (Personenbezug laut Detektor), statt verworfen zu werden. Ebenso nach der Anrede
# „Sehr geehrte Damen und Herren,“ (Personenzeile laut Detektor): auf 5e74691 auch in „Maximal“ frei, auf daa58e4
# angeboten. „Maximal“ schwärzt beides.
_OHNE_KONTEXTWORT = ["Logopädie", "Zahnreinigung", "Massage", "Akupunktur", "Zahnersatz", "Hörgerät", "Osteopathie",
                     "Lymphdrainage"]


def _zustand(text, wert, profil="hoch"):
    aktive = AKT if profil == "hoch" else auftrag.stufe_kategorien(auftrag.PROFILE, profil, ALLE)
    return _zustand_in(analysiere_text(text, aktive, [], [], profil=profil), wert)


@pytest.mark.parametrize("kopf, satz", [
    ("Mitglied Hinterstoißer", "Ihr Tarif erstattet {b} bis 600 EUR je Kalenderjahr."),
    ("Mitglied Hinterstoißer", "Die {b} ist bis 600 EUR versichert."),
    ("VN Hinterstoißer", "Ihr Tarif erstattet {b} bis 600 EUR je Kalenderjahr."),
    ("VN Hinterstoißer", "Die {b} ist bis 600 EUR versichert."),
    ("Kontoinhaber Moosrainer", "Die {b} ist bis 600 EUR versichert."),
    ("Sehr geehrte Damen und Herren,", "Die {b} ist bis 600 EUR versichert."),
    ("Sehr geehrte Damen und Herren,", "Ihr Tarif erstattet {b} bis 600 EUR je Kalenderjahr."),
    ("Sehr geehrte Kundin, sehr geehrter Kunde,", "Die {b} ist bis 600 EUR versichert."),
    ("Sehr geehrte Kundin, sehr geehrter Kunde,", "Ihr Tarif erstattet {b} bis 600 EUR je Kalenderjahr."),
])
@pytest.mark.parametrize("begriff", _OHNE_KONTEXTWORT)
def test_vtw2_01_04_begriff_ohne_kontextwort_mit_person_angeboten(kopf, satz, begriff):
    text = kopf + "\n" + satz.format(b=begriff)
    assert _zustand(text, begriff) == "angeboten", _uebersicht(_funde(text))
    assert _zustand(text, begriff, "maximal") == "geschwaerzt"


@pytest.mark.parametrize("text", [
    "Hallo zusammen,\nEine {b} beim Umzug ist kein Hausratschaden.",
    "Mitglied Nr. 4711\nEine {b} beim Umzug ist kein Hausratschaden.",
    "Merkblatt zur Hausratversicherung\nEine {b} beim Umzug ist kein Hausratschaden.",
])
@pytest.mark.parametrize("begriff", _OHNE_KONTEXTWORT)
def test_vtw2_01_04_gegenprobe_begriff_ohne_kontextwort_ohne_person_frei(text, begriff):
    """Ohne jede Person bleibt ein Begriff ohne Kontextwort frei (GP-V02), auch in „Maximal“."""
    text = text.format(b=begriff)
    for profil in ("hoch", "maximal"):
        assert _zustand(text, begriff, profil) == "frei", (profil, _uebersicht(_funde(text)))


# ----------------------------------------------------------------------
# V-TW2-05..07: kurze Namen, Apostroph, Lesart der Texterkennung mit Ziffer im KI-Wert
# ----------------------------------------------------------------------
@pytest.mark.parametrize("wert", [
    "Xu musste", "Ng klagt", "Pfnür1 musste", "O'Neill stürzte", "5chmidt kam", "Oz klagte", "Li stürzte",
    "0'Neill stürzte", "Me1er musste", "D'Arcy stürzte", "Wu kam nicht", "Vermerk: Ho stürzte",
])
def test_vtw2_05_07_kurzer_oder_gelesener_name_passt(wert):
    assert not kd.alle_harmlos(wert)          # Runde 3 (P1): statt name_im_wert – nicht jedes Wort belegt harmlos
    assert kd.gestalt_unpassend("gesundheit", "diagnose", wert) is False


@pytest.mark.parametrize("wert", [
    "Am Montag regnete es", "Da war Regen", "Die Prüfung dauert zwei Wochen.", "Schadenmeldung vom 12. Mai 2026",
    "3-Zimmer-Wohnung im Erdgeschoss", "Stufe2 im Tarif", "Um 14 Uhr kam Regen", "Ob es regnet",
    "Do kam der Monteur", "Na gut", "B2B Vertrag",
])
def test_vtw2_05_07_gegenprobe_kurzwoerter_und_zahlwoerter_bleiben_unpassend(wert):
    """Nachbesserung 11, Runde 3 (P1): Erwartung umgekehrt (Schutz steigt) – ein kurzes groß geschriebenes Wort („Am“,
    „Da“, „Do“, „Na“, „Ob“, „Um“, „Die“) und ein Wort mit Ziffer sind nie belegt harmlos: geschwärzt wie auf daa58e4."""
    assert not kd.alle_harmlos(wert)
    assert kd.gestalt_unpassend("gesundheit", "diagnose", wert) is False


@pytest.mark.parametrize("wort, soll", [
    ("Xu", True), ("Ng", True), ("XU", True), ("Oz", True), ("O'Neill", True), ("D'Arcy", True), ("Pfnür1", True),
    ("5chmidt", True), ("0'Neill", True),
    ("Am", False), ("Da", False), ("Zu", False), ("Du", False), ("Do", False), ("St", False), ("Nr", False),
    ("AM", False), ("EU", False), ("Euro5", False), ("Stufe2", False), ("B2B", False), ("Kw12", False),
    ("3-Zimmer-Wohnung", False), ("10-jährige", False), ("4471", False), ("A7", False), ("l'Auto", False),
])
def test_vtw2_05_07_kurzform_name(wort, soll):
    """Nachbesserung 11, Runde 3 (P1): _kurzform_name entfällt; soll war „Kurzform eines Namens“. Jetzt zählt der
    positive Beleg: keines der Wörter ist belegt harmlos (kurz und groß, Versalien, Ziffer, Apostroph) – auch die
    vorherigen Gegenproben (soll False) verhindern die Herabstufung (Schutz steigt)."""
    assert kd.harmlos_belegt(wort) is False


@pytest.mark.parametrize("text, wert, name", [
    # die Proben des Torwarts
    ("Notiz Schadenaufnahme: Xu musste nach dem Unfall ins Krankenhaus.", "Xu musste", "Xu"),
    ("Gesprächsvermerk: Ng klagt seit dem Sturz über Schmerzen im Rücken.", "Ng klagt", "Ng"),
    ("Telefonnotiz vom Montag: Pfnür1 musste operiert werden.", "Pfnür1 musste", "Pfnür1"),
    # Abwandlungen
    ("Vermerk Hausrat: O'Neill stürzte im Treppenhaus.", "O'Neill stürzte", "O'Neill"),
    ("Aktennotiz: Li stürzte auf der nassen Treppe.", "Li stürzte", "Li"),
    ("Rückruf: 5chmidt kam nach dem Unfall in die Klinik.", "5chmidt kam", "5chmidt"),
    ("Schadenaufnahme: Oz klagte nach dem Auffahrunfall.", "Oz klagte", "Oz"),
])
def test_vtw2_05_07_ki_diagnose_mit_kurzem_namen_geschwaerzt(lms, text, wert, name):
    funde = _mit_ki(lms, text, [{"text": wert, "art": "gesundheit"}])
    assert _zustand_in(funde, name) == "geschwaerzt", _uebersicht(funde)


@pytest.mark.parametrize("text, wert", [
    ("Die Prüfung dauert zwei Wochen.", "Die Prüfung dauert zwei Wochen."),
    ("Am Montag regnete es stark, der Keller blieb trocken.", "Am Montag regnete es"),
    ("Da war Regen im Spiel, sagt der Gutachter.", "Da war Regen"),
    ("Vermietet ist die 3-Zimmer-Wohnung im Erdgeschoss.", "3-Zimmer-Wohnung im Erdgeschoss"),
])
def test_vtw2_05_07_gegenprobe_ki_wert_ohne_namen_nur_angeboten(lms, text, wert):
    """Nachbesserung 11, Runde 3 (P1): Erwartung umgekehrt (Schutz steigt) – „Die“, „Am“, „Da“ (kurz und groß) bzw. die
    Ziffer verhindern die Herabstufung: geschwärzt wie auf daa58e4."""
    funde = _mit_ki(lms, text, [{"text": wert, "art": "gesundheit"}])
    assert _zustand_in(funde, wert) == "geschwaerzt", _uebersicht(funde)


# ----------------------------------------------------------------------
# V-TW2-08/09: kurze Kennungen im einzelnen Satz als Kennung
# ----------------------------------------------------------------------
@pytest.mark.parametrize("wort, davor, soll", [
    ("4471", "Akte", True), ("K-12", "Sache", True), ("A7", "Akte", True), ("2027", "Akte", True),
    ("B-31", "Vorgang", True), ("4471", "Nr.", True),
    ("12", "Nr.", False), ("7", "Nr.", False), ("3.", "", False), ("1.250,00", "", False), ("1.600", "über", False),
    ("2,5", "", False), ("12.05.2026", "am", False), ("12.03.", "am", False), ("14:30", "um", False),
    ("80%", "", False), ("2027", "Mai", False), ("2027", "Jahr", False), ("2019", "seit", False),
    ("2026", "Stand", False), ("2025-04", "", False), ("823", "§", False), ("113", "Abs.", False),
])
def test_vtw2_08_09_kurze_kennung(wort, davor, soll):
    assert kd.kurze_kennung(wort, davor) is soll


@pytest.mark.parametrize("satz, soll", [
    ("Die Akte 4471 wurde gestern an den Regulierer weitergeleitet.", ["4471"]),
    ("Die Sache K-12 liegt beim Gutachter zur Prüfung vor.", ["K-12"]),
    ("Am 12.05.2026 um 14:30 Uhr zahlten wir 1.250,00 EUR, also 80% der Summe.", []),
    ("Seit 2019 liegt der Vorgang beim Regulierer.", []),
    ("Im Jahr 2027 prüft der Regulierer erneut.", []),
    ("Der Gutachter kommt am 3. Juni 2027 zur Besichtigung.", []),
    ("Nach § 823 BGB haftet der Schädiger für 1.600 Schäden.", []),
])
def test_vtw2_08_09_kennungen_im_satz(satz, soll):
    assert kd.kennungen_im_satz(satz) == soll


@pytest.mark.parametrize("satz, nummer", [
    # die Proben des Torwarts
    ("Die Akte 4471 wurde gestern an den Regulierer weitergeleitet.", "4471"),
    ("Die Sache K-12 liegt beim Gutachter zur Prüfung vor.", "K-12"),
    # Abwandlungen
    ("Die Akte 7719 ging heute an den Regulierer zur Prüfung.", "7719"),
    ("Vorgang B-31 liegt beim Regulierer zur Prüfung vor.", "B-31"),
    ("Der Fall A7 wurde dem Regulierer heute vorgelegt.", "A7"),
])
def test_vtw2_08_09_kurze_kennung_im_einzelnen_satz_geschwaerzt(lms, satz, nummer):
    funde = _mit_ki(lms, "Interne Notiz\n" + satz, [{"text": satz, "art": "kennung"}])
    assert _zustand_in(funde, nummer) == "geschwaerzt", _uebersicht(funde)
    # Nachbesserung 11, Runde 3 (K2): der Satz selbst bleibt Angebot; darin bleibt jedes nicht belegt harmlose Wort
    # geschwärzt („Regulierer“, „weitergeleitet“ – vorher lesbar; Schutz steigt)
    assert any(not st.get("an", True) and (st.get("text") or "").rstrip(".") == satz.rstrip(".")
               for f in funde for st in f["stellen"]), _uebersicht(funde)


@pytest.mark.parametrize("satz, werte", [
    ("Die Zahlung über 1.250,00 EUR ging am 12.05.2026 um 14:30 Uhr an den Regulierer.", ["1.250,00", "14:30"]),
    ("Seit 2019 liegt der Vorgang beim Regulierer, er prüft 80% der Summe.", ["2019", "80%"]),
])
def test_vtw2_08_09_gegenprobe_betrag_datum_zeit_bleiben_ohne_schwaerzung(lms, satz, werte):
    """Nachbesserung 11, Runde 3 (K2): Erwartung umgekehrt (Schutz steigt) – im Satz als Kennung bleibt jedes Wort mit
    Ziffer geschwärzt, auch Betrag, Datum, Uhrzeit, Prozentsatz und Jahreszahl (Über-Schwärzung wie dad88a5)."""
    funde = _mit_ki(lms, "Interne Notiz\n" + satz, [{"text": satz, "art": "kennung"}])
    for wert in werte:
        assert _zustand_in(funde, wert) == "geschwaerzt", (wert, _uebersicht(funde))


_SEITE_B = ["Schadenmeldung Hausrat, interne Ablage",
            "Die Akte 4471 wurde gestern an den Regulierer weitergeleitet.",
            "Am Dienstag zog ein Hagelschauer über den Ort; das Vordach ist eingedrückt.",
            "Rückfragen bitte an den Innendienst."]


def test_vtw2_08_09_gegenprobe_ganze_seite_als_kennung_bleibt_angebot(lms):
    text = "\n".join(_SEITE_B)
    ki.EINSTELLUNG["aktiv"] = False
    ki.zuruecksetzen()
    ohne = _zustand_in(_funde(text), "4471")
    ki.EINSTELLUNG["aktiv"] = True
    funde = _mit_ki(lms, text, [{"text": " ".join(" ".join(_SEITE_B).split()), "art": "kennung"}])
    assert ohne != "geschwaerzt"
    assert _zustand_in(funde, "4471") != "geschwaerzt", _uebersicht(funde)
