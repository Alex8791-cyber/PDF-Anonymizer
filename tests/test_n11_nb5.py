"""Nachbesserung 11, Runde 5: Torverletzungen V-TW5-01..03 (Stand 512dcdf) – Regeln mit Abwandlungen und Gegenproben.

- V-TW5-01 (KI-Gesundheitssatz): ein klein geschriebenes Wort des Wortschatzes an der Namensstelle („lustig hat seit
  …“, „rief munter wegen …“) ist kein Beleg mehr – lesbar bleibt nur ein Wort mit positivem Wortartbeweis
  (geschlossene Klasse, Gesundheits- oder Zeitwort, Verb an der Verbstelle, Beiwort vor dem Hauptwort …).
- V-TW5-02 (Weitergabe): ein Wort der Namens-Stoppliste an der Nachnamensstelle eines mehrteiligen Namensfunds
  („Kollegin Halter“) ist Namensbestandteil und wird an seinen übrigen Stellen weitergegeben.
- V-TW5-03 (G1): eine persönliche E-Mail-Adresse und ein Wort, das nicht positiv kein Name ist („Feuchtl“ im
  Betreff), belegen eine Person – ein Code in Klammern („(J45)“) wird dann geschwärzt statt angeboten.
Die KI-Ende-zu-Ende-Fälle (Nachbau des Modells) stehen in tests/test_n11_nb3_int.py. Alle Namen, Adressen und
Nummern sind frei erfunden."""
import re

import pytest

from anonymisierer import analyse, auftrag
from anonymisierer.analyse import analysiere_text
from anonymisierer.detektoren import ki_zweitpruefung as kd
from anonymisierer.detektoren import wissen_kontext as wk

AKT = set(auftrag.standard_kategorien())


def _gesperrt(satz):
    woerter = satz.split()
    return {woerter[i].strip(".,:;") for i, _art in kd.gesundheit_sperrwoerter(satz, kd.ein_satz(satz))}


def _zustand(text, wert, profil="hoch", kategorien=None):
    """„geschwaerzt“ (jedes Vorkommen in einer angehakten Stelle), „angeboten“ oder „frei“ (das schlechteste zählt)."""
    funde = analysiere_text(text, AKT if kategorien is None else kategorien, [], [], profil=profil)
    stellen = [(st["start"], st["ende"], st.get("an", True)) for f in funde for st in f["stellen"] if "start" in st]
    zustaende = set()
    for m in re.finditer(r"(?<!\w)" + re.escape(wert) + r"(?!\w)", text):
        a, b = m.start(), m.end()
        if any(s <= a and b <= e and an for s, e, an in stellen):
            zustaende.add("geschwaerzt")
        elif any(s <= a and b <= e for s, e, _an in stellen):
            zustaende.add("angeboten")
        else:
            zustaende.add("frei")
    assert zustaende, (wert, text)
    return next(z for z in ("frei", "angeboten", "geschwaerzt") if z in zustaende)


# ----------------------------------------------------------------------
# V-TW5-01: klein geschriebener Familienname aus dem Wortschatz im KI-Gesundheitssatz
# ----------------------------------------------------------------------
_RAHMEN_B = [   # Satzrahmen der Torwart-Proben T5K-B/B2 (512dcdf: Wort nur angeboten, dad88a5: weg)
    "Laut Notiz vom Montag hat {n} seit dem Sturz auf der Treppe starke Schmerzen im linken Knie.",
    "Die Hausärztin teilte mit, {n} leidet nach dem Unfall an Schwindel und starken Kopfschmerzen.",
    "Nach Auskunft der Tochter muss {n} wegen der Rückenschmerzen noch sechs Wochen zur Physiotherapie.",
    "Weil {n} seit Mai an Migräne leidet, wurde die Arbeitsunfähigkeit um zwei Wochen verlängert.",
    "Im Gespräch erklärte {n}, die Schmerzen im Handgelenk hätten nach der Operation nicht nachgelassen.",
    "Ob {n} nach dem Bandscheibenvorfall wieder arbeiten kann, klärt das Gutachten bis Ende Juni.",
    "Bei {n} wurde nach dem Sturz eine Prellung der Schulter und eine Gehirnerschütterung festgestellt.",
    "Obwohl {n} seit Wochen Tabletten gegen die Schmerzen nimmt, bleibt die Entzündung im Knie bestehen.",
    "Auch {n} berichtet von anhaltenden Kopfschmerzen seit dem Auffahrunfall im März.",
    "Seit dem Sturz klagt {n} über Schmerzen im Rücken und kann nachts kaum schlafen.",
    "Krank gemeldet sind derzeit Herr Wimbauer, {n} und Frau Gstettner wegen einer Grippe.",
]
# Abwandlungen: andere Stellungen (Satzanfang, hinter Verb, Aufzählung mit Anrede, Objekt am Satzende)
_RAHMEN_NEU = [
    "Laut Bericht ist {n} seit Montag krankgeschrieben.",
    "Gestern rief {n} wegen der Migräne bei uns an.",
    "{n} hat seit dem Unfall starke Rückenschmerzen.",
    "Herr Wimbauer und {n} sind wegen einer Grippe krankgeschrieben.",
    "Die Tabletten gegen die Migräne nimmt {n} seit März.",
    "Die Ärztin hat {n} wegen der Bronchitis krankgeschrieben.",
]
_WOERTER = ["lustig", "munter", "heiter", "ledig", "laut", "wichtig", "selig", "froh", "streng", "treu", "sauber",
            "nett", "kalt", "still"]


@pytest.mark.parametrize("rahmen", _RAHMEN_B + _RAHMEN_NEU)
@pytest.mark.parametrize("wort", _WOERTER[::3])
def test_tw5_01_kleinwort_an_namensstelle_gesperrt(rahmen, wort):
    satz = rahmen.format(n=wort)
    assert wort in _gesperrt(satz), (satz, _gesperrt(satz))


@pytest.mark.parametrize("wort", _WOERTER)
def test_tw5_01_jedes_wort_im_ersten_rahmen_gesperrt(wort):
    satz = _RAHMEN_B[0].format(n=wort)
    assert wort in _gesperrt(satz), (satz, _gesperrt(satz))


@pytest.mark.parametrize("satz, offen, gesperrt", [
    # Gegenproben ohne Geheimnis: Verb an der Verbstelle, Präposition, Zeit- und Gesundheitswörter bleiben lesbar
    ("Am Dienstag zog ein Hagelschauer über den Ort; das Carportdach ist eingedrückt.",
     ["Am", "Dienstag", "zog", "ein", "Hagelschauer", "über", "den", "Ort", "das", "Carportdach", "ist", "eingedrückt"],
     []),
    ("Seit dem Sturz klagt die Kundin über Schmerzen im Rücken.", ["Seit", "dem", "Sturz", "klagt", "über", "im",
                                                                    "Rücken"], []),
    ("Die Kopfschmerzen bestehen trotz Behandlung seit dem Winter unverändert.",
     ["Die", "Kopfschmerzen", "bestehen", "trotz", "seit", "dem"], []),
    ("Gestern rief munter wegen der Migräne bei uns an.", ["Gestern", "rief", "wegen", "der", "Migräne", "bei", "uns",
                                                           "an"], ["munter"]),
])
def test_tw5_01_gegenprobe_verb_und_sachwoerter_lesbar(satz, offen, gesperrt):
    sperr = _gesperrt(satz)
    for w in offen:
        assert w not in sperr, (satz, w, sperr)
    for w in gesperrt:
        assert w in sperr, (satz, w, sperr)


# ----------------------------------------------------------------------
# V-TW5-02: Stoppwort an der Nachnamensstelle eines mehrteiligen Namensfunds
# ----------------------------------------------------------------------
@pytest.mark.parametrize("name, teil", [
    ("Kollegin Halter", "Halter"), ("Kollege Fahrer", "Fahrer"), ("Anna Fahrer", "Fahrer"),
    ("Nachbarin Zeuge", "Zeuge"), ("Kollegin Mieter", "Mieter"), ("Paul Kunde", "Kunde"), ("Halter, Anna", "Halter"),
])
def test_tw5_02_stoppwort_als_nachname_ist_bestandteil(name, teil):
    assert teil in analyse._bestandteile(name), analyse._bestandteile(name)


@pytest.mark.parametrize("name, kein_teil", [
    # Gegenproben: das Rollenwort vorn bleibt kein Bestandteil; der Bindestrich-Teil bleibt ausgeschlossen
    ("Kollegin Halter", "Kollegin"), ("Kollege Fahrer", "Kollege"), ("Kollegin Halter-Morgen", "Halter"),
])
def test_tw5_02_gegenprobe_rollenwort_kein_bestandteil(name, kein_teil):
    assert kein_teil not in analyse._bestandteile(name), analyse._bestandteile(name)


# Generator-Klasse ST: Namensfund des Modells aus Rollenwort (Beruf, Personen-Etikett, Anrede) und Listenwort – das
# letzte Wort steht an der Nachnamensstelle (Ende zu Ende mit dem KI-Nachbau: tests/test_n11_nb3_int.py)
@pytest.mark.parametrize("wert, wort", [
    ("Monteurin Finanzamt", "finanzamt"), ("Nachbar Notar", "notar"), ("Monteurin Kindergeld", "kindergeld"),
    ("Elektriker Jobcenter", "jobcenter"), ("Mieterin Landgericht", "landgericht"), ("Kunde Halter", "halter"),
    ("Hausmeister Steuerberater", "steuerberater"), ("Herr Notar", "notar"), ("„Monteurin Finanzamt“", "finanzamt"),
])
def test_tw5_st_nachnamensstelle_hinter_rollenwort(wert, wort):
    assert kd.nachnamensstelle("name", wert) == frozenset({wort})


@pytest.mark.parametrize("art, wert", [
    # Gegenproben: kein Name an der Stelle (Kürzel, reine Anrede, Rechtsform, Währung, klein), kein Rollenwort davor
    # oder ein Satzzeichen dazwischen, ein einzelnes Wort, keine Namensart
    ("name", "Herr Dr."), ("name", "Herr Frau"), ("name", "Kundin Müller GmbH"), ("name", "Nachbar EUR"),
    ("name", "Monteurin finanzamt"), ("name", "Nachbar, Notar"), ("name", "Monteurin. Finanzamt"),
    ("name", "Finanzamt"), ("name", "Max Finanzamt"), ("name", "Kunde Nr."), ("gesundheit", "Monteurin Finanzamt"),
    ("anschrift", "Nachbar Notar"),
])
def test_tw5_st_gegenprobe_keine_nachnamensstelle(art, wert):
    assert kd.nachnamensstelle(art, wert) == frozenset()


# ----------------------------------------------------------------------
# V-TW5-03: Person nur über E-Mail-Adresse oder ein Namenswort ohne Auslöser
# ----------------------------------------------------------------------
@pytest.mark.parametrize("adresse, funktion", [
    ("info@firma-beispiel.de", True), ("schaden@versicherung-beispiel.de", True),
    ("kundenservice.kfz@beispiel.de", True), ("no-reply@beispiel.de", True), ("service24@beispiel.de", True),
    ("a.wimbauer@posteo.de", False), ("wimbauer84@beispiel.de", False), ("info.wimbauer@beispiel.de", False),
    ("anna_wimbauer@beispiel.de", False), ("feuchtl@beispiel.de", False),
])
def test_tw5_03_funktionspostfach_nur_mit_beleg(adresse, funktion):
    assert analyse._funktionspostfach(adresse) is funktion


_KONTEXT = {   # Code-Sätze der Torwart-Proben T5G (proben_gu_tw5.py)
    "J45": "Der Raum (J45) im Erdgeschoss wurde nach dem Wasserschaden getrocknet.",
    "G01": "Für den Heizkessel (G01) gilt der Tarif Komfort.",
    "L40": "Das Ersatzteil Pumpe (L40) ist bestellt und wird am Freitag geliefert.",
    "A74": "Bitte senden Sie uns das Formular (A74) unterschrieben zurück.",
    "N18": "Die Reparatur am Garagentor (N18) ist abgeschlossen.",
}
_PERSONENWEGE = [
    "Betreff: Schadenmeldung Feuchtl, Vertrag 4711",               # T5G-betreff (Verletzung)
    "Ihre Nachricht von a.wimbauer@posteo.de",                      # T5G-email (Verletzung)
    "Ihre Nachricht von wimbauer84@beispiel.de",
    "Von: anna_wimbauer@beispiel.de",
    "Unterlagen von Feuchtl erhalten.",
    "Vorgang Feuchtl",
    "Feuchtl",
    "BETREFF: SCHADEN FEUCHTL",
    "Rückruf Hasenöhrl bis Freitag.",
]


@pytest.mark.parametrize("vor", _PERSONENWEGE)
@pytest.mark.parametrize("code", sorted(_KONTEXT))
def test_tw5_03_code_bei_person_ohne_ausloeser_geschwaerzt(vor, code):
    text = vor + "\n" + _KONTEXT[code]
    assert _zustand(text, code) == "geschwaerzt", text


@pytest.mark.parametrize("vor", [
    # Gegenproben ohne Person: Funktionspostfach, Preisliste, Tarifblatt, ohne Kopf – Ausnahme Nr. 2 (angeboten)
    "Ihre Nachricht an schaden@versicherung-beispiel.de",
    "Preisliste Ersatzteile 2027",
    "Tarifblatt Haushalt Komfort",
    "",
])
@pytest.mark.parametrize("code", ["J45", "G01", "N18"])
def test_tw5_03_gegenprobe_ohne_person_angeboten(vor, code):
    text = (vor + "\n" if vor else "") + _KONTEXT[code]
    assert _zustand(text, code) == "angeboten", text
    assert _zustand(text, code, "maximal") == "geschwaerzt", text


@pytest.mark.parametrize("text", [
    "Betreff: Schadenmeldung Feuchtl, Vertrag 4711", "Unterlagen von Feuchtl erhalten.", "Vorgang Feuchtl",
    "Feuchtl", "FEUCHTL", "Mit freundlichen Grüßen\nGstettner",
    # Name der Wissensbasis außerhalb der Sachstelle, auch wenn das Wort zugleich ein Hauptwort ist (P3)
    "Kratzer an der Heckklappe", "Sturm hat angerufen.", "Rückfrage bei Mercedes", "Ende hat angerufen.",
    "Krebs hat angerufen.", "Kowalczyk wurde informiert.",
])
def test_tw5_03_namenswort_ohne_ausloeser(text):
    assert wk.namenswort_im_text(text), text


@pytest.mark.parametrize("text", [
    # Gegenproben: jedes großgeschriebene Wort positiv kein Name (Hauptwort, Zusammensetzung, Satzbau, Stelle)
    "Preisliste Ersatzteile 2027\nAlle Preise inklusive Montage.",
    "Tarifblatt Haushalt Komfort\nStand 01.01.2027",
    "Am Freitag kommt der Techniker.",                       # Sachstelle „am“
    "Das Ersatzteil ist bestellt.",                          # Artikel vor belegtem Hauptwort („Das“ auch Name)
    "An die Schadenabteilung",                               # Präposition vor Artikel
    "Die Rechnung folgt Ende Juni.",                         # Zeitstelle
    "Ihr Tarif DentaKomfort erstattet Implantate.",          # Tarifname
    "Die Feuchtl GmbH hat den Schaden gemeldet.",            # Rechtsform dahinter (juristische Person)
    "Gestohlen wurde ein Fernseher.",                        # Partizip vor Hilfsverb am Satzanfang
    "Viele Grüße",                                           # Grußformel
    "Bitte senden Sie uns das Formular.",                    # Funktionswort am Satzanfang, Aufforderung
    "Allgemeine Versicherungsbedingungen",                   # Beiwort vor belegtem Hauptwort
    "Ausgeschlossen sind Leiden wie Krebs, Herzinfarkt und Schlaganfall.",   # Aufzählung von Gesundheitswörtern
    "Die Kfz-Schaden-Hotline ist rund um die Uhr erreichbar.",              # jeder Teil belegt
    "Fahrzeug: BMW 320d Touring (G21), Erstzulassung 03/2021",               # Versalien-Kürzel, Ziffern
])
def test_tw5_03_gegenprobe_kein_namenswort(text):
    assert not wk.namenswort_im_text(text), text


@pytest.mark.parametrize("text, beleg", [
    # dieselben Wörter ohne ihren Beleg: an anderer Stelle bleibt das Wort ein möglicher Name
    ("Freitag kommt der Techniker.", "Sachstelle"),
    ("Rückfrage bei Ende.", "Zeitstelle"),
    ("Rückfrage bei Feuchtl.", "Rechtsform"),
    ("Die Huber GmbH hat den Schaden gemeldet.", "Rechtsform hinter einem Namen der Wissensbasis"),
    ("Rückfrage bei DentaKomfort.", "Tarif"),
    ("Krebs und Sturm haben angerufen.", "Aufzählung ohne zweites Gesundheitswort"),
])
def test_tw5_03_gegenprobe_beleg_nur_an_seiner_stelle(text, beleg):
    assert wk.namenswort_im_text(text), (text, beleg)


# Rubrik einer Aufstellung (Beifang der vollen Suite: Tarifübersicht „Zahn: Zahnbehandlung 100 %, …“ – „Zahn“ ist auch
# Familienname der Wissensbasis): allein am Zeilenanfang vor Doppelpunkt und einer belegten Zusammensetzung mit dem
# Wort als Bestimmungswort, im Rest des Satzes kein klein geschriebenes Wort außerhalb der geschlossenen Klassen
_RUBRIKEN = [
    "Zahn: Zahnbehandlung 100 %, Zahnersatz 75 % (Tarif A) bzw. 60 % (Tarif B).",
    "Herz: Herzkatheter 100 %, Herzschrittmacher 80 %.",
    "- Brand: Brandschaden 100 %, Brandschutz und Löschwasser 80 %.",
    "• Sturm: Sturmschaden bis 5000 EUR.",
    "Keller: Kellertür 100 %, Kellerfenster 80 %.",
    "ZAHN: Zahnbehandlung 100 %, Zahnersatz 75 %.",
    "Zahn: Zahnbehandlung 100 %\nKontrolle 80 %.",
]


@pytest.mark.parametrize("zeile", _RUBRIKEN)
def test_tw5_03_rubrik_kein_namenswort(zeile):
    wort = zeile.lstrip("-• ").split(":")[0]
    assert wk._g1_name_der_wissensbasis(wort[:1] + wort[1:].lower(), {}), wort    # sonst prüft der Fall nichts
    assert wk.namenswort_im_text(f"Leistungen\n{wort}: hat angerufen.\n"), wort
    assert not wk.namenswort_im_text(f"Leistungen im Überblick\n{zeile}\n"), zeile


@pytest.mark.parametrize("text", [
    "Leistungen\nZahn: Behandlung 100 %, Ersatz 75 %.",                    # kein Bestimmungswort der Zusammensetzung
    "Telefonnotiz\nZahn: Zahnarzttermin verschoben, bitte zurückrufen.",   # Satz mit Verb
    "Telefonnotiz\nZahn: Zahnarzttermin\nverschoben, bitte zurückrufen.",  # Verb in der klein beginnenden Folgezeile
    "Telefonnotiz\nRückfrage Zahn: Zahnersatz 75 %.",                      # nicht allein am Zeilenanfang
    "Leistungen\nZahn Zahnbehandlung 100 %, Zahnersatz 75 %.",             # ohne Doppelpunkt
    "Leistungen\nZahn: Zahn 100 %.",                                       # keine Zusammensetzung
    "Leistungen\nZahn: Zahnhuber 100 %.",                                  # Grundwort in Namensgestalt
    "Leistungen\nHerz: Herzkatheter, Keller kommt morgen.",               # Satz mit Verb und weiterem Namen
])
def test_tw5_03_gegenprobe_rubrik_nur_mit_beleg(text):
    assert wk.namenswort_im_text(text), text


_TARIF = ("Tarifvergleich private Krankenversicherung (Vollversicherung)\n"
          "Tarif A: Ambulant 100 %, Psychotherapie bis 30 Sitzungen je Jahr, Heilpraktiker 80 %.\n"
          "Tarif B: Ambulant 90 %, Physiotherapie und Logopädie 80 %, Sehhilfen bis 250 EUR.\n"
          "Stationär: Zweibettzimmer und Chefarzt in beiden Tarifen.\n"
          "{zeile}\n"
          "Beitrag Tarif A: 512,40 EUR, Tarif B: 448,90 EUR monatlich.\n")


@pytest.mark.parametrize("zeile, zustand", [
    (_RUBRIKEN[0], "angeboten"), (_RUBRIKEN[1], "angeboten"), (_RUBRIKEN[4], "angeboten"),
    # Gegenproben: dieselbe Zeile ohne Rubrikbeleg – „Zahn“ kann eine Person nennen, die Begriffe werden geschwärzt
    ("Zahn: Zahnarzttermin verschoben, bitte zurückrufen.", "geschwaerzt"),
    ("Zahn: Behandlung 100 %, Ersatz 75 %.", "geschwaerzt"),
    ("Rückfrage Zahn: Zahnersatz 75 %.", "geschwaerzt"),
])
def test_tw5_03_tarifuebersicht_rubrik_g1(zeile, zustand):
    """Tarifübersicht ohne Personendaten (Kategorie Namen aus wie in test_gui): mit Rubrik bleiben die allgemeinen
    Gesundheitsbegriffe Angebot (Ausnahme Nr. 2), ohne Rubrikbeleg werden sie geschwärzt."""
    text = _TARIF.format(zeile=zeile)
    for wort in ("Psychotherapie", "Logopädie"):
        assert _zustand(text, wort, kategorien=AKT - {"namen"}) == zustand, (zeile, wort)


def test_tw5_03_namenswort_linear(monkeypatch):
    """Ein Durchlauf, Nachschlagen je Wortform über den Zwischenspeicher: zehnmal so viel Text braucht höchstens
    zwölfmal so viele Wortschatzabfragen (quadratisch wären hundertmal so viele)."""
    zaehler = {"n": 0}
    echt = wk._wortschatz_rang

    def zaehlen(w):
        zaehler["n"] += 1
        return echt(w)

    monkeypatch.setattr(wk, "_wortschatz_rang", zaehlen)
    satz = "Die Rechnung zur Position folgt am Freitag. Das Ersatzteil ist bestellt. "
    assert not wk.namenswort_im_text(satz * 4)
    klein = zaehler["n"]
    zaehler["n"] = 0
    assert not wk.namenswort_im_text(satz * 40)
    assert zaehler["n"] <= 12 * max(klein, 1), (klein, zaehler["n"])
