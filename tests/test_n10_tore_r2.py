"""Nachbesserung 10, Runde 2: Torverletzungen auf 728af92 (Torbericht der Torkette N10).

V-NR6-01  Steht ein Treffer der Kunden- oder Immer-Liste selbst in einer Organzeile („Vorstand: Dr. Uwe Linke, Renate
          Kolbe“, Kundin Renate Kolbe), gibt Nr. 6 im ganzen Dokument keinen Organnamen frei – vorher blieb „Uwe Linke“
          lesbar. Ohne Treffer in einer Organzeile (Kunde nur im Anschriftfeld) gilt Nr. 6 unverändert.
V-T6-01   Organnamen auf Zeilen der Texterkennung (Scan-Seite, Bildbereich einer Textseite) bleiben geschwärzt: die enge
          Form ist dort nicht nachweisbar (mehrspaltige Fußzeilen werden zeilenweise über die Spalten gelesen, Namen
          verlesen). Dieselbe Fußzeile als Textebene bleibt lesbar.
V-T8-04   Nennt die KI ein groß geschriebenes Alltags-, Sach-, Kalender- oder Rollenwort als Wert („Morgen.“ als
          Telefonnummer, „Verwalter“), verwirft die Gestaltprüfung es nicht mehr, sondern bietet es als Name an
          (abgewählt, Prüfgrund KI_ANGEBOTEN; „Maximal“ schwärzt) – P3: ein Wort, das auch Familienname sein kann,
          bleibt nie still. Anreden, Rechtsformen, Währungen, Etiketten, Funktionswörter bleiben verworfen.

Alle Namen, Firmen, Nummern und Anschriften sind frei erfunden.
"""
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import fitz
import pytest

from anonymisierer import analyse, auftrag as A, ki
from anonymisierer import muster as mu
from anonymisierer.analyse import analysiere_pdf
from anonymisierer.detektoren import ki_zweitpruefung as kz
from anonymisierer.restrisiko import pruefe_text
from anonymisierer.seitenmodell import dokument_aus_text
from conftest import braucht_modell

AKT = set(A.standard_kategorien())


# ----------------------------------------------------------------------
# Hilfsfunktionen (Textweg wie die Oberfläche: Analyse, Ausgabe mit Platzhaltern, Selbstkontrolle)
# ----------------------------------------------------------------------
def _kundenliste(tmp_path, paare):
    from anonymisierer.kundenliste import Kundenliste
    pfad = tmp_path / "kunden.csv"
    pfad.write_text("Vorname;Nachname;Kundennummer\n"
                    + "".join(f"{v};{n};KD-{900 + i}\n" for i, (v, n) in enumerate(paare)), encoding="utf-8")
    return Kundenliste.importieren(str(pfad))


def _zustaende(text, werte, kundenliste=None, immer=()):
    """{Wert: weg | gemeldet | frei} – ganz abgewählte Funde (Organe) gehen nicht an die Schwärzung."""
    kw = {"kundenliste": kundenliste} if kundenliste is not None else {}
    funde = analyse._analysiere_dokument(dokument_aus_text(text), set(AKT), [], list(immer), profil="hoch",
                                         angebote=True, **kw)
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
    aus = "".join(teile)
    abgew = sorted({st.get("text") or f.get("text") or "" for f in funde for st in f["stellen"]
                    if not st.get("an", True) and any(x.get("an", True) for x in f["stellen"])})
    verdacht = pruefe_text(aus, platzhalter=sorted(ph), abgewaehlt=abgew, profil="hoch")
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


BRIEF = ("Hanseatische Sachversicherung AG · Ballindamm 40 · 20095 Hamburg\n\nHerrn\nArne Seefeld\nDeichstraße 9\n"
         "28203 Bremen\n\nSehr geehrter Herr Seefeld,\nvielen Dank für Ihre Nachricht. Wir haben die Änderung "
         "vorgemerkt.\nMit freundlichen Grüßen\nIhre Hanseatische Sachversicherung\n\n"
         "Hanseatische Sachversicherung AG · Sitz Hamburg · Amtsgericht Hamburg HRB 99120\n")


# ----------------------------------------------------------------------
# V-NR6-01: Kunde oder Immer-Liste in einer Organzeile – im ganzen Dokument keine Freigabe nach Nr. 6
# ----------------------------------------------------------------------
@braucht_modell
@pytest.mark.parametrize("fuss, kunden, immer", [
    ("Vorstand: Dr. Uwe Linke, Renate Kolbe", [("Renate", "Kolbe")], []),             # Torbefund D1
    ("Vorstand: Dr. Uwe Linke, Renate Kolbe", [], ["Renate Kolbe"]),                   # D4
    ("Vorstand: Dr. Uwe Linke, Renate Kolbe", [], ["Kolbe"]),                          # D5 (nur Nachname)
    ("Vorstand: Dr. Uwe Linke, Renate Kolbe", [], ["KOLBE"]),                          # Versalien
    ("Vorstand: Renate Kolbe (Vorsitzende), Dr. Uwe Linke", [("Renate", "Kolbe")], []),     # Kundin vorn
    ("Geschäftsführung: Dr. Uwe Linke und Renate Kolbe", [], ["Kolbe"]),               # anderes Organ-Etikett
    ("Vorstand: Dr. Uwe Linke\nAufsichtsrat: Renate Kolbe", [("Renate", "Kolbe")], []),     # andere Organzeile
    ("Vorstand: Dr. Uwe Linke, Hannes Brodersen,\nRenate Kolbe", [("Renate", "Kolbe")], []),  # Folgezeile
])
def test_v_nr6_01_kunde_in_organzeile_gibt_im_dokument_nichts_frei(tmp_path, fuss, kunden, immer):
    liste = _kundenliste(tmp_path, kunden) if kunden else None
    z = _zustaende(BRIEF + fuss, ["Kolbe", "Linke"], kundenliste=liste, immer=immer)
    assert z == {"Kolbe": "weg", "Linke": "weg"}, z


@braucht_modell
@pytest.mark.parametrize("kunden, immer", [
    ([], []),                                   # ohne Liste (Torprobe D3): Nr. 6 in enger Form
    ([("Arne", "Seefeld")], []),                # Kunde nur im Anschriftfeld, nicht in der Organzeile
    ([], ["Seefeld"]),                          # Immer-Liste trifft nur den Brieftext
])
def test_v_nr6_01_gegenprobe_kunde_ausserhalb_der_organzeile(tmp_path, kunden, immer):
    liste = _kundenliste(tmp_path, kunden) if kunden else None
    z = _zustaende(BRIEF + "Vorstand: Dr. Uwe Linke, Renate Kolbe", ["Kolbe", "Linke", "Seefeld"], kundenliste=liste,
                   immer=immer)
    assert z == {"Kolbe": "frei", "Linke": "frei", "Seefeld": "weg"}, z


def test_v_nr6_01_organzeilen_mit_folgezeile():
    text = "Brief\nVorstand: A Bertram, C Dorn,\nE Faber\nAmtsgericht München HRB 1\nAufsichtsrat: G Huber"
    zeilen = [text[a:b] for a, b in analyse._organ_zeilen(text)]
    assert zeilen == ["Vorstand: A Bertram, C Dorn,\nE Faber", "Aufsichtsrat: G Huber"]
    assert analyse._organ_zeilen("Sehr geehrte Damen und Herren,\nanbei die Police.") == []
    assert len(analyse._organ_zeilen("Vorstand: Huber, " * 4000)) == 1          # eine Zeile, linear


# ----------------------------------------------------------------------
# V-T6-01: Organnamen auf Zeilen der Texterkennung bleiben geschwärzt
# ----------------------------------------------------------------------
BRIEF_PDF = ["Isartal Versicherung AG", "Marienplatz 1, 85354 Freising", "", "Herrn Quirin Sedlbauer", "Am Anger 3",
             "84028 Landshut", "", "Sehr geehrter Herr Sedlbauer,", "anbei Ihr Versicherungsschein.", "",
             "Mit freundlichen Grüßen", "Ihre Isartal Versicherung"]
FUSSZEILEN = {
    "vorstand": (["Isartal Versicherung AG · Sitz Freising · Amtsgericht München HRB 204411",
                  "Vorstand: Dr. Cornelius Waldhäusl (Vorsitzender), Henrike Stadlmayr"],
                 ["Waldhäusl", "Stadlmayr"]),
    "eine_zeile": (["Maklerbüro Alpenblick GmbH · Geschäftsführer: Tobias Sonnleitner · Registergericht Augsburg "
                    "HRB 4711"], ["Sonnleitner"]),
    "aufsichtsrat": (["Isartal Versicherung AG · Sitz Freising · Amtsgericht München HRB 204411",
                      "Vorsitzender des Aufsichtsrats: Prof. Dr. Ulrich Haberl"], ["Haberl"]),
}


class _PerfekteOcr:
    """OcrDienst-Ersatz: liefert die Wörter, die auf der Scan-Seite stehen (aus der Textvorlage)."""
    hinweise: list = []

    def __init__(self, woerter):
        self.woerter_je_seite = woerter

    def woerter(self, pdf_pfad, seite_nr0, dpi=300, clip=None, **_):
        return list(self.woerter_je_seite.get(seite_nr0, [])), None

    def text(self, pdf_pfad, seite_nr0, dpi=300, **_):
        return " ".join(w[4] for w in self.woerter_je_seite.get(seite_nr0, []))

    def abbrechen(self):
        pass

    def schliessen(self):
        pass


def _brief_pdf(pfad, unten):
    doc = fitz.open()
    s = doc.new_page(width=595, height=842)
    y = 80
    for z in BRIEF_PDF:
        s.insert_text((60, y), z, fontsize=11)
        y += 16
    y = 790
    for z in unten:
        s.insert_text((60, y), z, fontsize=7)
        y += 7 * 1.45
    doc.save(pfad)
    doc.close()
    return Path(pfad)


def _als_scan(text_pdf, pfad):
    """Dieselbe Seite als Bild (150 dpi, Graustufen) und die Wörter der Vorlage als Lesung der Texterkennung."""
    with fitz.open(text_pdf) as vorlage:
        s = vorlage[0]
        woerter = [tuple(w[:5]) for w in s.get_text("words")]
        bild = s.get_pixmap(dpi=150, colorspace=fitz.csGRAY).tobytes("png")
        rect = s.rect
    doc = fitz.open()
    neu = doc.new_page(width=rect.width, height=rect.height)
    neu.insert_image(neu.rect, stream=bild)
    doc.save(pfad)
    doc.close()
    return Path(pfad), {0: woerter}


def _organ_freigaben(erg, name):
    """[(an, Quelle struktur.organ?)] je Stelle der Namensfunde mit name."""
    return [(st.get("an", True), analyse.QUELLE_ORGAN in (f.get("quellen") or ()))
            for f in erg["funde"] if f["kategorie"] == "namen" and name in f["text"] for st in f["stellen"]]


@braucht_modell
@pytest.mark.parametrize("art", sorted(FUSSZEILEN))
def test_v_t6_01_organname_auf_scan_seite_bleibt_geschwaerzt(tmp_path, art):
    unten, namen = FUSSZEILEN[art]
    text_pdf = _brief_pdf(tmp_path / f"{art}.pdf", unten)
    scan_pdf, woerter = _als_scan(text_pdf, tmp_path / f"{art}_scan.pdf")
    erg_scan = analysiere_pdf(scan_pdf, AKT, [], [], profil="hoch", ocr=_PerfekteOcr(woerter))
    assert erg_scan["ocr_seiten"] == 1, erg_scan.get("meldungen")
    for name in namen:
        stellen = _organ_freigaben(erg_scan, name)
        assert stellen and all(an and not organ for an, organ in stellen), (name, stellen)


@braucht_modell
def test_v_t6_01_gegenprobe_dieselbe_fusszeile_als_textebene_bleibt_lesbar(tmp_path):
    unten, namen = FUSSZEILEN["vorstand"]
    erg = analysiere_pdf(_brief_pdf(tmp_path / "text.pdf", unten), AKT, [], [], profil="hoch")
    for name in namen:
        stellen = _organ_freigaben(erg, name)
        assert stellen and all(not an and organ for an, organ in stellen), (name, stellen)
    sedlbauer = [st.get("an", True) for f in erg["funde"] if "Sedlbauer" in f["text"] for st in f["stellen"]]
    assert sedlbauer and all(sedlbauer)                                   # der Kunde bleibt geschwärzt


def test_v_t6_01_ocr_zeilen_einer_seite():
    zeilen = [SimpleNamespace(id=0, start=0, ende=10), SimpleNamespace(id=1, start=11, ende=30),
              SimpleNamespace(id=2, start=31, ende=60)]
    gemischt = SimpleNamespace(quelle="gemischt", zeilen=zeilen,
                               bloecke=[SimpleNamespace(quelle="text", zeilen=(0, 1)),
                                        SimpleNamespace(quelle="bild", zeilen=(2,))])
    assert analyse._organ_ocr_zeilen(gemischt) == [(31, 60)]                  # nur der Bildbereich
    assert analyse._organ_ocr_zeilen(SimpleNamespace(quelle="ocr", zeilen=zeilen, bloecke=[])) is None
    text = SimpleNamespace(quelle="text", zeilen=zeilen, bloecke=[SimpleNamespace(quelle="text", zeilen=(0, 1, 2))])
    assert analyse._organ_ocr_zeilen(text) == []
    assert analyse._organ_ocr_zeilen(SimpleNamespace()) == []                 # Textmodell ohne Blöcke


# ----------------------------------------------------------------------
# V-T8-04: Alltags-, Sach-, Kalender- oder Rollenwort als KI-Wert – anbieten statt verwerfen
# ----------------------------------------------------------------------
class _FundServer(ThreadingHTTPServer):
    """LM Studio mit festen Funden des Modells (Urteile: alle „ja“ – Verdachtsstellen bleiben gemeldet)."""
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


def _ki_stellen(server, funde, text, profil="hoch"):
    """[(Stellentext, Kategorie, angehakt, Quellen)] der Analyse mit den Funden des Modells."""
    server.funde = [dict(f, sicher=True) for f in funde]
    ki.zuruecksetzen()
    aktive = AKT if profil == "hoch" else set(mu.PROFILE[profil]["aktive"])
    ergebnis = analyse.analysiere_text(text, aktive, [], [], profil=profil)
    return [(st.get("text") or f["text"], f["kategorie"], st.get("an", True), set(f.get("quellen") or ()))
            for f in ergebnis for st in f["stellen"]]


STEUER = "Unfallbericht\nAm Steuer saß die Morgen."
REGEN = "Unfallbericht\nDen Gartenzaun rammte der Regen."
VERWALTER = "Lebenslauf\nEr war hauptberuflich Verwalter der Erbengemeinschaft."
# Nachbesserung 11, Runde 4 (V-T8-05): dieselben Alltagswörter an einer Sachstelle („Am Morgen“, „Bei starkem Regen“,
# „ein Verwalter“) – Gegenproben, nicht geheim
MORGEN_SACHE = "Unfallbericht\nAm Morgen saß die Kundin am Steuer."
REGEN_SACHE = "Unfallbericht\nBei starkem Regen rammte ein Ast den Gartenzaun."
VERWALTER_SACHE = "Lebenslauf\nEr war hauptberuflich ein Verwalter der Erbengemeinschaft."


@braucht_modell
@pytest.mark.parametrize("text, funde, wort", [
    # Name-Modus (Hauptwort hinter Artikel, wie auf allen Bezügen höchstens angeboten)
    (STEUER, [{"text": "Morgen.", "art": "anschrift"}], "Morgen"),
    (STEUER, [{"text": "Morgen", "art": "name"}], "Morgen"),                   # als Name ohne Anrede
    (REGEN, [{"text": "Regen.", "art": "anschrift"}], "Regen"),                # Torbefund a7 scan300
    # an einer Sachstelle (Nachbesserung 11, Runde 4)
    (MORGEN_SACHE, [{"text": "Morgen", "art": "telefon"}], "Morgen"),
    (MORGEN_SACHE, [{"text": "am Steuer", "art": "iban"}], "Steuer"),
    (REGEN_SACHE, [{"text": "Regen", "art": "kennung"}], "Regen"),
    (VERWALTER_SACHE, [{"text": "Verwalter", "art": "telefon"}], "Verwalter"),
    (VERWALTER_SACHE, [{"text": "Verwalter der", "art": "anschrift"}], "Verwalter"),
])
def test_v_t8_04_alltagswort_als_ki_wert_wird_angeboten(ki_funde, text, funde, wort):
    stellen = [s for s in _ki_stellen(ki_funde, funde, text) if s[0] == wort]
    assert stellen and all(not an and kz.QUELLE_ANGEBOT in q for _t, _k, an, q in stellen), stellen
    maximal = [s for s in _ki_stellen(ki_funde, funde, text, profil="maximal") if s[0] == wort]
    assert maximal and all(an for _t, _k, an, _q in maximal), maximal                     # „Maximal“ schwärzt


# Nachbesserung 11, Runde 4 (V-T8-05, P1): außerhalb einer Sachstelle – hinter bestimmtem Artikel ohne Präposition,
# hinter einem Umstandswort ohne Begleiter – belegt das Alltagswort nichts; der Wert bleibt geschwärzt wie auf dad88a5
# (vorher Fälle von test_v_t8_04_alltagswort_als_ki_wert_wird_angeboten; Schutz steigt, Rücknahme V-T8-04 in
# tausch_n11.txt, Abschnitt N11/4)
@braucht_modell
@pytest.mark.parametrize("text, funde, wort", [
    (STEUER, [{"text": "Morgen.", "art": "telefon"}], "Morgen"),               # Torbefund a7 (gegnerisches Modell)
    (STEUER, [{"text": "die Morgen", "art": "iban"}], "Morgen"),               # mit Artikel, falsche Art
    (REGEN, [{"text": "Regen", "art": "kennung"}], "Regen"),
    (VERWALTER, [{"text": "Verwalter", "art": "telefon"}], "Verwalter"),       # Torbefund a6b (Rollenwort)
    (VERWALTER, [{"text": "Verwalter der", "art": "anschrift"}], "Verwalter"),
    # Abwandlungen: andere Wörter, andere Arten
    ("Schadenmeldung\nGemeldet hat den Schaden der Winter.", [{"text": "Winter.", "art": "telefon"}], "Winter"),
    ("Aktenvermerk\nAngerufen hat heute Verwalter wegen der Heizung.", [{"text": "Verwalter", "art": "kennung"}],
     "Verwalter"),
])
def test_v_t8_04_alltagswort_ausserhalb_sachstelle_geschwaerzt(ki_funde, text, funde, wort):
    for profil in ("hoch", "maximal"):
        # jede Stelle mit dem Wort – auch der ganze Wert des Modells („die Morgen“)
        stellen = [s for s in _ki_stellen(ki_funde, funde, text, profil=profil) if wort in s[0]]
        assert stellen and all(an for _t, _k, an, _q in stellen), (profil, stellen)


# Nachbesserung 11, Runde 3 (K1, P1): „Montag“ ist auch ein Familienname der Wissensbasis (Namenslesart) und hier eine
# Person („die Montag“) – das Wort ist nicht positiv als harmlos belegt und bleibt geschwärzt (vorher als Fall von
# test_v_t8_04_alltagswort_als_ki_wert_wird_angeboten nur angeboten wie auf daa58e4; dad88a5 ließ es frei; Schutz
# steigt).
@braucht_modell
def test_v_t8_04_kalenderwort_mit_namenslesart_als_ki_name_bleibt_geschwaerzt(ki_funde):
    text = "Am Sonntag rief die Montag wegen des Rohrbruchs an."
    funde = [{"text": "Montag", "art": "name"}]
    for profil in ("hoch", "maximal"):
        stellen = [s for s in _ki_stellen(ki_funde, funde, text, profil=profil) if s[0] == "Montag"]
        assert stellen and all(an and kz.QUELLE in q for _t, _k, an, q in stellen), (profil, stellen)


@braucht_modell
@pytest.mark.parametrize("funde, woerter", [
    ([{"text": "Herr", "art": "telefon"}, {"text": "Frau", "art": "kennung"}], ["Herr", "Frau"]),    # Anrede
    ([{"text": "GmbH", "art": "kennung"}, {"text": "EUR", "art": "telefon"}], ["GmbH", "EUR"]),     # Rechtsform, Kürzel
    ([{"text": "Euro", "art": "iban"}, {"text": "Kundennr.", "art": "kennung"}], ["Euro", "Kundennr"]),
    ([{"text": "am", "art": "telefon"}, {"text": "die", "art": "email"}], ["am", "die"]),           # Funktionswörter
    ([{"text": "Allianz", "art": "telefon"}], ["Allianz"]),                                         # Erlaubnisliste
])
def test_v_t8_04_gegenprobe_nie_geheime_woerter_bleiben_verworfen(ki_funde, funde, woerter):
    text = "Herr und Frau Sommer zahlen am Montag 200 EUR an die Allianz GmbH (Kundennr. fehlt), also 200 Euro."
    stellen = _ki_stellen(ki_funde, funde, text)
    for wort in woerter:
        assert not [s for s in stellen if s[0] == wort], (wort, stellen)


@braucht_modell
def test_v_t8_04_gegenprobe_passender_wert_bleibt_geschwaerzt_und_angebot_nimmt_nichts_weg(ki_funde):
    stellen = _ki_stellen(ki_funde, [{"text": "Quirin Sedlbauer", "art": "name"}],
                          "Rückfrage von Quirin Sedlbauer zum Schaden am Carport.")
    assert any(t == "Quirin Sedlbauer" and an for t, _k, an, _q in stellen), stellen
    # „Frau Regen“ schwärzen die Regeln; ein angebotener KI-Fund desselben Worts nimmt das nicht weg
    stellen = _ki_stellen(ki_funde, [{"text": "Regen", "art": "telefon"}], "Frau Regen hat den Schaden gemeldet.")
    assert [an for t, _k, an, _q in stellen if t == "Regen"] == [True], stellen
    # ein Familienname der Wissensbasis als falsche Art („Montag“ als E-Mail-Adresse): weiter geschwärzt, nicht nur
    # angeboten (P3, Schutzregel von zerlegen)
    stellen = _ki_stellen(ki_funde, [{"text": "Montag", "art": "email"}],
                          "Am Sonntag rief die Montag wegen des Rohrbruchs an.")
    assert [(an, kz.QUELLE_ANGEBOT in q) for t, _k, an, q in stellen if t == "Montag"] == [(True, False)], stellen
    # „Herr Wald“ vom Modell: der Detektor setzt nur die Stellen mit Anrede, „im Wald“ wird nicht angeboten
    from anonymisierer.detektoren import Kontext
    ki_funde.funde = [{"text": "Herr Wald", "art": "name", "sicher": True}]
    ki.zuruecksetzen()
    text = "Herr Wald meldet den Sturmschaden. Ein Baum im Wald fiel auf das Carport von Herrn Wald."
    treffer = kz.ki_zweitpruefung(dokument_aus_text(text), Kontext(set(AKT), "hoch"))
    assert sorted(t.start for t in treffer) == [text.index("Wald"), text.rindex("Wald")], treffer
    assert all(t.quelle == kz.QUELLE for t in treffer), treffer


@pytest.mark.parametrize("wort, soll", [
    ("Morgen", True), ("Regen", True), ("Verwalter", True), ("Sonntag", True), ("Steuer", True),
    ("Herr", False), ("Frau", False), ("Dr", False), ("GmbH", False), ("AG", False), ("EUR", False),
    ("Euro", False), ("Kundennr.", False), ("am", False), ("saß", False), ("Am", False), ("17", False),
    ("Mor", True), ("Allianz", False),
])
def test_v_t8_04_name_moeglich(wort, soll):
    assert kz._name_moeglich(wort) is soll


def test_v_t8_04_nie_frei_anbieten_nur_was_zerlegen_verwirft():
    assert kz.nie_frei_anbieten("Morgen.", kz.zerlegen("telefon", "Morgen.")) == [("namen", "Morgen", "Morgen")]
    # Nachbesserung 11, Runde 3 (P1): „saß“ steht in keiner geschlossenen Liste – der Wert bleibt geschwärzt wie auf
    # dad88a5 (vorher verworfen und „Steuer“ nur angeboten; Schutz steigt)
    assert kz.zerlegen("iban", "Steuer saß") == [("iban", "Steuer saß", "Steuer saß")]
    assert kz.nie_frei_anbieten("Steuer saß", kz.zerlegen("iban", "Steuer saß")) == []
    # behaltene Teile werden nicht noch einmal angeboten
    assert kz.nie_frei_anbieten("Quirin Sedlbauer", kz.zerlegen("name", "Quirin Sedlbauer")) == []
    assert kz.nie_frei_anbieten("Herr Wald", kz.zerlegen("name", "Herr Wald")) == []
    assert kz.nie_frei_anbieten("Tel. 0871 3394120", kz.zerlegen("telefon", "Tel. 0871 3394120")) == []
    # ergänzt die Schutzregel nur die Anrede („Herr Regen“), gilt das Wort allein als verworfen: anbieten
    assert kz.nie_frei_anbieten("Regen", kz.zerlegen("kennung", "Regen")) == [("namen", "Regen", "Regen")]
    assert kz.nie_frei_anbieten("am Morgen", kz.zerlegen("email", "am Morgen")) == [("namen", "Morgen", "Morgen")]
    assert kz.nie_frei_anbieten("Verwalter der", kz.zerlegen("anschrift", "Verwalter der")) == [
        ("namen", "Verwalter", "Verwalter")]


@braucht_modell
def test_v_t8_04_pruefgrund_in_der_ausgabe(ki_funde, tmp_path):
    """Ende zu Ende: „Morgen“ bleibt in „Hoch“ lesbar, die Ausgabe ist _PRUEFEN mit dem Grund der KI-Angebote.
    Nachbesserung 11, Runde 4: an einer Sachstelle („Am Morgen“); „die Morgen.“ bleibt geschwärzt (oben)."""
    from anonymisierer import schwaerzung
    pdf = tmp_path / "unfall.pdf"
    doc = fitz.open()
    s = doc.new_page()
    for i, z in enumerate(MORGEN_SACHE.split("\n")):
        s.insert_text((60, 80 + 18 * i), z, fontsize=11, fontname="helv")
    doc.save(pdf)
    doc.close()
    ki_funde.funde = [{"text": "Morgen", "art": "telefon", "sicher": True}]
    ki.zuruecksetzen()
    erg = analysiere_pdf(pdf, AKT, [], [], profil="hoch")
    auftrag, _ = A.standard_auftrag(dict(erg, funde=list(erg["funde"])), schwaerzung.schwaerze_pdf)
    assert auftrag["ki_angeboten"] == ["namen"], auftrag["ki_angeboten"]
    kw = A.schwaerz_parameter(auftrag, False, "hoch", schwaerzung.schwaerze_pdf)
    aus = schwaerzung.schwaerze_pdf(pdf, auftrag["funde"], ziel_ordner=tmp_path / "aus", **kw)
    assert aus["status"] == "pruefen"
    assert "KI-Fund nur angeboten" in " ".join(str(g) for g in aus.get("pruefen_gruende") or []), aus
    with fitz.open(aus["ausgabe"]) as d:
        assert "Morgen" in d[0].get_text()


def _text_pdf(pfad, zeilen):
    doc = fitz.open()
    seite = doc.new_page()
    for i, z in enumerate(zeilen):
        seite.insert_text((60, 80 + 18 * i), z, fontsize=11, fontname="helv")
    doc.save(pfad)
    doc.close()
    return Path(pfad)


@braucht_modell
def test_v_t8_04_weitergabe_eines_geschwaerzten_namens_ueberstimmt_ein_ki_angebot(ki_funde, tmp_path):
    """Dokumentübergreifend: in A schwärzen die Regeln „Frau Regen“, in B bietet die KI „Regen“ nur an. Die
    Weitergabe aus A schwärzt „Regen“ auch in B – wie ohne KI-Zweitprüfung (das Angebot ist keine Entscheidung der
    Nutzerin und sperrt die Weitergabe nicht). Nachbesserung 11, Runde 4: in B an einer Sachstelle („Bei starkem
    Regen“); „die Regen.“ außerhalb einer Sachstelle bleibt schon ohne Weitergabe geschwärzt."""
    pdf_a = _text_pdf(tmp_path / "a.pdf", ["Telefonnotiz", "Frau Regen hat wegen des Wasserschadens angerufen."])
    pdf_b = _text_pdf(tmp_path / "b.pdf", ["Unfallbericht", "Bei starkem Regen lief Wasser in die Garage."])
    ki_funde.funde = [{"text": "Regen", "art": "telefon", "sicher": True}]
    ergebnisse = []
    for pdf in (pdf_a, pdf_b):
        ki.zuruecksetzen()
        ergebnisse.append(analysiere_pdf(pdf, AKT, [], [], profil="hoch"))

    def regen(erg):
        return [st.get("an", True) for f in erg["funde"] if f["kategorie"] == "namen" and f["text"] == "Regen"
                for st in f["stellen"]]
    assert regen(ergebnisse[0]) and all(regen(ergebnisse[0])), ergebnisse[0]["funde"]
    assert regen(ergebnisse[1]) == [False], ergebnisse[1]["funde"]                    # B: nur angeboten
    analyse.weitergabe_anwenden(ergebnisse)
    assert regen(ergebnisse[1]) == [True], ergebnisse[1]["funde"]                     # B: geschwärzt
    fund_b = next(f for f in ergebnisse[1]["funde"] if f["text"] == "Regen")
    assert analyse.HINWEIS_KI_ANGEBOT not in (fund_b.get("hinweis") or "")


def test_v_t8_04_nur_ki_angebot():
    ab = [{"an": False}]
    assert analyse._nur_ki_angebot({"quellen": [kz.QUELLE_ANGEBOT], "stellen": ab})
    assert analyse._nur_ki_angebot({"quellen": [kz.QUELLE_ANGEBOT, "weitergabe"], "stellen": ab})
    assert not analyse._nur_ki_angebot({"quellen": [kz.QUELLE_ANGEBOT, "ner"], "stellen": ab})        # Regel dabei
    assert not analyse._nur_ki_angebot({"quellen": [kz.QUELLE_ANGEBOT], "stellen": [{"an": True}]})  # „Maximal“
    assert not analyse._nur_ki_angebot({"quellen": ["ner"], "stellen": ab})                          # Entscheidung
