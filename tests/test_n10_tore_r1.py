"""Nachbesserung 10, Runde 1: Torverletzungen auf a1891b8 (Torbericht der Torkette N10).

V-T7-01  Mehrzahl und Beugung von Gesundheitsbegriffen („Massagen“, „Implantate“) – vorher lesbar, 4925503 meldete.
V-T7-02  Sicherheitsnetz der Selbstkontrolle: was die Analyse-OCR auf einer geänderten Scan-Seite außerhalb der
         Schwärzungen las, die Kontroll-OCR der Ausgabe aber nicht („14467“ im eigenen PLZ-Feld), wird mitgeprüft.
V-T8-01  „Abbrechen“ wirkt auch nach einem schnellen KI-Ausfall, während das Sprachmodell lädt und zwischen den Regeln.
V-T8-02  Nach einer Zeitüberschreitung der KI fragt derselbe Lauf nicht mehr an (keine weitere volle Wartezeit).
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
    Zeile behandelt (hier geschwärzt, der Text nennt Personen); „Implantate“ ebenso."""
    aus, funde = _ausgabe(TARIF_MIT_ORGANEN)
    for wort in ("Massagen", "Implantate"):
        assert wort not in aus, aus
    zustand = {f["text"]: [st.get("an", True) for st in f["stellen"]] for f in funde if f["kategorie"] == "diagnose"}
    assert zustand.get("Massagen") == zustand.get("Physiotherapie") == [True]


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
