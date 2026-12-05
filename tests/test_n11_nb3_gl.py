"""Nachbesserung 11, Runde 3, Strang G1/L1: Gesundheit mit Person als Grundsatz statt weiterer Einzelformen; Laufzeit
der Selbstkontrolle (nur verschärfen gegenüber daa58e4, dad88a5 und 4925503).

G1 (V-TW3-01..03; Grundsatz zu V-TW2-01..04 und V-A10-01/02)
    Ein Gesundheitsbegriff gilt nur dann als „allgemein ohne Personenbezug“ (Ausnahme Nr. 2: nur angeboten), wenn das
    Dokument NACHWEISLICH keine Person nennt:
    (1) kein Personenfund irgendeines Detektors – auch abgewählt, gemeldet oder nur angeboten, auch eine von der
        NIE-Liste freigegebene Person; ausgenommen nur Organnamen eines Unternehmens (Nr. 6 eng),
    (2) keine Anrede (Herr, Frau, Hr., Fr., Familie, Eheleute, Dr., Prof., Mr, Mrs, Ms, Mme …, jede Schreibung) vor
        einem Wort beliebiger Schrift,
    (3) kein Gruß-, Rollen- oder Personenetikett-Wort (auch „/in“, „(in)“, „-in“ und Abkürzungen) davor.
    Die Analyse stuft nur HOCH (angeboten -> geschwärzt; analyse._gesundheit_einordnen), (2) und (3) prüft das
    Rückfallnetz wissen_kontext.person_im_text. Gegenproben ohne Person (Tarifübersicht, PIB, AVB, Schulungstext,
    „Sehr geehrte Damen und Herren“, Gruppenanrede, nur die Organ-Fußzeile eines Unternehmens) bleiben Angebot; Codes in
    Klammern ohne Gesundheitsbezug (GU-07) bleiben nur ohne Person Angebot (registrierter Tausch T7); mit genannter
    Person seit Runde 4 geschwärzt (V-TW4-03).
L1 (V-T5-01)
    Die Selbstkontrolle schlägt Anfänge von Platzhaltertexten in Mengen nach und sucht die Zeile einer Stelle über die
    Zeilenanfänge des Texts: dasselbe Ergebnis wie die bisherige lineare Suche.
Alle Namen, Nummern, Beträge und Anschriften sind frei erfunden."""
import random

import pytest

from anonymisierer import analyse, auftrag, personenkontext, restrisiko
from anonymisierer.analyse import analysiere_text
from anonymisierer.detektoren import wissen_kontext as wk

AKT = set(auftrag.standard_kategorien())


# ----------------------------------------------------------------------
# Hilfsfunktionen (wie tests/test_n11_nb2.py)
# ----------------------------------------------------------------------
def _funde(text, whitelist=()):
    return analysiere_text(text, AKT, list(whitelist), [], profil="hoch")


def _zustand_in(funde, wert) -> str:
    """„geschwaerzt“ (eine angehakte Stelle enthält den Wert), „angeboten“ (nur abgewählte Stellen) oder „frei“."""
    stellen = [st.get("an", True) for f in funde for st in f["stellen"] if wert in (st.get("text") or "")]
    if any(stellen):
        return "geschwaerzt"
    return "angeboten" if stellen else "frei"


def _uebersicht(funde):
    return [(f["kategorie"], [(st.get("text"), st.get("an", True)) for st in f["stellen"]]) for f in funde]


def _pruefen(text, wert, soll, whitelist=()):
    text = text.replace("⏎", "\n")
    funde = _funde(text, whitelist)
    assert _zustand_in(funde, wert) == soll, _uebersicht(funde)


# ----------------------------------------------------------------------
# V-TW3-01..03 (Gegenproben des Torwarts, tw3_repro/texte_gesundheit3.txt) und die Reste aus tw2_repro: Person in einer
# Form, die die Einzelregeln von 5335c81 nicht abdeckten – der Gesundheitsbegriff bleibt geschwärzt wie auf dad88a5
# ----------------------------------------------------------------------
_TW3 = [
    # V-TW3-01: Wort zwischen Gruß und Anrede, „Geehrte“ ohne „Sehr“, Gruß nicht am Zeilenanfang, Versalien
    ("Hallo liebe Frau Wimbauer,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR je Kalenderjahr.", "Ergotherapie"),
    ("Guten Tag liebe Frau Wimbauer,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR je Kalenderjahr.", "Ergotherapie"),
    ("Geehrte Frau Wimbauer,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR je Kalenderjahr.", "Ergotherapie"),
    ("Re: Ihre Anfrage – Hallo Herr Kreitmair, die Physiotherapie ist bis 800 EUR versichert.", "Physiotherapie"),
    ("HALLO FRAU WIMBAUER,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR je Kalenderjahr.", "Ergotherapie"),
    ("Hallo und guten Tag Frau Wimbauer,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Hi liebe Frau Wimbauer,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    # V-TW3-02: Namenspartikel, Initiale, Anfangsbuchstabe außerhalb A–Z, Anrede im Fließtext
    ("Hallo Frau von Bschorr,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR je Kalenderjahr.", "Ergotherapie"),
    ("Hallo Herr de Vries,⏎die Physiotherapie ist bis 800 EUR versichert.", "Physiotherapie"),
    ("Hallo Frau W.,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR je Kalenderjahr.", "Ergotherapie"),
    ("Hallo Frau Çelik,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR je Kalenderjahr.", "Ergotherapie"),
    ("Guten Tag Herr Şahin,⏎die Physiotherapie ist bis 800 EUR versichert.", "Physiotherapie"),
    ("Hallo Herr Łukasik,⏎die Physiotherapie ist bis 800 EUR versichert.", "Physiotherapie"),
    ("Versicherungsnehmer Çelik⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Für Frau Çelik ist die Ergotherapie bis 1.600 EUR je Kalenderjahr versichert.", "Ergotherapie"),
    ("Liebe Frau Şahin,⏎Ihr Tarif erstattet Physiotherapie bis 800 EUR.", "Physiotherapie"),
    # V-TW3-03: „Familie“ mit Namen außerhalb der Wissensbasis, Rollenwörter, „/in“, Abkürzungen
    ("Hallo Familie Wimbauer,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Ehepartnerin Wimbauer⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Leistungsempfänger Achleitner⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Vertragsinhaber Achleitner⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Versicherungsnehmer/in Achleitner⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Vers.-Nehmer Achleitner⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Kd. Achleitner⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    # tw2_repro (texte_gesundheit.txt), auf 5335c81 noch angeboten
    ("Familie Bschorr, Am Anger 3, 94032 Passau⏎Ihr Tarif erstattet Zahnreinigung zweimal jährlich.", "Zahnreinigung"),
    ("Vertrag 12-3456789, VN Huberbauer⏎Psychotherapie ist bis 50 Sitzungen versichert.", "Psychotherapie"),
]


@pytest.mark.parametrize("text, wert", _TW3)
def test_g1_vtw3_gesundheit_bei_genannter_person_geschwaerzt(text, wert):
    _pruefen(text, wert, "geschwaerzt")


# übrige Zeilen von texte_gesundheit3.txt mit Person: geschwärzt – auch die drei, die auf allen Bezugsständen nur Angebot
# waren (klein geschriebene Grußzeile, „Mitversicherte Person Wimbauer“, „Hey Quirin!“; daher keine Verletzung)
@pytest.mark.parametrize("text, wert", [
    ("Hallo liebe Anna,⏎deine Physiotherapie ist bis 800 EUR versichert.", "Physiotherapie"),
    ("[12.03.25, 14:30] Makler: Hallo Frau Wimbauer, Ihr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("hallo frau wimbauer,⏎ihr tarif erstattet Ergotherapie bis 1.600 EUR je kalenderjahr.", "Ergotherapie"),
    ("Mitversicherte Person Wimbauer⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Gruezi Frau Wimbauer,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Hey Quirin!⏎Die Ergotherapie zahlt dein Tarif bis 1.600 EUR.", "Ergotherapie"),
    ("Hallo Frau Ng,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR je Kalenderjahr.", "Ergotherapie"),
    ("Hallo Frau Wimbauer-Kreil,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
    ("Servus Herr Dr. Kreitmair,⏎die Physiotherapie ist bis 800 EUR versichert.", "Physiotherapie"),
    ("Sehr geehrte Frau Çelik,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR je Kalenderjahr.", "Ergotherapie"),
    ("Werte Frau Wimbauer,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR.", "Ergotherapie"),
])
def test_g1_tw3_uebrige_zeilen_mit_person_geschwaerzt(text, wert):
    _pruefen(text, wert, "geschwaerzt")


# ----------------------------------------------------------------------
# Abwandlungen (Generator gen/generator.py des Strangs im Kleinen): Grußwort × Adjektiv × Anrede × Namensgestalt,
# Rollenwort × Namensgestalt, Stellung im Dokument, Gesundheitsbegriff
# ----------------------------------------------------------------------
_SATZ = "Ihr Tarif erstattet Ergotherapie bis 1.600 EUR je Kalenderjahr."


@pytest.mark.parametrize("gruss", [
    "Hallo {a} {n},", "Hi {a} {n},", "Hey {a} {n}!", "Servus {a} {n},", "Moin {a} {n},", "Grüß Gott {a} {n},",
    "Guten Morgen {a} {n},", "Guten Abend liebe {a} {n},", "Hallo werte {a} {n},", "Hallo geschätzte {a} {n},",
    "Sehr geehrte {a} {n},", "Geehrte {a} {n},", "Liebe {a} {n},", "{a} {n},",
])
@pytest.mark.parametrize("anrede, name", [
    ("Frau", "Hinterstoißer"), ("Frau", "ten Brink"), ("Frau", "H."), ("Frau", "Rabensteiner-Grasegger"),
    ("Frau", "Ğürbüzer"), ("Frau", "ZEHETBAUER"), ("Frau", "zehetbauer"), ("Fr.", "Obermüller"),
    ("Familie", "Abenthum"), ("Eheleute", "Rabensteiner"), ("Frau Prof. Dr.", "Śliwiński"), ("Mrs", "Kirchleitner"),
])
def test_g1_gruss_anrede_und_namensgestalt(gruss, anrede, name):
    _pruefen(gruss.format(a=anrede, n=name) + "⏎" + _SATZ, "Ergotherapie", "geschwaerzt")


@pytest.mark.parametrize("rolle", [
    "Versicherungsnehmer", "Versicherungsnehmer:", "VN", "VN:", "Vers.-Nehmer", "Versicherungsnehmer/in",
    "Versicherungsnehmer(in)", "versicherte Person", "Patient/in", "Patient(in):", "Antragsteller/in", "Kunde", "Kd.",
    "Ehepartner/in", "Leistungsempfänger", "Leistungsempfängerin", "Vertragsinhaber", "Beitragszahler:", "Mitglied",
    "Kind 2:", "Mitversicherte/r", "Kontoinhaber-in",
])
@pytest.mark.parametrize("name", ["Lautenschlager", "van Kirchleitner", "Žarkovič", "BRANDLHUBER", "L."])
def test_g1_rolle_und_namensgestalt(rolle, name):
    _pruefen(f"{rolle} {name}⏎{_SATZ}", "Ergotherapie", "geschwaerzt")


@pytest.mark.parametrize("rolle", ["Kunde", "Versicherungsnehmer", "Mitglied", "Ehepartnerin"])
def test_g1_rolle_mit_klein_geschriebenem_namen(rolle):
    _pruefen(f"{rolle} zehetbauer⏎{_SATZ}", "Ergotherapie", "geschwaerzt")


_PERSON = "Frau Hinterstoißer"


@pytest.mark.parametrize("seiten", [
    ["Hallo {p},⏎{s}"],                                                        # Briefanfang
    ["Re: Ihre Anfrage – Hallo {p}, {s}"],                                     # Betreff
    ["Vielen Dank für Ihre Nachricht vom 3. März. Wie mit {p} besprochen: {s}"],  # Fließtext
    ["Name\t{p}⏎Leistung\t{b}\tsiehe Tarif⏎{s}"],                              # Tabelle
    ["{s}⏎⏎PS: Liebe {p}, bei Fragen sind wir gern für Sie da."],              # Fußzeile
    ["Hallo {p},⏎anbei die Unterlagen zu Ihrem Vertrag.", "{s}"],               # zweite Seite
])
@pytest.mark.parametrize("begriff, satz", [
    ("Ergotherapie", "Ihr Tarif erstattet Ergotherapie bis 1.600 EUR je Kalenderjahr."),
    ("Physiotherapie", "Die Physiotherapie ist bis 800 EUR versichert."),
    ("Migräne", "Die Diagnose Migräne liegt dem Leistungsantrag bei."),
])
def test_g1_stellung_im_dokument(seiten, begriff, satz):
    text = "\n\f\n".join(s.format(p=_PERSON, s=satz, b=begriff) for s in seiten)
    _pruefen(text, begriff, "geschwaerzt")


@pytest.mark.parametrize("text, wert", [
    ("Hallo Frau Wimbauer,⏎Ihr Tarif erstattet Ergotherapie bis 1.600 EUR je Kalenderjahr.", "Ergotherapie"),
    ("Versicherungsnehmer Achleitner⏎Die Physiotherapie ist bis 800 EUR versichert.", "Physiotherapie"),
])
def test_g1_person_der_nie_liste_nennt_trotzdem_eine_person(text, wert):
    """(1): ein Name, den die NIE-Liste freigibt, bleibt lesbar – die Person ist trotzdem genannt."""
    name = "Wimbauer" if "Wimbauer" in text else "Achleitner"
    _pruefen(text, wert, "geschwaerzt", whitelist=[name])
    assert _zustand_in(_funde(text.replace("⏎", "\n"), [name]), name) == "frei"


# ----------------------------------------------------------------------
# Gegenproben ohne Person: Ausnahme Nr. 2 bleibt (angeboten)
# ----------------------------------------------------------------------
_ORGAN_FUSS = ("Musterversicherung AG · Vorstand: Dr. Karl Wimbauer (Vorsitz), Anna Achleitner · "
               "Aufsichtsratsvorsitzender: Hans Kreitmair · Sitz München · HRB 12345")


@pytest.mark.parametrize("kopf", [
    "Sehr geehrte Damen und Herren,", "Hallo zusammen,", "Liebe Kolleginnen und Kollegen,",
    "Liebe Kundinnen und Kunden,", "Guten Tag,", "Hallo,", "Hallo Team,", "Tarifübersicht Komfort 2027",
    "Produktinformationsblatt (PIB) Krankenzusatz", "Allgemeine Versicherungsbedingungen (AVB), § 4 Umfang der Leistung",
    "Schulungsunterlage für Mitarbeitende: Leistungen der Zusatzversicherung",
    "Tarif Familie Komfort und Familie Premium", "Öffnungszeiten Mo.–Fr. 8–18 Uhr",
])
@pytest.mark.parametrize("satz", [
    "Der Kunde will wissen, ob {b} versichert ist.",
    "Die versicherte Person erhält {b} nach Maßgabe des Tarifs.",
    "Versicherte Personen erhalten {b} bis zum Höchstbetrag.",
    "Kind und Familie: Leistungen für {b} sind enthalten.",
    "Versicherungsnehmer und versicherte Person können verschieden sein; {b} zahlt der Tarif.",
    "Mitglied werden lohnt sich: {b} ist inklusive.",
    "Ihr Tarif erstattet {b} bis 1.600 EUR je Kalenderjahr.",
])
@pytest.mark.parametrize("organ", [False, True])
def test_g1_gegenprobe_ohne_person_angeboten(kopf, satz, organ):
    """Ohne Person bleibt die Ausnahme Nr. 2 – auch unter der Organ-Fußzeile eines Unternehmens (Nr. 6 eng)."""
    text = kopf + "\n" + satz.format(b="Ergotherapie") + ("\n\n" + _ORGAN_FUSS if organ else "")
    _pruefen(text, "Ergotherapie", "angeboten")


@pytest.mark.parametrize("text", [
    "Ihre Familie zahlt⏎nur einen Beitrag; die Ergotherapie ist bis 1.600 EUR versichert.",
    "Der Kunde zahlt⏎den Beitrag; die Ergotherapie ist bis 1.600 EUR versichert.",
    "Servus miteinander,⏎die Ergotherapie ist bis 1.600 EUR versichert.",
    "Die ganze Familie ist⏎versichert; die Ergotherapie ist bis 1.600 EUR versichert.",
])
def test_g1_gegenprobe_rollenwort_ohne_namen_angeboten(text):
    _pruefen(text, "Ergotherapie", "angeboten")


# Gegenproben zu den in Runde 3 verschärften Erwartungen (test_n11_gesundheit_ui.py::test_p03_gegenprobe_trenner_ohne_
# patient – „Praxis Huber“; test_nachtrag_gesundheit.py::test_gu08_kaestchen_ohne_personenzeile_mit_namensfund_
# geschwaerzt – Kopfzeile mit „Zahn“): ohne Namensfund bleiben Briefkopf-Aufzählung und Fragetext mit „nein“ angeboten
@pytest.mark.parametrize("text, wert", [
    ("Praxis für Physiotherapie- und Ergotherapie · Lymphdrainage · Fango⏎"
     "Schadenmeldung Inhaltsversicherung: Wasserschaden im Behandlungsraum", "Lymphdrainage"),
    ("Praxis für Physiotherapie- und Ergotherapie · Lymphdrainage · Fango⏎"
     "Schadenmeldung Inhaltsversicherung: Wasserschaden im Behandlungsraum", "Fango"),
    ("Antrag Zahnzusatzversicherung⏎Fehlen Zähne, die noch nicht ersetzt sind?   ☐ ja   ☒ nein⏎"
     "Ist eine Wurzelbehandlung oder ein Implantat angeraten oder geplant?   ☐ ja   ☒ nein", "Wurzelbehandlung"),
    ("Antrag Zahnzusatzversicherung⏎Fehlen Zähne, die noch nicht ersetzt sind?   ☐ ja   ☒ nein⏎"
     "Ist eine Wurzelbehandlung oder ein Implantat angeraten oder geplant?   ☐ ja   ☒ nein", "Implantat"),
])
def test_g1_gegenprobe_ohne_namensfund_angeboten(text, wert):
    _pruefen(text, wert, "angeboten")


# Dieselben Texte mit einem Namen: jeder Personenfund schließt „allgemein“ aus (Regel (1)) – geschwärzt
@pytest.mark.parametrize("text, wert", [
    ("Praxis Huber für Physiotherapie- und Ergotherapie · Lymphdrainage · Fango⏎"
     "Schadenmeldung Inhaltsversicherung: Wasserschaden im Behandlungsraum", "Lymphdrainage"),
    ("Praxis Dr. Lautenschlager · Physiotherapie · Lymphdrainage · Fango⏎"
     "Schadenmeldung Inhaltsversicherung: Wasserschaden im Behandlungsraum", "Fango"),
    ("Antrag Zahnzusatzversicherung⏎Antragsteller: Quirin Lautenschlager⏎"
     "Ist eine Wurzelbehandlung oder ein Implantat angeraten oder geplant?   ☐ ja   ☒ nein", "Wurzelbehandlung"),
])
def test_g1_dieselben_texte_mit_namen_geschwaerzt(text, wert):
    _pruefen(text, wert, "geschwaerzt")


# GU-07: ein Code in Klammern ohne Gesundheitsbezug ist nur ohne Person Angebot (registrierter Tausch T7); bei genannter
# Person geschwärzt wie auf dad88a5 (Nachbesserung 11, Runde 4, V-TW4-03; Tauschliste Zeilen 1097–1100)
_GU07_SAETZE = [
    ("Ihr Mercedes-Benz GLC (X25) ist ab 01.01.2027 versichert.", "X25"),
    ("Für Kellerraum (B12) gilt der Tarif Komfort.", "B12"),
    ("Der Schaden an Heizkessel (E10) wird reguliert.", "E10"),
]


@pytest.mark.parametrize("kopf", ["Sehr geehrte Frau Wimbauer,", "Hallo Herr Çelikbaş,", "VN von Kirchleitner"])
@pytest.mark.parametrize("satz, code", _GU07_SAETZE)
def test_g1_gu07_code_bei_person_geschwaerzt(kopf, satz, code):
    _pruefen(kopf + "\n" + satz, code, "geschwaerzt")


@pytest.mark.parametrize("satz, code", _GU07_SAETZE[1:] + [("Ihr Wohnmobil (X25) ist ab 01.01.2027 versichert.", "X25")])
def test_g1_gu07_code_ohne_person_bleibt_angebot(satz, code):
    _pruefen("Schadenübersicht Gebäude\n" + satz, code, "angeboten")


def test_g1_gu07_code_neben_vorname_geschwaerzt():
    """Nachbesserung 11, Runde 5 (V-TW5-03): „Mercedes“ ist ein Vorname der Wissensbasis; „Ihr“ davor ist keine
    Sachstelle (Besitzwort auch vor Namen) – das Dokument kann eine Person nennen, der Code wird geschwärzt (vorher
    angeboten; Schutz steigt, wie dad88a5). „Ihr Wohnmobil (X25)“ bleibt angeboten (oben)."""
    _pruefen("Schadenübersicht Gebäude\n" + _GU07_SAETZE[0][0], "X25", "geschwaerzt")


# ----------------------------------------------------------------------
# Rückfallnetz wissen_kontext.person_im_text (Regeln (2) und (3))
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text", [
    "Hallo Ğürbüz, die Ergotherapie ist genehmigt.", "Frau ğürbüz erhält Physiotherapie.", "VN: Şahin",
    "Versicherungsnehmer/in Çelik", "Sehr geehrter Herrn\nŁukasik", "Familie W. – Zahnersatz",
    "Dr. med. Žarko Ergotherapie", "Guten Tag Frau von Ørsted,", "Moin ÅSTRÖM,", "Patient(in): İnce", "Kd. Ćosić",
    "Vers.-Nehmer: Brandl", "Liebe Frau Prof. Dr. Śliwa", "Grüß Gott Herr Dr. Kowalski", "Hi werte Familie ten Brink,",
    "Antragsteller/in: KAYA", "Ehepartner/in: de la Cruz", "Mitversicherte/r: Novák", "versicherte Person: Eilers",
    "Kind 2: Mia", "Hr. Ünal", "Fr. Öztürk", "Eheleute Brandt", "Mr Smith", "Mme Dubois", "Beitragszahler: Gärtner",
    "Mitglied Nr. 4711 Herr Ost", "Hallo Jonas", "Servus Bärbel", "Kunde: Schmitz-Löwe", "Leistungsempfänger Čapek",
    "Vertragsinhaber ŽIVKOVIĆ",
    # klein geschriebener Name, der die Wendung abschließt oder hinter einer Präposition steht
    "Guten Tag liebe zehetbauer,", "PS: Liebe Familie hinterstoißer, bei Fragen", "PS: Geehrte Familie rabensteiner,",
    "Hallo liebe Eheleute rabensteiner,", "Hey Eheleute grasegger,", "Vertrag 12-3456789 · Vers.-Nehmer rabensteiner",
    "Versicherungsnehmer/in bschorr\nWegen der Diagnose", "Kunde zehetbauer\nanbei", "Wie mit Familie abenthum besprochen:",
    "Betreff: Leistungsanfrage Eheleute obermüller\nDie Diagnose",
])
def test_g1_person_im_text(text):
    assert wk.person_im_text(text)


@pytest.mark.parametrize("text", [
    "Sehr geehrte Damen und Herren, die Tarifübersicht nennt Ergotherapie.", "Hallo zusammen, Physiotherapie ist versichert.",
    "Liebe Kolleginnen und Kollegen, Zahnersatz bis 80 %.", "Tarif Familie Komfort: Ergotherapie 100 %",
    "Öffnungszeiten Mo.–Fr. 8–18 Uhr", "Der Kunde will Ergotherapie.", "Die versicherte Person erhält Physiotherapie.",
    "Versicherte Personen erhalten Zahnersatz nach § 4 AVB.", "Produktinformationsblatt (PIB) Ergotherapie",
    "Schulung: Leistungen bei Physiotherapie", "Kind und Familie: Leistungen", "Patient erhält Zahnersatz",
    "Mitglied werden lohnt sich.", "Guten Tag, hier die Leistungen.", "Hallo, Physiotherapie ist versichert.",
    "Versicherungsnehmer und versicherte Person können verschieden sein.", "Dr. med. dent. Leistungen",
    "Ihre Familie zahlt\nnur einen Beitrag.", "Der Kunde zahlt\nden Beitrag.", "Jetzt Mitglied werden, und sparen.",
    "Servus miteinander, Ergotherapie ist versichert.", "Die ganze Familie ist\nversichert.", "Hallo ihr, Ergotherapie.",
    "Liebe Grüße\nDie Ergotherapie", "Kunde will.", "Moin moin, Zahnersatz", "",
    # nur die Organ-Fußzeile eines Unternehmens (Nr. 6 eng)
    "Leistungsübersicht Ergotherapie\n\n" + _ORGAN_FUSS,
])
def test_g1_gegenprobe_keine_person_im_text(text):
    assert not wk.person_im_text(text)


def test_g1_person_im_text_waechst_linear():
    import zeitmessung
    baustein = "Sehr geehrte Damen und Herren, Hallo zusammen, Tarif Familie Komfort, Der Kunde will Ergotherapie. "

    def lauf(n):
        text = baustein * n
        return lambda: wk.person_im_text(text)
    klein, gross = lauf(40), lauf(320)
    klein()
    wachstum, _, _ = zeitmessung.wachstum_messen(klein, gross, 8, wiederholungen=1, schranke=2.0)
    assert wachstum < 2.0


# ----------------------------------------------------------------------
# Analyseschritt _gesundheit_einordnen: Personenbeleg aus jedem Personenfund, nur Hochstufung
# ----------------------------------------------------------------------
def _gesund(klasse):
    return {"kategorie": "diagnose", "text": "Ergotherapie", "quellen": {"wissen.gesundheit.vermutet"},
            "stellen": [{"seite": 0, "start": 40, "ende": 52, "text": "Ergotherapie"}], "_klasse": klasse}


def _name(an=True, quelle="namen.ner"):
    return {"kategorie": "namen", "text": "Wimbauer", "quellen": {quelle},
            "stellen": [{"seite": 0, "start": 11, "ende": 19, "text": "Wimbauer", "an": an}]}


def _an(funde, kategorie="diagnose"):
    return [st.get("an", True) for f in funde if f["kategorie"] == kategorie for st in f["stellen"]]


@pytest.mark.parametrize("personen", [[_name(True)], [_name(False)], [_name(False, "ki")]])
def test_g1_einordnen_jeder_personenfund_stuft_hoch(personen):
    funde, *_ = analyse._gesundheit_einordnen(personen + [_gesund(analyse._KLASSE_KONTEXT)], True)
    assert _an(funde) == [True]


def test_g1_einordnen_nie_liste_und_rueckfall_belegen_eine_person():
    funde, *_ = analyse._gesundheit_einordnen([_gesund(analyse._KLASSE_KONTEXT)], True, nie_person=True)
    assert _an(funde) == [True]
    funde, *_ = analyse._gesundheit_einordnen([_gesund(analyse._KLASSE_KONTEXT)], True, rueckfall=lambda: True)
    assert _an(funde) == [True]


def test_g1_einordnen_rueckfall_nur_ohne_personenfund():
    aufrufe = []
    funde, *_ = analyse._gesundheit_einordnen([_name(False), _gesund(analyse._KLASSE_KONTEXT)], True,
                                              rueckfall=lambda: aufrufe.append(1) or False)
    assert _an(funde) == [True] and not aufrufe


def test_g1_einordnen_ohne_person_und_organe_bleibt_angebot():
    funde, *_ = analyse._gesundheit_einordnen([_gesund(analyse._KLASSE_KONTEXT)], True, rueckfall=lambda: False)
    assert _an(funde) == [False]
    organ = _name(False, analyse.QUELLE_ORGAN)
    funde, *_ = analyse._gesundheit_einordnen([organ, _gesund(analyse._KLASSE_KONTEXT)], True)
    assert _an(funde) == [False]
    organ = _name(False)
    funde, *_ = analyse._gesundheit_einordnen([organ, _gesund(analyse._KLASSE_KONTEXT)], True, organe={id(organ)})
    assert _an(funde) == [False]


def test_g1_einordnen_code_ohne_gesundheitsbezug_bleibt_angebot():
    """Zweifelhafte Ableitungen: Klasse „allgemein“ ohne Kontextschlüssel – auch mit Person Angebot (ein GU-07-Code
    trägt seit Runde 4 den Kontextschlüssel und ist mit Person geschwärzt, V-TW4-03)."""
    funde, *_ = analyse._gesundheit_einordnen([_name(True), _gesund("allgemein")], True)
    assert _an(funde) == [False]


# ----------------------------------------------------------------------
# L1 (V-T5-01): gleiche Ergebnisse wie die lineare Suche
# ----------------------------------------------------------------------
def _woerter_platzhalter():
    zufall = random.Random(20261203)
    woerter = set()
    for p in restrisiko._PLATZHALTER_KOMPAKT + restrisiko._PLATZHALTER_WOERTER:
        for i in range(1, len(p) + 1):
            woerter |= {p[:i], p[:i] + "X", p[:i] + "MANN", p + "A"}
    woerter |= {"ORTMANN", "STEUERNAGEL", "FINKE", "IBANEZ", "PERSONNAZ", "PLZORTI", "STEUER-IDX"}
    for _ in range(3000):
        woerter.add("".join(zufall.choice("ABCDEGILMNOPRSTUZ-") for _ in range(zufall.randint(1, 12))))
    return sorted(woerter)


def test_l1_platzhalter_anfaenge_wie_lineare_suche():
    for w in _woerter_platzhalter():
        assert (w in restrisiko._PLATZHALTER_KOMPAKT_ANFAENGE) == any(
            p.startswith(w) for p in restrisiko._PLATZHALTER_KOMPAKT), w
        weit_neu = w in restrisiko._PLATZHALTER_WOERTER_ANFAENGE or (
            len(w) >= 4 and w.startswith(restrisiko._PLATZHALTER_WOERTER))
        weit_alt = any(p.startswith(w) or (len(w) >= 4 and w.startswith(p)) for p in restrisiko._PLATZHALTER_WOERTER)
        assert weit_neu == weit_alt, w


def _tierangabe_alt(text, start):
    zeilenanfang = text.rfind("\n", 0, start) + 1
    zeilenende = text.find("\n", start)
    zeile = text[zeilenanfang:len(text) if zeilenende < 0 else zeilenende]
    abstammung_ende, tierzeile = personenkontext._tierzeile(zeile)
    if tierzeile or 0 <= abstammung_ende <= start - zeilenanfang:
        return True
    return bool(personenkontext.TIERNAME_DAVOR_RE.search(text, max(zeilenanfang, start - 40), start))


def test_l1_tierangabe_wie_zeilensuche():
    zufall = random.Random(20261203)
    zeilen = ["Abstammung: v. Gribaldi a. d. Wendy", "Muttervater Donnerhall", "Name des Pferdes: Fiona",
              "Hallo Frau Wimbauer,", "Ihr Tarif erstattet Ergotherapie.", "", "Reiter: Anna Achleitner",
              "Stute Bella, Vater Sandro Hit", "ORTMANN STEUERNAGEL FINKE IBANEZ PERSONNAZ"]
    for _ in range(40):
        text = "\n".join(zufall.choice(zeilen) for _ in range(zufall.randint(1, 12)))
        for start in range(len(text) + 1):
            assert personenkontext.tierangabe(text, start) == _tierangabe_alt(text, start), (text, start)
