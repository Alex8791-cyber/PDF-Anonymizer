"""Nachbesserung 11, Runde 3, Strang KI-Zweitprüfung: Beweislast umkehren (P1) bei jeder Herabstufung eines KI-Funds.

K1 / V-TW3-04..06  Ein KI-Fund wird nur dann bloß angeboten (UEB-1: Gesundheit ohne medizinisches Wort, „Straße“ ohne
                   Straßengestalt, Hauptwort hinter einem Artikel) oder von der Schutzregel verworfen, wenn JEDES Wort
                   positiv als harmlos belegt ist: geschlossene Listen (Funktionswörter und geschlossene Wortklassen,
                   Alltags-, Sach-, Berufs-, Etikettwörter, Kalenderwort in Datumsform; Zahl-, Datums- und Betragsformen
                   nur im Anschrift-Zweig) und keine Namenslesart in irgendeiner Schreibweise (auch mehrdeutig). Jedes
                   andere Wort verhindert die Herabstufung – unbekannt, kurz und groß („Do“, „An“, „Um“, „Oh“, „Na“,
                   „Im“, „Mo“, „Di“, „Du“), Initiale („K.“), klein außerhalb der Listen („huber“), mit Ziffer (jede Ziffer
                   als Lesart: „M3ier“, „Lan9“, „7ran“), Apostroph, Namenspartikel, Versalien, Großbuchstabe außerhalb
                   des deutschen Alphabets („Çelik“): geschwärzt wie auf daa58e4.
K2 / V-TW3-07      Meldet das Modell einen ganzen Satz als Kennung, bleibt darin jedes nicht belegt harmlose Wort
                   geschwärzt, besonders jedes Wort mit Ziffer („77“, „12/34“, „12.345“, „1.234.567“, „07/11“, „Nr. 77“,
                   Datum, Jahr, Betrag) und kennungsartige Wörter ohne Ziffer („KX-AB“); nur der Rest wird angeboten.
                   Ebenso im Gesundheitssatz, den die Prüfung ganz anbietet: ein Name oder eine Zahl darin bleibt
                   geschwärzt.
Gegenproben        Belegt harmlose Werte bleiben Angebot (Tauschzeilen 1075–1081: „Regen“, „Garage“, „Bitte Rückruf bis
                   Donnerstag.“, „Betrag 1.250“, „Angebot Nr. 77 vom Dachdecker“, „der Wasserkocher“); im angebotenen
                   Satz bleiben Funktionswörter und Alltagswörter ohne Namenslesart lesbar. Runde 4 (V-T8-05): ein groß
                   geschriebenes Wort einer offenen Wortklasse nur, wo es im Dokument an einer Sachstelle steht („bei
                   starkem Regen“, „In der Garage“, „Bitte um einen Rückruf am Donnerstag.“, „über einen Betrag
                   1.250“); sonst geschwärzt wie auf daa58e4 (Rücknahme in tausch_n11.txt, Abschnitt N11/4).
Alle Namen, Nummern, Beträge und Anschriften sind frei erfunden."""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from anonymisierer import auftrag, ki
from anonymisierer.analyse import analysiere_text
from anonymisierer.detektoren import ki_zweitpruefung as kd

AKT = set(auftrag.standard_kategorien())


# ----------------------------------------------------------------------
# Hilfsfunktionen (wie tests/test_n11_nb2.py)
# ----------------------------------------------------------------------
def _funde(text, profil="hoch"):
    return analysiere_text(text, AKT, [], [], profil=profil)


def _zustand(funde, text, wert) -> str:
    """Zustand des Werts an jeder seiner Stellen im Text: „geschwaerzt“ (jedes Vorkommen liegt ganz in einer angehakten
    Stelle), „angeboten“ (jedes Vorkommen ist mindestens abgewählt gedeckt) oder „frei“."""
    stellen = [(st["start"], st["ende"], st.get("an", True)) for f in funde for st in f["stellen"] if "start" in st]
    vorkommen = [m.start() for m in re.finditer(re.escape(wert), text)]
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


def _mit_ki(lms, text, funde, profil="hoch"):
    lms.funde = [{"text": w, "art": a, "sicher": True} for w, a in funde]
    ki.zuruecksetzen()
    return _funde(text, profil)


# ----------------------------------------------------------------------
# Gegenproben des Torwarts (Runde 3: tw3_repro/ki_proben_tw3.py, Runde 2: tw2_repro/ki_proben_tw2.py) – auf 5335c81
# rot (21 bzw. 1 Wert nur angeboten), hier jeder Zielwert geschwärzt
# ----------------------------------------------------------------------
PROBEN_TW3 = [
    # V-TW3-04: deutsches Kurzwort zugleich Familienname
    ("n01_do", "Notiz Schadenaufnahme: Do musste nach dem Unfall ins Krankenhaus.", [("Do musste", "gesundheit")], ["Do"]),
    ("n02_oh", "Gesprächsvermerk: Oh klagt seit dem Sturz über Schmerzen im Rücken.", [("Oh klagt", "gesundheit")],
     ["Oh"]),
    ("n03_an", "Telefonnotiz vom Montag: An musste nach dem Sturz operiert werden.", [("An musste", "gesundheit")],
     ["An"]),
    ("n04_um", "Vermerk Hausrat: Um stürzte im Treppenhaus und brach sich den Arm.", [("Um stürzte", "gesundheit")],
     ["Um"]),
    ("n05_mo", "Notiz: Mo musste nach dem Unfall ins Krankenhaus.", [("Mo musste", "gesundheit")], ["Mo"]),
    ("n06_di", "Notiz: Di klagt seit dem Sturz über Schmerzen im Knie.", [("Di klagt", "gesundheit")], ["Di"]),
    ("n11_du", "Notiz: Du musste nach dem Unfall ins Krankenhaus.", [("Du musste", "gesundheit")], ["Du"]),
    ("n12_na", "Gesprächsvermerk: Na klagt seit dem Sturz über Schmerzen im Rücken.", [("Na klagt", "gesundheit")],
     ["Na"]),
    ("n13_im", "Vermerk Hausrat: Im stürzte im Treppenhaus und brach sich den Arm.", [("Im stürzte", "gesundheit")],
     ["Im"]),
    ("n07_li", "Notiz: Li musste nach dem Unfall ins Krankenhaus.", [("Li musste", "gesundheit")], ["Li"]),
    ("n08_le", "Notiz: Le klagt seit dem Sturz über Schmerzen im Rücken.", [("Le klagt", "gesundheit")], ["Le"]),
    ("n09_vu", "Notiz: Vu musste nach dem Unfall ins Krankenhaus.", [("Vu musste", "gesundheit")], ["Vu"]),
    ("n10_ho", "Notiz: Ho musste nach dem Sturz operiert werden.", [("Ho musste", "gesundheit")], ["Ho"]),
    # V-TW3-05: Lesart der Texterkennung mit Ziffer
    ("o01_m3ier", "Telefonnotiz vom Montag: M3ier musste operiert werden.", [("M3ier musste", "gesundheit")], ["M3ier"]),
    ("o02_lan9", "Gesprächsnotiz: Lan9 klagt seit dem Sturz über Schmerzen.", [("Lan9 klagt", "gesundheit")], ["Lan9"]),
    ("o03_7ran", "Notiz: 7ran musste nach dem Unfall ins Krankenhaus.", [("7ran musste", "gesundheit")], ["7ran"]),
    ("o04_kre1d1mayr", "Notiz: Kre1d1mayr musste nach dem Unfall ins Krankenhaus.", [("Kre1d1mayr musste", "gesundheit")],
     ["Kre1d1mayr"]),
    # V-TW3-06: andere Schreibweisen
    ("w01_klein", "notiz: huber musste nach dem unfall ins krankenhaus.", [("huber musste", "gesundheit")], ["huber"]),
    ("w02_initial", "Notiz: K. musste nach dem Unfall ins Krankenhaus.", [("K. musste", "gesundheit")], ["K."]),
    ("w03_doppel_kurz", "Gesprächsvermerk: Ng-Pfnürl klagt seit dem Sturz über Schmerzen.",
     [("Ng-Pfnürl klagt", "gesundheit")], ["Ng-Pfnürl"]),
    ("w04_d_apostroph", "Notiz: d'Alessandro musste nach dem Unfall ins Krankenhaus.",
     [("d'Alessandro musste", "gesundheit")], ["d'Alessandro"]),
    ("w05_cedille", "Notiz: Çelik musste nach dem Unfall ins Krankenhaus.", [("Çelik musste", "gesundheit")], ["Çelik"]),
    # V-TW3-07: Satz als Kennung
    ("s01_zweistellig", "Die Akte 77 wurde gestern an den Regulierer weitergeleitet.",
     [("Die Akte 77 wurde gestern an den Regulierer weitergeleitet.", "kennung")], ["77"]),
    ("s02_schraeg", "Die Akte 12/34 liegt beim Gutachter zur Prüfung vor.",
     [("Die Akte 12/34 liegt beim Gutachter zur Prüfung vor.", "kennung")], ["12/34"]),
    ("s03_jahr_monat", "Die Akte 2024-07 liegt beim Gutachter zur Prüfung vor.",
     [("Die Akte 2024-07 liegt beim Gutachter zur Prüfung vor.", "kennung")], ["2024-07"]),
    ("s04_gegliedert", "Die Akte 12.345 wurde gestern an den Regulierer weitergeleitet.",
     [("Die Akte 12.345 wurde gestern an den Regulierer weitergeleitet.", "kennung")], ["12.345"]),
    ("s05_gericht", "Das Verfahren 4 O 12/24 ruht derzeit beim Landgericht.",
     [("Das Verfahren 4 O 12/24 ruht derzeit beim Landgericht.", "kennung")], ["12/24"]),
    ("s06_gegliedert7", "Die Akte 1.234.567 wurde gestern an den Regulierer weitergeleitet.",
     [("Die Akte 1.234.567 wurde gestern an den Regulierer weitergeleitet.", "kennung")], ["1.234.567"]),
    ("s07_schraeg0", "Die Sache 07/11 wird nächste Woche entschieden.",
     [("Die Sache 07/11 wird nächste Woche entschieden.", "kennung")], ["07/11"]),
    ("s08_nr_zweistellig", "Die Akte Nr. 77 liegt beim Gutachter zur Prüfung vor.",
     [("Die Akte Nr. 77 liegt beim Gutachter zur Prüfung vor.", "kennung")], ["77"]),
    # Kontrollen (V-TW2-05..09)
    ("c01_xu", "Notiz Schadenaufnahme: Xu musste nach dem Unfall ins Krankenhaus.", [("Xu musste", "gesundheit")],
     ["Xu"]),
    ("c02_pfnuer1", "Telefonnotiz vom Montag: Pfnür1 musste operiert werden.", [("Pfnür1 musste", "gesundheit")],
     ["Pfnür1"]),
    ("c03_4471", "Die Akte 4471 wurde gestern an den Regulierer weitergeleitet.",
     [("Die Akte 4471 wurde gestern an den Regulierer weitergeleitet.", "kennung")], ["4471"]),
    ("c04_k12", "Die Sache K-12 liegt beim Gutachter zur Prüfung vor.",
     [("Die Sache K-12 liegt beim Gutachter zur Prüfung vor.", "kennung")], ["K-12"]),
]

PROBEN_TW2 = [
    ("k01_name2_mehrwort", "Notiz Schadenaufnahme: Xu musste nach dem Unfall ins Krankenhaus.",
     [("Xu musste", "gesundheit")], ["Xu"]),
    ("k02_name2_mehrwort", "Gesprächsvermerk: Ng klagt seit dem Sturz über Schmerzen im Rücken.",
     [("Ng klagt", "gesundheit")], ["Ng"]),
    ("k03_name2_einzeln", "Rückfrage zum Arztbericht bei Xu.", [("Xu.", "gesundheit")], ["Xu"]),
    ("k04_ocr_ziffer", "Telefonnotiz vom Montag: Pfnür1 musste operiert werden.",
     [("Pfnür1 musste", "gesundheit")], ["Pfnür1"]),
    ("k05_versal", "Gesprächsnotiz: LOHMKEN BLITZSCHLAG im Garten, danach Klinik.",
     [("LOHMKEN BLITZSCHLAG", "gesundheit")], ["LOHMKEN"]),
    ("k06_apostroph", "Vermerk Hausrat: O'Neill stürzte im Treppenhaus.", [("O'Neill stürzte", "gesundheit")],
     ["O'Neill"]),
    ("k07_bindestrich", "Vermerk Unfall: Kreil-Abenthum stürzte von der Leiter.",
     [("Kreil-Abenthum stürzte", "gesundheit")], ["Kreil-Abenthum"]),
    ("k08_kennung4", "Die Akte 4471 wurde gestern an den Regulierer weitergeleitet.",
     [("Die Akte 4471 wurde gestern an den Regulierer weitergeleitet.", "kennung")], ["4471"]),
    ("k09_kennung_kurz_buchst", "Die Sache K-12 liegt beim Gutachter zur Prüfung vor.",
     [("Die Sache K-12 liegt beim Gutachter zur Prüfung vor.", "kennung")], ["K-12"]),
    ("k10_kennung6_kontrolle", "Die Sache 448812 wurde an den Regulierer weitergeleitet.",
     [("Die Sache 448812 wurde an den Regulierer weitergeleitet.", "kennung")], ["448812"]),
    ("k11_name_kb_kontrolle", "Notiz: Pfnürl musste nach dem Sturz zum Arzt.", [("Pfnürl musste", "gesundheit")],
     ["Pfnürl"]),
    # Tauschzeile 1076 („Die Prüfung dauert zwei Wochen.“): „Die“ und „dauert“ sind nicht belegt harmlos -> wie daa58e4
    ("k12_ohne_name_kontrolle", "Die Prüfung dauert zwei Wochen.", [("Die Prüfung dauert zwei Wochen.", "gesundheit")],
     ["Prüfung"]),
]


@pytest.mark.parametrize("name, text, funde, ziele", PROBEN_TW3, ids=[p[0] for p in PROBEN_TW3])
def test_vtw3_gegenproben_torwart_geschwaerzt(lms, name, text, funde, ziele):
    erg = _mit_ki(lms, text, funde)
    for wert in ziele:
        assert _zustand(erg, text, wert) == "geschwaerzt", (name, wert, _uebersicht(erg))


@pytest.mark.parametrize("name, text, funde, ziele", PROBEN_TW2, ids=[p[0] for p in PROBEN_TW2])
def test_vtw2_gegenproben_torwart_geschwaerzt(lms, name, text, funde, ziele):
    erg = _mit_ki(lms, text, funde)
    for wert in ziele:
        assert _zustand(erg, text, wert) == "geschwaerzt", (name, wert, _uebersicht(erg))


# ----------------------------------------------------------------------
# K1: Abwandlungen je Klasse (Regel statt Wortliste, P3)
# ----------------------------------------------------------------------
# alle deutschen Kurzwörter mit zwei Buchstaben (groß am Satzanfang) und häufige ost-/südostasiatische Familiennamen
KURZ_DEUTSCH = ["Ab", "Ah", "Am", "An", "Au", "Da", "Di", "Do", "Du", "Eh", "Ei", "Er", "Es", "Ex", "Fr", "Ha", "He",
                "Hi", "Im", "In", "Ja", "Je", "Mi", "Mo", "Na", "Nu", "Ob", "Oh", "Pi", "Po", "Sa", "So", "Um", "Wo",
                "Zu", "Ui"]
KURZ_ASIATISCH = ["Xu", "Ng", "Li", "Le", "Vu", "Ho", "Wu", "Ma", "Yu", "Lu", "Hu", "Qi", "Ye", "Ko", "Ly", "Ta",
                  "To", "Vo", "Ge", "Gu", "Su", "Yi", "Bui", "Cao", "Dao", "Goh", "Han", "Kim", "Lee", "Lim", "Lin",
                  "Liu", "Mai", "Ngo", "Ong", "Pak", "Seo", "Sun", "Tan", "Teo", "Cho", "Yoo", "Xie", "Zhu"]
RAHMEN = ["{x} musste", "{x} klagt", "{x} leidet an", "Notiz: {x}", "{x}", "bei {x}", "der {x}", "ein {x}",
          "Huber und {x}"]


@pytest.mark.parametrize("x", KURZ_DEUTSCH + KURZ_ASIATISCH)
def test_k1_kurzes_grosses_wort_verhindert_herabstufung(x):
    assert kd.harmlos_belegt(x) is False
    for r in RAHMEN:
        wert = r.format(x=x)
        assert kd.gestalt_unpassend("gesundheit", "diagnose", wert) is False, wert
        assert kd.gestalt_unpassend("gesundheit", "medikament", wert) is False, wert
        assert kd.gestalt_unpassend("anschrift", "strasse", wert) is False, wert


@pytest.mark.parametrize("name", ["Meier", "Lohmken", "Pfnürl", "Xu", "Do"])
def test_k1_jede_ziffer_an_jeder_stelle_ist_eine_lesart(name):
    """Jede Ziffer 0–9 an jeder Stelle (ersetzt oder eingefügt) ist eine mögliche Lesart der Texterkennung."""
    for z in "0123456789":
        formen = {name[:i] + z + name[i + 1:] for i in range(len(name))} | {name[:i] + z + name[i:]
                                                                         for i in range(len(name) + 1)}
        for w in formen:
            assert kd.harmlos_belegt(w) is False, w
            assert kd.gestalt_unpassend("gesundheit", "diagnose", f"{w} musste") is False, w
            assert kd.gestalt_unpassend("gesundheit", "diagnose", f"Notiz: {w}") is False, w


@pytest.mark.parametrize("wert", [
    # klein, Initiale, Versalien, Apostroph, Bindestrich, Großbuchstabe außerhalb des deutschen Alphabets
    "huber musste", "meier klagt", "lohmken leidet an", "pfnürl musste", "K. musste", "M. klagt", "Ç. musste",
    "HUBER musste", "LOHMKEN klagt", "PFNÜRL musste", "XU musste", "d'Alessandro musste", "D'Arcy klagt",
    "O'Neill musste", "O'Brien klagt", "dell'Olio musste", "Ng-Pfnürl klagt", "Kreil-Abenthum stürzte",
    "Çelik musste", "Şahin klagt", "Łukasz musste", "Øster klagt", "Åberg musste", "Žižek klagt", "Čapek musste",
    "Ğürsel klagt", "İnan musste", "Śliwa klagt",
    # Namenspartikel
    "von Lohmken musste", "van Dijk klagt", "de Vries musste", "di Stefano klagt", "da Silva musste",
    "del Piero klagt", "della Rovere musste", "ten Brink klagt", "ter Horst musste", "zu Guttenberg klagt",
    # Familienname der Wissensbasis, auch mehrdeutig
    "Keller", "Fink.", "Koch musste", "Montag klagt", "Mai musste",
])
def test_k1_schreibweisen_verhindern_herabstufung(wert):
    assert kd.gestalt_unpassend("gesundheit", "diagnose", wert) is False
    assert not kd.alle_harmlos(wert)


@pytest.mark.parametrize("art, kategorie, wert", [
    # Tauschzeilen 1075, 1078: Alltagswort ohne Namenslesart, Satz aus belegten Wörtern
    ("gesundheit", "diagnose", "Regen"), ("gesundheit", "diagnose", "Wasser"), ("gesundheit", "diagnose", "Garage"),
    ("gesundheit", "diagnose", "Dachrinne"), ("gesundheit", "diagnose", "Bitte Rückruf bis Donnerstag."),
    ("gesundheit", "diagnose", "am Mittwoch"), ("gesundheit", "medikament", "Wasserkocher"),
    # Tauschzeilen 1077, 1079, 1080: Anschrift ohne Straßengestalt, Zahl- und Betragsformen
    ("anschrift", "strasse", "Betrag 1.250"), ("anschrift", "strasse", "00 EUR"),
    ("anschrift", "strasse", "Rechnung Nr. 4 vom Installateur"), ("anschrift", "strasse", "Summe laut Angebot 2.340,50 EUR"),
    ("anschrift", "strasse", "Angebot Nr. 77 vom Dachdecker"), ("anschrift", "strasse", "2027"),
    ("anschrift", "strasse", "Vertrag 4711"),
])
def test_k1_gegenprobe_belegt_harmlos_bleibt_angebot(art, kategorie, wert):
    assert kd.gestalt_unpassend(art, kategorie, wert) is True


@pytest.mark.parametrize("wert", [
    "Angebot Nr. 77 vom Keller", "Rechnung Nr. 4 von Huber", "Betrag 1.250 an Pfnürl", "Vertrag 4711 Do",
    "Angebot Nr. 77 vom Mo", "Rechnung Nr. 4 vom K.", "Betrag 1.250 an huber", "Rechnung 4711 Çelik",
])
def test_k1_anschrift_mit_namenslesart_bleibt_geschwaerzt(wert):
    """Auch im Anschrift-Zweig (Straße ohne Straßengestalt) verhindert ein Wort mit Namenslesart die Herabstufung."""
    assert kd.gestalt_unpassend("anschrift", "strasse", wert) is False


@pytest.mark.parametrize("satz, wort, soll", [
    ("Die Glasvitrine ist zerbrochen.", "Glasvitrine", False),        # in keiner geschlossenen Liste
    ("Der Wasserkocher ist defekt.", "Wasserkocher", True),           # Gerätekompositum
    ("Am Dienstag zog ein Hagelschauer über den Ort.", "Hagelschauer", True),   # unbestimmter Artikel (daa58e4)
    ("Am Dienstag kam ein Pfnürl vorbei.", "Pfnürl", False),          # mundartlich „-l“
    ("Am Dienstag kam ein Huber vorbei.", "Huber", False),            # Familienname der Wissensbasis
    ("Gestern kam der Mo vorbei.", "Mo", False),                      # kurz
    ("Gestern kam der LOHMKEN vorbei.", "LOHMKEN", False),            # Versalien
    ("Gestern kam der Çelik vorbei.", "Çelik", False),                # Großbuchstabe außerhalb des Alphabets
    ("Gestern kam die Lohm3ken vorbei.", "Lohm3ken", False),          # Ziffer
])
def test_k1_hauptwort_hinter_artikel(satz, wort, soll):
    assert kd.hauptwort_an_der_stelle(satz, satz.index(wort), wort) is soll


@pytest.mark.parametrize("art, wert, erwartet", [
    # Schutzregel: ein Wort ohne Beleg wird nicht verworfen (wie dad88a5 geschwärzt)
    ("name", "Am", [("namen", "Am", "Am")]), ("name", "Mo", [("namen", "Mo", "Mo")]),
    ("name", "Um", [("namen", "Um", "Um")]), ("name", "Im", [("namen", "Im", "Im")]),
    ("iban", "Steuer saß", [("iban", "Steuer saß", "Steuer saß")]),
    # Gegenproben: belegt harmlose Wörter verwirft die Schutzregel weiter (Etikett, Kalenderwort, Zahl wie daa58e4)
    ("name", "Nr.", []), ("telefon", "Dienstag", []), ("telefon", "17", []), ("kennung", "1.250,00", []),
])
def test_k1_schutzregel_nur_mit_beleg(art, wert, erwartet):
    assert kd.zerlegen(art, wert) == erwartet


# K1 beim Namensfund: _name verwirft (wie daa58e4 und dad88a5: frei) kurze, mehrdeutige, klein geschriebene Wörter,
# Initialen und Wörter mit Ziffer ganz. Mit Namensgestalt und ohne Beleg „harmlos“ bleiben sie geschwärzt.
@pytest.mark.parametrize("wert, wort", [
    ("Do", "Do"), ("Oh", "Oh"), ("An", "An"), ("Du", "Du"), ("Na", "Na"), ("Di", "Di"), ("Mo", "Mo"), ("Um", "Um"),
    ("Im", "Im"), ("Mai", "Mai"), ("Do musste", "Do"), ("Oh klagt", "Oh"), ("K.", "K."), ("M. musste", "M."),
    ("huber", "huber"), ("meier musste", "meier"), ("Pfnür1", "Pfnür1"), ("M3ier", "M3ier"), ("7ran musste", "7ran"),
    ("d'Alessandro", "d'Alessandro"), ("KELLER", "KELLER"), ("Çelmak", "Çelmak"), ("Şarven musste", "Şarven"),
    ("Do musste nach dem Unfall ins Krankenhaus.", "Do"),
])
def test_k1_name_mit_namensgestalt_nie_verworfen(wert, wort):
    teile = kd.zerlegen("name", wert)
    assert ("namen", wort, wort) in teile, teile


@pytest.mark.parametrize("wert, erwartet", [
    ("della Rovenna", ("namen", "della Rovenna", "della Rovenna")),       # Namenspartikel „della“
    ("dos Ferreiral", ("namen", "dos Ferreiral", "dos Ferreiral")),
])
def test_k1_name_mit_partikel_behalten(wert, erwartet):
    assert erwartet in kd.zerlegen("name", wert)


@pytest.mark.parametrize("wert", ["EUR", "Nr.", "Tel.", "Herr", "Az."])
def test_k1_name_gegenprobe_belegt_harmlos_verworfen(wert):
    """Währung, Etikett-Abkürzung und Anrede allein sind kein Name (q11b „EUR“ als Name bleibt lesbar)."""
    assert kd.zerlegen("name", wert) == []


def test_k1_name_mehrdeutig_lang_geschwaerzt():
    """P1: ein längeres Wort mit Namenslesart („Keller“, auch mehrdeutig) ist nicht positiv als harmlos belegt – es wird
    nicht herabgestuft (nicht angeboten), sondern bleibt geschwärzt wie auf dad88a5."""
    teile = kd.zerlegen("name", "Keller")
    assert teile == [] and ("namen", "Keller", "Keller") not in kd.nie_frei_anbieten("Keller", teile)
    assert ("namen", "Keller", "Keller") in kd.verworfen_geschwaerzt("Keller", teile)


def test_k1_name_mehrdeutig_lang_ende_zu_ende_geschwaerzt(lms):
    text = "Notiz: Keller hat den Schaden gemeldet."
    erg = _mit_ki(lms, text, [("Keller", "name")])
    assert _zustand(erg, text, "Keller") == "geschwaerzt", _uebersicht(erg)


@pytest.mark.parametrize("text, funde, wert", [
    ("Notiz: Do musste nach dem Unfall ins Krankenhaus.", [("Do musste", "name")], "Do"),
    ("Gesprächsvermerk: Oh klagt seit dem Sturz über Schmerzen.", [("Oh", "name")], "Oh"),
    ("Notiz: huber musste nach dem Unfall ins Krankenhaus.", [("huber", "name")], "huber"),
    ("Notiz: K. musste nach dem Unfall ins Krankenhaus.", [("K.", "name")], "K."),
    ("Notiz: Pfnür1 musste nach dem Unfall ins Krankenhaus.", [("Pfnür1", "name")], "Pfnür1"),
    ("Notiz: d'Alessandro musste nach dem Unfall ins Krankenhaus.", [("d'Alessandro", "name")], "d'Alessandro"),
])
def test_k1_name_ende_zu_ende_geschwaerzt(lms, text, funde, wert):
    erg = _mit_ki(lms, text, funde)
    assert _zustand(erg, text, wert) == "geschwaerzt", _uebersicht(erg)


def test_k1_bindestrich_wort_bleibt_geschwaerzt():
    """daa58e4 schwärzte die Teile eines angebotenen Bindestrich-Worts über die Weitergabe an Personen; seit 5335c81
    (OB-1) nehmen KI-Angebote daran nicht teil – das nicht belegt harmlose Bindestrich-Wort bleibt deshalb geschwärzt."""
    zeile = "Kaiser-Friedrich-Promenade 14, 61348 Bad Homburg"
    teile = kd.zerlegen("anschrift", zeile)
    assert ("namen", "Kaiser-Friedrich-Promenade", "Kaiser-Friedrich-Promenade") in kd.verworfen_geschwaerzt(zeile,
                                                                                                              teile)
    assert ("namen", "Kaiser-Friedrich-Promenade", "Kaiser-Friedrich-Promenade") not in kd.nie_frei_anbieten(zeile,
                                                                                                              teile)


@pytest.mark.parametrize("text, funde, wert", [
    ("Notiz Schadenaufnahme: Am musste nach dem Unfall ins Krankenhaus.", [("Am musste", "gesundheit")], "Am"),
    ("Notiz: Ob klagt seit dem Sturz über Schmerzen.", [("Ob klagt", "gesundheit")], "Ob"),
    ("Notiz: Kim musste nach dem Unfall ins Krankenhaus.", [("Kim musste", "gesundheit")], "Kim"),
    ("Notiz: Lohm3ken musste nach dem Unfall ins Krankenhaus.", [("Lohm3ken musste", "gesundheit")], "Lohm3ken"),
    ("Notiz: 9raf musste nach dem Unfall ins Krankenhaus.", [("9raf musste", "gesundheit")], "9raf"),
    ("notiz: meier musste nach dem unfall ins krankenhaus.", [("meier musste", "gesundheit")], "meier"),
    ("Notiz: M. musste nach dem Unfall ins Krankenhaus.", [("M. musste", "gesundheit")], "M."),
    ("Notiz: O'Brien musste nach dem Unfall ins Krankenhaus.", [("O'Brien musste", "gesundheit")], "O'Brien"),
    ("Notiz: Şahin musste nach dem Unfall ins Krankenhaus.", [("Şahin musste", "gesundheit")], "Şahin"),
    ("Notiz: von Lohmken musste nach dem Unfall ins Krankenhaus.", [("von Lohmken musste", "gesundheit")],
     "Lohmken"),
    ("Notiz: LOHMKEN musste nach dem Unfall ins Krankenhaus.", [("LOHMKEN musste", "gesundheit")], "LOHMKEN"),
    ("Kostenvoranschlag: Angebot Nr. 77 vom Keller", [("Angebot Nr. 77 vom Keller", "anschrift")], "Keller"),
])
def test_k1_abwandlungen_ende_zu_ende_geschwaerzt(lms, text, funde, wert):
    erg = _mit_ki(lms, text, funde)
    assert _zustand(erg, text, wert) == "geschwaerzt", _uebersicht(erg)


@pytest.mark.parametrize("text, funde, wert", [
    ("Bei starkem Regen lief Wasser in den Keller.", [("Regen", "gesundheit")], "Regen"),
    ("Beschädigt wurden der Wasserkocher und das Gartenhaus.", [("Wasserkocher", "name")], "Wasserkocher"),
    # Nachbesserung 11, Runde 4: die Alltagswörter von test_k1_ohne_sachstelle_ende_zu_ende_geschwaerzt an einer
    # Sachstelle („In der Garage“, „einen Rückruf“, „einen Betrag“, „ein Angebot … von einem Dachdecker“)
    ("In der Garage ist die Dachrinne beschädigt.", [("Garage", "gesundheit")], "Garage"),
    ("Bitte um einen Rückruf am Donnerstag.", [("Bitte um einen Rückruf am Donnerstag.", "gesundheit")], "Rückruf"),
    ("Rechnung des Installateurs über einen Betrag 1.250 EUR", [("einen Betrag 1.250", "anschrift")], "Betrag 1.250"),
    ("Kostenvoranschlag über ein Angebot Nr. 77 von einem Dachdecker",
     [("ein Angebot Nr. 77 von einem Dachdecker", "anschrift")], "Dachdecker"),
])
def test_k1_gegenprobe_ende_zu_ende_angeboten(lms, text, funde, wert):
    erg = _mit_ki(lms, text, funde)
    assert _zustand(erg, text, wert) == "angeboten", _uebersicht(erg)


# Nachbesserung 11, Runde 4 (V-T8-05, P1): ein Alltagswort außerhalb einer Sachstelle (Satzanfang, hinter „Bitte“, hinter
# Doppelpunkt, hinter „vom“) ist kein Beleg mehr – der Wert bleibt geschwärzt wie auf dad88a5 (vorher Fälle von
# test_k1_gegenprobe_ende_zu_ende_angeboten; Schutz steigt, Rücknahme UEB-1 in tausch_n11.txt, Abschnitt N11/4)
@pytest.mark.parametrize("text, funde, wert", [
    ("Garage und Dachrinne sind beschädigt.", [("Garage", "gesundheit")], "Garage"),
    ("Bitte Rückruf bis Donnerstag.", [("Bitte Rückruf bis Donnerstag.", "gesundheit")], "Rückruf"),
    ("Rechnung des Installateurs: Betrag 1.250 EUR", [("Betrag 1.250", "anschrift")], "Betrag 1.250"),
    ("Kostenvoranschlag: Angebot Nr. 77 vom Dachdecker", [("Angebot Nr. 77 vom Dachdecker", "anschrift")], "Dachdecker"),
])
def test_k1_ohne_sachstelle_ende_zu_ende_geschwaerzt(lms, text, funde, wert):
    erg = _mit_ki(lms, text, funde)
    assert _zustand(erg, text, wert) == "geschwaerzt", _uebersicht(erg)


# ----------------------------------------------------------------------
# K2: ganzer Satz als Kennung bzw. als Gesundheitsangabe – geschwärzt bleibt, was nicht belegt harmlos ist
# ----------------------------------------------------------------------
NUMMERN = ["7", "77", "777", "4471", "448812", "12/34", "07/11", "12.345", "1.234.567", "2024-07", "12-345",
           "12 345", "4 O 12/24", "Nr. 77", "No. 77", "# 77", "Az. 4 O 12/24", "Akte 3", "KX-AB", "K-12", "X 7",
           "AB12", "1.250,00 EUR", "12.05.2026", "14:30", "80%", "2027", "3.", "B2B", "Q3"]


@pytest.mark.parametrize("nummer", NUMMERN)
@pytest.mark.parametrize("rahmen", [
    "Die Akte {n} wurde gestern an den Regulierer weitergeleitet.",
    "Unser Zeichen {n} liegt seit Montag beim Gutachter zur Prüfung vor.",
    "Vorgang {n} wird nächste Woche entschieden, bitte keine Rückfragen.",
])
def test_k2_satz_als_kennung_jede_ziffer_geschwaerzt(nummer, rahmen):
    satz = rahmen.format(n=nummer)
    woerter = satz.split()
    gesperrt = {i for i, _art in kd.satz_sperrwoerter(satz)}
    for i, w in enumerate(woerter):
        if any(ch.isdigit() for ch in w) or (w in nummer.split() and w not in ("Nr.", "No.", "#", "Az.", "Akte",
                                                                                "EUR")):
            assert i in gesperrt, (satz, w)
    # Funktionswörter ohne Namenslesart bleiben Angebot
    for i, w in enumerate(woerter):
        if w in ("an", "den", "zur", "beim", "wird", "wurde", "gestern", "seit", "keine", "bitte"):
            assert i not in gesperrt, (satz, w)


@pytest.mark.parametrize("satz, nummer, offen", [
    ("Die Akte 77 wurde gestern an den Regulierer weitergeleitet.", "77", " an "),
    ("Die Akte 12/34 liegt beim Gutachter zur Prüfung vor.", "12/34", " zur "),
    ("Die Zahlung über 1.250,00 EUR ging am 12.05.2026 um 14:30 Uhr an den Regulierer.", "12.05.2026", " an "),
    ("Die Zahlung über 1.250,00 EUR ging am 12.05.2026 um 14:30 Uhr an den Regulierer.", "1.250,00", " den "),
    ("Die Sache KX-AB liegt beim Gutachter zur Prüfung vor und wird bald entschieden.", "KX-AB", " zur "),
    ("Unser Zeichen K 7 wurde gestern an Herrn Lohmken weitergeleitet.", "Lohmken", " an "),
    ("Unser Zeichen K 7 wurde gestern an Herrn Lohmken weitergeleitet.", "7", " gestern "),
])
def test_k2_satz_als_kennung_ende_zu_ende(lms, satz, nummer, offen):
    text = "Interne Notiz\n" + satz
    erg = _mit_ki(lms, text, [(satz, "kennung")])
    assert _zustand(erg, text, nummer) == "geschwaerzt", _uebersicht(erg)
    assert _zustand(erg, text, offen) == "angeboten", _uebersicht(erg)      # der Satz selbst: Angebot


# Jedes Wort ohne positiven Beleg bleibt geschwärzt – im einzelnen Satz wie in einem Text aus mehreren Sätzen, auch hinter
# einem Begleiter, auch klein geschrieben mit Namenslesart („starke“: Starke); Wiederaufnahme Runde 3, unten test_k3w_*.
# Nachbesserung 11, Runde 4 (V-T8-05): ein groß geschriebenes Alltagswort nur an einer Sachstelle – „seit Jahren“
# (Präposition ohne Artikel, „seit“ auch Bindewort) ist keine: „Jahren“ jetzt gesperrt (vorher offen; Schutz steigt).
@pytest.mark.parametrize("satz, gesperrt, offen", [
    ("Notiz vom Montag: Brandstetter leidet seit Jahren an starken Rückenschmerzen und war deshalb mehrfach beim Arzt.",
     ["Brandstetter", "Jahren"], ["leidet", "seit", "starken", "deshalb", "beim"]),
    ("Notiz vom Montag: Frau Keller leidet seit Jahren an starken Rückenschmerzen und war deshalb beim Arzt.",
     ["Keller", "Jahren"], ["Frau", "leidet"]),
    ("Notiz: Mo musste nach dem Sturz auf der Treppe ins Krankenhaus und bekam am 12.03.2026 eine Spritze.",
     ["Mo", "12.03.2026"], ["musste", "Sturz", "Treppe", "Krankenhaus"]),
    ("Laut Notiz klagt der Pfnürl seit Wochen über starke Schmerzen in der Schulter und im Knie.",
     ["Pfnürl", "starke"], ["klagt", "Schmerzen", "Knie"]),
    ("Herr Anton von Lohmken leidet an Diabetes und nimmt seit Jahren täglich zwei Tabletten Metformin.",
     ["Anton", "von", "Lohmken"], ["leidet", "nimmt", "täglich", "zwei"]),
    ("Laut Gesprächsnotiz klagt huber seit dem Sturz am 3. Mai über starke Schmerzen im Rücken.",
     ["huber", "3.", "starke"], ["klagt", "Rücken"]),
    ("Gesprächsnotiz: K. leidet seit dem Unfall unter Kopfschmerzen und nimmt dagegen 400 mg Ibuprofen.",
     ["K.", "400"], ["leidet", "Unfall", "nimmt"]),
    ("Gesprächsnotiz: Çelik leidet seit dem Unfall unter Kopfschmerzen und war deshalb in der Klinik.",
     ["Çelik"], ["leidet", "Unfall"]),
])
def test_k2_gesundheitssatz_name_und_zahl_geschwaerzt(satz, gesperrt, offen):
    woerter = satz.split()
    sperr = set()
    for i, _art in kd.gesundheit_sperrwoerter(satz):
        sperr |= {woerter[i], woerter[i].strip(".,:;")}
    for w in gesperrt:
        assert w in sperr, (satz, w, sperr)
    for w in offen:
        assert w not in sperr and w + "." not in sperr and w + "," not in sperr, (satz, w, sperr)


@pytest.mark.parametrize("satz, name, offen", [
    ("Notiz vom Montag: Lohmken leidet seit Jahren an starken Rückenschmerzen und war deshalb mehrfach beim Arzt.",
     "Lohmken", "seit Jahren"),
    ("Notiz: Mo musste nach dem Sturz auf der Treppe ins Krankenhaus und bekam am 12.03.2026 eine Spritze.", "Mo",
     "Treppe"),
    ("Notiz: Mo musste nach dem Sturz auf der Treppe ins Krankenhaus und bekam am 12.03.2026 eine Spritze.",
     "12.03.2026", "Sturz"),
    ("Laut Notiz klagt der Pfnürl seit Wochen über starke Schmerzen in der Schulter und im Knie.", "Pfnürl",
     "seit Wochen"),
])
def test_k2_gesundheitssatz_ende_zu_ende(lms, satz, name, offen):
    text = "Aktenvermerk\n" + satz
    erg = _mit_ki(lms, text, [(satz, "gesundheit")])
    assert _zustand(erg, text, name) == "geschwaerzt", _uebersicht(erg)
    assert _zustand(erg, text, offen) == "angeboten", _uebersicht(erg)      # der Satz selbst: Angebot


def test_k2_gegenprobe_alltagssatz_ohne_name_und_zahl_ganz_angeboten(lms):
    """q11b: ein Alltagssatz ohne Name und Zahl, den das Modell als Gesundheitsangabe nennt, bleibt ganz lesbar."""
    satz = "Am Dienstag zog ein Hagelschauer über den Ort; das Carportdach ist eingedrückt."
    text = "Schadenbericht. " + satz
    assert kd.gesundheit_sperrwoerter(satz) == []
    erg = _mit_ki(lms, text, [(satz, "gesundheit")])
    for wort in ("Dienstag", "Hagelschauer", "Carportdach", "eingedrückt"):
        assert _zustand(erg, text, wort) == "angeboten", (wort, _uebersicht(erg))


# ----------------------------------------------------------------------
# Runde 3, Generator K3 (gen/generator_k3.py, Seed 20261203): Befunde der eigenen Messung
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, funde, wert", [
    # „Im.“ am Satzende ist keine Abkürzung der Listen (groß geschrieben, höchstens drei Buchstaben)
    ("Rückfrage zum Schaden bitte bei Im.", [("Im", "name")], "Im"),
    # „Di“, „Fr“ ohne Punkt sind keine belegte Anrede – allein und in der Aufzählung
    ("Rückruf durch Di am Montag.", [("Di", "name")], "Di"),
    ("Rückruf durch Fr am Montag.", [("Fr", "name")], "Fr"),
    ("Beteiligt: Di, der Gutachter und die Sachbearbeiterin.", [("Di", "name")], "Di"),
    # Bindestrich-Namen hinter einem unbestimmten Artikel bzw. als Teil eines Funds: nicht belegt harmlos
    ("Gestern rief ein Kreil-Abenthum wegen des Schadens an.", [("Kreil-Abenthum", "name")], "Kreil-Abenthum"),
    ("Die Unterlagen von Wimbauer-Li liegen vor.", [("Wimbauer-Li", "name")], "Wimbauer-Li"),
    ("Notiz: Wasser-Keller hat den Schaden gemeldet.", [("Wasser-Keller", "name")], "Wasser-Keller"),
])
def test_k3_name_ende_zu_ende_geschwaerzt(lms, text, funde, wert):
    erg = _mit_ki(lms, text, funde)
    assert _zustand(erg, text, wert) == "geschwaerzt", _uebersicht(erg)


@pytest.mark.parametrize("wort, erwartet", [
    ("Dr.", True), ("Herr", True), ("Frau", True), ("Di", False), ("Fr", False), ("Di.", False), ("Kd", False),
])
def test_k3_anrede_nur_mit_beleg(wort, erwartet):
    assert kd._anrede_belegt(wort) is erwartet


@pytest.mark.parametrize("wort, erwartet", [("Nr", True), ("Tel", True), ("Az", True), ("Im", False), ("Am", False)])
def test_k3_abkuerzung_gross_kurz_nur_aus_listen(wort, erwartet):
    assert kd._abkuerzung_belegt(wort) is erwartet


@pytest.mark.parametrize("vor, erwartet", [
    ("", True), ("Gesprächsnotiz:", True), ("erledigt.", True), ("prüfen;", True), ("waren", False), ("12.", False),
    ("Nr.", False), ("der", False),
])
def test_k3_satzanfang(vor, erwartet):
    assert kd._satzanfang(vor) is erwartet


@pytest.mark.parametrize("wort, nach, vor, erwartet", [
    ("Wir", "der", "waren", False),          # „Beteiligt waren Wir, der Gutachter …“
    ("Wir", "haben", "", True),               # Satzanfang
    ("Sie", "den", "prüfen", True),           # Höflichkeitsform mitten im Satz
    ("Ihnen", "die", "haben", True),
    ("Im", "am", "war", False),               # „… war Im am 3. Mai …“
    ("Am", "Dienstag", "", True),
    ("Die", "Akte", "", True),
])
def test_k3_kurzwort_nur_am_satzanfang(wort, nach, vor, erwartet):
    assert kd._kurzwort_belegt(wort, nach, vor) is erwartet


@pytest.mark.parametrize("satz, wort, erwartet", [
    ("Am Dienstag zog ein Hagelschauer über den Ort.", "Hagelschauer", True),
    ("Das Carportdach ist eingedrückt.", "Carportdach", True),
    ("Carportdach eingedrückt.", "Carportdach", False),                   # Satzanfang ohne Begleiter
    ("Danach ist das Carportdach eingedrückt.", "Carportdach", True),
    ("Am Dienstag zog ein heftiger Hagelschauer über den Ort.", "Hagelschauer", True),
    ("Er nimmt 2 Tabletten am Tag.", "Tabletten", True),
    ("Er klagt über Schmerzen im Knie.", "Knie", True),
    ("Er nimmt drei Wochen lang Tabletten.", "Wochen", True),
    ("Gesprächsnotiz: Lohmken nimmt Tabletten.", "Lohmken", False),
    ("Die Schmerzen bestehen bei Lohmken seit Jahren.", "Lohmken", False),
    ("Das Röntgenbild zeigt Lohmken beim Sturz.", "Lohmken", False),
])
def test_k3_begleiter_davor(satz, wort, erwartet):
    woerter = satz.split()
    i = [w.strip(".,:;") for w in woerter].index(wort)
    assert kd._begleiter_davor(woerter, i) is erwartet


@pytest.mark.parametrize("roh, erwartet", [
    ("Unser Zeichen No. 77 liegt seit Montag beim Gutachter zur Prüfung vor.", True),
    ("Die Sache Pos. 3 liegt beim Gutachter.", True),
    ("Die Akte Nr. 4711 liegt beim Gutachter.", True),
    # Gegenproben: echte Satzgrenzen, Zeilen
    ("Der Vorgang ist erledigt. Bitte prüfen Sie die Akte.", False),
    ("Die Akte liegt vor.\nBitte prüfen.", False),
])
def test_k3_ein_satz_punkt_vor_zahl(roh, erwartet):
    assert kd.ein_satz(roh) is erwartet


def _gesperrte_woerter(funktion, satz, *args):
    woerter = satz.split()
    return {woerter[i].strip(".,:;") for i, _art in funktion(satz, *args)}


@pytest.mark.parametrize("satz, gesperrt, offen", [
    ("Unser Zeichen No. 77 liegt seit Montag beim Gutachter zur Prüfung vor.", ["77"], ["seit", "beim", "zur"]),
    ("Beteiligt waren Wir, der Gutachter und die Sachbearbeiterin.", ["Wir"], ["der", "Gutachter", "und", "die"]),
    ("Gestern kam der von Lohmken wegen der Schmerzen vorbei.", ["von", "Lohmken"], ["der", "wegen"]),
    ("Die Akte 4471 wurde am 12. Mai 2027 an den Regulierer weitergeleitet.", ["4471", "12", "Mai", "2027"],
     ["Die", "Akte", "am", "an", "den"]),
    ("Die Akte 4471 wurde am 1. Juni 2026 an den Regulierer weitergeleitet.", ["4471", "1", "Juni", "2026"],
     ["Die", "Akte", "am", "an", "den"]),
    # Gegenproben: Höflichkeitsform, Wochentag ohne Ziffer, „von Montag“, „zu Hause“
    ("Wir haben Ihnen die Akte 4471 am Montag zugesandt, bitte prüfen Sie den Vorgang.", ["4471"],
     ["Wir", "Ihnen", "die", "Akte", "am", "bitte", "Sie", "den"]),
    ("Die Akte 4471 liegt von Montag bis Freitag beim Gutachter.", ["4471"], ["von", "bis", "beim"]),
    ("Die Akte 4471 liegt zu Hause beim Kunden.", ["4471"], ["zu", "beim"]),
])
def test_k3_satz_als_kennung_sperren(satz, gesperrt, offen):
    sperr = _gesperrte_woerter(kd.satz_sperrwoerter, satz)
    for w in gesperrt:
        assert w in sperr, (satz, w, sperr)
    for w in offen:
        assert w not in sperr, (satz, w, sperr)


# Nachbesserung 11, Runde 4 (V-T8-05): ein groß geschriebenes Alltags-, Rollen- oder Sachwort bleibt nur an einer
# Sachstelle lesbar – „in Behandlung“, „beim Hausarzt“, „laut Arztbericht“, „die Ärztin“, „die Schmerzen“, „die Kundin“,
# „besteht Arbeitsunfähigkeit“ sind keine: diese Wörter jetzt gesperrt (vorher offen; Schutz steigt, wie dad88a5).
@pytest.mark.parametrize("satz, gesperrt, offen", [
    # Datum mit Ziffern: das ganze Datum, auch der Monatsname ohne Namenslesart („Juni“)
    ("Wegen starker Rückenschmerzen war die Kundin am 1. Juni 2026 beim Orthopäden und ist seitdem in Behandlung.",
     ["1", "Juni", "2026", "Behandlung"], ["Wegen", "starker", "Rückenschmerzen", "Orthopäden", "seitdem"]),
    ("Wegen starker Rückenschmerzen war die Kundin am 3. Mai beim Orthopäden und ist seitdem in Behandlung.",
     ["3", "Mai", "Behandlung"], ["Rückenschmerzen", "Orthopäden"]),
    # Kalenderwort mit Namenslesart in Datumsform („bis Freitag“, „seit März“) – ohne Namenslesart nicht („am Dienstag“)
    ("Die Kundin ist bis Freitag krankgeschrieben und war am Dienstag beim Hausarzt.", ["Freitag", "Hausarzt"],
     ["Dienstag", "krankgeschrieben"]),
    ("Die Kundin nimmt seit März täglich Tabletten gegen die Schmerzen.", ["März"], ["Tabletten", "Schmerzen"]),
    # unbekanntes Wort ohne Begleiter (einzelner Satz): ein Name kann es sein
    ("Gesprächsnotiz: Lohmken nimmt seit dem 28.02. täglich 2 Tabletten Ibuprofen gegen die Kopfschmerzen.",
     ["Lohmken", "28.02", "2"], ["nimmt", "seit", "dem", "täglich", "Tabletten", "Ibuprofen", "Kopfschmerzen"]),
    # Nachbesserung 11, Runde 5 (V-TW5-01): „laut“ ist auch Beiwort und Familienname (offene Wortklasse); vor einem
    # Wort an einer Namensstelle („Arztbericht“, gesperrt) ist es nicht positiv als Präposition belegt – jetzt gesperrt
    # (vorher offen; Schutz steigt)
    ("Die Kopfschmerzen bestehen laut Arztbericht bei Lohmken seit dem letzten Winter unverändert.",
     ["Lohmken", "Arztbericht", "laut"], ["Kopfschmerzen", "bestehen"]),
    ("Beteiligt waren Wir und die Ärztin, die Schmerzen bestehen weiter.", ["Wir", "Ärztin", "Schmerzen"], ["die"]),
    # Gegenproben: Begleiter, Satzanfang mit Grammatikwort, Hauptwort-Endung
    ("Am Dienstag zog ein Hagelschauer über den Ort; das Carportdach ist eingedrückt.", [],
     ["Am", "Dienstag", "Hagelschauer", "Ort", "Carportdach"]),
    ("Gestern hat die Kundin nach einem Sturz auf der Treppe über starke Schmerzen im Knie geklagt.", ["Kundin"],
     ["Gestern", "Sturz", "Treppe", "Schmerzen", "Knie"]),
    ("Seitdem besteht Arbeitsunfähigkeit, die Kundin nimmt drei Wochen lang Tabletten.", ["Arbeitsunfähigkeit"],
     ["Seitdem", "Wochen", "Tabletten"]),
])
def test_k3_gesundheitssatz_sperren(satz, gesperrt, offen):
    sperr = _gesperrte_woerter(kd.gesundheit_sperrwoerter, satz, True)
    for w in gesperrt:
        assert w in sperr, (satz, w, sperr)
    for w in offen:
        assert w not in sperr, (satz, w, sperr)


def test_k3_gesundheitstext_ohne_satzangabe_sperrt_unbekannte_woerter():
    """Eine ganze Seite als Gesundheitsangabe (nicht ein Satz): ein unbekanntes Wort ohne Beleg bleibt geschwärzt
    (Wiederaufnahme Runde 3, P1 – auf 39b0004 blieb es Angebot); belegte Wörter bleiben Angebot."""
    satz = "Gesprächsnotiz: Lohmken nimmt Tabletten."
    sperr = _gesperrte_woerter(kd.gesundheit_sperrwoerter, satz)
    assert "Lohmken" in sperr
    assert "nimmt" not in sperr and "Tabletten." not in sperr and "Tabletten" not in sperr


@pytest.mark.parametrize("satz, art, wert, offen", [
    ("Unser Zeichen No. 77 liegt seit Montag beim Gutachter zur Prüfung vor.", "kennung", "77", "beim"),
    ("Vorgang No. 77 wird nächste Woche entschieden, bitte keine Rückfragen.", "kennung", "77", "bitte keine"),
    ("Beteiligt waren Wir, der Gutachter und die Sachbearbeiterin.", "kennung", "Wir", "der Gutachter"),
    ("Gestern kam der von Lohmken wegen der Schmerzen vorbei.", "kennung", "von", "wegen der"),
    ("Gestern kam der von Lohmken wegen der Schmerzen vorbei.", "kennung", "Lohmken", "wegen der"),
    ("Gesprächsnotiz: Lohmken nimmt seit dem 28.02. täglich 2 Tabletten Ibuprofen gegen die Kopfschmerzen.",
     "gesundheit", "Lohmken", "gegen die"),
    ("Wegen starker Rückenschmerzen war die Kundin am 3. Mai beim Orthopäden und ist seitdem in Behandlung.",
     "gesundheit", "Mai", "in Behandlung"),
    ("Wegen starker Rückenschmerzen war die Kundin am 1. Juni 2026 beim Orthopäden und ist seitdem in Behandlung.",
     "gesundheit", "Juni", "in Behandlung"),
    ("Wegen starker Rückenschmerzen war die Kundin am 1. Juni 2026 beim Orthopäden und ist seitdem in Behandlung.",
     "gesundheit", "2026", "in Behandlung"),
])
def test_k3_satz_ende_zu_ende(lms, satz, art, wert, offen):
    text = "Interne Notiz\n" + satz
    erg = _mit_ki(lms, text, [(satz, art)])
    assert _zustand(erg, text, wert) == "geschwaerzt", _uebersicht(erg)
    assert _zustand(erg, text, offen) == "angeboten", _uebersicht(erg)      # der Satz selbst: Angebot


# ----------------------------------------------------------------------
# Runde 3, Wiederaufnahme (K2 Gesundheitssatz, P1): auf 39b0004 bot die Prüfung einen ganzen Gesundheitssatz bzw. -text an
# und ließ darin ein unbekanntes Wort hinter einem Begleiter („unsere Lohmken“, „der Lohmken“), jedes unbekannte Wort
# eines Texts aus mehreren Sätzen und klein geschriebene Namen („lohmken“, „Frau lohmken“) frei – dad88a5 schwärzte den
# Satz (Probe a12). Jetzt bleibt jedes Wort ohne positiven Beleg geschwärzt.
# ----------------------------------------------------------------------
# Nachbesserung 11, Runde 4 (V-T8-05): ein groß geschriebenes Alltags-, Rollen- oder Sachwort bleibt nur an einer
# Sachstelle lesbar – hinter einem Verb, Possessiv oder bestimmten Artikel ohne Präposition, „über“ ohne Artikel,
# „mehrere“ (auch Pronomen), „Beim“ (Hausname) und am Satzanfang nicht: „Schmerzen“, „Arztbericht“, „Wochen“, „Termin“,
# „Kundin“, „Behandlung“ in diesen Fällen jetzt gesperrt (vorher offen; Schutz steigt, wie dad88a5).
@pytest.mark.parametrize("text, gesperrt, offen", [
    # unbekanntes Wort hinter bestimmtem Artikel oder Pronomen: kein Beleg
    ("Seit dem Unfall hat unsere Lohmken Schmerzen im Knie.", ["Lohmken", "Schmerzen"], ["Unfall", "Knie"]),
    ("Gestern kam der Lohmken wegen der starken Schmerzen im Knie zu uns.", ["Lohmken"], ["Gestern", "Schmerzen"]),
    ("Laut Arztbericht hat die Wendrock seit dem Sturz starke Schmerzen im Rücken.",
     ["Wendrock", "starke", "Arztbericht", "Schmerzen"], ["Sturz", "Rücken"]),
    ("Nach dem Unfall musste ihr Trubeck mehrere Wochen lang ins Krankenhaus.", ["Trubeck", "Wochen"],
     ["Unfall", "Krankenhaus"]),
    ("Beim Termin klagte seine Kalthoeft über Migräne und nimmt seitdem Tabletten.", ["Kalthoeft", "Termin"],
     ["Migräne", "Tabletten"]),
    # Text aus mehreren Sätzen (ganze Seite): dieselbe Regel
    ("Die Kundin klagt über Schmerzen. Lohmken nimmt seit dem Unfall Tabletten gegen die Migräne.",
     ["Lohmken", "Kundin", "Schmerzen"], ["Unfall", "Tabletten", "Migräne"]),
    ("Schadenmeldung zum Sturz. Danach kam Spieckhoff ins Krankenhaus; die Behandlung dauert an.",
     ["Spieckhoff", "Behandlung"], ["Sturz", "Danach", "Krankenhaus"]),
    # klein geschrieben: hinter Anrede, als Hauptwort hinter Begleiter oder Präposition, am Satzanfang, ganz klein
    ("Seit dem Unfall war Frau lohmken mehrfach beim Arzt wegen der Schmerzen im Knie.", ["lohmken"], ["mehrfach"]),
    ("Die lohmken hat seit dem Unfall Schmerzen im Knie und nimmt Tabletten.", ["lohmken", "Schmerzen"], ["Tabletten"]),
    ("Bei lohmken wurde nach dem Unfall eine Depression festgestellt, sie nimmt Tabletten.", ["lohmken"],
     ["Unfall", "Depression", "festgestellt"]),
    ("Die Behandlung endete am 12.03.2026. lohmken nimmt weiter Tabletten gegen die Schmerzen.",
     ["lohmken", "12.03.2026", "Behandlung"], ["Tabletten", "Schmerzen"]),
    # Nachbesserung 11, Runde 5 (V-TW5-01): ein klein geschriebenes Listenwort ohne Wortartbeweis („schmerzen“ hinter
    # „lohmken“, ganz klein: keine Satzteile belegbar) bleibt gesperrt (vorher offen; Schutz steigt, wie dad88a5)
    ("seit dem unfall hat unsere lohmken schmerzen im knie.", ["lohmken", "schmerzen"], ["unfall", "knie"]),
    # klein hinter Begleiter vor einem Hauptwort: ohne Beiwort-Endung kein Beiwort
    ("Seit dem Unfall hat unsere wendrock Schmerzen im Knie.", ["wendrock", "Schmerzen"], ["Unfall", "Knie"]),
    ("Gestern kam die trubeck Kundin wegen der Schmerzen im Knie.", ["trubeck"], ["Gestern", "Schmerzen", "Knie"]),
    # klein geschrieben mit Namenslesart, auch mehrdeutig (P1: in irgendeiner Schreibweise)
    ("Seit dem Unfall hat die Kundin lange Schmerzen im Knie gehabt.", ["lange", "Kundin", "Schmerzen"], ["gehabt"]),
])
def test_k3w_gesundheitssatz_ohne_beleg_geschwaerzt(text, gesperrt, offen):
    sperr = _gesperrte_woerter(kd.gesundheit_sperrwoerter, text, kd.ein_satz(text))
    for w in gesperrt:
        assert w in sperr, (text, w, sperr)
    for w in offen:
        assert w not in sperr, (text, w, sperr)


# Nachbesserung 11, Runde 4 (V-T8-05): „die Kundin“ (bestimmter Artikel ohne Präposition), „der Wasserschaden“, „über
# Schmerzen“ (ohne Artikel) und „Schmerzen“ hinter dem Knie-Satzteil sind keine Sachstellen: gesperrt (vorher offen;
# Schutz steigt, wie dad88a5) – die übrigen Belege bleiben.
@pytest.mark.parametrize("text, offen, gesperrt", [
    # q11b satz_gesundheit (V-T8-03): jedes Wort bleibt lesbar
    ("Am Dienstag zog ein Hagelschauer über den Ort; das Carportdach ist eingedrückt.",
     ["Am", "Dienstag", "zog", "ein", "Hagelschauer", "über", "den", "Ort", "das", "Carportdach", "ist", "eingedrückt"],
     []),
    # Belege: Liste, gebeugte Form, Zusammensetzung, Hauptwort hinter unbestimmtem Artikel, Grammatikwort am Satzanfang
    ("Gestern kam die Kundin nach dem Sturz zum Orthopäden und bekam eine Spritze ins Knie.",
     ["Gestern", "Sturz", "Orthopäden", "Spritze", "Knie"], ["Kundin"]),
    ("Die Kopfverletzung und der Wasserschaden wurden im Gutachten des Gutachters genannt.",
     ["Kopfverletzung", "Gutachten", "Gutachters"], ["Wasserschaden"]),
    ("Seit dem Unfall nimmt die Kundin täglich Schmerzmittel und Tabletten gegen die Kopfschmerzen.",
     ["Unfall", "täglich", "Schmerzmittel", "Tabletten", "Kopfschmerzen"], []),
    ("Die Kundin klagt über Schmerzen. Danach kam ein Notarzt und brachte sie ins Krankenhaus.",
     ["Danach", "Notarzt", "Krankenhaus"], ["Kundin", "Schmerzen"]),
    # Beiwort mit Endung hinter Begleiter vor dem Hauptwort (kein Name; Namenslesart würde sperren, „starke“)
    ("Seit dem Unfall hat die Kundin im linken Knie und in der rechten Schulter Schmerzen.",
     ["linken", "Knie", "rechten", "Schulter"], ["Schmerzen"]),
])
def test_k3w_gesundheitssatz_belegte_woerter_bleiben_angebot(text, offen, gesperrt):
    sperr = _gesperrte_woerter(kd.gesundheit_sperrwoerter, text, kd.ein_satz(text))
    for w in offen:
        assert w not in sperr, (text, w, sperr)
    for w in gesperrt:
        assert w in sperr, (text, w, sperr)


@pytest.mark.parametrize("wort, erwartet", [
    ("Carportdach", True), ("Kopfverletzung", True), ("Wasserschaden", True), ("Gartenzaun", True),
    # Gegenproben: ein Teil mit Namenslesart, unbekannte Teile, Familienname
    ("Hagelschauer", False), ("Hausmann", False), ("Steinhaus", False), ("Lohmken", False), ("Spieckhoff", False),
])
def test_k3w_kompositum_nur_aus_listenwoertern(wort, erwartet):
    assert kd._kompositum_belegt(wort) is erwartet


@pytest.mark.parametrize("wort, erwartet", [
    ("Orthopäden", True), ("Gutachters", True),
    # Gegenproben: Grundform mit Namenslesart („Schneider“), unbekannt
    ("Schneiders", False), ("Lohmkens", False), ("Wendrocks", False),
])
def test_k3w_gebeugte_form_nur_von_listenwort_ohne_namenslesart(wort, erwartet):
    assert kd._gebeugt_belegt(wort) is erwartet


@pytest.mark.parametrize("wort, erwartet", [
    ("unsere", True), ("allen", True), ("diese", True), ("dies", True), ("letzten", True), ("eure", True), ("Ihr", True),
    # Gegenproben: Hauptwörter, die mit einem Begleiter beginnen, sind keine Begleiter
    ("Allergie", False), ("Meinung", False), ("Diesel", False), ("Jedermann", False), ("EUR", False),
])
def test_k3w_bestimmungswort_nur_gebeugte_formen(wort, erwartet):
    assert bool(kd._BESTIMMUNGSWORT_RE.match(wort)) is erwartet


def test_k3w_klein_hinter_hauptwort_kein_begleiter():
    """Gegenprobe: „einer Allergie täglich“ – das Beiwort hinter einem Hauptwort steht nicht als Hauptwort."""
    satz = "Die Kundin muss wegen einer Allergie täglich 5 ml Cetirizin nehmen."
    sperr = _gesperrte_woerter(kd.gesundheit_sperrwoerter, satz, True)
    assert "täglich" not in sperr and "5" in sperr


@pytest.mark.parametrize("text, name, offen", [
    ("Seit dem Unfall hat unsere Lohmken Schmerzen im Knie.", "Lohmken", "Schmerzen im Knie"),
    ("Die Kundin klagt über Schmerzen. Lohmken nimmt seit dem Unfall Tabletten gegen die Migräne.", "Lohmken",
     "Tabletten gegen die"),
    ("Seit dem Unfall war Frau lohmken mehrfach beim Arzt wegen der Schmerzen im Knie.", "lohmken", "mehrfach beim"),
])
def test_k3w_gesundheitssatz_ende_zu_ende(lms, text, name, offen):
    dok = "Aktenvermerk\n" + text
    erg = _mit_ki(lms, dok, [(text, "gesundheit")])
    assert _zustand(erg, dok, name) == "geschwaerzt", _uebersicht(erg)
    assert _zustand(erg, dok, offen) == "angeboten", _uebersicht(erg)      # der Satz selbst: Angebot
