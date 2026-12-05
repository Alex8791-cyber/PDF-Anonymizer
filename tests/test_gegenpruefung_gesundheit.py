"""Nachbesserung 10 nach der Gegenprüfung, Strang Gesundheitsdaten (Entscheidung Nr. 2 des Maklers vom 27.11.).

Befunde: GP-L06 und GU-04 (stille Lecks: seit „Hoch“ Gesundheitsdaten schwärzt, fehlte der Dokumentgrund für die
nicht erkannten Gesundheitsangaben im selben Dokument), GP-V02 (Krankheiten, Zustände und ICD-Codes ohne Kontextwort
in Dokumenten mit Personenbezug), GU-05 bis GU-09 (Über-Schwärzung allgemeiner Fachbegriffe: nur „schwärzen ->
melden“, nie „frei“). Je Befund: die Zeile der Prüfer, Abwandlungen und nicht geheime Gegenproben.
Alle Personen, Nummern, Diagnosen und Anschriften sind frei erfunden."""

import pymupdf as fitz
import pytest

from anonymisierer import auftrag, muster
from anonymisierer.analyse import analysiere_pdf, analysiere_text
from anonymisierer.schwaerzung import schwaerze_pdf

ALLE = {k for k, _, _, _, an in muster.KATEGORIEN}
GRUND_GESCHWAERZT = "Gesundheitsdaten (Art. 9 DSGVO) geschwärzt"
GRUND_LESBAR = "Gesundheitsdaten bzw. Religion (Art. 9 DSGVO) nicht geschwärzt – lesbar"


# ----------------------------------------------------------------------
# Hilfsfunktionen
# ----------------------------------------------------------------------
def _aktive(profil):
    if profil == "hoch":
        return auftrag.standard_kategorien()
    return auftrag.stufe_kategorien(auftrag.PROFILE, profil, ALLE)


def _funde(text, profil="hoch"):
    return analysiere_text(text, _aktive(profil), [], [], profil=profil)


def _gesundheit(funde):
    return [f for f in funde if f["kategorie"] in muster.GESUNDHEIT]


def _zustand(text, wert, profil="hoch") -> str:
    """„geschwaerzt“ (eine angehakte Stelle enthält den Wert), „angeboten“ (nur abgewählt angeboten) oder „frei“."""
    funde = _funde(text, profil)
    an = [st["text"] for f in funde for st in f["stellen"] if st.get("an", True)]
    aus = [st["text"] for f in funde for st in f["stellen"] if not st.get("an", True)]
    if any(wert in s for s in an):
        return "geschwaerzt"
    if any(wert in s for s in aus):
        return "angeboten"
    return "frei"


def _pdf(pfad, zeilen, groesse=10):
    """Textebenen-PDF, eine Seite, je Zeile ein insert_text (Spalten mit "\\t\\t")."""
    doc = fitz.open()
    seite = doc.new_page(width=595, height=842)
    for i, zeile in enumerate(zeilen):
        teile = zeile.split("\t\t")
        for k, teil in enumerate(teile):
            if teil:
                seite.insert_text(((60, 250, 420)[k] if len(teile) > 1 else 60, 80 + 16 * i), teil,
                                  fontsize=groesse, fontname="helv")
    doc.save(pfad)
    doc.close()
    return pfad


def _oberflaeche(tmp_path, zeilen, profil="hoch", freigabe=auftrag.STANDARD_FREIGABE):
    """Oberflächen-Weg wie gui: Analyse, Häkchen nach der Analyse, Auftrag, Schwärzung."""
    pdf = _pdf(tmp_path / "ein.pdf", zeilen)
    e = analysiere_pdf(pdf, _aktive(profil), [], [], profil=profil)
    assert not e.get("fehler"), e.get("fehler")
    a, _ = auftrag.standard_auftrag(e, schwaerze_pdf)
    p = auftrag.schwaerz_parameter(a, freigabe, profil, schwaerze_pdf)
    s = schwaerze_pdf(pdf, a["funde"], ziel_ordner=tmp_path / "aus", **p)
    assert not s.get("fehler"), s.get("fehler")
    with fitz.open(s["ausgabe"]) as d:
        text = "\n".join(seite.get_text() for seite in d)
    return e, s, text


# ----------------------------------------------------------------------
# GP-L06, GU-04: geschwärzte Gesundheitsdaten lassen einen Prüfgrund stehen (nicht erkannte Angaben im Umfeld)
# ----------------------------------------------------------------------
@pytest.mark.parametrize("zeilen, lesbar", [
    # GU-04 d02: Procedere hinter der erkannten Diagnose („Gipsschiene“ ist kein Begriff der Wissensbasis)
    (["Entlassungsbericht", "Patientin: Veronika Lechleitner, geb. 30.01.1959",
      "Entlassungsdiagnose: distale Radiusfraktur rechts (S52.51)",
      "Procedere: Gipsschiene für 2 Wochen, danach Wiedervorstellung"], "Wiedervorstellung"),
    # GU-04 d04: Heil- und Kostenplan
    (["Heil- und Kostenplan", "Patient: Ferdinand Moosrainer, geb. 12.12.1969",
      "Diagnose: Pulpitis (K04.0)", "Geplante Versorgung: Vollkeramikkrone 46"], "Vollkeramikkrone"),
    # GU-04 a03: nicht medizinischer Wert im selben Dokument (Beruf) bleibt über den Grund sichtbar
    (["Antrag Risikolebensversicherung", "Versicherte Person: Raphael Zehetmair",
      "Diagnose: Leistenbruch links, Operation 03/2023", "Medikation: Pantoprazol 20 mg täglich"], "03/2023"),
])
@pytest.mark.parametrize("profil", ["hoch", "maximal"])
def test_gp_l06_gu04_geschwaerzte_gesundheitsdaten_behalten_pruefgrund(tmp_path, zeilen, lesbar, profil):
    e, s, text = _oberflaeche(tmp_path, zeilen, profil, freigabe=False)
    assert any(st.get("an", True) for f in _gesundheit(e["funde"]) for st in f["stellen"]), e["funde"]
    assert s["status"] == "pruefen", (s["status"], s["pruefen_gruende"])
    assert any(g.startswith(GRUND_GESCHWAERZT) for g in s["pruefen_gruende"]), s["pruefen_gruende"]
    assert lesbar in text


def test_gp_l06_grund_auch_neben_der_freigabe(tmp_path):
    """Mit „Freigabe vor Weitergabe“ (Standard) nennt die Ausgabe den Grund, nicht nur „Freigabe ausstehend“ – sonst
    zählt die Oberfläche die Datei als „nur Freigabe offen“ (Prüfer: sicht-D -> STILL)."""
    e, s, _ = _oberflaeche(tmp_path, ["Notiz BU-Antrag", "Patientin: Eva Lorch",
                                      "Diagnose: Mammakarzinom links (C50.9)", "Nachsorge im Brustzentrum"])
    assert any(g.startswith(GRUND_GESCHWAERZT) for g in s["pruefen_gruende"]), s["pruefen_gruende"]
    assert not auftrag.nur_freigabe_offen(s, auftrag.ausgabe_status(s))


def test_gp_l06_ohne_gesundheitsdaten_kein_grund(tmp_path):
    _, s, _ = _oberflaeche(tmp_path, ["Kündigung Hausratversicherung", "Versicherungsnehmer: Eva Lorch",
                                      "Vertrag HR 2210 7745 zum 31.12.2026"], freigabe=False)
    assert not any("Gesundheitsdaten" in g for g in s["pruefen_gruende"]), s["pruefen_gruende"]


def test_gp_l06_ausgewogen_bleibt_beim_grund_lesbar(tmp_path):
    """„Ausgewogen“ bietet Gesundheitsdaten nur an: der bisherige Grund „nicht geschwärzt – lesbar“ bleibt."""
    _, s, text = _oberflaeche(tmp_path, ["Antrag Berufsunfähigkeit", "Versicherte Person: Kreszentia Gschwandtner",
                                         "Diagnose: Diabetes mellitus Typ 2 seit 2019"], "ausgewogen", freigabe=False)
    assert GRUND_LESBAR in s["pruefen_gruende"], s["pruefen_gruende"]
    assert "Diabetes" in text


# ----------------------------------------------------------------------
# GP-V02: Krankheiten, Zustände, Befunde und ICD-Codes ohne Kontextwort in Dokumenten mit Personenbezug
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, wert", [
    # Prüfer- und Gegenprüfer-Sätze (Begriff der Wissensbasis, der Satz schreibt ihn der Person zu)
    ("Frau Eva Lorch hat Krebs.", "Krebs"),
    ("Herr Peter Quandel hatte einen Schlaganfall.", "Schlaganfall"),
    ("Herr Quandel hat Morbus Crohn.", "Morbus Crohn"),
    ("Unsere Tochter Lena Quandel hat ADHS.", "ADHS"),
    ("Frau Lorch hat eine Penicillinallergie.", "Penicillinallergie"),
    ("Herr Quandel hat Heuschnupfen und eine Laktoseintoleranz.", "Laktoseintoleranz"),
    ("Herr Quandel ist schwerbehindert, GdB 50, Merkzeichen G.", "GdB 50"),
    ("Herr Kurt Seidl hat einen GdB von 70.", "GdB von 70"),
    ("Herr Malte Brenninger hat Lungenkrebs im Endstadium.", "Lungenkrebs"),
    ("Frau Sabine Ortlieb hatte im März einen Herzinfarkt.", "Herzinfarkt"),
    ("Herr Paul Lechner hat Demenz und lebt im Pflegeheim.", "Demenz"),
    ("Herr Felix Brandl spritzt täglich Insulin.", "Insulin"),
    ("Herr Jan Mayr nimmt Marcumar.", "Marcumar"),
    ("Bei Frau Lorch wurde eine Knie-TEP rechts eingesetzt.", "Knie-TEP"),
    ("Frau Lorch ist dreimal wöchentlich zur Dialyse.", "Dialyse"),
    ("Herr Quandel nimmt bei Bedarf Ibuprofen 600.", "Ibuprofen 600"),
    # Wortbildung aus der Wissensbasis
    ("Frau Lorch ist zuckerkrank.", "zuckerkrank"),
    ("Frau Lorch ist depressiv.", "depressiv"),
    ("Frau Lorch ist in der 24. Schwangerschaftswoche.", "Schwangerschaftswoche"),
    ("Unser Kunde Herr Udo Pfaffenrot ist seit 2019 Diabetiker.", "Diabetiker"),
    ("Die Tochter Mia Gerstl ist Epileptikerin.", "Epileptikerin"),
    ("Frau Karin Weißgerber nimmt Antidepressiva.", "Antidepressiva"),
    ("Herr Erich Moosbauer ist seit dem Unfall querschnittsgelähmt.", "querschnittsgelähmt"),
    ("Frau Mara Stöckl ist magersüchtig.", "magersüchtig"),
    ("Herr Lars Kämmerer ist alkoholkrank und in Therapie.", "alkoholkrank"),
    ("Frau Lea Wimmer ist im fünften Monat schwanger.", "schwanger"),
    ("Herr Otto Lindner ist Dialysepatient.", "Dialysepatient"),
    ("Frau Hanna Reisinger ist in psychotherapeutischer Behandlung.", "psychotherapeutischer"),
    # Abwandlungen (andere Wörter derselben Bildung, andere Satzstellung)
    ("Herr Jonas Feldmeier ist Asthmatiker.", "Asthmatiker"),
    ("Frau Ida Kronberger ist seit Jahren Rheumatikerin.", "Rheumatikerin"),
    ("Herr Tobias Rainer ist spielsüchtig.", "spielsüchtig"),
    ("Frau Greta Moser ist drogenabhängig.", "drogenabhängig"),
    ("Herr Anton Steiner hat eine Sellerieallergie.", "Sellerieallergie"),
    ("Herr Vitus Rauchenberger ist Krebspatient.", "Krebspatient"),
    ("Frau Selma Hinterberger ist dement.", "dement"),
    ("Herr Kilian Bauernfeind bekommt Antiepileptika.", "Antiepileptika"),
    ("Frau Lisa Graswald ist Allergikerin.", "Allergikerin"),
    ("Ich habe seit 2020 Migräne.", "Migräne"),
    ("Schadenmeldung\nGeschädigte: Rosalinde Kaltenegger\nSie erlitt eine Prellung der Hüfte.", "Prellung"),
    ("Wir wussten nicht, dass Herr Meier Diabetiker ist.", "Diabetiker"),
    ("Mein Mann leidet seit Jahren an Rheuma.", "Rheuma"),
    ("Frau Lorch: Kaiserschnitt 2024", "Kaiserschnitt"),
    ("Herr Quandel: Tavor 1 mg bei Panikattacken", "Panikattacken"),
    ("Herr Quandel: Größe 182 cm / 104 kg, BMI 31,4", "104 kg"),
])
def test_gp_v02_gesundheitsdaten_einer_person_werden_geschwaerzt(text, wert):
    assert _zustand(text, wert) == "geschwaerzt", _funde(text)


@pytest.mark.parametrize("text, wert", [
    ("Diagnosen Herr Quandel: F43.1, S83.2", "F43.1"),
    ("Diagnosen Herr Quandel: F43.1, S83.2", "S83.2"),
    ("Befund Herr Quandel: C50.9", "C50.9"),
    ("Frau Lorch: Z34.0 laut Mutterpass", "Z34.0"),
    ("Herr Quandel – F10.2 laut Arztbrief", "F10.2"),
    ("Frau Lorch, AU wegen J45.0", "J45.0"),
    ("Bei Herrn Max Huber wurde C34.1 festgestellt.", "C34.1"),
    ("AU-Bescheinigung Eva Lorch: F41.0 G", "F41.0"),
    # Abwandlungen
    ("Frau Mia Holler, Krankmeldung wegen K35.8", "K35.8"),
    ("Herr Kurt Brandner – M54.5 laut Hausarzt", "M54.5"),
    ("Medikation Frau Lorch: Metformin 1000 mg", "Metformin"),
])
def test_gp_v02_icd_codes_im_gesundheitszusammenhang(text, wert):
    assert _zustand(text, wert) == "geschwaerzt", _funde(text)


@pytest.mark.parametrize("text, wert", [
    # Codegestalt ohne Gesundheitsbezug: Artikel, Tarif, Raum, Kapitel, Sitzplatz, Kfz-Typ (nicht geheim)
    ("Herr Meier bestellt Artikel F43.1 nach.", "F43.1"),
    ("Frau Lorch wählt Tarif T30.1 ab Januar.", "T30.1"),
    ("Raum B12.3 ist für Herrn Meier reserviert.", "B12.3"),
    ("Herr Meier, siehe Kapitel A10.2 der Bedienungsanleitung.", "A10.2"),
    ("Frau Lorch sitzt auf Platz F12 im Bus.", "F12"),
    ("Herr Meier fährt einen BMW E46.", "E46"),
    ("Gemäß § 15 VVG und DIN EN 1090 ist der Antrag von Herrn Meier vollständig.", "1090"),
])
def test_gp_v02_gegenproben_codes_ohne_gesundheitsbezug(text, wert):
    assert _zustand(text, wert) == "frei", _funde(text)


@pytest.mark.parametrize("wort", [
    "Diabetiker", "Epileptikerin", "Asthmatiker", "Rheumatikerin", "Alkoholiker", "Allergikerin", "allergisch",
    "epileptisch", "depressiv", "zuckerkrank", "alkoholkrank", "magersüchtig", "spielsüchtig", "alkoholabhängig",
    "drogenabhängig", "querschnittsgelähmt", "schwanger", "Schwangere", "dement", "Sellerieallergie",
    "Schwangerschaftswoche", "Dialysepatient", "Krebspatientin", "Asthmaanfall", "psychotherapeutischer"])
def test_gp_v02_wortbildung_aus_der_wissensbasis(wort):
    from anonymisierer.detektoren import wissen_kontext as wk
    assert wk._ableitung(wort) == "diagnose", wort


@pytest.mark.parametrize("wort", [
    # Gegenproben: gleiche Endungen, aber keine Gesundheitsangabe
    "Techniker", "Politiker", "Kosmetikerin", "Mechaniker", "Elektriker", "Choleriker", "eifersüchtig",
    "sehnsüchtig", "einkommensabhängig", "unabhängig", "Desinfektion", "Kooperation", "praktisch", "technisch",
    "kritisch", "positiv", "negativ", "aktiv", "kompetent", "permanent", "Bereitschaft", "Versicherungsschwindel",
    "Krebsvorsorge", "Krebsversicherung", "Journalist", "Optimist", "Fußballspieler", "Tarifwechsel"])
def test_gp_v02_wortbildung_gegenproben(wort):
    from anonymisierer.detektoren import wissen_kontext as wk
    assert wk._ableitung(wort) is None, wort


@pytest.mark.parametrize("text, wort", [
    ("Herr Meier ist eifersüchtig.", "eifersüchtig"),
    ("Frau Lorch ist kompetent und positiv gestimmt.", "kompetent"),
    ("Herr Meier ist Techniker bei der Stadtwerke Rosenheim GmbH.", "Techniker"),
    ("Herr Meier hat Anspruch auf eine Beitragsrückerstattung.", "Beitragsrückerstattung"),
])
def test_gp_v02_gegenproben_ohne_gesundheitsfund(text, wort):
    assert not any(wort in st["text"] for f in _gesundheit(_funde(text)) for st in f["stellen"]), _funde(text)


def test_gp_v02_begriff_ohne_zusammenhang_nur_mit_personenbezug_gemeldet():
    """Ein Begriff der Wissensbasis ganz ohne Kontextwort: im Dokument mit Personenbezug angeboten (Meldung, Art.-9-
    Grund), ohne Personenbezug nichts (wie bisher). „Maximal“ schwärzt ihn mit Personenbezug."""
    mit = ("Schadenmeldung Privathaftpflicht\nGeschädigte: Rosalinde Kaltenegger\n"
           "Folge: Prellung der Hüfte, Brille kaputt.")
    assert _zustand(mit, "Prellung") == "angeboten"
    assert _zustand(mit, "Prellung", "maximal") == "geschwaerzt"
    assert _zustand(mit, "Prellung", "ausgewogen") == "angeboten"
    ohne = "Merkblatt zur Hausratversicherung\nEine Prellung beim Umzug ist kein Hausratschaden."
    for profil in ("hoch", "maximal", "ausgewogen"):
        assert _zustand(ohne, "Prellung", profil) == "frei", profil


@pytest.mark.parametrize("text, wert", [
    ("Gesundheitsfragen Peter Quandel\nSchwerbehinderung? [X] ja, GdB 70", "GdB 70"),
    ("Antrag BU – Peter Quandel\nFrage 2: Bestehen Krankheiten?\nJa: Depression seit 2019", "Depression"),
    ("Gesundheitsfragen zur Person Peter Quandel\n1. Bestehen Krankheiten? [X] Ja [ ] Nein\n"
     "Wenn ja: Asthma bronchiale seit 2010", "Asthma"),
    ("Antrag Risikoleben – Eva Lorch\nNehmen Sie regelmäßig Medikamente ein?  ja – Pantoprazol 20 mg täglich",
     "Pantoprazol"),
    ("Antrag Berufsunfähigkeitsversicherung – Gesundheitsfragen\nZu versichernde Person: Theresa Lechner\n"
     "Angaben: 2023 Bandscheibenvorfall L4/L5, 12 Sitzungen Physiotherapie, seitdem beschwerdefrei",
     "Bandscheibenvorfall"),
])
def test_gp_v02_antworten_auf_gesundheitsfragen_bleiben_geschwaerzt(text, wert):
    assert _zustand(text, wert) == "geschwaerzt", _funde(text)


# GP-V02 (Rest): Angaben ohne Begriff der Wissensbasis – Messwert mit medizinischer Einheit, Laborwert hinter einem
# Gesundheits-Etikett, prädikatives Adjektiv einer Diagnose, Fachgebiet als Ort der Behandlung
@pytest.mark.parametrize("text, wert", [
    ("Herr Quandel: Blutdruck 165/100 mmHg", "165/100 mmHg"),
    ("Bei Frau Sieglinde Ortner wurde ein Blutzucker von 182 mg/dl gemessen.", "182 mg/dl"),
    ("Patient: Kurt Ebner\nNüchternglukose 6,9 mmol/l, Kreatinin 98 µmol/l", "6,9 mmol/l"),
    ("Befund Herr Quandel: HbA1c 8,2 %", "HbA1c 8,2 %"),
    ("Patient: Kurt Ebner\nLaborwerte:\n- CRP 12 mg/l\n- TSH 3,1 mU/l", "CRP 12 mg/l"),
    ("Patient: Kurt Ebner\nLaborwerte:\n- CRP 12 mg/l\n- TSH 3,1 mU/l", "TSH 3,1 mU/l"),
    ("Herr Leo Pichler ist bipolar.", "bipolar"),
    ("Telefonnotiz\nHerr Leo Pichler ist bipolar.", "bipolar"),
    ("Frau Anja Brettschneider war lange zwanghaft, sagt ihr Mann.", "zwanghaft"),
    ("Herr Quandel war 6 Wochen stationär in der Psychiatrie.", "Psychiatrie"),
    ("Mein Sohn Tim Ebner wurde in die Neurologie eingewiesen.", "Neurologie"),
    ("Frau Erna Lindl ist seit Mai in der Orthopädie in Behandlung.", "Orthopädie"),
])
def test_gp_v02_angaben_ohne_begriff_der_wissensbasis_geschwaerzt(text, wert):
    assert _zustand(text, wert) == "geschwaerzt", _gesundheit(_funde(text))


@pytest.mark.parametrize("text, wert, zustand", [
    # Abnahme 10 (A10-V01): mit einem Behandlungswort im Satz („nimmt Tabletten“) ist die Lesart klar – geschwärzt
    ("Mein Mann Peter Quandel hat Zucker und nimmt Tabletten.", "Zucker", "geschwaerzt"),
    ("Mein Mann Peter Quandel hat leider Zucker, sagt er.", "Zucker", "angeboten"),
    ("Meine Frau Erna Quandel hat schon Glasknochen.", "Glasknochen", "angeboten"),
])
def test_gp_v02_umgangssprachliche_kurzform_nur_gemeldet(text, wert, zustand):
    """„Zucker“ (für Zuckerkrankheit) ist mehrdeutig und auch Familienname: nur melden (P2), „Maximal“ schwärzt. (Hält
    die Namenserkennung das Wort für einen Namen – „Herr Kurt Ebner hat seit Jahren Zucker.“ –, ist es geschwärzt.)
    Steht ein Behandlungswort im Satz (Tabletten, Insulin, Arzt …), ist es geschwärzt (A10-V01)."""
    assert _zustand(text, wert) == zustand, _gesundheit(_funde(text))
    assert _zustand(text, wert, "maximal") == "geschwaerzt"
    assert _zustand(text.replace(" hat ", " kauft "), wert) == "frei"     # Gegenprobe: kein Leiden


@pytest.mark.parametrize("text, wert", [
    ("Reifendruck 2,4 bar, Luftdruck 1013 hPa, Nitrat 25 mg/l, Blei 8 µg/l.", "25 mg/l"),
    ("Der Motor des Herrn Kurt Ebner leistet 110 kW bei 4000 U/min.", "4000"),
    ("Herr Dr. Ingo Weber ist Oberarzt in der Psychiatrie.", "Psychiatrie"),
    ("Herr Max Kühne arbeitet seit 2019 in der Radiologie.", "Radiologie"),
    ("Die Klinik für Psychiatrie bietet Gruppentherapie an.", "Psychiatrie"),
    ("Frau Eva Lorch hat Chirurgie studiert.", "Chirurgie"),
    ("Herr Kurt Ebner ist sehr regional verwurzelt.", "regional"),
    ("Die Aufteilung der Vertriebsgebiete ist regional.", "regional"),
    ("Herr Meier hat Grund und Boden geerbt.", "Grund"),
    ("Frau Eva Lorch hat Herz und Verstand.", "Herz"),
    ("Tarif ZahnPlus: Laborkosten 80 %, GOZ bis 3,5-fach", "80 %"),
])
def test_gp_v02_angaben_ohne_begriff_der_wissensbasis_gegenproben(text, wert):
    treffer = [f for f in _gesundheit(_funde(text)) if any(wert in st["text"] for st in f["stellen"])]
    assert not treffer, treffer


# ----------------------------------------------------------------------
# GU-05: Tarif- und Leistungsbeschreibung im Kundenbrief – melden statt schwärzen (nur „schwärzen -> melden“)
# Nachbesserung 11, Runde 1 (Torverletzungen V-A10-01/02): nur noch ohne Person im Dokument; nennt der Brief eine Person,
# ist die Beschreibung an sie gerichtet – geschwärzt wie auf dad88a5 (offene Maklerfrage GU-05: schützende Voreinstellung)
# ----------------------------------------------------------------------
KUNDENBRIEF_TARIF = ("Sehr geehrte Frau Wimmersberger,\n"
                     "wie besprochen fasse ich die Leistungen Ihres neuen Tarifs zusammen:\n"
                     "Ihr Tarif erstattet Zahnersatz zu 80 % der Rechnung.\n"
                     "Zahnbehandlung und Wurzelbehandlung werden zu 100 % erstattet.\n"
                     "Professionelle Zahnreinigung bis 120 EUR je Kalenderjahr.\n"
                     "Psychotherapie ist bis 20 Sitzungen je Kalenderjahr versichert.\n"
                     "Leistungen bei Demenz werden bereits ab Pflegegrad 2 erbracht.")


@pytest.mark.parametrize("wert", ["Zahnersatz", "Wurzelbehandlung", "Zahnreinigung", "Psychotherapie", "Demenz"])
def test_gu05_tarifbeschreibung_im_kundenbrief_an_person_geschwaerzt(wert):
    """Nachbesserung 11, Runde 1 (V-A10-01/02): der Brief nennt Frau Wimmersberger – in „Hoch“ geschwärzt wie auf
    dad88a5 (bis 679aaea als GU-05-Tausch angeboten)."""
    funde = _funde(KUNDENBRIEF_TARIF)
    assert any(f["kategorie"] == "namen" and f["text"] == "Wimmersberger" and all(st["an"] for st in f["stellen"])
               for f in funde), funde
    assert _zustand(KUNDENBRIEF_TARIF, wert) == "geschwaerzt", _gesundheit(funde)
    # „Maximal“ schwärzt sie weiter, „Ausgewogen“ bietet sie weiter an
    assert _zustand(KUNDENBRIEF_TARIF, wert, "maximal") == "geschwaerzt"
    assert _zustand(KUNDENBRIEF_TARIF, wert, "ausgewogen") == "angeboten"


@pytest.mark.parametrize("wert", ["Zahnersatz", "Wurzelbehandlung", "Zahnreinigung", "Psychotherapie", "Demenz"])
def test_gu05_gegenprobe_tarifbeschreibung_ohne_person_angeboten(wert):
    """Gegenprobe zu V-A10-01/02: derselbe Brief ohne Namen in der Anrede nennt keine Person – die reine
    Tarifbeschreibung bleibt angeboten (GU-05), „Maximal“ schwärzt sie."""
    text = KUNDENBRIEF_TARIF.replace("Sehr geehrte Frau Wimmersberger,", "Sehr geehrte Damen und Herren,")
    funde = _funde(text)
    assert _zustand(text, wert) == "angeboten", _gesundheit(funde)
    fund = next(f for f in _gesundheit(funde) if wert in f["text"])
    assert "möglicherweise Gesundheitsdaten" in fund["hinweis"]
    assert _zustand(text, wert, "maximal") == "geschwaerzt"


@pytest.mark.parametrize("text, wert", [
    # Gegenproben: Ereignis, Abrechnung, Personenbezug im Satz – bleibt geschwärzt
    ("Sehr geehrte Frau Obermaier,\nfür Ihre Wurzelbehandlung vom 12.03.2026 erstatten wir 80 Prozent der Rechnung "
     "über 412,00 Euro.", "Wurzelbehandlung"),
    ("Sehr geehrte Frau Obermaier,\nIhre Wurzelbehandlung wurde zu 80 % erstattet.", "Wurzelbehandlung"),
    ("Leistungsabrechnung vom 15.11.2026\nVersicherte Person: Clara Wiesmüller\n"
     "Hinweis: Physiotherapie wird nach Ihrem Tarif zu 80 % erstattet.", "Physiotherapie"),
    ("Sehr geehrter Herr Meier,\nFrau Meier hat Krebs, ihr Tarif zahlt 50.000 EUR.", "Krebs"),
    ("Versicherte Person: Herr Thomas Meier, geb. 12.03.1971\nPhysiotherapie 6 Sitzungen, erstattet 180,00 EUR",
     "Physiotherapie"),
    ("Sehr geehrter Herr Meier,\nseit 2024 bekommen Sie Psychotherapie, Ihr Tarif erstattet 80 %.",
     "Psychotherapie"),
])
def test_gu05_gegenproben_persoenliche_angaben_bleiben_geschwaerzt(text, wert):
    assert _zustand(text, wert) == "geschwaerzt", _funde(text)


# ----------------------------------------------------------------------
# GU-06: Tarifübersicht mit Organen in den Pflichtangaben, Bedingungen und Produktinformationsblätter
# ----------------------------------------------------------------------
# Pflichtangaben als eigener Fußblock (Leerzeile davor): Nr. 6 in der engen Form des Strangs Organe greift – nur dann
# sind die Organnamen lesbar und zählen nicht als Personenbezug
TARIF_MIT_ORGANEN = ("Leistungsübersicht Krankheitskostentarif ComfortMed 600\n"
                     "Psychotherapie\t\t100 %\t\t50 Sitzungen je Jahr\n"
                     "Physiotherapie, Massagen\t\t80 %\t\tnach Verordnung\n"
                     "Zahnersatz, Implantate\t\t75 %\n\n"
                     "Isartal Lebensversicherung AG · Sitz: Freising · Amtsgericht München HRB 204411\n"
                     "Vorstand: Dr. Cornelius Waldhäusl (Vorsitzender), Henrike Stadlmayr, Ottmar Brandlhuber")
# dieselbe Übersicht ohne eigenen Fußblock: die engen Organ-Spannen greifen nicht (im Textmodell nur ein Block) – die
# Namen bleiben geschwärzt und sind ein Personenbezug (Zusammenführung Nachbesserung 10, Prüfpunkt a)
TARIF_ORGANE_OHNE_FUSSBLOCK = TARIF_MIT_ORGANEN.replace("\n\n", "\n")


@pytest.mark.parametrize("wert", ["Psychotherapie", "Physiotherapie", "Zahnersatz"])
def test_gu06_organe_sind_kein_personenbezug(wert):
    funde = _funde(TARIF_MIT_ORGANEN)
    assert _zustand(TARIF_MIT_ORGANEN, wert) == "angeboten", _gesundheit(funde)
    organe = [f for f in funde if f["kategorie"] == "namen"]
    assert organe and not any(st["an"] for f in organe for st in f["stellen"]), organe


@pytest.mark.parametrize("wert", ["Physiotherapie", "Zahnersatz"])
def test_gu06_ohne_enge_organform_namen_geschwaerzt_kein_personenbezug(wert):
    """Ohne die enge Form der Nr. 6 bleiben die Namen geschwärzt. Abnahme 10 (A10-UE-02): Als Organe der Pflichtangaben
    (Zeile „Vorstand:“ in einem Text mit Amtsgericht/HRB) sind sie trotzdem kein Personenbezug für Nr. 2 – die nur
    vermuteten Fachbegriffe der Tarifübersicht werden angeboten wie mit Fußblock (bis 0.9.1: geschwärzt; Tausch
    schwärzen -> anbieten). Steht dieselbe Person als Kundin da, bleibt der Bezug (Gegenprobe unten)."""
    funde = _funde(TARIF_ORGANE_OHNE_FUSSBLOCK)
    organe = [f for f in funde if f["kategorie"] == "namen"]
    assert organe and all(st["an"] for f in organe for st in f["stellen"]), organe
    assert _zustand(TARIF_ORGANE_OHNE_FUSSBLOCK, wert) == "angeboten", _gesundheit(funde)
    assert _zustand(TARIF_ORGANE_OHNE_FUSSBLOCK, wert, "maximal") == "geschwaerzt"


def test_gu06_gegenprobe_organ_ist_auch_kundin():
    """Steht dieselbe Person auch als Kundin im Dokument, ist sie kein Organ – der Personenbezug bleibt, ein nur
    vermuteter Fachbegriff wird geschwärzt."""
    text = ("Kundin: Henrike Stadlmayr\nAmbulante Physiotherapie nach Verordnung\n"
            "Isartal Lebensversicherung AG · Sitz: Freising · Amtsgericht München HRB 204411\n"
            "Vorstand: Dr. Cornelius Waldhäusl (Vorsitzender), Henrike Stadlmayr")
    assert _zustand(text, "Stadlmayr") == "geschwaerzt", _funde(text)
    assert _zustand(text, "Physiotherapie") == "geschwaerzt", _funde(text)


def _produktinformation(ausschluss):
    return ("Produktinformationsblatt Krankentagegeldversicherung Tarif KT\nWas ist versichert?\n"
            "Verdienstausfall bei Arbeitsunfähigkeit infolge Krankheit oder Unfall.\nWas ist nicht versichert?\n"
            f"- Arbeitsunfähigkeit wegen {ausschluss},\n"
            "- Kur- und Sanatoriumsbehandlung sowie Rehabilitationsmaßnahmen,\n"
            "- Arbeitsunfähigkeit während Mutterschutz und Schwangerschaft.\n"
            "Wartezeiten: allgemein drei Monate, für Psychotherapie, Entbindung\nund Zahnbehandlung acht Monate.")


def test_gu06_produktinformation_mit_moeglichem_namen_geschwaerzt():
    """Nachbesserung 11, Runde 5 (V-TW5-03): „Sucht“ mitten im Satz (klein häufiger: „sucht“) und das unbekannte
    „Entziehungskuren“ sind nicht positiv kein Name – das Dokument kann eine Person nennen, die Begriffe werden
    geschwärzt (vorher angeboten; Schutz steigt, wie dad88a5). Dasselbe Blatt mit belegten Wörtern bleibt angeboten
    (test_gu06_bedingungen_und_produktinformation_angeboten)."""
    text = _produktinformation("Sucht und Entziehungskuren")
    for wert in ("Schwangerschaft", "Psychotherapie", "Entbindung"):
        assert _zustand(text, wert) == "geschwaerzt", (wert, _gesundheit(_funde(text)))


@pytest.mark.parametrize("text, werte", [
    (_produktinformation("Suchterkrankungen und Entzugsbehandlungen"),
     ["Schwangerschaft", "Psychotherapie", "Entbindung"]),
    ("§ 2 Leistungsvoraussetzungen\nWer sechs Monate ununterbrochen krankgeschrieben ist, etwa nach einem "
     "Bandscheibenvorfall oder einer Depression, erhält die Rente.", ["Bandscheibenvorfall", "Depression"]),
    ("Allgemeine Bedingungen für die Berufsunfähigkeitsversicherung (Auszug)\n"
     "Ist die versicherte Person sechs Monate ununterbrochen arbeitsunfähig krankgeschrieben, etwa wegen einer "
     "Depression, erhält sie die Rente.", ["Depression"]),
])
def test_gu06_bedingungen_und_produktinformation_angeboten(text, werte):
    for wert in werte:
        assert _zustand(text, wert) in ("angeboten", "frei"), (wert, _gesundheit(_funde(text)))
        assert _zustand(text, wert, "maximal") == "geschwaerzt", wert


def test_gu06_gegenprobe_dieselben_worte_ueber_eine_person():
    text = "Herr Meier ist seit sechs Monaten krankgeschrieben, nach einem Bandscheibenvorfall."
    assert _zustand(text, "Bandscheibenvorfall") == "geschwaerzt", _funde(text)


@pytest.mark.parametrize("name", ["Max Quandel", "Rosa Lindinger", "Eva Quandel"])
def test_gu06_gegenprobe_titel_wie_bedingungen_mit_namen(name):
    """Ein Titel wie „Leistungsübersicht“ ohne Personenzeile macht kein Bedingungsdokument, wenn ein Name dasteht –
    auch mit mehrdeutigem Vornamen („Max“, „Rosa“): Gegenprobe g_13 der Gegenprüfung (dad88a5 schwärzte)."""
    text = (f"Leistungsübersicht Juni\nDepression bei {name}\nPhysiotherapie bei {name}, ambulant\n"
            f"Reha nach Bandscheibenvorfall bei {name}")
    for wert in ("Depression", "Physiotherapie", "Bandscheibenvorfall"):
        assert _zustand(text, wert) == "geschwaerzt", (wert, _gesundheit(_funde(text)))


# ----------------------------------------------------------------------
# GU-07: ICD-förmige Codes in Klammern ohne Gesundheitsbezug – melden statt schwärzen
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text, wert", [
    ("Fahrzeug: BMW 320d Touring (G21), Erstzulassung 03/2021, Kilometerstand 48.200", "G21"),
    ("Fahrzeug: BMW 520d Limousine (G30), Leasingvertrag bis 2027", "G30"),
    ("Vorschaden am BMW 118i (F40): Delle an der Heckklappe, Reparatur 1.240 EUR", "F40"),
    ("Gestohlen wurde ein Fernseher Samsung QE65 (Q80), Kaufpreis 1.199 EUR.", "Q80"),
    ("Die Wärmepumpe zeigte die Störung (E45), der Kundendienst kommt am Montag.", "E45"),
    ("Wasserschaden im Besprechungsraum (B12) des Erdgeschosses, Trocknung beauftragt.", "B12"),
    ("Ihr Tarif Komfort (T30) erstattet Brillen bis 300 EUR.", "T30"),
])
def test_gu07_code_in_klammern_ohne_gesundheitsbezug_angeboten(text, wert):
    assert _zustand(text, wert) == "angeboten", _funde(text)
    assert _zustand(text, wert, "maximal") == "geschwaerzt"


def test_gu07_code_neben_moeglichem_namen_geschwaerzt():
    """Nachbesserung 11, Runde 5 (V-TW5-03): „Kratzer“ ist auch ein Familienname der Wissensbasis und steht nicht an
    einer Sachstelle – das Dokument kann eine Person nennen, der Code wird geschwärzt (vorher angeboten; Schutz steigt,
    wie dad88a5). Mit „Delle“ bleibt er angeboten (oben)."""
    text = "Vorschaden am BMW 118i (F40): Kratzer an der Heckklappe, Reparatur 1.240 EUR"
    assert _zustand(text, "F40") == "geschwaerzt", _funde(text)


# Nachbesserung 11, Runde 4 (V-TW4-03): nur ohne Person im Dokument angeboten; im Brief an eine genannte Person bleibt
# ein solcher Code geschwärzt wie auf dad88a5 (Grundsatz G1, registrierte Zeilen 1097–1100 der Tauschliste)
@pytest.mark.parametrize("text, wert", [
    ("Sehr geehrter Herr Vogelsang,\nIhr BMW 320d Touring (G21) ist ab 01.01.2027 in Typklasse 18 eingestuft.",
     "G21"),
    ("Sehr geehrte Frau Pfisterer,\nIhr Mercedes-Benz GLC (X25) ist ab dem 01.01.2027 versichert.", "X25"),
    ("Hallo Frau Brandl,\ndas Hörgerät (E10) ist ersetzt.", "E10"),
])
def test_gu07_code_in_klammern_bei_person_geschwaerzt(text, wert):
    assert _zustand(text, wert) == "geschwaerzt", _funde(text)
    assert _zustand(text, wert, "maximal") == "geschwaerzt"


@pytest.mark.parametrize("text, wert", [
    ("Diagnose: Asthma bronchiale (J45.9)", "J45.9"),
    ("Herr Quandel (E11.9) wird hausärztlich betreut.", "E11.9"),
    ("Distale Radiusfraktur rechts (S52.5) nach Sturz, Patientin Eva Lorch", "S52.5"),
    ("Frau Lorch leidet an einer Erkrankung (F32.1).", "F32.1"),
])
def test_gu07_gegenproben_diagnoseschluessel_in_klammern(text, wert):
    assert _zustand(text, wert) == "geschwaerzt", _funde(text)


# ----------------------------------------------------------------------
# GU-08: Fragetexte von Gesundheitsfragen mit Antwort „nein“ – melden statt schwärzen
# Nachbesserung 11, Runde 1 (V-A10-02): nur noch ohne Person im Dokument; im Antrag einer genannten Person geschwärzt wie
# auf dad88a5 (offene Maklerfrage GU-08: schützende Voreinstellung)
# ----------------------------------------------------------------------
ANTRAG_FRAGEN = (
    "Antrag Risikolebensversicherung\n"
    "Versicherte Person: Raphael Zehetmair, geboren am 11.09.1984\n"
    "a) Leiden oder litten Sie in den letzten 5 Jahren an Herzinfarkt,\n"
    "   Schlaganfall, Krebs, Diabetes oder einer HIV-Infektion?  nein\n"
    "b) Wurden Sie in den letzten 5 Jahren stationär behandelt oder operiert?  ja\n"
    "   Diagnose: Leistenbruch links, Operation 03/2023\n"
    "c) Nehmen Sie regelmäßig Medikamente ein?  ja – Pantoprazol 20 mg täglich\n"
    "3. Wurden Sie in den letzten 10 Jahren wegen psychischer Erkrankungen\n"
    "   (z. B. Depression, Angststörung, Burnout) behandelt?  Antwort: nein")


@pytest.mark.parametrize("wert", ["Herzinfarkt", "Schlaganfall", "Krebs", "Diabetes", "HIV-Infektion", "Depression",
                                  "Angststörung", "Burnout"])
def test_gu08_fragetext_mit_antwort_nein_bei_person_geschwaerzt(wert):
    """Nachbesserung 11, Runde 1 (V-A10-02): der Antrag nennt die versicherte Person – geschwärzt (bis 679aaea als
    GU-08-Tausch angeboten)."""
    assert _zustand(ANTRAG_FRAGEN, wert) == "geschwaerzt", _gesundheit(_funde(ANTRAG_FRAGEN))


@pytest.mark.parametrize("wert", ["Herzinfarkt", "Schlaganfall", "Krebs", "Diabetes", "HIV-Infektion", "Depression",
                                  "Angststörung", "Burnout"])
def test_gu08_gegenprobe_fragetext_mit_antwort_nein_ohne_person_angeboten(wert):
    """Gegenprobe zu V-A10-02: derselbe Antrag ohne Personenzeile – der Fragetext mit „nein“ bleibt angeboten, die
    Angaben zu „ja“ bleiben geschwärzt."""
    text = ANTRAG_FRAGEN.replace("Versicherte Person: Raphael Zehetmair, geboren am 11.09.1984\n", "")
    assert "Zehetmair" not in text
    assert _zustand(text, wert) == "angeboten", _gesundheit(_funde(text))
    assert _zustand(text, wert, "maximal") == "geschwaerzt"
    for antwort in ("Leistenbruch", "Pantoprazol"):
        assert _zustand(text, antwort) == "geschwaerzt", antwort


@pytest.mark.parametrize("wert", ["Leistenbruch", "Pantoprazol", "Zehetmair"])
def test_gu08_antworten_bleiben_geschwaerzt(wert):
    assert _zustand(ANTRAG_FRAGEN, wert) == "geschwaerzt", _funde(ANTRAG_FRAGEN)


@pytest.mark.parametrize("zeile, wert, zustand", [
    ("Herzinfarkt oder Schlaganfall\t\t☐\t\t☒", "Herzinfarkt", "angeboten"),   # Kästchen ja | nein: nein
    ("Sind Sie Raucher?\t\t☐\t\t☒", "Raucher", "angeboten"),
    ("Herzinfarkt oder Schlaganfall\t\t☒\t\t☐", "Herzinfarkt", "geschwaerzt"),  # ja angekreuzt
    ("Leiden Sie an Diabetes?  ja", "Diabetes", "geschwaerzt"),
    ("Leiden Sie an Diabetes?", "Diabetes", "geschwaerzt"),                     # ohne Antwort: im Zweifel schwärzen
    # Nachbesserung 11, Runde 1 (V-A10-02): mit Person geschwärzt (bis 679aaea angeboten); ohne Person angeboten (unten)
    ("Leiden Sie an Diabetes?  [X] Nein", "Diabetes", "geschwaerzt"),
])
def test_gu08_antwort_entscheidet(zeile, wert, zustand):
    text = "Antrag Krankheitskostenversicherung\nName, Vorname: Gernreiter, Sophia\n" + zeile
    assert _zustand(text, wert) == zustand, _funde(text)


@pytest.mark.parametrize("zeile, zustand", [
    ("Leiden Sie an Diabetes?  [X] Nein", "angeboten"),
    ("Leiden Sie an Diabetes?  ☐ ja  ☒ nein", "angeboten"),
    ("Leiden Sie an Diabetes?  ja", "geschwaerzt"),
    ("Leiden Sie an Diabetes?  ☒ ja  ☐ nein", "geschwaerzt"),
])
def test_gu08_gegenprobe_antwort_ohne_person(zeile, zustand):
    """Gegenprobe zu V-A10-02: ohne Person im Dokument entscheidet die Antwort weiter („nein“ angeboten, „ja“
    geschwärzt)."""
    text = "Antrag Krankheitskostenversicherung\n" + zeile
    assert _zustand(text, "Diabetes") == zustand, _funde(text)


def test_gu08_familienname_im_fragetext_nie_frei():
    """„Krebs“ ist auch ein Familienname: im Fragetext mit „nein“ wird er nie „frei“ (hier schwärzt ihn die
    Namenserkennung, sonst bliebe er angeboten)."""
    text = ("Antrag Krankheitskostenversicherung\nName, Vorname: Gernreiter, Sophia\n"
            "Krebs oder Tumorerkrankungen\t\t☐\t\t☒")
    assert _zustand(text, "Krebs") in ("geschwaerzt", "angeboten"), _funde(text)


# ----------------------------------------------------------------------
# GU-09: Fachgebiete im Briefkopf einer Praxis und hinter einem Behandler – melden statt schwärzen
# ----------------------------------------------------------------------
ARZTBERICHT_KOPF = ("Gemeinschaftspraxis für Orthopädie und Unfallchirurgie am Stadtpark\n"
                    "Sportmedizin · Chirotherapie · Akupunktur\n\n"
                    "Ärztlicher Befundbericht zur Vorlage beim Versicherer\n"
                    "Patient: Bernhard Stockinger, geb. 19.04.1976\n"
                    "Diagnosen:\n- Chronische Lumboischialgie rechts (M54.4)\n"
                    "Behandlung seit 09/2024: Akupunktur und Physiotherapie")


def test_gu09_fachgebiete_im_briefkopf_angeboten():
    """Abnahme 10, A10-P03 (verschärft): der Befundbericht nennt einen Patienten – die Leistungsaufzählung im Briefkopf
    verrät seine Behandlung und wird geschwärzt (bis 0.9.1 nur angeboten). Ohne Personenbezug im Dokument bleibt sie
    angeboten (tests/test_n11_gesundheit_ui.py)."""
    assert _zustand(ARZTBERICHT_KOPF, "Chirotherapie") == "geschwaerzt", _gesundheit(_funde(ARZTBERICHT_KOPF))
    # dieselbe Therapie als Behandlung der Person (unter der Personenzeile) bleibt geschwärzt – der Fund gilt dann
    # an allen Stellen (im Zweifel geschwärzt)
    assert _zustand(ARZTBERICHT_KOPF, "Akupunktur") == "geschwaerzt"
    assert _zustand(ARZTBERICHT_KOPF, "Lumboischialgie") == "geschwaerzt"
    assert _zustand(ARZTBERICHT_KOPF, "Physiotherapie") == "geschwaerzt"


def test_gu09_fachgebiet_hinter_behandler_bleibt_geschwaerzt():
    """Nachtrag GU-09 (zweite Gegenprobe „Über“): die Therapieform des Behandlers in einem Vorgang über eine Versicherte
    ist ihre Behandlung (Nr. 2) – geschwärzt wie auf dad88a5 (vorher hier angeboten)."""
    text = "Leistungsantrag Unfallversicherung\nTherapeutin: Lena Feuchtl, Ergotherapie\nVersicherte: Eva Lorch"
    assert _zustand(text, "Ergotherapie") == "geschwaerzt", _funde(text)


def test_gu09_gegenprobe_kopfzeile_mit_behandlung():
    text = "Praxis Dr. med. Hubert Wenzl\nAkupunktur wegen Migräne seit 2024\nPatientin: Eva Lorch"
    assert _zustand(text, "Akupunktur") == "geschwaerzt", _funde(text)


# Antragsformular ohne Personenzeile (wie der CI-Antrag): ein Fachbegriff unter der Formularzeile „Behandelnder Arzt:
# …“ steht in keinem Briefkopf – bleibt geschwärzt wie auf dad88a5 (sonst nur angeboten: ein Rückschritt)
ANTRAG_OHNE_PERSONENZEILE = (
    "Antrag Krankenzusatzversicherung\nVersicherungsbeginn:\t\t01.02.2026\nTarif:\t\tZahn Plus\n"
    "Steuer-ID:\t\t48 213 765 902\nKontoinhaber:\t\tJaroslav Wendtland\nKörpergröße / Gewicht:\t\t181 cm / 84 kg\n"
    "Behandlungen (5 Jahre):\t\tAsthma bronchiale (J45.0)\nBehandelnder Arzt:\t\tDr. Ilse Brandhuber\n"
    "Raucher/in\nGefährliche Hobbys\nVorversicherung vorhanden\nLeipzig, 03.11.2025\nUnterschrift Antragsteller/in")


@pytest.mark.parametrize("zeilen_davor", [0, 3, 14])
def test_gu09_gegenprobe_formularzeile_kein_briefkopf(zeilen_davor):
    text = "Kopfzeile\n" * zeilen_davor + ANTRAG_OHNE_PERSONENZEILE
    assert _zustand(text, "Raucher") == "geschwaerzt", _gesundheit(_funde(text))
    assert _zustand(text, "Asthma bronchiale") == "geschwaerzt"


def test_gu09_briefkopf_nur_oben():
    kopf = "Gemeinschaftspraxis Dr. Brandhuber\nChirotherapie · Akupunktur\n"
    # Abnahme 10, A10-P03 (verschärft): mit Patient im Dokument geschwärzt (bis 0.9.1 angeboten)
    assert _zustand(kopf + "Patient: Jaroslav Wendtland\nDiagnose: Lumbago", "Chirotherapie") == "geschwaerzt"
    # dieselben Zeilen tief im Dokument (ohne Personenzeile davor): kein Briefkopf, bleibt geschwärzt
    unten = "Leistungsabrechnung\n" + "Position ohne Angabe\n" * 14 + kopf + "Herr Wendtland erhielt Chirotherapie."
    assert _zustand(unten, "Chirotherapie") == "geschwaerzt", _gesundheit(_funde(unten))
