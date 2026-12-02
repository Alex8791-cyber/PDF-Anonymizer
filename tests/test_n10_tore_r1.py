"""Nachbesserung 10, Runde 1: Torverletzungen auf a1891b8 (Torbericht der Torkette N10).

V-T7-01  Mehrzahl und Beugung von Gesundheitsbegriffen („Massagen“, „Implantate“) – vorher lesbar, 4925503 meldete.
V-T7-02  Sicherheitsnetz der Selbstkontrolle: was die Analyse-OCR auf einer geänderten Scan-Seite außerhalb der
         Schwärzungen las, die Kontroll-OCR der Ausgabe aber nicht („14467“ im eigenen PLZ-Feld), wird mitgeprüft.
V-T8-01  „Abbrechen“ wirkt auch nach einem schnellen KI-Ausfall, während das Sprachmodell lädt und zwischen den Regeln.
V-T8-02  Nach einer Zeitüberschreitung der KI fragt derselbe Lauf nicht mehr an (keine weitere volle Wartezeit).
V-T8-03  Unpassende KI-Funde (ganzer Satz oder ganze Seite als Gesundheitsangabe/Kennung samt ihren Teilen, ein
         Hauptwort hinter „ein“/„im“ als Name) werden nur angeboten, nicht geschwärzt; „Maximal“ schwärzt.
V-T5-01  Lange Zeilen: Briefkopf- und Antwortprüfung der Gesundheitsangaben je Zeile einmal (linear statt quadratisch).
V-T1-01  Satz G: A Rolle im Vorgang (Fahrer, Versicherungsnehmer …) vor einem Wort, das ein Name sein kann;
         B Tätigkeit einer Person hinter „arbeitet als“ mit einer Sache als Satzgegenstand; C Geräte-Kompositum als
         Täter eines Personenverbs oder eines Schadenverbs mit Geräteschaden – jeweils gemeldet, nie geschwärzt.
Alle Probewerte frei erfunden.
"""
import random
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import fitz
import pytest

from anonymisierer import analyse, auftrag as A, detektoren, ki, seitenmodell
from anonymisierer.analyse import analysiere_text
from anonymisierer.detektoren import Kontext
from anonymisierer.detektoren import wissen_kontext as wk
from anonymisierer.restrisiko import _nur_in_analyse, pruefe_text, restrisiko_pruefen

AKT = A.standard_kategorien()


def wissen_diagnose(wort: str) -> bool:
    from anonymisierer import wissen
    return wissen.ist_diagnose(wort) is not None


def _ausgabe(text: str, profil: str = "hoch") -> tuple[str, list]:
    """Text mit Platzhaltern an den angehakten Stellen (wie die Ausgabe) und die Funde."""
    funde = analysiere_text(text, AKT, [], [], profil=profil)
    stellen = sorted((s["start"], s["ende"], f["kategorie"]) for f in funde for s in f["stellen"]
                     if s.get("an", True) and "start" in s)
    teile, pos = [], 0
    for s, e, k in stellen:
        if s < pos:
            pos = max(pos, e)
            continue
        teile += [text[pos:s], f"[{k.upper()}]"]
        pos = e
    teile.append(text[pos:])
    return "".join(teile), funde


# ----------------------------------------------------------------------
# V-T7-01: Mehrzahl und Beugung von Gesundheitsbegriffen
# ----------------------------------------------------------------------
@pytest.mark.parametrize("wort", ["Massagen", "Implantate", "Physiotherapien", "Tumoren", "Inlays", "Abszesse",
                                  "Implantats", "Zahnimplantate", "Prothesen", "Thrombosen", "Lymphdrainagen",
                                  "Hörgeräte", "Zahnspangen", "Narben"])
def test_v_t7_01_mehrzahl_ist_gesundheitsbegriff(wort):
    """Eintrag der Wissensbasis (einige Mehrzahlformen stehen selbst dort) oder gebeugte Form eines Eintrags."""
    assert wk._ist_gesundheitswort(wort)
    assert wissen_diagnose(wort) or wk._ableitung(wort) == "diagnose"


@pytest.mark.parametrize("wort", ["Garagen", "Etagen", "Plantagen", "Rechnungen", "Leistungen", "Tarife", "Monate",
                                  "Kantinen", "Passagen", "Massageliegen", "Implantieren", "Vertragsnummern",
                                  "Tarifstufen", "Wohngebäude", "Schäden", "Garten", "Wassers", "Morgens"])
def test_v_t7_01_gegenproben_keine_gesundheitsbegriffe(wort):
    assert wk._ableitung(wort) is None and not wk._ist_gesundheitswort(wort)


TARIF_MIT_ORGANEN = ("Leistungsübersicht Krankheitskostentarif ComfortMed 600\n"
                     "Psychotherapie\t\t100 %\t\t50 Sitzungen je Jahr\n"
                     "Physiotherapie, Massagen\t\t80 %\t\tnach Verordnung\n"
                     "Zahnersatz, Implantate\t\t75 %\n"
                     "Isartal Lebensversicherung AG · Sitz: Freising · Amtsgericht München HRB 204411\n"
                     "Vorstand: Dr. Cornelius Waldhäusl (Vorsitzender), Henrike Stadlmayr, Ottmar Brandlhuber")


def test_v_t7_01_massagen_wie_physiotherapie_derselben_zeile():
    """Probe repro_nr2_nr6 (T7): „Massagen“ war lesbar (4925503 meldete es) – jetzt wie „Physiotherapie“ derselben
    Zeile behandelt; „Implantate“ ebenso. Abnahme 10 (A10-UE-02, GU-06 Text 7): Die einzigen Personen sind die Organe
    der Pflichtangaben – für Nr. 2 kein Personenbezug, auch ohne eigenen Fußblock. Die Leistungsbegriffe werden daher
    angeboten (Prüfgrund Art. 9), nicht mehr geschwärzt (Tausch schwärzen -> anbieten, bis 0.9.1 geschwärzt); die
    Organnamen bleiben geschwärzt. Nennt der Text eine versicherte Person, bleibt alles geschwärzt (Gegenprobe)."""
    aus, funde = _ausgabe(TARIF_MIT_ORGANEN)
    zustand = {f["text"]: [st.get("an", True) for st in f["stellen"]] for f in funde if f["kategorie"] == "diagnose"}
    assert zustand.get("Massagen") == zustand.get("Physiotherapie") == [False], zustand
    assert zustand.get("Implantate") == zustand.get("Zahnersatz") == [False], zustand
    for name in ("Waldhäusl", "Stadlmayr", "Brandlhuber"):
        assert name not in aus, aus
    art9 = A.auftrag_bauen({"funde": funde}, [A.standard_zustand(f, True) for f in funde], True)["art9_abgewaehlt"]
    assert "diagnose" in art9
    for text, profil in ((TARIF_MIT_ORGANEN, "maximal"),
                         ("Versicherte Person: Rosalinde Huberbauer\n" + TARIF_MIT_ORGANEN, "hoch"),
                         (TARIF_MIT_ORGANEN.replace("Leistungsübersicht", "Rosalinde Huberbauer\t\tLeistungsübersicht"),
                          "hoch")):
        aus, _ = _ausgabe(text, profil)
        for wort in ("Physiotherapie", "Massagen", "Implantate"):
            assert wort not in aus, aus


def test_v_t7_01_reiner_tarif_bietet_die_mehrzahl_an():
    """Ohne Person nur angeboten (Nr. 2, allgemeiner Fachbegriff) – wie die Einzahl; die Ausgabe trägt dann den
    Prüfgrund Art. 9 (auftrag.auftrag_bauen)."""
    text = "Leistungsübersicht Tarif KomfortPlus\nPhysiotherapie, Massagen 80 %\nZahnersatz, Implantate 75 %"
    funde = analysiere_text(text, AKT, [], [], profil="hoch")
    zustand = {f["text"]: [st.get("an", True) for st in f["stellen"]] for f in funde}
    assert zustand.get("Massagen") == [False] and zustand.get("Implantate") == [False], zustand
    ergebnis = {"funde": funde}
    art9 = A.auftrag_bauen(ergebnis, [A.standard_zustand(f, True) for f in funde], True)["art9_abgewaehlt"]
    assert "diagnose" in art9


@pytest.mark.parametrize("satz", ["Frau Weber erhält wegen ihrer Rückenschmerzen seit Mai Massagen.",
                                  "Bei Herrn Lindner wurden im März zwei Implantate gesetzt.",
                                  "Ihre Zahnimplantate werden zu 75 % erstattet, Herr Brunnhuber."])
def test_v_t7_01_mehrzahl_mit_person_geschwaerzt(satz):
    aus, _ = _ausgabe(satz)
    for wort in ("Massagen", "Implantate", "Zahnimplantate"):
        assert wort not in aus, aus


def test_v_t7_01_maximal_schwaerzt_auch_den_tarif():
    aus, _ = _ausgabe("Leistungsübersicht Tarif KomfortPlus\nPhysiotherapie, Massagen 80 %", profil="maximal")
    assert "Massagen" not in aus


# ----------------------------------------------------------------------
# V-T7-02: Sicherheitsnetz Analyse-OCR -> Selbstkontrolle
# ----------------------------------------------------------------------
def _scan_mit_woertern(pfad, zeilen):
    """Scan-Seite aus Textzeilen und die OCR-Wörter (5-Tupel) der gedruckten Zeilen."""
    vorlage = fitz.open()
    s = vorlage.new_page()
    woerter, y = [], 100
    for zeile in zeilen:
        s.insert_text((60, y), zeile, fontsize=12, fontname="helv")
        x = 60.0
        for wort in zeile.split():
            breite = fitz.get_text_length(wort, fontname="helv", fontsize=12)
            woerter.append((x, y - 10, x + breite, y + 3, wort))
            x += breite + fitz.get_text_length(" ", fontname="helv", fontsize=12)
        y += 20
    pix = s.get_pixmap(dpi=150, colorspace=fitz.csGRAY)
    doc = fitz.open()
    p = doc.new_page(width=s.rect.width, height=s.rect.height)
    p.insert_image(p.rect, stream=pix.tobytes("png"))
    vorlage.close()
    doc.save(pfad)
    doc.close()
    return Path(pfad), woerter


class _Ocr:
    def __init__(self, woerter):
        self.woerter_je_seite = woerter

    def woerter(self, pdf_pfad, seite_nr0, dpi=300, clip=None, winkel=None, **_):
        return list(self.woerter_je_seite.get(seite_nr0, [])), None

    def schliessen(self):
        pass


def test_v_t7_02_nur_in_analyse_gelesene_woerter():
    analyse_w = [(10, 10, 50, 20, "PLZ:"), (60, 10, 100, 20, "14467"), (110, 10, 160, 20, "Potsdam")]
    kontrolle = [(10, 10, 50, 20, "PLZ:"), (111, 11, 161, 21, "Potsdarn")]
    assert [w[4] for w in _nur_in_analyse(analyse_w, kontrolle, [])] == ["14467"]
    # unter einer Schwärzung (oder einem Platzhalter): nicht mehr sichtbar, kein Netz
    assert _nur_in_analyse(analyse_w, kontrolle, [fitz.Rect(55, 8, 105, 22)]) == []
    # liest die Kontroll-OCR es (auch verlesen, an derselben Stelle), entscheidet ihre Lesung
    assert _nur_in_analyse(analyse_w, kontrolle + [(61, 11, 99, 21, "1446?")], []) == []


def test_v_t7_02_kontroll_ocr_verliert_einen_wert(tmp_path):
    """Die Kontroll-OCR der Ausgabe liest „14467“ nicht mehr (Schwärzungen daneben ändern ihre Zeilenbildung), die
    Analyse-OCR hatte es gelesen und es steht außerhalb jeder Schwärzung: Verdacht an seiner Stelle."""
    pdf, woerter = _scan_mit_woertern(tmp_path / "plz.pdf", ["Antrag Hausratversicherung", "PLZ: 14467",
                                                             "Ort: Potsdam", "Bitte unterschreiben Sie den Antrag."])
    kontrolle = [w for w in woerter if w[4] != "14467"]
    ohne = restrisiko_pruefen(pdf, ocr=_Ocr({0: kontrolle}), ocr_modus={0: "seite"})
    assert not any("14467" in v.text for v in ohne), [v.text for v in ohne]
    mit = restrisiko_pruefen(pdf, ocr=_Ocr({0: kontrolle}), ocr_modus={0: "seite"}, analyse_woerter={0: woerter})
    assert any("14467" in v.text for v in mit), [(v.text, v.grund) for v in mit]
    # kein doppelter Verdacht für Wörter, die beide Lesungen kennen
    texte = [v.text for v in mit]
    assert len(texte) == len(set(texte)), texte


def test_v_t7_02_unveraenderte_seite_ohne_netz(tmp_path):
    """Unveränderte Seiten prüft die Selbstkontrolle ohnehin mit der Analyse-OCR (ocr_woerter) – das Netz greift nur,
    wenn die Kontroll-OCR die Seite neu liest."""
    pdf, woerter = _scan_mit_woertern(tmp_path / "gleich.pdf", ["Schadenmeldung", "Rückruf erbeten"])
    v = restrisiko_pruefen(pdf, ocr=_Ocr({0: woerter}), ocr_modus={0: "seite"}, ocr_woerter={0: woerter},
                           analyse_woerter={0: woerter + [(300, 300, 340, 310, "99887766")]})
    assert not any("99887766" in x.text for x in v)


# ----------------------------------------------------------------------
# V-T8-01: Abbrechen während das Sprachmodell lädt und zwischen den Regeln
# ----------------------------------------------------------------------
def _text_pdf(pfad, zeilen):
    doc = fitz.open()
    seite = doc.new_page()
    y = 80
    for z in zeilen:
        seite.insert_text((60, y), z, fontsize=11, fontname="helv")
        y += 18
    doc.save(pfad)
    doc.close()
    return Path(pfad)


def test_v_t8_01_alle_treffer_bricht_vor_jeder_regel_ab():
    dok = seitenmodell.dokument_aus_text("Herr Max Mustermann wohnt in der Hauptstraße 5, 80331 München.")
    abbruch = threading.Event()
    abbruch.set()
    with pytest.raises(seitenmodell.Abgebrochen):
        detektoren.alle_treffer(dok, Kontext({"namen", "strasse", "plzort"}), [], abbruch=abbruch)
    # ohne Abbruch unverändert
    assert detektoren.alle_treffer(dok, Kontext({"namen", "strasse", "plzort"}), []) != []


def test_v_t8_01_abbruch_waehrend_das_sprachmodell_laedt(monkeypatch, tmp_path):
    """Torverletzung V-T8-01: Nach einem schnellen KI-Ausfall lief das Erstladen (Sprachmodell, ≈ 2 s) ohne Blick auf
    den Abbruch zu Ende, die Analyse kehrte ohne Fehler zurück. Jetzt: Rückkehr kurz nach dem Abbruch, „Abgebrochen“,
    keine halben Funde."""
    pdf = _text_pdf(tmp_path / "laden.pdf", ["Schadenmeldung Wohngebäude", "Herr Quirin Sedlbauer hat angerufen."])

    def langsam():
        time.sleep(2.5)
        return None
    monkeypatch.setattr(analyse, "lade_ner", langsam)
    monkeypatch.setattr(analyse, "_NER_VORLADEN", {})
    abbruch = threading.Event()
    threading.Timer(0.4, abbruch.set).start()
    t0 = time.monotonic()
    erg = analyse.analysiere_pdf(pdf, AKT, [], [], profil="hoch", abbruch=abbruch)
    dauer = time.monotonic() - t0
    assert erg["fehler"] == "Abgebrochen", erg["fehler"]
    assert erg["funde"] == []
    assert dauer < 1.8, dauer


def test_v_t8_01_ohne_abbruch_wartet_die_analyse_auf_das_sprachmodell(monkeypatch, tmp_path):
    pdf = _text_pdf(tmp_path / "warten.pdf", ["Herr Quirin Sedlbauer hat angerufen.", "IBAN DE89 3704 0044 0532 0130 00"])
    geladen = []

    def langsam():
        time.sleep(0.6)
        geladen.append(True)
        return None
    monkeypatch.setattr(analyse, "lade_ner", langsam)
    monkeypatch.setattr(analyse, "_NER_VORLADEN", {})
    erg = analyse.analysiere_pdf(pdf, AKT, [], [], profil="hoch", abbruch=threading.Event())
    assert erg["fehler"] is None and geladen
    assert any(f["kategorie"] == "iban" for f in erg["funde"])


# ----------------------------------------------------------------------
# V-T8-02: nach einer Zeitüberschreitung keine weitere volle Wartezeit im selben Lauf
# ----------------------------------------------------------------------
class _HaengtServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, pause):
        super().__init__(("127.0.0.1", 0), _HaengtHandler)
        self.pause = pause
        self.posts = 0
        self.gets = 0

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_address[1]}"


class _HaengtHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.gets += 1
        roh = b'{"models": [{"type": "llm", "key": "qwen3-27b", "loaded_instances": [{"id": "qwen3-27b"}]}]}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(roh)))
        self.end_headers()
        self.wfile.write(roh)

    def do_POST(self):
        self.server.posts += 1
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        time.sleep(self.server.pause)            # die Modellabfrage antwortet, der Chat hängt
        try:
            self.send_response(500)
            self.end_headers()
        except OSError:
            pass


@pytest.fixture
def haengt(monkeypatch):
    server = _HaengtServer(pause=2.0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("PDFA_KI_URL", server.url)
    monkeypatch.setitem(ki.EINSTELLUNG, "aktiv", True)
    ki.zuruecksetzen()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        ki.zuruecksetzen()


def test_v_t8_02_nach_zeitueberschreitung_fragt_der_lauf_nicht_mehr(haengt):
    ki.dienst().zeit_anfrage = 0.4
    dok_a = seitenmodell.dokument_aus_text("Schadenmeldung, Vorgang WG-2027-30418. Herr Gschwendtner hat angerufen.")
    dok_b = seitenmodell.dokument_aus_text("Rundschreiben an alle Vertriebspartner: Tarifübersicht liegt bei.")
    dok_c = seitenmodell.dokument_aus_text("Seite eins der Akte, Vorgang KH-2027-11873, Zeuge Wimmerer.")
    text_a = ki.vorab(dok_a)
    assert "unvollständig" in text_a and haengt.posts == 1, text_a
    t0 = time.monotonic()
    text_b = ki.vorab(dok_b)
    assert time.monotonic() - t0 < 0.3
    assert "in diesem Lauf ausgesetzt" in text_b and haengt.posts == 1, text_b
    # der Detektor und die Verdachtsprüfung fragen für dieses Dokument nicht an
    assert ki.dienst().ausfall(ki.dokument_schluessel(dok_b)) is not None
    # ein neuer Lauf (Oberfläche: „Analysieren“) fragt wieder
    ki.lauf_beginnen()
    ki.vorab(dok_c)
    assert haengt.posts == 2


def test_v_t8_02_andere_ausfaelle_sperren_den_lauf_nicht(monkeypatch):
    """Ein Ausfall ohne Zeitüberschreitung (Fehler 500, Verbindung verweigert) gilt wie bisher nur für das Dokument."""
    d = ki.Dienst(url="http://127.0.0.1:9")
    assert d.zeitueberschreitung() is None
    with pytest.raises(ki.KiFehler):
        d._chat_json("x", {}, dokument="F:1")
    assert d.zeitueberschreitung() is None


# ----------------------------------------------------------------------
# V-T8-03: unpassende KI-Funde nur anbieten (schwärzen -> melden)
# ----------------------------------------------------------------------
@pytest.mark.parametrize("art, kategorie, text, soll", [
    ("gesundheit", "diagnose", "Am Dienstag zog ein Hagelschauer über den Ort; das Carportdach ist eingedrückt.", True),
    ("gesundheit", "medikament", "Der Gutachter Quastelmeier hat den Schaden am Freitag besichtigt, Rückfragen bitte.",
     True),
    ("gesundheit", "diagnose", "Diabetes mellitus Typ 2", False),
    ("gesundheit", "medikament", "Ibuprofen 600", False),
    ("kennung", "vertrag", "Schadenmeldung Wohngebäude, Vorgang WG-2027-30418, Versicherungsnehmerin Gschwendtner",
     True),
    ("kennung", "vertrag", "WG-2027-30418", False),
    ("name", "namen", "Am Dienstag zog ein Hagelschauer über den Ort; das Carportdach ist eingedrückt.", False),
])
def test_v_t8_03_nur_anbieten(art, kategorie, text, soll):
    from anonymisierer.detektoren import ki_zweitpruefung as kz
    assert kz.nur_anbieten(art, kategorie, text, text) is soll
    assert kz.nur_anbieten(art, kategorie, text, text + " und mehr") is False      # nur der ganze Modellwert


@pytest.mark.parametrize("satz, wort, soll", [
    ("Am Dienstag zog ein Hagelschauer über den Ort.", "Hagelschauer", True),
    ("Rückfragen bitte an Huberbauer im Innendienst.", "Innendienst", True),
    ("Die Akte liegt am Empfang.", "Empfang", True),
    ("Rückfragen bitte an Huberbauer im Innendienst.", "Huberbauer", False),       # kein Artikel davor
    ("Der Gutachter Quastelmeier hat besichtigt.", "Quastelmeier", False),
    ("Wir trafen einen Gschwendtner auf dem Hof.", "Gschwendtner", False),         # Familienname der Wissensbasis
    ("Es war ein Pfnürl dabei.", "Pfnürl", False),                                 # mundartlich „-l“
    ("Wir trafen einen Huberbauer am Tor.", "Huberbauer", False),                  # Gestalt eines Familiennamens
    ("Beim Grebl ist der Keller voll.", "Grebl", False),                           # beim/vom/zum zählen nicht
])
def test_v_t8_03_hauptwort_an_der_stelle(satz, wort, soll):
    from anonymisierer.detektoren import ki_zweitpruefung as kz
    assert kz.hauptwort_an_der_stelle(satz, satz.index(wort), wort) is soll


class _FundServer(ThreadingHTTPServer):
    """LM Studio mit festen Funden des Modells (Urteile: alle „ja“ – die Verdachtsstellen bleiben gemeldet)."""
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _FundHandler)
        self.funde = []

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_address[1]}"


class _FundHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _senden(self, daten: dict):
        import json
        roh = json.dumps(daten).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(roh)))
        self.end_headers()
        self.wfile.write(roh)

    def do_GET(self):
        self._senden({"models": [{"type": "llm", "key": "probe-llm", "loaded_instances": [{"id": "probe-llm"}]}]})

    def do_POST(self):
        import json
        daten = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        auftrag = (daten.get("messages") or [{}])[-1].get("content", "")
        if "Beurteile jede Stelle" in auftrag:
            nummern = [int(n) for n in re.findall(r"(?m)^(\d+)\. Text:", auftrag)]
            inhalt = json.dumps({"urteile": [{"nr": n, "urteil": "ja"} for n in nummern]})
        else:
            inhalt = json.dumps({"funde": self.server.funde})
        self._senden({"choices": [{"message": {"role": "assistant", "content": inhalt}}]})


@pytest.fixture
def ki_funde(monkeypatch):
    server = _FundServer()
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


DOK_KI = ["Schadenmeldung Wohngebäude, Vorgang WG-2027-30418",
          "Versicherungsnehmerin: Hiltrud Gschwendtner, Mühlbachstraße 7, 83109 Großkarolinenfeld",
          "Am Dienstag zog ein Hagelschauer über den Ort; das Carportdach ist eingedrückt.",
          "Der Gutachter Quastelmeier hat den Schaden am Freitag besichtigt.",
          "Interne Ablage laut Bestand 66-1093-27 bitte im System nachtragen.",
          "Rückfragen bitte an Huberbauer im Innendienst."]


def _stellen_ki(erg) -> list:
    return [(st["text"], f["kategorie"], st.get("an", True), f.get("hinweis") or "")
            for f in erg["funde"] for st in f["stellen"]]


def _lauf_ki(server, funde, pdf, profil="hoch"):
    server.funde = funde
    ki.zuruecksetzen()
    return analyse.analysiere_pdf(pdf, AKT, [], [], profil=profil)


@pytest.mark.parametrize("fall", ["satz_gesundheit", "ganze_seite_kennung", "alltag"])
def test_v_t8_03_unpassender_ki_fund_wird_nur_angeboten(ki_funde, tmp_path, fall):
    """Torverletzung V-T8-03 (T8 q11b): unpassende Funde eines Modells schwärzten ganze Sätze, Seiten oder Hauptwörter.
    Jetzt nur angeboten (nicht angehakt, Hinweis), die Schwärzungen der Regeln bleiben, nichts wird zusätzlich
    geschwärzt; „Maximal“ schwärzt."""
    pdf = _text_pdf(tmp_path / f"{fall}.pdf", DOK_KI)
    ohne = analyse.analysiere_pdf(pdf, AKT, [], [], profil="hoch")
    an_ohne = {(t, k) for t, k, an, _ in _stellen_ki(ohne) if an}
    funde = {"satz_gesundheit": [{"text": DOK_KI[2], "art": "gesundheit", "sicher": True}],
             "ganze_seite_kennung": [{"text": " ".join(DOK_KI), "art": "kennung", "sicher": True}],
             "alltag": [{"text": "Hagelschauer", "art": "name", "sicher": True},
                        {"text": "Innendienst", "art": "name", "sicher": True}]}[fall]
    erg = _lauf_ki(ki_funde, funde, pdf)
    stellen = _stellen_ki(erg)
    an_mit = {(t, k) for t, k, an, _ in stellen if an}
    assert an_mit == an_ohne, (an_mit - an_ohne, an_ohne - an_mit)                 # nichts zusätzlich geschwärzt
    angeboten = [(t, k, h) for t, k, an, h in stellen if not an and (t, k) not in an_ohne]
    assert angeboten and all("KI-Fund nur angeboten" in h for *_, h in angeboten), angeboten
    assert any("Gschwendtner" in t for t, _k in an_mit)                            # Regeln schwärzen weiter
    erg_max = _lauf_ki(ki_funde, funde, pdf, profil="maximal")
    offen = [s for s in _stellen_ki(erg_max) if not s[2] and "KI-Fund nur angeboten" in s[3]]
    assert not offen, offen


def test_v_t8_03_passender_ki_fund_wird_weiter_geschwaerzt(ki_funde, tmp_path):
    """Gegenprobe: ein Wert mit passender Gestalt (Kennung, Name ohne Artikel davor) bleibt angehakt."""
    pdf = _text_pdf(tmp_path / "korrekt.pdf", DOK_KI)
    erg = _lauf_ki(ki_funde, [{"text": "66-1093-27", "art": "kennung", "sicher": True},
                              {"text": "Quastelmeier", "art": "name", "sicher": True}], pdf)
    stellen = _stellen_ki(erg)
    assert any(t == "66-1093-27" and an for t, _k, an, _h in stellen), stellen
    assert any("Quastelmeier" in t and an for t, _k, an, _h in stellen), stellen


def test_v_t8_03_pruefgrund_in_der_ausgabe(ki_funde, tmp_path):
    from anonymisierer import schwaerzung
    pdf = _text_pdf(tmp_path / "grund.pdf", DOK_KI)
    erg = _lauf_ki(ki_funde, [{"text": DOK_KI[2], "art": "gesundheit", "sicher": True}], pdf)
    auftrag, _ = A.standard_auftrag(dict(erg, funde=list(erg["funde"])), schwaerzung.schwaerze_pdf)
    assert auftrag["ki_angeboten"] == ["diagnose"], auftrag["ki_angeboten"]
    kw = A.schwaerz_parameter(auftrag, False, "hoch", schwaerzung.schwaerze_pdf)
    aus = schwaerzung.schwaerze_pdf(pdf, auftrag["funde"], ziel_ordner=tmp_path / "aus", **kw)
    gruende = " ".join(str(g) for g in aus.get("pruefen_gruende") or [])
    assert "KI-Fund nur angeboten" in gruende, aus.get("pruefen_gruende")


# ----------------------------------------------------------------------
# V-T5-01: lange Zeilen linear
# ----------------------------------------------------------------------
class _Zaehler:
    def __init__(self, rx):
        self.rx, self.n = rx, 0

    def search(self, *a, **k):
        self.n += 1
        return self.rx.search(*a, **k)

    def match(self, *a, **k):
        self.n += 1
        return self.rx.match(*a, **k)

    def finditer(self, *a, **k):
        self.n += 1
        return self.rx.finditer(*a, **k)


@pytest.mark.parametrize("wiederholungen", [20, 80])
def test_v_t5_01_briefkopfpruefung_einmal_je_zeile(monkeypatch, wiederholungen):
    zaehler = _Zaehler(wk._KEIN_BRIEFKOPF_RE)
    monkeypatch.setattr(wk, "_KEIN_BRIEFKOPF_RE", zaehler)
    zeile = "Physiotherapie 80 %, Zahnersatz 60 %, Heilpraktiker 50 %, Psychotherapie 70 %; " * wiederholungen
    stellen = wk._diagnosen_mit_art(zeile)
    assert len(stellen) >= 3 * wiederholungen
    assert zaehler.n <= 2, zaehler.n                     # je Zeile (und Vorzeile) einmal, nicht je Begriff


def _aufzaehlungsglied_alt(text, s, e, a, b, scan=False):
    links = wk._DIAGNOSE_LINKS_RE.search(text[a:s])
    if links and links.group(0).strip().casefold() not in wk._KEIN_DIAGNOSE_ADJEKTIV:
        s = a + links.start()
    davor = (wk._AUFZAEHLUNG_DAVOR_SCAN_RE if scan else wk._AUFZAEHLUNG_DAVOR_RE).search(text[a:s])
    dahinter = (wk._AUFZAEHLUNG_DAHINTER_SCAN_RE if scan else wk._AUFZAEHLUNG_DAHINTER_RE).match(text, e, b)
    if not (davor or dahinter):
        return False
    return (davor is not None or not text[a:s].strip()) and (dahinter is not None or not text[e:b].strip())


def test_v_t5_01_aufzaehlungsglied_wie_vorher():
    """Das Suchfenster ändert kein Ergebnis: Vergleich mit der Fassung von a1891b8 auf zufälligen Zeilen."""
    rnd = random.Random(20261129)
    teile = ["Akupunktur", "Manuelle Therapie", "Osteopathie", "·", "–", "-", " ", "\t", ":", "Praxis", "Dr.",
             "Sportmedizin", "wegen", "chronische", "Chirotherapie", "ja", "x" * 230, "Behandlung"]
    for _ in range(400):
        zeile = " ".join(rnd.choice(teile) for _ in range(rnd.randint(1, 12)))
        for m in re.finditer(r"Akupunktur|Osteopathie|Chirotherapie|Therapie", zeile):
            for scan in (False, True):
                assert wk._aufzaehlungsglied(zeile, m.start(), m.end(), 0, len(zeile), scan) \
                    == _aufzaehlungsglied_alt(zeile, m.start(), m.end(), 0, len(zeile), scan), (zeile, m.group(0))


def test_v_t5_01_antwort_ja_davor_wie_vorher():
    rnd = random.Random(29112026)
    teile = ["Leiden Sie an Diabetes?", "ja,", "[x] ja –", "nein", "Antwort:", "Angaben zu Frage 4:", "wenn ja:",
             "Diabetes", "seit 2019", "?", "ja", "Erläuterungen:", "Grund der Behandlung:", " ", "\t"]
    for _ in range(300):
        zeile = " ".join(rnd.choice(teile) for _ in range(rnd.randint(1, 10)))
        for s in range(len(zeile) + 1):
            alt = wk._ANTWORT_JA_DAVOR_RE.search(zeile[0:s]) is not None
            assert wk._antwort_ja_davor(zeile, 0, s) == alt, (zeile, s)


# ----------------------------------------------------------------------
# V-T1-01: Rolle im Vorgang vor einem Wort, das ein Name sein kann – gemeldet
# ----------------------------------------------------------------------
@pytest.mark.parametrize("satz, wert", [
    ("Fahrer Wasser ist ab Mittwoch telefonisch erreichbar.", "Wasser"),
    ("Danach will Fahrer Stern die Rechnung einreichen.", "Stern"),
    ("Danach Versicherungsnehmer Regen zur Prüfung übergeben.", "Regen"),
    ("Am Montag hat Versicherungsnehmer Wald die Unterlagen unterschrieben.", "Wald"),
    ("Gestern hat Fahrerin Garten den Schaden gemeldet.", "Garten"),
    ("Wir haben Fahrer Morgen des Erdgeschosses informiert.", "Morgen"),
    ("Heute Fahrer Mittag per Post zugeschickt.", "Mittag"),
    ("Danach will Fahrerin Sonne die Rechnung einreichen.", "Sonne"),
    ("Laut Halterin Taube stand der Wagen in der Garage.", "Taube"),
    ("Die Eigentümerin Brunnen hat den Schaden angezeigt.", "Brunnen"),
])
def test_v_t1_01_rolle_im_vorgang_meldet_den_namen(satz, wert):
    assert any(wert in v.text for v in pruefe_text(satz)), [(v.text, v.grund) for v in pruefe_text(satz)]


@pytest.mark.parametrize("satz, wort", [
    ("Halter des Fahrzeugs ist die Firma.", "Fahrzeugs"),
    ("Fahrer Bemerkung: keine", "Bemerkung"),
    ("Versicherungsnehmer Firma Sonnenschein GmbH", "Firma"),
    ("Antragsteller Daten bitte vollständig ausfüllen.", "Daten"),
    ("Halter Wohnsitz: Deutschland", "Wohnsitz"),
    ("Eigentümer Wechsel zum 01.01.2027.", "Wechsel"),
])
def test_v_t1_01_gegenproben_ohne_meldung(satz, wort):
    assert not any(wort in v.text for v in pruefe_text(satz)), [(v.text, v.grund) for v in pruefe_text(satz)]


def test_v_t1_01_nur_gemeldet_nie_geschwaerzt():
    """P2: das Wort hinter der Rolle ist mehrdeutig – die Erkennung schwärzt es nicht neu (nur die Selbstkontrolle
    meldet es)."""
    aus, _ = _ausgabe("Gestern hat Fahrerin Garten den Schaden gemeldet.")
    assert "Garten" in aus


def _gemeldet_nicht_geschwaerzt(satz: str, wort: str) -> tuple[bool, str, list]:
    """(gemeldet, Ausgabe, Verdacht) wie der Differenzlauf: Ausgabe der Erkennung, Selbstkontrolle darauf."""
    aus, _ = _ausgabe(satz)
    verdacht = [(v.text, v.grund) for v in pruefe_text(aus)]
    return any(wort in t or (len(t) >= 3 and t in wort) for t, _ in verdacht), aus, verdacht


# Gruppe B (Satz G „sach_subjekt“): Tätigkeit einer Person hinter „arbeitet als“, Satzgegenstand eine Sache – die
# Erkennung schwärzt sie dort nicht (AB3-06, A7-19), 0230782 schwärzte sie: gemeldet (Tausch schwärzen -> melden)
@pytest.mark.parametrize("satz, wort", [
    ("Die Hebebühne arbeitet als Bürokraft.", "Bürokraft"),
    ("Die Buchungssoftware arbeitet als Bürokraft.", "Bürokraft"),
    ("Die Chatbot arbeitet als Packhelfer.", "Packhelfer"),
    ("Die Kunden-App arbeitet als Bürokraft.", "Bürokraft"),
    ("Der KI-Bot arbeitet als Lagerhilfe.", "Lagerhilfe"),
    ("Die Chatbot arbeitet als Lagerhilfe.", "Lagerhilfe"),
    ("Unser Buchungssoftware arbeitet als Bürokraft.", "Bürokraft"),
    ("Die Chatbot arbeitet als Bürokraft.", "Bürokraft"),
    # Variationen: andere Sache, Zwischenwörter, weibliche Form, Hilfe mit Arbeitsfeld eines Berufs
    ("Der Roboter arbeitet seit März als Reinigungshelferin.", "Reinigungshelferin"),
    ("Das Programm arbeitet nachts als Aushilfskraft im Lager.", "Aushilfskraft"),
    ("Die Hebebühne arbeitet als Montagehilfe in der Werkstatt.", "Montagehilfe"),
])
def test_v_t1_01_b_taetigkeit_mit_sache_als_satzgegenstand_gemeldet(satz, wort):
    gemeldet, aus, verdacht = _gemeldet_nicht_geschwaerzt(satz, wort)
    assert wort in aus and gemeldet, (aus, verdacht)


@pytest.mark.parametrize("satz, wort", [
    ("Die Software arbeitet als Eingabehilfe.", "Eingabehilfe"),               # Hilfe als Aufgabe der Sache
    ("Die Rampe arbeitet als Einstiegshilfe für Rollstuhlfahrer.", "Einstiegshilfe"),
    ("Der Chatbot arbeitet als Auskunftshilfe.", "Auskunftshilfe"),
    ("Die Software arbeitet als Eingabehilfe für die Sachbearbeitung.", "Eingabehilfe"),
    ("Die Software dient als Ersatz für eine Bürokraft-Stelle.", "Bürokraft"),   # kein Satz über Erwerbsarbeit
])
def test_v_t1_01_b_gegenproben_ohne_meldung(satz, wort):
    gemeldet, aus, verdacht = _gemeldet_nicht_geschwaerzt(satz, wort)
    assert wort in aus and not gemeldet, (aus, verdacht)


@pytest.mark.parametrize("satz, wort", [
    ("Der Verletzte arbeitet als Lagerhilfe.", "Lagerhilfe"),
    ("Die Bevollmächtigte arbeitet als Bürokraft.", "Bürokraft"),
    ("Der Rapp arbeitet als Packhelfer.", "Packhelfer"),
])
def test_v_t1_01_b_person_als_satzgegenstand_bleibt_geschwaerzt(satz, wort):
    aus, _ = _ausgabe(satz)
    assert wort not in aus, aus


@pytest.mark.parametrize("wort, person", [
    ("Bürokraft", True), ("Packhelfer", True), ("Reinigungshelferin", True), ("Putzfrau", True), ("Eilbote", True),
    ("Lagerhilfe", True), ("Montagehilfe", True), ("Küchenhilfe", True), ("Erntehilfe", True),
    ("Eingabehilfe", False), ("Einstiegshilfe", False), ("Auskunftshilfe", False), ("Orientierungshilfe", False),
    ("Schnittstelle", False), ("Hilfe", False), ("Kraft", False),
])
def test_v_t1_01_b_personen_taetigkeit(wort, person):
    assert wk.personen_taetigkeit(wort) is person


# Gruppe C (Satz G „geraet_subjekt“): Geräte-Kompositum als Täter eines Personenverbs oder eines Schadenverbs mit
# Geräteschaden – gemeldet wie das Grundwort allein (A5-02/A7-09), 0230782 meldete es; nie geschwärzt
@pytest.mark.parametrize("satz, wort", [
    ("Der Wasserkocher hat angerufen.", "Wasserkocher"),
    ("Der Heizlüfter hat den Kabelbrand verursacht.", "Heizlüfter"),
    ("Der Heizlüfter verursachte den Kurzschluss.", "Heizlüfter"),
    ("Der Wasserkocher verursachte den Kurzschluss.", "Wasserkocher"),
    ("Der Heizlüfter hat angerufen.", "Heizlüfter"),
    ("Der Heizlüfter hat den Schaden gemeldet.", "Heizlüfter"),
    ("Der Wasserkocher hat den Kabelbrand verursacht.", "Wasserkocher"),
    # Variationen: Verb davor, Personenverb ohne Hilfsverb, „die“, anderes Gerät und anderer Geräteschaden
    ("Den Kurzschluss verursachte der Wasserkocher.", "Wasserkocher"),
    ("Der Wäschetrockner sagte, es sei nichts passiert.", "Wäschetrockner"),
    ("Die Heizlüfter hat angerufen.", "Heizlüfter"),
    ("Der Kondenstrockner verursachte den Wasserschaden im Keller.", "Kondenstrockner"),
])
def test_v_t1_01_c_geraete_kompositum_als_taeter_gemeldet(satz, wort):
    gemeldet, aus, verdacht = _gemeldet_nicht_geschwaerzt(satz, wort)
    assert wort in aus and gemeldet, (aus, verdacht)


@pytest.mark.parametrize("satz, wort", [
    ("Der Heizlüfter war die ganze Nacht eingeschaltet.", "Heizlüfter"),         # keine Tat
    ("Der Wasserkocher stand auf der Arbeitsplatte.", "Wasserkocher"),
    ("Den Heizlüfter hat der Monteur repariert.", "Heizlüfter"),                 # Objekt
    ("Mit dem Wasserkocher hat der Kunde Tee gekocht.", "Wasserkocher"),        # hinter Präposition
    ("Laut Gutachter verursachte ein defekter Heizlüfter den Brand.", "Heizlüfter"),
    ("Der Spaziergänger hat den Brand gemeldet.", "Spaziergänger"),             # Rolle, kein Gerät
    ("Der Gabelstapler beschädigte das Hochregal.", "Gabelstapler"),            # kein Geräteschaden: AB4U-04 bleibt
])
def test_v_t1_01_c_gegenproben_ohne_meldung(satz, wort):
    gemeldet, aus, verdacht = _gemeldet_nicht_geschwaerzt(satz, wort)
    assert wort in aus and not gemeldet, (aus, verdacht)
