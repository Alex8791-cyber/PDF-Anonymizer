"""Nachtrag zur Gegenprüfung der Nachbesserung 10, Strang Laufzeit/Selbstkontrolle (GT-02, GT-03, GT-04, GT-05,
NB-PLATZHALTER, NB-BOARD-NUSSBAUM).

Wachstumstests lastunabhängig wie in tests/test_abnahme7_r7.py (zeitmessung.wachstum_messen: n gegen 8n, Schranke 2,0).
Die beschleunigten Wege liefern dieselben Ergebnisse wie der bisherige Ablauf: Gleichheit auf Zufallseingaben gegen
den Ablauf ohne Merkliste bzw. mit der alten Regel. Regeln der Selbstkontrolle mit Abwandlungen und nicht geheimen
Gegenproben. Alle Namen, Codes und Nummern sind frei erfunden."""

import random
import re

import pytest

from anonymisierer import muster, namen, personenkontext, restrisiko, seitenmodell, wissen
from anonymisierer.analyse import analysiere_text
from anonymisierer.detektoren import struktur
from anonymisierer.restrisiko import pruefe_text

ALLE = {k for k, _, _, _, an in muster.KATEGORIEN if an}
_GROSS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _funde(text, profil="hoch"):
    return analysiere_text(text, ALLE, [], [], profil=profil)


def _wachstum(klein, gross, faktor, schranke):
    import zeitmessung
    klein()
    return zeitmessung.wachstum_messen(klein, gross, faktor, wiederholungen=1, schranke=schranke)


def _zeile(baustein, n):
    return baustein * max(1, n // len(baustein))


def _ausgabe(text) -> tuple:
    spannen = sorted((st["start"], st["ende"], f["kategorie"].upper()) for f in _funde(text)
                     for st in f["stellen"] if st.get("an", True) and "start" in st)
    aus, pos, ph = [], 0, set()
    for s, e, k in spannen:
        if s < pos:
            continue
        aus += [text[pos:s], f"[{k}]"]
        ph.add(f"[{k}]")
        pos = e
    aus.append(text[pos:])
    return "".join(aus), sorted(ph)


def _zustand(text, wert) -> str:
    """weg (geschwärzt), gemeldet (Verdacht der Selbstkontrolle an der Stelle) oder frei."""
    aus, ph = _ausgabe(text)
    rest = re.sub(r"\[[A-ZÄÖÜ_]+\]", "", aus)
    if not re.search(r"(?<![\wäöüß])" + re.escape(wert) + r"(?![\wäöüß])", rest):
        return "weg"
    if any(wert in v.text or (len(v.text) >= 3 and v.text in wert) for v in pruefe_text(aus, platzhalter=ph)):
        return "gemeldet"
    return "frei"


# ----------------------------------------------------------------------
# GT-02: Kompositumsprüfung von namen._ist_sachwort nur bis _KOMPOSITUM_MAX_LAENGE (vorher quadratisch in der
# Wortlänge: je Teilungsstelle ein neues Normalisieren und Nachschlagen)
# ----------------------------------------------------------------------
@pytest.mark.parametrize("form", ["geb. {w}", "Versicherte Person: Anna Weber geb. {W}",
                                  "Sachbearbeiter: Polizeihauptkommissar {W}"])
def test_gt02_langes_wort_als_namenskandidat_waechst_linear(form):
    """Ein Namenskandidat aus 1 000 gegen 8 000 Buchstaben (Geburtsname, Amtsbezeichnung): je Aufruf ein neues Wort,
    damit kein Zwischenspeicher die quadratische Kompositumsprüfung verdeckt (e0344a6: 8 000 Zeichen 11,6 s)."""
    r = random.Random(2611)

    def lauf(n):
        w = "".join(r.choices(_GROSS, k=n))
        return _funde(form.format(w=w, W=w.capitalize()))

    wachstum, _, zeit = _wachstum(lambda: lauf(1000), lambda: lauf(8000), 8, 2.0)
    assert wachstum < 2.0, f"analysiere_text ({form}) wächst um {wachstum:.2f} x linear ({zeit:.3f} s)"


def test_gt02_grenze_deckt_jedes_kompositum_der_wissensbasis():
    """Jeder Teil eines Kompositums ist ein Allerweltswort der Wissensbasis (Vergleichsform, dazu eine Beugungsendung):
    bis zur doppelten Länge des längsten Eintrags bleibt das Ergebnis dasselbe wie ohne Grenze."""
    laengste = max(len(k) for k in wissen.index("allerweltswoerter_gross")._ganz)
    endung = max(len(e) for e in wissen._ENDUNGEN)
    assert 2 * (laengste + endung) <= namen._KOMPOSITUM_MAX_LAENGE, (laengste, endung)


@pytest.mark.parametrize("wort", ["Schadenkatalog", "Zahlungsplankopie", "Kundenkontoauszug"])
def test_gt02_kompositum_aus_allerweltswoertern_bleibt_sachwort(wort, monkeypatch):
    """Gegenprobe: ein gewöhnliches Kompositum zweier Allerweltswörter ist weiter kein Name – und zwar über die
    Kompositumsprüfung (ohne sie wäre es keins)."""
    assert namen._ist_sachwort(wort)
    monkeypatch.setattr(namen, "_KOMPOSITUM_MAX_LAENGE", 0)
    assert not namen._ist_sachwort(wort)


def test_gt02_ueberlanges_wort_bleibt_namenskandidat():
    """Länger als die Grenze (weiche Trennstriche fallen beim Normalisieren weg): kein Sachwort mehr, also weiter ein
    möglicher Name – die schützende Richtung."""
    wort = "Schaden" + "­" * 120 + "katalog"
    assert len(wort) > namen._KOMPOSITUM_MAX_LAENGE
    assert not namen._ist_sachwort(wort)


# ----------------------------------------------------------------------
# GT-03: personenkontext.organ_spannen – Zellenanfang je Etikett nur bis zum vorigen Etikett, Suchen nach dem
# Zellenende gemerkt (_ZeilenSuche), Ziffer/@// in der Zelle vorab (vorher je Etikett die ganze Zeile)
# ----------------------------------------------------------------------
_ORGAN_FORMEN = {
    "vorstand": ("Muster AG\n\n", "Vorstand: ", " HRB 12345"),
    "geschaeftsfuehrung": ("Muster AG\n\n", "Geschäftsführung: ", " HRB 12345"),
    "vorstand_namen": ("Muster AG\n\n", "Vorstand: Huber, ", " HRB 12345"),
    "geschaeftsfuehrung_namen": ("Muster AG\n\nAmtsgericht München HRB 12345\n", "Geschäftsführung: Anna Huber · ", ""),
    "vorstand_url": ("Muster AG\n\n", "Vorstand://x, ", " HRB 12345"),
}


@pytest.mark.parametrize("form", sorted(_ORGAN_FORMEN))
def test_gt03_organ_spannen_viele_etiketten_waechst_linear(form):
    """8 000 gegen 64 000 Zeichen Organ-Etiketten in einer Zeile des Pflichtangaben-Blocks (e0344a6: „Vorstand: “ 14 s)."""
    kopf, baustein, fuss = _ORGAN_FORMEN[form]
    klein, gross = kopf + _zeile(baustein, 8000) + fuss, kopf + _zeile(baustein, 64000) + fuss
    wachstum, _, zeit = _wachstum(lambda: personenkontext.organ_spannen(klein),
                                  lambda: personenkontext.organ_spannen(gross), 8, 2.0)
    assert wachstum < 2.0, f"organ_spannen ({form}) wächst um {wachstum:.2f} x linear ({zeit:.3f} s)"


def _organ_spannen_einzeln(text, seite=None, textmodell=False):
    """Der bisherige Ablauf: je Etikett der Zellenanfang von der Zeile an, die Zelle ohne gemerkte Suchen."""
    pk = personenkontext
    if not pk.ORGAN_ETIKETT_RE.search(text or ""):
        return []
    bloecke = pk._organ_bloecke_text(text) if (seite is None or textmodell) else pk._organ_bloecke_pdf(text, seite)
    aus = []
    for block in bloecke:
        if not any(pk.ORGAN_ETIKETT_RE.search(text, zs, ze) for reihe in block for zs, ze in reihe) \
                or pk._organ_block_fremd(text, block):
            continue
        for k, reihe in enumerate(block):
            if not any(pk._PFLICHTANGABE_RE.search(text, zs, ze) for r in block[max(0, k - 1):k + 2] for zs, ze in r):
                continue
            for zs, ze in reihe:
                for m in pk.ORGAN_ETIKETT_RE.finditer(text, zs, ze):
                    if text[pk._organ_zellen_anfang(text, zs, m.start()):m.start()].strip():
                        continue
                    spanne = pk._organ_aufzaehlung(text, m.end(), ze)
                    if spanne:
                        aus.append(spanne)
    return sorted(set(aus))


_ORGAN_TEILE = ["Vorstand:", "Geschäftsführer:", "Geschäftsführung:", "Aufsichtsrat:", "Vorsitzender des Aufsichtsrats:",
                "Geschäftsführerin (Sprecherin):", "Vorstand ( ):", "HRB 12345", "Amtsgericht München", "USt-IdNr. DE1",
                "Sitz der Gesellschaft: Bonn", "Dr. Anna Huber", "Max Bauer", "Huber", "Prof. Dr. h. c. Uwe Linke",
                "[PERSON A]", "[12/3]", ",", ", ", " · ", "\t", ";", " - ", " : ", "- ", " ", " ", "//", "://", " und ",
                "Prokurist", "Ansprechpartner:", "Telefon: 089 1234", "Firma:", "Herr", "arbeitsunfähig", "(stellv.)",
                "(", ")", "z. Hd.", "Mit freundlichen Grüßen", "123", "e.K.", "bittet um Rückruf.", "@", "§ 5"]


_ORGAN_TEILE_SAUBER = ["Vorstand:", "Geschäftsführer:", "Aufsichtsrat:", "Vorsitzender des Aufsichtsrats:",
                       "HRB 12345", "Amtsgericht München", "Dr. Anna Huber", "Max Bauer", "Huber", "[PERSON A]", ", ",
                       " · ", " - ", "Prokurist", "Muster AG"]


def _organ_zufallstext(r):
    def zeile():
        teile = _ORGAN_TEILE_SAUBER if r.random() < 0.5 else _ORGAN_TEILE
        return "".join(r.choice(teile) + r.choice(["", " ", " ", ", ", " · ", "\t"]) for _ in range(r.randint(1, 9)))
    return "\n\n".join("\n".join(zeile() for _ in range(r.randint(1, 7))) for _ in range(r.randint(2, 4)))


def test_gt03_organ_spannen_gleich_wie_je_etikett(monkeypatch):
    """Gleichheit auf 3 000 Zufallstexten (Textmodell) und 600 Zufallsseiten (Lage): gemerkte Suchen und Zellenanfang
    ab dem vorigen Etikett ergeben dieselben Spannen wie je Etikett von vorn (Nachweis über texte_n9.jsonl und 250 000
    Zufallseingaben gegen e0344a6: Bericht des Nachtrags)."""
    from types import SimpleNamespace as NS
    r = random.Random(4711)
    faelle = [(_organ_zufallstext(r), None) for _ in range(3000)]
    for _ in range(600):
        text = _organ_zufallstext(r).replace("\n\n", "\n")
        zeilen, pos, y = [], 0, r.choice([700.0, 760.0, 30.0])
        for z in text.split("\n"):
            y += r.choice([0.0, 10.0, 12.0, 25.0])
            zeilen.append(NS(rect=NS(x0=40.0, y0=y, x1=240.0, y1=y + 9.0), start=pos, ende=pos + len(z)))
            pos += len(z) + 1
        faelle.append((text, NS(rect=NS(y0=0.0, y1=842.0), zeilen=zeilen)))
    neu = [personenkontext.organ_spannen(t, seite=s) for t, s in faelle]
    # Vergleich ohne den Vorabweg für Ziffern (er darf nur verkürzen, nie ändern)
    monkeypatch.setattr(personenkontext, "_ORGAN_ZELLE_STOERT_RE", re.compile(r"(?!)"))
    alt = [_organ_spannen_einzeln(t, seite=s) for t, s in faelle]
    assert sum(1 for x in neu if x) >= 300                       # die Zufallstexte treffen die Regel
    assert neu == alt


def test_gt03_zeilensuche_wie_search():
    """_ZeilenSuche liefert für wachsende Anfänge genau re.search bzw. str.find."""
    r = random.Random(77)
    regeln = [personenkontext._PFLICHTANGABE_RE, personenkontext._ORGAN_ETIKETT_ALLG_RE,
              personenkontext._ORGAN_TRENNER_OCR_RE]
    for _ in range(400):
        text = "".join(r.choice(["Vorstand: ", "HRB 1", " - ", "Huber, ", "x", "\t", "://", "Sitz der Gesellschaft "])
                       for _ in range(r.randint(1, 30)))
        suche = personenkontext._ZeilenSuche(text)
        start = 0
        while start < len(text):
            ende = r.choice([len(text), r.randint(start, len(text))])
            for regel in regeln:
                m, ref = suche.suche(regel, start, ende), regel.search(text, start, ende)
                assert (m and m.span()) == (ref and ref.span())
            for zeichen in "\t·;":
                assert suche.finde(zeichen, start, ende) == text.find(zeichen, start, ende)
            start += r.randint(1, 6)


# ----------------------------------------------------------------------
# GT-04: restrisiko._PROZENT_RE mit (?<!\d) – dieselben Masken, lineare Laufzeit auf langen Ziffernketten
# ----------------------------------------------------------------------
@pytest.mark.parametrize("vorsatz", ["", "Kundennummer "])
def test_gt04_ziffernkette_waechst_linear(vorsatz):
    """pruefe_text auf 8 000 gegen 64 000 Ziffern (e0344a6: 1,3 s gegen 76 s); die Kette bleibt gemeldet."""
    r = random.Random(77)
    klein = vorsatz + "".join(r.choices("0123456789", k=8000))
    gross = vorsatz + "".join(r.choices("0123456789", k=64000))
    wachstum, _, zeit = _wachstum(lambda: pruefe_text(klein), lambda: pruefe_text(gross), 8, 2.0)
    assert wachstum < 2.0, f"pruefe_text (Ziffernkette) wächst um {wachstum:.2f} x linear ({zeit:.3f} s)"
    assert pruefe_text(gross)


def test_gt04_prozentmaske_wie_ohne_rueckschau(monkeypatch):
    """Gleichheit der ganzen Maske (_maske) auf 20 000 Zufallszeilen mit dem Muster ohne Rückschau (Nachweis mit
    250 000 Zeilen: Bericht des Nachtrags)."""
    alt = re.compile(r"\d+(?:,\d+)?\s?%")
    neu = restrisiko._PROZENT_RE
    p = restrisiko._Seitenpruefung(seitenmodell.dokument_aus_text("Probe").seiten[0],
                                   restrisiko._Wissen(restrisiko._wissen_laden()))
    zeichen = list("0123456789,% \t.x%%,,") + ["§ ", "Uhr", ":", "/", "-", "1990-1991", "12.03.2001", "1.234,56", "a"]
    r = random.Random(1311)
    treffer = 0
    for _ in range(20000):
        s = "".join(r.choice(zeichen) for _ in range(r.randint(1, 50)))
        monkeypatch.setattr(restrisiko, "_PROZENT_RE", alt)
        m_alt, sp_alt = p._maske(s), [m.span() for m in alt.finditer(s)]
        monkeypatch.setattr(restrisiko, "_PROZENT_RE", neu)
        assert p._maske(s) == m_alt, repr(s)
        assert [m.span() for m in neu.finditer(s)] == sp_alt, repr(s)
        assert bool(neu.fullmatch(s)) == bool(alt.fullmatch(s)), repr(s)
        treffer += bool(sp_alt)
    assert treffer > 5000


# ----------------------------------------------------------------------
# GT-05: führende Anreden/Titel in struktur.namen_spanne – Sprungziel je Stelle gemerkt (vorher je Anrede einer langen
# Folge bis zum Zeilenende)
# ----------------------------------------------------------------------
@pytest.mark.parametrize("baustein", ["Frau ", "Herrn ", "Frau Dr. "])
def test_gt05_anreden_in_einer_zeile_wachsen_linear(baustein):
    """analysiere_text auf 2 500 gegen 20 000 Zeichen Anreden in einer Zeile (e0344a6: „Frau “ 0,23 s gegen 10,1 s)."""
    klein, gross = _zeile(baustein, 2500), _zeile(baustein, 20000)
    wachstum, _, zeit = _wachstum(lambda: _funde(klein), lambda: _funde(gross), 8, 2.0)
    assert wachstum < 2.0, f"analysiere_text ({baustein!r}) wächst um {wachstum:.2f} x linear ({zeit:.3f} s)"


_ANREDE_WOERTER = ["Frau", "Herr", "Herrn", "Fr.", "Hr.", "Dr.", "Prof.", "Dipl.-Ing.", "med.", "Dr.-Ing.", "Graf",
                   "Freiherr", "von", "van", "der", "de", "Anna", "Weber", "Müller", "Lukas", "Maier", "Freitag",
                   "Juni", "AG", "Apotheke", "und", "Kunde", "A.", "PHV", "al-Hassan", "Müller.", "Ernst", "Notar"]


def test_gt05_namen_spanne_gleich_mit_und_ohne_merkliste():
    """Gleichheit auf 4 000 Zufallsfolgen, Aufrufe in zufälliger Reihenfolge mit zufälligen Grenzen: das gemerkte
    Sprungziel ergibt dieselbe Spanne wie ein Aufruf mit leerer Merkliste (Nachweis mit 2,25 Mio. Aufrufen über
    texte_n9.jsonl und Zufallsfolgen gegen e0344a6: Bericht des Nachtrags)."""
    r = random.Random(5150)
    for _ in range(4000):
        text = "".join(r.choice(_ANREDE_WOERTER) + r.choice([" ", " ", " ", ", ", "  ", "\t", ". "])
                       for _ in range(r.randint(1, 14)))
        starts = [m.start() for m in re.finditer(r"\S+", text)]
        for _ in range(r.randint(1, 10)):
            p = r.choice(starts)
            g = r.choice([len(text), r.randint(p, len(text))])
            komma, kalender = r.random() < 0.5, r.random() < 0.5
            gemerkt = struktur.namen_spanne(text, p, g, komma=komma, kalender=kalender)
            struktur._ANREDE_SPRUNG.merk = None
            frisch = struktur.namen_spanne(text, p, g, komma=komma, kalender=kalender)
            assert gemerkt == frisch, (text, p, g)


@pytest.mark.parametrize("text, name", [
    ("Sehr geehrte Frau Frau Dr. Weber,", "Weber"),
    ("Herrn Prof. Dr. Dr. h. c. Dipl.-Ing. Maximilian Quarnstedt", "Quarnstedt"),
    ("Sehr geehrter Herr Herr Herr Kranawetter,", "Kranawetter"),
])
def test_gt05_name_hinter_langer_anredefolge_bleibt_geschwaerzt(text, name):
    """Abwandlungen: hinter mehreren Anreden und Titeln steht der Name – er bleibt geschwärzt (keine Grenze für die
    Zahl der übersprungenen Anreden, nur das Sprungziel ist gemerkt)."""
    assert _zustand(text, name) == "weg"


# ----------------------------------------------------------------------
# NB-PLATZHALTER: restrisiko._platzhalter_bruchstueck – Großschreibung am Originalwort, in Versalien nur Anfänge ganzer
# Platzhaltertexte (vorher übergingen „Ortmann“, „Steuernagel“, „FINK“ … die Namensregeln der Selbstkontrolle)
# ----------------------------------------------------------------------
@pytest.mark.parametrize("name", ["Ortmann", "Steuernagel", "Finke", "Ibanez", "Personnaz", "Datumer", "Plzak",
                                  "ORTMANN", "FINK", "STEUERNAGEL"])
@pytest.mark.parametrize("form", ["Sehr geehrter Herr {n},\nvielen Dank für Ihre Nachricht.",
                                  "Versicherungsnehmer: Anna {n}", "Wir haben mit Herrn Peter {n} telefoniert."])
def test_nb_platzhalter_name_mit_platzhalterwort_am_anfang_wird_gemeldet(name, form):
    text = form.format(n=name)
    assert any(name in v.text for v in pruefe_text(text)), [(v.text, v.grund) for v in pruefe_text(text)]


@pytest.mark.parametrize("wort", ["Ortmann", "Steuernagel", "Finke", "Ibanez", "Personnaz", "Telefonica", "Pers",
                                  "ORTMANN", "FINK", "FINKE", "IBANEZ", "STEUERNUMMER", "ORTE"])
def test_nb_platzhalter_kein_bruchstueck(wort):
    assert not restrisiko._platzhalter_bruchstueck(wort)


@pytest.mark.parametrize("wort", ["PERS", "PERSON", "PERSONA", "PERSONAJ", "PERSONB]", "PERSON27", "FAMILIEC", "ORT",
                                  "ORTI", "ORTI]", "[PLZ", "PLZORT", "STEUER-ID", "VERTRAGS-NR", "GEB-DATUM",
                                  "TELEFON]", "IBAN", "E-MAIL", "KV-NR", "GESCHWÄRZT", "(PERSON"])
def test_nb_platzhalter_echte_bruchstuecke_bleiben(wort):
    """Gegenprobe: was die Texterkennung aus einem Platzhalter liest, ist weiter ein Bruchstück."""
    assert restrisiko._platzhalter_bruchstueck(wort)


@pytest.mark.parametrize("wort", ["ORTMANN", "FINK", "STEUERNUMMER", "PERSONENDATEN"])
def test_nb_platzhalter_weite_lesart_fuer_blockende(wort):
    """Wo ein Bruchstück eine Prüfung auslöst (Ende eines Organisationsblocks), bleibt die bisherige weite Lesart."""
    assert restrisiko._platzhalter_bruchstueck(wort, weit=True)


@pytest.mark.parametrize("text", ["Versicherungsnehmer: [PERSON A]\nPERSONA hat unterschrieben.",
                                  "Wohnort: [PLZ ORT]\nORTI", "Herr [PERSON B] ist versichert."])
def test_nb_platzhalter_bruchstuecke_ohne_meldung(text):
    """Gegenprobe (nicht geheim): Platzhalter und ihre Bruchstücke lösen keine Namensmeldung aus."""
    assert not [v for v in pruefe_text(text) if any(w in v.text for w in ("PERSONA", "ORTI", "PERSON B"))]


# ----------------------------------------------------------------------
# NB-BOARD-NUSSBAUM: Marken-/Familienname in einer Etikettzeile hinter einer Inhaber-/Organliste (Differenztext 2883)
# – auf 4925503 geschwärzt, auf dad88a5 frei; seit dem Strang Organe (zweite Lesart der Personenliste) geschwärzt
# ----------------------------------------------------------------------
_T2883 = ("Inhaltsversicherung Betrieb – Werkstatt und Lager\nInhaber: Florian Tiefenthaler e.K.\n"
          "Maschinen: CNC-Fräse DMG Mori CMX 600 V, Baujahr 2016\n"
          "Kompressor Kaeser ASK 28, Hebebühne Nussbaum Smart Lift 2.30\n"
          "Versicherungssumme Inhalt 450.000 EUR, Betriebsunterbrechung 12 Monate")


@pytest.mark.parametrize("text, wert", [
    (_T2883, "Nussbaum"),
    (_T2883, "Tiefenthaler"),
    ("Inhaber: Florian Tiefenthaler e.K.\nMaschinen: Hebebühne Nussbaum Smart Lift 2.30", "Nussbaum"),
    ("Inhaber: Florian Tiefenthaler e.K.\nGeräte: Gabelstapler Linde H25, Hebebühne Nussbaum", "Nussbaum"),
    ("Geschäftsführer: Max Bauer\nAusstattung: Hebebühne Nussbaum, Kompressor Kaeser", "Nussbaum"),
    ("Vertreten durch: Josef Brunner\nWerkzeuge: Bohrhammer Hilti TE 30, Hebebühne Nussbaum", "Nussbaum"),
])
def test_nb_board_nussbaum_hinter_personenliste_nie_frei(text, wert):
    """Nussbaum ist auch ein Familienname (nachnamen_mehrdeutig): hinter einer Personenliste nie frei."""
    assert _zustand(text, wert) != "frei"


@pytest.mark.parametrize("text", [
    "Maschinen: Hebebühne Nussbaum Smart Lift 2.30, Kompressor Kaeser ASK 28",
    "Inventar der Werkstatt\nHebebühne Nussbaum Smart Lift 2.30\nKompressor Kaeser ASK 28",
])
def test_nb_board_nussbaum_ohne_personenliste_nicht_geschwaerzt(text):
    """Gegenprobe (nicht geheim): ohne Personenliste davor bleibt die Marke stehen (höchstens gemeldet)."""
    assert _zustand(text, "Nussbaum") != "weg"
