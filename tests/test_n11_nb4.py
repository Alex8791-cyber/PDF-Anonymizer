"""Nachbesserung 11, Runde 4: Torverletzungen V-T8-05, V-TW4-01/02, V-TW4-03 und V-T8-06 – nur verschärfen gegenüber
daa58e4, dad88a5 und 4925503 (P0); eine Entlastung greift nur, wo jedes Wort positiv als harmlos belegt ist (P1).

V-T8-05      Ein groß geschriebenes Wort an einer Namensstelle ist nie harmlos belegt: direkt hinter Anrede, Titel oder
             Personen-Etikett der Wissensbasis („Kunde Halter“, „Kundin: Morgen“, „Frau Dr. med. Halter“, „Fa. Regen“)
             und dasselbe Wort überall im Dokument („Halter wurde“, von der KI als Geburtsdatum genannt). Keine
             Namensstelle: hinter Komma oder Satzende, hinter einem Begleiter („Der Halter wurde befragt.“), Abkürzung
             der Listen („Kunde Nr. 4711“), Etikett mit Doppelpunkt oder Etikettwort ohne Namenslesart.
             Ohne Etikett (Generator nb4, Klassen P2/P3: „Halter war nicht erreichbar.“, „Der Halter wurde befragt.“)
             ist ein groß geschriebenes Alltags-, Rollen- oder Sachwort der offenen Listen („Halter“, „Regen“,
             „Garage“) nur an einer Sachstelle belegt: hinter „im/am/ins/ans“, unbestimmtem oder verneinendem Artikel,
             Zahlwort oder Ziffern, hinter Präposition mit bestimmtem Artikel oder Beiwort („über den Ort“, „bei
             starkem Regen“), vor einem Zahlwort als Nummer („Seite eins“). Ebenso belegt: ein Personen-Etikett direkt
             vor dem Namen (Etikettstelle, „Fahrerin Halter“) und das Grundwort hinter einer Organisation der
             Erlaubnisliste (Organisationsstelle, „Allianz Versicherung“). Sonst – Satz- und Zeilenanfang, bestimmter
             Artikel ohne Präposition, Possessiv, „beim/vom/zum/zur“, Präposition ohne Artikel, Pronomen („weil einer
             Halter sah“) – bleibt der Wert geschwärzt wie auf dad88a5.
V-TW4-01/02  Im Gesundheitssatz der KI bleibt ein klein geschriebenes Wort außerhalb der Listen nur lesbar, wenn es
             positiv als gebräuchliches Wort belegt ist: im Wortschatz des Sprachmodells in genau dieser Schreibung
             („zog“, „leidet“) oder Partizip bzw. zu-Infinitiv eines Partikelverbs („eingedrückt“, „krankgeschrieben“,
             „abzuklären“). Sonst geschwärzt – hinter „und“, „dass“, Komma, „wie“, Anführungszeichen, dem Verb und
             zwischen Begleiter und Hauptwort („unsere lemberger Schmerzen“). Ohne Sprachmodell gibt es keinen Beleg.
V-TW4-03     Ein Code in Klammern ohne Gesundheitsbezug (Baureihe, Gerät, Raum) ist nur ohne Person im Dokument ein
             Angebot; mit genannter Person bleibt er geschwärzt wie auf dad88a5 (Grundsatz G1, Tauschliste 1097–1100).
V-T8-06      Der Wissensindex legt Einträge aus genau einem Wort ohne Regex an (Kaltstart): derselbe Index wie bisher;
             durch die Zerlegung laufen nur noch Einträge mit Trenner, Satzzeichen oder mehreren Wörtern.
Alle Namen, Nummern, Codes und Anschriften sind frei erfunden."""
import pytest

from anonymisierer import auftrag, ki, wissen
from anonymisierer.analyse import analysiere_text
from anonymisierer.detektoren import ki_zweitpruefung as kd
from anonymisierer.detektoren import wissen_kontext
from conftest import braucht_modell
from test_n11_nb3_ki import _mit_ki, _uebersicht, _zustand
from test_n11_nb3_ki import lms  # noqa: F401,F811 (Fixture: nachgebautes LM Studio)

AKT = set(auftrag.standard_kategorien())


def _gesperrt(satz):
    """Die Wörter eines Gesundheitssatzes der KI, die an seinen Stellen geschwärzt bleiben (ohne Satzzeichen)."""
    woerter = satz.split()
    return {woerter[i].strip(".,:;„“\"»«") for i, _art in kd.gesundheit_sperrwoerter(satz, kd.ein_satz(satz))}


def _zustand_text(text, wert, profil="hoch"):
    """„geschwaerzt“ (eine angehakte Stelle enthält den Wert), „angeboten“ (nur abgewählt angeboten) oder „frei“."""
    funde = analysiere_text(text, AKT, [], [], profil=profil)
    if any(wert in st["text"] for f in funde for st in f["stellen"] if st.get("an", True)):
        return "geschwaerzt"
    if any(wert in st["text"] for f in funde for st in f["stellen"]):
        return "angeboten"
    return "frei"


# ----------------------------------------------------------------------
# V-T8-05: Namensstelle („Telefonnotiz⏎Kunde Halter wurde befragt.“, geheim „Halter“)
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, woerter", [
    ("Telefonnotiz\nKunde Halter wurde befragt.", {"halter"}),
    ("Kundin: Morgen rief an.", {"morgen"}),
    ("Telefonnotiz\nFrau Dr. med. Halter wurde befragt.", {"halter"}),
    ("Kunde Max Halter wurde befragt.", {"max", "halter"}),
    ("Versicherungsnehmer Halter-Regen meldet den Schaden.", {"halter-regen", "halter", "regen"}),
    ("Fa. Regen liefert das Gerät.", {"regen"}),
    ("Patientin Garten klagt über Schwindel.", {"garten"}),
    ("Der Fahrzeughalter Regen wurde befragt.", {"regen"}),
    ("Halter: Regen", {"regen"}),
    ("Kunde Herr Halter", {"halter"}),
])
def test_t805_namensstellen(text, woerter):
    assert kd.namensstellen(text) == frozenset(woerter)


@pytest.mark.parametrize("text", [
    # Gegenproben: Begleiter, Komma, Satzende, Abkürzung der Listen, Etikettwort ohne Namenslesart, Etiketten
    "Der Halter wurde befragt.", "Kunde, Halter und Mieter wurden befragt.", "Kunde Nr. 4711 wurde befragt.",
    "Der Kunde. Morgen kommt der Gutachter.", "Kunde Vertragsnummer 12-345", "Name: Vorname: Geburtsdatum:",
])
def test_t805_gegenprobe_keine_namensstelle(text):
    assert kd.namensstellen(text) == frozenset()


@pytest.mark.parametrize("wort, vor, erwartet", [
    ("Halter", "Kunde", False), ("Morgen", "Kundin:", False), ("Regen", "Frau", False), ("Garten", "Patientin", False),
    # Gegenproben: keine Namensstelle – der Beleg der Listen gilt wie bisher
    ("Halter", "Der", True), ("Halter", "Kunde,", True),
])
def test_t805_harmlos_nur_ohne_namensstelle(wort, vor, erwartet):
    assert kd.harmlos_belegt(wort, vor) is erwartet


def test_t805_namensstelle_im_dokument_gilt_auch_anderswo():
    """„Halter wurde“ (Geburtsdatum laut KI) steht nicht selbst hinter „Kunde“, aber „Halter“ steht im Dokument an
    einer Namensstelle: die Schutzregel verwirft den Fund nicht (daa58e4, dad88a5: geschwärzt)."""
    assert kd.zerlegen("geburtsdatum", "Halter wurde", "Telefonnotiz Kunde") == [("geburt", "Halter wurde",
                                                                                   "Halter wurde")]
    assert kd.zerlegen("geburtsdatum", "Halter wurde", namen=frozenset({"halter"}))
    assert not kd.harmlos_belegt("Halter", "", "wurde", False, frozenset({"halter"}))
    # Gegenprobe: ohne Namensstelle bleibt die Schutzregel („Der Halter wurde befragt.“)
    assert kd.zerlegen("geburtsdatum", "Halter wurde", "Telefonnotiz Der") == []


@pytest.mark.parametrize("text, funde, wert", [
    ("Telefonnotiz\nKunde Halter wurde befragt.", [("Kunde Halter", "gesundheit"), ("Halter wurde", "geburtsdatum")],
     "Halter"),
    ("Telefonnotiz\nKundin Regen wurde befragt.", [("Kundin Regen", "gesundheit"), ("Regen wurde", "geburtsdatum")],
     "Regen"),
    ("Telefonnotiz\nKunde Max Halter wurde befragt.", [("Kunde Max Halter", "gesundheit"),
                                                       ("Halter wurde", "geburtsdatum")], "Halter"),
    ("Rückruf\nVersicherungsnehmer: Garten meldete sich heute.", [("Garten meldete", "geburtsdatum")], "Garten"),
    # die Namensstelle steht erst hinter dem Fund „Halter wurde“: sie gilt im ganzen Dokument
    ("Telefonnotiz\nHalter wurde befragt, Kunde Halter ist einverstanden.",
     [("Halter wurde", "geburtsdatum"), ("Kunde Halter", "gesundheit")], "Halter"),
])
def test_t805_ende_zu_ende_geschwaerzt(lms, text, funde, wert):
    erg = _mit_ki(lms, text, funde)
    assert _zustand(erg, text, wert) == "geschwaerzt", _uebersicht(erg)


@pytest.mark.parametrize("text, funde, wert", [
    # Gegenproben (Tauschzeilen 1075, 1078): registrierte Alltagswörter an einer Sachstelle bleiben Angebot, auch hinter
    # einem Personen-Etikett mit Komma
    ("Schaden beim Kunden, in der Garage ist die Dachrinne beschädigt.", [("Garage", "gesundheit")], "Garage"),
    ("Bei starkem Regen lief Wasser in den Keller.", [("Regen", "gesundheit")], "Regen"),
    # Abwandlungen der Klassen P2/P3 an einer Sachstelle (nicht geheim)
    ("Rückruf\nDas Gutachten über den Regen liegt seit Montag vor.", [("Regen", "telefon")], "Regen"),
    ("Notiz vom Montag\nDie Unterlagen lagen gestern im Garten.", [("Garten", "gesundheit")], "Garten"),
    ("Aktenvermerk\nEin Halter und ein Haken wurden beim Umzug beschädigt.", [("Halter und", "geburtsdatum")], "Halter"),
    ("Telefonnotiz\nNach einem Gespräch mit einem Verwalter wurde der Schaden gemeldet.", [("Verwalter", "kennung")],
     "Verwalter"),
])
def test_t805_gegenprobe_ende_zu_ende_angeboten(lms, text, funde, wert):
    erg = _mit_ki(lms, text, funde)
    assert _zustand(erg, text, wert) == "angeboten", _uebersicht(erg)


@pytest.mark.parametrize("text, funde, wert", [
    # Generator nb4, Klasse P2: ohne Etikett am Satz- bzw. Zeilenanfang, hinter einem Verb, Präposition ohne Artikel
    ("Telefonnotiz\nHalter war nicht erreichbar.", [("Halter war", "gesundheit")], "Halter"),
    ("Rückruf: Der Schaden ist gemeldet. Halter bittet um Rückruf am Montag.",
     [("Rückruf: Der Schaden ist gemeldet. Halter bittet um Rückruf am Montag.", "gesundheit")], "Halter"),
    ("Notiz vom Montag\nDie Unterlagen hat Halter gestern persönlich abgegeben.", [("Halter", "gesundheit")], "Halter"),
    ("Rückruf\nDas Gutachten von Halter liegt seit Montag vor.", [("Halter", "telefon")], "Halter"),
    ("Rückruf\nLaut Halter ist der Schaden am Montag entstanden.", [("Halter", "gesundheit")], "Halter"),
    ("Aktenvermerk\nHalter und Huber wurden zum Unfall befragt.", [("Halter und", "geburtsdatum")], "Halter"),
    ("Aktenvermerk\nDie Unterlagen hat Regen gestern persönlich abgegeben.", [("Regen", "telefon")], "Regen"),
    ("Telefonnotiz\nGespräch mit Regen wegen der Kündigung geführt.", [("mit Regen", "kennung")], "Regen"),
    ("Schadenmeldung\nRegen wurde befragt.", [("Regen", "name")], "Regen"),
    # Klasse P3: bestimmter Artikel ohne Präposition (süddeutsch auch vor Familiennamen)
    ("Aktenvermerk\nDer Halter wurde befragt.", [("Halter wurde", "kennung")], "Halter"),
    ("Schadenmeldung\nDie Halter war nicht erreichbar.", [("Halter", "telefon")], "Halter"),
    ("Aktenvermerk\nHeute rief die Regen wegen der Rechnung an.", [("Regen", "telefon")], "Regen"),
    ("Telefonnotiz\nDie Garten teilte mit, dass der Schaden am Montag entstand.",
     [("Die Garten teilte mit, dass der Schaden am Montag entstand.", "gesundheit")], "Garten"),
    # hinter einem Personen-Etikett mit Komma (vorher Gegenprobe oben, angeboten; Schutz steigt)
    ("Schaden beim Kunden, Garage und Dachrinne sind beschädigt.", [("Garage", "gesundheit")], "Garage"),
])
def test_t805_ohne_sachstelle_ende_zu_ende_geschwaerzt(lms, text, funde, wert):
    erg = _mit_ki(lms, text, funde)
    assert _zustand(erg, text, wert) == "geschwaerzt", _uebersicht(erg)


# ----------------------------------------------------------------------
# V-T8-05: Sachstelle, Etikettstelle, Organisationsstelle (positive Belege für ein Wort der offenen Listen)
# ----------------------------------------------------------------------
def _stelle(text, wort):
    woerter = text.split()
    return woerter, next(j for j, w in enumerate(woerter) if w.strip(".,:;") == wort)


@pytest.mark.parametrize("text, wort", [
    ("Die Leiter stand im Garten hinter dem Haus.", "Garten"), ("Am Morgen kam der Gutachter.", "Morgen"),
    ("Gestern wurde ein Ofen geliefert.", "Ofen"), ("Es gab keine Rückfragen zum Schaden.", "Rückfragen"),
    ("Es gab keinen Termin.", "Termin"), ("Es fehlen zwei Fenster im Keller.", "Fenster"),
    ("Es lagen zwölf Ziegel am Boden.", "Ziegel"), ("Es fehlen 3 Ziegel am Dach.", "Ziegel"),
    ("Es stand ein alter Schrank im Keller.", "Schrank"), ("Bei starkem Regen lief Wasser ein.", "Regen"),
    ("Der Hagel zog über den Ort hinweg.", "Ort"), ("Er fiel von der Leiter.", "Leiter"),
    ("In der Garage stand Wasser.", "Garage"), ("Er kam mit einem Halter.", "Halter"),
    # Begleiter, die auch Pronomen sein können: hinter einer Präposition oder mit Beiwort
    ("Er arbeitet bei einer Firma in Landshut.", "Firma"), ("Das Dach wurde mit vielen Ziegeln gedeckt.", "Ziegeln"),
    ("Es kamen viele kaputte Ziegel.", "Ziegel"), ("Es kamen einige beschädigte Ziegel.", "Ziegel"),
    # vor einem Zahlwort als Nummer
    ("Siehe Seite eins der Akte.", "Seite"), ("Seite zwei: Bericht", "Seite"),
])
def test_t805_sachstelle(text, wort):
    assert kd._sachstelle(*_stelle(text, wort))


@pytest.mark.parametrize("text, wort", [
    # bestimmter Artikel ohne Präposition, Possessiv, hinter einem Verb (süddeutsch auch vor Familiennamen)
    ("Der Halter wurde befragt.", "Halter"), ("Gestern rief der Halter an.", "Halter"),
    ("Heute rief die Regen wegen der Rechnung an.", "Regen"), ("Er meldete seinen Halter als Zeugen.", "Halter"),
    ("Die Garage stand unter Wasser.", "Garage"), ("Die Unterlagen hat Halter gestern abgegeben.", "Halter"),
    # Hausnamen und Namenspartikel („beim/vom/zum/zur“), Präposition ohne Artikel und Beiwort
    ("Die Akte liegt beim Halter.", "Halter"), ("Die Akte kam vom Halter.", "Halter"), ("Er ging zum Halter.", "Halter"),
    ("Die Akte ging zur Prüfung.", "Prüfung"), ("Zur Lippe kam er gestern.", "Lippe"),
    ("Gespräch mit Halter wegen der Kündigung.", "Halter"), ("Laut Halter ist der Schaden gemeldet.", "Halter"),
    ("Das Gutachten von Halter liegt vor.", "Halter"), ("Bei Regen bleibt die Praxis geöffnet.", "Regen"),
    ("Sie ist in Behandlung.", "Behandlung"), ("Seit Jahren klagt sie.", "Jahren"),
    # Begleiter, die auch Pronomen sind, ohne Beiwort und ohne Präposition
    ("Er kam, weil einer Halter sah.", "Halter"), ("Gestern kam einer Halter vorbei.", "Halter"),
    ("Die Kundin, welche Halter anrief, ist krank.", "Halter"), ("Es kamen viele Halter.", "Halter"),
    # Satz- und Zeilenanfang, Satzzeichen davor, Zahlwort als Begleiter des Folgeworts
    ("Garage und Dachrinne sind beschädigt.", "Garage"),
    ("Schaden beim Kunden, Garage und Dachrinne sind beschädigt.", "Garage"),
    ("Rückfrage: Halter ist erreichbar.", "Halter"), ("Halter zwei Wochen später kam die Rechnung.", "Halter"),
])
def test_t805_gegenprobe_keine_sachstelle(text, wort):
    assert not kd._sachstelle(*_stelle(text, wort))


@pytest.mark.parametrize("text, sachfremd, belegt", [
    # Organisationsstelle: Grundwort eines Organisationsnamens hinter einer Organisation der Erlaubnisliste (T8 q11c)
    ("Ihre Allianz Versicherung zahlt", {"allianz", "ihre"}, {"versicherung"}),
    # kein Grundwort eines Organisationsnamens: „Halter“ hinter „Allianz“ bleibt ohne Beleg
    ("Die Allianz Halter rief an.", {"allianz", "die", "halter"}, set()),
    # Etikettstelle: Personen-Etikett vor dem Namen, den es ankündigt – der Name selbst bleibt ohne Beleg
    ("Fahrerin Halter rief gestern an.", {"halter"}, {"fahrerin"}),
    # Sachstellen; dokumentweit zählt jedes Vorkommen („Garten“ einmal ohne Sachstelle)
    ("Im Garten stand Wasser. Bei starkem Regen lief es in die Garage.", set(), {"garten", "regen", "garage"}),
    ("Im Garten stand Wasser. Garten und eine Garage sind beschädigt.", {"garten"}, {"garage"}),
    ("Im Garten stand Wasser. Garten und Garage sind beschädigt.", {"garten", "garage"}, set()),
])
def test_t805_sachfremde_woerter(text, sachfremd, belegt):
    sf = kd.sachfremde_woerter(text)
    assert sachfremd <= sf and not belegt & sf, sf


@pytest.mark.parametrize("satz, gesperrt, offen", [
    # ohne Etikett am Satzanfang (Klasse P2) bzw. hinter bestimmtem Artikel (P3): wie dad88a5 geschwärzt
    ("Halter bittet um Rückruf.", ["Halter"], []),
    ("Rückruf: Der Schaden ist gemeldet. Halter bittet um Rückruf am Montag.", ["Halter"], []),
    ("Die Garten teilte mit, dass der Schaden am Montag entstand.", ["Garten"], []),
    # Etikettstelle und Sachstellen im selben Satz bleiben Angebot, der Name nicht
    ("Kundin Halter klagt über starke Schmerzen im Knie.", ["Halter"], ["Kundin", "Schmerzen", "Knie"]),
    ("Bei starkem Regen ist die Kundin gestürzt und hat Schmerzen im Knie.", ["Kundin", "Schmerzen"],
     ["Regen", "Knie", "gestürzt"]),
])
def test_t805_gesundheitssatz_belegte_stelle(satz, gesperrt, offen):
    sperr = _gesperrt(satz)
    for w in gesperrt:
        assert w in sperr, (satz, w, sperr)
    for w in offen:
        assert w not in sperr, (satz, w, sperr)


@pytest.mark.parametrize("text, wert, wort, sache, geschwaerzt", [
    # ein Wort nur von einer Namensstelle des Modellwerts: an einer Sachstelle desselben Dokuments nicht („im Garten“)
    ("Frau Garten meldet den Sturmschaden. Die Leiter stand im Garten hinter dem Haus.", "Frau Garten", "Garten",
     "im Garten", False),
    ("Herr Feld rief an. Der Hagel zerstörte die Ernte auf dem Feld hinter dem Hof.", "Herr Feld", "Feld", "dem Feld",
     False),
    # Gegenprobe: dasselbe Wort außerhalb einer Sachstelle bleibt geschwärzt (V-T8-05)
    ("Frau Garten meldet den Sturmschaden. Rückfrage: Garten ist erreichbar.", "Frau Garten", "Garten",
     "Rückfrage: Garten", True),
])
def test_t805_namensstelle_und_sachstelle_im_selben_dokument(lms, text, wert, wort, sache, geschwaerzt):
    from anonymisierer.detektoren import Kontext
    from anonymisierer.seitenmodell import dokument_aus_text
    lms.funde = [{"text": wert, "art": "name", "sicher": True}]
    ki.zuruecksetzen()
    treffer = kd.ki_zweitpruefung(dokument_aus_text(text), Kontext(set(AKT), "hoch"))
    name = text.index(wert) + len(wert) - len(wort)
    zweit = text.index(sache) + len(sache) - len(wort)
    starts = sorted(t.start for t in treffer)
    assert starts == sorted([name] + ([zweit] if geschwaerzt else [])), treffer
    assert all(t.quelle == kd.QUELLE for t in treffer), treffer


# ----------------------------------------------------------------------
# V-TW4-01/02: klein geschriebener Name im Gesundheitssatz der KI (Rahmen der Torverletzung, andere erfundene Namen)
# ----------------------------------------------------------------------
W_SAETZE = [
    ("Gestern kamen die Tochter und kraxlhuber wegen starker Rückenschmerzen gemeinsam in die Praxis am Markt.",
     "kraxlhuber"),                                                                        # w01 und
    ("Die Ärztin bestätigte, dass huebmer seit dem Sturz im Mai an starken Rückenschmerzen leidet.", "huebmer"),
    ("Nach dem Unfall auf der Baustelle, grubmayr war gerade auf dem Gerüst, brach er sich das Bein.", "grubmayr"),
    ("Wie zwirgl uns mitteilte, wird die Physiotherapie nach der Operation noch sechs Wochen dauern.", "zwirgl"),
    ("Laut Bericht klagt „pfeiffle“ seit dem Sturz über starke Rückenschmerzen und Schwindel.", "pfeiffle"),
    ("Seit dem Sturz im Treppenhaus leidet gstettner unter starken Kopfschmerzen und Übelkeit.", "gstettner"),
    ("Gestern kamen lohmken und feuchtl wegen starker Rückenschmerzen gemeinsam in die Praxis.", "feuchtl"),
    ("Gestern kamen trubeck und wendrock wegen starker Rückenschmerzen gemeinsam in die Praxis.", "trubeck"),
    # W-REST rest_nach_verb und rest_beiwortendung (Name mit Beiwort-Endung zwischen Begleiter und Hauptwort)
    ("Gestern kam huebmer wegen der Schmerzen im Rücken zum Orthopäden und bekam eine Spritze.", "huebmer"),
    ("Seit dem Unfall hat unsere lemberger Schmerzen im Knie und nimmt Tabletten.", "lemberger"),
    ("Seit dem Unfall hat seine grubmayer Schmerzen im Knie und nimmt Tabletten.", "grubmayer"),
    ("Seit dem Unfall hat ihre pfeiffle Schmerzen im Knie und nimmt Tabletten.", "pfeiffle"),
    ("Seit dem Unfall hat die kreilbauer Schmerzen im Knie und nimmt Tabletten.", "kreilbauer"),
]


@pytest.mark.parametrize("satz, name", W_SAETZE)
def test_tw401_kleiner_name_im_gesundheitssatz_gesperrt(satz, name):
    assert name in _gesperrt(satz)


@braucht_modell
@pytest.mark.parametrize("satz, offen", [
    # Gegenproben: gebräuchliche Kleinwörter außerhalb der Listen bleiben im angebotenen Satz lesbar (q11b, V-T8-03)
    ("Am Dienstag zog ein Hagelschauer über den Ort; das Carportdach ist eingedrückt.", ["zog", "eingedrückt"]),
    ("Die Kundin ist auf der Treppe ausgerutscht und hingefallen, das Band ist eingerissen.",
     ["ausgerutscht", "hingefallen", "eingerissen"]),
    ("Die Kundin ist seit Montag krankgeschrieben, der Befund ist noch abzuklären.",
     ["krankgeschrieben", "abzuklären"]),
    ("Die Ärztin bestätigte, dass die Kundin seit dem Sturz an starken Rückenschmerzen leidet.",
     ["bestätigte", "leidet", "starken"]),
    ("Gestern kam die Kundin wegen der Schmerzen im Rücken zum Orthopäden und bekam eine Spritze.", ["kam", "bekam"]),
])
def test_tw401_gegenprobe_gebraeuchliche_kleinwoerter_lesbar(satz, offen):
    sperr = _gesperrt(satz)
    for w in offen:
        assert w not in sperr, (satz, w, sperr)


@braucht_modell
@pytest.mark.parametrize("wort, erwartet", [
    ("zog", True), ("leidet", True), ("bestätigte", True), ("eingedrückt", True), ("hingefallen", True),
    ("krankgeschrieben", True), ("abzuklären", True),
    # Gegenproben: erfundene Namen, auch mit Bindestrich oder hinter einem belegten Teil
    ("lohmken", False), ("gstettner", False), ("feuchtl", False), ("kraxlhuber", False), ("lohmken-feuchtl", False),
    ("zog-lohmken", False),
])
def test_tw401_kleinwort_nur_mit_beleg(wort, erwartet):
    assert kd._kleinwort_belegt(wort) is erwartet


def test_tw401_ohne_wortschatz_kein_beleg(monkeypatch):
    """Ohne Sprachmodell (kein Wortschatz) ist kein Kleinwort belegt: geschwärzt wie der schützendste Bezug."""
    monkeypatch.setattr(wissen_kontext, "_wortschatz_rang", lambda _wort: None)
    assert not kd._kleinwort_belegt("zog") and not kd._kleinwort_belegt("eingedrückt")
    assert "zog" in _gesperrt("Am Dienstag zog ein Hagelschauer über den Ort.")


@pytest.mark.parametrize("satz, name, offen", [
    ("Gestern kamen die Tochter und kraxlhuber wegen starker Rückenschmerzen gemeinsam in die Praxis am Markt.",
     "kraxlhuber", "Tochter und"),
    ("Seit dem Sturz im Treppenhaus leidet gstettner unter starken Kopfschmerzen und Übelkeit.", "gstettner",
     "Seit dem Sturz"),
    ("Seit dem Unfall hat unsere lemberger Schmerzen im Knie und nimmt Tabletten.", "lemberger", "Schmerzen im Knie"),
])
def test_tw401_ende_zu_ende(lms, satz, name, offen):
    dok = "Aktenvermerk\n" + satz
    erg = _mit_ki(lms, dok, [(satz, "gesundheit")])
    assert _zustand(erg, dok, name) == "geschwaerzt", _uebersicht(erg)
    assert _zustand(erg, dok, offen) == "angeboten", _uebersicht(erg)      # der Satz selbst: Angebot


# ----------------------------------------------------------------------
# V-TW4-03: Code in Klammern ohne Gesundheitsbezug im Brief an eine genannte Person
# ----------------------------------------------------------------------
TW403_SAETZE = [
    ("Für Heizkessel (E10) gilt der Tarif Komfort.", "E10"),
    ("Ihr BMW 3er (G20) ist ab 01.01.2027 versichert.", "G20"),
    ("Der Schaden an Gerät Serie (K40) wird reguliert.", "K40"),
    ("Ihre Wärmepumpe Typ (A74) ist mitversichert.", "A74"),
]


@pytest.mark.parametrize("kopf", ["Hallo Frau Brandl,", "Sehr geehrter Herr Dr. Quandel,", "VN: Rudolf Haslbeck",
                                  "Versicherungsnehmerin Çelik"])
@pytest.mark.parametrize("satz, code", TW403_SAETZE)
def test_tw403_code_bei_person_geschwaerzt(kopf, satz, code):
    text = f"{kopf}\n{satz}"
    assert _zustand_text(text, code) == "geschwaerzt", text
    assert _zustand_text(text, code, "maximal") == "geschwaerzt", text


@pytest.mark.parametrize("kopf", ["Schadenübersicht Gebäude", "Sehr geehrte Damen und Herren,"])
@pytest.mark.parametrize("satz, code", TW403_SAETZE)
def test_tw403_gegenprobe_ohne_person_angeboten(kopf, satz, code):
    text = f"{kopf}\n{satz}"
    assert _zustand_text(text, code) == "angeboten", text


# ----------------------------------------------------------------------
# V-T8-06: Schnellpfad des Wissensindex (ein Wort je Eintrag) – derselbe Index wie über die Zerlegung
# ----------------------------------------------------------------------
class _OhneSchnellpfad(str):
    """Ein Listeneintrag, der den Schnellpfad nicht nimmt (isalnum falsch): Aufbau wie vor Runde 4."""

    def isalnum(self):
        return False


@pytest.mark.parametrize("name", sorted(wissen.LISTEN))
def test_t806_wissensindex_schnellpfad_gleich(name):
    eintraege = wissen._liste(name)
    neu = wissen.Phrasenindex(eintraege, name=name)
    bisher = wissen.Phrasenindex([_OhneSchnellpfad(e) for e in eintraege], name=name)
    assert neu.max_woerter == bisher.max_woerter
    assert neu._ganz == bisher._ganz
    assert {k: [tuple(m) for m in v] for k, v in neu._anfang.items()} == \
           {k: [tuple(m) for m in v] for k, v in bisher._anfang.items()}


def test_t806_schnellpfad_traegt_die_meisten_eintraege():
    """Der Vergleich oben deckt den Schnellpfad ab: die meisten Einträge der Listen sind ein einzelnes Wort."""
    eintraege = [e for name in wissen.LISTEN for e in wissen._liste(name)]
    assert sum(e.isalnum() for e in eintraege) > len(eintraege) // 2


@pytest.mark.parametrize("name", sorted(wissen.LISTEN))
def test_t806_indexaufbau_zerlegt_nur_mehrwort_eintraege(name, monkeypatch):
    """Kaltstart (rot auf 5099ea1, dort lief jeder Eintrag je Faltung durch die Regex-Zerlegung): nur Einträge mit
    Trenner, Satzzeichen oder mehreren Wörtern werden zerlegt, je Faltung einmal; jede Liste hat Einwort-Einträge."""
    aufrufe = []
    echt = wissen._zerlegen

    def zaehlend(eintrag, falte):
        aufrufe.append(eintrag)
        return echt(eintrag, falte)

    monkeypatch.setattr(wissen, "_zerlegen", zaehlend)
    eintraege = wissen._liste(name)
    wissen.Phrasenindex(eintraege, name=name)
    mehrwort = [e for e in eintraege if not e.isalnum()]
    assert len(mehrwort) < len(eintraege)
    assert sorted(aufrufe) == sorted(mehrwort * 2)


@pytest.mark.parametrize("eintrag, text, treffer", [
    # Gegenproben: Einträge mit Bindestrich, Apostroph, Punkt oder Leerzeichen laufen weiter über die Zerlegung,
    # Einwort-Einträge über den Schnellpfad – beide werden in Originalschreibung, Umschrift und Versalien gefunden
    ("Haslbeck-Quandel", "Herr Haslbeck-Quandel kam.", "Haslbeck-Quandel"),
    ("O'Lohmken", "Frau O'Lohmken rief an.", "O'Lohmken"),
    ("Dr. med.", "Dr. med. Quandel", "Dr. med."),
    ("Bad Tölz", "Er wohnt in Bad Tölz.", "Bad Tölz"),
    ("Çelikbaş", "Kundin Çelikbaş", "Çelikbaş"),
    ("Straße", "Die Strasse ist nass.", "Strasse"),
    ("Brändl", "Herr Braendl kam.", "Braendl"),
    ("Wimbauer", "Herr WIMBAUER kam.", "WIMBAUER"),
])
def test_t806_gegenprobe_eintraege_werden_gefunden(eintrag, text, treffer):
    index = wissen.Phrasenindex([eintrag])
    assert [v[2] for v in index.finde(text)] == [treffer]
    assert index.eintrag_fuer(treffer) == eintrag


# ----------------------------------------------------------------------
# V-T8-05, Weitergabe (eigene Generatorprobe nb4, Fall HP_0093): behält die Schutzregel einen KI-Wert mit falscher Art
# nur wegen der Namens- bzw. Sachstellen des Dokuments („den Wasser“ als Geburtsdatum; „Wasser“ steht auch in „Das
# Wasser lief …“), bleibt ein mögliches Familiennamen-Wort daraus an jeder anderen Stelle mindestens angeboten – wie
# auf daa58e4, das den Wert verwarf und das Wort im ganzen Dokument anbot (P3: nie frei)
# ----------------------------------------------------------------------
WEITERGABE = [
    ("Schadenbericht. Das Wasser lief über den Wasser in den Keller.", [("den Wasser", "geburtsdatum")], "Wasser",
     "den Wasser"),
    ("Schadenbericht. Der Morgen war kalt; die Meldung kam über den Morgen herein.", [("den Morgen", "telefon")],
     "Morgen", "den Morgen"),
    ("Aktenvermerk\nRegen setzte ein. Danach stand das Gerät in dem Regen.", [("dem Regen", "kennung")], "Regen",
     "dem Regen"),
    ("Schadenbericht. Garten und Zaun sind beschädigt, der Schaden liegt hinter dem Garten.",
     [("dem Garten", "geburtsdatum")], "Garten", "dem Garten"),
    ("Notiz\nDer Halter war nicht da. Die Akte liegt bei dem Halter.", [("dem Halter", "iban")], "Halter",
     "dem Halter"),
]


@pytest.mark.parametrize("text, funde, wort, wert", WEITERGABE)
def test_t805_weitergabe_behaltener_wert_nie_frei(lms, text, funde, wort, wert):
    erg = _mit_ki(lms, text, funde)
    assert _zustand(erg, text, wert) == "geschwaerzt", _uebersicht(erg)     # der Wert selbst bleibt geschwärzt
    assert _zustand(erg, text, wort) == "angeboten", _uebersicht(erg)       # die andere Stelle: angeboten, nicht frei


@pytest.mark.parametrize("text, funde, wort", [
    # Gegenproben: steht das Wort nur an Sachstellen, verwirft die Schutzregel den Wert wie bisher und bietet das Wort
    # an (V-T8-04) – nicht mehr; ein Wort ohne Namenslesart (Anrede) wird nicht angeboten
    ("Schadenbericht. Bei starkem Wasser lief es über den Wasser in den Keller.", [("den Wasser", "geburtsdatum")],
     "Wasser"),
    ("Schadenbericht. Im Garten liegt Laub, der Schaden liegt hinter dem Garten.", [("dem Garten", "geburtsdatum")],
     "Garten"),
])
def test_t805_weitergabe_gegenprobe_nur_sachstellen(lms, text, funde, wort):
    erg = _mit_ki(lms, text, funde)
    assert _zustand(erg, text, wort) == "angeboten", _uebersicht(erg)


def test_t805_weitergabe_gegenprobe_kein_name():
    """Ein Wort ohne Namenslesart (Anrede) wird auch aus einem behaltenen Wert nicht angeboten."""
    assert kd.nie_frei_anbieten("den Herrn", kd.zerlegen("geburtsdatum", "den Herrn")) == []
