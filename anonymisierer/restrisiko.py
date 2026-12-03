"""Restrisiko-Prüfung: die zweite, unabhängige Verteidigungslinie (Vertrag Abschnitt 7).

Nach dem Schwärzen wird die AUSGABE noch einmal gelesen – Textebene, bei Scans und Bildbereichen die OCR (aus
dem Zwischenspeicher des OCR-Dienstes, mit derselben Ausrichtung wie die Selbstkontrolle; unveränderte Seiten
mit den OCR-Wörtern der Analyse, also ohne zweiten OCR-Lauf) – und nach allem durchsucht, was nach
personenbezogenen Daten aussieht. Was die Erkennung übersehen hat, darf das Haus nie still verlassen: jeder
Verdacht macht die Ausgabe zu _PRUEFEN, die Vorschau zeigt ihn orange, „Nachschwärzen“ übernimmt ihn.

Unabhängigkeit: Bewusst NICHT benutzt werden das Detektor-Register, namen.py, muster.py und das Sprachmodell –
eine zweite Verteidigungslinie darf nicht dieselben blinden Flecken haben wie die erste. Benutzt werden nur die
Listen der Wissensbasis (anonymisierer.wissen), das Seitenmodell (dieselbe Lesart der Seite), die gemeinsame Regel
„Etikett + Wert“ für eVB-Nummer, Transferticket, Kartenprüfnummer und Geburtsname (anonymisierer.kennungsformen –
mit der Erkennung geteilt, damit beide dieselben Schreibweisen kennen: getrennt gebaut, hatten beide dieselben
Lücken, Gegenprüfung Runde 4c), der Familien- und Versichertenkontext für Geburtsdaten ohne Stichwort, Wohn- und
Nachbarschaftsangaben, Tierangaben, die USt-IdNr. von Einzelkaufleuten, die Felder C.1.1/C.1.2 der
Zulassungsbescheinigung und Namen einer GbR (anonymisierer.personenkontext, ebenso geteilt), die Gattungswörter vor
einem Ort (wissen.ortsname_hinter_gattung) und eigene, einfache Formregeln mit eigenen Prüfziffer-Rechnungen – dazu
für den Seitenverdacht das Pixelmaß „Seite nachweislich leer“ (analyse.seite_nachweislich_leer, keine Erkennung:
dieselbe Entscheidung „leere Rückseite“ wie beim Status der Schwärzung).

Was gemeldet wird (jede Regel liefert Stelle + Grund):
  * Kennungen: Ziffernfolgen ab 5 Ziffern – auch in Gruppen ("6 259 674 059", "0170 318 40 11") und mit
    Buchstaben ("KF007952512", "LV-2014-697971") –, außer Beträgen, Datumsangaben, Uhrzeiten, Paragrafen,
    Prozent- und Maßangaben, Verhältnissen ("300/150"), Diagnoseschlüsseln ("I25.11"; nur aus Ziffern – so liest die
    OCR das I – auf OCR-Zeilen, auf der Textebene nur in Klammern oder neben einer Diagnose), Handelsregister-, USt-
    und Gläubiger-Nummern, Service-Rufnummern (0800 …), Hausnummer + PLZ ("Platz 21 - 81675 München": eine Anschrift)
    und den Angaben einer Organisation in ihren Organisationsbereichen. Datumsförmige Ziffern sind nur dann kein
    Verdacht, wenn sie ein Datum sein können: auf OCR-Zeilen auch verlesen ("0.04.2025", "81.07.2018"), auf der
    Textebene – dort ist nichts verlesen – nur mit Monat bis 12, Tag bis 31 und Jahr 19xx/20xx oder direkt an einer
    Schwärzung; "12.34.5678" oder eine Ziffernfolge hinter einem Kennungs-Etikett bleibt eine Kennung.
  * Organisationsbereiche (_Seitenpruefung._org_bereiche): Fußbereich einer juristischen Person (Zeilen am unteren
    Rand, auf der Textebene kleiner als der Brieftext, mit Pflichtangaben wie Amts-/Registergericht, HRB, USt-IdNr.,
    Vorstand, Geschäftsführer; Rechtsform oder Organisationswort im Bereich, keine Merkmale einer natürlichen Person
    wie Inhaber, Praxis, Kanzlei, Dr. med. oder ein Personen-Platzhalter außerhalb der Organ-Angaben), Briefkopf und
    Anschrift einer Organisation (Zellen unter ihrem Namen in derselben Spalte) – Anschriften, Telefon-, Register-,
    Steuer- und Kontonummern, USt-IdNr., IBAN/BIC hinter ihrer Bankangabe (Fußbereich) und Internetadressen dort
    sind keine Personenangaben. Der Fußbereich wächst nicht über Fließtext, Kundenangaben ("Kontoinhaber", "Ihre
    Kundennummer"), SEPA-Mandate und private Fußzeilen am Seitenende. Nie ausgenommen: Namen und Werte hinter
    Kennungs-, Personen- und Geburtsdatum-Etiketten ("Kunden-Nr. 4711" in einer laufenden Fußzeile) und eine
    persönliche Steuer-ID (Prüfziffer).
  * Formen mit Prüfziffer: IBAN (auch in Kästchenschrift "D E  6 9  9 1 4 9 …" und so, wie die OCR handschriftlich
    ausgefüllte Kästchen liest), Steuer-ID, SV-Nummer, Krankenversichertennummer, FIN, Kreditkarte, Ausweis.
    Gemeldet wird die FORM; eine gültige Prüfziffer verstärkt nur den Grund (OCR-Verleser lassen Prüfziffern
    scheitern). Dazu Kfz-Kennzeichen-Form, BIC-Form (hinter "BIC"/"SWIFT", einer IBAN, einem Banknamen oder einem
    Bank-Etikett derselben Zelle: "Kreditinstitut (Name und BIC): Postbank Ndl. Mitte PBNKDEFF") und Werte hinter
    Kennungs-Etiketten ("Az. 123 C 45/24"); hinter den Etiketten einer eVB-Nummer, eines Transfertickets und einer
    Kartenprüfnummer ("CVC 123"; "Prüfnummer" allein nur mit einer Kartenangabe daneben) zählt deren eigene Form,
    auch kurz und mit nur einer Ziffer – in derselben Zeile, hinter Zwischenwörtern desselben Satzes bis zu einer
    Ankündigung ("Die eVB-Nummer Ihres neuen Fahrzeugs lautet: …") oder hinter wenigen Wörtern am Zeilenende
    ("Prüfziffer hinten 739"), am Anfang der nächsten Zeile, in der Zelle daneben und in einer Tabellenspalte (auch
    unter einem Kopf über zwei Zeilen); dazu Kartendaten ohne Etikett (Kartennummer bzw. ihr Platzhalter,
    Ablaufdatum, drei oder vier Ziffern).
  * Kontakt: "@" (außer Funktionspostfächern wie info@ oder schaden@), "+Ländervorwahl", Namen in
    Internetadressen.
  * Datum mit plausiblem Geburtsjahr (Alter 14-110), außer hinter Vertragsdaten-Etiketten (Beginn, Ablauf,
    Datum …, auch als Tabellenspalte) und in Zeiträumen; hinter Geburtsdatum-Etiketten jedes vergangene Datum.
    Jünger als 14 Jahre nur im Familien- und Versichertenkontext (personenkontext: "Kind 2:", "Tochter:",
    "Mitversicherte Person:", "Reisende:" in der Zeile vor dem Namen oder als Überschrift des Blocks) direkt an einer
    Person – einem Personen-Platzhalter oder einem Vor-/Nachnamen der Wissensbasis, getrennt durch Komma, Klammer,
    Stern oder Tabulator ("Kind 2: [PERSON A], 30.06.2018"); nicht an einem Behandler (Titel, Praxis, Klinik davor)
    und nicht vor einem Behandlungstext ("…, 03.11.2012: Meniskusoperation"). Jedes andere Datum der letzten 14 Jahre
    (Rechnungs-, Schadens-, Vertragsdaten) bleibt ohne Verdacht. Dazu ein Geburtsjahr hinter "Geburtsjahr",
    "Geb.-Jahr", "Jahrgang" ("Geburtsjahr der versicherten Person: 1979").
  * Namen: Vor- und Nachnamen der Wissensbasis (eindeutige immer, mehrdeutige mit Personenkontext; nicht als
    Modellname hinter einer Marke: "Seat Leon"), unbekannte Eigennamen in Personenkontext (Herr/Frau/Titel,
    Etiketten wie "Name:", "Vorstand:", direkt hinter einem Vornamen, neben einem Personen-Platzhalter, im
    Unterschriftsblock unter einer Grußformel, als Geburtsname hinter "geb."/"geborene" (auch "gab." zwischen zwei
    Namen: so liest die OCR "geb.") oder hinter dem Feld "Geburtsname" ("Familienname (Geburtsname): [PERSON A]
    (Quarnstedt)") – nicht ein Ort, ein Funktionswort oder das nächste Feld-Etikett), Monats-/Wochentagsnamen
    direkt hinter einem Vornamen, Namen der Wissensbasis hinter einer Geschäftsbezeichnung ("Werkstatt Weiß" – auf
    Scans auch klein gelesen). OCR-Wörter, die mit l + Konsonant beginnen, werden mit großem I gelesen ("llir" ->
    "Ilir").
  * Anschriften: Straße + Hausnummer, Postfach, PLZ + Ort, Werte hinter Anschrift-Etiketten ("Ort: Jena").
  * Reste neben Anschrift-Platzhaltern ("Untere [ADRESSE]", "[PLZ ORT] i.d.OPf.") – auch auf Scans, wo
    Platzhalter (Textebene) und OCR-Wörter nur über die Lage auf der Seite benachbart sind – und Bruchstücke mit
    Ziffern, die ein graues Schwärzungsrechteck berühren ("-WXV09-07": Wert mitten im Wort abgeschnitten).
  * Ort-Datum-Zeilen ("Tübingen, 14. Januar 2025": meist der Wohnort der Unterzeichnenden).
  * Formularfelder des Originals (von der Schwärzung übergeben), deren Wert in der Ausgabe noch lesbar ist – außer
    bloßen Merkmalen aus einem geschlossenen Wortschatz (Familienstand und Geschlecht: "ledig", "weiblich"), die auf
    niemanden hinweisen; eine Staatsangehörigkeit ("polnisch") und ein klein getippter Name oder Ort ("müller",
    "berlin") bleiben Verdacht.
  * Scan-Seiten: dichte Tinte in Unterschriftsblöcken (unter der Grußformel – auch so, wie die OCR sie liest,
    auch schräg –, über/neben "Unterschrift", über Rollenzeilen wie "Mandant" | "Makler"), neben Personenangaben
    (hinter "Name:", neben einem Personen-Platzhalter), neben einer geschwärzten Anschrift (die Postleitzahl vor
    dem Ort) und hinter Bank- und Kontoangaben ("Kreditinstitut (Name und
    BIC):", "IBAN:" – handschriftlich ausgefüllte Mandate), die die OCR nicht VERLÄSSLICH gelesen hat: gar nicht, mit
    einem Wortkasten, der nicht zum Text passt (viel höher als die Schrift: Unterschriftszug, Wort samt Zug; viel
    breiter als die Zeichen: ein Zug, als "Med" oder "az" gelesen), als
    Buchstabensalat – oder als Wort, das ein Name sein kann (dort macht die Lesung die Tinte nicht harmlos:
    "DeLuca" unter "Mit freundlichen Grüßen", vom Unterschriftszug durchkreuzt; Berufsangaben, Organisationswörter
    und Kürzel wie "Facharzt für Innere Medizin", "Hauptagentur Nord", "& Partner", "LL.M." sind keine Namen).
    Bereiche in Leserichtung (OCR-Ausrichtung 0/90/180/270°, Schräglage aus der OCR); Tinte relativ zum Papier (auch
    blasse Kugelschreiber-Striche), Linien und GERADE Reste von Unter-/Durchstreichungen zählen nicht; Rechteck je
    Tintengruppe, "bitte ansehen". Der Unterschriftszug zu einem GESCHWÄRZTEN gedruckten Namen (über dem
    Personen-Platzhalter oder ihn kreuzend) ist kein Verdacht: ein Zug ist keine lesbare Angabe, und der Name, zu dem
    er gehört, ist schon ersetzt; ohne geschwärzten Namen daneben bleibt Tinte im Unterschriftsfeld Verdacht (dort kann
    ein ungelesener Name stehen).
  * Scan-Seiten: gefüllte Kammfelder (Kästchen „je Kästchen ein Zeichen“, kammraster.py), deren Kästchen in der
    Ausgabe noch Tinte zeigen (nicht zur Hälfte unter einem Schwärzungsrechteck): hinter einem Feldnamen für
    Personenangaben (Person, Anschrift, Kontakt, Kennung, Geburtsdatum – auch verlesen), ohne erkennbaren Feldnamen
    und mit einem Inhalt, den die OCR nicht liest. Ohne Verdacht bleiben leere Felder und Felder mit einem Feldnamen
    ohne Personenbezug, deren Wert dessen Form hat (kammraster.wert_ohne_personenbezug: "Antragsdatum" mit einem
    Datum der letzten 30 Jahre, "Anzahl", "Betrag", "Kilometerstand", "Tarifgruppe") – dort melden auch die
    Textregeln keine Ziffernfolge. Lage und Füllung der Felder kommen aus der OCR des Originals (von der Schwärzung
    übergeben; in der Ausgabe verdecken Schwärzungen die Linien), dazu die Felder, die die Prüfung selbst findet.
Seitenverdacht (ohne Rechteck, „Seite selbst durchsehen“): eine Scan-Seite, auf der die OCR (fast) nichts gelesen
hat und die nicht nachweislich leer ist (analyse.seite_nachweislich_leer – sieht auch hell gedruckten Text und
Bleistift: ein hellgrauer Scan ohne OCR-Wörter ist kein leeres Blatt), eine kaum lesbare Scan-Seite (mehr als 20 %
OCR-Bruchstücke wie "|", "\\", ".", Einzelzeichen – Fax, starke Kompression) und eine Scan-Seite, deren Lesung nach
dem Maß der OCR unplausibel ist (Buchstabensalat einer verdrehten Seite, Handschrift): dort kann die Prüfung nicht
verlässlich lesen, also muss ein Mensch hinsehen.
Nie Verdacht: Platzhaltertext ([PERSON A], [GESCHWÄRZT] …), die NIE-Liste der Nutzerin und bewusst abgewählte
Stellen (Entscheidung der Nutzerin). Die Prüfung ist in jeder Schutzstufe gleich empfindlich (profil wird nur
durchgereicht).

Öffentliche Schnittstelle:
    Verdacht(seite, start, ende, text, grund, rechtecke)   seite 0-basiert; start/ende im Seitentext der Ausgabe
                                                           (-1 = ganze Seite); rechtecke in Seitenkoordinaten
                                                           (nach remove_rotation), [] = Lage unbekannt
    restrisiko_pruefen(ausgabe_pfad, ocr=None, platzhalter=None, profil="hoch", nie=None, wissen=None, *,
                       ocr_modus=None, winkel=None, bildbereiche=None, ocr_woerter=None, abgewaehlt=None,
                       felder=None, abbruch=None) -> list[Verdacht]
    pruefe_text(text, platzhalter=None, nie=None, wissen=None) -> list[Verdacht]   (reiner Text: Tests, Werkzeuge)
    verdacht_als_dict(v) -> dict                           (JSON-taugliche Form, Rechtecke als Listen)
"""

from __future__ import annotations

import datetime
import difflib
import functools
import re
import unicodedata
from bisect import bisect_left, bisect_right
from pathlib import Path
from typing import NamedTuple

try:
    import pymupdf as fitz
except ImportError:  # ältere PyMuPDF-Versionen kennen nur den Namen "fitz"
    import fitz

from . import kammraster
from . import kennungsformen
from . import personenkontext
from . import ocr as _ocr
from . import seitenmodell as sm

OCR_DPI = sm.OCR_DPI
ALTER_MIN = 14                 # plausibles Geburtsjahr: Alter 14 bis 110 Jahre (ohne Geburts-Etikett)
ALTER_MAX = 110
MIN_ZIFFERN = 5                # Ziffernfolgen ab so vielen Ziffern sind ein Verdacht
SPALTE_ZEILEN = 40             # so weit sucht die Spaltenkopf-Regel nach oben (Zeilen)
SCAN_MIN_WOERTER = 3           # weniger OCR-Wörter: Scan-Seite gilt als ungelesen, außer sie ist nachweislich leer
SCAN_RAUSCHEN_MAX = 0.20       # mehr OCR-Bruchstücke ("|", "\\", "u", "0.") als dieser Anteil: Scan kaum lesbar
SCAN_RAUSCHEN_MIN_WOERTER = 40  # … erst ab so vielen OCR-Wörtern bewertet
FUELLFARBE = (0.92, 0.92, 0.92)  # Füllfarbe der Schwärzungsrechtecke (schwaerzung.FUELLFARBE)
# Organisationsbereiche (Briefkopf, Anschrift und Fußzeile eines Unternehmens, _Seitenpruefung._org_bereiche)
FUSS_ANTEIL = 0.72             # Fußbereich: Zeilen unterhalb dieses Anteils der Seitenhöhe (in Leserichtung) …
FUSS_LUECKE = 1.2              # … höchstens so viele Zeilenhöhen voneinander entfernt …
FUSS_SCHRIFT = 1.35            # … und Schrift höchstens so viel größer als die größte darunter (Fließtext ist größer;
FUSS_SCHRIFT_MIN = 8.0         #     verglichen mit mindestens dieser Höhe – OCR-Kästen schwanken) …
FUSS_BRIEFTEXT = 0.95          # … auf der Textebene auch kleiner als der Brieftext (Median der Zeilen darüber)
ORGAN_ZEILEN = 4.0             # Namen hinter "Vorstand:" o. Ä.: bis so viele Zeilenhöhen darunter in derselben Spalte
ORGAN_ABSTAND = 250            # … oder in derselben Zeile höchstens so weit (pt) rechts vom Etikett
ORGAN_NAME_BREITE = 80         # "(Vorsitzende)" hinter dem ersten Namen: die Namensliste beginnt bis so weit (pt) links
ORG_BLOCK_ZEILEN = 4           # Organisationsblock: so viele Zellen unter dem Namen der Organisation …
ORG_BLOCK_LUECKE = 1.2         # … mit höchstens so viel Abstand (Zeilenhöhen) …
ORG_BLOCK_SCHRIFT = 1.3        # … und Schrift höchstens so viel größer als die Zelle darüber
SCHRIFT_OCR = 1.9              # auf OCR-Zeilen statt FUSS_SCHRIFT/ORG_BLOCK_SCHRIFT: Wortkästen schwanken mit Ober-/
                               # Unterlängen und zusammengelesenen Spalten (gemessen: 6-13 pt für eine 7-pt-Fußzeile)

GRUND_SEITE_UNGELESEN = ("Scan-Seite konnte nicht gelesen werden (keine Texterkennung) – Seite selbst "
                         "durchsehen")
GRUND_SEITE_RAUSCHEN = ("Scan-Seite ist kaum lesbar (viele OCR-Bruchstücke) – nicht erkannte Angaben möglich, "
                        "Seite selbst durchsehen")
GRUND_SEITE_UNPLAUSIBEL = ("Scan-Seite ist nicht verlässlich lesbar (Texterkennung liefert Buchstabensalat – Seite "
                           "verdreht, Handschrift oder unleserlich) – Seite selbst durchsehen")


class Verdacht(NamedTuple):
    seite: int             # 0-basiert
    start: int             # Offsets im Seitentext (Seitenmodell) der AUSGABE; -1 = ganze Seite
    ende: int
    text: str
    grund: str
    rechtecke: list        # fitz.Rect je Zeile (Koordinaten nach remove_rotation); [] = Lage unbekannt


def verdacht_als_dict(v) -> dict:
    """Verdacht (NamedTuple oder dict) als JSON-taugliches dict (Rechtecke als [x0, y0, x1, y1])."""
    felder = dict(v) if isinstance(v, dict) else v._asdict()
    felder["rechtecke"] = [[round(float(x), 2) for x in fitz.Rect(r)] for r in (felder.get("rechtecke") or [])]
    return felder


# ----------------------------------------------------------------------
# Feste Wortlisten der Regeln (klein und allgemein – keine Kopie der Erkennung)
# ----------------------------------------------------------------------
_MONATE = {"januar": 1, "jan": 1, "jänner": 1, "februar": 2, "feb": 2, "märz": 3, "mär": 3, "maerz": 3,
           "april": 4, "apr": 4, "mai": 5, "juni": 6, "jun": 6, "juli": 7, "jul": 7, "august": 8, "aug": 8,
           "september": 9, "sep": 9, "sept": 9, "oktober": 10, "okt": 10, "november": 11, "nov": 11,
           "dezember": 12, "dez": 12}
# Vertragsvokabular zwischen einem Geburts-Etikett und dem Datum: ein Leistungs- oder Vertragsdatum, kein
# Geburtsdatum ("Leistungen bei Entbindung im Krankenhaus ab 01.01.2025") – dieselben Wörter wie die Erkennung
# (muster._GEB_STOPP_ZEILE_RE)
_GEB_STOPP_RE = re.compile(r"(?<![\wäöüß])(?:vom|ab|zum|seit|bis|am Ende)(?![\wäöüß])"
                           r"|(?i:beginn|ablauf|fällig|gültig|kündig|stand(?![\wäöüß])|rechnung|angebot|zahlung)")
# Wochentage abgekürzt als Spanne ("Mo-Fr", "Mo.–Fr.", "Di-Do"): eine Sprech- oder Öffnungszeit, kein Name
_WOCHENTAGE_KURZ_RE = re.compile(r"(?i)^(?:mo|di|mi|do|fr|sa|so)\.?[ ]?[-–][ ]?(?:mo|di|mi|do|fr|sa|so)\.?$")
_KALENDERWOERTER = frozenset({
    "januar", "februar", "märz", "april", "mai", "juni", "juli", "august", "september", "oktober", "november",
    "dezember", "montag", "dienstag", "mittwoch", "donnerstag", "freitag", "samstag", "sonnabend", "sonntag",
    "ostern", "pfingsten", "weihnachten"})
# Großgeschriebene Funktionswörter und allgemeine Personenwörter: nie ein Name (auch nicht am Satzanfang)
# Artikel und Begleiter direkt vor einem großgeschriebenen Wort: ein Substantiv, kein Name ("Die Scheibe ist …")
_ARTIKEL = frozenset({"der", "die", "das", "den", "dem", "des", "ein", "eine", "einen", "einem", "einer", "eines",
                      "kein", "keine", "keinen", "keinem", "keiner", "diese", "dieser", "dieses", "diesen", "jede",
                      "jeder", "jedes", "unsere", "unser", "ihre", "seine", "meine", "deren", "dessen"})
_STOPPWOERTER = frozenset("""
der die das den dem des ein eine einen einem einer eines und oder aber doch sondern denn weil da dass daß wenn
als wie ob mit ohne für gegen um durch bis von vom zu zum zur bei beim nach aus auf an am in im über unter vor
hinter neben zwischen seit ab wegen trotz während ich du er sie es wir ihr ihre ihren ihrem ihres ihrer ihnen ihm
ihn mich mir dich dir uns euch sich sein
seine seinen seinem seiner mein meine meinen meinem meiner unser unsere unseren unserem unserer euer eure dieser
diese dieses diesen diesem jeder jede jedes jeden alle allen keine kein keinen bitte danke sehr herzliche
herzlichen freundliche freundlichen viele vielen beste besten liebe lieber hallo guten tag ja nein nicht auch
noch schon nur hier dort heute morgen gestern bereits außerdem zudem daher deshalb somit also hiermit hierbei
dazu damit dabei danach davon darauf dafür leider gerne gern selbstverständlich anbei beiliegend anlage anlagen
betreff seite nr datum ort uhr euro person personen kunde kunden kundin mandant mandantin partner partnerin
kollege kollegin kollegen doktor professor team abteilung firma familie ehemann ehefrau mann frau kind kinder
sohn tochter vater mutter herr herren damen dame grüße gruß zeichen unterschrift name vorname nachname
versicherte versicherter versicherten vertreter vertreterin inhaber inhaberin makler maklerin geb gez sitz
vorstand vorsitz vorsitzender vorsitzende aufsichtsrat geschäftsführer geschäftsführung bzw usw etc
gmbh ag kg mbh se ohg gbr ug kgaa vvag ev
""".split())
# Marken (Fahrzeuge, Geräte), die zugleich Familiennamen sind – hinter "Hersteller/Typ" kein Personenname
_MARKEN = frozenset({"renault", "ford", "opel", "peugeot", "porsche", "ferrari", "lamborghini", "bentley", "jaguar",
                     "chevrolet", "cadillac", "lincoln", "dodge", "chrysler", "honda", "mazda", "suzuki", "toyota",
                     "nissan", "hyundai", "skoda", "dacia", "fiat", "volvo", "saab", "tesla", "mercedes", "benz",
                     "daimler", "audi", "bosch", "siemens", "miele", "philips", "maybach", "borgward", "lancia",
                     "citroen", "citroën", "cupra", "mitsubishi", "subaru", "lexus", "landrover", "seat", "kia",
                     "mini", "smart", "jeep", "alfa", "volkswagen", "infiniti", "iveco", "rover", "chery", "polestar"})
_ANREDEN = frozenset({"herr", "herrn", "frau", "divers", "firma", "familie", "eheleute", "mr", "mrs", "ms", "miss",
                      "monsieur", "madame", "signor", "signora", "señor", "señora", "keine", "keine angabe"})
# Wörter, die hinter Herr/Frau stehen, aber kein Name sind
_ANREDE_ZUSATZ = frozenset({"kollege", "kollegin", "doktor", "professor", "rechtsanwalt", "rechtsanwältin",
                            "notar", "notarin", "pfarrer", "pfarrerin", "bürgermeister", "bürgermeisterin",
                            "direktor", "direktorin", "präsident", "präsidentin", "minister", "ministerin",
                            "abgeordneter", "abgeordnete", "vorsitzender", "vorsitzende", "dekan", "dekanin"})
# Funktionspostfächer: keine Person dahinter
_FUNKTIONSPOSTFAECHER = frozenset({
    "info", "infos", "service", "kundenservice", "kundendienst", "kontakt", "kontakte", "schaden", "schaeden",
    "schadenservice", "schadenmeldung", "schadensmeldung", "post", "poststelle", "postfach", "mail", "email",
    "office", "buero", "zentrale", "vertrieb", "datenschutz", "datenschutzbeauftragter", "dsb", "noreply",
    "no-reply", "donotreply", "support", "hilfe", "leistung", "leistungen", "leistungsservice", "antrag",
    "antraege", "vertrag", "vertraege", "makler", "maklerservice", "maklerbetreuung", "partner", "presse",
    "beschwerde", "beschwerden", "beschwerdemanagement", "buchhaltung", "rechnung", "rechnungen", "inkasso",
    "beitrag", "beitraege", "kfz", "leben", "kranken", "sach", "haftpflicht", "rechtsschutz", "unfall",
    "verwaltung", "sekretariat", "empfang", "anfrage", "anfragen", "bestand", "bestandsservice", "termin",
    "termine", "bewerbung", "karriere", "personal", "webmaster", "admin", "kundencenter", "servicecenter",
    "ombudsmann", "aufsicht", "kanzlei", "praxis", "team",
})
# Rechtsformen und Wörter, die eine Organisation kennzeichnen (Briefkopf/Fußzeile eines Unternehmens)
# Rechtsform einer juristischen Person direkt hinter dem Wort ("Hausverwaltung Inntal GmbH": ein Firmenname, kein
# Familienname einer Person; Personengesellschaften wie KG, OHG, GbR, e.K. nennen oft Personen)
_JURISTISCH_DANACH_RE = re.compile(r"[ \t]+(?:GmbH|gGmbH|AG|SE|KGaA|mbH|UG|e\.[ \t]?V\.|eG|VVaG|a\.[ \t]?G\.)"
                                   r"(?![\wäöüß])")
_RECHTSFORM_RE = re.compile(
    r"(?<![\w])(?:AG|GmbH|mbH|SE|KG|KGaA|OHG|GbR|e\.\s?V\.|eG|e\.\s?G\.|VVaG|V\.V\.a\.G\.|a\.\s?G\.|AöR|KdöR|"
    r"Ltd\.?|S\.A\.|N\.V\.|B\.V\.|Inc\.|PartG(?:mbB)?|UG|(?i:v{1,3}a[gq]|gmbh|kgaa))(?![\w])")
_ORG_WORT_RE = re.compile(
    r"(?i)(?:versicherung|versicherungen|versicherer|assekuranz|bank|banken|sparkasse|volksbank|raiffeisenbank|"
    r"kasse|krankenkasse|bausparkasse|pensionskasse|rentenversicherung|berufsgenossenschaft|finanzamt|amtsgericht|"
    r"landgericht|gericht|behörde|bundesagentur|agentur für arbeit|polizei|polizeiinspektion|polizeipräsidium|"
    r"klinikum|universität|hochschule|verband|kammer|stadtwerke|holding|konzern|stiftung|versicherungsgruppe)"
    r"(?![a-zäöüß])")
# Pflichtangaben eines Unternehmens (sie lösen den Fußbereich aus; ob es einer juristischen Person gehört, prüft
# _fussbereich) – auch so, wie die OCR sie liest ("USt-ldhr."). Nicht dabei: Bankverbindung, Gläubiger-ID, "Sitz:"
# und "Umsatzsteuer" allein – die stehen auch auf Belegen von Privatleuten und mitten in Sätzen ("Meine
# Bankverbindung lautet")
_PFLICHTANGABE_RE = re.compile(
    r"(?i)(?<![\w])(?:Registergericht|Handelsregister|Amtsgericht|Sitz\s+der\s+Gesellschaft|"
    r"HR\s?[AB](?![a-zäöüß])[\s.:]{0,2}\d|U\s?St[\s.-]{0,2}[I1l|ı][dD]|Umsatzsteuer[\s-]?Id|Vorstand|Vorstände|"
    r"Aufsichtsrat|Gesch[äa]ftsf[üu]hr|BaFin|Vermittlerregister|Komplementär|Vereinsregister|Genossenschaftsregister)")
# Merkmale einer JURISTISCHEN Person (nur deren Fußbereich ist ein Organisationsbereich): Rechtsform einer
# Kapitalgesellschaft, eines Vereins, einer Genossenschaft, des öffentlichen Rechts, HRB, ein Vorstand oder
# Aufsichtsrat. Nicht e.K., HRA, GbR, OHG, KG, PartG und nicht "Geschäftsführer" allein: dahinter können natürliche
# Personen stehen – deren Anschrift, Telefon und Bankverbindung sind Personenangaben (Handwerker-, Werkstatt-,
# Arztrechnung)
_RECHTSFORM_JUR_RE = re.compile(
    r"(?<![\w])(?:AG|GmbH|gGmbH|mbH|SE|KGaA|eG|e\.\s?G\.|e\.\s?V\.|VVaG|V\.V\.a\.G\.|a\.\s?G\.|AöR|KdöR|Ltd\.?|S\.A\.|"
    r"N\.V\.|B\.V\.|Inc\.|UG|(?i:v{1,3}a[gq]|gmbh|kgaa))(?![\w])"
    r"|(?i:(?<![\w])(?:Anstalt|Körperschaft)\s+des\s+öffentlichen\s+Rechts)")
_JURISTISCH_RE = re.compile(
    _RECHTSFORM_JUR_RE.pattern + r"|(?i:(?<![\w])HR\s?B(?![a-zäöüß])[\s.:]{0,2}\d"
    r"|(?<![\w])(?:\w*vorstand\w*|vorstände|\w*aufsichtsrat\w*|vereinsregister|genossenschaftsregister))")
# Organe und Vertreter einer Organisation: Namen dahinter (in derselben Zeile oder darunter in derselben Spalte) sind
# Organmitglieder, keine Inhaber ("Vorstand: [PERSON A], [PERSON B]", "Vorsitz Aufsichtsrat:" / "[PERSON C]")
_ORGAN_RE = re.compile(r"(?i)(?<![\w])(?:\w*vorstand\w*|vorstände|\w*aufsichtsrat\w*|vorsitz\w*|gesch[äa]ftsf[üu]hr\w*|"
                       r"komplementär\w*|prokur\w*|verwaltungsrat\w*|beirat\w*)")
# … für den unscharfen Vergleich mit OCR-Wörtern ("Vorszand:", "Aufsichterat")
_ORGAN_WOERTER = ("vorstand", "vorstände", "vorstands", "aufsichtsrat", "aufsichtsrats", "vorsitz", "vorsitzender",
                  "vorsitzende", "geschäftsführer", "geschäftsführerin", "geschäftsführung")
# Merkmale einer natürlichen Person als Trägerin: Inhaber, Einzelkaufmann, freie Berufe, Praxis, Kanzlei, Titel,
# Personengesellschaften – steht eines davon außerhalb der Organe, gehört der Bereich (auch) einem Menschen
_NATUERLICH_RE = re.compile(
    r"(?i)(?<![\w])(?:Inhaber(?:in|innen)?|Inh\.|e\.\s?K(?:fm|fr)?\.|Einzelunternehm\w*|\w*praxis|Praxisgemeinschaft|"
    r"\w*kanzlei|Rechtsanw[äa]lt(?:in|innen|e|en)?|Fachanw[äa]lt(?:in|innen|e|en)?|Notar(?:in|innen|e)?|"
    r"Steuerberater(?:in|innen)?|Heilpraktiker(?:in|innen)?|(?:Fach|Zahn|Tier|Haus)?(?:arzt|ärztin|ärzte)|"
    r"Physiotherap\w*|GbR|OHG|PartG(?:mbB)?)(?![\w])|(?<![\w])(?:Dr|Prof|Dipl)\.")
# Bankangaben (Bankverbindung, Name der Bank, IBAN, BIC): sie nennen eine Bank, nicht den Träger des Bereichs
_BANK_RE = re.compile(r"(?i)bank|sparkasse|kreditinstitut|geldinstitut|(?<![\w])(?:IBAN|BIC|SWIFT|BLZ|Konto\w*|Kto)"
                      r"(?![\w])")
_BANKNAME_RE = re.compile(r"(?i)bank|sparkasse|kreditinstitut|geldinstitut")
_SEGMENT_RE = re.compile(r"\t+| {3,}|\s?[·|•]\s?")
# Besitz- und Kundenwörter vor einer Kontoangabe: "Ihre IBAN", "von Ihrem Konto", "Kontoinhaber" – Angabe des Kunden
_KUNDE_KONTO_RE = re.compile(r"(?i)(?<![\w])(?:ihr\w*|mein\w*|kunde\w*|kundin\w*|kontoinhaber\w*|zahler\w*|"
                             r"zahlungspflichtig\w*|versicherungsnehmer\w*|mandat\w*|lastschrift\w*)(?![\w])")
# Besitz- und Kundenwörter in einer Zeile am Seitenende: eine Angabe zum Kunden ("Ihr Fahrzeug KS-AB 1234 · Seite 1",
# "Ihre IBAN: …", "Meine Bankverbindung lautet"), keine Pflichtangabe der Organisation – der Fußbereich endet davor
_KUNDE_FUSS_RE = re.compile(r"(?i)(?<![\w])(?:ihr|ihre|ihren|ihrem|ihres|ihrer|mein|meine|meinen|meinem|meines|meiner|"
                            r"kontoinhaber\w*|versicherungsnehmer\w*|zahlungspflichtig\w*|mandatsreferenz)(?![\w])")
# Kleinwörter, die auch in Pflichtangaben stehen ("Sitz der Gesellschaft", "Bank für Kirche und Diakonie", "eingetragen
# beim Amtsgericht … unter HRB", "Versicherungsvermittler mit Erlaubnis nach § 34d GewO") – zählen nicht als Fließtext
_FUSS_KLEINWOERTER = frozenset({"für", "und", "der", "des", "die", "im", "am", "an", "auf", "zu", "zur", "zum", "von",
                                "vom", "in", "bei", "beim", "mit", "nach", "unter", "gemäß", "gem", "sowie", "oder",
                                "eingetragen", "zugelassen", "registriert", "seit", "aus", "mbh", "ev", "eg", "ag"})
# Kontakt-Etiketten, die auch eine Organisation in ihrer Fußzeile führt: sie beenden den Fußbereich nicht (Werte
# dahinter prüft org_kontext trotzdem wie überall); andere Personen-, Anschrift- und Kontakt-Etiketten schon
_ORG_KONTAKT_ETIKETTEN = frozenset({"telefon", "tel", "telefax", "fax", "e-mail", "email", "mail", "internet", "web",
                                    "homepage", "kontakt", "zentrale", "service", "hotline", "servicetelefon"})
# Etiketten, hinter denen im Organisationsbereich eine Angabe der Organisation steht: nur eindeutig
# organisationsbezogene (USt-IdNr., Register, Bankleitzahl, BIC, Gläubiger-ID, BaFin, Vermittlerregister,
# Steuernummer) – nie Kunden-, Versicherungs-, Vertrags- oder Beitragskonto, Steuer-IdNr. oder „Ihr …“
_ORG_ETIKETT_RE = re.compile(
    r"(?i)(?:U\s?St[\s.-]{0,2}[I1l|ı][dD](?:[\s.-]{0,2}[NnHh]r)?\.?|"
    r"Umsatzsteuer[\s-]?(?:Identifikations)?(?:nummer|ID)|"
    r"VAT(?:[\s-]?(?:ID|No\.?))?|HR\s?[AB]|Handelsregister(?:nummer)?|Registergericht|Register-?Nr\.?|Registernummer|"
    r"BLZ|Bankleitzahl|BIC(?:/SWIFT)?|SWIFT(?:-Code)?|Gläubiger[\s-]?(?:ID|Identifikationsnummer|Identnummer)"
    r"(?:[\s-]?Nr\.?)?|BaFin(?:[\s-]?(?:ID|Reg\.?[\s-]?Nr\.?))?|VU[\s-]?Nr\.?|Vermittlerregister(?:nummer)?|"
    r"Vermittler-?Nr\.?|Steuer-?Nr\.?|Steuernummer|St\.?-?Nr\.?)")
# Kontoetiketten: Angabe der Organisation nur in deren Bankverbindung (Bankname davor, kein "Ihr", "Kunden-")
_KONTO_ETIKETT_RE = re.compile(r"(?i)(?:IBAN|Konto(?:[\s-]?Nr\.?|-?Nummer|nummer)?|Kto\.?(?:[\s-]?Nr\.?)?|"
                               r"Kontoverbindung|Bankverbindung)")
# USt-IdNr.-Etikett direkt vor einem Wert – auch so, wie die OCR es liest ("USt-ldhr.", "uat-ıdNr.")
_UST_ETIKETT_RE = re.compile(r"(?i)(?<![^\W\d_])[uü][\s.]?[sa5][t7][\s.\-]{0,3}[i1lı|!][dḍ](?:[\s.\-]{0,3}[nh]r)?\.?"
                             r"[\s.:#]*$")
_STEUERNUMMER_ETIKETT_RE = re.compile(r"(?i)(?<![\w])(?:Steuer-?Nr\.?|Steuernummer|St\.?-?Nr\.?)[\s.:#]*$")
_UST_ID_RE = re.compile(r"DE ?\d{3} ?\d{3} ?\d{3}")       # Form der USt-IdNr. (persönliche Steuer-ID: 11 Ziffern)
# kleingeschriebene Wörter, die im Namen einer Organisation stehen dürfen ("Bank für Kirche und Diakonie")
_ORG_VERBINDER = frozenset({"für", "und", "der", "des", "die", "im", "am", "an", "auf", "zu", "zur", "zum", "von",
                            "vom", "in", "bei", "mbh", "eg", "ev", "ag", "se", "kg", "a.g", "a. g", "v. d", "v.d"})
# Etiketten, hinter denen eine Nummer zu einer Organisation gehört (kein Personenbezug)
_ORG_NUMMER_RE = re.compile(
    r"(?i)(?:HR\s?[AB]|Handelsregister|Registergericht|Register-?Nr\.?|Registernummer|Amtsgericht\s+[\w\-.]+|"
    r"USt\.?[\s-]?Id(?:\.?[\s-]?Nr)?\.?|USt-?IdNr\.?|U\s?St[\s.-]{0,2}[I1l|][dD](?:[\s.-]{0,2}[NnHh]r)?\.?|"
    r"Umsatzsteuer[\s-]?(?:Identifikations)?(?:nummer|ID)|VAT|"
    r"BLZ|Bankleitzahl|Gläubiger[\s-]?(?:ID|Identifikations(?:nummer)?|Ident(?:nummer)?)(?:[\s-]?Nr\.?)?|"
    r"Gläubiger-ID-Nr\.?|BaFin[\s-]?(?:ID|Reg\.?[\s-]?Nr\.?)?|VU[\s-]?Nr\.?|BSNR|"
    r"Betriebsstätten[\s-]?(?:nr\.?|nummer)|"
    r"IK[\s-]?(?:Nr\.?|Nummer)?|Institutionskennzeichen|"
    r"Formular(?:[\s-]?Nr\.?)?|Vordruck(?:[\s-]?Nr\.?)?|Druckstück|Form\.?[\s-]?Nr\.?)"
    r"[\s.:#]*$")
_SERVICE_NUMMER_RE = re.compile(r"^(?:\+49\s?\(?0?\)?\s?|0049\s?|0)(?:800|180\d?|900|137|700)(?!\d)|^11[56]\d{0,3}$")
# Einheiten hinter Zahlen (Maße, Mengen, Zeiträume) – keine Kennung
# Ein Personenwort, dem ohne Doppelpunkt ein Artikel oder eine Präposition folgt, steht im Satz und ist kein Etikett
# ("Mitglied der Handwerkskammer Berlin", "Vorstand im Sportverein Inzell")
# Hinter "der/die <Familienname>" ein Satzteil, der eine Person verlangt ("war der Haslbeck am Steuer", "wie die Wimmer
# sagte", ", nicht die …") – nicht "die Scheibe ist gesprungen"
_ARTIKEL_NAME_VERB_RE = re.compile(
    r"(?i)[ \t]+(?:am[ \t]+steuer|sagt|sagte|meinte|meint|fuhr|lenkte|steuerte|saß|sass|behauptet|behauptete|erzählt|"
    r"erzählte|erklärt|erklärte|rief|telefonierte|angerufen|"
    # Verben eines Schadens oder seiner Meldung ("Den Schaden meldete der …", "Der Gruber meldete den Schaden";
    # Abnahme 3 AB3-05)
    r"meldete|verursachte|beschädigte|beschaedigte|rammte|übersah|uebersah|beobachtete|bemerkte|entdeckte)(?![\wäöüß])"
    # "Der Lackner hat den Wagen gefahren." – Hilfsverb, bis vier Wörter, Partizip (Abnahme 2 V5); auch die Verben eines
    # Schadens ("Der Gruber hat den Schaden gemeldet.", "Der Lackner hat den Unfall verursacht."; Abnahme 3 AB3-05)
    r"|(?i:[ \t]+(?:hat|hatte|ist|war)(?:[ \t]+[^\s.,;:!?]+){0,4}?[ \t]+(?:gefahren|gelenkt|gesteuert|gesessen|gesagt|"
    r"erzählt|behauptet|erklärt|bestätigt|telefoniert|angerufen|gerufen|gemeldet|verursacht|beschädigt|beschaedigt|"
    r"gerammt|übersehen|uebersehen|beobachtet|bemerkt|entdeckt|angezeigt|gesehen))(?![\wäöüß])"
    r"|[ \t]*[,.;]?[ \t]*(?:nicht|und|oder)[ \t]+(?:der|die)[ \t]")
# … oder davor ein Verb, das eine Person verlangt ("Am Steuer saß der Haslbeck", "Dann sagte die Wimmer")
_VERB_ARTIKEL_DAVOR_RE = re.compile(r"(?i)(?<![\wäöüß])(?:am[ \t]+steuer|saß|sass|fuhr|lenkte|steuerte|sagte|meinte|rief|"
                                    r"erzählte|"
                                    r"erzaehlte|behauptete|erklärte|erklaerte|bestätigte|bestaetigte|schilderte|"
                                    # Verben eines Schadens oder seiner Meldung ("Den Unfall verursachte der …", "Den
                                    # Schaden meldete der …"; Abnahme 3 AB3-05)
                                    r"meldete|verursachte|beschädigte|beschaedigte|rammte|übersah|uebersah|"
                                    r"beobachtete|bemerkte|entdeckte|"
                                    # dieselben Verben als Partizip mit Hilfsverb ("Gefahren ist der Huberbauer.")
                                    r"(?:gesessen|gefahren|gelenkt|gesteuert|gesagt|gemeint|gerufen|erzählt|erzaehlt|"
                                    r"behauptet|erklärt|erklaert|bestätigt|bestaetigt|geschildert|gemeldet|verursacht|"
                                    r"beschädigt|beschaedigt|gerammt|übersehen|uebersehen|beobachtet|bemerkt|entdeckt|"
                                    # "Gesehen hat es der Hintermaier." (Abnahme 4 AB4-12)
                                    r"gesehen|angerufen|angezeigt)"
                                    r"[ \t]+(?:ist|war|hat|hatte|wurde))"
                                    # bis zu drei Zwischenwörter ("saß wohl der …", "Gefahren ist laut Polizei die …",
                                    # "Erzählt hat es die …", "saß zum Unfallzeitpunkt der …"; Abnahme 2 V5)
                                    r"(?:[ \t]+(?:wohl|dann|aber|auch|noch|nur|doch|eben|offenbar|offensichtlich|"
                                    r"angeblich|vermutlich|wahrscheinlich|tatsächlich|nachweislich|zuletzt|zuerst|"
                                    r"später|danach|gestern|heute|nachts|abends|morgens|es|das|dies|sogar|selbst|"
                                    r"zunächst|wieder|leider)|[ \t]+(?:laut|lt\.|zum|zur|am|im|beim)[ \t]+"
                                    r"[^\W\d_][\wäöüß\-]{1,30}"
                                    # eine Präpositionalgruppe oder ein Objekt ("nach Angaben der Polizei", "zu diesem
                                    # Zeitpunkt", "Gefahren hat das Auto der …")
                                    r"|[ \t]+(?:zu|nach|vor|seit|bei|gemäß|gemaess|wegen|während|waehrend|trotz|in|an|"
                                    r"auf|mit|das|den)(?:[ \t]+(?:dem|der|den|des|diesem|dieser|diesen|einem|einer|"
                                    r"eines))?[ \t]+[^\W\d_][\wäöüß\-]{1,30}(?:[ \t]+(?:der|des)[ \t]+"
                                    r"[^\W\d_][\wäöüß\-]{1,30}(?=[ \t]+(?:der|die)[ \t]))?){0,3}"
                                    r"[ \t]+(?:der|die)[ \t]+$")
# "hat der Wimmer beschädigt": Hilfsverb und Artikel vor dem Wort, ein Partizip direkt dahinter (Abnahme 4 AB4-12)
_HAT_ARTIKEL_DAVOR_RE = re.compile(r"(?i)(?<![\wäöüß])(?:hat|hatte)[ \t]+(?:es[ \t]+)?(?:der|die)[ \t]+$")
_PARTIZIP_DIREKT_RE = re.compile(r"(?i)[ \t]+(?:gefahren|gelenkt|gesteuert|gesagt|erzählt|behauptet|erklärt|bestätigt|"
                                 r"telefoniert|angerufen|gemeldet|verursacht|beschädigt|beschaedigt|gerammt|"
                                 r"übersehen|uebersehen|beobachtet|bemerkt|entdeckt|angezeigt|gesehen)(?![\wäöüß])")
# "… hat der Wimmer beschädigt": ein Wort mit "der" direkt vor dem Partizip ist der Täter, nicht das Wort vor "hat"
_SUBJEKT_VOR_PARTIZIP_RE = re.compile(r"[ \t]der[ \t]+[A-ZÄÖÜ][\wäöüß\-]*[ \t]+[^\s.,;:!?]+$")
# "Der Saugroboter beschädigte die Stehlampe.", "Er bemerkte die Vitrine.": steht vor dem Verb am Satzanfang ein
# Subjekt im Nominativ ("Der" mit einem Hauptwort, auch mit Beiwort oder Genitiv dahinter, ein Personalpronomen), ist
# "die X" hinter dem Verb sein Objekt – das Verb belegt dann keine Person (Abnahme 4, Über-Probe s11). "Die …", "Das …",
# "Mein …" und "Sie" können auch das Objekt sein ("Den Zaun beschädigte die …" ist eindeutig, "Die Scheibe beschädigte
# die …" nicht): dort bleibt die Meldung
_SUBJEKT_VORFELD_RE = re.compile(r"(?:Der(?:[ \t]+[a-zäöüß][\wäöüß\-]*){0,2}[ \t]+[A-ZÄÖÜ][\wäöüß\-]*"
                                 r"(?:[ \t]+(?:des|der|vom|von)(?:[ \t]+[a-zäöüß][\wäöüß\-]*)?[ \t]+[A-ZÄÖÜ][\wäöüß\-]*)?"
                                 r"|Er|Ich|Wir|Du|Man)[ \t]+")
# Abkürzungen aus vier Buchstaben mit Selbstlaut ("Ziff.", "Gebr.") – kein Satzende
_ABK_VIER = frozenset(("ziff", "gebr", "ausg", "aufl", "verl", "verw", "vers", "best", "bzgl", "anst", "betr", "bspw",
                       "insb", "tlw", "zzgl", "inkl", "evtl", "allg", "ehem", "geb", "kath", "evang", "verh", "verw"))
# "Der Grebl hat den Wagen gefahren.": mit einem Objekt im Akkusativ fährt eine Person, nicht das Fahrzeug
_AKKUSATIV_OBJEKT_RE = re.compile(r"(?i)(?<![\wäöüß])(?:den|einen|seinen|ihren|unseren|meinen)[ \t]+[A-ZÄÖÜ]")
_BEWEGUNG_VERB_RE = re.compile(r"(?i)(?<![\wäöüß])(?:fuhr|gefahren|rammte|gerammt)(?![\wäöüß])")
# Lenken eines Fahrzeugs tut nur eine Person ("Am Steuer saß der Wasser.", "Der Regen lenkte den Wagen."; Abnahme 6 A6-10)
_STEUER_TAT_DAVOR_RE = re.compile(r"(?i)(?<![\wäöüß])(?:am[ \t]+steuer[ \t]+(?:saß|sass)|lenkte|steuerte)[ \t]+"
                                  r"(?:der|die)[ \t]+$")
_STEUER_TAT_DAHINTER_RE = re.compile(r"(?i)[ \t]+(?:(?:saß|sass)[ \t]+am[ \t]+steuer|lenkte|steuerte)(?![\wäöüß])")
# sächliche Ereigniswörter: mit "der"/"die" als Satzgegenstand sind sie nicht das Ereignis (Abnahme 6 A6-10)
_NEUTRUM_EREIGNIS = frozenset("wasser feuer eis gewitter unwetter hochwasser glatteis".split())
# vier und mehr einzelne Großbuchstaben mit je einem Leerzeichen (Sperrschrift, Kästchen ohne Linien; AB6U-15)
def kammfelder_klammer_hinweis(text: str) -> bool:
    """detektoren.kammfelder._KLAMMER_HINWEIS_RE: ein ganzer Text in Klammern ("(wie im Ausweis)") – kein Feldname."""
    from .detektoren import kammfelder
    return kammfelder._KLAMMER_HINWEIS_RE.fullmatch(text) is not None


def kammfelder_sach_feldname(text: str) -> bool:
    """detektoren.kammfelder._sach_feldname (lesbarer Feldname ohne Personenbezug: Marke, Tarif, Farbe, Bank …)."""
    from .detektoren import kammfelder
    return kammfelder._sach_feldname(text)


_GESPERRT_RE = re.compile(r"(?<![^\s\t])(?:[A-ZÄÖÜ] ){3,15}[A-ZÄÖÜ](?![^\s.,;:])|(?<=[a-zäöüß])(?:[A-ZÄÖÜ] ){3,15}[A-ZÄÖÜ]"
                          r"(?![^\s.,;:])")
_SELBSTLAUTE_GROSS = frozenset("AEIOUÄÖÜY")
# Feldname, der die Buchstaben eines Namens verlangt, mit einem bis drei einzelnen Großbuchstaben bis zum Zeilenende
# ("Kürzel des Fahrers ⇥⇥ K ⇥⇥ M", "Initialen: A. B."; Nachbesserung 10, A7-18) – nicht "Länderkürzel", "Kfz-Kürzel"
_NAMENSBUCHSTABEN_FELD_RE = re.compile(
    r"(?im)(?<![\wäöüß-])(?:k(?:ü|ue)rzel|initialen?|namensk(?:ü|ue)rzel|handzeichen|paraphe|monogramm)"
    r"(?:[ \t]+(?:des|der|von)[ \t]+[^\W\d_][^\W\d_-]{0,40})?[ \t]*:?((?:[ \t]+[A-ZÄÖÜ]\.?){1,3})[ \t]*$")
_GROSSBUCHSTABE_RE = re.compile(r"[A-ZÄÖÜ]")
# Anrede-Pronomen hinter „Herr/Frau + Amt“ sind kein Name („Herrn Notar Ihre Unterlagen …“)
_ANREDE_PRONOMEN = frozenset({"Sie", "Ihnen", "Ihr", "Ihre", "Ihrem", "Ihren", "Ihrer", "Ihres"})
_PERSONEN_TAT_RE = re.compile(
    r"(?i)[ \t]+(?:sagt|sagte|meinte|meint|behauptet|behauptete|erzählt|erzählte|erklärt|erklärte|rief|telefonierte|"
    r"meldete|schrieb|bestätigte|bestaetigte)(?![\wäöüß])"
    r"|(?i:[ \t]+(?:hat|hatte)(?:[ \t]+[^\s.,;:!?]+){0,4}?[ \t]+(?:gesagt|erzählt|behauptet|erklärt|bestätigt|"
    r"bestaetigt|telefoniert|angerufen|gerufen|gemeldet|angezeigt|gesehen|geschrieben|unterschrieben))(?![\wäöüß])")
_PERSONEN_TAT_DAVOR_RE = re.compile(r"(?i)(?<![\wäöüß])(?:sagte|meinte|rief|erzählte|erzaehlte|behauptete|erklärte|"
                                    r"erklaerte|bestätigte|bestaetigte|schilderte|meldete|bemerkte|entdeckte|"
                                    r"(?:gesagt|gemeldet|gesehen|angerufen|angezeigt|bemerkt|entdeckt|erzählt|"
                                    r"bestätigt)[ \t]+(?:hat|hatte)(?:[ \t]+(?:es|das|den[ \t]+schaden))?)"
                                    r"[ \t]+(?:der|die)[ \t]+$")
# Endungen von Rollen-, Fahrzeug- und Gerätewörtern auf "-er", die in den Wortlisten fehlen können ("Anwohner",
# "Radfahrer", "Täter", "Schwager", "Bagger", "Laster", "Hubschrauber"): hinter "fuhr der", "rief der" kein
# Familienname mit Artikel, auch nicht mit Namensgestalt ("Anwohner", "Mitbewohner" auf "-ner")
_ER_SACHWORT_ENDUNGEN = (
    "fahrer", "wohner", "nehmer", "geber", "halter", "besitzer", "mieter", "pächter", "paechter", "arbeiter", "führer",
    "fuehrer", "sucher", "schauer", "läufer", "laeufer", "steiger", "händler", "haendler", "lenker", "retter", "täter",
    "taeter", "helfer", "kläger", "klaeger", "schwager", "wanderer", "jogger", "spieler", "wehrler", "radler", "wärter",
    "waerter", "camper", "bagger", "laster", "trecker", "schlepper", "sprinter", "kipper", "lader", "container",
    "bulldozer", "scooter", "dampfer", "flieger", "schrauber", "transporter", "anhänger", "anhaenger", "roller",
    "wecker", "schalter", "becher", "teller", "messer", "zähler", "zaehler", "ordner", "rechner", "router", "server",
    "leser", "hörer", "hoerer", "drucker", "computer", "monitor", "tresor", "treiber", "käufer", "kaeufer", "werber",
    "empfänger", "empfaenger")
# Sachen unter diesen Grundwörtern (keine Rollen): allein mit Artikel und einem Verb, das nur eine Person tut, ein
# Familienname ("Der Becher hat angerufen.", "Die Teller hat den Schaden gemeldet."; Abnahme 4 AB4-12)
_ER_SACHE_ALLEIN = frozenset(("becher", "teller", "messer", "wecker", "schalter", "zähler", "zaehler", "ordner",
                              "rechner", "drucker", "bagger", "laster", "trecker", "kipper", "lader", "roller",
                              "dampfer", "flieger", "schrauber", "sprinter", "schlepper", "scooter"))
_ER_FAHRZEUG_ALLEIN = frozenset(("bagger", "laster", "trecker", "kipper", "lader", "roller", "dampfer", "flieger",
                                 "schrauber", "sprinter", "schlepper", "scooter"))
# Vorsilben, mit denen aus einem dieser Grundwörter ein Rollenwort wird ("Anwohner", "Bewohner", "Mitbewohner",
# "Aufsteiger", "Untermieter", "Vorbesitzer") – nicht "Hoch-", "Ober-", "Kirch-", "Hof-" eines Hausnamens
# ("Hochsteiger", "Oberhalter", "Kirchsteiger", "Hofsteiger"; Abnahme 2 R2)
_ER_VORSILBEN_RE = re.compile(r"(?:mit|an|ab|auf|aus|be|bei|ein|nach|um|unter|über|ueber|vor|zu|ver|er|ent|zer|"
                              r"durch|gegen|neben|quer|wider|weg|zurück|zurueck){1,2}")
_ER_ABLEITUNG_RE = re.compile(r"(.{3,}?)s?(?:mitbe|be|ver|an|mit|unter|ein|auf|ab|vor)")


# Grundwörter von Geräten, Maschinen, Tieren und Rollen auf "-er", die mit beliebigem Bestimmungswort ein Sachwort bleiben
# ("Hochdruckreiniger", "Kondenstrockner", "Heizlüfter", "Gabelstapler", "Spaziergänger", "Marder"; Abnahme 4 AB4U-04)
_ER_GERAET_GRUNDWORT = personenkontext.ER_GERAET_GRUNDWORT
_ER_GERAET_ALLEIN = frozenset(_ER_GERAET_GRUNDWORT)
# Grundwörter dieser Liste, die eine Person nennen ("Spaziergänger", "Zahlungsempfänger"): als Kompositum eine Rolle,
# kein Gerät (Nachbesserung 10, Runde 1)
_ER_ROLLE_GRUNDWORT = ("gänger", "gaenger", "empfänger", "empfaenger")
# Maschinen und Werkzeuge auf "-e" ("Die Fräse beschädigte das Erdkabel."; Abnahme 5 AB5U-09) – geprüft gegen die
# Nachnamen der Wissensbasis (keiner ist einer); frei nur mit einem Schaden, den ein Gerät selbst anrichtet
_GERAET_E_ALLEIN = frozenset(("fräse", "fraese", "säge", "saege", "walze", "raupe", "presse", "winde", "egge",
                              "hebebühne", "hebebuehne", "kettensäge", "kettensaege", "motorsäge", "motorsaege",
                              "planierraupe", "kreissäge", "kreissaege", "bohrmaschine", "schleifmaschine"))
# Endungen von Familiennamen, die als Rest hinter einem Allerweltswort stehen können ("Regen|auer", "Wasser|bauer")
_NAME_GRUNDWORT_RE = re.compile(r"(?:auer|bauer|huber|hofer|mayer|maier|meier|mayr|moser|mann|inger|berger|burger|eder|"
                                r"bichler|reiter|leitner|lechner|staller|thaler|egger|ecker|perger|pointner|wieser)$")
# Schaden, den ein Gerät oder Tier selbst anrichtet ("Der Toaster verursachte den Küchenbrand.", "Der Marder beschädigte
# die Zündkabel."): ein Geräte-Grundwort allein ist dann eine Sache – sonst ("Der Kühler hat den Zaun beschädigt.",
# "Den Unfall verursachte der Kocher.", "Der Kocher hat angerufen.") auch ein Familienname (Abnahme 5 A5-02, P2)
_GERAET_SCHADEN_RE = re.compile(r"(?i)(?<![\wäöüß])[\wäöüß]{0,20}(?:brand|brände|braende|feuer|kabel|leitung|"
                                r"kurzschluss|kurzschlüsse|wasserschaden|wasserschäden|überhitz|ueberhitz|rauch|"
                                r"explosion|schmor|überspannung|ueberspannung|funken|isolierung|schlauch|schläuche)"
                                r"[\wäöüß]{0,6}(?![\wäöüß])")
# Präposition vor dem Artikel ("Beim Aushub für die Bodenplatte beschädigte der Bagger …"): das Wort ist nicht der
# Satzgegenstand des Verbs dahinter (Abnahme 5 AB5U-09)
_PRAEP_VOR_ARTIKEL_RE = re.compile(r"(?i)(?<![\wäöüß])(?:für|fuer|mit|bei|an|auf|in|unter|über|ueber|aus|von|zu|nach|"
                                   r"vor|hinter|neben|gegen|durch|ohne|um|zwischen|wegen|trotz|während|waehrend|seit|"
                                   r"gemäß|gemaess|laut)[ \t]+$")

# Abnahme 5 A5-13 (zusätzliche Meldung, Grundsatz P2): ein Wort mit Artikel, das zugleich Tier, Marke, Gerät, Rufname
# oder unbekannt ist, in einem Satz, der eine Person verlangt – gemeldet, nie geschwärzt
_A13_ARTIKEL_WORT_RE = re.compile(r"(?<![\wäöüß])([Dd]er|[Dd]ie|den|dem)[ \t]+([A-ZÄÖÜ][a-zäöüß]{2,})(?![\wäöüß\-])")
# Verben, die nur eine Person tut, hinter dem Wort ("Der Fink meldete den Brand.", "Der Melder sagte, …", "Der Melder
# hat die Schadenanzeige unterschrieben.", "Der Adler hat den Wagen gefahren.")
_A13_TAT_DAHINTER_RE = re.compile(
    r"(?i)[ \t]*,?[ \t]+(?:sagt|sagte|meinte|meint|behauptet|behauptete|erzählt|erzählte|erzaehlte|erklärt|erklärte|"
    r"erklaerte|rief|ruft|telefonierte|meldete|meldet|schrieb|bestätigte|bestaetigte|unterschrieb|unterschreibt|"
    r"kündigte|kuendigte|beantragte|fragte|antwortete|schilderte)(?![\wäöüß])"
    r"|(?i:[ \t]+(?:fuhr|lenkte|steuerte)[ \t]+(?:den|einen|seinen|ihren|das|ein|sein|ihr)[ \t]+[A-ZÄÖÜ])"
    r"|(?i:[ \t]+(?:hat|hatte)(?:[ \t]+[^\s.,;:!?]+){0,4}?[ \t]+(?:gesagt|erzählt|erzaehlt|behauptet|erklärt|erklaert|"
    r"bestätigt|bestaetigt|telefoniert|angerufen|gerufen|gemeldet|angezeigt|gesehen|geschrieben|unterschrieben|"
    r"gekündigt|gekuendigt|beantragt|gefragt|geschildert))(?![\wäöüß])"
    r"|(?i:[ \t]+(?:hat|hatte)[ \t]+(?:den|einen|seinen|ihren|das|ein|sein|ihr)[ \t]+[A-ZÄÖÜ][\wäöüß\-]*[ \t]+"
    r"(?:gefahren|gelenkt|gesteuert))(?![\wäöüß])")
# … davor ("Den Schaden meldete der Fink.", "Gesehen hat es der Fink.", "Angerufen hat der Wolf.", "Am Steuer saß der
# Hase.", "Den Wagen lenkte der Hahn.")
_A13_TAT_DAVOR_RE = re.compile(
    r"(?i)(?<![\wäöüß])(?:sagte|meinte|rief|erzählte|erzaehlte|behauptete|erklärte|erklaerte|bestätigte|bestaetigte|"
    r"schilderte|meldete|unterschrieb|telefonierte|steuer[ \t]+saß|steuer[ \t]+sass|saß[ \t]+am[ \t]+steuer|"
    r"sass[ \t]+am[ \t]+steuer|(?:wagen|auto|pkw|lkw|fahrzeug|traktor)[ \t]+(?:lenkte|steuerte|fuhr)|"
    r"(?:gesagt|gemeldet|gesehen|angerufen|angezeigt|erzählt|erzaehlt|bestätigt|bestaetigt|unterschrieben|"
    r"telefoniert)[ \t]+(?:hat|hatte)(?:[ \t]+(?:es|das|den[ \t]+(?:schaden|unfall|brand)))?)[ \t]+(?:der|die)[ \t]+$")
# "Laut Polizei hat der Schwarzl den Unfall gemeldet.": Hilfsverb und Artikel davor, ein Partizip einer Person bis zu
# vier Wörter dahinter (Rest von AB4-12)
_A13_HAT_DAVOR_RE = re.compile(r"(?i)(?<![\wäöüß])(?:hat|hatte)[ \t]+(?:es[ \t]+)?(?:der|die)[ \t]+$")
_A13_PARTIZIP_NAH_RE = re.compile(r"(?i)(?:[ \t]+[^\s.,;:!?]+){0,4}?[ \t]+(?:gesagt|erzählt|erzaehlt|behauptet|erklärt|"
                                  r"erklaert|bestätigt|bestaetigt|telefoniert|angerufen|gemeldet|angezeigt|gesehen|"
                                  r"geschrieben|unterschrieben|beantragt|gefahren|gelenkt|gesteuert)(?![\wäöüß])")
# Objekt eines Verbs, das sich nur an eine Person richtet ("Der Nachbar beschuldigte die Zeitlhofer.", "Die Polizei
# befragte den Zeitlhofer.", "Wir informierten den Zeitlhofer schriftlich.", "Der Fahrer übersah die Moierl beim
# Abbiegen.", "Der Hausmeister beobachtete die Tremml beim Einparken.")
_A13_OBJEKT_DAVOR_RE = re.compile(
    r"(?i)(?<![\wäöüß])(?:beschuldigte[n]?|beschuldigt|befragte[n]?|befragt|informierte[n]?|benachrichtigte[n]?|"
    r"verständigte[n]?|verstaendigte[n]?|kontaktierte[n]?|verklagte[n]?|besuchte[n]?|warnte[n]?|mahnte[n]?|"
    r"beleidigte[n]?|bedrohte[n]?|beschimpfte[n]?|begleitete[n]?|beobachtete[n]?|übersah(?:en)?|uebersah(?:en)?)"
    r"[ \t]+(?:die|den|dem)[ \t]+$")
# Verben eines Schadens ("Der Bock hat den Zaun beschädigt.", "Den Unfall verursachte der Vogel.", "Der Fink rammte das
# Garagentor.") – nur für einen mehrdeutigen Familiennamen, ein Geräte-Grundwort allein ohne Geräteschaden im Satz und
# eine Marke, die kein Fahrzeug ist, mit "rammen"
_A13_SCHADEN_DAHINTER_RE = re.compile(
    r"(?i)[ \t]+(?:verursachte|beschädigte|beschaedigte|rammte)(?![\wäöüß])"
    r"|(?i:[ \t]+(?:hat|hatte)(?:[ \t]+[^\s.,;:!?]+){0,4}?[ \t]+(?:verursacht|beschädigt|beschaedigt|gerammt))"
    r"(?![\wäöüß])")
_A13_SCHADEN_DAVOR_RE = re.compile(r"(?i)(?<![\wäöüß])(?:verursachte|beschädigte|beschaedigte|rammte|(?:verursacht|"
                                   r"beschädigt|beschaedigt|gerammt)[ \t]+(?:hat|hatte)(?:[ \t]+(?:es|das))?)"
                                   r"[ \t]+(?:der|die)[ \t]+$")
# Jahreszeiten, Monate und Wochentage: mit Artikel eine Zeitangabe ("Am Steuer saß der Winter." bleibt ohne Meldung)
_JAHRESZEIT_KALENDER = frozenset({"winter", "sommer", "herbst", "frühling", "fruehling", "frühjahr", "fruehjahr",
                                  "lenz"}) | personenkontext.KALENDERWOERTER
_A13_RAMMEN_RE = re.compile(r"(?i)(?<![\wäöüß])(?:rammte|gerammt)(?![\wäöüß])")
# Fahrt eines unbekannten Worts mit Artikel ("Der Tremml fuhr zu schnell.") – nur ein Wort mit der Gestalt eines
# Familiennamens, kein Fahrzeug ("Der Wagen fuhr zu schnell.")
# bairische Namensendung: Mitlaut + "l" ("Tremml", "Gsödl", "Pfnürl", "Kreuzl", "Zachl"), nicht "-el", "-hl", "-ll"
_MUNDART_NAME_RE = re.compile(r"(?:[bcdfgkmnprstwxzß]|ch)l$")
_A13_FAHRT_DAHINTER_RE = re.compile(r"(?i)[ \t]+(?:fuhr|raste|bremste|überholte|ueberholte|wendete|parkte|bog)(?![\wäöüß])")
_A13_SCHADEN_PARTIZIP_RE = re.compile(r"(?i)(?:[ \t]+[^\s.,;:!?]+){0,4}?[ \t]+(?:verursacht|beschädigt|beschaedigt|"
                                      r"gerammt)(?![\wäöüß])")


@functools.lru_cache(maxsize=4096)
def _sachwort_er(w: str) -> bool:
    """Ist ein Wort mit der Gestalt eines Familiennamens ein Rollen-, Fahrzeug- oder Gerätewort auf "-er": eines der
    Grundwörter _ER_SACHWORT_ENDUNGEN allein ("Schwager", "Radler", "Bagger"), mit Vorsilben ("Anwohner",
    "Mitbewohner", "Aufsteiger", "Untermieter") oder mit Vorsilbe hinter einem Bestimmungswort ("Hausbewohner",
    "Wohnungsvermieter")? Ein Familien- oder Hausname aus Bestimmungswort und Grundwort ("Kirchsteiger",
    "Hochsteiger", "Oberhalter", "Grubhalter", "Hofsteiger") ist es nicht: die Endung allein schließt ihn nicht aus
    (Abnahme 2 R2). Zwischenspeicher je Wort (Nachbesserung 11, Runde 3, L1: die Selbstkontrolle fragt es je Wort einer
    Seite, oft für dasselbe Wort)."""
    k = (w or "").lower()
    for endung in _ER_SACHWORT_ENDUNGEN:
        if k.endswith(endung):
            rest = k[:-len(endung)]
            if not rest or _ER_VORSILBEN_RE.fullmatch(rest) or _ER_ABLEITUNG_RE.fullmatch(rest):
                return True
    # Geräte-, Tier- und Rollen-Grundwörter nur mit Bestimmungswort ("Hochdruckreiniger", "Heizlüfter",
    # "Spaziergänger"); das Grundwort allein ("Kocher", "Bohrer", "Regler") ist auch ein Familienname (Abnahme 5 A5-02)
    return any(k.endswith(g) and len(k) > len(g) for g in _ER_GERAET_GRUNDWORT)


# Beruf hinter "als" in einem Satz über eine Person ("Sie ist als Hebamme bei der Klinik in Traunstein.", "Er hilft am
# Wochenende als Kellner aus."; Abnahme N3): die Erkennung schwärzt ihn nur mit einem Wort der Erwerbstätigkeit
# ("tätig", "beschäftigt", "arbeitet"), die Selbstkontrolle meldet jeden Beruf der Wissensbasis – außer Rollen im
# Vorgang oder in einer Firma ("als Fahrer am Unfall beteiligt", "als Makler für Sie tätig", "als Geschäftsführer")
_ALS_BERUF_RE = re.compile(r"(?<![\wäöüß])[Aa]ls[ \t]+(?:(?:gelernte[rn]?|selbst(?:st)?ändige[rn]?|freiberufliche[rn]?|"
                           r"angestellte[rn]?|ausgebildete[rn]?)[ \t]+)?([A-ZÄÖÜ][a-zäöüß]+(?:-[A-ZÄÖÜ]?[a-zäöüß]+)*)"
                           r"(?![\wäöüß\-])")
_ALS_ROLLE = frozenset("""
makler maklerin vermittler vermittlerin fahrer fahrerin beifahrer beifahrerin gutachter gutachterin sachverständiger
sachverständige vertreter vertreterin berater beraterin betreuer betreuerin inhaber inhaberin geschäftsführer
geschäftsführerin vorstand leiter leiterin prokurist prokuristin bevollmächtigter bevollmächtigte zeuge zeugin
""".split())
# eine Person im Satz: Personalpronomen, Personen-Etikett oder Platzhalter eines Namens (keine Possessivpronomen:
# "Als Arzt gilt, wer in seinem Land approbiert ist" spricht über niemanden)
_PERSON_IM_SATZ_RE = re.compile(r"(?<![\wäöüß])(?:ich|er|sie|Ich|Er|Sie|"
                                r"Herr|Herrn|Frau|Versicherte[rn]?|versicherte[ \t]+Person|Versicherungsnehmer(?:in)?|"
                                r"Kunde|Kundin|Ehemann|Ehefrau|Sohn|Tochter|Antragsteller(?:in)?)(?![\wäöüß])|"
                                r"\[(?:PERSON|NAME|NAMEN)\b")
_SATZENDE_RE = re.compile(r"[.!?;\n]")
_WORT_RE = re.compile(r"\S+")
# eine Rolle (_ALS_ROLLE) ist im Satz ein Beruf, wenn er von Arbeit spricht ("Er fährt nachts als Fahrer für einen
# Paketdienst.", "Sie hilft im Altenheim als Betreuerin aus.", "Er ist als Vertreter für Landmaschinen unterwegs.") und
# nicht von einem Vorgang oder einer Vertretung ("als Fahrer am Unfall beteiligt", "als Betreuer seiner Mutter",
# "als Zeugin geladen"; Abnahme 2 V3)
_ROLLE_ARBEIT_RE = re.compile(r"(?i)(?<![\wäöüß])(?:tätig|beschäftigt|angestellt|arbeite\w{0,3}|arbeiten|gearbeitet|"
                              r"verdient\w{0,2}|jobbt|aushilf\w{0,4}|nebenjob\w{0,2}|hauptberuflich|nebenberuflich|"
                              r"unterwegs|hilft|half|für[ \t]+(?:einen|eine|ein)[ \t]+[A-ZÄÖÜ]\w+|"
                              r"bei[ \t]+(?:einer|einem|der|dem)[ \t]+[A-ZÄÖÜ]\w+|"
                              # eine gewohnte Tätigkeit ("Sie macht als Gutachterin Hausbesuche.", "Er betreut als
                              # Pfleger drei Patienten."; Nachbesserung 4, offener Punkt V3)
                              r"macht|führt|erstellt|betreut|berät|unterrichtet|besucht|pflegt|"
                              r"\w*besuche|\w*kunden|\w*patienten|\w*schüler|\w*aufträge)(?![\wäöüß])")
_ROLLE_VORGANG_RE = re.compile(r"(?i)(?<![\wäöüß])(?:unfall\w{0,6}|beteiligt|schaden\w{0,6}|geladen|termin\w{0,2}|"
                               r"aussage\w{0,2}|angaben|ortstermin\w{0,2}|besichtigung\w{0,2}|"
                               r"bestellt|bestallung\w{0,8}|eingesetzt|vollmacht\w{0,2}|gericht\w{0,6}|haftet|"
                               r"haftbar|verantwortlich|(?:seine[rsm]?|ihre[rsm]?|des|der)[ \t]+(?:Mutter|Vaters?|Eltern|"
                               r"Tochter|Sohne?s?|Ehefrau|Ehemann\w?|Oma|Opa|Großmutter|Großvaters?|Schwester|"
                               r"Bruders?|Tante|Onkels?|Kinder|Kindes))(?![\wäöüß])")
# höfliches "Sie" mitten im Satz spricht den Leser an, keine Person, von der der Satz handelt ("Als Handwerker
# benötigen Sie …"; Abnahme 2 A2-03)
_SIE_IM_SATZ_RE = re.compile(r"(?<=[^\s.!?;:\n])[ \t]+Sie(?![\wäöüß])")
# Rolle hinter "ist"/"war" und "den Beruf des X" (Selbstkontrolle der Ausnahmen in wissen_kontext; Abnahme 5 AB5U-07)
# auch über Zwischenwörter ("ist von Beruf Trainer der F-Jugend", "ist hauptberuflich …", "war damals …"; Abnahme 6 A6-05)
# Zwischenwörter ohne "als": "ist als Betreuer seiner Mutter tätig" ist ein Vertretungsamt (Abnahme 2 A2-03) – die Regel
# "als … tätig" der Erkennung entscheidet dort
_IST_ROLLE_RE = re.compile(r"(?<![\wäöüß])(?:ist|war|wird|wurde)(?:[ \t]+(?:von[ \t]+Beruf|(?!als[ \t])[a-zäöüß0-9]{2,20})){0,2}"
                           r"[ \t]+([A-ZÄÖÜ][a-zäöüß]{3,30})(?![\wäöüß\-])")
_BERUF_DES_TREFFER_RE = re.compile(r"(?i)(?<![\wäöüß])(?:den|einen|seinen|ihren|vom|zum|im|dem)[ \t]+Beruf[ \t]+(?:des|der|eines|einer)"
                                   r"[ \t]+((?-i:[A-ZÄÖÜ])[a-zäöüß]{3,30})(?![\wäöüß\-])")
# Einstufung der angeschriebenen Person nach ihrem Beruf ("Berufsgruppenrabatt", "Rabatt", "Nachlass", "eingestuft")
_EINSTUFUNG_RE = re.compile(r"(?i)(?<![\wäöüß])(?:[\wäöüß]*rabatt\w{0,2}|[\wäöüß]*nachlass\w{0,2}|"
                            r"berufsgruppe\w{0,8}|eingestuft|einstufung\w{0,2}|sondertarif\w{0,2})(?![\wäöüß])")
_SATZTEIL_HINTER_ETIKETT_RE = re.compile(r"[ ]+(?:der|des|dem|den|die|das|eines|einer|einem|im|in|bei|beim|zum|zur|"
                                         r"seit|für|fuer)[ ]")
_EINHEIT_RE = re.compile(
    r"^\s?(?:%|‰|€|EUR|Euro|USD|CHF|T€|TEUR|Mio\.?|Mrd\.?|km|m²|m2|qm|cm|mm|m\b|kg|g\b|t\b|ccm|cm³|kW|kWh|"
    r"PS|l\b|"
    r"Liter|Stück|Stk\.?|Monate?n?|Jahre?n?|Tage?n?|Wochen?|Stunden?|Std\.?|Minuten?|Min\.?|Punkte?n?|Uhr|"
    r"Personen|Seiten|Zeichen|dpi|px|Prozent|Promille|"
    # ausgeschriebene Längen- und Flächenmaße, Toleranz ("6.0000 Meter", "1.2500 lfm", "0.9000 Fuß", "4.6895 ± 0.5")
    r"Meter|Metern|Zentimeter|Millimeter|Kilometer|lfm|lfdm|Fuß|Fuss|feet|Zoll|inch|Hektar|±)(?![\w])",
    re.IGNORECASE)
_WAEHRUNG_VOR_RE = re.compile(r"(?:€|EUR|Euro|USD|CHF|Betrag|Summe)\s?:?\s?$", re.IGNORECASE)
_STRASSEN_ENDUNG = (r"(?:straße|strasse|str\.|str\b|weg|platz|allee|gasse|ring|damm|ufer|chaussee|steig|pfad|"
                    r"stieg|graben|markt|wall|kamp|deich|anger|promenade|zeile|berg|hof|feld|garten|park|"
                    r"brücke|tor|gang|winkel|höhe|aue|bogen|wiese|grund|redder|twiete|siedlung|terrasse)")
_STRASSE_RE = re.compile(
    r"(?<![\w\-])((?:[A-ZÄÖÜ][\wäöüßÄÖÜ'.]*[\s\-]){0,3}[A-ZÄÖÜ]?[\wäöüßÄÖÜ\-]*" + _STRASSEN_ENDUNG +
    r")[ \t]{0,2}(\d{1,4}(?:[ ]?[a-zA-Z](?![\w]))?(?:[ ]?[-/][ ]?\d{1,4}[a-zA-Z]?)?)(?![\w,.]\d|[\d])",
    re.IGNORECASE)
_STRASSE_PRAEP_RE = re.compile(
    r"(?<![\w\-])((?:Am|An der|An den|An dem|Auf der|Auf dem|Auf den|Im|In der|In den|In dem|Zum|Zur|"
    r"Hinter der|Hinter dem|Hinter den|Unter den|Unter der|Vor dem|Vor den|Über der|Bei der|Platz der|"
    r"Platz des|Alt|Neue|Alte|Obere|Untere|Kleine|Große|Lange|Hohe)[\s\-]"
    r"(?:[A-ZÄÖÜ][\wäöüßÄÖÜ\-]+[ ]){0,2}[A-ZÄÖÜ][\wäöüßÄÖÜ\-]+)[ \t]{1,2}"
    r"(\d{1,4}(?:[ ]?[a-zA-Z](?![\w]))?)"
    r"(?![\w,.]\d|[\d])", re.IGNORECASE)
# Verweis statt Straße: ein klein geschriebenes Verweiswort vor einem bloßen Straßenwort ("laut Feld 5", "gem. Feld 7",
# "siehe Platz 2") – eine Straße schreibt ihren Artikel groß ("Am Feld 5", "Im Grund 3")
_VERWEIS_STRASSE_RE = re.compile(r"(?:^|[ \t])(?:laut|lt\.|gem\.|gemäß|siehe|vgl\.|aus|in|im|nach|unter)[ \t]+"
                                 + r"(?i:" + _STRASSEN_ENDUNG + r")$")
# Straßenname ohne Hausnummer als ganze Zelle (Zellumbruch: die Hausnummer steht am Anfang der Zeile darunter)
_STRASSENNAME_ZELLE_RE = re.compile(
    r"(?:[A-ZÄÖÜ][\wäöüßÄÖÜ'.]*[\s\-]){0,3}[A-ZÄÖÜ]?[\wäöüßÄÖÜ\-]*" + _STRASSEN_ENDUNG + r"\.?"
    r"|(?:Am|An der|An den|An dem|Auf der|Auf dem|Auf den|Im|In der|In den|In dem|Zum|Zur|Hinter der|Hinter dem|"
    r"Hinter den|Unter den|Unter der|Vor dem|Vor den|Über der|Bei der|Platz der|Platz des|Alt|Neue|Alte|Obere|"
    r"Untere|Kleine|Große|Lange|Hohe)[\s\-](?:[A-ZÄÖÜ][\wäöüßÄÖÜ\-]+[ ]){0,2}[A-ZÄÖÜ][\wäöüßÄÖÜ\-]+",
    re.IGNORECASE)
_HAUSNUMMER_VORN_RE = re.compile(r"[ \t]*(\d{1,4}(?:[ ]?[a-zA-Z])?)(?![\w.])")
# Wörter, mit denen ein Straßenname beginnen kann, die aber auch gewöhnliche Wörter sind ("Straße des 17. Juni")
_STRASSEN_ANFANG = frozenset({"straße", "strasse", "str", "platz", "weg", "allee", "gasse", "ring", "damm", "ufer",
                              "chaussee", "am", "an", "auf", "im", "in", "zum", "zur", "unter", "hinter", "vor",
                              "alt", "alte", "alter", "neue", "neuer", "obere", "untere", "kleine", "große", "lange",
                              "hohe", "hoher"})
_POSTFACH_RE = re.compile(r"(?i)(?<![\w])Postfach[ \t:]+(\d[\d ]{2,10}\d)")
_PLZ_ORT_RE = re.compile(r"(?<![\w\-/.,])(?:D[-\s])?(\d{5})[ \t]{1,2}([A-ZÄÖÜ][\wäöüßÄÖÜ.\-]+"
                         r"(?:[ \t](?:am|an|im|in|bei|ob|v\.|vor|der|d\.|a\.|i\.|"
                         r"[A-ZÄÖÜ(][\wäöüßÄÖÜ.\-)]*)){0,4})")
# Ort-Datum-Zeile ("Tübingen, 14. Januar 2025", "St. Ingbert, 11.08.2025") – Gruppe 1: der Ort
_ORT_DATUM_RE = re.compile(r"(?:^|(?<=\t))[ ]*((?:[A-ZÄÖÜ][\wäöüßÄÖÜ.\-]*|St\.)"
                           r"(?:[ ](?:am|an|im|in|bei|ob|der|v\.|d\.|i\.|[A-ZÄÖÜ(][\wäöüßÄÖÜ.\-)]*)){0,4}),[ ]?"
                           r"(?:den\s+)?\d{1,2}\.\s?(?:\d{1,2}\.\s?\d{2,4}|[A-ZÄÖÜa-zäöü]+\.?\s\d{4})")

# Datumsformen (Tag, Monat, Jahr) und Bereiche
_DATUM_RES = (
    (re.compile(r"(?<![\d.,/])(\d{1,2})\.[ ]?(\d{1,2})\.[ ]?(\d{4}|\d{2})(?![\d]|\.\d)"), "tmj"),
    (re.compile(r"(?<![\d.,/-])(\d{4})-(\d{1,2})-(\d{1,2})(?![\d])"), "jmt"),
    (re.compile(r"(?<![\d.,/])(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})(?![\d/])"), "tmj"),
    # ein Trenner als Komma vertippt oder verlesen ("17,03.1968", "17.03,1968") – wie die Erkennung nur mit vierstelligem
    # Jahr (struktur._DATUM_RE)
    (re.compile(r"(?<![\d.,/])(\d{1,2}),[ ]?(\d{1,2})\.[ ]?((?:19|20)\d{2})(?![\d]|[.,]\d)"), "tmj"),
    (re.compile(r"(?<![\d.,/])(\d{1,2})\.[ ]?(\d{1,2}),[ ]?((?:19|20)\d{2})(?![\d]|[.,]\d)"), "tmj"),
    (re.compile(r"(?<![\d.])(\d{1,2})\.?[ ]?(Jan(?:uar)?|Jänner|Feb(?:ruar)?|März|Mär|Maerz|Apr(?:il)?|Mai|"
                r"Juni?|Juli?|Aug(?:ust)?|Sept?(?:ember)?|Okt(?:ober)?|Nov(?:ember)?|Dez(?:ember)?)\.?[ ]?"
                r"(\d{4})(?![\d])", re.IGNORECASE), "tMj"),
)
# OCR: Datum mit einer angehängten Ziffer (Tabellenlinie oder Fleck als Ziffer gelesen: "01.07.20836") – und mitten in
# einer Ziffernfolge oder mit verlesenem Trenner ("120.01.2025" mit "|" als "1" davor, "01.04:2022")
_DATUM_OCR_RES = ((re.compile(r"(?<![\d.,/])(\d{1,2})\.(\d{1,2})\.(\d{4})\d(?![\d])"), "tmj"),
                  (re.compile(r"(\d{1,2})[.:,](\d{1,2})[.:,](\d{4})(?![\d])"), "tmj"))
# Form eines Datums (auch ungültig verlesen: "0.04.2025", "06.36.1896") – keine Telefon- oder Kennnummer
_DATUMSFORM_RE = re.compile(r"\d{1,2}[.:,]\d{1,2}[.:,](?:\d{2}|\d{4,5})|(?:0?[1-9]|1[0-2])[.:/](?:19|20)\d{2}")
# … davon nur die Formen, die ein Datum sein KÖNNEN: Tag bis 31, Monat bis 12 (auf der Textebene vierstelliges Jahr
# 19xx/20xx, auf OCR-Zeilen auch zwei- oder fünfstellig verlesen) – oder Monat/Jahr ("08.1987")
_DATUMSFORM_TMJ_RE = re.compile(r"(\d{1,2})[.:,](\d{1,2})[.:,](\d{2}|\d{4,5})")
_MONAT_JAHR_RE = re.compile(r"(?:0?[1-9]|1[0-2])[.:/](?:19|20)\d{2}")
# Monat/Jahr als Partner eines Zeitraums ("08.1987 31.12.1989"), auf OCR-Zeilen auch ein verlesenes Datum
_MONAT_JAHR_IN_ZEILE_RE = re.compile(r"(?<![\d.,/])(?:0?[1-9]|1[0-2])[./](?:19|20)\d{2}(?![\d]|[.,/]\d)")
_DATUM_VERLESEN_RE = re.compile(r"(?<![\d])\d{1,2}[.,:]{1,2}\d{1,2}[.,:]{1,2}\d{2,5}(?![\d])")
_OCR_RAND = " \t‚„,.'’`´|;:"           # Krümel der OCR vor/hinter einem Wert ("‚01.12.1990")
# Diagnosekontext für Diagnoseschlüssel ohne Buchstaben ("125.11" als OCR-Lesung von "I25.11")
_DIAGNOSE_RE = re.compile(r"(?i)diagnos|icd|befund|krankheit|erkrankung|syndrom|störung|leiden|beschwerden|"
                          r"hypertonie|insuffizienz|fraktur|arthrose|entzündung|infekt")
# Geburtsjahr hinter seinem Etikett ("Geburtsjahr: 1983", "Geb.-Jahr 1979", "Geburtsjahr der versicherten Person:
# 1979", "Jahrgang 1961", "Jg. 1961") – dieselben Etiketten wie die Erkennung (muster._JAHRGANG_RE)
_GEBURTSJAHR_RE = re.compile(
    r"(?<![\wäöüß])(?:(?i:jg\.|jahrgang)[ \t]*|(?i:geburtsjahr(?:gang)?|geb\.-?[ \t]?jahr)"
    r"(?:[ \t]+(?:des|der)[ \t]+[^\W\d_]+(?:[ \t]+[^\W\d_]+)?)?[ \t]*:?[ \t]*)((?:19|20)\d{2})(?![\d/\-]|[.,]\d)")
# Datum direkt an einer Person (Familienkontext): Trenner zwischen Name/Platzhalter und Datum
_FAMILIE_TRENNER_RE = re.compile(r"(?:[ \t]*(?:,|\(|\*)[ \t]*|[ \t]*\t[ \t]*|[ \t]+[-–][ \t]+|[ \t]+)$")
_PERSON_PLATZHALTER_ENDE_RE = re.compile(r"\[(?:PERSON|P|FAMILIE|F|NAME)\b[^\]\n]{0,12}\]$")
_BEREICH_DANACH_RE = re.compile(r"^\s?(?:-|–|—|bis(?:\s+zum)?|to)\s?\d")
_BEREICH_DAVOR_RE = re.compile(r"(?:-|–|—|\bbis(?:\s+zum)?|\bvon|\bvom|\bab|\bseit|\bzwischen|\bperiod)\s?$",
                               re.IGNORECASE)
_UHRZEIT_RE = re.compile(r"(?<![\d.:])\d{1,2}[:.]\d{2}(?::\d{2})?\s?(?:Uhr|h\b)"
                         r"|(?<![\d.:])\d{1,2}:\d{2}(?::\d{2})?(?![\d])")
_BETRAG_RE = re.compile(r"(?<![\d.,])(?!0\d)(?:\d{1,3}(?:\.\d{3})+,\d{1,2}|\d{1,3}(?:\.\d{3})+(?![.,]?\d)"
                        r"|\d+,\d{1,2}|\d+,[-–]{1,2})(?![\d])")
_PARAGRAF_RE = re.compile(r"(?:§§?|Art\.|Artikel|Abs\.|Absatz)\s?\d+[a-z]?(?:\s?(?:Abs\.|Satz|S\.|Nr\.|Ziff\.|"
                          r"lit\.)\s?\d+[a-z]?)*")
_JAHRESBEREICH_RE = re.compile(r"(?<![\d])(?:19|20)\d{2}\s?[/\-–]\s?(?:19|20)?\d{2}(?![\d])")
# Prozentangabe; (?<!\d): ein Treffer beginnt nur am Anfang einer Ziffernfolge – dieselben Treffer wie ohne (wo ein
# späterer Anfang in derselben Folge träfe, trifft schon der erste), aber kein Neuversuch an jeder Ziffer einer langen
# Kette, der quadratisch wuchs (Nachtrag N10, GT-04: 64 000 Ziffern 76 s in _Seitenpruefung._maske)
_PROZENT_RE = re.compile(r"(?<!\d)\d+(?:,\d+)?\s?%")
# Diagnoseschlüssel nach ICD-10 ("I25.11", "S93.40") – die OCR liest den Buchstaben oft als Ziffer oder Klammer
_ICD_RE = re.compile(r"\(?[A-Z0-9(]\d{2}\.\d{1,2}[A-Z!*+]?\)?")
# Kennungsartige Zeichenfolgen (Buchstaben/Ziffern mit inneren Trennern)
_TOKEN_RE = re.compile(r"[0-9A-Za-zÀ-ÖØ-öø-ɏ]+(?:(?:[./\-]|(?<=\d):(?=\d))[0-9A-Za-zÀ-ÖØ-öø-ɏ]+)*")
_LUECKE_KETTE = frozenset(" /-()")
_IBAN_RE = re.compile(r"(?<![A-Za-z0-9])([A-Z]{2}[ ]?\d{2}(?:[ ]?[A-Z0-9]{4}){2,7}(?:[ ]?[A-Z0-9]{1,4})?)"
                      r"(?![A-Za-z0-9])")
_IBAN_DE_LOSE_RE = re.compile(r"(?<![A-Za-z0-9])(DE[ ]?\d{2}(?:[ ]?\d){18})(?![0-9])")
# IBAN in Kästchen (Kammfeld eines gedruckten Formulars): jedes Zeichen einzeln, Gruppen durch Spaltentrenner
_IBAN_KAMM_RE = re.compile(r"(?<![A-Za-z0-9])([A-Z][ \t]{1,3}[A-Z](?:[ \t]{1,3}\d){2}(?:[ \t]{1,3}[A-Z0-9]){10,30})"
                           r"(?![A-Za-z0-9])")
# … von der OCR gelesen: handschriftlich in Kästchen, die Kästchen verschmelzen und Ziffern werden zu Buchstaben
# ("D/E  6 9 j0 3 8 8  5i2 4 3") – eine deutsche IBAN, auch wenn nur ein Teil lesbar ist (_kamm_iban_ocr)
_IBAN_KAMM_OCR_RE = re.compile(r"(?<![A-Za-z0-9])(D[ \t/|.]{0,3}E(?:[ \t]{1,3}[0-9OoQDIl|!ijJSsBZz]{1,3}){4,})"
                               r"(?![A-Za-z0-9])")
_ZIFFERNAEHNLICH = str.maketrans("OoQDIl|!ijJSsBZz", "0000111111155822")
_GLAEUBIGER_ID_RE = re.compile(r"[A-Z]{2}\d{2}\s?ZZZ")
_GLAEUBIGER_ETIKETT_RE = re.compile(r"(?i)Gläubiger[\s-]?(?:ID|Identifikations(?:nummer)?|Ident(?:nummer)?)"
                                    r"(?:[\s-]?Nr\.?)?[\s.:#]*$")
_SVNR_RE = re.compile(r"(?<![\dA-Za-z])(\d{2}[ ]?\d{6}[ ]?[A-Za-z][ ]?\d{2}[ ]?\d)(?![\dA-Za-z])")
_KVNR_RE = re.compile(r"(?<![A-Za-z0-9])([A-Z][ ]?\d{3}[ ]?\d{3}[ ]?\d{3})(?![A-Za-z0-9])")
_FIN_RE = re.compile(r"(?<![A-Za-z0-9])((?=[A-HJ-NPR-Z0-9]{17}(?![A-Za-z0-9]))(?=[A-HJ-NPR-Z0-9]*\d)"
                     r"(?=[A-HJ-NPR-Z0-9]*[A-HJ-NPR-Z])[A-HJ-NPR-Z0-9]{17})")
_KARTE_RE = re.compile(r"(?<![\d])((?:\d{4}[ \-]?){3}\d{1,4}|\d{4}[ \-]?\d{6}[ \-]?\d{5})(?![\d])")
# Kfz-Kennzeichen ohne Etikett: die Form der Erkennung (kennungsformen.kennzeichen_stellen – nur mit amtlichem
# Unterscheidungszeichen, Modellcodes wie "KTM RC 390" nicht); dazu Kürzel, die in Versicherungstexten keine
# Unterscheidungszeichen sind
_KFZ_SPERRE = frozenset({
    "AVB", "AKB", "AHB", "AGB", "ARB", "AUB", "ABB", "ALB", "BGB", "DIN", "ISO", "SGB", "VVG", "VAG", "HGB",
    "EWG", "VO", "KFZ", "PKW", "LKW", "SF", "PKV", "GKV", "DRV", "BMW", "VW", "ABS", "PDF", "PIN", "TAN", "IBAN",
    "BIC", "BLZ", "TEL", "FAX", "VON", "ZUM", "ZUR", "EU", "UN", "USA", "EDV", "USB", "GPS", "TÜV", "GDV", "BU",
    "KV", "LV", "RV", "KH", "VK", "TK", "HR", "HRB", "HRA", "NR", "AZ", "GZ", "ST", "ART", "IV", "VI", "II",
    "III", "XL", "CO", "UND", "ODER", "DIE", "DER", "DAS", "MIT", "FÜR", "AUF", "AUS", "BEI",
})
_BIC_RE = re.compile(r"(?<![A-Za-z0-9])([A-Z]{4}(?:DE|AT|CH|LI|LU|FR|IT|ES|NL|BE|PL|GB|IE|DK|SE|NO|FI|PT|CZ|SK|HU|"
                     r"HR|SI|RO|BG|GR|TR|US)[A-Z0-9]{2}(?:[A-Z0-9]{3})?)(?![A-Za-z0-9])")
_AUSWEIS_ETIKETT_RE = re.compile(
    r"(?:(?i:Personalausweis|Ausweis|Reisepass|Pass|Führerschein|Fuehrerschein|Aufenthaltstitel|"
    r"Dokumenten|Ausweisdokument|Identitätskarte)[\w\-.]*|(?<![\w-])ID)(?:[\s-]?(?i:Nr\.?|Nummer|No\.?))?"
    r"[\s.:(]*$")
# Kennungen mit eigener Wertform hinter ihrem Etikett – eVB-Nummer, Transferticket, Kartenprüfnummer: Etiketten,
# Wertformen und die Regel "Etikett + Wert" sind dieselben wie in der Erkennung (kennungsformen.py, Gegenprüfung Runde
# 4c: getrennt gebaut hatten beide dieselben Lücken); hier kommen die Kartenangabe des Platzhalters [KREDITKARTE] und
# die eVB mit Einfügungen der Texterkennung dazu ("K7/H3MY9P", auf jeder Zeile: die Ausgabe kann OCR-Text tragen)
_FORM_GRUND = {"evb": "eVB-Nummer", "ticket": "Transferticket", "cvc": "Kartenprüfnummer"}
_PLZ_DAVOR_RE = re.compile(r"(?<![\d.,/])\d{4,5}[ \t]+$")
_OHNE_ETIKETT_GRUND = {"mac": "MAC-Adresse (Gerätekennung)", "eid": "EID einer eSIM (Gerätekennung)",
                       "mastr": "Nummer im Marktstammdatenregister (Anlage bzw. Betreiber)",
                       "aktenzeichen": "Aktenzeichen eines Gerichts oder einer Staatsanwaltschaft",
                       "grundbuch": "Grundbuch- bzw. Flurstücksangabe (bestimmt das Grundstück)"}
# Formen der neuen Kategorien (Runde 5, Paket K2): dieselben wie in der Erkennung (kennungsformen); Grund und Art
_NEUE_FORMEN = ((kennungsformen.ip_adressen, "IP-Adresse", "form"),
                (kennungsformen.koordinaten, "Standort-Koordinaten", "form"),
                (kennungsformen.email_verschleiert, "E-Mail-Adresse (verschleiert)", "kontakt"),
                (kennungsformen.zugangsdaten, "Zugangsdaten (Benutzer, Kennwort, PIN, Code)", "kennung"),
                (kennungsformen.zugangscode_verdacht, "Zugangscode (Ziffern hinter „Code“ oder einem Schloss)",
                 "kennung"),
                # Code eines Alarms als Ereignis ohne Bedienung ("Feueralarmcode 3401"): Ereignis- oder Bediencode
                # (Abnahme 5 A5-10, Grundsatz P2)
                (kennungsformen.alarm_code_mehrdeutig, "Code eines Alarms (Ereignis- oder Bediencode?)", "kennung"),
                # Code an einem Schloss oder Gerät, den die Regeln als Geräteanzeige stehen lassen ("Das Codeschloss
                # meldete Code 6263, bitte dann die Batterie tauschen."): Fehler- oder Schlosscode (Abnahme 6 A6-12, P2)
                (kennungsformen.geraet_code_mehrdeutig, "Code an einem Schloss oder Gerät (Anzeige- oder Schlosscode?)",
                 "kennung"),
                # Code an einem Möbelschrank, den der Satz als Produkt belegt ("Der Kleiderschrank aus dem Katalog hat
                # den Code 4471."): Produkt- oder Schlosscode (Abnahme 5 A5-06, Grundsatz P1)
                (kennungsformen.moebel_code_mehrdeutig, "Code an einem Möbel (Produkt- oder Schlosscode?)", "kennung"),
                (kennungsformen.profilnamen, "Profil- bzw. Kontoname", "kontakt"))
_KREDITKARTE_PLATZHALTER_RE = re.compile(r"\[KREDITKARTE\]")
# Geburtsname direkt hinter "geb." / "geb:" / "geborene" ("[PERSON A] geb. Quarnstedt", "GEB. QUARNSTEDT") – nicht
# "Gebr." (Gebrüder), nicht "Geb." am Satz-/Zeilenanfang (Gebäude, Gebühr), nicht über eine Spaltenlücke
_GEBURTSNAME_DAVOR_RE = re.compile(
    r"(?:(?<![\wäöüß.\-])(?:geb|GEB)(?:\.:?|:|,)?|(?<=[A-Za-zÄÖÜäöüß\]][ ])Geb\.|(?<=[A-Za-zÄÖÜäöüß\]],[ ])Geb\.|"
    r"(?<![\wäöüß])(?P<geborene>geborene[rn]?|GEBORENE[RN]?|Geborene[rn]?)"
    # "gab.", "gcb.", "qeb." – so liest die Texterkennung "geb." ("[PERSON A] gab. Quarnstedt"); nur zwischen zwei
    # Namen
    r"|(?<=[A-Za-zÄÖÜäöüß\]][ ])(?P<gab>" + kennungsformen.GEB_VERLESEN + r")\.)"
    # Leerzeichen dahinter – direkt hinter "geb." / "geb:" auch keines ("geb.Quarnstedt")
    r"(?:[ ]{1,3}|(?<=[.:]))(?:(?:von|van|de|der|den|zu|zur|vom|ten|ter|da|di|dos|del|du|la|le|"
    r"VON|VAN|DE|DER|DEN|ZU|ZUR|VOM)[ ]+){0,2}$")
# "[PERSON A] GEB. ⇥⇥ AMBERGER", "[PERSON A] ⇥⇥ GEB. ⇥⇥ ISRAEL": so liest die Texterkennung die Lücken einer
# Festbreiten-Liste – hinter einem Namen oder Platzhalter (unten geprüft), nicht als Spaltenkopf ("Name ⇥⇥ geb. ⇥⇥
# Ort"); am Zeilenanfang ("GEB. ⇥⇥ ISRAEL": die Kontroll-OCR einer geschwärzten Liste liest den Namen davor nicht)
_GEBURTSNAME_DAVOR_ZELLE_RE = re.compile(r"(?:(?<=[A-Za-zÄÖÜäöüß\]][ ])|(?<=[A-Za-zÄÖÜäöüß\]]\t\t)|^)(?:geb|GEB|Geb)\."
                                         r"(?P<zelle>[ ]?\t\t[ ]?)$")
# Füllwörter hinter "geb." sind kein Geburtsname ("Familienstand: geb. Ledig", "Weber geb. Unbekannt")
_GEBURTSNAME_FUELLWORT = frozenset({"siehe", "wie", "keiner", "keine", "kein", "unbekannt", "entfällt", "entfaellt",
                                    "ledig", "verheiratet", "geschieden", "verwitwet", "gleich", "identisch", "dito",
                                    "nein", "ja", "ohne", "nicht", "oben", "unten"})
# hinter dem Wort geht ein Datum weiter ("geb. Mai 1980", "geb. Od. Dez. 1973" – OCR für "04. Dez. 1973") – nicht in
# der nächsten Zelle ("AMBERGER ⇥⇥ 12.03.1980": das Geburtsdatum der Liste)
_DATUM_DAHINTER_RE = re.compile(r"(?![ ]*\t\t)[ \t]*(?:\d|\.[ \t]*(?:\d|(?i:"
                                + "|".join(sorted(_MONATE, key=len, reverse=True)) + r")(?![\wäöüß])))")
_URL_RE = re.compile(r"(?i)(?<![\w@])((?:https?://|www\.)[\w\-.~/%?#=&+]+|[\w\-]+\.(?:de|com|net|org|eu|info)"
                     r"(?:/[\w\-./~%?#=&+]*)?)(?![\w@])")
_EMAIL_RE = re.compile(r"(?<![\w.+\-])([\w.+\-ÄÖÜäöüß]+)\s?(?:@|\(at\)|\[at\])\s?"
                       r"([\w\-ÄÖÜäöüß]+(?:\s?\.\s?[\w\-]+)+)", re.IGNORECASE)
_PLUS_CC_RE = re.compile(r"(?<![\w+])\+\s?\d{1,3}[\s(/\-]{0,3}\d")
# Gleiche Sprache wie L(?:L|['’](?=L))*(?:-L(?:L|['’](?=L))*)*, aber ohne Gruppe je Buchstabe: die Regex-Engine legte
# dort je Zeichen einen Rücksprungpunkt ab (2 MB für ein Wort aus 16 000 Buchstaben; unter Windows je Suche frisch
# vom System geholt). So bleibt der Speicher konstant (etwa 2 KB) für Wörter ohne Bindestriche oder Apostrophe – mit
# solchen wächst er mit ihrer Zahl, bleibt aber ein Vielfaches kleiner als vorher (wie wissen._TOKEN_RE). Die
# Zerlegung ist auf langen Wörtern 4- bis 5-mal schneller, auf gewöhnlichen Seitentexten etwa 1,5-mal.
_NAMENSWORT_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+|-[^\W\d_]+)*")
_PLATZHALTER_RE = re.compile(r"\[[A-ZÄÖÜẞ0-9][A-ZÄÖÜẞ0-9 .,/&+\-]{0,38}\]")
_PERSONEN_PLATZHALTER_RE = re.compile(r"\[(?:PERSON|P|FAMILIE|F|NAME)\b")
# Personen-Platzhalter, wie die Kontroll-OCR ihn im grauen Rechteck verliest (Klammern als I, | oder l, P als R, ohne
# Leerzeichen): nur zusammen mit dem Schwärzungsrechteck um das Wort ein Platzhalter (_ocr_personen_platzhalter_neben)
_OCR_PERSONEN_PLATZHALTER_RE = re.compile(r"\S*(?:[PR]ERSON|ERSON[ ]?[A-Z]|FAMILI|NAME)\S*")
_NUR_PLATZHALTER_RE = re.compile(r"(?:\[[A-ZÄÖÜ0-9][A-ZÄÖÜ0-9 \-]{0,24}\][\s,;.]*)+")
_PERSON_PLATZHALTER_GANZ_RE = re.compile(r"\[(?:PERSON|P|FAMILIE|F|NAME|NAMEN)\b[^\]\n]{0,12}\]")
# ein Datum als eigene Zelle bzw. in einer Zeile (Personenreihe der Selbstkontrolle, Nachprüfung NP-09)
_DATUM_ZELLE_RE = re.compile(r"\d{1,2}[./]\d{1,2}[./](?:\d{4}|\d{2})")
_DATUM_IN_ZEILE_RE = re.compile(r"(?<![\d.])\d{1,2}[./]\d{1,2}[./](?:\d{4}|\d{2})(?![\d.])")
_ANSCHRIFT_PLATZHALTER_RE = re.compile(r"\[(?:ADRESSE|PLZ|STRASSE|ORT)\b")
# Bruchstücke von Platzhaltern, wie die OCR sie liest ("PERS", "ORTI", "[PLZ")
_PLATZHALTER_WOERTER = ("PERSON", "FAMILIE", "ADRESSE", "STRASSE", "TELEFON", "VERTRAGS", "GEB-DATUM", "DATUM",
                        "KENNZEICHEN", "AUSWEIS", "STEUER", "MANDATSREFERENZ", "KREDITKARTE", "GESCHWÄRZT",
                        "BEGRIFF", "E-MAIL", "KINDERGELD", "PLZ", "ORT", "IBAN", "BIC", "FIN", "SV-NR", "KV-NR")
# Ganze Platzhaltertexte, wie die OCR sie als ein Wort liest (ohne Klammern und Leerzeichen: "PERSONA" aus
# "[PERSON A]", "PLZORT" aus "[PLZ ORT]", "STEUER-ID"); ein Bruchstück ist der Anfang eines solchen Texts
_PLATZHALTER_KOMPAKT = _PLATZHALTER_WOERTER + tuple(
    f"{wort}{zusatz}" for wort in ("PERSON", "FAMILIE") for zusatz in "ABCDEFGHIJKLMNOPQRSTUVWXYZ") + (
    "STEUER-ID", "STEUER-NR", "VERTRAGS-NR", "AUSWEIS-NR", "KINDERGELD-NR", "PLZORT")
_PLATZHALTER_KOMPAKT_MENGE = frozenset(_PLATZHALTER_KOMPAKT)
# alle Anfänge der ganzen Platzhaltertexte bzw. der Platzhalterwörter: eine Mengenabfrage je Wort statt einer Schleife
# über alle Platzhaltertexte (Nachbesserung 11, Runde 3, L1 – die Selbstkontrolle fragt das für jedes Wort einer Seite)
_PLATZHALTER_KOMPAKT_ANFAENGE = frozenset(p[:i] for p in _PLATZHALTER_KOMPAKT for i in range(1, len(p) + 1))
_PLATZHALTER_WOERTER_ANFAENGE = frozenset(p[:i] for p in _PLATZHALTER_WOERTER for i in range(1, len(p) + 1))
_PLATZHALTER_NUMMER_RE = re.compile(r"(?:PERSON|FAMILIE)\d{1,3}")     # ab der 27. Person: "[PERSON 27]"
_KLAMMER_OCR = "]IJL1|)}!"              # so liest die OCR die schließende Klammer eines Platzhalters ("ORTI", "PERSONAJ")
# Rollen-/Funktionswörter, hinter denen Personennamen stehen (zusätzlich zu den Personen-Etiketten)
_ROLLEN = ("Vorstand", "Vorstände", "Vorstandsvorsitzender", "Vorstandsvorsitzende", "Aufsichtsrat",
           "Vorsitz Aufsichtsrat", "Vorsitzender des Aufsichtsrats", "Vorsitzende des Aufsichtsrats",
           "Aufsichtsratsvorsitzender", "Aufsichtsratsvorsitzende", "Geschäftsführer", "Geschäftsführerin",
           "Geschäftsführung", "Inhaber", "Inhaberin", "Prokurist", "Prokuristin", "Sachbearbeiter",
           "Sachbearbeiterin", "Ansprechpartner", "Ansprechpartnerin", "Bearbeiter", "Bearbeiterin",
           "Unterschrift", "gez.", "i. A.", "i.A.", "i. V.", "i.V.", "ppa.", "per pro", "Name", "Vorname",
           "Nachname", "Zeuge", "Zeugin", "Gutachter", "Gutachterin", "Sachverständiger", "Arzt", "Ärztin",
           "Vertreten durch", "vertreten durch")
# typische Endungen deutscher Substantive/Partizipien – unbekannte Wörter damit sind keine Namen
_NOMEN_ENDUNG = re.compile(r"(?i)(?:ung|ungen|heit|keit|schaft|tion|tionen|ität|ismus|nis|tum|ender|ende|ierte|"
                           r"ierter|ierten|isch|ische|lich|liche|chen|schein|zeichen|nummer|datum|summe|betrag|"
                           r"beitrag|vertrag|stelle|erin|innen)$")
_ORG_ENDWORT = re.compile(r"(?i)-(?:straße|strasse|str|weg|platz|allee|ring|damm|ufer|gasse|brücke|park|center|haus|"
                          r"schule|klinik|klinikum|institut|stiftung|gymnasium|apotheke|zentrum|kaserne|halle|"
                          r"stadion|preis|medaille|gesetz|verordnung|rente|plan|programm|modell|tarif)$")
_TITEL_KURZ = frozenset({"herr", "herrn", "frau", "fr", "hr", "dr", "prof", "dipl", "ing", "mag", "lic"})
_AKADEMISCH = frozenset({"med", "rer", "nat", "jur", "phil", "dent", "vet", "pol", "oec", "habil", "dipl", "ing",
                         "kfm", "sc", "techn", "theol", "agr", "h", "c", "univ", "mult"})
# Kürzel und Zeichen von Firmen-, Kanzlei- und Praxiszeilen ("Berger & Kollegen", "Co. KG", "LL.M.", "e.K."), ohne
# Punkte und klein: keine Personenangabe (Unterschriftsblöcke und Personenangaben auf Scans)
_KUERZEL = frozenset({"&", "+", "co", "cie", "llm", "llb", "mba", "msc", "bsc", "ma", "ba", "phd", "ek", "ev", "eg",
                      "dres", "partg", "partgmbb", "mbb", "ggmbh", "inh", "jun", "jr", "sen", "sr", "ua"})
# Wörter von Grußformeln (auch als eigene Zeile, wenn das Seitenmodell eine schräge Formel zerlegt)
_GRUSS_WOERTER = frozenset({"mit", "freundlichen", "freundlichem", "freundliche", "grüßen", "grüssen", "grüße",
                            "grüsse", "gruß", "gruss", "besten", "beste", "herzlichen", "herzliche", "lieben", "liebe",
                            "vielen", "viele", "kollegialen", "verbindlichen", "schöne", "hochachtungsvoll", "mfg"})
# Organisationseinheiten und Himmelsrichtungen in Funktionszeilen ("Hauptagentur Nord", "Filialdirektion Süd"), die
# die Wissensbasis nicht als Allerweltswörter führt – auch als letztes Glied eines Kompositums
_EINHEITEN = frozenset({"agentur", "hauptagentur", "generalagentur", "bezirksagentur", "direktion", "filialdirektion",
                        "bezirksdirektion", "regionaldirektion", "landesdirektion", "niederlassung", "kanzlei",
                        "sozietät", "partnerschaft", "gemeinschaftspraxis", "kollegen", "kolleginnen", "nord", "süd",
                        "ost", "west", "mitte", "nordost", "nordwest", "südost", "südwest",
                        # Sparten in Abteilungszeilen ("Leistungsabteilung Kranken", "Schadenservice Kfz")
                        "kranken", "leben", "sach", "kfz", "kraftfahrt", "unfall", "haftpflicht", "rechtsschutz",
                        "hausrat", "wohngebäude", "pflege", "komposit", "vorsorge"})
_AUFTRAG_RE = re.compile(r"(?i)(?<![\w.])(?:i\.\s?[av]\.|ppa\.|gez\.|pp\.)")
# OCR: großes I am Wortanfang als kleines l gelesen ("llir", "lrina") – kein deutsches Wort beginnt mit l + Konsonant
_OCR_KLEIN_L_RE = re.compile(r"l[bcdfghjklmnpqrstvwxzß]")
# OCR: Buchstaben, deren Groß- und Kleinform gleich aussehen – direkt hinter Anrede/Titel liest die OCR "schüßler"
_FORMGLEICH_KLEIN = frozenset("ckopsuvwxz")
# OCR: zwei Wörter ohne Leerzeichen zusammengelesen ("LukasKrause")
_ZUSAMMEN_RE = re.compile(r"([A-ZÄÖÜ][a-zäöüß]{2,})([A-ZÄÖÜ][a-zäöüß]{2,})")
GRUSS_ZEILEN = 4               # so viele Zeilen unter einer Grußformel gehören zum Unterschriftsblock (Namensregel)
# Geschäftsbezeichnungen, hinter denen oft der Familienname des Inhabers steht ("Werkstatt Weiß", "Bäckerei Hofmeister")
_GESCHAEFTE = frozenset({
    "werkstatt", "autowerkstatt", "kfz-werkstatt", "autohaus", "firma", "fa.", "bäckerei", "metzgerei", "fleischerei",
    "konditorei", "malerbetrieb", "malermeister", "schreinerei", "tischlerei", "zimmerei", "dachdeckerei", "glaserei",
    "gärtnerei", "lackiererei", "karosseriebau", "spedition", "bauunternehmen", "baufirma", "elektro", "sanitär",
    "heizungsbau", "hausverwaltung", "immobilien", "gaststätte", "restaurant", "café", "pension", "hotel",
    "reisebüro", "fahrschule", "pflegedienst", "apotheke", "kanzlei", "praxis", "zahnarztpraxis", "physiotherapie",
    "ingenieurbüro", "architekturbüro", "steuerbüro", "gutachterbüro", "sachverständigenbüro", "maklerbüro",
    "versicherungsbüro", "abschleppdienst", "schlüsseldienst", "autovermietung", "optik", "friseur", "salon"})
_GESCHAEFT_ENDUNGEN = ("kanzlei", "praxis", "büro", "werkstatt", "betrieb")
_PARTNER_DAHINTER_RE = re.compile(r"[ \t]*(?:&|und|\+)[ \t]*(?:Partner|Partnerin|Partnerinnen|Kollegen|Kolleginnen|"
                                  r"Söhne|Sohn|Töchter|Tochter)(?![\wäöüß])")
_UMLAUT_GRUND = {"ä": "a", "ö": "o", "ü": "u", "Ä": "A", "Ö": "O", "Ü": "U"}
# Formularwerte ohne Personenbezug, die stehen bleiben (Familienstand laut Handbuch, Geschlecht wie die Anrede) –
# eine geschlossene Liste: Staatsangehörigkeit, Konfession, Gesundheit, Namen und Orte gehören nie dazu
_MERKMALE = frozenset({"ledig", "verheiratet", "geschieden", "verwitwet", "getrennt", "getrennt lebend",
                       "dauernd getrennt lebend", "eingetragene lebenspartnerschaft", "lebenspartnerschaft",
                       "verpartnert", "aufgehobene lebenspartnerschaft", "alleinstehend", "männlich", "weiblich",
                       "divers", "keine angabe", "ohne angabe", "unbekannt"})


def _kuerzel(kern: str) -> bool:
    """Kürzel oder Zeichen einer Firmen-/Kanzleizeile ("&", "+", "Co.", "LL.M.", "e.K.")?"""
    k = re.sub(r"[.\s]", "", kern).lower()
    return bool(k) and (k in _KUERZEL or all(c in "&+" for c in k))


def _grundformen(wort: str) -> list:
    """Mögliche Grundformen eines gebeugten Hauptworts: Endung ab, Umlaut des Stamms zurück ("Rechtsanwälte" ->
    "Rechtsanwalt", "Fachärzte" -> "Facharzt", "Agenturen" -> "Agentur")."""
    aus = []
    for endung in ("innen", "en", "er", "e", "n", "s"):
        if not wort.lower().endswith(endung) or len(wort) - len(endung) < 3:
            continue
        stamm = wort[:-len(endung)]
        aus.append(stamm)
        i = max(stamm.rfind(c) for c in _UMLAUT_GRUND)
        if i >= 0:
            aus.append(stamm[:i] + _UMLAUT_GRUND[stamm[i]] + stamm[i + 1:])
    return aus


# ----------------------------------------------------------------------
# Prüfziffern (eigene Rechnungen – die Restrisiko-Prüfung teilt keinen Code mit der Erkennung)
# ----------------------------------------------------------------------
def iban_gueltig(text: str) -> bool:
    s = re.sub(r"[\s-]", "", text).upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{8,30}", s):
        return False
    zahl = "".join(str(int(c, 36)) for c in s[4:] + s[:4])
    return int(zahl) % 97 == 1


def steuer_id_gueltig(text: str) -> bool:
    z = re.sub(r"\D", "", text)
    if len(z) != 11 or z[0] == "0":
        return False
    produkt = 10
    for c in z[:10]:
        summe = (int(c) + produkt) % 10 or 10
        produkt = (2 * summe) % 11
    pruef = 11 - produkt
    return (0 if pruef == 10 else pruef) == int(z[10])


def sv_nummer_gueltig(text: str) -> bool:
    s = re.sub(r"\s", "", text).upper()
    if not re.fullmatch(r"\d{8}[A-Z]\d{3}", s):
        return False
    ziffern = s[:8] + f"{ord(s[8]) - 64:02d}" + s[9:11]
    gewichte = (2, 1, 2, 5, 7, 1, 2, 1, 2, 1, 2, 1)
    summe = sum(sum(divmod(int(c) * g, 10)) for c, g in zip(ziffern, gewichte))
    return summe % 10 == int(s[11])


def kvnr_gueltig(text: str) -> bool:
    s = re.sub(r"\s", "", text).upper()
    if not re.fullmatch(r"[A-Z]\d{9}", s):
        return False
    ziffern = f"{ord(s[0]) - 64:02d}" + s[1:9]
    summe = 0
    for i, c in enumerate(ziffern):
        p = int(c) * (1 if i % 2 == 0 else 2)
        summe += p // 10 + p % 10
    return summe % 10 == int(s[9])


def luhn_gueltig(text: str) -> bool:
    ziffern = [int(c) for c in re.sub(r"\D", "", text)]
    if len(ziffern) < 12:
        return False
    summe = 0
    for i, z in enumerate(reversed(ziffern)):
        if i % 2:
            z *= 2
            if z > 9:
                z -= 9
        summe += z
    return summe % 10 == 0


def icao_gueltig(text: str) -> bool:
    """Prüfziffer (Gewichte 7-3-1) über die Zeichen davor, letzte Stelle = Prüfziffer (Ausweis/Pass)."""
    s = re.sub(r"[\s<]", "", text).upper()
    if len(s) < 8 or not s[-1].isdigit():
        return False
    werte = []
    for c in s[:-1]:
        if c.isdigit():
            werte.append(int(c))
        elif "A" <= c <= "Z":
            werte.append(ord(c) - 55)
        else:
            return False
    return sum(w * (7, 3, 1)[i % 3] for i, w in enumerate(werte)) % 10 == int(s[-1])


# ----------------------------------------------------------------------
# Wissensbasis (Zugriff mit Zwischenspeicher; ohne Wissensbasis bleiben nur die Formregeln)
# ----------------------------------------------------------------------
def _wissen_laden():
    try:
        from . import wissen
        wissen.liste("vornamen")
        return wissen
    except Exception:
        return None


class _Wissen:
    """Einzelwort-Einordnung mit Zwischenspeicher je Lauf (ein Wort wird nur einmal nachgeschlagen)."""

    ARTEN = ("ist_vorname", "ist_nachname", "ist_vorname_mehrdeutig", "ist_mehrdeutig", "ist_allerweltswort",
             "ist_anrede_titel", "ist_allowlist", "ist_partikel")

    def __init__(self, modul):
        self.modul = modul
        self._cache: dict = {}
        self._indizes: dict = {}
        self._etikett_cache: dict = {}
        self._berufswoerter = None

    def _frage(self, name: str, wort: str) -> bool:
        f = getattr(self.modul, name, None) if self.modul is not None else None
        if f is None:
            return False
        try:
            return bool(f(wort))
        except Exception:
            return False

    def art(self, wort: str) -> tuple:
        """(vorname, nachname, vorname_mehrdeutig, nachname_mehrdeutig, allerweltswort, titel, allowlist,
        partikel) eines Worts."""
        a = self._cache.get(wort)
        if a is None:
            a = tuple(self._frage(n, wort) for n in self.ARTEN)
            self._cache[wort] = a
        return a

    def grossstadt(self, wort: str) -> bool:
        """Deutsche Großstadt (wissen.ist_grossstadt)? Ohne Wissensbasis: nein."""
        schluessel = ("grossstadt", wort)
        if schluessel not in self._cache:
            self._cache[schluessel] = self._frage("ist_grossstadt", wort)
        return self._cache[schluessel]

    def fachwort_medizin(self, wort: str) -> bool:
        """personenkontext.fachwort_medizin mit Zwischenspeicher je Lauf (Nachbesserung 11, Runde 3, L1: die
        Selbstkontrolle fragt es je Wort einer Seite)."""
        schluessel = ("fachwort_medizin", wort)
        if schluessel not in self._cache:
            self._cache[schluessel] = personenkontext.fachwort_medizin(wort, self.modul)
        return self._cache[schluessel]

    def frage(self, name: str, wort: str) -> bool:
        """Frage an die Wissensbasis (ist_nachname, ist_ort …) mit Zwischenspeicher; ohne Wissensbasis: nein."""
        schluessel = (name, wort)
        if schluessel not in self._cache:
            self._cache[schluessel] = self._frage(name, wort)
        return self._cache[schluessel]

    def wortgestalt(self, wort: str) -> bool:
        """Ein Wort statt eines Codes ohne Ziffer (wissen.ist_wortgestalt: "ERTEILT", "ALLIANZ", nicht "KXHPMTQ")?
        Ohne Wissensbasis: nein (die Prüfung bleibt vorsichtig)."""
        schluessel = ("wortgestalt", wort)
        if schluessel not in self._cache:
            self._cache[schluessel] = self._frage("ist_wortgestalt", wort)
        return self._cache[schluessel]

    def index(self, art: str):
        """Phrasenindex: Etiketten einer Art ("person", "adresse" …), "rollen", "allowlist", "berufe" oder
        "sachnamen" (oder None)."""
        if art not in self._indizes:
            index = None
            if self.modul is not None:
                try:
                    if art == "rollen":
                        index = self.modul.Phrasenindex(_ROLLEN, name="rollen")
                    elif art == "allowlist":
                        index = self.modul.index("versicherer_und_organisationen")
                    elif art in ("berufe", "sachnamen"):
                        index = self.modul.index(art)
                    else:
                        index = self.modul.index(f"etiketten_{art}")
                except Exception:
                    index = None
            self._indizes[art] = index
        return self._indizes[art]

    def berufswoerter(self) -> frozenset:
        """Wörter der Berufsliste, klein, ab vier Buchstaben – Berufe ("Leiter") und die Wörter mehrteiliger
        Berufsangaben ("Facharzt für Innere Medizin" -> facharzt, innere, medizin). Viele Berufe sind auch
        Familiennamen (Koch, Richter): Namen der Wissensbasis prüft der Aufrufer vorher."""
        if self._berufswoerter is None:
            menge = set()
            try:
                for eintrag in self.modul.liste("berufe") if self.modul is not None else ():
                    menge.update(w.lower() for w in re.findall(r"[^\W\d_]{4,}", eintrag) if w[:1].isupper())
            except Exception:
                pass
            self._berufswoerter = frozenset(menge)
        return self._berufswoerter

    def ist_etikett(self, wort: str) -> bool:
        """Ist das Wort selbst ein Etikett irgendeiner Art ("Makler", "Kennzeichen", "Anschrift")?"""
        e = self._etikett_cache.get(wort)
        if e is None:
            e = False
            arten = ("person", "adresse", "kontakt", "kennung", "datum_geburt", "vertragsdaten", "rollen")
            for art in () if ("[" in wort or "]" in wort) else arten:
                index = self.index(art)
                try:
                    if index is not None and (index.eintrag_fuer(wort) is not None
                                              or index.eintrag_fuer(wort.rstrip(".:")) is not None):
                        e = True
                        break
                except Exception:
                    continue
            self._etikett_cache[wort] = e
        return e


# ----------------------------------------------------------------------
# Kandidaten und Seitenprüfung
# ----------------------------------------------------------------------
class _Kandidat(NamedTuple):
    start: int
    ende: int
    grund: str
    art: str              # form | feld | kontakt | datum | name | anschrift | kennung | etikett | rest


def _heute() -> datetime.date:
    return datetime.date.today()


def _jahr_aus(jahr_text: str) -> int:
    jahr = int(jahr_text)
    if len(jahr_text) == 2:
        heute = _heute().year % 100
        jahr += 1900 if jahr > heute else 2000
    return jahr


def _titel(wort: str) -> str:
    """Versalien in Titelform ("QUARNSTEDT" -> "Quarnstedt") für Fragen an die Wissensbasis."""
    return wort.title() if wort.isupper() else wort


def _ziffern(text: str) -> int:
    return sum(c.isdigit() for c in text)


def _ocr_unsinn(wort: str) -> bool:
    """OCR-Salat wie "ONg" oder "ERarT": mehrere Großbuchstaben, dann klein (keine Schreibweise eines Namens)."""
    return (bool(re.match(r"[A-ZÄÖÜ]{2,}[a-zäöüß]", wort))
            or bool(re.search(r"[a-zäöüß][A-ZÄÖÜ][a-zäöüß]*[A-ZÄÖÜ]", wort)))


def _religion_geschwaerzt(profil) -> bool:
    """Schwärzt die Schutzstufe Religion/Konfession (muster.PROFILE: nur „Maximal“)? Unbekannte Stufe: ja."""
    try:
        from . import muster
        stufe = muster.PROFILE.get(profil)
    except Exception:  # pragma: no cover - muster fehlt
        return True
    return stufe is None or "religion" in stufe.get("aktive", ())


def _platzhalter_bruchstueck(wort: str, weit: bool = False, abschneiden=True) -> bool:
    """OCR-Bruchstück eines Platzhalters ("PERS", "ORTI]", "[PLZ")? Platzhalter stehen in Versalien: ein Wort mit
    Kleinbuchstaben ist nie ihr Bruchstück, ebenso wenig ein Wort in Versalien, das nur mit einem Platzhalterwort
    beginnt ("Ortmann", "Steuernagel", "Finke", "Ibanez", "Personnaz", "ORTMANN", "FINK" – Nachbesserung 10, Nachtrag:
    bisher wurde die Großschreibung erst nach upper() geprüft und jeder Wortanfang mit einem Platzhalterwort genügte;
    solche Namen übergingen die Namensregeln der Selbstkontrolle). weit=True: jedes Wort in Versalien, das mit einem
    Platzhalterwort beginnt (die bisherige Lesart – wo ein Bruchstück eine Prüfung auslöst statt sie zu überspringen,
    _block_ende, bleibt sie). abschneiden (bool oder Funktion ohne Argumente, erst bei Bedarf aufgerufen): bis zu zwei
    Endzeichen, zu denen die OCR die schließende Klammer las (_KLAMMER_OCR: „ORTI“, „PERSONAJ“), zählen nicht mit. Die
    Selbstkontrolle erlaubt das nur für ein Wort der Texterkennung, das an einen Platzhalter oder eine Schwärzung
    grenzt (_Seitenpruefung._bruchstueck_lage; Abnahme 10, A10-P06: sonst galten Familiennamen in Versalien wie
    „KREIL“, „PERL“, „MANDL“, „KINDL“ als Bruchstück von KREDITKARTE, PERSON, MANDATSREFERENZ, KINDERGELD und
    übergingen die Namensregeln). Ohne Abschneiden zählt nur der genaue Anfang eines ganzen Platzhaltertexts.
    Nachbesserung 11, Runde 1 (V-A10-05): die schließende Klammer folgt auf den GANZEN Platzhaltertext – was nach dem
    Abschneiden bleibt, muss ein ganzer Platzhaltertext sein („ORTI“ → ORT, „PERSONAJ“ → PERSONA), nicht bloß dessen
    Anfang (bisher galten „PERL“ → PER…, „MANDL“ → MAND…, „MANI“, „KENJI“ als Bruchstück; auf dad88a5 und 4925503
    gingen sie durch die Namensregeln)."""
    if "[" in wort or "]" in wort:
        return True
    w = wort.strip("()|!.,:;")
    if len(w) < 3 or not w.isupper():
        return False
    if weit:
        return w in _PLATZHALTER_WOERTER_ANFAENGE or (len(w) >= 4 and w.startswith(_PLATZHALTER_WOERTER))
    # der Anfang eines ganzen Platzhaltertexts ("PERS", "PERSONA", "STEUER-ID") – ein Wort, das nur mit einem
    # Platzhalterwort beginnt, nicht ("ORTMANN", "FINK")
    if w in _PLATZHALTER_KOMPAKT_ANFAENGE or _PLATZHALTER_NUMMER_RE.fullmatch(w):
        return True
    # mit abschneiden: ohne bis zu zwei Endzeichen, zu denen die OCR die Klammer las, ein GANZER Platzhaltertext
    # ("ORTI", "PERSONAJ"); die Lage (abschneiden als Funktion) wird erst geprüft, wenn das Abschneiden passt
    if not abschneiden or w[-1] not in _KLAMMER_OCR or len(w) <= 3:
        return False
    kern, ganz = w, False
    for _ in range(2):
        if not (kern[-1:] and kern[-1] in _KLAMMER_OCR and len(kern) > 3):
            break
        kern = kern[:-1]
        ganz = ganz or kern in _PLATZHALTER_KOMPAKT_MENGE or bool(_PLATZHALTER_NUMMER_RE.fullmatch(kern))
    return ganz and (not callable(abschneiden) or bool(abschneiden()))


def _personenzeile(zeile: str, ms: int, me: int) -> tuple:
    """(Anzahl, direkt): Besteht die Zeile außer dem Datum zeile[ms:me] nur aus Personen-Platzhaltern – als Tabellenzeile
    mit dem Datum als eigener Zelle ("[PERSON A] ⇥⇥ [PERSON B] ⇥⇥ 16.04.2016": Anzahl der Namenszellen, direkt False)
    oder als Namensliste mit dem Datum direkt hinter dem Namen ("[PERSON B] 22.02.2016": Anzahl der Platzhalter, direkt
    True)? Sonst (0, False)."""
    vor, nach = zeile[:ms], zeile[me:]
    if "\t" in zeile and vor.rstrip(" ")[-1:] in ("\t", "") and nach.lstrip(" ")[:1] in ("\t", ""):
        zellen = [z.strip() for z in re.split(r"\t+", vor + nach) if z.strip()]
        if zellen and all(_PERSON_PLATZHALTER_GANZ_RE.fullmatch(z) for z in zellen):
            return len(zellen), False
        return 0, False
    if nach.strip(" ,.;") or not vor.endswith((" ", ", ")) or "\t" in vor:
        return 0, False
    namen = _PERSON_PLATZHALTER_GANZ_RE.findall(vor)
    if namen and not _PERSON_PLATZHALTER_GANZ_RE.sub("", vor).strip(" ,"):
        return len(namen), True
    return 0, False


# OCR: ein „l“ bzw. „I“ am Wortende als Ausrufezeichen gelesen ("Vom Kalt! kam der Anruf", 300 dpi JPEG) – ein echtes
# Ausrufezeichen beendet den Satz, das Wort danach beginnt groß. Für die Regeln gilt es als „l“ (gleiche Länge, die Lage
# bleibt), nur auf Zeichen der Texterkennung (Abnahme 4 AB4-15)
_OCR_AUSRUFE_L_RE = re.compile(r"(?<=[A-Za-zÄÖÜäöüß]{2})!(?=[ \t]+[a-zäöüß])")


def _pruef_text(m) -> str:
    """Text einer Seite für die Regeln: m.text, auf Zeichen der Texterkennung mit _OCR_AUSRUFE_L_RE gelesen."""
    text = m.text
    if "!" not in text:
        return text
    teile = None
    abbildung, zeichen = getattr(m, "abbildung", None) or (), getattr(m, "zeichen", None) or ()
    for t in _OCR_AUSRUFE_L_RE.finditer(text):
        i = t.start()
        z = abbildung[i] if i < len(abbildung) else -1
        if z < 0 or z >= len(zeichen) or getattr(zeichen[z], "quelle", "text") == "text":
            continue
        if teile is None:
            teile = list(text)
        teile[i] = "l"
    return "".join(teile) if teile is not None else text


class _Seitenpruefung:
    """Alle Regeln für EINE Seite des Seitenmodells der Ausgabe."""

    def __init__(self, m, wissen: _Wissen, platzhalter=(), nie=(), abgewaehlt=(), profil: str = "hoch",
                 schwaerzungen=(), ausrichtung=None, aktive=None):
        self.m = m
        self.aktive = set(aktive) if aktive is not None else None
        self.schwaerzungen = [fitz.Rect(r) for r in schwaerzungen or ()]
        self.text = _pruef_text(m)
        self.w = wissen
        self.profil = profil
        self.kandidaten: list = []
        self._zeilen_text: dict = {}
        self._zeilen_x: dict = {}
        self._org: dict = {}
        self._boxen: dict = {}
        self._gesperrt_index = None
        self.gesperrt = self._sperren(platzhalter, nie, abgewaehlt)
        self.platzhalter = [(s, e) for s, e, art in self.gesperrt if art == "platzhalter"]
        self._ph_boxen = None
        self._ph_index = None                  # Platzhalter nach Anfang und Ende sortiert (bisect; Abnahme 3 AB3-08)
        self._ph_laengste = 0
        self._ph_box_index = None              # Rechtecke der Platzhalter nach x0 und x1 sortiert
        self._freie_schwaerzungen: list = []
        self.personen_schwaerzungen: list = []  # Schwärzungen mit verlesenem Personen-Platzhalter (Kontroll-OCR)
        self._ausrichtung = ausrichtung        # (Winkel, Schräglage) der OCR-Wörter, falls bekannt
        self._ocr_lage = None
        self._quelle_block = {b.id: b.quelle for b in getattr(m, "bloecke", None) or ()}
        self._org_zellen = None                # {Zeilen-ID: [(start, ende, Art)]} – Zellen in Organisationsbereichen
        self._fusszeilen = None                # Zeilen-IDs des Fußbereichs einer juristischen Person
        self._fusszellen: list = []            # dessen Zellen: (Lese-Rechteck, Zeile, start, ende, Text)

    # -- Gesperrte Bereiche: Platzhalter, NIE-Liste, abgewählte Stellen ----------------------------------
    def _sperren(self, platzhalter, nie, abgewaehlt) -> list:
        text = self.text
        gesperrt = [(m.start(), m.end(), "platzhalter") for m in _PLATZHALTER_RE.finditer(text)]
        for p in platzhalter or ():
            p = str(p or "").strip()
            i = text.find(p) if p else -1
            while i >= 0:
                gesperrt.append((i, i + len(p), "platzhalter"))
                i = text.find(p, i + len(p))
        for art, liste, modi in (("nie", nie, ("begriff", "name")), ("abgewaehlt", abgewaehlt, ("begriff", "kennung"))):
            for phrase in liste or ():
                phrase = str(phrase or "").strip()
                if not phrase:
                    continue
                for modus in modi:
                    try:
                        gesperrt += [(s, e, art) for s, e in sm.ganzwort_stellen(self.m, phrase, modus)]
                    except Exception:
                        pass
        return sorted(gesperrt)

    def ist_gesperrt(self, s: int, e: int) -> bool:
        """Überlappt ein gesperrter Bereich (Platzhalter, NIE-Liste, abgewählt) die Stelle [s, e)? Über die nach Anfang
        sortierten Bereiche und das laufende Maximum ihrer Enden (bisect; Abnahme 3 AB3-08)."""
        if self._gesperrt_index is None:
            maxende, m = [], -1
            for _, ge, _ in self.gesperrt:
                m = max(m, ge)
                maxende.append(m)
            self._gesperrt_index = ([gs for gs, _, _ in self.gesperrt], maxende)
        anfaenge, maxende = self._gesperrt_index
        k = bisect_left(anfaenge, e)
        return k > 0 and maxende[k - 1] > s

    def _platzhalter_index(self):
        """(Anfänge, laufendes Maximum der Enden, Enden sortiert, (Ende, Nummer) sortiert) der Platzhalter – für Abfragen
        mit bisect statt über alle Platzhalter (viele Kästen in einer Zeile wuchsen sonst quadratisch; Abnahme 3
        AB3-08). self.platzhalter ist nach Anfang sortiert."""
        if self._ph_index is None:
            anfaenge = [ps for ps, _ in self.platzhalter]
            maxende, m = [], -1
            for _, pe in self.platzhalter:
                m = max(m, pe)
                maxende.append(m)
            nach_ende = sorted((pe, i) for i, (_, pe) in enumerate(self.platzhalter))
            self._ph_index = (anfaenge, maxende, [pe for pe, _ in nach_ende], nach_ende)
            self._ph_laengste = max((pe - ps for ps, pe in self.platzhalter), default=0)
        return self._ph_index

    def ist_platzhalter_bei(self, s: int, e: int) -> bool:
        """Überlappt ein Platzhalter die Stelle [s, e)? Unter den Platzhaltern mit Anfang vor e reicht das größte Ende."""
        anfaenge, maxende, _, _ = self._platzhalter_index()
        k = bisect_left(anfaenge, e)
        return k > 0 and maxende[k - 1] > s

    # -- Geometrie ------------------------------------------------------------------------------------
    def box(self, s: int, e: int):
        """Umschließendes Rechteck einer Textstelle (über die Glyphen) oder None."""
        schluessel = (s, e)
        if schluessel not in self._boxen:
            r = None
            try:
                for teil in self.m.rechtecke(s, e):
                    r = fitz.Rect(teil[1]) if r is None else r | teil[1]
            except Exception:
                r = None
            self._boxen[schluessel] = r
        return self._boxen[schluessel]

    def platzhalter_boxen(self) -> list:
        """[(start, ende, (x0, y0, x1, y1) des Platzhalters bzw. des grauen Schwärzungsrechtecks um ihn)]."""
        if self._ph_boxen is None:
            self._ph_boxen = []
            rechtecke = [(r.x0, r.y0, r.x1, r.y1) for r in self.schwaerzungen]
            belegt = set()
            for s, e in self.platzhalter:
                b = self.box(s, e)
                if b is None:
                    continue
                mx, my = (b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2
                rand = (b.x0, b.y0, b.x1, b.y1)
                for k, (x0, y0, x1, y1) in enumerate(rechtecke):
                    if x0 <= mx <= x1 and y0 <= my <= y1:
                        rand = (min(rand[0], x0), min(rand[1], y0), max(rand[2], x1), max(rand[3], y1))
                        belegt.add(k)
                self._ph_boxen.append((s, e, rand))
            self._freie_schwaerzungen = [r for k, r in enumerate(rechtecke) if k not in belegt]
        return self._ph_boxen

    @staticmethod
    def _benachbart(b, r, faktor: float) -> bool:
        """Liegen die Box b (fitz.Rect) und das Rechteck r (Tupel) auf derselben Zeilenhöhe direkt nebeneinander?"""
        x0, y0, x1, y1 = r
        ueberlapp = min(b.y1, y1) - max(b.y0, y0)
        if ueberlapp < 0.5 * min(b.y1 - b.y0, y1 - y0):
            return False
        luecke = x0 - b.x1 if x0 >= b.x1 - 1 else b.x0 - x1
        return -1.0 <= luecke <= faktor * max(b.y1 - b.y0, 4.0)

    def neben_platzhalter(self, s: int, e: int, nur=None):
        """Platzhalter (start, ende) direkt links/rechts der Stelle – im Text (nur Leerzeichen/Bindestrich
        dazwischen) oder auf der Seite (gleiche Zeilenhöhe, kleine Lücke zum grauen Rechteck des Platzhalters:
        OCR-Wort neben Platzhalter, Formularwert in eigenem Block)."""
        text = self.text
        # nur die Platzhalter, die 0–2 Zeichen vor s enden oder 0–2 Zeichen hinter e beginnen (bisect), in der
        # Reihenfolge der Platzhalter – derselbe erste Treffer wie beim Durchlauf über alle (Abnahme 3 AB3-08)
        anfaenge, _, enden, nach_ende = self._platzhalter_index()
        kandidaten = {i for _, i in nach_ende[bisect_left(enden, s - 2):bisect_right(enden, s)]}
        kandidaten.update(range(bisect_left(anfaenge, e), bisect_right(anfaenge, e + 2)))
        for i in sorted(kandidaten):
            ps, pe = self.platzhalter[i]
            if nur is not None and not nur.match(text[ps:pe]):
                continue
            if 0 <= s - pe <= 2 and set(text[pe:s]) <= {" ", "-"}:
                return ps, pe
            if 0 <= ps - e <= 2 and set(text[e:ps]) <= {" ", "-", ","}:
                return ps, pe
        boxen = self.platzhalter_boxen()
        personen = nur is _PERSONEN_PLATZHALTER_RE
        if not boxen and not (personen and (self._freie_schwaerzungen or self.personen_schwaerzungen)):
            return None
        b = self.box(s, e)
        if b is None:
            return None
        for j in (self._boxen_waagerecht_nah(b, 0.8) if boxen else ()):
            ps, pe, rand = boxen[j]
            if (nur is None or nur.match(text[ps:pe])) and self._benachbart(b, rand, 0.8) \
                    and self._nichts_dazwischen(s, e, b, rand):
                return ps, pe
        return self._ocr_personen_platzhalter_neben(s, e, b) if personen else None

    def _ocr_personen_platzhalter_neben(self, s: int, e: int, b):
        """Auf einer OCR-Seite: ein graues Schwärzungsrechteck direkt neben der Stelle, in dem die Kontroll-OCR einen
        verlesenen Personen-Platzhalter liest ("IPERSON A]", "IRERSONAI": die eckigen Klammern als I, | oder l, die
        Schrift im Grau) – (start, ende) dieses Worts oder None (Abnahme 4 AB4-14, Scans)."""
        if self._quelle(s) == "text" or b is None:
            return None
        for r in self.personen_schwaerzungen:
            if self._benachbart(b, (r.x0, r.y0, r.x1, r.y1), 0.8):
                # das Rechteck links bzw. rechts der Stelle: ein Platzhalter ohne eigenen Text (s, s) bzw. (e, e)
                return (s, s) if (r.x0 + r.x1) / 2 < (b.x0 + b.x1) / 2 else (e, e)
        self.platzhalter_boxen()
        nah = [fitz.Rect(r) for r in self._freie_schwaerzungen if self._benachbart(b, r, 0.8)]
        z = self.zeile(s) if nah else None
        if z is None:
            return None
        for m in _OCR_PERSONEN_PLATZHALTER_RE.finditer(self.text, z.start, z.ende):
            wb = self.box(m.start(), m.end())
            if wb is not None and any(r.contains(fitz.Point((wb.x0 + wb.x1) / 2, (wb.y0 + wb.y1) / 2)) for r in nah):
                return m.start(), m.end()
        return None

    def platzhalter_rechts(self, s: int, e: int, ph) -> bool:
        """Steht der benachbarte Platzhalter ph (start, ende; neben_platzhalter) rechts der Stelle? Im Text nach seiner
        Lage im Text, sonst nach seinem Rechteck auf der Seite: der Platzhalter einer Textebene steht am Ende des
        Seitentexts, auch wenn sein Rechteck links vor dem Wort liegt ("[PERSON A] Bauer-Hinterseer hat angerufen.";
        Abnahme 4 AB4-14)."""
        ps, pe = ph
        text = self.text
        if 0 <= ps - e <= 2 and set(text[e:ps]) <= {" ", "-", ","}:
            return True
        if 0 <= s - pe <= 2 and set(text[pe:s]) <= {" ", "-"}:
            return False
        b = self.box(s, e)
        rand = next((r for a, z, r in self.platzhalter_boxen() if (a, z) == (ps, pe)), None)
        if b is None or rand is None:
            return ps >= e
        return (rand[0] + rand[2]) / 2 >= (b.x0 + b.x1) / 2

    def _boxen_waagerecht_nah(self, b, faktor: float) -> list:
        """Nummern der Platzhalter-Rechtecke (platzhalter_boxen), die waagerecht nah genug an der Box b liegen, um
        _benachbart zu erfüllen (linker Rand bis faktor × Höhe rechts von b oder rechter Rand bis faktor × Höhe links
        von b), aufsteigend – über die nach x0 und x1 sortierten Rechtecke (bisect; Abnahme 3 AB3-08)."""
        boxen = self.platzhalter_boxen()
        if self._ph_box_index is None:
            nach_x0 = sorted((rand[0], j) for j, (_, _, rand) in enumerate(boxen))
            nach_x1 = sorted((rand[2], j) for j, (_, _, rand) in enumerate(boxen))
            self._ph_box_index = ([x for x, _ in nach_x0], nach_x0, [x for x, _ in nach_x1], nach_x1)
        x0s, nach_x0, x1s, nach_x1 = self._ph_box_index
        weite = faktor * max(b.y1 - b.y0, 4.0) + 1e-6
        nah = {j for _, j in nach_x0[bisect_left(x0s, b.x1 - 1.0 - 1e-6):bisect_right(x0s, b.x1 + weite)]}
        nah.update(j for _, j in nach_x1[bisect_left(x1s, b.x0 - weite):bisect_right(x1s, b.x0 + 1.0 + 1e-6)])
        return sorted(nah)

    def _nichts_dazwischen(self, s: int, e: int, b, rand) -> bool:
        """Steht in der eigenen Zeile kein anderes Wort zwischen der Stelle und dem Rechteck rand?"""
        z = self.zeile(s)
        if z is None:
            return True
        x0, _, x1, _ = rand
        links = x1 <= b.x0 + 1                       # das Rechteck liegt links der Stelle
        for m in re.finditer(r"\S+", self.text[z.start:z.ende]):
            ms, me = z.start + m.start(), z.start + m.end()
            if ms <= s < me or (ms < e and me > s):
                continue
            if m.group(0) in (",", ";"):
                continue                             # "[PERSON B], Gaimersheim": ein Komma trennt nicht
            wb = self.box(ms, me)
            if wb is None:
                continue
            # ein Wort, das zu einem guten Teil in der Lücke zwischen Rechteck und Stelle liegt
            if links and min(wb.x1, b.x0) - max(wb.x0, x1) >= 2.0:
                return False
            if not links and min(wb.x1, x0) - max(wb.x0, b.x1) >= 2.0:
                return False
        return True

    def an_schwaerzung(self, s: int, e: int) -> bool:
        """Berührt die Stelle (Textebene) ein graues Schwärzungsrechteck ohne Wortabstand – ein mitten im Wort
        abgeschnittener Wert ("D-LL50" geschwärzt, "-WXV09-07" stehen geblieben)?"""
        if not self.schwaerzungen:
            return False
        b = self.box(s, e)
        if b is None:
            return False
        for r in self.schwaerzungen:
            ueberlapp = min(b.y1, r.y1) - max(b.y0, r.y0)
            if ueberlapp < 0.6 * min(b.height, r.height):
                continue
            ueber = -0.6 * b.width                 # Reste ragen oft ein Stück unter das graue Rechteck
            if ueber <= b.x0 - r.x1 <= 1.0 or ueber <= r.x0 - b.x1 <= 1.0:
                return True
        return False

    def _bruchstueck_lage(self, s: int, e: int) -> bool:
        """Darf das Wort [s, e) als OCR-Bruchstück eines Platzhalters mit verlesener Klammer gelten („PERSONAJ“,
        „ORTI“; _platzhalter_bruchstueck mit abschneiden)? Nur ein Wort der Texterkennung, das an einen Platzhalter
        oder eine Schwärzung grenzt (Abnahme 10, A10-P06) – ein Wort der Textebene oder eines ohne Schwärzung daneben
        ist kein verlesener Platzhalter („Die Familie KREIL wohnt …“)."""
        if self._quelle(s) == "text":
            return False
        if self.ist_platzhalter_bei(max(0, s - 2), e + 2):
            return True
        b = self.box(s, e)
        if b is None or not self.schwaerzungen:
            return False
        rand = max(2.0, 0.5 * b.height)
        for r in self.schwaerzungen:
            if min(b.y1, r.y1) - max(b.y0, r.y0) < 0.3 * min(b.height, r.height):
                continue                                # andere Zeile
            if b.x0 - rand <= r.x1 and r.x0 <= b.x1 + rand:
                return True                             # berührt oder überlappt die Schwärzung
        return False

    def neben_schwaerzung(self, s: int, e: int) -> bool:
        """Grenzt die Stelle auf derselben Zeilenhöhe direkt an ein Schwärzungsrechteck ohne Platzhalter?"""
        if not self.schwaerzungen:
            return False
        self.platzhalter_boxen()
        if not self._freie_schwaerzungen:
            return False
        b = self.box(s, e)
        return b is not None and any(self._benachbart(b, r, 0.8) for r in self._freie_schwaerzungen)

    # -- Zeilen und Spalten -------------------------------------------------------------------------
    def _quelle(self, pos: int) -> str:
        """Herkunft des Zeichens an pos: "text" (Textebene) oder "ocr"/"bild"."""
        abb = self.m.abbildung
        if 0 <= pos < len(abb) and abb[pos] >= 0:
            return self.m.zeichen[abb[pos]].quelle
        return "text"

    def zeile(self, pos: int):
        return self.m.zeile_von(pos)

    def _ueber_zeilen(self, s: int, e: int) -> bool:
        """Reicht die Stelle über einen Zeilenumbruch (ein am Zeilenende getrenntes Wort, im Seitenmodell verbunden)?"""
        a, b = self.zeile(s), self.zeile(max(s, e - 1))
        return a is not None and b is not None and a.id != b.id

    def zeilen_text(self, z) -> str:
        t = self._zeilen_text.get(z.id)
        if t is None:
            t = self.text[z.start:z.ende]
            self._zeilen_text[z.id] = t
        return t

    def zeichen_x(self, z) -> list:
        """[(Textindex, x-Mitte)] der sichtbaren Zeichen einer Zeile."""
        aus = self._zeilen_x.get(z.id)
        if aus is None:
            aus = []
            abb, zeichen = self.m.abbildung, self.m.zeichen
            for i in range(z.start, min(z.ende, len(abb))):
                g = abb[i]
                if g >= 0 and not self.text[i].isspace():
                    r = zeichen[g].rect
                    aus.append((i, (r.x0 + r.x1) / 2))
            self._zeilen_x[z.id] = aus
        return aus

    def zelle_ueber(self, z, x0: float, x1: float) -> tuple:
        """(Text, start, ende) der Zeile z im x-Bereich [x0, x1] (eine Tabellenzelle)."""
        teile = [i for i, xm in self.zeichen_x(z) if x0 - 2 <= xm <= x1 + 2]
        if not teile:
            return "", 0, 0
        s, e = min(teile), max(teile) + 1
        text = self.text
        trenner = "\t" if "\t" in text[z.start:z.ende] else " "
        while s > z.start and text[s - 1] != trenner and not (trenner == "\t" and text[s - 2:s] == "  "):
            s -= 1
        while e < z.ende and text[e] != trenner and not (trenner == "\t" and text[e:e + 2] == "  "):
            e += 1
        return text[s:e], s, e

    def zeilen_oberhalb(self, z, anzahl: int):
        """Zeilen über z (nächste zuerst), nach der Lage auf der Seite. Die Zeilen der Seite sind einmal nach ihrer
        Unterkante geordnet (Gegenprüfung Runde 4c: neu sortiert je Aufruf wuchs die Spaltenprüfung quadratisch)."""
        if z is None or z.rect is None:
            return []
        ordnung = self._org.get("nach_unterkante")
        if ordnung is None:
            reihe = sorted((y for y in self.m.zeilen if y.rect is not None), key=lambda y: -y.rect.y1)
            ordnung = ([-y.rect.y1 for y in reihe], reihe)
            self._org["nach_unterkante"] = ordnung
        schluessel, reihe = ordnung
        aus = []
        for y in reihe[bisect_left(schluessel, -(z.rect.y0 + 1)):]:
            if y.id != z.id:
                aus.append(y)
                if len(aus) >= anzahl:
                    break
        return aus

    def zeilen_links(self, s: int, e: int) -> list:
        """Zeilen links der Stelle auf derselben Zeilenhöhe (Formular: Etikett links, Wert rechts – im Modell der
        Ausgabe stehen eingebrannte Formularwerte oft in eigenen Blöcken), nächste zuerst."""
        b = self.box(s, e)
        if b is None:
            return []
        aus = []
        for y in self.m.zeilen:
            r = y.rect
            if r is None or r.x1 > b.x0 + 1:
                continue
            ueberlapp = min(r.y1, b.y1) - max(r.y0, b.y0)
            if ueberlapp >= 0.5 * min(r.height, b.height):
                aus.append((b.x0 - r.x1, y))
        return [y for _, y in sorted(aus, key=lambda t: t[0])]

    def org_kontext(self, pos: int) -> bool:
        """Steht die Stelle in einem Organisationsbereich (_org_bereiche: Fußbereich einer juristischen Person,
        Briefkopf oder Anschrift einer Organisation, Zelle mit Organisationsmerkmal) – auch im Fußbereich nicht hinter
        einem Anschrift-/Personen-/Kontakt-Etikett ("Anschrift: 27568 Bremerhaven" ist ein Formularwert, "Mobil:
        0171 …" über den Pflichtangaben ein Kundenwert)?"""
        z = self.zeile(pos)
        if z is None:
            return False
        self._org_bereiche()
        if z.id in self._fusszeilen:
            return not self._etikett_im_segment(z, pos)
        if not any(s <= pos < e for s, e, _ in self._org_zellen.get(z.id, ())):
            return False
        return not self._etikett_vor(z, pos)

    def im_fussbereich(self, pos: int) -> bool:
        """Steht die Stelle im Fußbereich einer juristischen Person (Pflichtangaben, Bankverbindung)?"""
        z = self.zeile(pos)
        if z is None:
            return False
        self._org_bereiche()
        return z.id in self._fusszeilen

    def org_konto(self, pos: int) -> bool:
        """Ist die IBAN an pos die Bankverbindung der Organisation: im Fußbereich einer juristischen Person hinter
        einer Bankangabe ("Bankverbindung", Name einer Bank) in derselben Zelle oder der Zelle direkt darüber – nicht
        hinter einem Personen-, Anschrift- oder Kontakt-Etikett und ohne Besitz- oder Kundenwort davor ("Ihre IBAN",
        "von Ihrem Konto", "Kontoinhaber")?"""
        z = self.zeile(pos)
        if z is None or not self.im_fussbereich(pos) or self._etikett_im_segment(z, pos):
            return False
        return self._bank_vor(pos)

    def _fusszelle(self, pos: int):
        """Zelle des Fußbereichs (Lese-Rechteck, Zeile, start, ende, Text), in der pos steht – oder None."""
        for c in self._fusszellen:
            if c[2] <= pos < c[3]:
                return c
        return None

    def _bank_vor(self, pos: int) -> bool:
        """Steht vor pos (im Fußbereich) eine Bankangabe der Organisation: "Bankverbindung" oder der Name einer Bank in
        derselben Zelle oder in der Zelle direkt darüber (dieselbe Spalte: "Bankverbindung: Kreissparkasse Talheim" /
        "IBAN DE89 …") – ohne Besitz- oder Kundenwort und nicht in einem Satz?"""
        zelle = self._fusszelle(pos)
        if zelle is None:
            return False
        vor = self.text[zelle[2]:pos]
        if _KUNDE_KONTO_RE.search(vor) or _fuss_fliesstext(vor):
            return False
        if _BANKNAME_RE.search(vor):
            return True
        r = zelle[0]
        h = max(r.height, 4.0)
        darueber = [c for c in self._fusszellen if c[0].y1 <= r.y0 + 0.5 * h and r.y0 - c[0].y1 <= 1.5 * h
                    and (min(c[0].x1, r.x1) - max(c[0].x0, r.x0) >= 0.3 * min(c[0].width, r.width)
                         or abs(c[0].x0 - r.x0) <= 2 * h)]
        if not darueber:
            return False
        naechste = max(darueber, key=lambda c: c[0].y1)
        return bool(_BANKNAME_RE.search(naechste[4])) and not _KUNDE_KONTO_RE.search(naechste[4])

    def org_wert(self, pos: int, ende: int) -> bool:
        """Ist die Ziffern-/Zeichenfolge an pos eine Angabe der Organisation selbst – Telefon-, Register-, Steuer-
        und Kontonummern im Fußbereich einer juristischen Person oder in den Zeilen unter dem Namen einer Organisation
        (Briefkopf), nicht in einer Zelle, die eine Organisation nur nennt (Bestandsliste: "Allianz 12345678" ist eine
        Vertragsnummer) – ohne Etikett oder hinter einem Etikett der Organisation (USt-IdNr., Register, BLZ, BIC,
        Steuernummer, Gläubiger-ID; Kontonummer nur in ihrer Bankverbindung). "Kunden-Nr. 4711", "Kundenkonto 98765",
        "Ihr Az. 2024" in einer laufenden Fußzeile bleiben verdächtig, ebenso Werte hinter Personen-, Anschrift- und
        Kontakt-Etiketten."""
        z = self.zeile(pos)
        if z is None:
            return False
        self._org_bereiche()
        im_fuss = z.id in self._fusszeilen
        if not im_fuss and not any(s <= pos < e and art == "block" for s, e, art in self._org_zellen.get(z.id, ())):
            return False
        if self._etikett_im_segment(z, pos) if im_fuss else self._etikett_vor(z, pos):
            return False
        vor = self.text[max(z.start, pos - 40):pos]
        if _UST_ETIKETT_RE.search(vor):
            return True                          # USt-IdNr. der Organisation (auch hinter verlesenem "USt-IdNr.")
        etikett = self.etikett_davor(pos, ende, ("kennung", "person", "datum_geburt"), fenster=30)
        if etikett is None:
            return True
        t = etikett[1].strip()
        if _ORG_ETIKETT_RE.fullmatch(t):
            return True
        # Kontoetikett ("IBAN", "Konto-Nr."): Angabe der Organisation nur in ihrer Bankverbindung im Fußbereich
        return im_fuss and bool(_KONTO_ETIKETT_RE.fullmatch(t)) and self._bank_vor(pos)

    def _etikett_vor(self, z, pos: int) -> bool:
        """Steht vor pos in derselben Zeile ein Anschrift-/Personen-/Kontakt-Etikett mit Doppelpunkt?"""
        vor = self.text[z.start:pos]
        for treffer in re.finditer(r"([^\W\d_][\w./\- ]{1,40}?)\s?:", vor):
            if self._etikett_in(treffer.group(1).split("\t")[-1], ("adresse", "person", "kontakt")):
                return True
        return False

    def _etikett_im_segment(self, z, pos: int) -> bool:
        """Fußbereich: steht vor pos im selben Abschnitt der Zeile (bis zum letzten "·", "|" oder Spaltentrenner) ein
        Anschrift-, Personen- oder Kontakt-Etikett mit Doppelpunkt ("Wohnanschrift: …", "Mobil: …", "Kontoinhaber:
        …")? Die Organe ("Vorstand:", "Vorsitz Aufsichtsrat:") zählen nicht – dahinter stehen Namen, und die prüfen
        die Namensregeln."""
        vor = re.split(r"\t|\s?[·|•]\s?", self.text[z.start:pos])[-1]
        for treffer in re.finditer(r"([^\W\d_][\w./\- ]{1,40}?)\s?:", vor):
            etikett = treffer.group(1).strip()
            if _ORGAN_RE.search(etikett):
                continue
            if self._etikett_in(etikett, ("adresse", "person", "kontakt")) \
                    or self._etikett_in(etikett.split()[0], ("adresse", "person", "kontakt")):
                return True
        return False

    def _org_zeile(self, z) -> bool:
        schluessel = ("zeile", z.id)
        if schluessel not in self._org:
            self._org[schluessel] = self._org_text(self.zeilen_text(z))
        return self._org[schluessel]

    def _org_text(self, text: str) -> bool:
        """Trägt der Text ein Organisationsmerkmal: Rechtsform, Organisationswort ("Versicherung", "Bank" …),
        Eintrag der Allowlist oder eine Pflichtangabe (Registergericht, HRB, USt-IdNr., Vorstand …)?"""
        t = _URL_RE.sub(" ", _EMAIL_RE.sub(" ", text))
        if _RECHTSFORM_RE.search(t) or _ORG_WORT_RE.search(t) or _PFLICHTANGABE_RE.search(t):
            return True
        return self._allowlist_in(t)

    def _allowlist_in(self, t: str) -> bool:
        """Eintrag der Allowlist in t – nicht als Ort hinter einer Postleitzahl ("8002 Zürich" ist eine Anschrift,
        keine Zurich Versicherung)."""
        index = self.w.index("allowlist")
        try:
            return index is not None and any(len(v.text) >= 4 and v.text[:1].isupper()
                                             and not _PLZ_DAVOR_RE.search(t, 0, v.start) for v in index.finde(t))
        except Exception:
            return False

    def _org_name(self, text: str) -> bool:
        """Ist die Zelle NUR der Name einer Organisation (Kopf eines Briefkopfs, einer Anschrift, einer Spalte der
        Fußzeile): ohne Ziffern, bis zu sechs großgeschriebene Wörter (dazu Verbindungswörter und Teile der
        Rechtsform) mit Rechtsform oder – bis zu vier Wörter – mit Organisationswort ("Kreissparkasse Talheim")? Kein
        Satz, der eine Versicherung nur erwähnt ("Die Donau Leben AG hat Ihren Antrag geprüft"), keine Zeile, die
        schon die Anschrift trägt (Rücksendeangabe: darunter folgt die Anschrift des Empfängers). Die Allowlist
        zählt hier nicht: sie führt auch Produkte und Fachwörter wie "Regelaltersrente"."""
        t = _URL_RE.sub(" ", _EMAIL_RE.sub(" ", text)).strip()
        if not t or any(c.isdigit() for c in t) or _PERSONEN_PLATZHALTER_RE.search(t) \
                or _ANSCHRIFT_PLATZHALTER_RE.search(t) or _NATUERLICH_RE.search(t):
            return False                    # auch keine Praxis, Kanzlei, kein Inhaber: dahinter steht ein Mensch
        woerter = re.findall(r"[^\W\d_][\w\-'.]*", t)
        if not woerter or not all((w[:1].isupper() and w.lower() not in _STOPPWOERTER) or _RECHTSFORM_RE.fullmatch(w)
                                  or w.lower().rstrip(".") in _ORG_VERBINDER for w in woerter):
            return False
        if _RECHTSFORM_RE.search(t):
            return len(woerter) <= 6
        if len(woerter) <= 2 and t.isupper() and len(t) >= 3 and self._ganz_allowlist(t):
            return True                     # Name des Versicherers in Versalien ("HUK-COBURG", "ARAG"; Befund 66)
        return bool(_ORG_WORT_RE.search(t)) and len(woerter) <= 4

    def _ganz_allowlist(self, t: str) -> bool:
        """Ist der ganze Text ein Eintrag der Allowlist (Versicherer, Banken, Behörden)?"""
        try:
            return bool(self.w.modul is not None and self.w.modul.ist_allowlist(t))
        except Exception:
            return False

    # -- Organisationsbereiche: Fußzeile und Briefkopf eines Unternehmens --------------------------------
    def _herkunft(self, z) -> str:
        """Herkunft einer Zeile: "text" (Textebene) oder "ocr" (OCR der Seite oder eines Bildbereichs)."""
        return "text" if self._quelle_block.get(z.block, "text") == "text" else "ocr"

    def ocr_lage(self) -> tuple:
        """(Winkel, Schräglage) der OCR-Wörter der Seite – übergeben oder wie im Seitenmodell geschätzt."""
        if self._ocr_lage is None:
            if self._ausrichtung is not None:
                self._ocr_lage = (int(self._ausrichtung[0] or 0) % 360, float(self._ausrichtung[1] or 0.0))
            else:
                stellen = _wortstellen(self.m)
                self._ocr_lage = (_ocr.ausrichtung_der_woerter([(b.x0, b.y0, b.x1, b.y1, self.text[s:e])
                                                                 for s, e, b in stellen]) if stellen else (0, 0.0))
        return self._ocr_lage

    def lese_rect(self, r, herkunft: str):
        """Rechteck in Lesekoordinaten seiner Herkunft (Textebene: Seite; OCR: gerade gerückt nach Ausrichtung)."""
        if herkunft == "text":
            return fitz.Rect(r)
        winkel, schraeg = self.ocr_lage()
        return _lesekasten(fitz.Rect(r), winkel, schraeg)

    def _org_bereiche(self) -> None:
        """Organisationsbereiche der Seite, einmal je Seite und je Herkunft (Textebene, OCR) in deren
        Lesekoordinaten (auch auf gedrehten Scans liegt die Fußzeile so unten); gearbeitet wird mit Zellen (Spalten
        einer Zeile), nicht ganzen Zeilen – eine OCR-Zeile reicht oft über mehrere Spalten:
          * Fußbereich (_fussbereich): die Zeilen am unteren Seitenrand (unterhalb FUSS_ANTEIL der Seitenhöhe, dicht
            untereinander, Schrift nicht größer als darunter, auf der Textebene kleiner als der Brieftext; das Wachsen
            nach oben endet an Fließtext, Kundenangaben und Etiketten eines Mandats), wenn eine davon eine strenge
            Pflichtangabe trägt (Amts-/Registergericht, HRA/HRB, USt-IdNr., Vorstand, Aufsichtsrat, Geschäftsführer –
            eine Bankverbindung oder Rechtsform allein steht auch in privaten Fußzeilen und Unterschriftsblöcken) UND
            der Bereich einer juristischen Person gehört (Rechtsform oder Organisationswort, keine Merkmale einer
            natürlichen Person wie Inhaber, Praxis, Kanzlei, Dr. med., kein Personen-Platzhalter außerhalb der
            Organ-Angaben "Vorstand: …") – Anschriften, Telefon-, Register- und Steuernummern sowie IBAN und BIC hinter
            ihrer Bankangabe dort sind Angaben des Unternehmens;
          * Organisationsblock (Art "block"): unter einer Zelle mit dem Namen einer Organisation (_org_name) bis zu
            ORG_BLOCK_ZEILEN Zellen direkt darunter in derselben Spalte, Schrift nicht größer (Briefkopf, Anschrift
            der Versicherung im Anschriftfeld, Spalte einer Fußzeile) – bis zu einem Personen-/Anschrift-Platzhalter,
            einer Anrede oder einem Personen-, Kennungs- oder Geburtsdatum-Etikett –, dazu reine Anschrift-Zellen
            rechts neben dem Namen (_anschrift_daneben);
          * Zelle mit eigenem Organisationsmerkmal (Art "eigen", _org_name oder _org_merkmal: "Alpenland
            Krankenversicherung a.G. · Prinzregentenplatz 21 · 81675 München") – dort gelten nur Anschrift, Telefon,
            BIC und Internetadresse als Angaben der Organisation (org_kontext), keine weiteren Nummern (org_wert):
            "Allianz 12345678" in einer Bestandsliste ist eine Vertragsnummer.
        Namen bleiben überall verdächtig (die Namensregeln fragen den Bereich nicht)."""
        if self._org_zellen is not None:
            return
        self._org_zellen, self._fusszeilen = {}, set()
        je_herkunft: dict = {}
        for z in self.m.zeilen:
            if z.rect is None:
                continue
            inhalt = self.zeilen_text(z)
            if not inhalt.strip():
                continue
            herkunft = self._herkunft(z)
            for a, b in _zellen(inhalt):
                s, e = z.start + a, z.start + b
                box = self.box(s, e)
                if box is None or box.is_empty:
                    continue
                je_herkunft.setdefault(herkunft, []).append((self.lese_rect(box, herkunft), z, s, e, inhalt[a:b]))
        for herkunft, zellen in je_herkunft.items():
            self._fussbereich(herkunft, zellen)
            nach_y = sorted(zellen, key=lambda c: c[0].y0)
            for zelle in zellen:
                name = self._org_name(zelle[4])
                if name or self._org_merkmal(zelle[4]):
                    self._org_zellen.setdefault(zelle[1].id, []).append((zelle[2], zelle[3], "eigen"))
                if name:
                    for c in self._org_block(zelle, nach_y)[1:] + self._anschrift_daneben(zelle, zellen):
                        self._org_zellen.setdefault(c[1].id, []).append((c[2], c[3], "block"))

    @staticmethod
    def _anschrift_daneben(name, zellen: list) -> list:
        """Zellen rechts neben einem Organisationsnamen in derselben Zeile, die nur eine Anschrift sind (Straße,
        Hausnummer, PLZ + Ort): die Rücksendeangabe "Taunus Krankenversicherung AG · Kaiser-Friedrich-Promenade 4 ·
        61352 Bad Homburg", von der OCR in Zellen zerlegt. Nur die unmittelbar folgenden Zellen und nur ohne weitere
        Ziffernfolgen – in einer Tabelle folgt auf den Versicherer eine Vertragsnummer, keine Anschrift."""
        aus = []
        folgende = sorted((c for c in zellen if c[1].id == name[1].id and c[2] >= name[3]), key=lambda c: c[2])
        for c in folgende[:2]:
            t = c[4]
            if _PERSONEN_PLATZHALTER_RE.search(t) or _ANSCHRIFT_PLATZHALTER_RE.search(t):
                break
            plz = _PLZ_ORT_RE.search(t)
            strasse = _STRASSE_RE.search(t) or _STRASSE_PRAEP_RE.search(t)
            if not (plz or strasse):
                break
            if any(len(g) > 4 and not (plz and g == plz.group(1)) for g in re.findall(r"\d+", t)):
                break
            aus.append(c)
        return aus

    def _org_merkmal(self, text: str) -> bool:
        """Organisationsmerkmal irgendwo in der Zelle: Rechtsform, Merkmal einer juristischen Person (HRB, Vorstand,
        Aufsichtsrat) oder Eintrag der Allowlist ("Alpenland Krankenversicherung a.G. · Prinzregentenplatz 21 · 81675
        München", "DEVK") – ein Satz, der nur eine Versicherung erwähnt ("Kündigung meiner Hausratversicherung"), ist
        keins, eine Zelle mit Merkmal einer natürlichen Person (Inhaber, Praxis, Kanzlei, Titel, e.K., GbR) oder einem
        Personen-Platzhalter auch nicht. Pflichtangaben allein (USt-IdNr., Steuernummer) belegen keine Organisation:
        "Lindenweg 7 · 34567 Kassel · USt-IdNr. …" steht auch in der Fußzeile eines Malerbetriebs."""
        t = _URL_RE.sub(" ", _EMAIL_RE.sub(" ", text))
        if _ist_fliesstext(t):
            return False                    # ein Satz: "Die Donau Leben AG hat Ihre Anschrift Hauptstr. 5 gespeichert"
        if _NATUERLICH_RE.search(t) or _PERSONEN_PLATZHALTER_RE.search(t):
            return False
        return bool(_RECHTSFORM_RE.search(t) or _JURISTISCH_RE.search(t)) or self._allowlist_in(t)

    def _fussbereich(self, herkunft: str, zellen: list) -> None:
        """Fußbereich einer JURISTISCHEN Person (siehe _org_bereiche): von der untersten Zeile nach oben, solange die
        Zeilen dicht stehen und die Schrift nicht größer wird – auf der Textebene auch kleiner als der Brieftext. Er
        endet vor einer Zeile, die keine Angabe der Organisation sein kann (_fusszeile_moeglich: Fließtext, Ort-Datum,
        Personen-/Anschrift-/privates Kontakt-Etikett, Besitz- oder Kundenwort), und vor einem Personen-Platzhalter
        außerhalb der Organe ("Malerbetrieb [PERSON A]" – "Vorstand: [PERSON A]" nicht). Ein Fußbereich ist er nur mit
        Pflichtangabe (_PFLICHTANGABE_RE), mit Merkmal einer juristischen Person (_JURISTISCH_RE: Rechtsform einer
        Kapitalgesellschaft, HRB, Vorstand, Aufsichtsrat) und ohne Merkmal einer natürlichen Person (_natuerlich:
        Inhaber, e.K., Praxis, Kanzlei, Titel, Name der Wissensbasis außerhalb der Organe): die Fußzeile eines
        Handwerkers, einer Werkstatt, einer Arztpraxis oder einer Privatperson nennt Anschrift, Telefon und
        Bankverbindung eines Menschen."""
        seite = self.lese_rect(self.m.rect, herkunft)
        grenze = seite.y0 + FUSS_ANTEIL * seite.height
        faktor = FUSS_SCHRIFT if herkunft == "text" else SCHRIFT_OCR
        zeilen: dict = {}
        for zelle in zellen:
            r, z = zelle[0], zelle[1]
            alt = zeilen.get(z.id)
            zeilen[z.id] = (alt[0] | r, z, alt[2] + [zelle]) if alt else (fitz.Rect(r), z, [zelle])
        brieftext = None
        if herkunft == "text":                     # übliche Zeilenhöhe des Brieftexts (OCR-Kästen schwanken zu sehr)
            hoehen = sorted(t[0].height for t in zeilen.values()
                            if t[0].y1 < grenze and sum(c.isalpha() for c in self.zeilen_text(t[1])) >= 15)
            brieftext = hoehen[len(hoehen) // 2] if len(hoehen) >= 3 else None
        unten = sorted((t for t in zeilen.values() if t[0].y0 >= grenze), key=lambda t: -t[0].y1)
        fuss, oben, groesste = [], None, 0.0
        for r, z, eigene in unten:
            h = max(r.height, 1.0)
            if fuss and (r.y1 < oben - max(FUSS_LUECKE * min(h, groesste), 3.0)
                         or h > faktor * max(groesste, FUSS_SCHRIFT_MIN) + 1.0):
                break                      # Abstand zum Text darüber oder größere Schrift: der Fußbereich ist zu Ende
            if (brieftext is not None and h > FUSS_BRIEFTEXT * brieftext) or not self._fusszeile_moeglich(eigene):
                break                      # Schrift des Brieftexts, Satz, Etikett einer Person, Angabe zum Kunden
            fuss.append((r, z, eigene))
            oben = r.y0 if oben is None else min(oben, r.y0)
            groesste = max(groesste, h)
        if not fuss:
            return
        organe = self._organ_stellen(fuss)
        texte = [c[4] for _, _, eigene in fuss for c in eigene]
        for k, (r, z, eigene) in enumerate(fuss):
            if any(not self._im_organ(p, organe) for p in self._personen_platzhalter(r, z, herkunft)):
                fuss = fuss[:k]            # eine Person (Inhaberin, Ärztin, Kunde): darüber kein Fußbereich mehr
                break
        # Pflichtangabe und juristische Person im ganzen Bereich (auch über dem Platzhalter: der Name der Gesellschaft
        # über ihrem Vorstand), Merkmale einer natürlichen Person in dem, was ausgenommen wird
        if not fuss or not any(_PFLICHTANGABE_RE.search(t) for t in texte):
            return                         # nur mit Pflichtangabe: eine Rechtsform steht auch im Unterschriftsblock
        if not any(_JURISTISCH_RE.search(t) for t in texte) or self._natuerlich(fuss, organe):
            return
        self._fusszeilen.update(z.id for _, z, _ in fuss)
        self._fusszellen += [c for _, _, eigene in fuss for c in eigene]

    def _fusszeile_moeglich(self, zellen) -> bool:
        """Kann eine Zeile am Seitenende (ihre Zellen) Pflichtangabe oder Kontaktangabe einer Organisation sein? Nicht:
        Fließtext ("Das Verfahren vor dem Amtsgericht …"), Ort-Datum-Zeile ("Melsungen, 30.10.2026"), ein Besitz- oder
        Kundenwort ("Ihr Fahrzeug …", "Ihre IBAN", "Meine Bankverbindung", "Kontoinhaber") und ein Personen-,
        Anschrift- oder privates Kontakt-Etikett mit Doppelpunkt ("Wohnanschrift:", "Mobil:", "Name der Bank:") –
        Organe ("Vorstand:") und Kontaktwege einer Organisation ("Telefon:", "E-Mail:") beenden den Bereich nicht."""
        for zelle in zellen:
            t = _URL_RE.sub(" ", _EMAIL_RE.sub(" ", zelle[4]))
            if _fuss_fliesstext(t) or _KUNDE_FUSS_RE.search(t) or _ORT_DATUM_RE.search(zelle[4]):
                return False
            for treffer in re.finditer(r"([^\W\d_][\w./\- ]{1,40}?)\s?:", t):
                etikett = re.split(r"\s?[·|•]\s?", treffer.group(1))[-1].strip()
                if not etikett or _ORGAN_RE.search(etikett) \
                        or etikett.lower().rstrip(".") in _ORG_KONTAKT_ETIKETTEN:
                    continue
                arten = ("adresse", "person", "kontakt")
                if self._etikett_in(etikett, arten) or self._etikett_in(etikett.split()[0], arten):
                    return False
        return True

    def _organ_stellen(self, fuss) -> list:
        """Lese-Rechtecke der Organ-Etiketten im Fußbereich ("Vorstand", "Vorsitz Aufsichtsrat", "Geschäftsführer") –
        auf OCR-Zeilen auch so, wie die OCR sie liest ("Vorszand:", "Yarstandl:", "Aufsichterat", abgeschnitten
        "Vor")."""
        aus = []
        for _, z, eigene in fuss:
            herkunft = self._herkunft(z)
            for _, _, s, e, t in eigene:
                spannen = [(m.start(), m.end()) for m in _ORGAN_RE.finditer(t)]
                if herkunft != "text":
                    if re.fullmatch(r"(?i)\s*[vy][o0a]rs?t?\s*:?\s*", t):
                        spannen.append((0, len(t)))     # "Vorstand:" abgeschnitten gelesen
                    for m in re.finditer(r"[^\W\d_]{5,}:?", t):
                        w = m.group(0).lower().rstrip(":")
                        schwelle = 0.7 if m.group(0).endswith(":") else 0.8
                        if any(difflib.SequenceMatcher(None, w, o).ratio() >= schwelle for o in _ORGAN_WOERTER):
                            spannen.append((m.start(), m.end()))
                for a, b in spannen:
                    r = self.box(s + a, s + b)
                    if r is None or r.is_empty:
                        continue
                    r = self.lese_rect(r, herkunft)
                    # "(Vorsitzende)" steht hinter dem ersten Namen: die Spalte der Namensliste beginnt links davon
                    links = ORGAN_NAME_BREITE if (a > 0 and t[a - 1] == "(") or t[b:b + 1] == ")" else 0.0
                    aus.append((r, r.x0 - links))
        return aus

    @staticmethod
    def _im_organ(p, organe) -> bool:
        """Steht die Stelle p (Lese-Rechteck) hinter einem Organ-Etikett: in derselben Zeile rechts davon (höchstens
        ORGAN_ABSTAND) oder in den Zeilen darunter (höchstens ORGAN_ZEILEN Zeilenhöhen) ab der Spalte des Etiketts – die
        Namensliste des Vorstands läuft über mehrere Zeilen ("Vorstand: [PERSON A] (Vorsitzende), Prof. Dr." /
        "med. [PERSON B], Dipl.-Ing. [PERSON C]"), der Name des Aufsichtsratsvorsitzes steht unter "Vorsitz
        Aufsichtsrat:"? Links vom Etikett beginnt eine andere Spalte (Name und Anschrift der Organisation)."""
        h = max(p.height, 4.0)
        for o, spalte in organe:
            if min(o.y1, p.y1) - max(o.y0, p.y0) >= 0.5 * min(o.height, p.height):
                if p.x0 >= spalte - 2 and p.x0 - o.x1 <= ORGAN_ABSTAND:
                    return True
            elif o.y1 <= p.y0 + 0.5 * h and p.y0 - o.y1 <= ORGAN_ZEILEN * h and p.x0 >= spalte - 2 * h:
                return True
            elif p.y1 <= o.y0 + 0.5 * h and o.y0 - p.y1 <= 1.5 * h and min(o.x1, p.x1) - max(spalte, p.x0) > -h:
                return True                 # der Name über seinem umbrochenen Zusatz "(Vorsitzender),"
        return False

    def _personen_platzhalter(self, r, z, herkunft: str) -> list:
        """Lese-Rechtecke der Personen-Platzhalter einer Zeile des Fußbereichs: auf der Textebene im Text der Zeile,
        auf Scans (Platzhalter auf der Textebene, Zeile aus der OCR) auf derselben Höhe der Seite. Nicht gezählt wird
        ein Platzhalter an der Stelle eines Orts oder Straßennamens – hinter einer PLZ, hinter "Sitz:" oder
        "Amtsgericht", vor einer Hausnummer ("Ehm-Welk-Str. 2 · 03222 [PERSON A]", "[PERSON B] 33 · 01098 Dresden"):
        dort hat die Erkennung einen Ortsnamen für einen Personennamen gehalten, eine Person nennt die Zeile nicht."""
        aus = []
        for s, e, _ in self.platzhalter_boxen():
            if not _PERSONEN_PLATZHALTER_RE.match(self.text[s:e]):
                continue
            if herkunft == "text" and not z.start <= s < z.ende:
                continue
            # die Glyphen des Platzhaltertexts (das graue Rechteck kann mehrzeilig sein, rechtecke() bringt auf Scans
            # die verknüpften OCR-Wörter mit)
            glyphen = [fitz.Rect(self.m.zeichen[g].rect) for g in self.m.glyphen(s, e)]
            if not glyphen:
                continue
            b = glyphen[0]
            for g in glyphen[1:]:
                b |= g
            p = self.lese_rect(b, herkunft)
            if herkunft != "text" and (min(p.y1, r.y1) - max(p.y0, r.y0) < 0.5 * min(p.height, r.height)
                                       or max(r.x0 - p.x1, p.x0 - r.x1) > 3 * max(p.height, 4.0)):
                continue                          # nicht auf der Höhe dieser OCR-Zeile oder weit daneben (Spalte)
            vor, nach = (self.text[z.start:s], self.text[e:z.ende]) if herkunft == "text" \
                else self._text_neben(z, p, herkunft)
            if re.search(r"(?i)(?:(?<![\d])\d{5}|\bsitz|\bamtsgericht|\bregistergericht|\bgericht)[\s:,]*$", vor) \
                    or re.match(r"\s*\d{1,4}\s?[a-zA-Z]?\s*(?:[·|•,:;*\-–]|\d{5}\b|$)", nach):
                continue
            aus.append(p)
        return aus

    def _text_neben(self, z, p, herkunft: str) -> tuple:
        """(Text links, Text rechts) des Rechtecks p (Lesekoordinaten) in der OCR-Zeile z."""
        links, rechts = z.start, z.ende
        abb, zeichen = self.m.abbildung, self.m.zeichen
        for i in range(z.start, min(z.ende, len(abb))):
            g = abb[i]
            if g < 0 or self.text[i].isspace():
                continue
            k = self.lese_rect(zeichen[g].rect, herkunft)
            if k.x1 <= p.x0 + 1:
                links = i + 1
            elif k.x0 >= p.x1 - 1 and rechts == z.ende:
                rechts = i
        return self.text[z.start:links], self.text[max(rechts, links):z.ende]

    def _natuerlich(self, fuss, organe) -> bool:
        """Trägt der Fußbereich ein Merkmal einer natürlichen Person außerhalb der Organe: Inhaber, e.K., Praxis,
        Kanzlei, Titel, freie Berufe, GbR/OHG/PartG (_NATUERLICH_RE) oder einen eindeutigen Vor- oder Nachnamen der
        Wissensbasis – nicht im Namen einer Gesellschaft (Abschnitt mit Rechtsform oder Organisationswort), nicht in
        Bankangaben, nicht als Teil eines Straßennamens?"""
        for _, z, eigene in fuss:
            herkunft = self._herkunft(z)
            for _, _, s, _, t in eigene:
                stellen = [(m.start(), m.end()) for m in _NATUERLICH_RE.finditer(t)]
                pos = 0
                for abschnitt in _SEGMENT_RE.split(t):
                    a = t.find(abschnitt, pos)
                    pos = a + len(abschnitt)
                    if not abschnitt.strip() or _RECHTSFORM_RE.search(abschnitt) or _ORG_WORT_RE.search(abschnitt) \
                            or _BANK_RE.search(abschnitt):
                        continue
                    for w in _NAMENSWORT_RE.finditer(abschnitt):
                        wort = w.group(0)
                        if len(wort) < 3 or not wort[:1].isupper() or wort.lower() in _STOPPWOERTER \
                                or re.search(r"(?i)" + _STRASSEN_ENDUNG + r"$", wort) \
                                or re.match(r"[ \-]?(?i:" + _STRASSEN_ENDUNG + r")", abschnitt[w.end():w.end() + 9]):
                            continue
                        vn, nn, vnm, nnm, aw, tit, allow, part = self.w.art(wort)
                        if ((vn and not vnm) or (nn and not nnm)) and not (aw or tit or allow or part):
                            stellen.append((a + w.start(), a + w.end()))
                for ms, me in stellen:
                    b = self.box(s + ms, s + me)
                    if b is None or b.is_empty or not self._im_organ(self.lese_rect(b, herkunft), organe):
                        return True
        return False

    def _org_block(self, start, nach_y: list) -> list:
        """Zellen direkt unter einem Organisationsnamen in derselben Spalte (siehe _org_bereiche) – nicht aus einer
        Tabellenzeile heraus (der Name ist eine von mehreren Zellen seiner Zeile: Spalte "Versicherer" einer
        Bestandsliste, darunter die nächste Zeile mit einer Vertragsnummer)."""
        gruppe, akt = [start], start
        zellen_der_zeile = [c for c in nach_y if c[1].id == start[1].id
                            and sum(ch.isalnum() for ch in c[4]) >= 3]       # OCR-Krümel ("Bu", "a") zählen nicht
        if len(zellen_der_zeile) >= 3:
            return gruppe
        for _ in range(ORG_BLOCK_ZEILEN):
            r = akt[0]
            h = max(r.height, 1.0)
            naechste = None
            for c in nach_y:
                cr = c[0]
                if cr.y0 < r.y1 - 0.5 * h or c in gruppe:
                    continue
                if cr.y0 > r.y1 + ORG_BLOCK_LUECKE * max(h, cr.height):
                    break
                ueberlapp = min(cr.x1, r.x1) - max(cr.x0, r.x0)
                if ueberlapp >= 0.3 * min(cr.width, r.width) or abs(cr.x0 - r.x0) <= 1.5 * h:
                    naechste = c
                    break
            if naechste is None:
                break
            faktor = ORG_BLOCK_SCHRIFT if self._herkunft(naechste[1]) == "text" else SCHRIFT_OCR
            if naechste[0].height > faktor * h + 1.0 or self._block_ende(naechste[4]):
                break
            gruppe.append(naechste)
            akt = naechste
        return gruppe

    def _block_ende(self, text: str) -> bool:
        """Endet ein Organisationsblock vor dieser Zelle: Personen-/Anschrift-Platzhalter (auch als OCR-Bruchstück),
        Anrede ("Herrn", "Frau"), Personen-, Kennungs- oder Geburtsdatum-Etikett ("Ansprechpartner",
        "Kundennummer"), Fließtext oder etwas, das ein Personenname sein kann (zwei, drei großgeschriebene Wörter, von
        denen eines kein gewöhnliches Wort ist: "Kristóf Vargha" – die Anschrift darunter gehört dann einer Person)?"""
        ohne_adressen = _URL_RE.sub(" ", _EMAIL_RE.sub(" ", text))
        if _PERSONEN_PLATZHALTER_RE.search(text) or _ANSCHRIFT_PLATZHALTER_RE.search(text) \
                or _ist_fliesstext(ohne_adressen) or self._org_merkmal(text):
            return True                     # eine weitere Organisation (Tabellenzeile) beginnt ihren eigenen Block
        for g in re.finditer(r"\d+", text):
            if len(g.group(0)) < 5:
                continue
            if len(g.group(0)) == 5 and re.match(r"[ \t]{1,2}[A-ZÄÖÜ]", text[g.end():g.end() + 3]):
                continue                    # PLZ + Ort
            if re.search(r"(?:\+\d{1,3}|\(?0\d{1,5}\)?)[\s/()-]{0,3}(?:\d+[\s/-]{1,2}){0,3}$", text[:g.start()]) \
                    or g.group(0).startswith("0"):
                continue                    # Teil einer Telefonnummer ("089 216012345", "+49 89 21600")
            return True                     # lange Nummer, die weder PLZ noch Telefon ist (Vertragsnummer)
        namenswoerter = re.findall(r"[^\W\d_][\w\-'.]*", text)
        if (2 <= len(namenswoerter) <= 3 and not any(c.isdigit() for c in text) and not self._org_text(text)
                and all(w[:1].isupper() for w in namenswoerter)
                and any(not self._wort_harmlos(w.rstrip(".")) for w in namenswoerter)):
            return True
        woerter = text.split()
        if not woerter:
            return True
        if any(w.strip(".,:").lower() in _ANREDEN for w in woerter) or any(
                _platzhalter_bruchstueck(w, weit=True) for w in woerter
                if "[" in w or "]" in w or w.strip("()|!.,:;").isupper()):
            return True
        for art in ("person", "kennung", "datum_geburt"):
            index = self.w.index(art)
            try:
                if index is not None and index.finde(text):
                    return True
            except Exception:
                continue
        return False

    # -- Etiketten ----------------------------------------------------------------------------------
    def _etikett_in(self, text: str, arten):
        """(Art, Etikett), wenn der Text (ohne ":") genau ein Etikett der Arten ist."""
        t = text.strip().rstrip(":").strip()
        if not t or "[" in t or "]" in t:
            return None
        for art in arten:
            index = self.w.index(art)
            try:
                if index is not None and index.eintrag_fuer(t) is not None:
                    return art, t
            except Exception:
                continue
        return None

    def etikett_davor(self, s: int, e: int, arten, fenster: int = 45):
        """(Art, Etikett) des nächsten Etiketts links der Stelle: in derselben Textzeile, in der Zeile darüber
        (Infoblock "Geburtsdatum" / "12.03.1961") oder links auf derselben Zeilenhöhe (Formular) – sonst None."""
        z = self.zeile(s)
        if z is None:
            return None
        bester = None
        anfang = max(z.start, s - fenster)
        stueck = self.text[anfang:s]
        anfaenge, _, _, _ = self._platzhalter_index()
        laengste = self._ph_laengste
        for i in range(bisect_left(anfaenge, anfang - laengste), bisect_left(anfaenge, s)):
            ps, pe = self.platzhalter[i]                # "[GEB-DATUM]" ist kein Etikett
            if ps < s and pe > anfang:
                a, b = max(ps, anfang) - anfang, min(pe, s) - anfang
                stueck = stueck[:a] + " " * (b - a) + stueck[b:]
        for art in arten:
            index = self.w.index(art)
            if index is None:
                continue
            try:
                treffer = index.finde(stueck)
            except Exception:
                continue
            for v in treffer:
                zwischen = stueck[v.ende:]
                if _DATUM_RES[0][0].search(zwischen) or re.search(r"\d{3,}", zwischen):
                    continue                 # ein anderer Wert steht dazwischen
                abstand = len(stueck) - v.ende
                if bester is None or abstand < bester[0]:
                    bester = (abstand, art, v.text)
        if bester is not None:
            return bester[1], bester[2]
        if not self.text[z.start:s].strip():
            for y in self.zeilen_oberhalb(z, 1):
                if z.rect is not None and y.rect is not None and z.rect.y0 - y.rect.y1 > 2.5 * max(z.rect.height, 4):
                    break
                treffer = self._etikett_in(self.zeilen_text(y), arten)
                if treffer:
                    return treffer
            for y in self.zeilen_links(s, e)[:1]:
                treffer = self._etikett_in(re.split(r"\t+", self.zeilen_text(y).strip())[-1], arten)
                if treffer:
                    return treffer
        return None

    def _kopfzeile(self, z) -> bool:
        """Kopfzeile einer Tabelle: mindestens zwei Etiketten (beliebiger Art) in getrennten Zellen."""
        schluessel = ("kopf", z.id)
        if schluessel not in self._org:
            zeile = self.zeilen_text(z)
            zellen = [t.strip() for t in re.split(r"\t+|\s{3,}| \| ", zeile) if t.strip()]
            if len(zellen) < 2 and self._quelle(z.start) != "text":
                woerter = zeile.split()          # OCR-Zeilen kennen keine Spaltentrenner
                zellen = woerter if 3 <= len(woerter) <= 10 else zellen
            zellen = [t for t in zellen if "[" not in t and "]" not in t]
            etiketten = [self.w.ist_etikett(t) or self.w.ist_etikett(t.rstrip(".:")) for t in zellen]
            treffer = sum(etiketten)
            kopf = treffer >= 2 and treffer >= 0.4 * len(zellen)
            if not kopf and treffer == 1 and len(zellen) >= 3:
                # genau ein Personen-Etikett und kurze Kopfwörter daneben ("Anrufer ⇥⇥ Anliegen ⇥⇥ Rückruf bis") –
                # dieselbe Regel wie die Erkennung (personenkontext.kopf_mit_personen_etikett)
                arten = [("person" if self._personen_etikett(t) else "andere") if et else None
                         for t, et in zip(zellen, etiketten)]
                kopf = personenkontext.kopf_mit_personen_etikett(zellen, arten)
            self._org[schluessel] = kopf
        return self._org[schluessel]

    def _personen_etikett(self, zelle: str) -> bool:
        """Ist die ganze Zelle ein Personen-Etikett der Wissensbasis ("Anrufer", "Kunde:")?"""
        index = self.w.index("person")
        if index is None:
            return False
        try:
            return index.eintrag_fuer(zelle) is not None or index.eintrag_fuer(zelle.rstrip(".:")) is not None
        except Exception:
            return False

    def _datenzeile(self, z) -> bool:
        """Datenzeile einer Tabelle: mehrere Zellen, Ziffern oder Platzhalter darin, keine Kopfzeile – ihre Zellen
        sind Werte ihrer Spalten, auch die ohne Ziffern (erste Zeile einer umbrochenen Zelle, Befund 84)."""
        schluessel = ("daten", z.id)
        if schluessel not in self._org:
            zeile = self.zeilen_text(z)
            zellen = [t for t in re.split(r"\t+", zeile) if t.strip()]
            self._org[schluessel] = (len(zellen) >= 2 and not self._kopfzeile(z)
                                     and (any(c.isdigit() for c in zeile) or bool(_PLATZHALTER_RE.search(zeile))))
        return self._org[schluessel]

    def _schriftgroesse(self, z) -> float:
        """Median der Schriftgröße einer Zeile ohne Platzhalter (0.0, wenn dort nur Platzhalter stehen)."""
        zeile = self.zeilen_text(z)
        gesperrt = [(m.start(), m.end()) for m in _PLATZHALTER_RE.finditer(zeile)]
        abb, zeichen = self.m.abbildung, self.m.zeichen
        groessen = []
        for i in range(z.start, min(z.ende, len(abb))):
            if self.text[i].isspace() or any(a <= i - z.start < b for a, b in gesperrt):
                continue
            g = abb[i]
            if g >= 0 and zeichen[g].groesse:
                groessen.append(zeichen[g].groesse)
        groessen.sort()
        return groessen[len(groessen) // 2] if groessen else 0.0

    def _etikettzeile(self, z) -> bool:
        """Etikettzeile eines Kastenformulars ("Ausgeübter Beruf ⇥⇥ Arbeitgeber" über den Werten): mehrere Zellen, keine
        Ziffern und keine Platzhalter, ein Etikett der Wissensbasis in einer Zelle – und darunter die Werte: kleiner
        gesetzt als die nächste Zeile darunter oder darunter nur Platzhalter (die geschwärzten Werte). Ihre Wörter sind
        Feldbezeichner, keine Werte der Tabellenspalte darüber (Befund 90; die Erkennung beendet dort die Tabelle,
        struktur_tabelle)."""
        schluessel = ("etikettzeile", z.id)
        if schluessel in self._org:
            return self._org[schluessel]
        self._org[schluessel] = False
        zeile = self.zeilen_text(z)
        zellen = [t.strip().rstrip(":") for t in re.split(r"\t+", zeile) if t.strip()]
        if (len(zellen) < 2 or z.rect is None or any(c.isdigit() for c in zeile) or _PLATZHALTER_RE.search(zeile)
                or not any(self.w.ist_etikett(t) for t in zellen)):
            return False
        unten = self.zeile_darunter(z, z.rect.x0, z.rect.x1)
        if unten is None:
            return False
        eigen, darunter = self._schriftgroesse(z), self._schriftgroesse(unten)
        werte = re.sub(r"[\s,.;:]+", "", _PLATZHALTER_RE.sub("", self.zeilen_text(unten)))
        self._org[schluessel] = (not werte and _PLATZHALTER_RE.search(self.zeilen_text(unten)) is not None) \
            or (eigen > 0 and darunter > 0 and eigen <= 0.85 * darunter)
        return self._org[schluessel]

    def zeile_darunter(self, z, x0: float, x1: float):
        """Nächste Zeile unter z nach der Lage auf der Seite (höchstens eine Zeilenhöhe Abstand), die im x-Bereich
        [x0, x1] Zeichen hat (dieselbe Tabellenspalte), oder None."""
        if z is None or z.rect is None:
            return None
        hoehe = max(z.rect.height, 4.0)
        beste = None
        for y in self.m.zeilen:
            r = y.rect
            if r is None or y.id == z.id or r.y0 < z.rect.y1 - 0.3 * hoehe or r.y0 - z.rect.y1 > hoehe \
                    or r.x1 < x0 or r.x0 > x1:
                continue
            if (beste is None or r.y0 < beste.rect.y0) and any(x0 - 2 <= xm <= x1 + 2 for _, xm in self.zeichen_x(y)):
                beste = y
        return beste

    def spaltenkopf(self, s: int, e: int, arten, streng: bool = True):
        """Tabellenspalte: (Art, Etikett) des Spaltenkopfs über der Stelle – die Zellen darüber werden nach
        oben durchgegangen, solange sie Werte (Ziffern, Platzhalter) tragen; die erste Zelle mit einem Etikett
        entscheidet."""
        z = self.zeile(s)
        if z is None or not self.zeilen_oberhalb(z, 1):
            return None                        # keine Zeile darüber: kein Kopf (vor der Lage der Stelle geprüft; L1)
        b = self.box(s, e)
        if b is None:
            return None
        eigene = self.zeilen_text(z)
        if re.match(r"\s*[^\t:]{1,40}:\s*\t", eigene) and not self._kopfzeile(z):
            return None                        # Schlüssel-Wert-Zeile ("Tarif:  ZahnPlus 80"), keine Tabelle
        if self._etikettzeile(z):
            return None                        # selbst eine Etikettzeile (Kastenformular), kein Wert der Spalte
        # eigene Zelle (zwischen Tabulatoren): ein kurzer Wert darf über Datenzeilen hinweg zu seinem Kopf, Fließtext
        # unter der Tabelle nicht ("Die Erstattung … überweisen wir auf Ihr Konto" unter "Leistungserbringer")
        rel_s, rel_e = max(0, s - z.start), max(0, e - z.start)
        ende_zelle = eigene.find("\t", rel_e)
        eigene_zelle = eigene[eigene.rfind("\t", 0, rel_s) + 1:ende_zelle if ende_zelle >= 0 else len(eigene)]
        # höchstens fünf Wörter – gezählt bis zum sechsten, nicht über die ganze Zeile (lange Zeilen; Abnahme 3 AB3-08)
        kurzer_wert = sum(1 for _ in zip(range(6), _WORT_RE.finditer(eigene_zelle))) <= 5
        leer = 0
        oben = z.rect.y0
        hoehe = max(z.rect.height, 8.0)
        for y in self.zeilen_oberhalb(z, SPALTE_ZEILEN):
            if oben - y.rect.y1 > 2.5 * hoehe:
                return None                    # Absatz-/Abschnittsgrenze: die Tabelle ist zu Ende
            zelle, zs, ze = self.zelle_ueber(y, b.x0, b.x1)
            zelle = zelle.strip()
            if not zelle:
                leer += 1
                if leer > 2:
                    return None
                continue
            leer = 0
            oben = min(oben, y.rect.y0)
            if self.ist_platzhalter_bei(zs, ze) or _NUR_PLATZHALTER_RE.fullmatch(zelle):
                continue                       # geschwärzter Wert derselben Spalte ("[GEB-DATUM]" ist kein Kopf;
                #                                Nachprüfung B/NP-17)
            kurz = (not streng and len(zelle.split()) <= 4 and not zelle.endswith(":")
                    and not any(c.isdigit() for c in zelle))
            if not kurz and (zelle.endswith(":") or not self._kopfzeile(y)):
                if any(c.isdigit() for c in zelle) or self.ist_platzhalter_bei(zs, ze):
                    continue
                if kurzer_wert and not zelle.endswith(":") and self._datenzeile(y):
                    continue                   # Wert einer Datenzeile derselben Spalte ("Eheleute" ⏎ "Gstettner")
                return None
            for art in arten:
                index = self.w.index(art)
                if index is None:
                    continue
                try:
                    treffer = index.finde(zelle)
                except Exception:
                    continue
                if treffer:
                    return art, treffer[0].text
            if any(c.isdigit() for c in zelle) or self.ist_platzhalter_bei(zs, ze):
                continue                       # Werte-Zeile derselben Spalte
            return None
        return None

    # -- Regeln ---------------------------------------------------------------------------------------
    def neu(self, s: int, e: int, grund: str, art: str):
        if e > s:
            self.kandidaten.append(_Kandidat(s, e, grund, art))

    def pruefen(self) -> list:
        if not self.text.strip():
            return []
        for z in self.m.zeilen:
            zeile = self.zeilen_text(z)
            if not zeile.strip():
                continue
            maske = self._maske(zeile, z)
            self._kennungen(z, zeile, maske)
            self._formen(z, zeile, maske)
            self._daten(z, zeile)
            self._kontakt(z, zeile)
            self._anschriften(z, zeile)
            if "\t" in zeile:
                self._umbrochene_strasse(z, zeile)
        # Straßenname mit Präposition allein in der Zeile, die Hausnummer in der Folgezeile vor PLZ und Ort bzw. deren
        # Platzhalter ("Am Gries ⏎ 7, [PLZ ORT]"; Nachbesserung 11) – dieselbe Regel wie die Erkennung
        for s, e in kennungsformen.strasse_folgezeile(self.text):
            if not (self.ist_gesperrt(s, e) or self.ist_platzhalter_bei(s, e) or self.org_kontext(s)):
                self.neu(s, e, "Anschrift (Straße + Hausnummer)", "anschrift")
        self._namen()
        self._geburtsname_etiketten()
        self._zb1_felder()
        self._gemeinschaften()
        self._reste_neben_platzhaltern()
        self._ort_datum()
        self._seitenformen()
        self._beruf_hinter_als()
        self._beruf_ohne_schwaerzung()
        self._personenwort_namen()
        self._allerwelt_namenslagen()
        self._artikel_person()
        self._teil_datum()
        self._gesperrte_folge()
        self._namensbuchstaben()
        return self.kandidaten

    def _gesperrte_folge(self):
        """Mindestens vier einzelne Großbuchstaben mit je einem Leerzeichen dazwischen ("K R A U S"), mit Selbstlaut und
        nicht die Buchstabenfolge des Alphabets ("A B C D"), die die Ausgabe noch zeigt: ein Name oder eine Kennung in
        Sperrschrift bzw. Kästchen, deren Feldname die Erkennung nicht zuordnen konnte (Nachbesserung 8, Abnahme 6
        AB6U-15: Feldname und Wert auf der Textebene ineinandergeschoben, "Name des VersicherungsnehmersK R A U S")."""
        for m in _GESPERRT_RE.finditer(self.text):
            buchstaben = m.group(0).replace(" ", "")
            if not any(c in _SELBSTLAUTE_GROSS for c in buchstaben) \
                    or all(ord(b) - ord(a) == 1 for a, b in zip(buchstaben, buchstaben[1:])) \
                    or len(set(buchstaben)) == 1:
                continue
            wort = buchstaben[:1] + buchstaben[1:].lower()
            if (self.w.frage("ist_allerweltswort", wort) or self.w.ist_etikett(wort)) \
                    and not self.w.frage("ist_nachname", wort):
                continue                                # "M U S T E R", "K O P I E": Stempel und Überschriften
            # hinter einem eigenen Feldnamen ohne Personenbezug in derselben Zeile ("Fahrzeughalter ⇥ Marke ⇥ O P E L",
            # "Tarif ⇥ K O M F O R T"): der Wert eines Kammfelds, das die Erkennung bewusst stehen lässt (AB6U-06)
            # (nur die 40 Zeichen davor: linear je Folge)
            vorn = max(self.text.rfind("\n", max(0, m.start() - 40), m.start()) + 1, m.start() - 40, 0)
            davor = self.text[vorn:m.start()].rstrip(" \t:")
            feldname = re.split(r"\t+| {2,}", davor)[-1].strip() if davor.strip() else ""
            if feldname and (kammfelder_sach_feldname(feldname)
                             or feldname.split()[0].casefold() in _KAMM_OHNE_PERSONENBEZUG):
                continue
            if not (self.ist_gesperrt(m.start(), m.end()) or self.ist_platzhalter_bei(m.start(), m.end())):
                self.neu(m.start(), m.end(), "Wert in Sperrschrift (Name oder Kennung?)", "name")

    def _namensbuchstaben(self):
        """Einzelne Großbuchstaben am Zeilenende hinter einem Feldnamen, der die Buchstaben eines Namens verlangt
        ("Kürzel des Fahrers ⇥⇥ K ⇥⇥ M", "Handzeichen des Sachbearbeiters ⇥⇥ R ⇥⇥ T", "Initialen ⇥⇥ A ⇥⇥ B"): Teile
        eines Namens, die die Erkennung stehen lässt – gemeldet, nie geschwärzt (Nachbesserung 10, Abnahme 7 A7-18).
        Nicht hinter zusammengesetzten Sach-Kürzeln ("Länderkürzel ⇥⇥ D", "Kfz-Kürzel ⇥⇥ M")."""
        text = self.text
        if not any(k in text for k in ("rzel", "nitial", "andzeichen", "araphe", "onogramm")):
            return
        for m in _NAMENSBUCHSTABEN_FELD_RE.finditer(text):
            for b in _GROSSBUCHSTABE_RE.finditer(m.group(1)):
                s = m.start(1) + b.start()
                if not (self.ist_gesperrt(s, s + 1) or self.ist_platzhalter_bei(s, s + 1)):
                    self.neu(s, s + 1, "Buchstabe hinter einem Kürzel-, Initialen- oder Handzeichen-Feld (Teil eines "
                                       "Namens?)", "name")

    def _artikel_person(self):
        """Wort mit Artikel als Person eines Satzes, das die übrigen Regeln als Tier, Marke, Gerät, Rufname oder
        unbekanntes Wort stehen lassen (Abnahme 5 A5-13; zusätzliche Meldung nach P2, nie Schwärzung):
        - ein Verb, das nur eine Person tut, dahinter oder davor ("Der Fink meldete den Brand.", "Am Steuer saß der
          Hase.", "Der Wastl hat angerufen.", "Der Melder hat die Schadenanzeige unterschrieben.");
        - "hat der X … <Partizip einer Person>" ("Laut Polizei hat der Schwarzl den Unfall gemeldet.");
        - Objekt eines Verbs, das sich an eine Person richtet ("Der Nachbar beschuldigte die Zeitlhofer.");
        - ein Schadenverb nur bei einem mehrdeutigen Familiennamen, der kein Wetter- oder Ereigniswort ist ("Der Bock
          hat den Zaun beschädigt."), bei einem Geräte-Grundwort allein ohne Geräteschaden im Satz ("Der Melder rammte
          das Garagentor."; Abnahme 5 A5-02) und bei einer Marke, die kein Fahrzeug ist, mit "rammen".
        Nicht: Allerwelts-, Berufs-, Orts-, Titel-, Etikett- und Personenwörter ("Der Mieter hat den Schaden gemeldet.",
        "Den Unfall verursachte der Fahrer."), Tiere und Marken ohne Familiennamen mit einem Schadenverb ("Der Hund
        beschädigte die Couch.", "Den Zaun rammte der Wagen."), Wetterwörter ("Der Hagel hat den Schaden verursacht.")."""
        text = self.text
        if "der " not in text and "die " not in text and "den " not in text and "dem " not in text \
                and "Der " not in text and "Die " not in text:
            return
        try:
            fahrzeugmarken = self.w.modul.index("fahrzeugmarken") if self.w.modul is not None else None
        except Exception:
            fahrzeugmarken = None
        sachnamen = self.w.index("sachnamen")
        for m in _A13_ARTIKEL_WORT_RE.finditer(text):
            s, e = m.span(2)
            w = m.group(2)
            if self.ist_gesperrt(s, e) or self.ist_platzhalter_bei(s, e):
                continue
            vn, nn, vnm, nnm, aw, tit, allow, part = self.w.art(w)
            geraet = w.lower() in _ER_GERAET_ALLEIN
            if w.casefold() in _JAHRESZEIT_KALENDER:
                continue                                 # "Am Steuer saß der Winter." (Abnahme N5, Gegenprobe)
            # die Substantiv-Endung zählt nicht für einen Familiennamen der Wissensbasis ("Der Sender verursachte den
            # Kurzschluss.": "-ender"; Nachbesserung 8, Abnahme 6 A6-11)
            if aw or tit or allow or part or (_NOMEN_ENDUNG.search(w) and not nn) \
                    or (self.w.ist_etikett(w) and not geraet) \
                    or any(self.w.frage(f, w) for f in ("ist_beruf", "ist_ort")) \
                    or personenkontext.ist_personenwort(w) or personenkontext.PERSONENWORT_DAVOR_RE.search(w + " "):
                continue
            try:
                marke = sachnamen is not None and bool(sachnamen.finde(w)) and not (nn or vn)
                fahrzeug = fahrzeugmarken is not None and bool(fahrzeugmarken.finde(w))
            except Exception:
                marke, fahrzeug = False, False
            mehrdeutig = nn and nnm
            rufname = vn and not vnm and not nn
            unbekannt = not (vn or nn or marke or fahrzeug or geraet) and len(w) >= 4 and w.isalpha() \
                and not _sachwort_er(w) and not self._kompositum(w) and not self._rollen_kompositum(w) \
                and (personenkontext.namensgestalt(w, self.w.modul) or _MUNDART_NAME_RE.search(w) is not None)
            sicherer_name = nn and not nnm
            if not (mehrdeutig or rufname or unbekannt or sicherer_name or marke or geraet or fahrzeug):
                continue
            a = max(0, m.start() - 70)
            tat = _A13_TAT_DAHINTER_RE.match(text, e) is not None \
                or _A13_TAT_DAVOR_RE.search(text, a, m.start(2)) is not None \
                or (_A13_HAT_DAVOR_RE.search(text, a, m.start(2)) is not None
                    and _A13_PARTIZIP_NAH_RE.match(text, e) is not None) \
                or (not (marke or fahrzeug) and _A13_OBJEKT_DAVOR_RE.search(text, a, m.start(2)) is not None)
            if not tat and unbekannt and _A13_FAHRT_DAHINTER_RE.match(text, e) is not None:
                tat = True                               # "Der Tremml fuhr zu schnell."
            if not tat:
                schaden = _A13_SCHADEN_DAHINTER_RE.match(text, e) is not None \
                    or _A13_SCHADEN_DAVOR_RE.search(text, a, m.start(2)) is not None \
                    or (_A13_HAT_DAVOR_RE.search(text, a, m.start(2)) is not None
                        and _A13_SCHADEN_PARTIZIP_RE.match(text, e) is not None)
                if not schaden:
                    continue
                if mehrdeutig and not marke:
                    if w.casefold() in personenkontext.HOF_EREIGNIS_WETTER:
                        continue                         # "Den Zaun hat der Sturm beschädigt."
                elif geraet:
                    if self._satz_hat(s, e, _GERAET_SCHADEN_RE):
                        continue                         # "Der Toaster verursachte den Küchenbrand."
                elif marke and not fahrzeug:
                    if not self._satz_hat(s, e, _A13_RAMMEN_RE):
                        continue                         # "Der Hund beschädigte die Couch."
                else:
                    continue                             # unbekannte Wörter: die Regeln in _namen
            self.neu(s, e, "Familienname mit Artikel (Person im Satz, zugleich Tier, Marke oder Gerät?)", "name")

    def _teil_datum(self):
        """Teile eines Geburtsdatums in Feldern für Tag, Monat und Jahr hinter ihrem Teil-Feldnamen ("Geburtsdatum ⇥⇥
        Tag 2 5 ⇥⇥ Monat 0 4 ⇥⇥ Jahr 2 0 1 6"), die die Ausgabe noch zeigt – dieselbe Regel wie die Erkennung
        (detektoren/kammfelder.py), auf OCR-Seiten mit dem Feldnamen links in derselben Reihe (Abnahme 4 AB4-01)."""
        from .detektoren import kammfelder, struktur
        if not kammfelder._TEIL_WERT_RE.search(self.text) and not re.search(r"(?im)^[ \t]*(?:tag|monat|jahr|tt|mm)\b",
                                                                            self.text):
            return
        try:
            ets = [et for et in struktur.etiketten(self.m) if et.arten]
            teile = kammfelder._geteiltes_datum(self.m, ets)
        except Exception:  # pragma: no cover - Seitenmodell ohne Lage (Attrappe)
            return
        for s, e, _ in teile:
            if not (self.ist_platzhalter_bei(s, e) or self.ist_gesperrt(s, e)):
                self.neu(s, e, "Teil eines Geburtsdatums (Tag, Monat oder Jahr)", "form")

    def _titel_vor_platzhalter(self, s: int, e: int) -> bool:
        """Anrede oder Titel (kein Beruf), hinter dem – nach weiteren Titeln – ein Personen-Platzhalter steht ("Unser
        Mitarbeiter Herr [PERSON C]", "Der Gutachter Dipl.-Ing. [PERSON B]"): der Name dahinter ist geschwärzt, die Anrede
        kein möglicher Name (Nachbesserung 8, Abnahme 6 AB6U-07; in der Ausgabe steht der Platzhalter nicht im
        Seitentext, sondern als eigenes Rechteck daneben)."""
        w = self.text[s:e]
        if not self.w.frage("ist_anrede_titel", w) or self.w.frage("ist_beruf", w):
            return False
        m = personenkontext.TITEL_KETTE_RE.match(self.text, e)
        ende = m.end() if m is not None else e
        ph = self.neben_platzhalter(s, ende, _PERSONEN_PLATZHALTER_RE)
        return ph is not None and self.platzhalter_rechts(s, ende, ph)

    def _personenwort_namen(self):
        """Wort direkt hinter einem Personenwort ("Nachbar Zettl hat …", "Monteur Grohe kam …", "beim Mieter
        Schimmel"), das die Ausgabe noch zeigt – dieselben Kandidaten wie die Erkennung (personenkontext): ohne
        Begleiter jedes Wort, das ein Name sein kann, hinter einem Begleiter nur mit Namensbeleg (Vor- oder Nachname, auch
        mehrdeutig, Gestalt eines Familiennamens, Marke). Auf OCR-Seiten wie auf der Textebene, ohne Längengrenze
        (Abnahme 3 AB3-03, AB3-04)."""
        if self.w.modul is None:
            return
        for s, e, begleiter, beleg in personenkontext.personenwort_kandidaten(self.text, self.w.modul,
                                                                                beruf_nachname=True, rollen=True):
            # auch hinter einem Begleiter ohne eigenen Namensbeleg ("Wir haben mit dem Onkel Grebl telefoniert.",
            # "… mit dem Kunden Leser …"; Abnahme 4 AB4-11): ein unbekanntes Wort kann der Name sein (Grundsatz P1) –
            # ausgenommen bleiben nur Wörter, die die Wissensbasis als gewöhnliche Wörter kennt (_personenwort_wort)
            if self.ist_gesperrt(s, e) or self.ist_platzhalter_bei(s, e):
                continue
            if personenkontext.medizinisch(self.text[s:e], self.text, s, self.w.modul):
                continue                                # "Familienanamnese: Vater Alzheimer" (eigene Kategorie)
            self.neu(s, e, "möglicher Name hinter einem Personenwort (Nachbar, Monteur, Zeuge …)", "name")
        # ein Allerweltswort hinter einem Personenwort ohne Begleiter, das dort ein Familienname sein kann ("Nachbar
        # Wasser hat angerufen.", "Laut Nachbarin Regen war die Tür offen."; Abnahme 5 A5-05)
        for s, e in personenkontext.personenwort_allerwelt(self.text, self.w.modul):
            if not (self.ist_gesperrt(s, e) or self.ist_platzhalter_bei(s, e)):
                self.neu(s, e, "möglicher Name hinter einem Personenwort (zugleich gewöhnliches Wort)", "name")
        # ein Berufs-, Titel- oder Rollenwort hinter einem Personenwort ("Nachbarin Pfarrer hat angerufen.", "Rücksprache
        # mit Mieter Käufer"; Abnahme 5 A5-13)
        for s, e in personenkontext.personenwort_rollenwort(self.text, self.w.modul):
            if not (self.ist_gesperrt(s, e) or self.ist_platzhalter_bei(s, e) or self._titel_vor_platzhalter(s, e)):
                self.neu(s, e, "möglicher Name hinter einem Personenwort (zugleich Beruf, Titel oder Rolle)", "name")
        # Berufswort am Satzanfang mit Verb einer Person dahinter: "Handwerker Grohe kam am Montag." (die Erkennung
        # schwärzt dort nur Wörter mit Namensbeleg)
        for s, e in personenkontext.berufswort_namen(self.text, self.w.modul, alle=True, beruf_nachname=True,
                                                     beleg_ohne_verb=True):
            if self.ist_gesperrt(s, e) or self.ist_platzhalter_bei(s, e) \
                    or personenkontext.medizinisch(self.text[s:e], self.text, s, self.w.modul):
                continue
            self.neu(s, e, "möglicher Name hinter einem Berufswort (Maler, Monteur, Glaser …)", "name")
        # Haus- oder Familienname hinter "beim"/"vom"/"zum" mit Ereignis- oder Personenkontext ("Vom Kaltl kam der
        # Anruf …"; Abnahme 4 AB4-15)
        if "eim " in self.text or "om " in self.text or "um " in self.text:
            for s, e in personenkontext.hofnamen_kandidaten(self.text, self.w.modul):
                if not (self.ist_gesperrt(s, e) or self.ist_platzhalter_bei(s, e)):
                    self.neu(s, e, "möglicher Hausname hinter beim/vom/zum", "name")

    def _allerwelt_namenslagen(self):
        """Ein Allerweltswort, das ein Familienname sein kann, in einer namenstypischen Lage, das die Ausgabe noch zeigt
        ("A. Regen", "Anna Regen", "Kreszenz Regen hat … gemeldet", "Regen, [PERSON A]", "Familie Regen", "Regen" allein
        unter der Grußformel, "beim Wald im Stall"; personenkontext.allerwelt_namenslagen): gemeldet (Nachbesserung 11,
        KI-Linse der Abnahme 10 – auf allen Bezugsständen still; Grundsatz P2)."""
        if self.w.modul is None:
            return
        for s, e, grund in personenkontext.allerwelt_namenslagen(self.text, self.w.modul):
            if not (self.ist_gesperrt(s, e) or self.ist_platzhalter_bei(s, e)):
                self.neu(s, e, grund, "name")

    def _beruf_hinter_als(self):
        """Beruf der Wissensbasis hinter "als" in einem Satz mit einer Person (Pronomen, Personen-Etikett oder
        Namens-Platzhalter) – verortet gemeldet, nicht geschwärzt (Abnahme N3). Satzgrenzen nur in einem Fenster um
        den Treffer gesucht."""
        text = self.text
        if "als" not in text and "Als" not in text:
            return
        from .detektoren import wissen_kontext
        for m in _ALS_BERUF_RE.finditer(text):
            s, e = m.span(1)
            wort = m.group(1)
            if self.ist_gesperrt(s, e) or self.ist_platzhalter_bei(s, e):
                continue
            satz_anfang = wissen_kontext.satz_anfang(text, m.start(), 160)
            hinten = _SATZENDE_RE.search(text, e, min(len(text), e + 160))
            satz_ende = hinten.start() if hinten else min(len(text), e + 160)
            if not self.w.frage("ist_beruf", wort):
                # Nachbesserung 10, Runde 1 (Tor T1, Satz G „sach_subjekt“): eine Tätigkeit, die eine Person ausübt,
                # hinter "arbeitet als" mit einer Sache als Satzgegenstand ("Die Kunden-App arbeitet als Bürokraft.",
                # "Der KI-Bot arbeitet als Lagerhilfe.") – die Erkennung schwärzt sie dort nicht (Abnahme 4 AB3-06,
                # Abnahme 7 A7-19): Sache oder Person? gemeldet (P2; 0230782 schwärzte sie, Tausch schwärzen -> melden).
                # Nicht die Hilfe als Aufgabe einer Sache ("Die Software arbeitet als Eingabehilfe.")
                if _ROLLE_ARBEIT_RE.search(text, satz_anfang, satz_ende) \
                        and wissen_kontext.personen_taetigkeit(wort) \
                        and wissen_kontext.sache_als_subjekt(text, m.start()):
                    self.neu(s, e, "Tätigkeit einer Person hinter „als“ (Satzgegenstand eine Sache – oder eine Person?)",
                             "form")
                    continue
                # ein Wort, das die Wissensbasis nicht als Beruf kennt, in einem Satz über Erwerbsarbeit ("Sie arbeitet
                # als Putzfrau.", "Er jobbt als Erntehelfer."): ein möglicher Beruf (Abnahme 3 AB3-06) – kein
                # Allerwelts-, Etikett- oder Ortswort, keine Rolle im Vorgang
                if not _ROLLE_ARBEIT_RE.search(text, satz_anfang, satz_ende) \
                        or _ROLLE_VORGANG_RE.search(text, satz_anfang, satz_ende) \
                        or any(self.w.frage(f, wort) for f in ("ist_allerweltswort", "ist_ort", "ist_allowlist",
                                                                "ist_anrede_titel")) \
                        or self.w.ist_etikett(wort) or _NOMEN_ENDUNG.search(wort):
                    continue
            rolle = wort.casefold() in _ALS_ROLLE or wissen_kontext.rolle_allein(wort)
            if rolle and not (_ROLLE_ARBEIT_RE.search(text, satz_anfang, satz_ende)
                              and not _ROLLE_VORGANG_RE.search(text, satz_anfang, satz_ende)):
                continue                                # Rolle im Vorgang oder in einer Vertretung
            if (rolle and wissen_kontext._EHRENAMT_RE.search(text, satz_anfang, satz_ende)) or \
                    (wissen_kontext.org_satz(text, satz_anfang, m.start())
                     and not wissen_kontext._PERSON_OBJEKT_RE.search(text, satz_anfang + 1, m.start())):
                continue                                # Ehrenamt einer Rolle, Satz einer Organisation oder "wir"
            if not rolle and wissen_kontext._EHRENAMT_RE.search(text, satz_anfang, satz_ende) \
                    and not wissen_kontext.org_satz(text, satz_anfang, m.start()):
                # ein Beruf im Ehrenamt ohne Organisation als Satzgegenstand, auch ohne Person im Satz ("Seit 2018
                # ehrenamtlich als Erzieherin in der Kita tätig."; Abnahme 5 A5-12): gemeldet
                self.neu(s, e, "Beruf hinter „als“ im Ehrenamt (Satz über eine Person)", "form")
                continue
            # das höfliche "Sie" ist die angeschriebene Person, wenn der Satz von ihrer Arbeit oder einer Einstufung
            # nach dem Beruf spricht ("da Sie als Krankenschwester im Schichtdienst arbeiten", "Als Bäcker haben Sie
            # Anspruch auf den Berufsgruppenrabatt") oder die weibliche Form nennt ("Als Lehrerin haben Sie …";
            # Abnahme 4 AB4-06) – nicht in allgemeinen Sätzen ("Als Beamter haben Sie Anspruch auf Beihilfe.")
            sie_person = bool(_ROLLE_ARBEIT_RE.search(text, satz_anfang, satz_ende)
                              or _EINSTUFUNG_RE.search(text, satz_anfang, satz_ende)
                              or (wort.endswith("in") and not wort.endswith(("ein", "ain")) and len(wort) >= 6))
            if any(not (p.group(0) == "Sie" and _SIE_IM_SATZ_RE.match(text, p.start() - 1)) or
                   (p.group(0) == "Sie" and sie_person)
                   for p in list(_PERSON_IM_SATZ_RE.finditer(text, satz_anfang, m.start()))
                   + list(_PERSON_IM_SATZ_RE.finditer(text, e, satz_ende))) \
                    or self._personen_platzhalter_im_satz(satz_anfang, satz_ende, s, e):
                self.neu(s, e, "Beruf hinter „als“ im Satz über eine Person", "form")

    def _personen_platzhalter_im_satz(self, a: int, b: int, s: int, e: int) -> bool:
        """Steht auf der Seite ein Personen-Platzhalter direkt neben einem Wort des Satzes [a, b) (außer der Stelle
        s–e)? In der Ausgabe steht der Text des Platzhalters am Ende der Textebene, sein graues Rechteck aber im Satz
        ("[PERSON A] tätig als Schöffin am Amtsgericht." liest sich als " tätig als Schöffin am Amtsgericht.\\n[PERSON
        A]"); auf Scans liest die Kontroll-OCR ihn im Rechteck (neben_platzhalter). Abnahme 5 A5-12, Ende-zu-Ende-Fall
        a5_ab406_schoeffin: der Name des Satzgegenstands war geschwärzt, der Beruf blieb still."""
        if not (self.platzhalter or self.schwaerzungen or self.personen_schwaerzungen):
            return False
        satzende = b < len(self.text) and self.text[b] in ".!?;"
        for w in _WORT_RE.finditer(self.text, a, b):
            if w.start() < e and w.end() > s:
                continue
            ph = self.neben_platzhalter(w.start(), w.end(), _PERSONEN_PLATZHALTER_RE)
            if ph is None:
                continue
            if satzende and w.end() == b and self.platzhalter_rechts(w.start(), w.end(), ph):
                continue                        # rechts hinter "Amtsgericht." beginnt der nächste Satz
            return True
        return False

    def _beruf_ohne_schwaerzung(self):
        """Berufe, die die Erkennung nur ausnimmt, weil der Satz sie als Rolle oder Einstufung zeigt (Abnahme 5
        AB5U-07): eine Rolle mit Ergänzung hinter "ist"/"war" ("Er ist Trainer der F-Jugend.") und "den Beruf des X"
        ohne Verb des Erlernens oder Ausübens ("Für den Beruf des Dachdeckers gilt …") – verortet gemeldet (P1)."""
        text = self.text
        if "ist " not in text and "war " not in text and "Beruf" not in text:
            return
        from .detektoren import wissen_kontext
        for m in _IST_ROLLE_RE.finditer(text):
            s, e = m.span(1)
            if wissen_kontext.rolle_mit_ergaenzung(text, s, e) and not (self.ist_gesperrt(s, e)
                                                                       or self.ist_platzhalter_bei(s, e)):
                self.neu(s, e, "Rolle oder Beruf hinter „ist“ (Ehrenamt, Familie?)", "form")
        for m in _BERUF_DES_TREFFER_RE.finditer(text):
            s, e = m.span(1)
            # auch der schwache Genitiv ("des Polizisten", "des Piloten", "des Pädagogen"; Abnahme 6 A6-06)
            w = m.group(1)
            formen = {w, w.rstrip("s")} | {w[:-len(x)] for x in ("en", "n", "es") if w.endswith(x) and len(w) - len(x) >= 4}
            if any(self.w.frage("ist_beruf", f) for f in formen):
                if not (self.ist_gesperrt(s, e) or self.ist_platzhalter_bei(s, e)):
                    self.neu(s, e, "Beruf hinter „Beruf des“", "form")

    def _seitenformen(self):
        """Formen über Zeilen- und Zellgrenzen der Seite: Religion/Konfession hinter ihrem Etikett oder unter ihrem
        Spaltenkopf und ausländische Kennzeichen hinter einem Fahrzeugwort ("Zugmaschine WGM 4471K") – dieselben
        Formen wie in der Erkennung (kennungsformen.religion, kennzeichen_im_satz)."""
        text = self.text
        # Religion wie Gesundheitsdaten (Gegenprüfung V1): in „Ausgewogen“ und „Hoch“ nur angeboten, nicht angehakt –
        # dort bewusst stehen gelassen und im Abschlussdialog gemeldet, also kein Verdacht der Ausgabe; nur in einer
        # Stufe, die sie schwärzt („Maximal“), ist ein lesbarer Wert ein Rest
        # (und nur, wenn die Kategorie gewählt ist: in „Benutzerdefiniert“ ohne Religion ist sie bewusst lesbar wie
        # abgewählte Gesundheitsdaten – Gegenprüfung V1)
        if _religion_geschwaerzt(self.profil) and (self.aktive is None or "religion" in self.aktive):
            for s, e in kennungsformen.religion(text):
                if not self.ist_platzhalter_bei(s, e):
                    self.neu(s, e, "Religion/Konfession (Art. 9 DSGVO)", "kennung")
        for s, e, _ in kennungsformen.kennzeichen_im_satz(text):
            if not self.ist_platzhalter_bei(s, e):
                self.neu(s, e, "ausländisches Kfz-Kennzeichen?", "form")

    def _ort_datum(self):
        """Ort-Datum-Zeile ("Tübingen, 14. Januar 2025", "St. Ingbert, 11.08.2025"): der Ort ist meist der
        Wohnort der Unterzeichnenden (der Fußbereich endet vor einer solchen Zeile, _fusszeile_moeglich)."""
        for z in self.m.zeilen:
            zeile = self.zeilen_text(z)
            if "," not in zeile:
                continue
            for m in _ORT_DATUM_RE.finditer(zeile):
                ort = m.group(1)
                s, e = z.start + m.start(1), z.start + m.end(1)
                erstes = ort.split()[0].rstrip(".")
                vn, nn, vnm, nnm, aw, tit, allow, part = self.w.art(erstes)
                if (tit or allow or erstes.lower() in _STOPPWOERTER or erstes.lower() in _KALENDERWOERTER
                        or self.w.ist_etikett(ort)
                        or self.w.ist_etikett(erstes) or self.ist_gesperrt(s, e) or self.org_kontext(s)):
                    continue
                self.neu(s, e, "Ort in Ort-Datum-Zeile (Wohnort?)", "anschrift")

    # Masken: Beträge, Uhrzeiten, Paragrafen, Prozent, Jahresbereiche, Verhältnisse, Datumsangaben
    def _datumsformen(self, z) -> tuple:
        """Datumsformen einer Zeile – auf OCR-Zeilen auch mit einer angehängten Ziffer ("01.07.20836")."""
        if z is not None and self._herkunft(z) == "ocr":
            return _DATUM_RES + _DATUM_OCR_RES
        return _DATUM_RES

    def _maske(self, zeile: str, z=None) -> list:
        maske = [False] * len(zeile)
        for regex in (_BETRAG_RE, _UHRZEIT_RE, _PARAGRAF_RE, _PROZENT_RE, _JAHRESBEREICH_RE):
            for m in regex.finditer(zeile):
                for i in range(m.start(), m.end()):
                    maske[i] = True
        heute = _heute()
        for regex, art in self._datumsformen(z):
            verlesen = regex in (r for r, _ in _DATUM_OCR_RES)
            for m in regex.finditer(zeile):
                datum = self._datum(m, art)
                if datum is None:
                    continue
                if verlesen and datum <= heute and ALTER_MIN <= heute.year - datum.year <= ALTER_MAX:
                    continue                # verlesenes Datum mit möglichem Geburtsjahr: die Ziffern bleiben Verdacht
                for i in range(m.start(), m.end()):
                    maske[i] = True
        return maske

    def _kennungen(self, z, zeile: str, maske: list):
        """Ziffernfolgen ab MIN_ZIFFERN Ziffern (Gruppen über Leerzeichen, / und - verbunden)."""
        tokens = [(m.start(), m.end()) for m in _TOKEN_RE.finditer(zeile)
                  if not any(maske[m.start():m.end()]) and _ziffern(m.group(0))]
        # Ziffern einer IBAN der Organisation (ihre Bankverbindung im Fußbereich) beurteilt die IBAN-Regel (_formen)
        org_ibans = []
        if tokens and self.im_fussbereich(z.start):
            org_ibans = [(m.start(1), m.end(1)) for regex in (_IBAN_RE, _IBAN_DE_LOSE_RE) for m in regex.finditer(zeile)
                         if self.org_konto(z.start + m.start(1))]
        i = 0
        while i < len(tokens):
            s, e = tokens[i]
            j = i
            if zeile[s:e].isdigit():
                while j + 1 < len(tokens):
                    ns, ne = tokens[j + 1]
                    luecke = zeile[tokens[j][1]:ns]
                    if (zeile[ns:ne].replace("-", "").replace("/", "").isdigit() and len(luecke) <= 4
                            and set(luecke) <= _LUECKE_KETTE and luecke.count(" ") <= 2
                            and not any(maske[tokens[j][1]:ns])
                            and not (j == i and self._hausnummer_plz(zeile, s, e, ns, ne))):
                        j += 1
                    else:
                        break
            anfang = s
            while anfang > 0 and zeile[anfang - 1] in "+(" and not maske[anfang - 1]:
                anfang -= 1                          # "+49" / "(0" davor gehört dazu
            if not any(a <= anfang and tokens[j][1] <= b for a, b in org_ibans):
                self._kennung_bewerten(z, zeile, anfang, tokens[j][1])
            i = j + 1

    def _modellnummer(self, z, zeile: str, s: int) -> bool:
        """Steht die Ziffernfolge direkt hinter einer Marke oder einem Modell der Wissensbasis (sachnamen: "Dell XPS",
        "Samsung Galaxy") – höchstens ein Modellwort dazwischen ("Dell XPS 13 9340", "Lenovo ThinkPad T14")? Befund 66
        der Domänen-Durchsicht."""
        basis = max(0, s - 40)
        stellen = personenkontext.sachnamen_stellen(zeile[basis:s], self.w.modul)
        # nur Leerzeichen dazwischen: dieselbe Zelle (eine Nummer in der nächsten Spalte gehört nicht zur Marke)
        return any(re.fullmatch(r" +(?:[A-Za-z][\w\-]{0,14} +)?", zeile[basis + b:s]) for _, b in stellen)

    @staticmethod
    def _hausnummer_plz(zeile: str, s: int, e: int, ns: int, ne: int) -> bool:
        """Sind die Ziffern s:e eine Hausnummer und ns:ne die Postleitzahl dahinter ("Prinzregentenplatz 21 - 81675
        München", "Str. 33 01099 Dresden" – die OCR liest "·" als "-" oder gar nicht)? Dann ist es eine Anschrift
        (die Anschrift-Regeln prüfen Straße und PLZ + Ort), keine Kennung."""
        return (bool(re.fullmatch(r"\d{1,4}", zeile[s:e])) and bool(re.fullmatch(r"\d{5}", zeile[ns:ne]))
                and bool(re.match(r"[ \t]{1,2}[A-ZÄÖÜ][a-zäöüß]", zeile[ne:ne + 4]))
                and bool(re.search(r"(?i)(?:" + _STRASSEN_ENDUNG + r"|[a-zäöüß]{3})\.{0,2}[ \t]{0,2}$",
                                   zeile[max(0, s - 30):s])))

    def _diagnoseschluessel(self, z, zeile: str, s: int, e: int, g_s: int, g_e: int) -> bool:
        """Ist die ICD-förmige Zeichenfolge ein Diagnoseschlüssel (oder auf einer OCR-Zeile ein verlesener Betrag
        "860.26")? Mit Buchstaben ("I25.11", "S93.40") immer; nur Ziffern – so liest die OCR den Buchstaben ("125.11")
        – auf OCR-Zeilen, auf der Textebene nur in Klammern oder in einer Zeile mit Diagnose ("Koronare Herzkrankheit
        (125.11)"), nicht ohne diesen Zusammenhang ("Az. 312.45 bitte angeben"). Nie hinter einem Kennungs-Etikett."""
        stueck = zeile[s:e]
        if self.etikett_davor(g_s, g_e, ("kennung",)):
            return False
        if stueck.lstrip("(")[:1].isalpha() or self._herkunft(z) != "text":
            return True
        return stueck.startswith("(") or zeile[e:e + 1] == ")" or bool(_DIAGNOSE_RE.search(zeile))

    @staticmethod
    def _tag_monat_jahr(tag: int, monat: int, jahr: str, ocr: bool) -> bool:
        """Kann das ein Datum sein: Monat 1-12 und Tag bis 31 – auf OCR-Zeilen bei vierstelligem Jahr 19xx/20xx auch ein
        verlesener Tag ("81.07.2018" für "31.07.2018")?"""
        if not 1 <= monat <= 12:
            return False
        return tag <= 31 or (ocr and len(jahr) == 4 and jahr[:2] in ("19", "20"))

    def _datumsform(self, z, stueck: str, g_s: int, g_e: int) -> bool:
        """Ist die Ziffernfolge ein Datum, das die Datumsregeln nicht als gültiges Datum lesen – also keine Kennung?
        Monat/Jahr ("08.1987") überall; ein volles Datum nur mit Monat bis 12 und Tag bis 31 (_tag_monat_jahr): auf
        OCR-Zeilen auch verlesen ("0.04.2025", "01.07.20836", "14:03.61", "81.07.2018"), auf der Textebene – dort kann
        nichts verlesen sein – nur mit Jahr 19xx/20xx ("31.04.2025") oder direkt an einer Schwärzung (eine Ziffer mit
        dem Nachbarwert geschwärzt). Nie hinter einem Kennungs-Etikett: "Kundennummer 12.34.5678", "Vertragsnummer
        45.67.2015" sind Kennungen, ebenso "12.34.5678" oder "07.15.20335" ohne Etikett auf der Textebene."""
        if not _DATUMSFORM_RE.fullmatch(stueck) or self.etikett_davor(g_s, g_e, ("kennung",)):
            return False
        if _MONAT_JAHR_RE.fullmatch(stueck):
            return True
        m = _DATUMSFORM_TMJ_RE.fullmatch(stueck)
        ocr = self._herkunft(z) != "text"
        if m is None or not self._tag_monat_jahr(int(m.group(1)), int(m.group(2)), m.group(3), ocr):
            return False
        if ocr:
            return True
        jahr = m.group(3)
        return (len(jahr) == 4 and jahr[:2] in ("19", "20")) or self.an_schwaerzung(g_s, g_e)

    def _kennung_bewerten(self, z, zeile: str, s: int, e: int):
        stueck = zeile[s:e]
        ziffern = _ziffern(stueck)
        if ziffern < MIN_ZIFFERN:
            return
        g_s, g_e = z.start + s, z.start + e
        davor = zeile[max(0, s - 40):s]
        if _ORG_NUMMER_RE.search(davor) or _GLAEUBIGER_ID_RE.match(stueck):
            return                                   # Handelsregister, USt-IdNr., BLZ, Gläubiger-ID, Formular (die
                                                     # eines Einzelkaufmanns meldet _formen: _einzelkaufmann)
        if kennungsformen.katalognummer(self.text, g_s, g_e):
            return                                   # Pharmazentralnummer (PZN): Katalognummer eines Arzneimittels
        if _EINHEIT_RE.match(zeile[e:e + 14]) or _WAEHRUNG_VOR_RE.search(davor.rsplit("\t", 1)[-1]):
            return                                   # Währung davor nur in derselben Zelle ("449,00 EUR ⇥⇥ 62231874":
                                                     # die Seriennummer steht in der Zelle hinter dem Preis)
        if re.fullmatch(r"\d{1,3}/\d{1,3}", stueck) or re.fullmatch(r"\d{1,5}/(?:100|1000|10000|100000)", stueck):
            return                                   # Verhältnis/Tarifstufe "300/150", Miteigentumsanteil "125/1000"
        if self._modellnummer(z, zeile, s):
            return                                   # Modellnummer hinter Marke/Modell ("Dell XPS 13 9340")
        if _ICD_RE.fullmatch(stueck) and self._diagnoseschluessel(z, zeile, s, e, g_s, g_e):
            return                                   # Diagnoseschlüssel, auch verlesen ("(125.11" für "(I25.11")
        if self._datumsform(z, stueck, g_s, g_e):
            # Datum, auch verlesen ("0.04.2025"), oder Monat/Jahr ("08.1987"): keine Kennung – ein verlesenes Datum
            # mit möglichem Geburtsjahr bleibt aber Verdacht (die Datumsregel erkennt es nicht mehr als Datum)
            jahr = re.search(r"((?:19|20)\d{2})\d?$", stueck)
            alter = _heute().year - int(jahr.group(1)) if jahr else -1
            zeitraum = (_BEREICH_DANACH_RE.match(zeile[e:e + 8]) or _BEREICH_DAVOR_RE.search(zeile[max(0, s - 10):s])
                        or re.match(r"[ \t]+\d{1,2}[.:,]\d{1,2}[.:,]\d{2,4}", zeile[e:e + 16]))
            if ALTER_MIN <= alter <= ALTER_MAX and not zeitraum \
                    and not self.etikett_davor(g_s, g_e, ("vertragsdaten",)):
                self.neu(g_s, g_e, "verlesenes Datum mit möglichem Geburtsjahr", "datum")
            return
        kompakt = re.sub(r"[\s()/\-.]", "", stueck)
        # persönliche Steuer-ID (Prüfziffer) vor allen Ausnahmen der Organisation – außer hinter dem Etikett der
        # Steuernummer der Organisation ("Steuernummer 143/123/45678" hat kompakt auch 11 Ziffern)
        if kompakt.isdigit() and len(kompakt) == 11 and steuer_id_gueltig(kompakt) \
                and not _STEUERNUMMER_ETIKETT_RE.search(davor):
            self.neu(g_s, g_e, "Steuer-ID (Prüfziffer gültig)", "form")
            return
        if self.org_wert(g_s, g_e):
            return                                   # Telefon, PLZ, Register-, Konto-, Steuernummer der Organisation
        if (stueck.startswith(("+", "0", "(0")) and kompakt.isdigit() and ziffern >= 6) or stueck.startswith("+"):
            if _SERVICE_NUMMER_RE.search(stueck.replace("(0)", "")) or stueck.endswith("-0"):
                return                               # Service-Rufnummer, Zentrale ("-0")
            if self.org_kontext(g_s):
                return                               # Telefon/Fax im Briefkopf oder in der Fußzeile
            grund = ("internationale Telefonnummer (+Ländervorwahl)" if stueck.startswith("+")
                     else "mögliche Telefonnummer")
            self.neu(g_s, g_e, grund, "kontakt")
            return
        if stueck.isdigit() and len(stueck) == 5:
            if self.org_kontext(g_s):
                return                               # PLZ einer Firmenanschrift
            ort = _PLZ_ORT_RE.match(zeile, s) if re.match(r"[ \t]{1,2}[A-ZÄÖÜ]", zeile[e:e + 3]) else None
            if ort:
                self.neu(g_s, z.start + ort.end(), "PLZ + Ort", "anschrift")
                return
        if kompakt.isdigit() and 13 <= len(kompakt) <= 19 and luhn_gueltig(kompakt):
            self.neu(g_s, g_e, "Kreditkartennummer (Prüfziffer gültig)", "form")
        else:
            self.neu(g_s, g_e, "Ziffernfolge (mögliche Kunden-, Vertrags- oder Kennnummer)", "kennung")

    @staticmethod
    def _kamm_iban_ende(m) -> int | None:
        """Ende (Zeilenposition) einer IBAN in Kästchenschrift ("D E  6 9  9 1 4 9 …"): die längste Zeichenfolge ab dem
        Länderkürzel, die eine gültige IBAN oder eine deutsche IBAN-Form (DE + 20 Ziffern) ist – dahinter stehende
        Kästchen ("… 1 4  B I C") gehören nicht dazu. None, wenn keine solche Folge darin steht."""
        stellen = [m.start(1) + i for i, c in enumerate(m.group(1)) if not c.isspace()]
        kompakt = "".join(m.string[i] for i in stellen)
        if re.match(r"DE\d{20}", kompakt):
            return stellen[21] + 1
        for laenge in range(min(len(kompakt), 34), 14, -1):
            if iban_gueltig(kompakt[:laenge]):
                return stellen[laenge - 1] + 1
        return None

    @staticmethod
    def _kamm_iban_ocr(stueck: str) -> bool:
        """Ist die von der OCR gelesene Kästchenfolge hinter "DE" ("D/E  6 9 j0 3 8 8  5i2 4 3") ein Teil einer IBAN:
        mindestens 10 Zeichen, die Ziffern sind oder wie Ziffern aussehen (j/i/l → 1, O → 0, S → 5 …), und davon
        mindestens 7 echte Ziffern? Eine verlesene Kästchenzeile mit Buchstaben eines Namens ("D E  M U S T E R") ist
        keine."""
        rest = re.sub(r"^D[ \t/|.]{0,3}E", "", stueck)
        zeichen = re.sub(r"[ \t]", "", rest)
        return len(zeichen) >= 10 and sum(c.isdigit() for c in zeichen) >= 7 \
            and zeichen.translate(_ZIFFERNAEHNLICH).isdigit()

    def _formen(self, z, zeile: str, maske: list):
        """Formen mit Prüfziffer, Kfz-Kennzeichen, BIC, Ausweis-/ID-artige Werte, Werte hinter Kennungs-Etiketten."""
        o = z.start
        for m in _IBAN_RE.finditer(zeile):
            if _GLAEUBIGER_ID_RE.match(m.group(1)) or self.org_konto(o + m.start(1)) \
                    or _GLAEUBIGER_ETIKETT_RE.search(zeile[max(0, m.start() - 40):m.start()]):
                continue                             # Gläubiger-ID (auch "ZZZ" als "222" gelesen), Bankverbindung der
                                                     # Organisation in ihrem Fußbereich
            if m.group(1)[:2] == "DE" or iban_gueltig(m.group(1)) or _ziffern(m.group(1)) >= 10:
                grund = "IBAN (Prüfziffer gültig)" if iban_gueltig(m.group(1)) else "IBAN-Form"
                self.neu(o + m.start(1), o + m.end(1), grund, "form")
        for m in _IBAN_DE_LOSE_RE.finditer(zeile):
            if not self.org_konto(o + m.start(1)):
                self.neu(o + m.start(1), o + m.end(1), "IBAN-Form", "form")
        for m in _IBAN_KAMM_RE.finditer(zeile):         # Kästchen eines Formulars: "D E  6 9  9 1 4 9 …"
            ende = self._kamm_iban_ende(m)
            if ende is not None and not self.org_konto(o + m.start(1)):
                self.neu(o + m.start(1), o + ende, "IBAN in Kästchenschrift", "form")
        if self._herkunft(z) != "text":
            for m in _IBAN_KAMM_OCR_RE.finditer(zeile):
                if self._kamm_iban_ocr(m.group(1)) and not self.org_konto(o + m.start(1)) \
                        and not any(maske[m.start(1):m.end(1)]):
                    self.neu(o + m.start(1), o + m.end(1), "IBAN-Form in Kästchenschrift (verlesen)", "form")
        for m in _SVNR_RE.finditer(zeile):
            grund = ("Sozialversicherungsnummer (Prüfziffer gültig)" if sv_nummer_gueltig(m.group(1))
                     else "Sozialversicherungsnummer-Form")
            self.neu(o + m.start(1), o + m.end(1), grund, "form")
        for m in _KVNR_RE.finditer(zeile):
            if self.im_fussbereich(o + m.start(1)) and self.org_wert(o + m.start(1), o + m.end(1)):
                continue                             # im Fußbereich: Rest einer USt-IdNr. ("DE904950392")
            grund = ("Krankenversichertennummer (Prüfziffer gültig)" if kvnr_gueltig(m.group(1))
                     else "Krankenversichertennummer-Form")
            self.neu(o + m.start(1), o + m.end(1), grund, "form")
        for m in _FIN_RE.finditer(zeile):
            self.neu(o + m.start(1), o + m.end(1), "Fahrzeug-Identnummer (FIN)-Form", "form")
        for m in _KARTE_RE.finditer(zeile):
            if luhn_gueltig(m.group(1)):
                self.neu(o + m.start(1), o + m.end(1), "Kreditkartennummer (Prüfziffer gültig)", "form")
        for s, e in kennungsformen.kennzeichen_stellen(zeile, _KFZ_SPERRE):
            if any(maske[s:e]) or self.ist_platzhalter_bei(o + s, o + e):
                continue
            if _ORG_NUMMER_RE.search(zeile[max(0, s - 30):s]):
                continue                             # Register-, Formularnummern – ein Kennzeichen hat keine
            self.neu(o + s, o + e, "Kfz-Kennzeichen-Form", "form")
        for m in _BIC_RE.finditer(zeile):
            davor = zeile[max(0, m.start() - 40):m.start()]
            zelle_davor = re.split(r"\t", zeile[:m.start()])[-1][-60:]
            # hinter "BIC"/"SWIFT", einer IBAN oder einer Bankangabe derselben Zelle ("Kreditinstitut (Name und BIC):
            # Postbank Ndl. Mitte JSWVDEVC") – die Bank des Kunden ist keine Angabe des Absenders
            if not (re.search(r"(?i)(BIC|SWIFT)[\s.:]*$", davor)
                    or re.search(r"\b[A-Z]{2}\d{2}[\s\dA-Z]{8,}\s*$", davor) or _BANKNAME_RE.search(zelle_davor)
                    or re.search(r"(?<![\w])(?:BIC|SWIFT)(?![\w])", zelle_davor)):
                continue
            if self.org_konto(o + m.start(1)) or (not self.im_fussbereich(o + m.start(1))
                                                  and self.org_wert(o + m.start(1), o + m.end(1))):
                continue                             # Bankverbindung der Organisation (Fußbereich, Briefkopf)
            self.neu(o + m.start(1), o + m.end(1), "BIC (Bankverbindung)", "form")
        # ID-artige Werte: 8-12 Zeichen Großbuchstaben + Ziffern; hinter einem Ausweis-Etikett auch kürzer/länger
        for m in re.finditer(r"(?<![\w\-/.])([A-Z0-9]{6,14})(?![\w\-/])", zeile):
            wert = m.group(1)
            ziffern = _ziffern(wert)
            buchstaben = len(wert) - ziffern
            if not ziffern or buchstaben < 1 or any(maske[m.start():m.end()]):
                continue
            davor = zeile[max(0, m.start() - 40):m.start()]
            if _ORG_NUMMER_RE.search(davor) or _GLAEUBIGER_ID_RE.match(wert):
                continue
            mit_etikett = bool(_AUSWEIS_ETIKETT_RE.search(davor))
            id_artig = 8 <= len(wert) <= 12 and buchstaben >= 2 and not re.fullmatch(r"[A-Z]{2,4}\d{1,3}", wert)
            if id_artig and not mit_etikett and self.org_wert(o + m.start(1), o + m.end(1)):
                continue                             # USt-IdNr., BIC, Register-Nr. der Organisation (auch verlesen)
            if mit_etikett or id_artig:
                if icao_gueltig(wert):
                    grund = "Ausweisnummer (Prüfziffer gültig)"
                elif mit_etikett:
                    grund = "Ausweis-/Dokumentnummer hinter Etikett"
                else:
                    grund = "kennungsartige Zeichenfolge (Ausweis-/Dokumentnummer?)"
                self.neu(o + m.start(1), o + m.end(1), grund, "form")
        # Kennungen mit eigener Form ohne Etikett (MAC-Adresse, EID einer eSIM, MaStR-Nummer, Aktenzeichen eines
        # Gerichts mit Gerichtswort in der Zeile): dieselben Formen wie in der Erkennung
        # (kennungsformen.kennungen_ohne_etikett)
        for s, e, art in kennungsformen.kennungen_ohne_etikett(zeile):
            # ein Flurstück steht nie im Briefkopf einer Organisation: keine Ausnahme für ihre Angaben
            if not self.ist_platzhalter_bei(o + s, o + e) and (art == "grundbuch"
                                                               or not self.org_wert(o + s, o + e)):
                self.neu(o + s, o + e, _OHNE_ETIKETT_GRUND[art], "form")
        # IP-Adresse, Standort-Koordinaten, verschleierte E-Mail-Adresse, Zugangsdaten, Profil-/Kontoname
        for funktion, grund, art in _NEUE_FORMEN:
            for s, e in funktion(zeile):
                if self.ist_platzhalter_bei(o + s, o + e):
                    continue
                if funktion is kennungsformen.zugangscode_verdacht \
                        and kennungsformen.jahr_unter_spaltenkopf(self.text, o + s, o + e):
                    continue                         # Baujahr in einer Tabelle ("Baujahr" als Spaltenkopf; AB4U-05)
                if art == "kontakt" and self.org_kontext(o + s):
                    continue                         # Auftritt der Organisation (Briefkopf, Fußzeile)
                self.neu(o + s, o + e, grund, art)
        # Schloss als Feldname am Ende der Zeile davor, die Ziffern allein in dieser ("Tor zur Tiefgarage:" ⏎ "4455")
        if o > 1 and self.text[o - 1] == "\n" and any(c.isdigit() for c in zeile):
            vorzeile = self.text[self.text.rfind("\n", max(0, o - 122), o - 1) + 1:o - 1]
            for s, e in kennungsformen.schloss_feld_folgezeile(vorzeile, zeile):
                if not self.ist_platzhalter_bei(o + s, o + e):
                    self.neu(o + s, o + e, "Zugangscode (Ziffern unter einem Schloss als Feldname)", "kennung")
            # "Code" am Zeilenanfang, das Schloss am Ende der Zeile davor ("Bitte an der Haustür klingeln" ⏎
            # "Code 1357"; Abnahme 2 V1)
            if zeile.lstrip(" \t").startswith("Code"):
                versatz = len(vorzeile) + 1
                for s, e in kennungsformen.zugangscode_verdacht(vorzeile + "\n" + zeile):
                    if s >= versatz and not self.ist_platzhalter_bei(o + s - versatz, o + e - versatz):
                        self.neu(o + s - versatz, o + e - versatz,
                                 "Zugangscode (Ziffern hinter „Code“ oder einem Schloss)", "kennung")
        # Handelsregisternummer (HRA) und USt-IdNr. im Angabenblock eines Einzelkaufmanns bzw. Inhabers: Angaben einer
        # Person (die Ausnahmen der Organisation gelten dort nicht; dieselbe Regel wie die Erkennung,
        # kennungsformen.einzelkaufmann_block und ust_id_der_firma, Domänen-Befunde 55 und 77)
        for g_s, g_e in self._einzelkaufmann():
            if z.start <= g_s < z.ende and not self.ist_platzhalter_bei(g_s, g_e):
                self.neu(g_s, g_e, "Register- bzw. USt-Nummer eines Einzelkaufmanns oder Inhabers (Person)", "form")
        # Kennungen mit eigener Wertform hinter ihrem Etikett (eVB-Nummer, Transferticket, Kartenprüfnummer)
        self._formen_hinter_etikett(z, zeile, maske)
        # Kennungs-Etikett + Wert mit Ziffern (auch kurze: "Az. 123 C 45/24")
        index = self.w.index("kennung")
        if index is None:
            return
        try:
            treffer = index.finde(zeile)
        except Exception:
            return
        for v in treffer:
            if v.start > 0 and zeile[v.start - 1].isalnum():
                continue
            wert = re.match(r"[ \t]*[:.#]?[ \t]*([A-ZÄÖÜ0-9][^\t]{1,30}?)(?=\t|$|[ ]{2}|,\s|;|\s[a-zäöü])",
                            zeile[v.ende:])
            if not wert:
                continue
            w = wert.group(1).strip(" .:|")
            s = v.ende + wert.start(1)
            mindest = 1 if re.search(r"(?i)kennz|kfz", v.text) else 2
            if re.match(r"(?i)(?:seite|blatt|page|s\.)\s?\d", w) or self.w.ist_etikett((w.split() or [w])[0]):
                continue
            kopf = re.match(r"([^\W\d_][\w\-]*(?:[ ][^\W\d_][\w\-]*){0,2})[ ]?:", w)
            if kopf and self.w.ist_etikett(kopf.group(1)):
                continue                                # das nächste Etikett ("Mein Zeichen: …", Befund 83)
            if (_ziffern(w) < mindest or len(w) < 3 or _ORG_NUMMER_RE.search(zeile[:v.ende])
                    or re.fullmatch(r"[\d\s.,]+[€%]?", w) or any(maske[s:s + len(w)]) or _GLAEUBIGER_ID_RE.match(w)
                    or self.ist_platzhalter_bei(o + s, o + s + len(w))):
                continue
            if kennungsformen.vorschrift(zeile, s, s + len(w)):
                continue                                # "Registrierungsnummer: ███ S 34d GewO" (Scan der Ausgabe):
                                                        # die Nummer einer Vorschrift – wie die Erkennung
            if kennungsformen.etikett_art(v.text) is not None and not (
                    kennungsformen.nummer_etikett(v.text) and kennungsformen.kennungsform(
                        w, zeitraum_erlaubt=kennungsformen.allgemeines_nummer_etikett(v.text))):
                continue                                # eVB/Transferticket/CVC: eigene Regel ("SF 12", "250 Euro");
                                                        # hinter "eVB-Nr." auch "12/345", "2024/25" (Gegenprüfung 4d)
            if _UST_ID_RE.fullmatch(w) and _UST_ETIKETT_RE.search(zeile[:s]):
                continue                                # USt-IdNr. hinter verlesenem Etikett ("uat-ıdNr."); hinter
                                                        # "Kundennummer" bleibt die Form DE + 9 Ziffern Verdacht
            if self.org_wert(o + s, o + s + len(w)):
                continue                                # Steuernummer, IBAN der Organisation (Fußbereich, Briefkopf)
            self.neu(o + s, o + s + len(w), f"Wert hinter Etikett »{v.text}«", "etikett")

    def _wissen_frage(self, name: str, wort: str) -> bool:
        return self.w.frage(name, wort)

    def _geburtsname_etiketten(self):
        """Name hinter dem Feld-Etikett "Geburtsname" / "Geb.-Name" – dieselbe Regel wie die Erkennung
        (kennungsformen.geburtsname_hinter_etikett): direkt dahinter, in der Zelle daneben, hinter Zwischenwörtern bis
        zu einer Ankündigung ("Geburtsname, falls abweichend: …", "Geburtsname (falls vom Familiennamen abweichend):
        …"); nicht das nächste Feld-Etikett hinter einem leeren Feld, nicht die Zelle daneben in einer Kopfzeile."""
        for m in kennungsformen.GEBURTSNAME_ETIKETT_RE.finditer(self.text):
            sp = kennungsformen.geburtsname_hinter_etikett(self.text, m, ist_etikett=self.w.ist_etikett,
                                                           frage=self._wissen_frage)
            if sp is None:
                continue
            # "Geburtsnamen: Quarnstedt, Ellerbrok": weitere Namen hinter einem Etikett in der Mehrzahl
            weitere = kennungsformen.weitere_geburtsnamen(self.text, m, sp.ende, sp.getrennt,
                                                          ist_etikett=self.w.ist_etikett, frage=self._wissen_frage)
            for f in [sp, *weitere]:
                if self.ist_gesperrt(f.start, f.ende) or self.ist_platzhalter_bei(f.start, f.ende):
                    continue
                wort = self.text[f.start:f.ende].split()[-1]
                if wort.casefold() in _GEBURTSNAME_FUELLWORT or self.w.art(_titel(wort))[4]:
                    continue                            # "Geburtsname: Siehe oben", Allerweltswort
                if f.getrennt and self._wort_harmlos(_titel(wort)):
                    continue                            # "Geburtsname:" ⏎ "Komfort", "Wohneigentum": kein Name
                self.neu(f.start, f.ende, f"möglicher Geburtsname (hinter »{' '.join(m.group(0).split())}«)", "name")

    def _zb1_felder(self):
        """Name oder Vornamen in den Feldern C.1.1/C.1.2 einer Zulassungsbescheinigung Teil I – dieselbe Regel wie die
        Erkennung (personenkontext.zb1_personenfelder), auch ein einzelner Nachname in Versalien."""
        for s, e in personenkontext.zb1_personenfelder(self.text):
            stueck = self.text[s:e]
            if self.ist_platzhalter_bei(s, e) or not any(c.isalpha() for c in stueck):
                continue
            self.neu(s, e, "Name im Feld C.1.1/C.1.2 der Zulassungsbescheinigung", "name")
        # Anschrift im Feld C.1.3 (dasselbe Anschrift-Etikett wie in der Erkennung): jedes lesbare Wort außerhalb der
        # Platzhalter ("C.1.3  HOFMARK 7, [PLZ ORT]" -> "HOFMARK 7")
        for s, e in personenkontext.zb1_anschriftfelder(self.text):
            woerter = [(s + m.start(), s + m.end()) for m in re.finditer(r"[^\W_][\w.\-/]*", self.text[s:e])
                       if not (self.ist_platzhalter_bei(s + m.start(), s + m.end())
                               or self.ist_gesperrt(s + m.start(), s + m.end()))]
            if woerter:
                self.neu(woerter[0][0], woerter[-1][1], "Anschrift im Feld C.1.3 der Zulassungsbescheinigung",
                         "anschrift")

    def _sachwort(self, wort: str) -> bool:
        """Allerweltswort, Ort oder Organisation der Erlaubnisliste (wie wissen_namen._sachwort)."""
        art = self.w.art(wort)
        return art[4] or art[6] or self.w.frage("ist_ort", wort)

    def _gemeinschaften(self):
        """Familienname einer GbR oder Erbengemeinschaft ("Felsberger GbR") – dieselbe Regel wie die Erkennung
        (personenkontext.gemeinschaft_namen)."""
        for s, e in personenkontext.gemeinschaft_namen(self.text, self._sachwort):
            if not self.ist_platzhalter_bei(s, e):
                self.neu(s, e, "Name einer GbR oder Gemeinschaft", "name")

    def _formen_hinter_etikett(self, z, zeile: str, maske: list):
        """Wert hinter dem Etikett einer eVB-Nummer, eines Transfertickets oder einer Kartenprüfnummer – mit der Form
        der jeweiligen Kennung, also auch kurz und mit nur einer Ziffer ("eVB: A1BCDEF", "CVC 123"), die die Regeln
        für Ziffernfolgen und Etikett + Wert nicht melden. Dieselbe Regel wie die Erkennung (kennungsformen.kennungen):
        der Wert direkt hinter dem Etikett, am Anfang der nächsten Zeile bzw. in der Zelle daneben oder hinter
        Zwischenwörtern desselben Satzes bis zu einer Ankündigung ("Die eVB-Nummer Ihres neuen Fahrzeugs lautet: …",
        "Die CVC auf der" ⏎ "Rückseite ist 739."); eine eVB auch mit Einfügungen der Texterkennung ("K7/H3MY9P");
        "Prüfnummer" und "Sicherheitscode" allein nur mit einer Kartenangabe (auch dem Platzhalter einer Kreditkarte) in
        der Nähe und ohne fremden Bezug. Dazu Werte in Tabellenspalten mit einem solchen Etikett im Kopf
        (_spalten_kennungen)."""
        funde = self._org.get("kennungsfunde")
        if funde is None:
            funde = {}
            for f in kennungsformen.kennungen(self.text, ocr=True, wortgestalt=self.w.wortgestalt,
                                              ist_etikett=self.w.ist_etikett,
                                              kartenbezug_extra=_KREDITKARTE_PLATZHALTER_RE, allgemein=True):
                zf = self.zeile(f.start)
                if zf is not None:
                    etikett = " ".join(f.etikett.split())
                    grund = (f"Wert hinter Etikett »{etikett}«" if f.art == "allgemein"
                             else f"{_FORM_GRUND[f.art]} hinter Etikett »{etikett}«")
                    # hinter "Nr." ist "2024/25" eine laufende Nummer, kein Zeitraum: die Maske gilt dort nicht
                    funde.setdefault(zf.id, []).append((f.start, f.ende, grund, f.art == "allgemein", False))
            # jedes andere Kennungs-Etikett: dieselbe Regel „Etikett + Wert“ wie die Erkennung
            # (kennungsformen.allgemeine_kennungen) – auch hinter Zwischenwörtern ("Personalnummer beim Arbeitgeber:
            # 4711"), mit Laufnummer ("IMEI 1: …") und in Tausenderpunkt-Form ("Kundennummer: 4.711.208": die
            # Betragsmaske gilt dort nicht, die Regel prüft Währung und Einheit selbst)
            for k, w in self._allgemeine_kennungen():
                anfaenge = self._platzhalter_index()[0]
                i = bisect_left(anfaenge, k.ende)
                if i < len(anfaenge) and anfaenge[i] < w.start:
                    continue                            # der Wert des Etiketts ist schon ersetzt ("Kundennummer:
                                                        # [VERTRAGS-NR] …"): dahinter beginnt etwas anderes
                zf = self.zeile(w.start)
                if zf is not None:
                    funde.setdefault(zf.id, []).append(
                        (w.start, w.ende, f"Wert hinter Etikett »{' '.join(k.etikett.split())}«", True, True))
            for s0, e0, grund, ohne_maske in self._spalten_kennungen():
                zf = self.zeile(s0)
                if zf is not None:
                    funde.setdefault(zf.id, []).append((s0, e0, grund, ohne_maske, ohne_maske))
            self._org["kennungsfunde"] = funde
        for g_s, g_e, grund, ohne_maske, org_pruefen in funde.get(z.id, ()):
            ls, le = g_s - z.start, min(g_e, z.ende) - z.start
            if (not ohne_maske and any(maske[max(0, ls):max(0, le)])) or self.ist_gesperrt(g_s, g_e) \
                    or self.ist_platzhalter_bei(g_s, g_e) or (org_pruefen and self.org_wert(g_s, g_e)):
                continue                                # org_wert: Angabe der Organisation (Fußbereich, Briefkopf)
            self.neu(g_s, g_e, grund, "etikett")

    def _allgemeine_kennungen(self) -> list:
        """[(Kennungsetikett, Kennungswert)] der Seite nach der gemeinsamen Regel „Etikett + Wert“
        (kennungsformen.allgemeine_kennungen), einmal je Seite."""
        if "allgemeine_kennungen" not in self._org:
            self._org["allgemeine_kennungen"] = kennungsformen.allgemeine_kennungen(self.text,
                                                                                   ist_etikett=self.w.ist_etikett)
        return self._org["allgemeine_kennungen"]

    def _einzelkaufmann(self) -> list:
        """(start, ende) der HRA-Nummern und USt-IdNr. im Angabenblock eines Einzelkaufmanns, einmal je Seite."""
        if "einzelkaufmann" not in self._org:
            stellen = kennungsformen.einzelkaufmann_register(self.text)
            if stellen or kennungsformen.einzelkaufmann_erwaehnt(self.text):      # auch "e. K." mit Leerzeichen
                stellen += [(m.start(), m.end()) for m in kennungsformen.UST_ID_WERT_RE.finditer(self.text)
                            if kennungsformen.einzelkaufmann_block(self.text, m.start())]
            self._org["einzelkaufmann"] = stellen
        return self._org["einzelkaufmann"]

    def _kennungs_koepfe(self) -> set:
        """(start, ende) der allgemeinen Kennungs-Etiketten der Seite (kennungsformen.kennungs_etiketten), einmal je
        Seite – Kandidaten für Spaltenköpfe ("Vertragsnr.", "Seriennummer")."""
        if "kennungs_koepfe" not in self._org:
            self._org["kennungs_koepfe"] = {(k.start, k.ende) for k in kennungsformen.kennungs_etiketten(self.text)}
        return self._org["kennungs_koepfe"]

    def _zeilen_nach_lage(self) -> list:
        """Zeilen mit Lage auf der Seite, von oben nach unten (zwischengespeichert)."""
        if "zeilen_lage" not in self._org:
            self._org["zeilen_lage"] = sorted((y for y in self.m.zeilen if y.rect is not None),
                                              key=lambda y: (y.rect.y0, y.rect.x0))
        return self._org["zeilen_lage"]

    def _spalten_kennungen(self) -> list:
        """(start, ende, Grund, ohne Maske) der Werte in Tabellenspalten mit dem Etikett einer eVB-Nummer, eines
        Transfertickets oder einer Kartenprüfnummer im Kopf ("eVB-Nummer" über "KXH4PMQ"), auch mit einem Kopf über
        zwei Zeilen ("Versicherungs-" ⏎ "bestätigung"); "Prüfnr." nur in einer Kopfzeile mit Kartenangabe
        ("Kartennummer"). Unter dem Kopf zählt ein Wert nur mit Ziffer (eVB, Transferticket) bzw. als ganze Zelle ohne
        Einheit (Kartenprüfnummer). Unter jedem anderen Kennungs-Etikett als Kopf ("Vertragsnr.", "Seriennummer") eine
        ganze Zelle mit der Form einer Kennung wie hinter dem Etikett (kennungsformen.kennungswert – auch
        Tausenderpunkt-Gruppen "12.345.678", kurze Seriennummern "4521"; nie ein Betrag), wie die Erkennung
        (struktur.tabelle). Gelesen wird von jedem Kopf abwärts bis zu einer Absatzlücke bzw. zum nächsten Etikett –
        je Kopf höchstens SPALTE_ZEILEN Zeilen (die Prüfung wächst linear mit der Seite)."""
        text = self.text
        koepfe = self._kennungs_koepfe()
        if not koepfe and not kennungsformen.ETIKETT_RE.search(text) and "-\t" not in text \
                and not re.search(r"-[ \t]*\n", text) and not kennungsformen.zugang_etikett_im_text(text):
            return []
        zeilen = self._zeilen_nach_lage()
        aus = []
        for i, z in enumerate(zeilen):
            zt = self.zeilen_text(z)
            zellen = list(re.finditer(r"[^\t]+", zt))
            if len([zm for zm in zellen if zm.group(0).strip()]) < 2:
                continue                                # Kopfzeile einer Tabelle: mehrere Zellen
            for zm in zellen:
                inhalt = zm.group(0).strip()
                if not inhalt or len(inhalt) > 40 or inhalt.endswith(":"):
                    continue                            # "CVC:" ist ein Feld, kein Spaltenkopf
                cs = z.start + zm.start() + (len(zm.group(0)) - len(zm.group(0).lstrip()))
                ce = cs + len(inhalt)
                b = self.box(cs, ce)
                if b is None:
                    continue
                kopf, art, erste = inhalt, kennungsformen.etikett_art(inhalt), i + 1
                if art is None and inhalt.endswith("-") and i + 1 < len(zeilen):
                    unten, _, _ = self.zelle_ueber(zeilen[i + 1], b.x0, b.x1)
                    unten = unten.strip()
                    for v in (inhalt[:-1] + unten, inhalt + unten):
                        art = kennungsformen.etikett_art(v) if unten else None
                        if art is not None:
                            kopf, erste = v, i + 2
                            break
                if art is None and (cs, ce) in koepfe:
                    art = "allgemein"                   # "Vertragsnr.", "Seriennummer": jedes Kennungs-Etikett
                if art is None and kennungsformen.zugang_kopf(inhalt):
                    art = "zugang"                      # "PIN", "Kennwort" als Spaltenkopf (Gegenprüfung LK-07)
                if art is None:
                    continue
                if art == "pruef" and not kennungsformen.KARTENANGABE_RE.search(zt) and not any(
                        kennungsformen.kartendaten(t) or _KREDITKARTE_PLATZHALTER_RE.search(t)
                        for t in map(self.zeilen_text, zeilen[erste:erste + SPALTE_ZEILEN])):
                    continue                            # "Prüfnr." nur neben "Kartennummer"/"Kreditkarte" oder über
                                                        # Kartendaten ("Visa ⇥⇥ 4111 … ⇥⇥ 739", "[KREDITKARTE]")
                form = "cvc" if art == "pruef" else art
                hoehe = max(z.rect.height, 8.0)
                unten_y = z.rect.y1 if erste == i + 1 else zeilen[i + 1].rect.y1
                for y in zeilen[erste:erste + SPALTE_ZEILEN]:
                    if y.rect.y0 - unten_y > 2.5 * hoehe:
                        break                           # Absatz: die Tabelle ist zu Ende
                    unten_y = max(unten_y, y.rect.y1)
                    zelle, zs, ze = self.zelle_ueber(y, b.x0, b.x1)
                    if not zelle.strip():
                        continue
                    if kennungsformen.etikett_art(zelle.strip()) is not None:
                        break                           # nächster Kopf
                    vorn = len(zelle) - len(zelle.lstrip())
                    if form == "zugang":
                        sp = kennungsformen.zugang_wert(text, zs + vorn, ze)
                        if sp is not None and not text[sp[1]:ze].strip(" .,;)"):
                            aus.append((sp[0], sp[1], f"Zugangsdaten in der Spalte »{' '.join(kopf.split())}«", True))
                        continue
                    if form == "allgemein":
                        if self.w.ist_etikett(zelle.strip()) or self.w.ist_etikett(zelle.strip().rstrip(".:")):
                            break                       # nächster Kopf bzw. Feld
                        if kennungsformen.kfz_etikett(kopf):
                            sp = kennungsformen.kfz_wert(text, zs + vorn, ze)   # "519 TWA" unter "Kennzeichen"
                        else:
                            sp = kennungsformen.kennungswert(text, zs + vorn, ze, kopf, nr=True)
                        if sp is not None and not text[sp[1]:ze].strip(" .,;)"):
                            aus.append((sp[0], sp[1], f"Wert in der Spalte »{' '.join(kopf.split())}«", True))
                        continue
                    w = kennungsformen.WERT_RE[form].match(text, zs + vorn, ze)
                    if w is None or text[w.end():ze].strip(" .,;)"):
                        continue                        # nur die ganze Zelle ("2024 wurde …" ist Fließtext)
                    wert = w.group(0)
                    if form == "evb" and not any(c.isdigit() for c in wert):
                        continue
                    if form == "ticket" and not (any(c.isdigit() for c in wert)
                                                 and kennungsformen.ticket_gueltig(wert, True)):
                        continue
                    if form == "cvc" and kennungsformen.EINHEIT_DANACH_RE.match(text, w.end(), ze):
                        continue
                    aus.append((w.start(), w.end(), f"{_FORM_GRUND[form]} in der Spalte »{' '.join(kopf.split())}«",
                                False))
        return aus

    # Datumsangaben
    def _datum(self, m, art):
        try:
            if art == "tmj":
                tag, monat, jahr = int(m.group(1)), int(m.group(2)), _jahr_aus(m.group(3))
            elif art == "jmt":
                jahr, monat, tag = int(m.group(1)), int(m.group(2)), int(m.group(3))
            else:
                tag, jahr = int(m.group(1)), int(m.group(3))
                monat = _MONATE.get(m.group(2).lower().rstrip("."), 0)
            return datetime.date(jahr, monat, tag)
        except (ValueError, TypeError):
            return None

    def _daten(self, z, zeile: str):
        heute = _heute()
        for m in _GEBURTSJAHR_RE.finditer(zeile):
            if heute.year - ALTER_MAX <= int(m.group(1)) <= heute.year:
                s, e = z.start + m.start(1), z.start + m.end(1)
                if not (self.ist_gesperrt(s, e) or self.ist_platzhalter_bei(s, e)):
                    self.neu(s, e, "Geburtsjahr hinter Etikett", "datum")
        alle = []
        for regex, art in self._datumsformen(z):
            for m in regex.finditer(zeile):
                datum = self._datum(m, art)
                if datum is not None:
                    alle.append((m.start(), m.end(), datum))
        # jedes Datum einmal: die OCR-Formen treffen ein gewöhnliches "14.03.1961" ein zweites Mal mit derselben
        # Spanne – die Kopie wäre sonst der Nachbar ohne Zwischentext, das Datum ein "Zeitraum" (kein Geburtsdatum
        # gemeldet)
        eindeutig = []
        for t in sorted(alle, key=lambda t: (t[0], -t[1])):
            if not any(a <= t[0] and t[1] <= b for a, b, _ in eindeutig):
                eindeutig.append(t)
        alle = eindeutig
        # Partner eines Zeitraums ist auch Monat/Jahr ("08.1987 31.12.1989") und auf OCR-Zeilen ein verlesenes Datum
        # ("j01..01.2004 31.12.2010", "06.36.1896 31.12.2003"); selbst kein Geburtsdatum
        formen = [_MONAT_JAHR_IN_ZEILE_RE] + ([_DATUM_VERLESEN_RE] if self._herkunft(z) != "text" else [])
        partner = sorted(alle + [(m.start(), m.end(), None) for regex in formen for m in regex.finditer(zeile)
                                 if not any(a < m.end() and m.start() < b for a, b, _ in alle)], key=lambda t: t[0])
        for ms, me, datum in alle:
            k = next(i for i, t in enumerate(partner) if t[0] == ms and t[1] == me)
            if datum > heute:
                continue
            alter = heute.year - datum.year - ((heute.month, heute.day) < (datum.month, datum.day))
            s, e = z.start + ms, z.start + me
            etikett = None
            if re.match(r"\s?\(?(?:geboren|geb\.|Geburtsdatum|Geburtstag)", zeile[me:me + 16], re.IGNORECASE):
                etikett = ("datum_geburt", "geboren")
            if etikett is None:
                etikett = self.etikett_davor(s, e, ("datum_geburt", "vertragsdaten"))
                if etikett is not None and etikett[0] == "vertragsdaten" and etikett[1].islower() \
                        and len(etikett[1]) <= 4:
                    # "am"/"vom" sind Füllwörter: "die Geburt unserer Tochter am 14.09.2026" – das Geburts-Etikett
                    # davor zählt, wenn es im selben Satzteil steht (kein Komma dazwischen) und nicht selbst schon
                    # sein Datum ankündigt ("geboren am [GEB-DATUM] ist am 31.03.2025 verstorben")
                    geburt = self.etikett_davor(s, e, ("datum_geburt",))
                    if geburt is not None and re.search(r"(?i)(?<![^\W\d_])(?:am|vom|den)$", geburt[1].strip()):
                        geburt = None
                    pos = zeile.rfind(geburt[1], 0, ms) if geburt is not None else -1
                    if pos >= 0 and not re.search(r"[,;:]", zeile[pos + len(geburt[1]):ms]):
                        etikett = geburt
            if etikett is None:
                etikett = self.spaltenkopf(s, e, ("datum_geburt", "vertragsdaten"), streng=False)
            if etikett is not None and etikett[0] == "datum_geburt":
                pos = zeile.rfind(etikett[1], 0, ms)
                if pos >= 0 and _GEB_STOPP_RE.search(zeile[pos + len(etikett[1]):ms]):
                    continue                # "Entbindung im Krankenhaus ab 01.01.2025": ein Leistungsbeginn (U6)
                if alter <= 120:
                    self.neu(s, e, f"Datum hinter Etikett »{etikett[1]}«", "datum")
                continue
            if etikett is None and 0 <= alter < ALTER_MIN and self._familien_datum(z, ms, me):
                self.neu(s, e, "Datum an einer Person im Familien-/Versichertenkontext (Geburtsdatum?)", "datum")
                continue
            if etikett is None and 0 <= alter <= ALTER_MAX \
                    and self._personenreihe(z, zeile, ms, me, einzeln=alter >= 1):
                # Tabellenzeile nur aus geschwärzten Namen und dem Datum ("[PERSON A] ⇥⇥ [PERSON B] ⇥⇥ 16.04.2016"):
                # der Datensatz einer Person, etwa auf der Folgeseite einer Tabelle ohne Kopf (Nachprüfung NP-09)
                self.neu(s, e, "Datum in einer Zeile aus geschwärzten Namen (Geburtsdatum?)", "datum")
                continue
            if etikett is not None or not (ALTER_MIN <= alter <= ALTER_MAX):
                continue
            if personenkontext.behandlungsdatum(zeile[:ms].rstrip(" \t,(*-–"), zeile, me):
                continue                    # "Dr. [PERSON A], 03.11.2012: Meniskusoperation": Behandlungsdatum
            # Zeitraum: "01.09.1985 – 31.08.1988", "von … bis …", zwei Daten nebeneinander in einer Tabellenzeile
            if _BEREICH_DANACH_RE.match(zeile[me:me + 8]) or _BEREICH_DAVOR_RE.search(zeile[max(0, ms - 10):ms]):
                continue
            nachbarn = [x for x in (partner[k - 1] if k else None, partner[k + 1] if k + 1 < len(partner) else None)
                        if x]
            if any(not zeile[min(me, x[1]):max(ms, x[0])].strip(" \t-–—/|[]\\") for x in nachbarn):
                continue
            if not zeile[:ms].strip(_OCR_RAND) and not zeile[me:].strip(_OCR_RAND) and self._datum_daneben(z, datum):
                continue                    # Datum allein in seiner Zelle, rechts daneben das Ende des Zeitraums
            self.neu(s, e, "Datum mit möglichem Geburtsjahr", "datum")

    def _familien_datum(self, z, ms: int, me: int) -> bool:
        """Steht das Datum (Zeile z, Spanne ms:me) im Familien-/Versichertenkontext direkt an einer Person: links davon
        ein Personen-Platzhalter oder ein Vor-/Nachname der Wissensbasis, dazwischen nur Komma, Klammer, Stern,
        Bindestrich oder Tabulator ("Kind 2: [PERSON A], 30.06.2018", "Kinder: Ben (02.05.2019)") – nicht an einem
        Behandler und nicht vor einem Behandlungstext (personenkontext.behandlungsdatum)?"""
        text, zeile = self.text, self.zeilen_text(z)
        davor = zeile[:ms]
        trenner = _FAMILIE_TRENNER_RE.search(davor)
        if trenner is None:
            return False
        vorn = davor[:trenner.start()]
        name_start = None
        m = _PERSON_PLATZHALTER_ENDE_RE.search(vorn)
        if m:
            name_start = m.start()
        else:
            w = re.search(r"([^\W\d_][\w'’\-]*)$", vorn)
            if w and w.group(1)[:1].isupper() and not vorn[:w.start(1)].strip(" \t-–•*·") \
                    and trenner.group(0).strip() in (",", "(", "*", "") \
                    and personenkontext.kinderlisten_vorname(w.group(1), self.w.modul) \
                    and personenkontext.kinderliste_direkt(text, z.start) \
                    and personenkontext.familien_kontext(text, z.start, z.start + w.start(1)) \
                    and not personenkontext.familien_rolle_in_zeile(text, z.start, z.start + w.start(1)):
                name_start = w.start(1)                 # Listeneintrag unter "Kinder:" ("- Juni, 30.06.2022")
            elif w and w.group(1)[:1].isupper():
                vn, nn, vnm, nnm, aw, tit, allow, part = self.w.art(w.group(1))
                if (vn or nn) and not (aw or tit or allow) and w.group(1).casefold() not in _KALENDERWOERTER:
                    # ein mehrdeutiger Nachname allein ("Behandlungstag: Montag, 03.06.2024") nur mit Vornamen davor
                    # (Gegenprüfung U5)
                    v = re.search(r"([^\W\d_][\w'’\-]*)[ \t]+$", vorn[:w.start(1)])
                    if vn or not nnm or (v is not None and self.w.art(v.group(1))[0]):
                        name_start = w.start(1)
        if name_start is None:
            # auf der Seite: das graue Rechteck eines Personen-Platzhalters links neben dem Datum, dazwischen nur
            # Satzzeichen (die Schwärzung schreibt den Platzhalter nicht an die Stelle des Namens im Text)
            b = self.box(z.start + ms, z.start + me)
            for ps, pe, rand in (self.platzhalter_boxen() if b is not None else ()):
                if not _PERSONEN_PLATZHALTER_RE.match(text[ps:pe]) or rand[2] > b.x0 + 1:
                    continue
                if self._benachbart(b, rand, 3.0) and not any(re.search(r"[^\W_]", t) for t in
                                                              self._woerter_zwischen(z, rand[2], b.x0)):
                    name_start = len(davor[:trenner.start()].rstrip(" \t,(*-–"))
                    break
        if name_start is None:
            return False
        if personenkontext.behandlungsdatum(davor[:name_start], zeile, me):
            return False
        a = z.start
        if not personenkontext.familien_kontext(text, a, a + name_start):
            return False
        if not personenkontext.familien_rolle_in_zeile(text, a, a + name_start) \
                and personenkontext.BETRAG_IN_ZEILE_RE.search(zeile):
            return False                    # Leistungs- oder Rechnungsliste unter "Kinder:"
        return True

    def _personenreihe(self, z, zeile: str, ms: int, me: int, einzeln: bool = False) -> bool:
        """Steht das Datum (Zeile z, Spanne ms:me) in einer Reihe, die sonst nur aus geschwärzten Namen besteht – im Text
        derselben Zeile ("[PERSON A] ⇥⇥ [PERSON B] ⇥⇥ 16.04.2016", "[PERSON B] 22.02.2016") oder auf der Seite (das
        Datum allein in seiner Zeile, links daneben in derselben Reihe nur Personen-Platzhalter)? Mit zwei Namenszellen
        immer; mit nur einer (einzeln: das Datum liegt mindestens ein Jahr zurück) nur, wenn das Datum direkt hinter dem
        Namen steht (Namensliste: "Rieke Moosbichler 22.02.2016") oder die Reihe darüber oder darunter genauso aussieht
        (Tabelle mit einer Namensspalte) – nicht der Empfänger im Anschriftfeld eines Briefs neben dem Briefdatum
        (Fehlmeldung in 008_beitragsrechnung; jede Platzhalter-Box zählt einmal, Nachbesserung n2)."""
        n, direkt = _personenzeile(zeile, ms, me)
        if (n >= 2 and not direkt) or (n and einzeln and (direkt or n >= 2 or self._personendatum_nebenan(z))):
            return True
        if n or zeile[:ms].strip(_OCR_RAND) or zeile[me:].strip(_OCR_RAND):
            return False
        b = self.box(z.start + ms, z.start + me)
        if b is None:
            return False
        hoehe = max(b.y1 - b.y0, 4.0)
        links = self._personen_links(b)
        if not links:
            return False
        zellen, bis = 0, None
        for x0, _, x1, _ in sorted({tuple(round(x, 1) for x in r) for r in links}):
            if bis is None or x0 - bis > max(2 * hoehe, 12.0):
                zellen += 1
            bis = x1 if bis is None else max(bis, x1)
        if zellen < 2 and not (einzeln and (b.x0 - bis <= 4 * hoehe or self._datumsreihe_nebenan(b, hoehe))):
            return False
        x_links = min(r[0] for r in links)
        for y in self.m.zeilen:
            r = y.rect
            if y.id == z.id or r is None or r.x1 < x_links - 1:
                continue
            if min(r.y1, b.y1) - max(r.y0, b.y0) < 0.5 * min(r.height, hoehe):
                continue
            rest = _PERSON_PLATZHALTER_GANZ_RE.sub("", self.zeilen_text(y)).strip(_OCR_RAND + "\t")
            if rest:
                return False                            # anderer Text in der Reihe: kein reiner Personendatensatz
        return True

    def _personen_links(self, b) -> list:
        """Rechtecke der Personen-Platzhalter links neben der Box b in derselben Reihe."""
        hoehe = max(b.y1 - b.y0, 4.0)
        return [rand for ps, pe, rand in self.platzhalter_boxen()
                if _PERSONEN_PLATZHALTER_RE.match(self.text[ps:pe]) and rand[2] <= b.x0 + 1
                and min(b.y1, rand[3]) - max(b.y0, rand[1]) >= 0.5 * min(hoehe, rand[3] - rand[1])]

    def _datumsreihe_nebenan(self, b, hoehe: float) -> bool:
        """Steht direkt über oder unter dem Datum (Box b) in derselben Spalte ein weiteres Datum allein in seiner Zeile,
        links daneben ein Personen-Platzhalter – die nächste Reihe einer Tabelle aus Namen und Daten?"""
        for y in self.m.zeilen:
            r = y.rect
            if r is None or abs(r.x0 - b.x0) > max(hoehe, 8.0):
                continue
            ueber = min(r.y1, b.y1) - max(r.y0, b.y0)
            abstand = max(r.y0 - b.y1, b.y0 - r.y1)
            if ueber > 0.5 * min(r.height, hoehe) or abstand > 1.5 * hoehe:
                continue                                # dieselbe Reihe oder zu weit weg
            if _DATUM_ZELLE_RE.fullmatch(self.zeilen_text(y).strip(_OCR_RAND + "\t")) and self._personen_links(r):
                return True
        return False

    def _personendatum_nebenan(self, z) -> bool:
        """Ist die Textzeile direkt über oder unter z ebenfalls ein Personen-Datensatz (Personen-Platzhalter und ein Datum,
        sonst nichts)?"""
        for nachbar in (self._zeile_davor(z), self._zeile_danach(z)):
            if not nachbar:
                continue
            m = _DATUM_IN_ZEILE_RE.search(nachbar)
            if m is not None and _personenzeile(nachbar, m.start(), m.end())[0] >= 1:
                return True
        return False

    def _zeile_davor(self, z) -> str:
        if z.start <= 0:
            return ""
        a = self.text.rfind("\n", 0, z.start - 1) + 1
        return self.text[a:z.start - 1]

    def _zeile_danach(self, z) -> str:
        if z.ende >= len(self.text):
            return ""
        e = self.text.find("\n", z.ende + 1)
        return self.text[z.ende + 1:len(self.text) if e < 0 else e]

    def _woerter_zwischen(self, z, x0: float, x1: float) -> list:
        """Wörter der Zeile z, deren Box zum guten Teil zwischen x0 und x1 liegt."""
        aus = []
        for m in re.finditer(r"\S+", self.zeilen_text(z)):
            wb = self.box(z.start + m.start(), z.start + m.end())
            if wb is not None and min(wb.x1, x1) - max(wb.x0, x0) >= 1.0:
                aus.append(m.group(0))
        return aus

    def _datum_daneben(self, z, datum) -> bool:
        """Steht rechts neben der Zeile z in derselben Reihe (eigene Zeile des Seitenmodells: Tabellenspalte) allein ein
        späteres Datum – das Ende eines Zeitraums ("01.06.2005" | "31.05.2010" im Versicherungsverlauf)?"""
        if z.rect is None:
            return False
        for y in self.m.zeilen:
            r = y.rect
            if y.id == z.id or r is None or r.x0 < z.rect.x1 - 1 or r.x0 > z.rect.x1 + 250:
                continue
            if min(r.y1, z.rect.y1) - max(r.y0, z.rect.y0) < 0.5 * min(r.height, z.rect.height):
                continue
            inhalt = self.zeilen_text(y).strip(_OCR_RAND)
            for regex, art in _DATUM_RES:
                m = regex.match(inhalt)
                if m and m.end() >= len(inhalt.split()[0]):
                    anderes = self._datum(m, art)
                    if anderes is not None and anderes > datum:
                        return True
        return False

    # Kontakt: @, +Ländervorwahl, Namen in Internetadressen
    def _kontakt(self, z, zeile: str):
        o = z.start
        for m in _EMAIL_RE.finditer(zeile):
            lokal = m.group(1).lower().strip(".")
            if lokal in _FUNKTIONSPOSTFAECHER or re.sub(r"[\d._\-]+$", "", lokal) in _FUNKTIONSPOSTFAECHER:
                continue
            self.neu(o + m.start(), o + m.end(), "E-Mail-Adresse", "kontakt")
        for m in _PLUS_CC_RE.finditer(zeile):
            ende = m.end()
            while (ende < len(zeile) and (zeile[ende].isdigit() or zeile[ende] in " ()/-")
                   and zeile[ende:ende + 2] != "  "):
                ende += 1
            stueck = zeile[m.start():ende].rstrip(" ()/-")
            if _ziffern(stueck) < 6 or _SERVICE_NUMMER_RE.search(stueck.replace("(0)", "")) or stueck.endswith("-0"):
                continue
            if self.org_kontext(o + m.start()):
                continue
            self.neu(o + m.start(), o + m.start() + len(stueck), "internationale Telefonnummer (+Ländervorwahl)",
                     "kontakt")
        for m in _URL_RE.finditer(zeile):
            if "@" in zeile[max(0, m.start() - 1):m.start()] or self.org_kontext(o + m.start(1)):
                continue                             # Internetauftritt der Organisation (Briefkopf, Fußzeile)
            for teil in re.split(r"[./\-_~:?#=&+]+", m.group(1)):
                if len(teil) < 4 or teil.lower() in ("http", "https", "www"):
                    continue
                vn, nn, vnm, nnm, aw, *_ = self.w.art(teil.capitalize())
                if ((vn and not vnm) or (nn and not nnm)) and not aw:
                    self.neu(o + m.start(1), o + m.end(1), "Name in Internetadresse", "kontakt")
                    break

    # Anschriften
    def _anschriften(self, z, zeile: str):
        o = z.start
        for regex in (_STRASSE_RE, _STRASSE_PRAEP_RE):
            for m in regex.finditer(zeile):
                s = o + m.start()
                wort = m.group(1).strip()
                if not wort[:1].isupper() or (self.org_kontext(s) and not _person_vor_anschrift(self.text, o, s)):
                    continue
                if re.fullmatch(r"(?i)" + _STRASSEN_ENDUNG + r"\.?", wort):
                    continue                                 # "Zeile 5", "Weg 3", "Grund 2" – kein Straßenname
                if re.match(r"(?i)(?:seite|tel|fax|nr|abs|ziff|anlage|tarif|stand|version|kapitel|punkt)\b", wort):
                    continue
                if _VERWEIS_STRASSE_RE.search(wort):
                    continue                                 # "Führerscheinnummer laut Feld 5": Verweis auf ein Feld
                klasse = kennungsformen.STRASSENKLASSE_RE.search(zeile, m.start(), m.end())
                if klasse is not None and klasse.end() == m.end():
                    continue                                 # "Auf der BAB 9": eine Fahrbahn (Straßenklasse)
                self.neu(s, o + m.end(), "Anschrift (Straße + Hausnummer)", "anschrift")
        # Mannheimer Quadrate ("L 14, 16, [PLZ ORT]", "Anschrift: E 3, 1") – dieselben Belege wie die Erkennung (Mannheim
        # bzw. die PLZ direkt dahinter, auch in der Folgezeile); dazu als Verdacht die Quadrate ohne Beleg hinter "in"
        # oder einem Etikett, die kein Verweis, Platz oder Feld sind (Nachprüfung NP-07)
        bis = z.ende
        for _ in range(2):
            n = self.text.find("\n", bis + 1)
            bis = len(self.text) if n < 0 else n
        for a, b in kennungsformen.quadrat_stellen(self.text[o:bis], verdacht=True):
            if a < len(zeile) and not self.ist_platzhalter_bei(o + a, o + b):
                self.neu(o + a, o + b, "Anschrift (Straße + Hausnummer)", "anschrift")
        for m in _POSTFACH_RE.finditer(zeile):
            if not self.org_kontext(o + m.start()):
                self.neu(o + m.start(), o + m.end(), "Postfach", "anschrift")
        # ausländische Anschriften: Straße mit vorangestelltem Typ ("Str. Memorandumului nr. 27"), sechsstellige PLZ
        # mit Länderhinweis, vierstellige PLZ mit Ort hinter einer Straße (auch hinter ihrem Platzhalter), mit
        # Länderhinweis oder einem Ort der Nachbarländer – dieselben Formen wie in der Erkennung (kennungsformen)
        vorn = kennungsformen.strassen_vorn(zeile)
        strassen = vorn + [(m.start(), m.end()) for regex in (_STRASSE_RE, _STRASSE_PRAEP_RE)
                           for m in regex.finditer(zeile)]
        strassen += [(m.start(), m.end()) for m in re.finditer(r"\[[A-ZÄÖÜ\- ]+\]", zeile)]
        for gruppe, grund in ((vorn, "Anschrift (Straße, ausländische Form)"),
                              (kennungsformen.plz6_mit_land(zeile), "PLZ + Ort (Ausland)"),
                              (kennungsformen.plz4_ausland(zeile, strassen), "PLZ + Ort (Ausland)")):
            for s, e in gruppe:
                if not self.ist_platzhalter_bei(o + s, o + e) and not self.org_kontext(o + s):
                    self.neu(o + s, o + e, grund, "anschrift")
        # Werte hinter Anschrift-Etiketten ("Ort: Jena", "Wohnort Frankfurt am Main")
        index = self.w.index("adresse")
        if index is None:
            return
        try:
            treffer = index.finde(zeile)
        except Exception:
            return
        for v in treffer:
            if v.text.lower() in ("nr.", "str.", "land", "staat", "kreis", "bezirk", "zusatz", "etage", "city",
                                  "country", "bundesland", "kanton", "standort", "gemeinde", "app.", "c/o",
                                  "z. hd.", "z.hd.", "zu händen") or (v.start > 0 and zeile[v.start - 1].isalnum()):
                continue
            wert = re.match(r"[ \t]*:?[ \t]*([A-ZÄÖÜ][\wäöüßÄÖÜ.'\-]+(?:[ ](?:am|an|im|in|bei|ob|der|v\.|d\.|"
                            r"[A-ZÄÖÜ(][\wäöüßÄÖÜ.\-)]*)){0,4})", zeile[v.ende:])
            if not wert:
                continue
            s = v.ende + wert.start(1)
            text = wert.group(1)
            if self.ist_platzhalter_bei(o + s, o + s + len(text)):
                continue
            erstes = text.split()[0]
            if text.isupper() and not any(c.isdigit() for c in text) and self._quelle(o + s) != "text":
                continue                                # OCR-Salat ("EIS EFESEHE")
            if self.org_kontext(o + s) or ("\t" in zeile[v.ende:s] and self._kopfzeile(z)):
                continue                                # Kopfzeile einer Tabelle: "PLZ / Ort ⇥ Sparte ⇥ Versicherer"
            if kennungsformen.STRASSENKLASSE_RE.search(zeile, s, min(len(zeile), s + len(text) + 6)):
                continue                                # "Unfallort: Auf der A 99": eine Fahrbahn
            if erstes.lower().rstrip(".") in _STRASSEN_ANFANG:
                self._strassenwert(z, zeile, s, v.text)  # "Anschrift: Straße des 17. Juni 72", "Am Markt 3"
                continue
            if len(text.split()) > 1 and re.search(r"(?i)ort$", v.text.strip()) \
                    and self.w.frage("ist_ortsgattung", erstes):
                # "Unfallort: Skigebiet Sudelfeld": der Ort ist der Eigenname hinter den Gattungswörtern – dieselbe
                # Regel wie die Erkennung hinter Ort-Etiketten (wissen.ortsname_hinter_gattung)
                woerter = list(re.finditer(r"[^\s,;()/]+", text))
                try:
                    n = self.w.modul.ortsname_hinter_gattung([w.group(0) for w in woerter])
                except Exception:
                    n = 0
                if n is None:
                    continue                            # nur Gattungswörter, Einrichtung oder Straße
                s, text = s + woerter[n].start(), text[woerter[n].start():]
                erstes = text.split()[0]
                if self.ist_platzhalter_bei(o + s, o + s + len(text)):
                    continue
            vn, nn, vnm, nnm, aw, tit, allow, _ = self.w.art(erstes)
            if aw or tit or allow or erstes.lower() in _STOPPWOERTER or self.w.ist_etikett(erstes):
                continue
            self.neu(o + s, o + s + len(text), f"Angabe hinter Etikett »{v.text}«", "anschrift")

    def _umbrochene_strasse(self, z, zeile: str):
        """Straßenname am Ende einer Zelle in einer Spalte mit Anschrift-Etikett im Kopf, die Hausnummer am Anfang
        derselben Zelle in der Zeile darunter ("Am Gänsbichl" ⏎ "4, 84453 Mühldorf a. Inn": Zellumbruch einer
        Bestandsliste, Befund 84) – die Erkennung liest die Zelle als Ganzes (struktur_tabelle)."""
        o = z.start
        for m in re.finditer(r"[^\t]+", zeile):
            zelle = m.group(0).strip(" ,")
            if not zelle or len(zelle) > 80 or len(zelle.split()) > 4 or not _STRASSENNAME_ZELLE_RE.fullmatch(zelle):
                continue                                  # (über 80 Zeichen kein Straßenname; Laufzeit L2)
            s = o + m.start() + m.group(0).index(zelle)
            e = s + len(zelle)
            if self.ist_gesperrt(s, e) or self.org_kontext(s) or self.w.ist_etikett(zelle.split()[-1]):
                continue
            b = self.box(s, e)
            unten = self.zeile_darunter(z, b.x0, b.x1) if b is not None else None
            if unten is None:
                continue
            darunter, ds, _ = self.zelle_ueber(unten, b.x0, b.x1)
            nummer = _HAUSNUMMER_VORN_RE.match(darunter)
            if nummer is None or self.spaltenkopf(s, e, ("adresse",)) is None:
                continue
            self.neu(s, e, "Anschrift (Straße + Hausnummer)", "anschrift")
            ns, ne = ds + nummer.start(1), ds + nummer.end(1)
            if not self.ist_gesperrt(ns, ne):
                self.neu(ns, ne, "Anschrift (Straße + Hausnummer)", "anschrift")

    def _platzhalter_darunter(self, z) -> bool:
        """Beginnt die Zeile unter z (auf der Seite, nicht in der Textfolge – Platzhalter stehen im Modell als eigene
        Zeilen) mit einem Platzhalter?"""
        if z.rect is None:
            return False
        h = max(z.rect.height, 4.0)
        for _, _, (x0, y0, x1, y1) in self.platzhalter_boxen():
            mitte = (y0 + y1) / 2
            if z.rect.y1 - 0.2 * h <= mitte <= z.rect.y1 + 1.6 * h and x0 <= z.rect.x0 + 3 * h:
                return True
        return False

    def _strassenwert(self, z, zeile: str, s: int, etikett: str):
        """Straßenname hinter einem Anschrift-Etikett, der mit einem gewöhnlichen Wort beginnt ("Straße des 17. Juni
        72", "Am Markt 3", "Platz der Republik 1"): der Wert bis zum Ende der Zelle; endet die Zeile mitten im
        Straßennamen (Artikel am Ende, noch keine Hausnummer), gehört der Anfang der nächsten Zeile dazu."""
        o = z.start
        wert = re.match(r"[^\t,;]*", zeile[s:])
        ende = s + len(wert.group(0).rstrip(" .:"))
        if ende <= s or self.ist_platzhalter_bei(o + s, o + ende):
            return
        fortsetzung = None
        if not any(c.isdigit() for c in zeile[s:ende]) and not zeile[ende:].strip():
            if self._platzhalter_darunter(z):
                return                                  # der Rest der Anschrift ist geschwärzt ("Am Alten" / [ADRESSE])
            a = z.ende + 1
            while a < len(self.text) and self.text[a] in " \n":
                a += 1
            treffer = re.match(r"(?:\d{1,2}\.\s?[A-ZÄÖÜ][a-zäöü]+\.?\s)?\d{1,4}\s?[a-zA-Z]?(?![\w])",
                               self.text[a:a + 40])
            if treffer and not self.ist_platzhalter_bei(a, a + treffer.end()):
                fortsetzung = (a, a + treffer.end())
        self.neu(o + s, o + ende, f"Angabe hinter Etikett »{etikett}«", "anschrift")
        if fortsetzung is not None:
            self.neu(fortsetzung[0], fortsetzung[1], f"Angabe hinter Etikett »{etikett}«", "anschrift")

    def _satzende_kurzname(self, wort: str, text: str, ende: int) -> bool:
        """Ein unbekanntes Wort aus vier Buchstaben mit Selbstlaut vor dem Punkt am Zeilen- oder Textende ("Gesehen hat
        es der Hafl.", "… der Daxl."): das Ende des Satzes, keine Abkürzung ("Abs. 2", "Ziff. 3"; Abnahme 4 AB4-12)."""
        return (len(wort) == 4 and wort[:1].isupper() and wort[1:].islower() and wort.isalpha()
                and re.search(r"[aeiouyäöü]", wort[1:]) is not None and wort.lower() not in _ABK_VIER
                and re.match(r"[ \t]*(?:\n|$)", text[ende:ende + 4]) is not None and not any(self.w.art(wort)))

    def _amt_objekt_ungeschwaerzt(self, text: str, stuecke: list, k: int, s: int, e: int, w: str) -> bool:
        """Steht das Wort lesbar direkt hinter Anrede + Amt, Beruf, Titel oder Personenwort ("Frau Rechtsanwältin
        Steuern die Vollmacht zugeschickt", "Frau Steuerberaterin Morgen wegen der Belege angeschrieben", "Herrn Notar
        Vater den Kaufvertrag übersandt")? An dieser Stelle steht fast immer ein Name; die Erkennung lässt dort
        gewöhnliche Wörter mit Objekt-Zusammenhang (A7U-05), Stopp-, Kalender- und Personenwörter stehen – gemeldet,
        nie geschwärzt (Nachbesserung 10, GP-P02/GP-L05: eigene Verdachtsregel ohne Ausnahme für Zeitwörter). Nicht
        ein weiterer Titel oder Beruf ("Frau Rechtsanwältin Dr. …": der Name folgt; außer er ist auch ein
        Familienname) und nicht die Anrede-Pronomen."""
        if k < 2 or k >= len(stuecke) or stuecke[k - 2][2] not in ("Herr", "Herrn", "Frau"):
            return False
        if re.fullmatch(r"[ ]{1,2}", text[stuecke[k - 2][1]:stuecke[k - 1][0]] or "x") is None \
                or re.fullmatch(r"[ ]{1,2}", text[stuecke[k - 1][1]:s] or "x") is None:
            return False
        amt = stuecke[k - 1][2]
        if not (self.w.frage("ist_beruf", amt) or self.w.frage("ist_anrede_titel", amt)
                or personenkontext.ist_personenwort(amt)):
            return False
        if self.ist_gesperrt(s, e) or self.ist_platzhalter_bei(s, e) or "[" in w or "]" in w:
            return False
        kern = w.rstrip(".")
        if len(kern) < 2 or not kern[:1].isupper() or kern in _ANREDE_PRONOMEN or kern.lower() in _TITEL_KURZ:
            return False
        if (self.w.art(kern)[5] or self.w.frage("ist_beruf", kern) or self.w.frage("ist_anrede_titel", kern)) \
                and not self.w.frage("ist_nachname", kern):
            return False
        return True

    # Namen
    def _namen(self):
        text = self.text
        stuecke = [(m.start(), m.end(), m.group(0)) for m in re.finditer(r"\S+", text)]
        if not stuecke:
            return
        # Art je Stück: Titel/Anrede, akademischer Zusatz, Abkürzung/Initiale, Partikel, sonst Wort
        stueck_art = []
        for s, e, roh in stuecke:
            kern = roh.strip("()[]{},;:\"'„“”‚‘’«»")
            ohne_punkt = kern.rstrip(".")
            if kern and (self.w.art(kern)[5] or self.w.art(ohne_punkt)[5] or ohne_punkt.lower() in _TITEL_KURZ):
                stueck_art.append("titel")
            elif kern.endswith(".") and ohne_punkt.lower().replace("-", "").replace(".", "") in _AKADEMISCH:
                stueck_art.append("akademisch")
            elif kern.endswith(".") and (len(ohne_punkt) <= 4 or re.fullmatch(r"(?:[A-ZÄÖÜ]\.-?)+", kern)) \
                    and not self._satzende_kurzname(ohne_punkt, text, e):
                stueck_art.append("abk")
            elif kern and self.w.art(kern)[7]:
                stueck_art.append("partikel")
            else:
                stueck_art.append("wort")
        woerter = []          # (start, ende, wort, stück-index)
        k = 0
        for m in _NAMENSWORT_RE.finditer(text):
            while k < len(stuecke) and stuecke[k][1] <= m.start():
                k += 1
            wort = m.group(0)
            if self._quelle(m.start()) != "text":
                if _OCR_KLEIN_L_RE.match(wort):
                    wort = "I" + wort[1:]               # die OCR liest ein großes I am Wortanfang als l ("llir")
                elif (wort[:1] in _FORMGLEICH_KLEIN and len(wort) >= 3 and 0 < k <= len(stueck_art)
                      and stueck_art[k - 1] == "titel"
                      and re.fullmatch(r"[ ]{1,2}", text[stuecke[k - 1][1]:m.start()])):
                    wort = wort[:1].upper() + wort[1:]  # "Herr Dipl.-Kfm. schüßler": S/s sehen gleich aus
            woerter.append((m.start(), m.end(), wort, k))
        n = len(woerter)
        arten = [self.w.art(w) for _, _, w, _ in woerter]

        def luecke(a, b) -> str:
            if a > b:
                a, b = b, a
            return text[woerter[a][1]:woerter[b][0]]

        def direkt(i, j, komma=False) -> bool:
            """Wörter i und j stehen direkt nebeneinander (Leerzeichen/Bindestrich, mit komma=True auch ", ";
            oder ein Zeilenumbruch mitten im Namen: "Petra\\nStrauß")."""
            if not (0 <= j < n):
                return False
            lu = luecke(i, j)
            if lu == "\n":
                return True
            erlaubt = set(" -,") if komma else set(" -")
            return 0 < len(lu) <= 3 and set(lu) <= erlaubt

        def namenswort(i) -> bool:
            return stueck_art[woerter[i][3]] == "wort" if woerter[i][3] < len(stueck_art) else True

        def gross(i) -> bool:
            w = woerter[i][2]
            return w[:1].isupper() and not _ocr_unsinn(w)

        # Merkmale, die nur vom Wort und seinen Nachbarn abhängen: je Wort einmal bestimmt (Nachbesserung 11, Runde 3, L1 –
        # die Regeln unten fragen sie je Wort mehrfach, auch für die Nachbarwörter)
        stark_vn: list = [None] * n
        stark_nn: list = [None] * n
        artikel: list = [None] * n

        def vorname_stark(i) -> bool:
            if stark_vn[i] is None:
                vn, nn, vnm, nnm, aw, tit, allow, part = arten[i]
                stark_vn[i] = (vn and not vnm and not aw and not tit and not allow and len(woerter[i][2]) >= 3
                               and gross(i) and namenswort(i) and woerter[i][2].lower() not in _STOPPWOERTER)
            return stark_vn[i]

        def nachname_stark(i) -> bool:
            if stark_nn[i] is None:
                vn, nn, vnm, nnm, aw, tit, allow, part = arten[i]
                stark_nn[i] = (nn and not nnm and not aw and not tit and not allow and len(woerter[i][2]) >= 3
                               and gross(i) and namenswort(i) and woerter[i][2].lower() not in _STOPPWOERTER)
            return stark_nn[i]

        def titel_davor(i) -> bool:
            k = woerter[i][3]
            z = self.zeile(woerter[i][0])
            for j in range(k - 1, max(-1, k - 6), -1):
                if z is not None and stuecke[j][0] < z.start:
                    return False
                if "\t" in text[stuecke[j][1]:stuecke[j + 1][0]]:
                    return False
                art = stueck_art[j]
                if art == "titel":
                    return True
                if art in ("partikel", "akademisch") or re.fullmatch(r"[A-ZÄÖÜ]\.", stuecke[j][2]):
                    continue
                return False
            return False

        etikett_zeilen: dict = {}

        def etikett_kontext(i) -> bool:
            """Steht das Wort im Wert hinter einem Personen-Etikett/einer Rolle ("Name: …", "Vorstand: …",
            "Name\\t\\tMax …") – nicht in Klammern, nicht hinter kleingeschriebenen Wörtern ("Facharzt für Innere
            Medizin") und nicht in einer Kopfzeile aus lauter Etiketten? Je Feld zählt das nächste Etikett links
            des Worts ("Name des Hundehalters: Felsberger    Vorname: Rainer": beide Werte haben ihr Etikett)."""
            s = woerter[i][0]
            z = self.zeile(s)
            if z is None:
                return False
            enden = etikett_zeilen.get(z.id)
            if enden is None:
                enden = []
                zeile = self.zeilen_text(z)
                for art in ("person", "rollen"):
                    index = self.w.index(art)
                    if index is None:
                        continue
                    try:
                        treffer = index.finde(zeile)
                    except Exception:
                        continue
                    for v in treffer:
                        vor = zeile[:v.start].rstrip(" ")
                        am_anfang = not vor or vor.endswith(("\t", ":", "·", "|", ","))
                        if (am_anfang and v.text[:1].isupper()) or zeile[v.ende:v.ende + 2].startswith(":") \
                                or v.text in ("gez.", "i. A.", "i.A.", "i. V.", "i.V.", "ppa."):
                            enden.append(z.start + v.ende)
                enden.sort()
                etikett_zeilen[z.id] = enden
            k = bisect_right(enden, s)                  # sortiert: das letzte Etikettende bis s (V-T5-01: lange
            ende = enden[k - 1] if k else -1            # Zeilen mit vielen Etiketten wuchsen sonst quadratisch)
            if not (0 <= ende <= s):
                return False
            zwischen = text[ende:s]
            if "(" in zwischen and ")" not in zwischen[zwischen.rfind("("):]:
                return False                            # in Klammern: "(Vorsitzender)"
            if ":" not in zwischen and "\t" not in zwischen and _SATZTEIL_HINTER_ETIKETT_RE.match(zwischen):
                return False                            # "Mitglied der Handwerkskammer Berlin": ein Satzteil
            if _RECHTSFORM_RE.search(zwischen):
                return False                            # "Vermieter: Sixt GmbH & Co KG, Filiale Rosenheim": eine Firma
            if any(w[:1].islower() and not self.w.art(w)[7] for w in re.findall(r"[^\W\d_][\w\-]*", zwischen)):
                return False                            # "Facharzt für Innere Medizin"
            if "\t" in zwischen:
                if zwischen[:zwischen.find("\t")].strip(" :") or len(re.split(r"\t+", zwischen)) > 2:
                    return False                        # nur die Zelle direkt hinter dem Etikett
                zelle = re.split(r"\t+", text[s:z.ende])[0]
                if self._etikett_in(zelle, ("person", "datum_geburt", "kennung", "adresse", "kontakt",
                                            "vertragsdaten")):
                    return False                        # Kopfzeile einer Tabelle ("Kunde  Geb.-Datum")
            return True

        def geburtsname(i) -> bool:
            """Steht das Wort direkt hinter "geb.", "geb:" oder "geborene" (ein Geburtsname: "[PERSON A] geb.
            Quarnstedt", "GEB. QUARNSTEDT") – nicht vor einem Datum ("geb. Mai 1980", "geb. Od. Dez. 1973": das
            Wort ist Monat oder Tag), nicht mit Ziffer und nicht hinter "geborene" als Eigenschaftswort ("eine
            geborene Berlinerin")?"""
            s, e = woerter[i][0], woerter[i][1]
            z = self.zeile(s)
            if z is None:
                return False
            davor_start = max(z.start, s - 40)
            davor = text[davor_start:s]
            m = _GEBURTSNAME_DAVOR_RE.search(davor) or _GEBURTSNAME_DAVOR_ZELLE_RE.search(davor)
            if m is None or _DATUM_DAHINTER_RE.match(text, e) or any(c.isdigit() for c in text[s:e]):
                return False
            gruppen = m.groupdict()
            wort = text[s:e]
            if wort.casefold() in _GEBURTSNAME_FUELLWORT:
                return False                            # "geb. Ledig", "geb. Unbekannt"
            if self.w.grossstadt(wort) and not self.w.art(wort.title() if wort.isupper() else wort)[1]:
                return False                            # "geb. Hamburg": der Geburtsort (Großstadt, kein Nachname)
            if not kennungsformen.geburtsname_moeglich(text, s, e, self._wissen_frage, ort_erlaubt=True) \
                    or kennungsformen.feld_etikett(text, s, e, self.w.ist_etikett):
                return False                            # "geb. In Köln", "geb. Lt. Ausweis", "PLZ:" – ein Ort
                                                        # ("geb. Linz") kann Geburtsname sein: Verdacht
            if gruppen.get("gab") and not kennungsformen.WERT_ENDE_RE.match(text, e):
                return False                            # "… die ihm Frau Weber gab. Müller kam später"
            zeilenanfang = gruppen.get("zelle") and m.start() == 0 and davor_start == z.start \
                and not m.group(0).startswith("Geb.")
            if not zeilenanfang and (gruppen.get("geborene") or gruppen.get("gab") or gruppen.get("zelle")
                                     or m.group(0).startswith("Geb.")):
                # "Geb." (Gebäude), "geborene" (Eigenschaftswort) und "geb. ⇥⇥" nur direkt hinter einem Namen oder
                # Platzhalter ("[PERSON A], geb. Schulz") – nicht "Klinikum Mitte, Geb. Nord", "Geborene Zwillinge …"
                vorher = re.search(r"([^\W\d_][\w'’\-]*|\])[ \t]*,?[ \t]*\(?[ \t]*$", davor[:m.start()])
                if vorher is None or (vorher.group(1) != "]" and not any(self.w.art(_titel(vorher.group(1)))[:2])):
                    return False
            return True

        spalten: dict = {}

        def spalte_person(i) -> bool:
            """Steht das Wort in einer Tabellenspalte mit Personen-Etikett im Kopf ("Vorname", "Kunde")?"""
            if i not in spalten:
                s, e = woerter[i][0], woerter[i][1]
                spalten[i] = self.spaltenkopf(s, e, ("person",)) is not None
            return spalten[i]

        def doppelname(i) -> bool:
            """Bindestrich-Name, von dem ein Teil ein eindeutiger Name ist ("Brinkmann-Müiller")."""
            teile = woerter[i][2].split("-")
            if len(teile) < 2 or not all(t[:1].isupper() for t in teile if t):
                return False
            arten_teile = [self.w.art(t) for t in teile if t]
            nicht_leer = [t for t in teile if t]
            # Komposita mit einem Sachwort oder einer Abkürzung sind keine Doppelnamen ("TAN-Verfahren", "SMS-TAN",
            # "WLAN-MAC-Adresse"; Befunde 66/83): jeder Teil muss ein Name sein können – ein Sachwort-Teil nur dann
            # nicht, wenn daneben ein eindeutiger Name in gewöhnlicher Schreibweise steht ("Schmidt-Wald")
            stark = any(((a[0] and not a[2]) or (a[1] and not a[3])) and not a[4] and not t.isupper() and len(t) >= 3
                        for t, a in zip(nicht_leer, arten_teile))
            if any((not stark and (a[4] or self.w.ist_etikett(t)))
                   or (t.isupper() and len(t) <= 4 and not (a[0] or a[1])) for t, a in zip(nicht_leer, arten_teile)):
                return False
            for t, (vn, nn, vnm, nnm, aw, tit, allow, part) in zip([t for t in teile if t], arten_teile):
                if ((vn and not vnm) or (nn and not nnm)) and not aw and not allow and len(t) >= 3:
                    return True
            return False

        def firma_danach(i) -> bool:
            rest = text[woerter[i][1]:woerter[i][1] + 30]
            return bool(re.match(r"[\s,&+\w.\-]{0,20}?(?<![\w])(?:GmbH|AG|KG|OHG|GbR|SE|mbH|e\.\s?V\.|UG|Partner|"
                                 r"Partnerschaft|& Co)(?![\w])", rest)) \
                or "&" in text[max(0, woerter[i][0] - 3):woerter[i][0]]

        gruss_zeilen = self._unterschriftszeilen()
        # Namen in Wohn- und Nachbarschaftsangaben ("unseres Nachbarn Felsberger", "Bei Felsberger im 1. OG", "EG links
        # (Hackenschmied)") – dieselbe Regel wie die Erkennung (personenkontext)
        wohn_starts = {a for a, _ in personenkontext.wohn_kontext_namen(text)} if re.search(
            r"(?i)nachbar|mieter|eigentümer|bewohner|hausmeister|verwalter|\b(?:og|eg|dg|ug)\b|geschoss|stock|etage",
            text) else set()
        # Name hinter einer Berufsbezeichnung im Satz ("Der Glaser Eibl hat …") – dieselbe Regel wie die Erkennung
        wohn_starts |= {a for a, _ in personenkontext.beruf_kontext_namen(text, self.w.modul)} \
            if self.w.modul is not None else set()

        sach_zeilen: dict = {}
        marken_person: set = set()       # Marken an einem Ort für Personen ohne Sachbeleg: Verdacht (NP-03)
        # Personen in Organisations-Spalten ("beim Vater Rauschenbach", "Brandhuber" als Anbieter) – dieselbe Regel wie
        # die Erkennung (Nachprüfung NP-04)
        org_personen = {a for a, _ in personenkontext.personen_in_org_spalten(text, self.w.modul)} \
            if "\t" in text and self.w.modul is not None else set()
        # Markenkern eines Versicherers mit der Gestalt "Vorname Familienname" in einer Organisations-Spalte ("Adam
        # Riese" als Versicherer oder als Bürge): die Erkennung lässt ihn stehen, gemeldet wird er (Nachprüfung A, o12)
        if "\t" in text and self.w.modul is not None:
            for a, b in personenkontext.org_marken_in_personengestalt(text, self.w.modul):
                if not (self.ist_gesperrt(a, b) or self.ist_platzhalter_bei(a, b)):
                    self.neu(a, b, "Versicherer-Marke mit Vor- und Familienname in einer Organisations-Spalte "
                             "(Person?)", "name")

        def sachname(i) -> bool:
            """Steht das Wort in einer Marke, einem Modell oder einer Tierrasse der Wissensbasis ("Weber Genesis",
            "Junghans Max Bill", "Jack Russell Terrier"), vor einem Modellcode ("Böckmann TPV", "Rossini 540") oder in
            der Abstammung eines Tiers – dieselben Regeln wie die Erkennung (namen.py, personenkontext)?"""
            s, e = woerter[i][0], woerter[i][1]
            z = self.zeile(s)
            if z is None:
                return False
            if z.id not in sach_zeilen:
                sach_zeilen[z.id] = [(z.start + a, z.start + b) for a, b in
                                     personenkontext.sachnamen_stellen(self.zeilen_text(z), self.w.modul)]
            if any(a <= s and e <= b for a, b in sach_zeilen[z.id]):
                # genau eine Marke, ein Modell oder eine Rasse an einem Ort für Personen (Unterschriftsblock,
                # Personenspalte, Feld C.1.1): nur mit Sachbeleg in der Zelle eine Sache ("Neff", "Miele" als Fahrer).
                # Auf der Ausgabeseite verschieben Platzhalter die Zellen: die Spalte, den Unterschriftsblock und
                # ein Personen-Etikett links daneben (Formular in Spaltenblöcken) bestimmt die Lage auf der Seite
                # (spalte_person, Grußzeilen, etikett_davor), der Text nur ersatzweise
                genau = all(a == s and e == b for a, b in sach_zeilen[z.id] if a <= s and e <= b)
                person_ort = genau and (z.id in gruss_zeilen or spalte_person(i)
                                        or personenkontext.personenbeleg(text, s, self.w.modul)
                                        or personenkontext.person_im_satz(text, s)
                                        or self.etikett_davor(s, e, ("person",)) is not None)
                # an einem Ort für Personen zählt nur ein Sachwort direkt daneben ("Waschmaschine Miele"; "Krups
                # (Geschirrspüler)" in der Kundenspalte ist der Kunde) – im Satz hinter "laut" ("Laut Wallach ist der
                # Schaden …") ohne Sachwort in der Zeile ist die Marke wohl eine Person (Nachprüfung NP-03)
                laut = genau and not person_ort and personenkontext.PERSON_LAUT_DAVOR_RE.search(
                    text[max(z.start, s - 30):s]) is not None and not personenkontext.sachbeleg(text, s, e, self.w.modul)
                # die Sachspalte nach dem Text nur ohne Personenspalte nach der Lage: auf der Ausgabeseite stehen die
                # Platzhalter als eigene Zeilen, die Zellen einer Reihe rücken nach links ("VW Caddy ⇥⇥ Miele" unter
                # "Kennzeichen ⇥⇥ Fahrzeug ⇥⇥ Fahrer" läse "Miele" in der Spalte "Fahrzeug"; Probe kfz06)
                sach_spalte = personenkontext.sach_spalte(text, s) and not spalte_person(i)
                if not ((person_ort and not personenkontext.sachbeleg(text, s, e, self.w.modul, direkt=True)
                         and not sach_spalte and not personenkontext.org_zeile(text, s))
                        or laut):
                    return True
                marken_person.add(i)
            if personenkontext.modellcode_danach(text, e, self.w.wortgestalt, (woerter[i][2],)):
                return True                             # nicht vor Datum, Jahr, Betrag, Telefonnummer
            return personenkontext.tierangabe(text, s)

        def unbekannter_vorname(j) -> bool:
            """Ein großgeschriebenes Wort ohne Eintrag in der Wissensbasis, das ein Vorname sein kann ("Kreszenz"):
            kein Allerwelts-, Berufs-, Orts-, Etikett- oder Funktionswort, keine Beugungsendung eines Adjektivs
            ("Erfahrene Bergsteiger", "Neuen Behälter"), keine Substantiv-Endung, kein zusammengesetztes Hauptwort."""
            w2 = woerter[j][2]
            vn2, nn2, vnm2, nnm2, aw2, tit2, allow2, part2 = arten[j]
            return (gross(j) and namenswort(j) and not (vn2 or nn2 or aw2 or tit2 or allow2 or part2)
                    and 4 <= len(w2) <= 14 and w2.isalpha() and not w2.isupper()
                    and w2.lower() not in _STOPPWOERTER and w2.lower() not in _ARTIKEL
                    and not kennungsformen.ist_funktionswort(w2)
                    and not re.search(r"(?:e|en|er|es|em)$", w2)
                    and not _NOMEN_ENDUNG.search(w2) and not self.w.frage("ist_beruf", w2)
                    and not self.w.frage("ist_ort", w2) and not self.w.ist_etikett(w2) and not self._kompositum(w2))

        def marke_im_wort(w) -> bool:
            """Ist das Wort oder ein Teil davon eine Marke ("Mercedes-Benz" hinter "Typ" im Unfallbericht) oder eine
            Abkürzung ("OP-Schutz" im Tarif "Hund OP-Schutz")? Dann ist es kein Familienname nach Gestalt."""
            teile = [t for t in w.split("-") if t]
            if len(teile) > 1 and any(len(t) < 3 or t.isupper() for t in teile):
                return True
            for t in [w] + teile:
                if t.lower() in _MARKEN:
                    return True
                try:
                    if self.w.modul.index("sachnamen").finde(t):
                        return True
                except Exception:  # pragma: no cover - Wissensbasis beschädigt
                    return True
            return False

        def artikel_davor(i) -> bool:
            """Steht direkt davor ein Artikel oder Begleiter ("Die Scheibe", "eine Weber-Grillstation")? Dann ist das
            großgeschriebene Wort ein Substantiv (Befund 66)."""
            if artikel[i] is None:
                artikel[i] = i > 0 and direkt(i, i - 1) and woerter[i - 1][2].lower() in _ARTIKEL
            return artikel[i]

        def ortszusatz(i) -> bool:
            """Zusatz eines Ortsnamens hinter "/" ("Fürstenberg/Havel", "[PLZ ORT]/Havel", "Frankfurt/Oder")?"""
            s = woerter[i][0]
            if s < 1 or text[s - 1] != "/":
                return False
            if self.ist_platzhalter_bei(max(0, s - 3), s - 1) or \
                    self.neben_platzhalter(s - 1, s, _ANSCHRIFT_PLATZHALTER_RE) is not None:
                return True
            davor = re.search(r"([^\W\d_][\w\-]*)/$", text[max(0, s - 40):s])
            return bool(davor) and (self.w.frage("ist_ort", davor.group(1))
                                    or bool(re.search(r"\d{5}[ \t]+" + re.escape(davor.group(1)) + "/$",
                                                      text[max(0, s - 50):s])))

        def partei(i) -> bool:
            """Steht das Wort im Kurzrubrum direkt an "./." ("Kranzbühler ./. Felsberger")?"""
            s, e = woerter[i][0], woerter[i][1]
            return bool(re.search(r"\./\.[ \t]*$", text[max(0, s - 6):s])
                        or re.match(r"[ \t]*(?:,[ \t]*[^\W\d_][\w\-]*[ \t]*)?\./\.", text[e:e + 40]))

        def organisation(i) -> bool:
            """Steht das Wort in einer Tabellenspalte mit Organisations-Kopf ("Versicherer" über "Adam Riese",
            "Roland"; Befund 92) – dieselbe Regel wie die Erkennung (personenkontext.organisations_spalte)?"""
            return personenkontext.organisations_spalte(text, woerter[i][0])

        def name_amt(i) -> bool:
            """Steht hinter dem Wort ", <Amtsbezeichnung>" ("Eibl, JAng", "Kollmannsberger, JOSin")?"""
            m = re.match(r"[ \t]*,[ \t]*([A-Za-zÄÖÜäöü'’]{2,8})(?![\wäöüß])", text[woerter[i][1]:woerter[i][1] + 14])
            return bool(m) and sum(c.isupper() for c in m.group(1)) >= 2 and self.w.art(m.group(1))[5]

        def firmenname(i) -> bool:
            """Steht das Wort hinter einer Geschäftsbezeichnung – direkt oder über Namenszusätze ("Werkstatt Weiß",
            "Bäckerei Hofmeister", "Werkstatt von Arnim-Lübbenau") – und kann es ein Name sein: ein Name der
            Wissensbasis (auf OCR-Seiten auch klein gelesen: "Werkstatt weiß"), ein Doppelname oder ein unbekanntes
            großgeschriebenes Wort, das kein gewöhnliches Wort, Beruf, keine Organisation und keine Einheit ist
            ("Werkstatt Kamps", "Werkstatt Weiß-Lübbenau"; "Werkstatt Nord", "Pflegedienst Sonnenschein" nicht)?"""
            j = i - 1
            while j > 0 and direkt(j + 1, j) and woerter[j][2][:1].islower() and self.w.art(woerter[j][2])[7]:
                j -= 1                                  # Namenszusätze "von", "van der", "de"
            # Partnerschaft ("Waldherr & Partner", "Huber und Kollegen"): der Name steht vor dem Zusatz, auch ohne
            # Geschäftswort davor; Geschäftswörter auch als Zusammensetzung ("Steuerkanzlei Waldherr"; Abnahme 2 A2-15)
            partner = bool(_PARTNER_DAHINTER_RE.match(text, woerter[i][1]))
            if not partner and not (j >= 0 and direkt(j + 1, j) and (woerter[j][2].lower() in _GESCHAEFTE
                                                                       or woerter[j][2].lower().endswith(
                                                                           _GESCHAEFT_ENDUNGEN))):
                return False
            w = woerter[i][2]
            if w[:1].islower():
                if self._quelle(woerter[i][0]) == "text":
                    return False
                w = w[:1].upper() + w[1:]
                vn, nn, vnm, nnm, aw, tit, allow, part = self.w.art(w)
                return (vn or nn) and not (aw or tit or allow or part) and len(w) >= 3 \
                    and w.lower() not in _STOPPWOERTER        # klein gelesen: nur ein Name der Wissensbasis
            vn, nn, vnm, nnm, aw, tit, allow, part = self.w.art(w)
            if aw or tit or allow or part or len(w) < 3 or w.lower() in _STOPPWOERTER or w.isupper():
                return False
            if vn or nn or doppelname(i):
                return True
            return not (self._wort_harmlos(w) or _ORG_WORT_RE.search(w) or _RECHTSFORM_RE.fullmatch(w)
                        or self._strassenwort(i, woerter) or re.search(r"(?i)" + _STRASSEN_ENDUNG + r"$", w)
                        or self.w.frage("ist_ort", w) or _JURISTISCH_DANACH_RE.match(text, woerter[i][1]))

        etikett_spannen: dict = {}

        def im_etikett(i) -> bool:
            """Steht das Wort in einem mehrteiligen Feld-Etikett der Wissensbasis ("Given names", "Lieu de naissance",
            "Place of birth" auf einer Ausweiskopie, Befund 90)? Dann ist es ein Etikettwort, kein Eigenname."""
            s, e = woerter[i][0], woerter[i][1]
            z = self.zeile(s)
            if z is None:
                return False
            spannen = etikett_spannen.get(z.id)
            if spannen is None:
                spannen = []
                zeile = self.zeilen_text(z)
                for art in ("person", "datum_geburt", "adresse", "kontakt", "kennung", "vertragsdaten"):
                    index = self.w.index(art)
                    try:
                        treffer = index.finde(zeile) if index is not None else []
                    except Exception:
                        treffer = []
                    spannen += [(z.start + v.start, z.start + v.ende) for v in treffer if " " in v.text.strip()]
                etikett_spannen[z.id] = spannen
            return any(a <= s and e <= b for a, b in spannen)

        for i, (s, e, w, k) in enumerate(woerter):
            if firmenname(i) and namenswort(i) and not (self.ist_gesperrt(s, e) or self.ist_platzhalter_bei(s, e)):
                self.neu(s, e, "Name in einer Firmenbezeichnung", "name")
                continue
            zusammen = _ZUSAMMEN_RE.fullmatch(w) if self._quelle(s) != "text" else None
            if zusammen and not self.ist_gesperrt(s, e) and all(
                    (a[0] or a[1]) and not (a[4] or a[5] or a[6]) for a in map(self.w.art, zusammen.groups())):
                self.neu(s, e, "Namen ohne Leerzeichen gelesen", "name")    # OCR: "LukasKrause"
                continue
            if self._amt_objekt_ungeschwaerzt(text, stuecke, k, s, e, w):
                # lesbares Wort direkt hinter Anrede + Amt (die Erkennung lässt dort gewöhnliche Wörter mit
                # Objekt-Zusammenhang stehen, A7U-05): immer gemeldet, auch wenn die Regeln unten es als Stopp-,
                # Kalender- oder Personenwort übergehen (Nachbesserung 10, GP-P02/GP-L05)
                self.neu(s, e, "Wort hinter Anrede und Amt (Name oder Sache)", "name")
                continue
            if not gross(i) or not namenswort(i) or w.lower() in _STOPPWOERTER or _WOCHENTAGE_KURZ_RE.match(w):
                continue
            if self.ist_gesperrt(s, e) or self.ist_platzhalter_bei(s, e) \
                    or _platzhalter_bruchstueck(w, abschneiden=lambda: self._bruchstueck_lage(s, e)):
                continue
            if re.match(r"-\n[a-zäöüß]", text[e:e + 3]):
                continue                                # Silbentrennung am Zeilenende ("Versiche-" / "rer")
            vn, nn, vnm, nnm, aw, tit, allow, part = arten[i]
            if tit or part:
                continue
            if s in org_personen and not allow:
                self.neu(s, e, "Name in einer Organisations-Spalte (Personenhinweis)", "name")
                continue
            verb_davor = artikel_davor(i) and _VERB_ARTIKEL_DAVOR_RE.search(text, max(0, s - 90), s)
            # "Der Saugroboter beschädigte die Stehlampe.": das Wort ist das Objekt des Verbs – für die Regeln der
            # Abnahme 4 (AB4-12, unten) kein Beleg einer Person; die älteren Regeln (bekannter Familienname,
            # Namensgestalt) bleiben unverändert
            objekt = bool(verb_davor) and woerter[i - 1][2] == "die" and self._objekt_hinter_verb(verb_davor.start())
            verb_dahinter = artikel_davor(i) and _ARTIKEL_NAME_VERB_RE.match(text, e)
            if verb_dahinter and _SUBJEKT_VOR_PARTIZIP_RE.search(verb_dahinter.group(0)):
                # "Die Scheibe hat der Wimmer beschädigt.": Täter ist "der Wimmer" direkt vor dem Partizip, das Wort
                # davor ist das Objekt (Abnahme 4 AB4-12)
                verb_dahinter = None
            if artikel_davor(i) and not verb_dahinter and _HAT_ARTIKEL_DAVOR_RE.search(text, max(0, s - 20), s):
                verb_dahinter = _PARTIZIP_DIREKT_RE.match(text, e)     # "hat der Wimmer beschädigt"
            # "Der Lackner hat den Wagen gefahren.": am Satzanfang nur ein Familienname der Wissensbasis bzw. mit
            # Namensgestalt und ein Personen-Verb dahinter (Abnahme 2 V5)
            # auch die weibliche Form auf "-erin" eines Familiennamens ("Die Wimmerin hat angerufen.", "Die Moserin hat den
            # Wagen gefahren."; Abnahme 3 AB3-05) und ein unbekanntes Wort auf "-er" ("Der Mooshammer hat angerufen.";
            # Abnahme 3, Probe gen3) – nicht ein bekanntes Wort ("Der Vater", "Der Absender", "Der Fahrer")
            # mit einem Verb, das nur eine Person tut ("Der Kumpfl hat den Schaden gemeldet.", "Den Hinweis gab der
            # Pfnürl", "Der Koch hat angerufen."): auch ein unbekanntes Wort ohne "-er" und ein mehrdeutiger Familienname
            # (Abnahme 4 AB4-12) – mit Schadenverben nicht ("Der Hagel hat den Schaden verursacht.")
            tat_davor = artikel_davor(i) and _PERSONEN_TAT_DAVOR_RE.search(text, max(0, s - 60), s)
            person_tat = artikel_davor(i) and (_PERSONEN_TAT_RE.match(text, e) is not None or (
                tat_davor is not None and not (woerter[i - 1][2] == "die"
                                               and self._objekt_hinter_verb(tat_davor.start()))))
            verb_davor_tat = None if objekt else verb_davor
            schadentat = artikel_davor(i) and (verb_davor_tat or verb_dahinter)
            # fahren und rammen tut auch ein Fahrzeug ("Gefahren ist nach Angaben der Polizei der Wagen."): für ein
            # unbekanntes Wort ohne Namensgestalt zählen nur die übrigen Verben
            schadentat_wort = artikel_davor(i) and any(
                v and (not _BEWEGUNG_VERB_RE.search(v.group(0)) or _AKKUSATIV_OBJEKT_RE.search(v.group(0)))
                for v in (verb_davor_tat, verb_dahinter))
            # ein Tier, eine Marke oder ein Modell der Wissensbasis (sachnamen: "Der Hund beschädigte die Couch.",
            # "Die Katze hat den Vorhang beschädigt.") verursacht einen Schaden selbst – nur ein Verb, das nur eine
            # Person tut, macht daraus einen Namen
            sachnamen = self.w.index("sachnamen") if schadentat_wort else None
            if sachnamen is not None and sachnamen.finde(w) \
                    and not (self.w.frage("ist_nachname", w) or self.w.frage("ist_vorname", w)):
                schadentat_wort = False
            # ein Sach-Grundwort auf "-er" allein tut nichts, was nur eine Person tut ("Der Becher hat angerufen.")
            # – auch keine Schadentat, außer es ist ein Gegenstand, der keinen Unfall verursacht ("Der Becher hat den
            # Unfall verursacht."; Abnahme 4 AB4-12); Fahrzeuge und Maschinen ("Der Bagger hat die Leitung
            # beschädigt.") nur mit einem Verb, das nur eine Person tut
            sache_er = w.lower() in _ER_SACHE_ALLEIN and (
                person_tat or (schadentat_wort and w.lower() not in _ER_FAHRZEUG_ALLEIN))
            # die weibliche Form eines solchen Grundworts ("die Becherin") ist keine Sache: ein Familienname
            sache_in = w.lower().endswith("in") and w.lower()[:-2] in _ER_SACHE_ALLEIN \
                and (person_tat or schadentat or verb_davor or verb_dahinter)
            # ein Geräte- oder Tier-Grundwort allein ("Der Toaster verursachte den Küchenbrand.") ist nur mit einem
            # Schaden, den ein Gerät oder Tier selbst anrichtet, eine Sache – sonst ein möglicher Familienname
            # (gemeldet; Abnahme 5 A5-02)
            geraet_frei = (w.lower() in _ER_GERAET_ALLEIN or w.lower() in _GERAET_E_ALLEIN) and not person_tat \
                and bool(schadentat) \
                and self._satz_hat(s, e, _GERAET_SCHADEN_RE)
            sachwort = _sachwort_er(w) or geraet_frei
            # Nachbesserung 10, Runde 1 (Tor T1, Satz G „geraet_subjekt“): ein Geräte-Kompositum ("Heizlüfter",
            # "Wasserkocher") mit "der"/"die" als Täter eines Verbs, das nur eine Person tut ("Der Wasserkocher hat
            # angerufen.", "Der Heizlüfter hat den Schaden gemeldet."; wie AB4-12 für "Der Becher"), oder eines
            # Schadenverbs mit einem Geräteschaden im Satz ("Der Heizlüfter verursachte den Kurzschluss."; wie A7-09 für
            # das Grundwort allein): Gerät oder Name (Spitz-, Haus- oder Familienname)? gemeldet, nie geschwärzt (P2).
            # Rücknahme der Freigabe AB4U-04 für diese Sätze (0230782 meldete sie). Nicht: Rollen ("Spaziergänger",
            # "Zahlungsempfänger"), das Objekt ("Den Heizlüfter hat …", "beschädigte die Kaffeemaschine"), hinter einer
            # Präposition ("Mit dem Wasserkocher …"), ohne Tat ("Der Heizlüfter war eingeschaltet."), ein Schadenverb
            # ohne Geräteschaden ("Der Gabelstapler beschädigte das Hochregal."; AB4U-04 bleibt)
            if artikel_davor(i) and woerter[i - 1][2] in ("der", "die", "Der", "Die") and not objekt \
                    and personenkontext.geraete_kompositum(w) and not w.casefold().endswith(_ER_ROLLE_GRUNDWORT) \
                    and (person_tat or (schadentat_wort and self._satz_hat(s, e, _GERAET_SCHADEN_RE))) \
                    and _PRAEP_VOR_ARTIKEL_RE.search(text, max(0, woerter[i - 1][0] - 12), woerter[i - 1][0]) is None:
                self.neu(s, e, "Familienname mit Artikel (zugleich Gerät oder Tier?)", "name")
                continue
            if geraet_frei:
                # Nachbesserung 9 (Abnahme 7 A7-09): ein Geräte- oder Tier-Grundwort allein mit einem Geräteschaden ist
                # nicht sicher eine Sache – auch ein Familienname ("Der Mixer hat den Kabelbrand verursacht.", "Der
                # Zünder verursachte den Kurzschluss.", "Der Mäher hat den Kurzschluss verursacht."): gemeldet, nie
                # still (P2: Gerät oder Familienname; vorher frei außer den Namen der Wissensbasis)
                self.neu(s, e, "Familienname mit Artikel (zugleich Gerät oder Tier?)", "name")
                continue
            familienname = artikel_davor(i) and not (vn or aw or allow) and (
                nn and not nnm or personenkontext.namensgestalt(w, self.w.modul) and not sachwort)
            # Präposition vor dem Artikel ("für die Bodenplatte beschädigte der Bagger"): das Wort ist nicht der
            # Satzgegenstand des Verbs dahinter – die Regeln mit Artikel und Verb gelten nicht (AB5U-09)
            praep = artikel_davor(i) and _PRAEP_VOR_ARTIKEL_RE.search(text, max(0, woerter[i - 1][0] - 12),
                                                                        woerter[i - 1][0]) is not None \
                and not verb_davor
            unbekannt_wort = not (vn or aw or allow) and len(w) >= 4 and w.isalpha() and not w.isupper() \
                and (sache_er or (not sachwort and not self._rollen_kompositum(w))) \
                and not _NOMEN_ENDUNG.search(w) \
                and not any(self.w.frage(f, w) for f in ("ist_beruf", "ist_ort", "ist_anrede_titel")) \
                and not self.w.ist_etikett(w) and not personenkontext.PERSONENWORT_DAVOR_RE.search(w + " ") \
                and not self._kompositum(w)
            unbekannt = unbekannt_wort and not praep
            # Nachbesserung 9 (Abnahme 7 A7-15): auch ein unbekanntes Wort ohne Namensendung ("Laut dem Pfanzelt hat …",
            # "Mit dem Kolat war …", "Neben dem Waltig parkte …") – kein Wort der Wissensbasis, kein Kompositum aus
            # bekannten Teilen, keine Substantiv-Endung, kein Ereigniswort des geschlossenen Wortschatzes ("nach dem
            # Unwetter"): ein möglicher Familienname (P2: gemeldet; 5efcc0c meldete einen Teil davon). Kehrseite: auch
            # unbekannte Sachwörter ("für die Bodenplatte") werden gemeldet – nie geschwärzt
            praep_unbekannt = unbekannt_wort and not nn and not self._wort_harmlos(w) \
                and w.casefold() not in personenkontext.HOF_EREIGNIS_FREI \
                and not re.match(r"[ \t]+(?:des|eines)[ \t]+[A-ZÄÖÜ]", text[e:e + 16])   # "für den Beruf des Bäckers"
            if praep and not (vn or aw or allow) and (
                    familienname
                    or (unbekannt_wort and not nn and not self._wort_harmlos(w)
                        and (_MUNDART_NAME_RE.search(w) is not None or self._name_auf_er(w)))
                    or praep_unbekannt
                    or (w.endswith("erin") and self._name_auf_er(w))):
                # Nachbesserung 8 (Abnahme 6 A6-04): hinter Präposition + Artikel ist das Wort nicht der Satzgegenstand
                # ("Neben der Kreuzl saß der Fahrer.", "Laut dem Pfnürl hat …", "Wegen dem Tremml kam …") – ein Wort
                # mit der Gestalt eines Familiennamens (Wissensbasis, Namensendung, mundartlich "-l", unbekannt auf
                # "-er"/"-erin") bleibt aber ein möglicher Name: gemeldet (P2); ein gewöhnliches oder zusammengesetztes
                # Wort nicht ("für die Bodenplatte beschädigte der Bagger")
                self.neu(s, e, "möglicher Familienname hinter Präposition und Artikel", "name")
                continue
            # ein Allerweltswort mit Artikel und einem Verb, das nur eine Person tut ("Der Wasser hat den Schaden
            # gemeldet."; Abnahme 5 A5-05): Alltagswort oder Familienname – gemeldet (P2); nicht ein Wort mit
            # Substantiv-Endung, eine Organisation oder Rolle
            # nur mit einem Artikel im Nominativ ("Den Schaden meldete der …": "den" ist das Objekt) und kein Rollen- oder
            # Etikettwort ("Der Teilnehmer hat angerufen.", "der Versicherungsnehmer"; Abnahme 3 AB3-05, N4)
            # Nachbesserung 8 (Abnahme 6 A6-10): auch mit einem Verb des Lenkens ("Am Steuer saß der Wasser.") und mit
            # einem Schadenverb, wenn der Artikel nicht zum sächlichen Ereigniswort passt ("Den Zaun rammte der Wasser.",
            # "Der Wasser hat den Zaun beschädigt." – nicht "Den Zaun hat der Sturm beschädigt.")
            steuer_tat = artikel_davor(i) and (_STEUER_TAT_DAVOR_RE.search(text, max(0, s - 40), s) is not None
                                               or _STEUER_TAT_DAHINTER_RE.match(text, e) is not None)
            neutrum_falsch = bool(schadentat) and w.casefold() in _NEUTRUM_EREIGNIS
            aw_person = aw and not allow and (person_tat or steuer_tat or neutrum_falsch) and w.isalpha() \
                and not _NOMEN_ENDUNG.search(w) \
                and woerter[i - 1][2] in ("der", "die", "Der", "Die") \
                and not personenkontext.org_gestalt(w) and not personenkontext.PERSONENWORT_DAVOR_RE.search(w + " ") \
                and not _sachwort_er(w) and not self._rollen_kompositum(w) and not self.w.ist_etikett(w) \
                and not any(self.w.frage(f, w) for f in ("ist_beruf", "ist_ort", "ist_anrede_titel"))
            # Nachbesserung 9 (Abnahme 7 A7-08): die Ausnahme "Einrichtung als Satzgegenstand" der Nachbesserung 8 (ein
            # Endungsmuster ohne Wort- und Genusprüfung) gab Familiennamen still frei ("Der Lapp hat angerufen.", "Die
            # Happ hat den Schaden gemeldet.", "Der Bahn hat angerufen.") – zurückgenommen: gemeldet wie auf 6c0c464
            if not praep and (
                    sache_in or aw_person
                    or (unbekannt and not nn and (person_tat or (schadentat_wort and not self._wort_harmlos(w))))
                    or (nnm and not aw and (person_tat or (schadentat and self.w.frage("ist_beruf", w))))):
                self.neu(s, e, "Familienname mit Artikel (mundartlich)", "name")
                continue
            satzanfang = artikel_davor(i) and woerter[i - 1][2] in ("Der", "Die") and verb_dahinter \
                and (familienname or (not (vn or aw or allow) and not geraet_frei and self._name_auf_er(w)))
            if artikel_davor(i) and not praep and (woerter[i - 1][2] in ("der", "die") or satzanfang) \
                    and not (vn or aw or allow) \
                    and (familienname or ((verb_davor or verb_dahinter) and not geraet_frei and self._name_auf_er(w))) \
                    and (verb_dahinter or verb_davor):
                # "war der Brandstetter am Steuer", "wie die Wimmer sagte": ein Familienname mit Artikel (mundartlich;
                # Nachprüfung LK-14) – nicht "die Scheibe ist gesprungen" (kein Satzteil einer Person dahinter)
                self.neu(s, e, "Familienname mit Artikel (mundartlich)", "name")
                continue
            if _ORG_ENDWORT.search(w) or self._strassenwort(i, woerter):
                continue
            platzhalter = self.neben_platzhalter(s, e, _PERSONEN_PLATZHALTER_RE) is not None
            titel = titel_davor(i)
            etikett = etikett_kontext(i)
            links_vorname = (direkt(i, i - 1) and vorname_stark(i - 1)
                             and not (i >= 2 and direkt(i - 1, i - 2) and woerter[i - 2][2].lower() in _MARKEN))
            rechts_nachname = direkt(i, i + 1) and nachname_stark(i + 1) and vn
            komma_paar = ((direkt(i, i + 1, komma=True) and "," in luecke(i, i + 1) and vorname_stark(i + 1) and nn)
                          or (direkt(i, i - 1, komma=True) and "," in luecke(i, i - 1)
                              and nachname_stark(i - 1) and vn))
            z_wort = self.zeile(s)
            # im Unterschriftsblock gilt ein Wort nur als Kompositum, wenn sein Grundwort bekannt ist – nicht ein
            # Allerweltswort vor einem unbekannten Rest ("Regenhardt", "Wasserthal": Familiennamen; Abnahme 5 AB5U-04)
            gruss = (z_wort is not None and z_wort.id in gruss_zeilen and not w.isupper()
                     and not self._org_zeile(z_wort) and not self._wort_harmlos(w, nur_grundwort=True)
                     # Organisationseinheit unter dem Gruß ("Kundenservice Traunstein"; Abnahme 2 A2-06) – ein
                     # bekannter Name daneben bleibt ein Unterzeichner; ein unbekanntes Wort neben dem
                     # Organisationswort ("Agentur Moik", "Team Holzwohner") ist Firma oder Familienname und wird
                     # gemeldet (Abnahme 4 AB4-09) – nur das Organisationswort selbst und ein Ort nicht
                     and not (not (vn or nn) and personenkontext.ORG_EINHEIT_RE.search(self.zeilen_text(z_wort))
                              and (personenkontext.ORG_EINHEIT_RE.fullmatch(w) or self.w.frage("ist_ort", w)
                                   or self.w.frage("ist_allerweltswort", w))))
            geboren = geburtsname(i)
            rolle = s in wohn_starts or partei(i) or name_amt(i)
            # ein Name der Wissensbasis direkt hinter "laut"/"gemäß" ("laut Vorwerk war der Keller trocken"): die Quelle
            # einer Aussage, meist eine Person (Abnahme 2, widerlegt-3) – nur für mehrdeutige Namen, die sonst
            # ohne Kontext bleiben
            laut = ((vn or nn) and not aw and personenkontext.PERSON_LAUT_DAVOR_RE.search(
                text[max(text.rfind("\n", max(0, s - 30), s) + 1, s - 30, 0):s]) is not None)
            kontext = (titel or platzhalter or etikett or links_vorname or rechts_nachname or komma_paar or gruss
                       or geboren or rolle or laut)
            if personenkontext.tierangabe(text, s) or (personenkontext.medizinisch(w, text, s, self.w.modul,
                                                                                    self.w.fachwort_medizin(w))
                                                       and not titel):
                continue                                # "Abstammung: v. Gribaldi", "Baker-Zyste", "Morbus Scheuermann"
            if sachname(i) and not (titel or etikett):
                continue                                # "Gasgrill Weber Genesis", "Böckmann TPV", "Jack Russell"
            if i in marken_person and not (vn or nn) and not allow and len(w) >= 3:
                # eine Marke, die hier wie ein Familienname steht ("Laut Wallach ist …", Kundenspalte "Krups
                # (Geschirrspüler)", unter "Gruß"): verortet melden (Nachprüfung NP-03)
                self.neu(s, e, "Marke oder Familienname im Personenkontext", "name")
                continue
            if artikel_davor(i) and not titel and self.w.frage("ist_beruf", w):
                continue                                # "Der Glaser [PERSON C] hat …": Beruf, kein Name
            if platzhalter and not (vn or nn or titel) and self.w.frage("ist_beruf", w) \
                    and ("-" not in w or self.w.frage("ist_beruf", w.rsplit("-", 1)[1])) \
                    and self.platzhalter_rechts(s, e, self.neben_platzhalter(s, e, _PERSONEN_PLATZHALTER_RE)):
                # "Monteur [PERSON A] kam …": Beruf vor dem Namen, kein Name – nicht ein Doppelname mit einem
                # Berufsteil vorn ("[PERSON A] Bauer-Hinterseer hat angerufen."; Abnahme 4 AB4-14)
                continue
            if not (titel or platzhalter or etikett or rolle) and (vn or nn) and organisation(i):
                continue                                # "Adam Riese", "Versicherer" ⏎ "Roland": ein Versicherer
            if vorname_stark(i) or nachname_stark(i) or doppelname(i):
                stark_kontext = titel or platzhalter or links_vorname
                if not (stark_kontext or etikett or rolle) and (artikel_davor(i) or ortszusatz(i)):
                    continue                            # "Die Scheibe ist gesprungen", "Fürstenberg/Havel"
                marke_davor = i > 0 and direkt(i, i - 1) and woerter[i - 1][2].lower() in _MARKEN
                marke_davor = marke_davor or (k > 0 and stuecke[k - 1][2] in ("St.", "Sankt", "Hl.")
                                              and not titel_davor(i))  # "Krankenhaus St. Ansgar"
                if (allow or firma_danach(i) or w.lower() in _MARKEN or marke_davor) and not stark_kontext:
                    continue
                if w.isupper() and len(w) <= 4 and not (kontext or spalte_person(i)):
                    continue                            # kurze Versalwörter ("BEER") nur mit Kontext
                if vorname_stark(i):
                    grund = "Vorname aus der Wissensbasis"
                elif nachname_stark(i):
                    grund = "Nachname aus der Wissensbasis"
                else:
                    grund = "Doppelname mit Namen aus der Wissensbasis"
                self.neu(s, e, grund, "name")
                continue
            if geboren and not aw and not allow and len(w) >= 3:
                # direkt hinter "geb." ein namenartiges Wort (geburtsname: kein Funktionswort, Sachwort, Datum, keine
                # Großstadt): auch ein Ort ("geb. Linz"), ein kurzes Versalwort ("GEB. LINZ") oder ein Herkunftsname
                self.neu(s, e, "möglicher Geburtsname (hinter »geb.«)", "name")
                continue
            if not kontext and (vn or nn or not aw) and len(w) >= 4 and not allow and spalte_person(i):
                kontext = etikett = True                # Tabellenspalte "Vorname", "Name", "Kunde"
            if len(w) < 2 or (w.isupper() and len(w) <= 3 and not kontext) or w.lower() in _ANREDE_ZUSATZ:
                continue
            if im_etikett(i):
                continue                                # "Vornamen / Given names / Prénoms": Etikett, kein Name
            if (vn or nn) and kontext and not allow and not self.w.ist_etikett(w) \
                    and not text[e:e + 2].lstrip(")").startswith(":"):
                self.neu(s, e, "mehrdeutiger Name im Personenkontext", "name")    # nicht "Größe:", "Alt:" (Etikett)
                continue
            if links_vorname and not allow and (w.lower() in _KALENDERWOERTER or not aw) \
                    and not _NOMEN_ENDUNG.search(w) and not self.w.ist_etikett(w):
                self.neu(s, e, "Name direkt hinter einem Vornamen", "name")
                continue
            # ein Familienname nach seiner Gestalt direkt hinter einem unbekannten großgeschriebenen Wort ("Kreszenz
            # Moosbichler aus Inzell hat angerufen", "Grüße aus Inzell von Kreszenz Moosbichler"): Vor- und
            # Familienname, auch wenn der Vorname nicht in der Wissensbasis steht (Abnahme 2 V6)
            if not (vn or nn or aw or allow) and i > 0 and direkt(i, i - 1) \
                    and personenkontext.namensgestalt(w, self.w.modul) and not _sachwort_er(w) \
                    and not marke_im_wort(w) \
                    and unbekannter_vorname(i - 1) and not self.w.ist_etikett(w) and not firma_danach(i) \
                    and not text[e:e + 2].lstrip(")").startswith(":"):
                self.neu(woerter[i - 1][0], woerter[i - 1][1], "Vorname vor einem Familiennamen (nach Gestalt)", "name")
                self.neu(s, e, "Familienname nach Gestalt hinter einem Vornamen", "name")
                continue
            # auch hinter Anrede + Titel, Amtsbezeichnung, Beruf oder Personenwort ("Herrn Notar Bescheid gegeben":
            # die Erkennung schwärzt dort ein Objekt vor einem Partizip nicht – gemeldet; Nachbesserung 8, A6-10)
            amt_davor = k > 1 and stuecke[k - 2][2] in ("Herr", "Herrn", "Frau") \
                and re.fullmatch(r"[ ]{1,2}", text[stuecke[k - 2][1]:stuecke[k - 1][0]] or "x") is not None \
                and (self.w.frage("ist_beruf", stuecke[k - 1][2]) or self.w.frage("ist_anrede_titel", stuecke[k - 1][2])
                     or personenkontext.ist_personenwort(stuecke[k - 1][2]))
            if aw and not allow and k > 0 and (stuecke[k - 1][2] in ("Herr", "Herrn", "Frau") or amt_davor) \
                    and re.fullmatch(r"[ ]{1,2}", text[stuecke[k - 1][1]:s] or "x") \
                    and not self.w.frage("ist_beruf", w) and not personenkontext.PERSONENWORT_DAVOR_RE.search(w + " ") \
                    and not text[e:e + 2].lstrip(")").startswith(":") and not self._ueber_zeilen(s, e):
                # ein Allerweltswort direkt hinter "Herr"/"Frau" ("Fahrzeug gehört Herrn Halter"): als Familienname
                # gemeldet – die Erkennung schwärzt dort nur Namen (Abnahme 4 AB4-13); nicht ein am Zeilenende
                # getrenntes Wort ("Herr Versiche-" ⏎ "rer hat geschrieben.": Silbentrennung eines gewöhnlichen Worts)
                self.neu(s, e, "Familienname hinter Herr/Frau (zugleich gewöhnliches Wort)", "name")
                continue
            if aw or allow or len(w) < 4 or _NOMEN_ENDUNG.search(w) or self.w.ist_etikett(w) or firma_danach(i) \
                    or w.casefold() in kennungsformen.KEIN_NAMENSWERT:
                continue                                # "Geburtsname: Entfällt": ein leeres Feld
            # vor ":" ein Etikett – außer direkt hinter einem Personenwort mit einer Aussage dahinter ("Nachbar Sonne:
            # kein Schaden"; Nachbesserung 8, Abnahme 6: dort schwärzte fbd)
            aussage = k > 0 and personenkontext.ist_personenwort(stuecke[k - 1][2]) \
                and re.fullmatch(r"[ ]{1,2}", text[stuecke[k - 1][1]:s] or "x") is not None \
                and personenkontext.aussage_hinter_doppelpunkt(text, e, w)
            if (w.isupper() and len(w) < 5) or (text[e:e + 2].lstrip(")").startswith(":") and not aussage) \
                    or self._kompositum(w, nur_grundwort=bool(titel or platzhalter or etikett or rolle or gruss)):
                continue                                # OCR-Bruchstück, Etikett ("(Selbstständige):"), Kompositum
            if aussage:
                self.neu(s, e, "möglicher Name hinter einem Personenwort (vor einer Aussage)", "name")
                continue
            if re.search(r"(?i)" + _STRASSEN_ENDUNG + r"$", w):
                continue                                # "Hauptstr" – Anschrift, nicht Name
            ocr_wort = self._quelle(s) != "text"
            # die Länge eines Doppelnamens je Teil ("Bauer-Hinterseer"; Abnahme 4 AB4-14)
            teil_laenge = max(len(t) for t in w.split("-"))
            if ocr_wort and not (5 <= len(w) and teil_laenge <= 14):
                continue                                # OCR-Bruchstücke ("Fran", "Versicherurigsnehmer")
            # Vorab-Nachbesserung N11 (V-E): auf Zeilen der Texterkennung zählen Etikett und Rolle sonst nicht (dort
            # liest die OCR viele Bruchstücke) – ein Versalwort, das kein bekanntes Wort ist, hinter einem Rollen- oder
            # Personenwort bzw. Etikett ist aber ein Name in Versalien („Zeuge KINDL hat …“, „Kunde PFANZELT“): gemeldet,
            # nie geschwärzt (auf der Textebene meldet dieselbe Regel ihn schon über etikett/rolle)
            versal_rolle = ocr_wort and w.isupper() and (
                etikett or rolle or personenkontext.PERSONENWORT_DAVOR_RE.search(text, max(0, s - 30), s) is not None) \
                and not self._versalwort_bekannt(w)
            if titel or (platzhalter and teil_laenge <= 14) or (etikett and not ocr_wort) or (rolle and not ocr_wort) \
                    or versal_rolle:
                self.neu(s, e, "unbekannter Eigenname im Personenkontext", "name")
            elif geboren:
                self.neu(s, e, "möglicher Geburtsname (hinter »geb.«)", "name")
            elif gruss and teil_laenge <= 14:
                self.neu(s, e, "möglicher Name im Unterschriftsblock", "name")

    def _unterschriftszeilen(self) -> set:
        """IDs der Zeilen eines Unterschriftsblocks: bis zu GRUSS_ZEILEN Zeilen unter einer Grußformel (Leserichtung,
        höchstens UNTERSCHRIFT_ZEILEN Zeilenhöhen tiefer, waagerecht im Bereich der Formel, kein Fließtext) – dort
        steht der Name der Unterzeichnenden."""
        if "gruss" in self._org:
            return self._org["gruss"]
        aus: set = set()
        zeilen = []
        for z in self.m.zeilen:
            inhalt = self.zeilen_text(z)
            if z.rect is not None and inhalt.strip():
                zeilen.append((self.lese_rect(z.rect, self._herkunft(z)), z, inhalt, self._herkunft(z)))
        for r, z, inhalt, herkunft in zeilen:
            if not ist_grussformel(inhalt) or (len(inhalt.split()) > 6
                                               and not personenkontext.GRUSS_ZEILE_RE.match(inhalt)):
                continue                                # Gruß mit Herkunft bis sechs Wörter (Abnahme 2 V6)
            h = max(r.height, 8.0)
            darunter = sorted((t for t in zeilen if t[3] == herkunft and t[1].id != z.id and t[0].y0 >= r.y1 - 0.3 * h
                               and t[0].y0 <= r.y1 + UNTERSCHRIFT_ZEILEN * h and t[0].x0 >= r.x0 - 15
                               and t[0].x0 <= r.x0 + UNTERSCHRIFT_BREITE), key=lambda t: t[0].y0)
            for t in darunter[:GRUSS_ZEILEN]:
                if _ist_fliesstext(t[2]):
                    break
                aus.add(t[1].id)
        self._org["gruss"] = aus
        return aus

    def _name_auf_er(self, w: str) -> bool:
        """Kann ein unbekanntes Wort direkt hinter "saß der", "lenkte die" … ein Familienname sein, auch ohne die
        Endungen von namensgestalt ("Hinterstoißer", "Wimmer"; Abnahme N5): großgeschrieben, ab fünf Buchstaben, auf
        "-er" – kein Allerwelts-, Berufs-, Orts- oder Etikettwort und kein Rollenwort nach _sachwort_er ("Beifahrer",
        "Fahrer", "Anwohner", "Gutachter" bleiben frei) oder aus einem gewöhnlichen Wort und einem Rollen-Grundwort
        ("Unfallfahrer", "Fahrradfahrer"). Ein Wort aus einem unbekannten Bestimmungswort und einem Rollen-Grundwort
        ("Kirchhelfer", "Leitgeber", "Brunnfahrer") kann ein Familienname sein und wird gemeldet (dritte Abnahme,
        Grundsatz: im Zweifel melden), auch wenn es ein seltenes Rollenwort ist ("Hausbesitzer"). Auch die
        mundartliche weibliche Form auf "-erin" ("die Hinterstoißerin"), wenn weder sie noch die Grundform ein
        bekanntes Wort ist ("Fahrerin", "Beifahrerin" bleiben frei). Nur für die Meldung, nicht zum Schwärzen."""
        if len(w) >= 7 and w.endswith("erin") and w[:1].isupper() and w.isalpha() and not w.isupper():
            grund = w[:-2]
            return (self._name_auf_er(grund) or (personenkontext.namensgestalt(grund, self.w.modul)
                                                 and not _sachwort_er(grund))) and not any(
                self.w.frage(f, w) for f in ("ist_allerweltswort", "ist_beruf", "ist_ort", "ist_vorname",
                                             "ist_allowlist", "ist_anrede_titel"))
        if len(w) < 5 or not w[:1].isupper() or w.isupper() or not w.endswith("er") or not w.isalpha():
            return False
        if _sachwort_er(w) or self._rollen_kompositum(w):
            return False                                # "fuhr der Fahrer", "rief der Anwohner", "der Unfallfahrer"
        if any(self.w.frage(f, w) for f in ("ist_allerweltswort", "ist_beruf", "ist_ort", "ist_vorname",
                                             "ist_allowlist", "ist_anrede_titel", "ist_mehrdeutig")):
            return False                                # auch ein mehrdeutiger Nachname ("saß der Winter")
        try:
            from . import wissen as wissen_modul
            return not any(wissen_modul.index(f"etiketten_{art}").eintrag_fuer(w) is not None
                           for art in wissen_modul.ETIKETTEN_ARTEN)
        except Exception:  # pragma: no cover - Wissensbasis fehlt
            return False

    def _rollen_kompositum(self, w: str) -> bool:
        """Ein Wort aus einem gewöhnlichen Wort der Wissensbasis und dem Grundwort eines Rollen-, Fahrzeug- oder
        Gerätewortes auf "-er" ("Unfallfahrer", "Fahrradfahrer", "Grundstücksbesitzer") ist ein Rollenwort; mit einem
        unbekannten Bestimmungswort ("Kirchhelfer", "Brunnfahrer") kann es ein Familienname sein."""
        k = w.lower()
        for endung in _ER_SACHWORT_ENDUNGEN:
            if k.endswith(endung) and len(w) - len(endung) >= 3:
                bestimmung = w[:len(w) - len(endung)]
                if self.w.frage("ist_allerweltswort", bestimmung[:1].upper() + bestimmung[1:]):
                    return True
        return False

    def _strassenwort(self, i, woerter) -> bool:
        """Wort ist Teil eines Straßennamens ("Theodor-Heuss-Ring", "Goethe Straße")."""
        s, e, w = woerter[i][:3]
        if "-" in w and re.search(r"(?i)" + _STRASSEN_ENDUNG + r"$", w):
            return True
        if i + 1 < len(woerter):
            ns, ne, nw = woerter[i + 1][:3]
            if ns - e <= 2 and re.fullmatch(r"(?i)" + _STRASSEN_ENDUNG + r"\.?", nw):
                return True
        return False

    # Reste neben Platzhaltern
    def _reste_neben_platzhaltern(self):
        """Ein Wort direkt neben einem Personen- oder Anschrift-Platzhalter, das kein gewöhnliches Wort ist
        ("Untere [ADRESSE]", "[PLZ ORT] Trier"): ein vergessener Teil des geschwärzten Werts."""
        text = self.text
        if not self.platzhalter and not self.schwaerzungen:
            return
        # Feldcodes einer Zulassungsbescheinigung Teil I ("C.1.3  [ADRESSE]") sind Etiketten, kein Rest (Befund 32)
        zb1 = personenkontext.zb1_seite(text)
        for ps, pe in self.platzhalter:                # "[PLZ ORT]OPf." – ohne Leerzeichen angehängt
            if not (_ANSCHRIFT_PLATZHALTER_RE.match(text[ps:pe]) or _PERSONEN_PLATZHALTER_RE.match(text[ps:pe])):
                continue
            nach = re.match(r"[\w.'\-]*\w", text[pe:pe + 30])
            if nach and nach.group(0)[:1].isalnum():
                self.neu(pe, pe + nach.end(), "Rest neben Platzhalter", "rest")
            vor = re.search(r"\w[\w.'\-]*$", text[max(0, ps - 30):ps])
            if vor and ps > 0 and text[ps - 1].isalnum():
                self.neu(ps - len(vor.group(0)), ps, "Rest neben Platzhalter", "rest")
        for m in re.finditer(r"\S+", text):
            s, e = m.start(), m.end()
            roh = m.group(0)
            kern = roh.strip("()[]{},;:\"'„“”‚‘’«»|")
            if not kern or self.ist_gesperrt(s, e) \
                    or _platzhalter_bruchstueck(roh, abschneiden=lambda: self._bruchstueck_lage(s, e)) \
                    or (zb1 and personenkontext.ZB1_FELDCODE_RE.fullmatch(kern)):
                continue
            s += roh.find(kern)
            e = s + len(kern)
            if sum(c.isalnum() for c in kern) >= 3 and _ziffern(kern) \
                    and self._quelle(s) == "text" and self.an_schwaerzung(s, e):
                if not self._betrag_oder_datum(kern):    # "1.714,85" in der Nachbarspalte ist kein abgeschnittener Wert
                    self.neu(s, e, "Rest direkt an einer Schwärzung (Wert abgeschnitten?)", "rest")
                continue
            nachbar = self.neben_platzhalter(s, e, _ANSCHRIFT_PLATZHALTER_RE)
            if nachbar is None:
                continue
            ps, pe = nachbar
            rechts = s >= pe or (s > ps and self.box(s, e) is not None)
            vor_stueck = text[max(0, m.start() - 4):m.start()]
            nach_stueck = text[m.end():m.end() + 4]
            if re.search(r"[·|•/]", vor_stueck + nach_stueck):
                continue                                # "Innere Medizin · [ADRESSE]" – anderer Eintrag
            ocr_wort = self._quelle(s) != "text"
            if ocr_wort:
                # ein OCR-Wort steht im Seitentext hinter dem Text der Platzhalter (Textebene zuerst): links oder rechts
                # nach der Lage auf der Seite (Abnahme 5 A5-15: „72070 [ORT]“ auf einem Fax galt als rechts)
                rechts = not self.platzhalter_rechts(s, e, nachbar)
            if kern.isdigit():
                if len(kern) <= 4 and rechts and not ocr_wort:
                    self.neu(s, e, "Rest neben Platzhalter", "rest")   # Hausnummer
                elif 4 <= len(kern) <= 5 and not rechts:
                    # Postleitzahl links neben dem geschwärzten Ort, auch auf einem Scan ("72070 [PLZ ORT]" auf einem
                    # Fax, die Handschrift der Postleitzahl las die Erkennung nicht; Abnahme 5 A5-15)
                    self.neu(s, e, "Postleitzahl neben einem geschwärzten Ort", "rest")
                continue
            if ocr_wort and not rechts and 4 <= len(kern) <= 6 and kern.isalnum() \
                    and sum(c.isdigit() for c in kern) >= 2:
                # eine verlesene Postleitzahl links neben dem geschwärzten Ort: Länge einer Postleitzahl, mindestens
                # zwei Ziffern ("F2O7O [ORT]" – handschriftlich „72070“ auf einem Fax; Abnahme 5 A5-15)
                self.neu(s, e, "Postleitzahl neben einem geschwärzten Ort", "rest")
                continue
            wort = kern.rstrip(".")
            if len(wort) < 2 or _ocr_unsinn(wort) or wort.lower() in _STOPPWOERTER:
                continue
            if not wort[:1].isupper():
                # Ortszusatz rechts vom Ort: "[PLZ ORT] i.d.OPf.", "a.M."
                if "." in kern and len(kern) <= 10 and text[ps:pe].startswith("[PLZ"):
                    self.neu(s, e, "Rest neben Platzhalter", "rest")
                continue
            if len(wort) < 3 or kern.endswith("."):
                continue
            vn, nn, vnm, nnm, aw, tit, allow, part = self.w.art(wort)
            if aw or tit or allow or part or self.w.ist_etikett(wort) or _NOMEN_ENDUNG.search(wort):
                continue
            if re.fullmatch(r"(?i)" + _STRASSEN_ENDUNG + r"\.?", wort) or self.org_kontext(s):
                continue
            if not (vn or nn) and self._wort_harmlos(wort):
                continue                                # "Fachärztin für Allgemeinmedizin · [ADRESSE]"
            if ocr_wort and not (vn or nn) and (len(wort) < 4 or wort.isupper() or self._kompositum(wort)):
                continue                                # OCR-Bruchstück ("Dau", "MIRD", "Unfallherg")
            self.neu(s, e, "Rest neben Platzhalter", "rest")

    def _betrag_oder_datum(self, kern: str) -> bool:
        """Ist das Stück vollständig ein Betrag, ein Prozentsatz oder ein (mögliches) Datum – Tag bis 31 und Monat
        bis 12 oder Monat/Jahr? "12.34.5678" an einer Schwärzung ist kein Datum, sondern ein abgeschnittener Wert."""
        if _BETRAG_RE.fullmatch(kern) or _PROZENT_RE.fullmatch(kern) or _MONAT_JAHR_RE.fullmatch(kern):
            return True
        m = _DATUMSFORM_TMJ_RE.fullmatch(kern)
        if m and int(m.group(1)) <= 31 and 1 <= int(m.group(2)) <= 12:
            return True
        for regex, art in _DATUM_RES:
            m = regex.fullmatch(kern)
            if m and self._datum(m, art) is not None:
                return True
        return False

    def lesung_harmlos(self, s: int, e: int, lese_hoehe: float, uebliche_hoehe: float, fliesstext=False,
                       lese_breite=None, hohe_kaesten=True) -> bool:
        """Macht die OCR-Lesung eines Worts (Textstelle s:e) seine Tinte unverdächtig? Für Unterschriftsblöcke und
        Personenangaben auf Scans: Nein, wenn der Wortkasten nicht zum gelesenen Text passt – viel breiter als die
        Zeichen (lese_breite: ein Zug, als "Med" oder "az" gelesen; das gilt auch für bekannte und kleingeschriebene
        Lesungen) oder viel höher als die übliche Schrift (ein Unterschriftszug, als "Wort" gelesen, oder ein Wort,
        dessen Kasten einen Zug darüber mit einschließt: "Mandant" unter dem durchkreuzten Namen; bekannte Wörter
        nur, wenn hohe_kaesten – eine Seite, auf der hohe Wortkästen üblich sind, Fax mit halber senkrechter
        Auflösung) –, wenn die Lesung Bruchstück oder Buchstabensalat ist oder wenn das Wort ein Name sein kann
        (großgeschriebener Name der Wissensbasis, auch mehrdeutig; unbekanntes großgeschriebenes Wort) – an dieser
        Stelle steht eine Person.
        Ja für Platzhalter, NIE-Liste, abgewählte Stellen, Kürzel und Zeichen von Firmen- und Kanzleizeilen ("&",
        "Co.", "LL.M."), Wörter mit Ziffern (die prüfen die Textregeln), kleingeschriebene Wörter, Fließtext und
        Grußformel (fliesstext=True: die Textregeln prüfen ihn mit Namenslisten und Kontext), Firmenzeilen,
        "i. A."/"i. V.", Wörter einer Berufsangabe der Wissensbasis ("Facharzt für Innere Medizin"), häufige
        Wörter, Titel, Partikel, Etiketten, Berufe, Organisationseinheiten ("Hauptagentur Nord"), Hauptwörter,
        auch gebeugt ("Rechtsanwälte"); zusammengesetzte Wörter, wenn jeder Teil harmlos ist ("Kundenservice-Team")
        oder der letzte Teil ein gewöhnliches Hauptwort und keiner ein Name ist ("Kfz-Schaden")."""
        if self.ist_gesperrt(s, e):
            return True
        roh = self.text[s:e].strip()
        kern = roh.strip("()[]{},;:.!?\"'„“”‚‘’«»|/\\-–")
        if not kern:
            return False
        if lese_breite is not None and lese_breite > LESUNG_BREITE_MAX * len(roh) * max(lese_hoehe, uebliche_hoehe):
            return False                                # der Kasten passt nicht zum Text: ein Zug, kein Wort
        hoch = lese_hoehe > WORT_HOEHE_MAX * uebliche_hoehe
        if not hoch and _kuerzel(kern):
            return True                                 # "&", "Co.", "LL.M." (Firmen-, Kanzlei-, Praxiszeilen)
        kern = kern.strip("&+")
        teile = [t for t in re.split(r"[-/&+.]", kern) if t]
        if hoch:
            # viel höher als die Schrift: ein als "Wort" gelesener Unterschriftszug ("Dee") oder ein Wort samt Zug – es
            # sei denn, hohe Kästen sind auf der Seite üblich und die Lesung ist ein bekanntes Wort (Fax mit halber
            # senkrechter Auflösung: hohe Wortkästen um gewöhnliche Wörter)
            return (hohe_kaesten and sum(c.isalnum() for c in kern) >= 2 and bool(teile)
                    and all(t.isalpha() and self._bekanntes_wort(t) for t in teile))
        z = self.zeile(s)
        if sum(c.isalnum() for c in kern) < 2:
            return z is not None and self._auftragskuerzel(z, s, e)    # "i. A.", "i. V."
        if any(c.isdigit() for c in kern):
            return True
        if z is not None and self._org_zeile(z):
            return True                                 # Firmenzeile ("Donau Leben AG", "… VVaG")
        if _ocr_unsinn(kern) or not kern[:1].isalpha():
            return False
        buchstaben = [c.lower() for c in kern if c.isalpha()]
        if len(buchstaben) >= 3 and not any(c in "aeiouyäöüéèáàóíú" for c in buchstaben):
            return False                                # Buchstabensalat ("Dzrk")
        if kern[:1].islower() or fliesstext:
            return True
        if z is not None and self._in_berufsangabe(z, s, e):
            return True                                 # "Facharzt für Innere Medizin", "Fachärztin für HNO-…"
        teile = [t for t in teile if sum(c.isalpha() for c in t) >= 2] or teile
        if all(self._wort_harmlos(t) for t in teile):
            return True
        # zusammengesetzt mit Bindestrich: der letzte Teil trägt die Bedeutung ("Kfz-Schaden",
        # "Hals-Nasen-Ohren-Heilkunde") – harmlos, wenn er ein gewöhnliches Hauptwort und kein Teil ein Name ist
        return (len(teile) >= 2 and self._wort_harmlos(teile[-1])
                and not any(any(self.w.art(t)[:4]) for t in teile))

    def _auftragskuerzel(self, z, s: int, e: int) -> bool:
        """Gehört das Einzelzeichen an s:e zu "i. A.", "i. V.", "ppa.", "gez." seiner Zeile?"""
        zeile = self.zeilen_text(z)
        pos = s - z.start
        return any(t.start() <= pos < t.end() for t in _AUFTRAG_RE.finditer(zeile))

    def _in_berufsangabe(self, z, s: int, e: int) -> bool:
        """Liegt die Stelle in einer mehrteiligen Berufsangabe der Wissensbasis auf ihrer Zeile ("Facharzt für Innere
        Medizin", "Fachanwältin für Versicherungsrecht")? Einteilige Berufe prüft _wort_harmlos (viele sind auch
        Familiennamen)."""
        schluessel = ("beruf", z.id)
        treffer = self._org.get(schluessel)
        if treffer is None:
            index = self.w.index("berufe")
            try:
                treffer = [(v.start, v.ende) for v in index.finde(self.zeilen_text(z))
                           if len(re.findall(r"[^\W\d_]+", v.text)) >= 2] if index is not None else []
            except Exception:
                treffer = []
            self._org[schluessel] = treffer
        a, b = s - z.start, e - z.start
        return any(ts <= a and b <= te for ts, te in treffer)

    def _bekanntes_wort(self, wort: str) -> bool:
        """Wort der festen Listen – Funktions-, Gruß- und Kalenderwort, Anrede, Titel, akademischer Grad, häufiges
        Wort, Partikel, Allowlist, Etikett – und kein Name der Wissensbasis."""
        klein = wort.lower().rstrip(".")
        if (klein in _STOPPWOERTER or klein in _KALENDERWOERTER or klein in _ANREDEN or klein in _ANREDE_ZUSATZ
                or klein in _AKADEMISCH or klein in _TITEL_KURZ or klein in _GRUSS_WOERTER):
            return True
        vn, nn, vnm, nnm, aw, tit, allow, part = self.w.art(wort)
        if (vn or nn) and not tit:
            return False                                # Name der Wissensbasis – hier steht eine Person
        return bool(tit or part or aw or allow or self.w.ist_etikett(wort))

    def _versalwort_bekannt(self, w: str) -> bool:
        """Ist das Versalwort ("UNFALL", "VERTRIEB", "POLIZEI") in gewöhnlicher Schreibweise ein bekanntes Wort – feste
        Listen, harmloses Wort (Beruf, Organisationseinheit, Hauptwort-Endung, Zusammensetzung) oder ein Wort des
        Wortschatzes des Sprachmodells? Für V-E (Versalwort der Texterkennung hinter einer Rolle); ein Name der
        Wissensbasis meldet die Selbstkontrolle schon über die Regeln davor. Ein seltenes Wort außerhalb des Wortschatzes
        („Fahrer ANGESCHNALLT“) bleibt unbekannt – dann eine Meldung zu viel, nie eine Schwärzung."""
        titel = w[:1] + w[1:].lower()
        if self._bekanntes_wort(titel) or self._wort_harmlos(titel):
            return True
        try:
            from .detektoren import wissen_kontext
            return any(wissen_kontext._wortschatz_rang(form) is not None for form in (titel, titel.lower()))
        except Exception:  # pragma: no cover - Sprachmodell fehlt: nur die Wissensbasis
            return False

    def _satz_hat(self, s: int, e: int, muster) -> bool:
        """Steht muster im Satz um text[s:e] (bis zum Satzende bzw. Zeilenumbruch, höchstens 160 Zeichen weit)?"""
        text = self.text
        # ohne Satzzeichen im Fenster beginnt der Satz am Fensteranfang, nicht am Textanfang (Laufzeit)
        a = max(max(text.rfind(c, max(0, s - 160), s) for c in ".!?;\n") + 1, s - 160, 0)
        hinten = re.search(r"[.!?;\n]", text[e:e + 160])
        return muster.search(text, a, e + (hinten.start() if hinten else min(160, len(text) - e))) is not None

    def _objekt_hinter_verb(self, verb_start: int) -> bool:
        """Steht vor dem Verb bei verb_start am Satz- bzw. Zeilenanfang ein Subjekt im Nominativ (_SUBJEKT_VORFELD_RE:
        "Der Saugroboter", "Der neue Hund des Nachbarn", "Er")? Dann ist "die X" hinter dem Verb sein Objekt."""
        anfang = max(self.text.rfind(c, 0, verb_start) for c in ".!?;:\n") + 1
        vorfeld = self.text[anfang:verb_start].lstrip(" \t\"„“»«")
        return bool(vorfeld) and _SUBJEKT_VORFELD_RE.fullmatch(vorfeld) is not None

    def _wort_harmlos(self, wort: str, nur_grundwort: bool = False) -> bool:
        """Einzelwort ohne Ziffern: kein möglicher Name (siehe lesung_harmlos)? Bekanntes Wort, sonst – wenn es kein
        Name der Wissensbasis ist – kleingeschrieben, Hauptwort-Endung, Beruf oder Wort einer Berufsangabe ("Leiter",
        "Medizin"), Organisationseinheit ("Hauptagentur", "Süd"), gebeugte Form eines solchen Worts
        ("Rechtsanwälte") oder zusammengesetztes Hauptwort."""
        if self._bekanntes_wort(wort):
            return True
        if any(self.w.art(wort)[:2]):
            return False
        if wort[:1].islower() or _NOMEN_ENDUNG.search(wort) or self._kompositum(wort, nur_grundwort):
            return True
        klein = wort.lower()
        berufe = self.w.berufswoerter()
        if klein in berufe or klein in _EINHEITEN:
            return True
        if any(len(g) >= 4 and (g.lower() in berufe or g.lower() in _EINHEITEN) for g in _grundformen(wort)):
            return True                                 # gebeugt: "Rechtsanwälte", "Agenturen"
        # Kompositum mit Beruf oder Organisationseinheit als letztem Glied ("Allgemeinmedizin", "Generalagentur") –
        # nicht, wenn dieses Glied selbst ein Name sein kann ("Hof|meister")
        for i in range(3, len(klein) - 4):
            kopf = klein[i:]
            if (kopf in berufe or kopf in _EINHEITEN) and not any(self.w.art(kopf.capitalize())[:4]):
                return True
        return False

    def _kompositum(self, w: str, nur_grundwort: bool = False) -> bool:
        """Zusammengesetztes Hauptwort ("Bestandsliste", "Maklerbüro", "Unfallhergang")? Geprüft werden Grund- und
        Bestimmungswörter bis 30 Zeichen – auf einem sehr langen Wort ("Ab-Ab-…", 2 000 Zeichen) sonst je Trennstelle
        ein Nachschlagen über das ganze Wort (quadratisch, Laufzeit L3). nur_grundwort (Personenrahmen: Gruß, Titel,
        Etikett, Rolle): nur ein bekanntes Grundwort zählt, nicht ein bekanntes Bestimmungswort vor einem unbekannten
        Rest (Abnahme 5 AB5U-04)."""
        teil = 30
        for i in range(max(3, len(w) - teil), len(w) - 3):
            rest = w[i:]
            if rest[0].isupper():
                continue
            kandidat = rest[0].upper() + rest[1:]
            if self.w.art(kandidat)[4] or self.w.ist_etikett(kandidat):
                return True
        # ein Allerweltswort als Bestimmungswort vor einem unbekannten Rest: nicht bei der Gestalt eines Familiennamens
        # ("Regensburger", "Wasserbauer", "Regenauer": keine Komposita gewöhnlicher Wörter; Abnahme 5 AB5U-04)
        if nur_grundwort or personenkontext.namensgestalt(w, self.w.modul) or _NAME_GRUNDWORT_RE.search(w):
            return False
        for i in range(4, min(len(w) - 2, teil + 1)):
            if (self.w.art(w[:i])[4] and i >= 5) or self.w.ist_etikett(w[:i]):
                return True
        return False


# ----------------------------------------------------------------------
# Kandidaten -> Verdacht
# ----------------------------------------------------------------------
_RANG = {"form": 0, "feld": 1, "kontakt": 2, "datum": 3, "name": 4, "anschrift": 5, "kennung": 6, "etikett": 7,
         "rest": 8}


def _zusammenfassen(pruefung: _Seitenpruefung) -> list:
    """Gesperrte Kandidaten verwerfen, überlappende/direkt benachbarte derselben Zeile zusammenfassen; Grund ist
    der des längsten Kandidaten (bei Gleichstand der spezifischere)."""
    text = pruefung.text
    kandidaten = []
    for k in pruefung.kandidaten:
        s, e = k.start, k.ende
        while s < e and (text[s].isspace() or text[s] in ",;:"):
            s += 1
        while e > s and (text[e - 1].isspace() or text[e - 1] in ",;:"):
            e -= 1
        if e <= s or pruefung.ist_gesperrt(s, e):
            continue
        kandidaten.append(_Kandidat(s, e, k.grund, k.art))
    kandidaten.sort(key=lambda k: (k.start, -k.ende))
    gruppen: list = []
    for k in kandidaten:
        if gruppen:
            g = gruppen[-1]
            luecke = text[g["ende"]:k.start] if k.start > g["ende"] else ""
            if k.start < g["ende"] or luecke in ("", " ", "-"):
                g["ende"] = max(g["ende"], k.ende)
                g["kandidaten"].append(k)
                continue
        gruppen.append({"start": k.start, "ende": k.ende, "kandidaten": [k]})
    aus = []
    for g in gruppen:
        bester = min(g["kandidaten"], key=lambda k: (-(k.ende - k.start), _RANG.get(k.art, 9)))
        aus.append((g["start"], g["ende"], bester.grund))
    return aus


def _rechtecke(m, start: int, ende: int) -> list:
    aus = []
    try:
        for teil in m.rechtecke(start, ende):
            r = fitz.Rect(teil[0])
            if r.is_empty:
                r = fitz.Rect(teil[1])
            if not r.is_empty:
                aus.append(r)
    except Exception:
        pass
    return aus


def _merkmalswert(wert: str) -> bool:
    """Ist der Feldwert ein Merkmal aus der geschlossenen Liste _MERKMALE (Familienstand, Geschlecht – sie bleiben laut
    Handbuch stehen)? Sonst ist ein nicht geschwärzter Feldwert Verdacht – auch klein getippt: ein Name
    ("frank", "koch", "max müller"), ein Ort ("köln", "bad homburg"), eine Straße ("lindenweg"), eine
    Staatsangehörigkeit ("polnisch"), eine Konfession ("römisch-katholisch") oder eine Gesundheitsangabe
    ("hiv-positiv") weisen auf eine Person hin, und die Erkennung bietet klein getippte Werte oft gar nicht an."""
    return re.sub(r"\s+", " ", wert.strip().strip(".,;:").lower()) in _MERKMALE


def _felder_pruefen(pruefung: _Seitenpruefung, felder) -> None:
    """Formularfelder des Originals: steht in der Ausgabe im Feldrechteck noch lesbarer Text (kein Platzhalter),
    wurde der Feldwert nicht geschwärzt."""
    m = pruefung.m
    text = m.text
    for feld in felder or ():
        try:
            rect = fitz.Rect(feld["rect"] if isinstance(feld, dict) else feld.rect)
            if isinstance(feld, dict):
                name = feld.get("etikett") or feld.get("name") or ""
            else:
                name = getattr(feld, "etikett", "") or getattr(feld, "name", "") or ""
        except Exception:
            continue
        innen = fitz.Rect(rect.x0 - 1, rect.y0 - 1, rect.x1 + 1, rect.y1 + 1)
        positionen = []
        for i, g in enumerate(m.abbildung):
            if g < 0 or text[i].isspace():
                continue
            r = m.zeichen[g].rect
            if innen.contains(fitz.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)):
                positionen.append(i)
        if not positionen:
            continue
        s, e = min(positionen), max(positionen) + 1
        wert = text[s:e]
        if sum(c.isalnum() for c in wert) < 2 or pruefung.ist_platzhalter_bei(s, e) or pruefung.ist_gesperrt(s, e):
            continue
        if pruefung._etikett_in(name, ("vertragsdaten",)) or wert.strip().lower() in ("ja", "nein", "x", "off", "on"):
            continue
        if all(t.lower().rstrip(".") in _ANREDEN for t in wert.split()):
            continue                                  # "Herr", "Frau" – Anrede
        if _merkmalswert(wert):
            continue                                  # "ledig", "verheiratet", "männlich": Merkmal ohne Personenbezug
        anzeige = re.sub(r"\s+", " ", str(name)).strip(" :")[:40] or "ohne Namen"
        pruefung.neu(s, e, f"Formularfeld »{anzeige}« nicht geschwärzt", "feld")


def _seite_pruefen(m, wissen: _Wissen, platzhalter=(), nie=(), abgewaehlt=(), profil="hoch", felder=(),
                   schwaerzungen=(), scan_seite=None, ausrichtung=None, aktive=None, kammfelder=(),
                   personen_schwaerzungen=(), textmodell=False, organe_frei=True) -> list:
    """Alle Regeln einer Seite. scan_seite: die PDF-Seite einer Scan-Seite (OCR der ganzen Seite) – dann zusätzlich
    die Tinte in Unterschriftsblöcken und neben Personenangaben (_unterschrift_pruefen; deren Verdacht steht vorn)
    und gefüllte Kammfelder (_kammfelder_pruefen; kammfelder: die des Originals, falls bekannt);
    ausrichtung: (Winkel, Schräglage) der OCR-Wörter, falls bekannt (10-Tupel); personen_schwaerzungen: die
    Schwärzungsrechtecke, in denen die Kontroll-OCR einen verlesenen Personen-Platzhalter las; organe_frei=False: die
    Analyse hat Nr. 6 für das Dokument gesperrt (Kunde bzw. Immer-Liste in einer Organzeile, Abnahme 10 A10-L01) –
    dann bleibt auch der Verdacht in Organ-Aufzählungen."""
    pruefung = _Seitenpruefung(m, wissen, platzhalter, nie, abgewaehlt, profil, schwaerzungen, ausrichtung=ausrichtung,
                               aktive=aktive)
    pruefung.personen_schwaerzungen = [fitz.Rect(r) for r in personen_schwaerzungen or ()]
    pruefung.pruefen()
    _felder_pruefen(pruefung, felder)
    aus = [Verdacht(m.nr, s, e, m.text[s:e], grund, _rechtecke(m, s, e)) for s, e, grund in _zusammenfassen(pruefung)]
    organe = (personenkontext.organ_spannen(m.text, seite=m, textmodell=textmodell)
              if organe_frei and personenkontext.ORGAN_ETIKETT_RE.search(m.text) else [])
    if organe:
        # Entscheidung des Maklers vom 27.11. (Nr. 6): Namen von Vorstand, Aufsichtsrat und Geschäftsführung in den
        # Pflichtangaben eines Unternehmens bleiben lesbar – kein Verdacht (die Analyse bietet sie abgewählt an). Nur
        # Stellen ohne Ziffern ganz in einer engen Organ-Aufzählung (Fuß-/Kopfzone, Pflichtangabe daneben; Nachbesserung
        # 10), deren Familienname nicht auch sonst auf der Seite steht – und nur auf der Textebene: in Zeilen der
        # Texterkennung gibt die Analyse keinen Organnamen frei (V-T6-01), dort bleibt der Verdacht (Abnahme 10).
        aus = [v for v in aus if not (v.start >= 0 and not any(ch.isdigit() for ch in v.text)
                                      and any(a <= v.start and v.ende <= b for a, b in organe)
                                      and all(pruefung._quelle(i) == "text" for i in range(v.start, v.ende))
                                      and not _organ_name_sonst(m.text, v.text, organe))]
    if scan_seite is not None:
        aus = _unterschrift_pruefen(scan_seite, m, schwaerzungen, pruefung, aus, ausrichtung) + aus
        frei: list = []
        kamm = _kammfelder_pruefen(scan_seite, m, schwaerzungen, pruefung, aus, kammfelder, frei)
        if frei:
            # Inhalt eines Kammfelds mit Feldnamen ohne Personenbezug und Wert in dessen Form ("Antragsdatum" mit
            # einem Datum der letzten 30 Jahre, "Kilometerstand" mit einer Zahl): sicheres Gegenindiz – die
            # Textregeln melden dort keine "Ziffernfolge"
            aus = [v for v in aus if not _im_freien_kammfeld(v, frei)]
        aus = kamm + aus
    return aus


# Anschrift direkt hinter einer Person – Personen-Platzhalter, Name hinter Anrede oder Rolle, „wohnhaft“/„privat“ – im
# selben Abschnitt der Zeile: auch in einem Organisationsbereich ein Verdacht („Geschäftsführer: [PERSON A], Lindenallee
# 3, 80331 München“; die Erkennung bietet sie dort nur als Firmenanschrift an; Nachbesserung 10, GP-V03)
_PERSON_VOR_ANSCHRIFT_RE = re.compile(r"(?:\[(?:PERSON|P|FAMILIE|F|NAME|NAMEN)\b[^\]\n]{0,20}\]|[A-ZÄÖÜ][\wäöüß'’\-]*\.?"
                                      r"(?:[ \t]+[A-ZÄÖÜ][\wäöüß'’\-]*\.?){0,3})[ \t]*,[ \t]*$")
_ROLLE_VOR_PERSON_RE = re.compile(r"(?i)(?<![\wäöüß])(?:herrn?|frau|hr\.|fr\.|vorstand\w*|vorsitzende[rn]?|"
                                  r"aufsichtsrat\w*|geschäftsführ\w*|inhaber\w*|prokurist\w*|gesellschafter\w*|"
                                  r"ansprechpartner\w*|bevollmächtigt\w*)(?![\wäöüß])")
# Rolle bzw. Anrede mit Doppelpunkt oder Personen-Platzhalter am Ende des Texts vor dem Komma einer Anschrift (der Name
# dazwischen ist geschwärzt)
_ROLLE_DAVOR_ENDE_RE = re.compile(r"(?i)(?:\[[^\]\n]{1,30}\]|(?<![\wäöüß])(?:herrn?|frau|hr\.|fr\.|vorstand\w*|"
                                  r"vorsitzende[rn]?|aufsichtsrat\w*|geschäftsführ\w*|inhaber\w*|prokurist\w*|"
                                  r"gesellschafter\w*|ansprechpartner\w*|bevollmächtigt\w*)(?:[ \t]*\([^)\n]{0,20}\))?"
                                  r"[ \t]*:?)$")
_PRIVAT_VOR_ANSCHRIFT_RE = re.compile(r"(?i)(?<![\wäöüß])(?:wohnhaft|wohnt|wohnend|privat(?:anschrift|adresse|wohnung)?|"
                                      r"wohnsitz|wohnanschrift|meldeanschrift|heimanschrift)(?![\wäöüß])")


def _person_vor_anschrift(text: str, zeilen_anfang: int, pos: int) -> bool:
    """Steht im Abschnitt der Zeile vor pos (ab dem letzten ·, |, ; oder Tabulator) „wohnhaft“/„privat“ oder direkt
    davor, durch Komma getrennt, eine Person: ein Personen-Platzhalter oder ein Name hinter Anrede bzw. Rolle – auch
    ein geschwärzter Name, dessen Platzhalter nicht in der Zeile steht ("Geschäftsführer: ⇥⇥, Lindenallee 3" in der
    Ausgabe, auf Scans "Geschäftsführer: , Lindenallee 3")?"""
    vorher = text[zeilen_anfang:pos]
    teile = re.split(r"[·|;\t]", vorher)
    abschnitt = teile[-1]
    if _PRIVAT_VOR_ANSCHRIFT_RE.search(abschnitt):
        return True
    # geschwärzter Name direkt vor der Anschrift: Rolle mit Doppelpunkt bzw. Platzhalter, dann nur noch ein Komma
    # oder nichts – auch über die Lücke des Platzhalters hinweg ("Geschäftsführer: ⇥⇥, Lindenallee 3",
    # "Geschäftsführer:⇥⇥Lindenallee 3", "Geschäftsführer: , Lindenallee 3")
    rest = re.sub(r"[ \t]*,[ \t]*$", "", abschnitt)
    kandidat = vorher[:len(vorher) - len(abschnitt)] if not rest.strip() and len(teile) >= 2 else rest
    kandidat = kandidat.rstrip("\t ·|;")
    if (rest != abschnitt or kandidat.endswith(":")) and _ROLLE_DAVOR_ENDE_RE.search(kandidat):
        return True
    m = _PERSON_VOR_ANSCHRIFT_RE.search(abschnitt)
    if not m:
        return False
    return m.group(0).startswith("[") or _ROLLE_VOR_PERSON_RE.search(abschnitt[:m.end()]) is not None


def _organ_name_sonst(text: str, wert: str, organe: list) -> bool:
    """Steht das letzte Wort (Familienname) einer Verdachtsstelle aus einer Organ-Aufzählung auch außerhalb der
    Organ-Aufzählungen auf der Seite (Kunde, Unterzeichner)? Dann bleibt der Verdacht."""
    woerter = re.findall(r"[^\W\d_]{2,}", wert or "")
    if not woerter:
        return False
    for t in re.finditer(rf"(?<![^\W\d_]){re.escape(woerter[-1])}(?![^\W\d_])", text, re.IGNORECASE):
        if not any(a <= t.start() and t.end() <= b for a, b in organe):
            return True
    return False


def _im_freien_kammfeld(v, frei: list) -> bool:
    """Liegt ein Verdacht der Textregeln (start >= 0) ganz in den Kästchen eines freien Kammfelds?"""
    if v.start < 0 or not v.rechtecke:
        return False
    for r in v.rechtecke:
        r = fitz.Rect(r)
        mx, my = (r.x0 + r.x1) / 2.0, (r.y0 + r.y1) / 2.0
        if not any(kammraster.im_feld(f, mx, my) for f in frei):
            return False
    return True


def pruefe_text(text: str, platzhalter=None, nie=None, wissen=None, profil: str = "hoch",
                abgewaehlt=None, aktive=None, organe: bool = True) -> list:
    """Restrisiko-Prüfung eines reinen Texts (eine Seite, Zeilen aus "\\n"; dieselben Zeichenregeln wie für
    PDF-Seiten: NBSP, weiche Trennstriche, Ligaturen). aktive: die gewählten Kategorien (None: die der Stufe);
    organe=False: Nr. 6 ist für das Dokument gesperrt (wie restrisiko_pruefen). Für Tests und Werkzeuge."""
    m = sm.dokument_aus_text(text or "").seiten[0]
    w = _Wissen(wissen if wissen is not None else _wissen_laden())
    return _seite_pruefen(m, w, platzhalter or (), nie or (), abgewaehlt or (), profil, aktive=aktive, textmodell=True,
                          organe_frei=organe)


# ----------------------------------------------------------------------
# Seitenmodell der Ausgabe (Textebene + OCR)
# ----------------------------------------------------------------------
def _ocr_woerter_holen(ocr, pfad, nr: int, clip=None, winkel=None) -> list:
    """OCR-Wörter so angefordert wie von der Selbstkontrolle (gleicher Schlüssel -> Treffer im Zwischenspeicher):
    vollständig über ergebnis() – 10-Tupel mit Ausrichtung und Schräglage, damit Seitenmodell und Tintenprüfung
    schräge Scans gerade rücken –, sonst über woerter() (5-Tupel)."""
    if ocr is None:
        return []
    woerter = None
    ergebnis = getattr(ocr, "ergebnis", None)
    if callable(ergebnis):
        try:
            woerter = (ergebnis(pfad, nr, OCR_DPI, clip=clip, winkel=winkel) or {}).get("woerter")
        except TypeError:
            woerter = None
    if woerter is None:
        try:
            if clip is not None:
                woerter, _ = ocr.woerter(pfad, nr, OCR_DPI, clip=clip)
            elif winkel is not None:
                woerter, _ = ocr.woerter(pfad, nr, OCR_DPI, winkel=winkel)
            else:
                woerter, _ = ocr.woerter(pfad, nr, OCR_DPI)
        except TypeError:
            woerter, _ = ocr.woerter(pfad, nr)
    return [tuple(w) for w in (woerter or []) if len(w) >= 5 and str(w[4]).strip()]


def _platzhalter_boxen(seite, nr: int, platzhalter) -> list:
    """Rechtecke der Platzhalter auf der Textebene einer Seite (die OCR liest sie mit – sie zählen nicht)."""
    m = sm.seite_aufbauen(seite, nr)
    if not m.text.strip():
        return []
    spannen = [(x.start(), x.end()) for x in _PLATZHALTER_RE.finditer(m.text)]
    for p in platzhalter or ():
        p = str(p or "").strip()
        i = m.text.find(p) if p else -1
        while i >= 0:
            spannen.append((i, i + len(p)))
            i = m.text.find(p, i + len(p))
    boxen = []
    for s, e in spannen:
        for teil in m.rechtecke(s, e):
            boxen.append(fitz.Rect(teil[1]) + (-1.5, -1.5, 1.5, 1.5))
    return boxen


def _schwaerzungsrechtecke(seite) -> list:
    """Graue Schwärzungsrechtecke der Ausgabe (Füllfarbe der Schwärzung) – die Lage geschwärzter Werte."""
    aus = []
    try:
        for d in seite.get_drawings():
            farbe = d.get("fill")
            if farbe and len(farbe) >= 3 and all(abs(c - f) < 0.02 for c, f in zip(farbe, FUELLFARBE)):
                r = fitz.Rect(d.get("rect"))
                if not r.is_empty and r.width < 0.95 * seite.rect.width:
                    aus.append(r)
    except Exception:
        pass
    return aus


# ----------------------------------------------------------------------
# Scan-Seiten: Tinte in Unterschriftsblöcken und neben Personenangaben
# ----------------------------------------------------------------------
_GRUSS_RE = re.compile(r"(?i)\bmit\s+(?:freundlichen|besten|herzlichen|lieben|vielen)\b|\b(?:freundliche|beste|viele|"
                       r"herzliche|liebe|schöne|sonnige|kollegiale)n?\s+gr[üu](?:ß|ss)e|\bhochachtungsvoll\b|\bmfg\b")
# Gruß mit Herkunft als ganze Zeile ("Grüße aus dem Allgäu", "Gruß vom Chiemsee"; Abnahme N6)
_GRUSS_AUS_ZEILE_RE = re.compile(r"(?i)^\s*(?:gru(?:ß|ss)|gr[üu](?:ß|ss)e)\s+(?:aus|von|vom|nach|in)"
                                 r"(?:\s+[^\W\d_][\w\-]*){1,6}\s*[,.!]?\s*$")
# Grußformeln für den unscharfen Vergleich mit OCR-Zeilen ("Mit freundlichen GrüBen", "Mlt freundllchen Grüßen")
_GRUSS_FORMELN = ("mit freundlichen grüßen", "mit freundlichem gruß", "freundliche grüße", "mit besten grüßen",
                  "beste grüße", "mit herzlichen grüßen", "herzliche grüße", "mit lieben grüßen", "liebe grüße",
                  "mit vielen grüßen", "viele grüße", "mit kollegialen grüßen", "mit freundlichen kollegialen grüßen",
                  "mit verbindlichen grüßen", "schöne grüße", "hochachtungsvoll", "mfg")
# Unterschriftsfeld: das Hauptwort ("Unterschrift", "Unterschriften", "(Unterschrift Versicherungsnehmer)", wie die OCR
# es liest: "Unterschrlft", "Unterschritt") – nicht das Verb ("bitte unterschreiben")
_UNTERSCHRIFT_ETIKETT_RE = re.compile(r"(?i)(?<![a-zäöüß])unter\s?schr[il1|!í][fſt]t?(?:en)?(?![a-zäöüß])")
GRUND_UNTERSCHRIFT = "Unterschrift/Name unter der Grußformel nicht lesbar – bitte ansehen"
GRUND_UNTERSCHRIFTSFELD = "Unterschrift/Name am Unterschriftsfeld nicht lesbar – bitte ansehen"
GRUND_PERSONENTINTE = "Schrift neben einer Personenangabe nicht verlässlich lesbar – bitte ansehen"
GRUND_BANKTINTE = "Schrift neben einer Bank- oder Kontoangabe nicht verlässlich lesbar – bitte ansehen"
# Handschrift neben einer geschwärzten Anschrift: die Postleitzahl links vor dem Ort, die Hausnummer rechts hinter
# der Straße ("72070 [ORT]" auf einem Fax, die Erkennung las die Ziffern nicht; Abnahme 5 A5-15)
GRUND_ANSCHRIFTTINTE = ("Schrift neben einer geschwärzten Anschrift nicht verlässlich lesbar (Postleitzahl, "
                        "Hausnummer?) – bitte ansehen")
GRUND_KENNUNGSTINTE = ("Schrift hinter einem Kennungs-Etikett (eVB, Transferticket, Kartenprüfnummer) nicht "
                       "verlässlich lesbar – bitte ansehen")
# Etikett einer Kennung, hinter dem ein Wert stehen sollte: Doppelpunkt (auch hinter einer Klammer: "Kartenprüfnummer
# (CVC):") oder das Etikett beendet seine Zeile ("eVB-Nummer (7-stellig)" – der Wert steht darunter)
_KENNUNG_DOPPELPUNKT_RE = re.compile(r"[ \t]*(?:\([^()\n]{0,40}\))?[ \t]*:")
_KENNUNG_ZEILENENDE_RE = re.compile(r"[ \t]*(?:\([^()\n]{0,40}\))?[ \t:]*$")
# Etiketten einer Bankverbindung mit Doppelpunkt (auch mit Zusatz in Klammern, wie die OCR sie liest: "Kreditinstitut
# (Name und BIC}:") – oder allein in ihrer Zelle, ein Formularfeld ("IBAN")
_BANK_ETIKETT_RE = re.compile(r"(?i)(?<![\w])(?:kreditinstitut|geldinstitut|name\s+der\s+bank|bankname|bank|iban|bic|"
                              r"swift(?:-code)?|kontonummer|konto-?nr\.?|kto\.?(?:-?nr\.?)?)"
                              r"(?:\s*[(\[{][^()\[\]{}]{0,40}[)\]}])?(?:\s*:|\s*(?=\t|$))")
UNTERSCHRIFT_ZEILEN = 6        # so viele Zeilenhöhen unter der Grußformel gehören zum Unterschriftsblock
UNTERSCHRIFT_BREITE = 300      # … ab 15 pt links der Grußformel so breit (pt, in Leserichtung)
TINTE_DPI = 72                 # Auflösung der Tintenprüfung (1 Pixel = 1 pt)
TINTE_DUNKEL = 110             # Grauwert, unter dem ein Pixel sicher Tinte ist (Kern eines Strichs) – gezählt wird …
TINTE_ABSTAND_PAPIER = 60      # … jedes Pixel, das um so viel dunkler ist als das Papier (Median der Seite), höchstens
TINTE_DUNKEL_MAX = 180         #     bis zu diesem Grauwert (graue Schwärzungsrechtecke 235 nie): dünne, blasse Striche
                               #     (Kugelschreiber) zählen so mit; eine Zelle braucht aber auch ein Kernpixel – der
                               #     helle Rand erklärter Wörter jenseits ihres OCR-Kastens zählt nicht
LINIE_DICKE = 4                # Rest einer geraden Linie (Unter-/Durchstreichung zwischen erklärten Wörtern): höchstens
LINIE_STEIGUNG = 0.09          # so viele Pixel stark, höchstens ~5° geneigt und gerade: die Schwerpunkte der Spalten
LINIE_ABWEICHUNG = 1.5         # weichen höchstens so viele Pixel von ihrer Ausgleichsgeraden ab (gemessen: Reste von
                               # Linien 0,0-1,1 Pixel, flache Unterschriftszüge 1,8-5,7 Pixel)
TINTE_ZELLE = 6                # Zellen (Pixel) für die Tintendichte
TINTE_MIN_PIXEL = 5            # nicht erklärte Tintenpixel, ab denen eine Zelle zählt
TINTE_MIN_ZELLEN = 4           # so viele zusammenhängende Zellen sind ein Verdacht (Punkte, Striche nicht)
LINIE_MIN_PIXEL = 40           # dunkle Läufe ab dieser Länge (waagerecht/senkrecht) sind Linien, keine Schrift
WORT_HOEHE_MAX = 1.8           # OCR-Wortkasten höher als 1,8 x die übliche Worthöhe: Unterschriftszug oder Wort samt
                               # Zug, keine verlässliche Lesung (außer auf Seiten mit vielen hohen Kästen – Fax mit
HOHE_KAESTEN_ANTEIL = 0.10     # halber senkrechter Auflösung: ab diesem Anteil hoher Kästen erklärt ein bekanntes Wort
                               # seinen hohen Kasten; gemessen: Fax-Seite 35 %, sonst unter 2 %)
LESUNG_BREITE_MAX = 1.25       # OCR-Wortkasten breiter als 1,25 x Schrifthöhe je gelesenes Zeichen (Schrifthöhe: eigene
                               # oder übliche, die größere): der Kasten passt nicht zum Text – ein Zug, als "Med" oder
                               # "az" gelesen (gemessen auf Scans: gedruckte Wörter bis 1,0, gelesene Züge ab 1,3)
ZUG_ZEILEN = 5.0               # Unterschriftszug zu einem geschwärzten Namen: höchstens so viele Zeilenhöhen darüber
ROLLE_ZEILEN = 4.5             # über einer Zeile aus Rollen ("Mandant", "Makler"): so viele Zeilenhöhen – Name, Linie
                               # und der Zug darüber (Generator: Oberkante des Zugs ~4,4 Rollenhöhen über der Rolle)
# Text einer Rolle: Buchstaben, Teile nur mit Trenner (" ", "/", "/-", "-") oder "(in)" – jede Wiederholung beginnt mit
# einem Trenner, sonst liefe der Ausdruck an langen Wörtern mit Komma am Ende exponentiell zurück
_ROLLE_RE = re.compile(r"[^\W\d_]+(?:(?: |/-?|-)\(?[^\W\d_]+\)?|\([^\W\d_]+\))*\.?")


def _falten_buchstaben(text: str) -> str:
    """Kleinbuchstaben a-z ohne Diakritika (ß -> ss) – für den unscharfen Vergleich von OCR-Zeilen."""
    t = unicodedata.normalize("NFKD", (text or "").replace("ß", "ss").replace("ẞ", "ss").lower())
    return "".join(c for c in t if "a" <= c <= "z")


_GRUSS_GEFALTET = tuple(_falten_buchstaben(f) for f in _GRUSS_FORMELN)


def ist_grussformel(zeile: str) -> bool:
    """Ist die Zeile eine Grußformel – auch so, wie die OCR sie liest ("Mit freundlichen GrüBen", "Mlt freundllchen
    Grüßen")? Richtig geschrieben überall in der Zeile (_GRUSS_RE); unscharf nur als eigene, kurze Zeile: ohne
    Satz- und Leerzeichen, Diakritika gefaltet, zu mindestens 82 % gleich einer Formel."""
    if _GRUSS_RE.search(zeile or "") or _GRUSS_AUS_ZEILE_RE.match(zeile or ""):
        return True
    t = _falten_buchstaben(zeile)
    if len(t) < 3:
        return False
    return any(0.75 * len(f) <= len(t) <= len(f) + 4 and difflib.SequenceMatcher(None, t, f).ratio() >= 0.82
               for f in _GRUSS_GEFALTET)


def _ist_fliesstext(zeile: str) -> bool:
    """Fließtext (mindestens zwei kleingeschriebene Wörter ab drei Buchstaben, "Verletzt wurde niemand."): seine
    Wörter prüfen die Textregeln mit Namenslisten und Kontext – großgeschriebene Wörter am Satzanfang sind hier
    keine Namen. Ein Unterschriftsblock ("i. A. Martina Schulz", "V. De Luca") ist kein Fließtext."""
    return sum(1 for w in re.findall(r"[^\W\d_]{3,}", zeile or "") if w[0].islower()) >= 2


def _fuss_fliesstext(text: str) -> bool:
    """Fließtext am Seitenende ("Das Verfahren vor dem Amtsgericht Kassel ist noch nicht abgeschlossen", "Den Beitrag
    buchen wir … ab"): zwei kleingeschriebene Wörter, die nicht auch in Pflichtangaben stehen (_FUSS_KLEINWOERTER: "Sitz
    der Gesellschaft", "Bank für Kirche und Diakonie", "eingetragen beim Amtsgericht") – ab vier Buchstaben oder ein
    Funktionswort ("den", "wir", "ist"), je ein ganzes Wort zwischen Leerzeichen; OCR-Bruchstücke ("uat-ıdNr.",
    "vor-ıunı.", "med.") zählen nicht."""
    n = 0
    for stueck in (text or "").split():
        w = stueck.strip(".,;:!?()\"'„“”‚‘’»«")
        if len(w) < 3 or not w.isalpha() or not w.islower() or "ı" in w or w in _FUSS_KLEINWOERTER:
            continue
        if len(w) >= 4 or w in _STOPPWOERTER or w in ("ist", "hat", "war", "tun", "gab", "kam", "bat"):
            n += 1
    return n >= 2


def _wortstellen(m) -> list:
    """[(start, ende, Wortkasten)] der OCR-Wörter des Seitenmodells in Textfolge (Lesefolge)."""
    stellen: dict = {}
    for i, g in enumerate(m.abbildung):
        if g < 0 or i >= len(m.text) or m.wort_ids[g] < 0:
            continue
        wid = m.wort_ids[g]
        s, e = stellen.get(wid, (i, i + 1))
        stellen[wid] = (min(s, i), max(e, i + 1))
    return sorted((s, e, fitz.Rect(m.ocr_boxen[wid])) for wid, (s, e) in stellen.items())


def _lesekasten(r, winkel: int, schraeg: float):
    """Rechteck in gerade gerückten Lesekoordinaten (Leserichtung +x, Zeilen untereinander +y)."""
    return fitz.Rect(_ocr.lesekasten((r.x0, r.y0, r.x1, r.y1), winkel, schraeg))


def _aus_lesekasten(r, winkel: int, schraeg: float):
    """Rechteck in Lesekoordinaten -> umschließendes Rechteck in Seitenkoordinaten."""
    ecken = [sm._aus_lesekoordinaten(x, y, winkel, schraeg) for x in (r.x0, r.x1) for y in (r.y0, r.y1)]
    return fitz.Rect(min(e[0] for e in ecken), min(e[1] for e in ecken),
                     max(e[0] for e in ecken), max(e[1] for e in ecken))


_LINIENLAUF_RE = re.compile(rb"\x01{%d,}" % LINIE_MIN_PIXEL)


def _linienpixel(daten, breite: int, hoehe: int, dunkel: int = TINTE_DUNKEL) -> bytearray:
    """Pixel langer dunkler Läufe (waagerecht oder senkrecht ab LINIE_MIN_PIXEL): Unterschriftslinien, Rahmen,
    Tabellenlinien – keine Schrift. Läufe über bytes.translate + regulären Ausdruck (schnell genug für ganze
    Seiten)."""
    bits = bytes(daten).translate(bytes(1 if i < dunkel else 0 for i in range(256)))
    linie = bytearray(breite * hoehe)
    for y in range(hoehe):
        for t in _LINIENLAUF_RE.finditer(bits, y * breite, (y + 1) * breite):
            linie[t.start():t.end()] = b"\x01" * (t.end() - t.start())
    for x in range(breite):
        for t in _LINIENLAUF_RE.finditer(bits[x::breite]):
            for k in range(t.start(), t.end()):
                linie[k * breite + x] = 1
    return linie


def _abweichung_von_gerade(punkte) -> float:
    """Größte Abweichung der Punkte (k, v) von ihrer Ausgleichsgeraden v = a + b·k (kleinste Quadrate)."""
    n = len(punkte)
    if n < 3:
        return 0.0
    mk = sum(k for k, _ in punkte) / n
    mv = sum(v for _, v in punkte) / n
    skk = sum((k - mk) ** 2 for k, _ in punkte)
    b = sum((k - mk) * (v - mv) for k, v in punkte) / skk if skk else 0.0
    return max(abs(v - mv - b * (k - mk)) for k, v in punkte)


def _linienrest(pixel) -> bool:
    """Ist eine Tintengruppe der Rest einer geraden Linie – eine Unter- oder Durchstreichung, deren Stücke zwischen
    erklärten Wörtern stehen bleiben? Dünn (je Spalte bzw. Zeile höchstens LINIE_DICKE Pixel), höchstens ~5°
    geneigt und GERADE: die Schwerpunkte der Spalten (bzw. Zeilen) liegen bis auf LINIE_ABWEICHUNG Pixel auf einer
    Geraden. Schrift hat dickere Stellen (Grundstriche), ein Unterschriftszug schwingt auf und ab – auch ein flacher,
    dünner Kugelschreiberzug, der in das Fenster der Neigung passt."""
    xs = [x for x, _ in pixel]
    ys = [y for _, y in pixel]
    breite, hoehe = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
    for lang, kurz, quer, laengs in ((breite, hoehe, xs, ys), (hoehe, breite, ys, xs)):
        if lang >= 2 * TINTE_ZELLE and kurz <= LINIE_DICKE + LINIE_STEIGUNG * lang:
            spalten: dict = {}
            for k, v in zip(quer, laengs):
                eintrag = spalten.setdefault(k, [0, 0])
                eintrag[0] += 1
                eintrag[1] += v
            if max(n for n, _ in spalten.values()) > LINIE_DICKE:
                continue
            schwerpunkte = [(k, s / n) for k, (n, s) in spalten.items()]
            if _abweichung_von_gerade(schwerpunkte) <= LINIE_ABWEICHUNG:
                return True
    return False


_TAB_KERN = bytes(1 if i < TINTE_DUNKEL else 0 for i in range(256))
_TAB_DUNKEL: dict = {}
_EINS_RE = re.compile(rb"\x01")


class _Seitenbild:
    """Graubild einer Seite bei TINTE_DPI – einmal je Seite gerendert, die Bereiche werden daraus geschnitten. Dazu
    EINE Maske der Seite: Linien (_linienpixel) und erklärte Rechtecke (erklaeren) – Aufwand linear in Seitengröße
    und Zahl der Rechtecke, nicht Bereiche x Rechtecke (Scan-Listen mit vielen Personen-Platzhaltern)."""

    def __init__(self, seite):
        self.rect = fitz.Rect(seite.rect)
        try:
            pix = seite.get_pixmap(dpi=TINTE_DPI, colorspace=fitz.csGRAY, alpha=False)
            self.breite, self.hoehe, self.daten = pix.width, pix.height, bytes(pix.samples)
        except Exception:
            self.breite, self.hoehe, self.daten = 0, 0, b""
        self.sx = self.breite / self.rect.width if self.rect.width else 0.0
        self.sy = self.hoehe / self.rect.height if self.rect.height else 0.0
        probe = sorted(self.daten[::7]) if self.daten else [255]
        papier = probe[len(probe) // 2]
        self.dunkel = max(TINTE_DUNKEL, min(TINTE_DUNKEL_MAX, papier - TINTE_ABSTAND_PAPIER))
        self._linie = None
        self._maske = None

    def linien(self) -> bytearray:
        """Linienmaske der ganzen Seite (einmal je Seite): eine Tabellenlinie, die einen kleinen Bereich nur kurz
        quert, ist dort als Linie erkannt."""
        if self._linie is None:
            self._linie = _linienpixel(self.daten, self.breite, self.hoehe, self.dunkel)
        return self._linie

    def erklaeren(self, rechtecke, rand: float = 1.5) -> None:
        """Erklärte Rechtecke (Seitenkoordinaten, je um `rand` vergrößert) in die Maske der Seite rastern – einmal je
        Seite; jeder Bereich schneidet sie danach nur noch aus."""
        if not self.breite or not self.hoehe:
            return
        maske = bytearray(self.linien())
        b, h = self.breite, self.hoehe
        rx, ry, sx, sy = self.rect.x0, self.rect.y0, self.sx, self.sy
        for r in rechtecke:
            try:
                x0, y0, x1, y1 = (float(v) for v in tuple(r)[:4])
            except (TypeError, ValueError):
                continue
            px0, px1 = max(0, int((x0 - rand - rx) * sx)), min(b, int((x1 + rand - rx) * sx) + 1)
            py0, py1 = max(0, int((y0 - rand - ry) * sy)), min(h, int((y1 + rand - ry) * sy) + 1)
            if px1 <= px0 or py1 <= py0:
                continue
            voll = b"\x01" * (px1 - px0)
            for y in range(py0, py1):
                maske[y * b + px0:y * b + px1] = voll
        self._maske = maske

    def ein_textband(self, kasten, winkel: int, hoehe: float) -> bool:
        """Liegt die Tinte im Kasten (Seitenkoordinaten; ohne Linien) in EINEM Band von 1,5 x `hoehe` quer zur
        Leserichtung – also nur Schrift einer Zeile, der Rest des Kastens leer (Tabellenkopf mit grauem Grund)? Nein,
        wenn sie sich darüber hinaus erstreckt: ein Wort samt Zug oder Namen darüber in EINEM hohen Kasten."""
        if not self.breite or not self.hoehe:
            return True
        x0 = max(0, int((kasten.x0 - self.rect.x0) * self.sx))
        y0 = max(0, int((kasten.y0 - self.rect.y0) * self.sy))
        x1 = min(self.breite, int((kasten.x1 - self.rect.x0) * self.sx + 0.999))
        y1 = min(self.hoehe, int((kasten.y1 - self.rect.y0) * self.sy + 0.999))
        if x1 <= x0 or y1 <= y0:
            return True
        linie = self.linien()
        senkrecht = winkel in (90, 270)                  # Zeilen laufen senkrecht: Band über die x-Achse
        profil = [0] * ((x1 - x0) if senkrecht else (y1 - y0))
        for y in range(y0, y1):
            for x in range(x0, x1):
                i = y * self.breite + x
                if self.daten[i] < self.dunkel and not linie[i]:
                    profil[(x - x0) if senkrecht else (y - y0)] += 1
        gesamt = sum(profil)
        if not gesamt:
            return True
        band = max(1, int(1.5 * hoehe * (self.sx if senkrecht else self.sy) + 0.999))
        bestes = max(sum(profil[i:i + band]) for i in range(max(1, len(profil) - band + 1)))
        return bestes >= 0.9 * gesamt

    def ausschnitt(self, bereich):
        """(Pixel, Maske, Breite, Höhe, Bereich in Seitenkoordinaten genau auf Pixelgrenzen) oder None. Maske: Linien
        der Seite und – nach erklaeren() – die erklärten Rechtecke."""
        if not self.breite or not self.hoehe:
            return None
        x0 = max(0, int((bereich.x0 - self.rect.x0) * self.sx))
        y0 = max(0, int((bereich.y0 - self.rect.y0) * self.sy))
        x1 = min(self.breite, int((bereich.x1 - self.rect.x0) * self.sx + 0.999))
        y1 = min(self.hoehe, int((bereich.y1 - self.rect.y0) * self.sy + 0.999))
        if x1 - x0 < TINTE_ZELLE or y1 - y0 < TINTE_ZELLE:
            return None
        quelle = self._maske if self._maske is not None else self.linien()
        zeilen = range(y0, y1)
        daten = b"".join(self.daten[y * self.breite + x0:y * self.breite + x1] for y in zeilen)
        maske = b"".join(bytes(quelle[y * self.breite + x0:y * self.breite + x1]) for y in zeilen)
        genau = fitz.Rect(self.rect.x0 + x0 / self.sx, self.rect.y0 + y0 / self.sy,
                          self.rect.x0 + x1 / self.sx, self.rect.y0 + y1 / self.sy)
        return daten, maske, x1 - x0, y1 - y0, genau


KENNUNG_TINTE_PIXEL = 12       # Schrift hinter einem Kennungs-Etikett: ab so vielen Pixeln (72 dpi, ohne
                               # Kästchenränder)
KENNUNG_LINIE_PIXEL = 10       # waagerechte/senkrechte Läufe ab dieser Länge sind Kästchenränder, keine Ziffer


def _kennungstinte(bild: _Seitenbild, bereich) -> list:
    """Schrift im Bereich hinter (bzw. unter) einem Kennungs-Etikett, die keine Lesung erklärt – empfindlicher als
    _tintengruppen: gedruckte Ziffern in einem Kammfeld (11 pt, je Kästchen eine) sind bei 72 dpi zu dünn für deren
    Zellen. Gezählt werden Tintenpixel außerhalb der Maske (erklärte Rechtecke, Linien der Seite) ohne Kästchenränder
    (gerade Läufe ab KENNUNG_LINIE_PIXEL Pixeln); ab KENNUNG_TINTE_PIXEL Pixeln ein Rechteck um sie, sonst []. Ein
    leeres Kammfeld (nur Ränder) ist kein Verdacht."""
    teil = bild.ausschnitt(fitz.Rect(bereich) & bild.rect)
    if teil is None:
        return []
    daten, maske, breite, hoehe, genau = teil
    tinte = bytearray(1 if daten[i] < bild.dunkel and not maske[i] else 0 for i in range(breite * hoehe))
    rand = bytearray(breite * hoehe)
    for y in range(hoehe):
        x = 0
        while x < breite:
            if tinte[y * breite + x]:
                x1 = x
                while x1 < breite and tinte[y * breite + x1]:
                    x1 += 1
                if x1 - x >= KENNUNG_LINIE_PIXEL:
                    rand[y * breite + x:y * breite + x1] = b"\x01" * (x1 - x)
                x = x1
            else:
                x += 1
    for x in range(breite):
        y = 0
        while y < hoehe:
            if tinte[y * breite + x]:
                y1 = y
                while y1 < hoehe and tinte[y1 * breite + x]:
                    y1 += 1
                if y1 - y >= KENNUNG_LINIE_PIXEL:
                    for k in range(y, y1):
                        rand[k * breite + x] = 1
                y = y1
            else:
                y += 1
    pixel = [(i % breite, i // breite) for i in range(breite * hoehe) if tinte[i] and not rand[i]]
    if len(pixel) < KENNUNG_TINTE_PIXEL:
        return []
    xs = [x for x, _ in pixel]
    ys = [y for _, y in pixel]
    sx, sy = bild.sx, bild.sy
    return [fitz.Rect(genau.x0 + min(xs) / sx, genau.y0 + min(ys) / sy,
                      genau.x0 + (max(xs) + 1) / sx, genau.y0 + (max(ys) + 1) / sy)]


def _tintengruppen(bild: _Seitenbild, bereich) -> list:
    """Dichte, nicht erklärte Tinte im Bereich (Seitenkoordinaten; erklärt ist, was bild.erklaeren() und die Linien
    der Seite abdecken): Rechteck je zusammenhängender Gruppe von Tintenzellen (Zellen mit höchstens einer leeren
    Zelle dazwischen gehören zusammen); Gruppen unter TINTE_MIN_ZELLEN Zellen (Punkte, Staub, ein einzelnes Komma)
    und Reste gerader Linien (_linienrest) zählen nicht. Tinte: dunkler als bild.dunkel (relativ zum Papier, auch
    blasse Striche)."""
    teil = bild.ausschnitt(fitz.Rect(bereich) & bild.rect)
    if teil is None:
        return []
    daten, maske, breite, hoehe, bereich = teil
    sx, sy = bild.sx, bild.sy
    tabelle = _TAB_DUNKEL.get(bild.dunkel)
    if tabelle is None:
        tabelle = _TAB_DUNKEL[bild.dunkel] = bytes(1 if i < bild.dunkel else 0 for i in range(256))
    # Tintenpixel ohne Maske: Bytefolgen als ganze Zahlen verknüpft (schnell genug ohne numpy)
    n = breite * hoehe
    frei = int.from_bytes(maske, "big") ^ int.from_bytes(b"\x01" * n, "big")
    tinte = (int.from_bytes(daten.translate(tabelle), "big") & frei).to_bytes(n, "big")
    kern_bits = (int.from_bytes(daten.translate(_TAB_KERN), "big") & frei).to_bytes(n, "big")
    zellen: dict = {}
    kern: set = set()
    for t in _EINS_RE.finditer(tinte):
        y, x = divmod(t.start(), breite)
        k = (x // TINTE_ZELLE, y // TINTE_ZELLE)
        zellen.setdefault(k, []).append((x, y))
    for t in _EINS_RE.finditer(kern_bits):
        y, x = divmod(t.start(), breite)
        kern.add((x // TINTE_ZELLE, y // TINTE_ZELLE))
    offen = {k for k, p in zellen.items() if len(p) >= TINTE_MIN_PIXEL and k in kern}
    gruppen = []
    while offen:
        stapel = [offen.pop()]
        gruppe = list(stapel)
        while stapel:
            cx, cy = stapel.pop()
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    k = (cx + dx, cy + dy)
                    if k in offen:
                        offen.remove(k)
                        gruppe.append(k)
                        stapel.append(k)
        if len(gruppe) >= TINTE_MIN_ZELLEN and not _linienrest([p for k in gruppe for p in zellen[k]]):
            gruppen.append(fitz.Rect(min(k[0] for k in gruppe) * TINTE_ZELLE / sx + bereich.x0,
                                     min(k[1] for k in gruppe) * TINTE_ZELLE / sy + bereich.y0,
                                     (max(k[0] for k in gruppe) + 1) * TINTE_ZELLE / sx + bereich.x0,
                                     (max(k[1] for k in gruppe) + 1) * TINTE_ZELLE / sy + bereich.y0) & bereich)
    return sorted(gruppen, key=lambda r: (r.y0, r.x0))


def _gruss_schlusswort(zeile: str) -> bool:
    """Ist die Zeile nur das Schlusswort einer Grußformel ("Grüßen", "GrüBen," "Gruß") – eine schräg gelesene Formel,
    die das Seitenmodell in einzelne Wörter zerlegt hat?"""
    if len((zeile or "").split()) != 1:
        return False
    t = _falten_buchstaben(zeile)
    return len(t) >= 4 and any(difflib.SequenceMatcher(None, t, f).ratio() >= 0.75
                               for f in ("grussen", "grusse", "gruss"))      # "GrüBen" -> gruben: 0,77


def _grussformel_gruppen(text: str, folge: list) -> list:
    """Zeilen, die eine Grußformel bilden – je Gruppe die Zeilen-IDs. folge: [(zid, Zeile)] in Textfolge. Eine Zeile
    (ist_grussformel) oder bis zu vier aufeinanderfolgende kurze Zeilen, die erst zusammen eine Formel ergeben: ohne
    Angabe der Schräglage (OCR-Wörter als 5-Tupel) zerlegt das Seitenmodell eine schräg gelesene Zeile in einzelne
    Wörter ("Mit" | "freundlichen" | "Grüßen"); ein folgendes Schlusswort ("Grüßen") gehört zur Gruppe."""
    gruppen = []
    i, n = 0, len(folge)
    while i < n:
        inhalt = text[folge[i][1].start:folge[i][1].ende]
        ende = None
        if ist_grussformel(inhalt):
            ende = i
        elif len(inhalt.split()) <= 2:
            teile = [inhalt]
            for j in range(i + 1, min(i + 4, n)):
                naechste = text[folge[j][1].start:folge[j][1].ende]
                if len(naechste.split()) > 2:
                    break
                teile.append(naechste)
                if ist_grussformel(" ".join(teile)):
                    ende = j
                    break
        if ende is None:
            i += 1
            continue
        while ende + 1 < n and _gruss_schlusswort(text[folge[ende + 1][1].start:folge[ende + 1][1].ende]):
            ende += 1
        gruppen.append([zid for zid, _ in folge[i:ende + 1]])
        i = ende + 1
    return gruppen


def _zellen(inhalt: str) -> list:
    """[(start, ende)] der Zellen einer Zeile (getrennt durch Spaltentrenner oder drei Leerzeichen), ohne Leerraum am
    Rand."""
    aus, pos = [], 0
    for t in list(re.finditer(r"\t+| {3,}", inhalt)) + [None]:
        a, b = pos, (t.start() if t is not None else len(inhalt))
        stueck = inhalt[a:b]
        if stueck.strip():
            a += len(stueck) - len(stueck.lstrip())
            b -= len(stueck) - len(stueck.rstrip())
            aus.append((a, b))
        if t is not None:
            pos = t.end()
    return aus


def _unterschrift_pruefen(seite, m, schwaerzungen, pruefung=None, gemeldet=(), ausrichtung=None) -> list:
    """Scan-Seite: dichte Tinte in Unterschriftsblöcken und neben Personenangaben, die die OCR nicht VERLÄSSLICH
    gelesen hat – die Texterkennung kann dort nichts prüfen, also selbst ansehen.

    Bereiche (in Lesekoordinaten, also auch auf gedrehten und schrägen Scans richtig: Ausrichtung und Schräglage aus
    `ausrichtung` – (Winkel, Schräglage) der OCR-Wörter (10-Tupel), wie im Seitenmodell –, sonst aus der Lesefolge
    geschätzt, ohne Schräglage):
      * unter jeder Grußformel (UNTERSCHRIFT_ZEILEN Zeilenhöhen, UNTERSCHRIFT_BREITE breit) – auch einer, die das
        Seitenmodell in Wörter zerlegt hat (_grussformel_gruppen);
      * über und rechts neben "Unterschrift";
      * über einer Zeile aus Rollen ("Mandant" | "Makler", "Versicherungsnehmer" – zweispaltiger Unterschriftsblock:
        Ort, Datum – Zug – Linie – Name – Rolle), samt der Zeile selbst;
      * rechts hinter einem Personen-Etikett mit Doppelpunkt ("Name:", "Kontoinhaber:");
      * links und rechts neben einem Personen-Platzhalter;
      * links und rechts neben einem Anschrift-Platzhalter (Postleitzahl vor dem Ort, Hausnummer hinter der Straße).
    Erklärt ist Tinte unter Schwärzungsrechtecken, der Textebene (Platzhalter), schon gemeldeten Verdachtsstellen
    (`gemeldet`) und unter OCR-Wörtern, deren Lesung sie unverdächtig macht (_Seitenpruefung.lesung_harmlos); ein
    bekanntes Wort in einem hohen Kasten nur, wenn dessen Tinte in EINEM Textband liegt (_Seitenbild.ein_textband).
    Rückgabe: je Bereich mit Tinte ein Verdacht (start -1) mit einem Rechteck je Tintengruppe."""
    stellen = _wortstellen(m)
    if not stellen:
        return []
    if pruefung is None:
        pruefung = _Seitenpruefung(m, _Wissen(_wissen_laden()), schwaerzungen=schwaerzungen)
    text = m.text
    if ausrichtung is not None:
        winkel, schraeg = int(ausrichtung[0] or 0) % 360, float(ausrichtung[1] or 0.0)
    else:
        winkel, schraeg = _ocr.ausrichtung_der_woerter([(b.x0, b.y0, b.x1, b.y1, text[s:e]) for s, e, b in stellen])
    lese = [_lesekasten(b, winkel, schraeg) for _, _, b in stellen]
    hoehen = sorted(r.height for r, (s, e, _) in zip(lese, stellen) if sum(c.isalnum() for c in text[s:e]) >= 2)
    if not hoehen:
        return []
    ueblich = max(hoehen[len(hoehen) // 2], 4.0)
    hohe_kaesten = sum(1 for h in hoehen if h > WORT_HOEHE_MAX * ueblich) >= HOHE_KAESTEN_ANTEIL * len(hoehen)
    # Zeilen in Lesekoordinaten: Wörter in üblicher Schrifthöhe (ein als Wort gelesener Unterschriftszug in derselben
    # Zeile verschöbe sonst den Bereich), sonst alle Wörter der Zeile; Grußformel- und Fließtextzeilen
    zeilen: dict = {}
    alle: dict = {}
    for (s, e, _), r in zip(stellen, lese):
        z = m.zeile_von(s)
        if z is None:
            continue
        alle[z.id] = (z, r if z.id not in alle else alle[z.id][1] | r)
        if r.height <= WORT_HOEHE_MAX * ueblich:
            zeilen[z.id] = (z, r if z.id not in zeilen else zeilen[z.id][1] | r)
    for zid, eintrag in alle.items():
        zeilen.setdefault(zid, eintrag)
    folge = sorted(((zid, z) for zid, (z, _) in zeilen.items()), key=lambda t: t[1].start)
    gruss_gruppen = _grussformel_gruppen(text, folge)
    gruss = {zid for gruppe in gruss_gruppen for zid in gruppe}

    def gleiche_hoehe(a, b) -> bool:
        return min(a.y1, b.y1) - max(a.y0, b.y0) >= 0.5 * min(a.height, b.height)

    def hoehe(r) -> float:
        return max(min(r.height, 1.3 * ueblich), 8.0)

    def lesekasten_stelle(s, e):
        b = pruefung.box(s, e)
        return _lesekasten(fitz.Rect(b), winkel, schraeg) if b is not None else None

    def nur_rollen(inhalt) -> bool:
        """Besteht der Text nur aus Rollen ("Mandant", "Makler", "Versicherungsnehmer/in"), jede eine eigene Zelle
        aus Buchstaben (keine Nummer davor wie bei einer Abschnittsüberschrift "4. Unfallgegner", kein Komma oder
        Doppelpunkt dahinter wie bei einem Feldetikett "Name, Vorname")?"""
        zellen = _zellen(inhalt)
        return bool(zellen) and len(inhalt.split()) <= 6 and all(
            _ROLLE_RE.fullmatch(inhalt[a:b]) and sum(c.isalpha() for c in inhalt[a:b]) >= 4
            and pruefung._etikett_in(inhalt[a:b], ("person",)) for a, b in zellen)

    def rollenzeile(z, r) -> bool:
        """Zeile aus Rollen unter einem Unterschriftsblock: nur Rollen, daneben in der Reihe (gleiche Höhe, bis
        6 Zeilenhöhen Abstand) nichts anderes – kein Wert, kein Platzhalter wie hinter dem Feldetikett "Name" –, die
        Schrift nicht höher als üblich (keine Überschrift), außer die OCR hat die Rolle samt Zug oder Namen darüber
        als EIN hohes Wort gelesen."""
        if not nur_rollen(text[z.start:z.ende]):
            return False
        if 1.3 * ueblich < r.height <= WORT_HOEHE_MAX * ueblich:
            return False
        nah = 6 * hoehe(r)
        for y in m.zeilen:
            if y.id == z.id or y.rect is None or not text[y.start:y.ende].strip():
                continue
            ry = _lesekasten(fitz.Rect(y.rect), winkel, schraeg)
            if gleiche_hoehe(r, ry) and ry.x0 < r.x1 + nah and ry.x1 > r.x0 - nah \
                    and not nur_rollen(text[y.start:y.ende]):
                return False
        return True

    # Fließtext je sichtbarer Zeile: das Seitenmodell trennt eine Zeile an großen Lücken (Platzhalter, Spalten) –
    # "Oberfranken, Aktenzeichen" | [VERTRAGS-NR] | "nahm den Unfall auf." ist EINE Fließtextzeile
    fliesstext = set()
    for zid, (z, r) in zeilen.items():
        reihe = " ".join(text[y.start:y.ende] for y, ry in zeilen.values() if gleiche_hoehe(r, ry))
        if _ist_fliesstext(reihe):
            fliesstext.add(zid)
    bereiche = []
    for gruppe in gruss_gruppen:
        r = fitz.Rect(zeilen[gruppe[0]][1])
        for zid in gruppe[1:]:
            r |= zeilen[zid][1]
        h = max(min(min(zeilen[zid][1].height for zid in gruppe), 1.3 * ueblich), 8.0)
        bereiche.append((fitz.Rect(r.x0 - 15, r.y1 + 1, r.x0 + UNTERSCHRIFT_BREITE,
                                   r.y1 + 1 + UNTERSCHRIFT_ZEILEN * h), GRUND_UNTERSCHRIFT))
    index = pruefung.w.index("person")
    karten_seite = bool(kennungsformen.KARTENANGABE_RE.search(text) or _KREDITKARTE_PLATZHALTER_RE.search(text))
    for zid, z in folge:
        if zid in gruss:
            continue
        r = zeilen[zid][1]
        h = hoehe(r)
        inhalt = text[z.start:z.ende]
        # Bereiche über einem Etikett schließen seine Zeile ein: liest die OCR das Etikett samt Zug oder Namen darüber
        # als EIN hohes Wort, liegt der Name im Kasten des Etiketts (der dann nichts erklärt)
        if _UNTERSCHRIFT_ETIKETT_RE.search(inhalt) and len(inhalt.split()) <= 8 and zid not in fliesstext:
            bereiche.append((fitz.Rect(r.x0 - 30, r.y0 - 2.5 * h, r.x1 + 150, r.y1), GRUND_UNTERSCHRIFTSFELD))
            bereiche.append((fitz.Rect(r.x1 + 1, r.y0 - 0.3 * h, r.x1 + 250, r.y1 + 0.3 * h), GRUND_UNTERSCHRIFTSFELD))
            continue
        if zid not in fliesstext and rollenzeile(z, r):
            # Zeile aus Rollen ohne Doppelpunkt ("Mandant" | "Makler"): darüber stehen Name und Unterschrift
            for a, b in _zellen(inhalt):
                k = lesekasten_stelle(z.start + a, z.start + b)
                if k is not None:
                    bereiche.append((fitz.Rect(k.x0 - 30, k.y0 - ROLLE_ZEILEN * h, k.x1 + 150, k.y1),
                                     GRUND_UNTERSCHRIFTSFELD))
            continue
        try:
            treffer = index.finde(inhalt) if index is not None else []
        except Exception:
            treffer = []
        for v in treffer:
            nach = inhalt[v.ende:v.ende + 3]
            if not nach.lstrip(" ").startswith(":") or (v.start > 0 and inhalt[v.start - 1].isalnum()):
                continue
            pos = z.start + v.ende + nach.find(":")
            g = m.abbildung[pos] if pos < len(m.abbildung) else -1
            if g < 0:
                continue
            k = _lesekasten(m.zeichen[g].rect, winkel, schraeg)
            bereiche.append((fitz.Rect(k.x1 + 1, r.y0 - 0.2 * h, k.x1 + 250, r.y1 + 0.2 * h), GRUND_PERSONENTINTE))
        # Kennungs-Etiketten (eVB, Transferticket, Kartenprüfnummer; "Prüfnummer", "CID" nur auf einer Seite mit
        # Kartenangabe): ein Wert im Kammfeld (ein Zeichen je Kästchen) oder von Hand liest die OCR oft nicht ("[s]",
        # nichts) – die Schrift rechts dahinter bzw. in der Zeile darunter ist dann Verdacht (Gegenprüfung 4d)
        for k in kennungsformen.ETIKETT_RE.finditer(inhalt):
            if (k.lastgroup == "pruef" and not karten_seite) or \
                    inhalt.count("(", 0, k.start()) > inhalt.count(")", 0, k.start()):
                continue                                # ohne Kartenangabe; Etikett in der Klammer eines anderen
            dp = _KENNUNG_DOPPELPUNKT_RE.match(inhalt, k.end())
            am_ende = _KENNUNG_ZEILENENDE_RE.match(inhalt, k.end())
            if dp is None and am_ende is None:
                continue                                # Etikett im Satz, der weitergeht
            ende = dp.end() if dp is not None else len(inhalt.rstrip())
            g = m.abbildung[z.start + ende - 1] if z.start + ende - 1 < len(m.abbildung) else -1
            if g < 0:
                continue
            kk = _lesekasten(m.zeichen[g].rect, winkel, schraeg)
            bereiche.append((fitz.Rect(kk.x1 + 1, r.y0 - 0.2 * h, kk.x1 + 250, r.y1 + 0.2 * h), GRUND_KENNUNGSTINTE))
            if am_ende is not None:
                bereiche.append((fitz.Rect(r.x0 - 5, r.y1 + 1, r.x0 + 300, r.y1 + 2.2 * h), GRUND_KENNUNGSTINTE))
        # Bank- und Kontoangaben des Kunden ("Kreditinstitut (Name und BIC):", "IBAN:"): handschriftlich ausgefüllt
        # liest die OCR dort oft nichts – die Tinte dahinter ist eine Bankverbindung
        for b in _BANK_ETIKETT_RE.finditer(inhalt):
            ende = b.end()
            while ende > b.start() + 1 and inhalt[ende - 1].isspace():
                ende -= 1
            pos = z.start + ende - 1
            g = m.abbildung[pos] if pos < len(m.abbildung) else -1
            if g < 0:
                continue
            k = _lesekasten(m.zeichen[g].rect, winkel, schraeg)
            bereiche.append((fitz.Rect(k.x1 + 1, r.y0 - 0.2 * h, k.x1 + 250, r.y1 + 0.2 * h), GRUND_BANKTINTE))

    for s, e, rand in pruefung.platzhalter_boxen():
        if not _PERSONEN_PLATZHALTER_RE.match(text[s:e]):
            continue
        r = _lesekasten(fitz.Rect(rand), winkel, schraeg)
        t = lesekasten_stelle(s, e) or r                  # Zeile des Platzhaltertexts (das graue Rechteck kann
        h = hoehe(t)                                      # mehrere Zeilen hoch sein)
        mitte = (t.y0 + t.y1) / 2
        bereiche.append((fitz.Rect(r.x0 - 2.5 * h, mitte - 0.7 * h, r.x0 - 1, mitte + 0.7 * h), GRUND_PERSONENTINTE))
        bereiche.append((fitz.Rect(r.x1 + 1, mitte - 0.7 * h, r.x1 + 2.5 * h, mitte + 0.7 * h), GRUND_PERSONENTINTE))
    # links und rechts neben einer geschwärzten Anschrift: eine Postleitzahl vor dem Ort, eine Hausnummer hinter der
    # Straße, die die Erkennung nicht las (Handschrift auf einem Fax; Abnahme 5 A5-15)
    for s, e, rand in pruefung.platzhalter_boxen():
        if not _ANSCHRIFT_PLATZHALTER_RE.match(text[s:e]):
            continue
        r = _lesekasten(fitz.Rect(rand), winkel, schraeg)
        t = lesekasten_stelle(s, e) or r
        h = hoehe(t)
        mitte = (t.y0 + t.y1) / 2
        bereiche.append((fitz.Rect(r.x0 - 3 * h, mitte - 0.7 * h, r.x0 - 1, mitte + 0.7 * h), GRUND_ANSCHRIFTTINTE))
        bereiche.append((fitz.Rect(r.x1 + 1, mitte - 0.7 * h, r.x1 + 2.5 * h, mitte + 0.7 * h), GRUND_ANSCHRIFTTINTE))
    if not bereiche:
        return []
    bild = _Seitenbild(seite)
    erklaert = [fitz.Rect(r) for r in schwaerzungen]
    erklaert += [fitz.Rect(r) for v in gemeldet or () for r in (v.rechtecke or [])]
    erklaert += [z.rect for g, z in enumerate(m.zeichen) if m.wort_ids[g] < 0]          # Textebene: Platzhalter
    for (s, e, b), r in zip(stellen, lese):
        z = m.zeile_von(s)
        zid = z.id if z is not None else None
        art = dict(fliesstext=zid in gruss or zid in fliesstext, lese_breite=r.width)
        if pruefung.lesung_harmlos(s, e, r.height, ueblich, hohe_kaesten=hohe_kaesten, **art):
            erklaert.append(b)
        elif (r.height > WORT_HOEHE_MAX * ueblich and pruefung.lesung_harmlos(s, e, r.height, ueblich, **art)
              and bild.ein_textband(b, winkel, ueblich)):
            erklaert.append(b)          # bekanntes Wort im hohen Kasten, der Rest leer (Tabellenkopf mit grauem Grund)
    # Geschwärzte gedruckte Namen: das graue Rechteck um einen Personen-Platzhalter (die Lage des Namens im Original) –
    # die Tinte eines Unterschriftszugs darüber gehört zu diesem Namen (zug_zum_namen)
    namen = []
    for s, e, rand in pruefung.platzhalter_boxen():
        if not _PERSONEN_PLATZHALTER_RE.match(text[s:e]):
            continue
        glyphen = [fitz.Rect(m.zeichen[g].rect) for g in m.glyphen(s, e)]
        if not glyphen:
            continue
        ph = glyphen[0]
        for r in glyphen[1:]:
            ph |= r
        mitte = fitz.Point((ph.x0 + ph.x1) / 2, (ph.y0 + ph.y1) / 2)
        grau = [fitz.Rect(r) for r in schwaerzungen if fitz.Rect(r).contains(mitte)]
        name_r = grau[0] if grau else ph
        for r in grau[1:]:
            name_r |= r
        namen.append(_lesekasten(name_r, winkel, schraeg))

    def zug_zum_namen(g, zug_namen) -> bool:
        """Ist die Tintengruppe g (Seitenkoordinaten) der Unterschriftszug zu einem geschwärzten gedruckten Namen
        (zug_namen: Rechtecke der Namen in Lesekoordinaten): über dem Namen oder ihn kreuzend – sie ragt über den Namen
        hinaus, aber nicht unter ihn –, höchstens ZUG_ZEILEN Zeilenhöhen darüber und waagerecht im Bereich des Namens?
        Ein Unterschriftszug ist keine lesbare Angabe, und der Name, zu dem er gehört, ist ersetzt."""
        k = _lesekasten(g, winkel, schraeg)
        for n in zug_namen:
            h = hoehe(n)
            if k.x1 < n.x0 - 2 * h or k.x0 > n.x1 + 4 * h:
                continue
            if k.y0 < n.y0 - 0.25 * h and n.y0 - ZUG_ZEILEN * h <= k.y1 <= n.y1 + 0.5 * h:
                return True
        return False

    verdacht, bekannt, gesehen = [], [], set()
    bild.erklaeren(erklaert)
    # Nur Namen ohne ungelesenen Rest daneben: steht links oder rechts des grauen Rechtecks auf Namenshöhe noch Tinte
    # (ein Teil des Namens, den die Erkennung nicht erfasst hat – auch vom Zug gekreuzt), erklärt der Name nichts
    zug_namen = []
    for n in namen:
        h = hoehe(n)
        seiten = (fitz.Rect(n.x0 - 3 * h, n.y0 + 0.15 * n.height, n.x0 - 1, n.y1 - 0.15 * n.height),
                  fitz.Rect(n.x1 + 1, n.y0 + 0.15 * n.height, n.x1 + 3 * h, n.y1 - 0.15 * n.height))
        if not any(_tintengruppen(bild, _aus_lesekasten(r, winkel, schraeg)) for r in seiten):
            zug_namen.append(n)
    for bereich, grund in bereiche:
        schluessel = tuple(round(x) for x in bereich)
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        if grund == GRUND_KENNUNGSTINTE:
            gruppen = _kennungstinte(bild, _aus_lesekasten(bereich, winkel, schraeg))
        else:
            gruppen = _tintengruppen(bild, _aus_lesekasten(bereich, winkel, schraeg))
        neu = [g for g in gruppen if not any(abs(g & b) > 0.5 * abs(g) for b in bekannt)]
        zuege = [g for g in neu if zug_namen and zug_zum_namen(g, zug_namen)]
        if zuege:
            bekannt += zuege
            neu = [g for g in neu if g not in zuege]
        if neu:
            bekannt += neu
            text_v = {GRUND_PERSONENTINTE: "Personenangabe", GRUND_BANKTINTE: "Bankangabe",
                      GRUND_KENNUNGSTINTE: "Kennungsangabe",
                      GRUND_ANSCHRIFTTINTE: "Anschriftangabe"}.get(grund, "Unterschriftsbereich")
            verdacht.append(Verdacht(m.nr, -1, -1, text_v, grund, neu))
    return verdacht


# ----------------------------------------------------------------------
# Scan-Seiten: gefüllte Kammfelder (Kästchen „je Kästchen ein Zeichen“), deren Inhalt noch zu sehen ist
# ----------------------------------------------------------------------
GRUND_KAMMFELD = "Kammfeld hinter einem Feldnamen für Personenangaben nicht geschwärzt – bitte ansehen"
GRUND_KAMMFELD_UNBEKANNT = "Ausgefülltes Kammfeld (Kästchen) ohne erkennbaren Feldnamen – Inhalt bitte ansehen"
GRUND_KAMMFELD_UNGELESEN = "Ausgefülltes Kammfeld (Kästchen), Inhalt nicht lesbar – bitte ansehen"
KAMM_DPI = 150                 # Auflösung der Kammfeld-Prüfung (Linien: kammraster.ERKENNUNG_DPI)
KAMM_GESCHWAERZT = 0.5         # ein Kästchen, das zu diesem Anteil unter einem Schwärzungsrechteck liegt, ist geschwärzt
KAMM_ETIKETT_LINKS_PT = 250.0  # Feldname links in derselben Zeile: höchstens so weit vor dem Feld
KAMM_ETIKETT_OBEN = 1.2        # Feldname darüber: Unterkante höchstens so viele Kästchenhöhen über dem Feld
KAMM_AEHNLICH = 0.8            # verlesener Feldname ("Vornamein)", "Hausar."): Ähnlichkeit zu einem Listen-Etikett
# Feldnamen ohne Personenbezug (geschlossener Wortschatz neben den Etiketten der Vertragsdaten): der Inhalt eines solchen
# Felds bleibt lesbar, ohne Verdacht
_KAMM_OHNE_PERSONENBEZUG = frozenset("""
datum antragsdatum anzahl betrag summe gesamt gesamtbetrag kilometerstand km kmstand stand tarif tarifgruppe gruppe
stück stueck menge preis beitrag beiträge beitrage beginn ablauf laufzeit jahr monat tag baujahr leistung kw ps hubraum
klasse sf schadenfreiheitsklasse selbstbeteiligung sb versicherungssumme deckungssumme prozent anteil quote stunden
uhrzeit uhr zahl zahlweise zahlungsweise anzahl der personen kinder
""".split())
_KAMM_ARTEN_PERSON = ("person", "adresse", "kontakt", "kennung", "datum_geburt")


def _kamm_etikett_text(text: str) -> str:
    """Feldname ohne Zusätze in Klammern ("Geburtsdatum (TTMMJJJJ)", "Steuernummer (13-stellig)") und Satzzeichen."""
    t = re.sub(r"[(\[{][^()\[\]{}]{0,40}[)\]}]?", " ", text)
    return " ".join(t.replace(":", " ").split()).strip(" .,;-")


def _kamm_etikett_art(w: _Wissen, text: str):
    """"person" (Feldname für Personenangaben: Person, Anschrift, Kontakt, Kennung, Geburtsdatum – auch verlesen),
    "neutral" (Vertragsdaten, Mengen, Beträge, Tarif) oder None (kein bekannter Feldname)."""
    t = _kamm_etikett_text(text)
    if not t:
        return None
    for art in _KAMM_ARTEN_PERSON:
        index = w.index(art)
        try:
            if index is not None and (index.eintrag_fuer(t) is not None or index.finde(t)):
                return "person"
        except Exception:
            continue
    woerter = [x.casefold() for x in re.findall(r"[^\W\d_]+", t)]
    if woerter and (woerter[0] in _KAMM_OHNE_PERSONENBEZUG or all(x in _KAMM_OHNE_PERSONENBEZUG for x in woerter)):
        return "neutral"                          # "Anzahl der Fahrzeuge", "Betrag in EUR"
    index = w.index("vertragsdaten")
    try:
        if index is not None and index.eintrag_fuer(t) is not None:
            return "neutral"
    except Exception:
        pass
    # verlesen ("Vornamein)", "Hausar.", "Amitl, Kennzeichen"): Ähnlichkeit zu einem Listen-Etikett
    klein = t.casefold()
    for art in _KAMM_ARTEN_PERSON + ("vertragsdaten",):
        for eintrag in _kamm_etikett_liste(w, art):
            if abs(len(eintrag) - len(klein)) > max(3, len(klein) // 4):
                continue
            vergleich = difflib.SequenceMatcher(None, klein, eintrag)
            if vergleich.real_quick_ratio() >= KAMM_AEHNLICH and vergleich.quick_ratio() >= KAMM_AEHNLICH \
                    and vergleich.ratio() >= KAMM_AEHNLICH:
                return "neutral" if art == "vertragsdaten" else "person"
    return None


_KAMM_LISTEN: dict = {}


def _kamm_etikett_liste(w: _Wissen, art: str) -> tuple:
    """Einträge einer Etikettenliste, klein und ohne Zusätze in Klammern (zwischengespeichert)."""
    if art not in _KAMM_LISTEN:
        eintraege = ()
        try:
            if w.modul is not None:
                eintraege = tuple(dict.fromkeys(_kamm_etikett_text(e).casefold()
                                                for e in w.modul.liste(f"etiketten_{art}") if len(e) >= 3))
        except Exception:
            eintraege = ()
        _KAMM_LISTEN[art] = tuple(e for e in eintraege if len(e) >= 3)
    return _KAMM_LISTEN[art]


def _kamm_woerter(m) -> list:
    """[(x0, y0, x1, y1, text)] der Wörter des Seitenmodells (Zeichenboxen)."""
    aus = []
    for z in m.zeilen:
        for t in re.finditer(r"\S+", m.text[z.start:z.ende]):
            rs = []
            for i in range(z.start + t.start(), z.start + t.end()):
                g = m.abbildung[i] if i < len(m.abbildung) else -1
                if g >= 0:
                    rs.append(m.zeichen[g].rect)
            if rs:
                aus.append((min(r.x0 for r in rs), min(r.y0 for r in rs), max(r.x1 for r in rs), max(r.y1 for r in rs),
                            t.group(0)))
    return aus


def _kamm_etikett(woerter: list, feld: dict, felder: list, kw: _Wissen | None = None) -> str:
    """Text des Feldnamens: die Wörter links in derselben Zeile wie das erste Kästchen bis zur nächsten großen Lücke,
    sonst die Zeile darüber über dem Anfang des Felds. "" ohne Feldnamen. Wörter in einem Feld zählen nicht (Kästchen,
    nicht der Rahmen: ein schräges Feld reicht mit seinem Rahmen in die Zeile darüber)."""
    x0, y0, _, y1 = kammraster.kopfkasten(feld)
    x1 = feld["rahmen"][2]
    hoehe = max(y1 - y0, 4.0)
    frei = [w for w in woerter if not any(kammraster.im_feld(f, (w[0] + w[2]) / 2, (w[1] + w[3]) / 2) for f in felder)]
    links = sorted((w for w in frei if y0 - 0.2 * hoehe <= (w[1] + w[3]) / 2 <= y1 + 0.2 * hoehe
                    and w[2] <= x0 + 1.5 and x0 - w[2] <= KAMM_ETIKETT_LINKS_PT), key=lambda w: w[0])
    if links:
        gruppe = [links[-1]]
        for w in reversed(links[:-1]):
            h = max(w[3] - w[1], gruppe[0][3] - gruppe[0][1], 4.0)
            if gruppe[0][0] - w[2] > 2.5 * h:
                break
            gruppe.insert(0, w)
        return " ".join(w[4] for w in gruppe)
    oben = [x for x in frei if x[3] <= y0 + 1.5 and y0 - x[3] <= KAMM_ETIKETT_OBEN * hoehe
            and x0 - 10.0 <= x[0] <= x0 + 0.5 * (x1 - x0)]
    oben_text = ""
    if oben:
        unterkante = max(x[3] for x in oben)
        oben_text = " ".join(x[4] for x in sorted((x for x in frei if abs(x[3] - unterkante) <= 0.5 * max(x[3] - x[1], 4.0)
                                                   and x0 - 10.0 <= x[0] <= x1), key=lambda x: x[0]))
    # Feldname unter dem Feld, klar näher als der Text darüber (Feldname des Felds davor; Abnahme 5 A5-07) – nicht bei
    # gleichem Abstand, nicht der Feldname eines Felds darunter und nicht gegen einen Feldnamen darüber mit
    # Personenbezug (dieselbe Wahl wie die Erkennung, kammfelder.etikett_text_zum_feld; Abnahme 6 A6-07, A6-08)
    unten = [x for x in frei if x[1] >= y1 - 1.5 and x[1] - y1 <= KAMM_ETIKETT_OBEN * hoehe
             and x0 - 10.0 <= x[0] <= x0 + 0.5 * (x1 - x0)]
    # Nachbesserung 9 (Abnahme 7 A7-13): Lage der Feldnamen der Seite nach ihrem Rand – dieselbe Wahl wie die Erkennung
    # (kammfelder.etikett_text_zum_feld)
    lage = kammraster.feldnamen_lage(felder, [(x[0], x[1], x[2], x[3]) for x in frei])
    if lage == "unten" and unten:
        oberkante = min(x[1] for x in unten)
        unten_text = " ".join(x[4] for x in sorted((x for x in frei if abs(x[1] - oberkante) <= 0.5 * max(x[3] - x[1], 4.0)
                                                    and x0 - 10.0 <= x[0] <= x1), key=lambda x: x[0]))
        if not kammfelder_klammer_hinweis(unten_text):
            return unten_text
    if lage == "oben" and oben_text:
        return oben_text
    oben_fremd = False
    if oben:
        unterkante_o = max(x[3] for x in oben)
        zeile_o = [x for x in frei if abs(x[3] - unterkante_o) <= 0.5 * max(x[3] - x[1], 4.0) and x0 - 10.0 <= x[0] <= x1]
        oben_fremd = bool(zeile_o) and kammraster.gehoert_zum_feld_darueber(
            feld, felder, min(x[1] for x in zeile_o), max(x[3] for x in zeile_o))
    if unten and (not oben or oben_fremd
                  or min(x[1] for x in unten) - y1 < KAMM_UNTEN_NAEHER * (y0 - max(x[3] for x in oben))) \
            and not kammraster.gehoert_zum_feld_darunter(feld, felder, min(x[1] for x in unten),
                                                         max(x[3] for x in unten)):
        oberkante = min(x[1] for x in unten)
        zeile = sorted((x for x in frei if abs(x[1] - oberkante) <= 0.5 * max(x[3] - x[1], 4.0)
                        and x0 - 10.0 <= x[0] <= x1), key=lambda x: x[0])
        unten_text = " ".join(x[4] for x in zeile)
        hinweis = bool(oben_text) and kammfelder_klammer_hinweis(unten_text)
        if not hinweis and (oben_fremd or not (kw is not None and oben_text and _kamm_etikett_art(kw, oben_text) == "person"
                                               and _kamm_etikett_art(kw, unten_text) != "person")):
            return unten_text
    return oben_text


KAMM_UNTEN_NAEHER = 0.8


def _kamm_uebergeordnet(woerter: list, feld: dict, felder: list) -> str:
    """Text vor einem Feld mit Teil-Feldnamen (Tag, Monat, Jahr; kammraster.teil_etikett): alle Wörter links in
    derselben Zeile außerhalb der Felder ("Geburtsdatum Tag Monat Jahr"), sonst die beiden Zeilen darüber – der
    übergeordnete Feldname bestimmt, ob die Teile Personenangaben sind (Abnahme 4 AB4-01)."""
    x0, y0, _, y1 = kammraster.kopfkasten(feld)
    hoehe = max(y1 - y0, 4.0)
    frei = [w for w in woerter if not any(kammraster.im_feld(f, (w[0] + w[2]) / 2, (w[1] + w[3]) / 2) for f in felder)]
    links = sorted((w for w in frei if y0 - 0.3 * hoehe <= (w[1] + w[3]) / 2 <= y1 + 0.3 * hoehe
                    and w[2] <= x0 + 1.5), key=lambda w: w[0])
    # erst die Zeile selbst: hat sie einen eigenen Feldnamen außer Teil-Feldnamen ("Letzte Hauptuntersuchung ⇥ Jahr"),
    # zählt nur er – die Zeile darüber nur ohne ihn (Abnahme 5 AB5U-03)
    if any(any(c.isalpha() for c in w[4]) and not kammraster.teil_etikett(w[4].strip(".:;,()")) for w in links):
        return " ".join(w[4] for w in links)
    oben = sorted((w for w in frei if w[3] <= y0 + 1.5 and y0 - w[3] <= 3.0 * hoehe and w[0] <= x0 + hoehe),
                  key=lambda w: (w[1], w[0]))
    return " ".join(w[4] for w in links + oben)


# Feldname mit einer Einheit oder Summe ("Wohnfläche (m²)", "Progression in %", "Unfallrente monatlich",
# "Invaliditätsgrundsumme"): ein reiner Zahlen- oder Betragswert darin ist keine Personenangabe (Abnahme 4 AB4U-07)
_KAMM_MENGE_ETIKETT_RE = re.compile(r"(?i)m²|m2\b|qm\b|%|prozent|progression|\beur\b|€|summe|betrag|rente\b|"
                                    r"rente[ \t]|beitrag|fläche|flaeche|anzahl|menge|monatlich|jährlich|jaehrlich|"
                                    r"stück|stueck|leistung|kw\b|ps\b")
_KAMM_GEBURT_RE = re.compile(r"(?i)geb(?:urt|\.|\b)")
_KAMM_ZAHLENWERT_RE = re.compile(r"\d{1,3}(?:[.]?\d{3}){0,2}(?:[,.]\d{1,2})?%?|\d{1,6}")


def _kammfelder_pruefen(seite, m, schwaerzungen, pruefung, gemeldet=(), original=(), frei=None) -> list:
    """Gefüllte Kammfelder der Ausgabe, deren Inhalt nicht geschwärzt ist (kammraster.py, eigenes Rendering mit
    KAMM_DPI): Verdacht, wenn der Feldname nach Personenangaben aussieht (Person, Anschrift, Kontakt, Kennung,
    Geburtsdatum – auch verlesen), wenn kein Feldname zu erkennen ist oder wenn die OCR den Inhalt nicht liest. Ohne
    Verdacht bleiben leere Felder, geschwärzte Kästchen und Felder mit einem Feldnamen ohne Personenbezug (Datum,
    Anzahl, Betrag, Tarif …). original: Kammfelder des Originals (OCR der Analyse, Seitenkoordinaten) – sie gelten
    mit ihrer Füllung vor einem Feld, das die Prüfung an derselben Stelle selbst findet; nur so bleibt ein Feld
    geprüft, dessen Linien die Schwärzungen in der Ausgabe größtenteils verdecken. frei: Liste, in die die Felder
    mit Feldnamen ohne Personenbezug und Wert in dessen Form kommen (Seitenkoordinaten). Ohne numpy: [] (die übrigen
    Regeln gelten weiter)."""
    if not kammraster.verfuegbar():
        return []
    try:
        matrix = fitz.Matrix(KAMM_DPI / 72.0, KAMM_DPI / 72.0)
        pix = seite.get_pixmap(matrix=matrix, colorspace=fitz.csGRAY, alpha=False)
        grau = _ocr._grauwerte(pix)
        felder = kammraster.kammfelder_finden(grau, KAMM_DPI)
        if not felder and not original:
            return []
        kammraster.linien_entfernen(grau, felder)
        felder = kammraster.fuellung_bestimmen(grau, felder, KAMM_DPI)
    except Exception:
        return []
    rueck = ~matrix

    def seitenrect(r):
        q = fitz.Rect(r[0] + pix.x, r[1] + pix.y, r[2] + pix.x, r[3] + pix.y) * rueck
        q.normalize()
        return q

    woerter = _kamm_woerter(m)
    platzhalter = [fitz.Rect(r) for r in schwaerzungen or ()]
    seiten_felder = [{"rahmen": tuple(seitenrect(kammraster.feld_bereich(f))),
                      "kaesten": [tuple(seitenrect(k)) for k in f.kaesten], "gefuellt": list(f.gefuellt)}
                     for f in felder]
    for f in original or ():
        try:
            feld = {"rahmen": tuple(float(v) for v in f["rahmen"]),
                    "kaesten": [tuple(float(v) for v in k) for k in f["kaesten"]],
                    "gefuellt": [bool(g) for g in f["gefuellt"]]}
        except Exception:
            continue
        if len(feld["kaesten"]) != len(feld["gefuellt"]) or not feld["kaesten"]:
            continue
        r = fitz.Rect(feld["rahmen"])
        seiten_felder = [g for g in seiten_felder
                         if abs(fitz.Rect(g["rahmen"]) & r) < 0.5 * min(abs(fitz.Rect(g["rahmen"])), abs(r))]
        seiten_felder.append(feld)
    bekannt = [fitz.Rect(r) for v in gemeldet or () for r in (v.rechtecke or ())]
    aus = []
    for feld in seiten_felder:
        sichtbar = []
        for k, gefuellt in zip(feld["kaesten"], feld["gefuellt"]):
            if not gefuellt:
                continue
            r = fitz.Rect(k)
            flaeche = max(abs(r), 0.01)
            if any(abs(r & s) >= KAMM_GESCHWAERZT * flaeche for s in platzhalter):
                continue                              # geschwärzt
            sichtbar.append(r)
        if not sichtbar:
            continue
        etikett = _kamm_etikett(woerter, feld, seiten_felder, pruefung.w)
        art = _kamm_etikett_art(pruefung.w, etikett)
        if art != "person" and kammraster.teil_etikett(etikett):
            # "Geburtsdatum ⇥ Tag [..] Monat [..] Jahr [....]": der übergeordnete Feldname zählt (AB4-01); "Datum"
            # allein nur unter einem Geburts-Feldnamen ("Geburt ⇥ Datum [..] Ort [..]", nicht "Name … Datum")
            ueber = _kamm_uebergeordnet(woerter, feld, seiten_felder)
            if _kamm_etikett_art(pruefung.w, ueber) == "person" and (kammraster.teil_ohne_datum(etikett)
                                                                     or _KAMM_GEBURT_RE.search(ueber)):
                art = "person"
        gelesen = all(any(min(r.x1, w[2]) - max(r.x0, w[0]) >= 0.4 * r.width
                          and min(r.y1, w[3]) - max(r.y0, w[1]) >= 0.3 * r.height for w in woerter) for r in sichtbar)
        wert = "".join(w[4] for w in woerter
                       if kammraster.im_feld(feld, (w[0] + w[2]) / 2, (w[1] + w[3]) / 2))
        if gelesen and kammraster.ausfuellhinweis(wert):
            continue                                  # vorgedruckter Hinweis ("TTMMJJJJ") oder Kreuzchen (AB4U-02/03)
        if art == "person":
            grund = GRUND_KAMMFELD
        elif art is None and gelesen and _KAMM_MENGE_ETIKETT_RE.search(etikett) \
                and _KAMM_ZAHLENWERT_RE.fullmatch(re.sub(r"[\s|]+", "", wert)):
            if frei is not None:
                frei.append(feld)                     # frei wie ein Wert in Form seines Feldnamens: auch die
            continue                                  # Textregeln melden "Wohnfläche (m²)" mit "120" nicht (AB4U-07)
        elif kammraster.wert_ohne_personenbezug(etikett, wert):
            if frei is not None:
                frei.append(feld)
            continue                                  # Feldname ohne Personenbezug, Wert in dessen Form
        elif not gelesen:
            grund = GRUND_KAMMFELD_UNGELESEN
        elif art == "neutral":
            continue                                  # gelesen: die Regeln für den Text prüfen den Wert
        else:
            grund = GRUND_KAMMFELD_UNBEKANNT
        umriss = fitz.Rect(sichtbar[0])
        for r in sichtbar[1:]:
            umriss |= r
        if any(abs(umriss & b) >= 0.5 * max(abs(umriss), 0.01) for b in bekannt):
            continue                                  # dort meldet schon eine andere Regel
        bekannt.append(umriss)
        aus.append(Verdacht(m.nr, -1, -1, "Kammfeld", grund, [umriss]))
    return aus


def _seite_nachweislich_leer(seite) -> bool:
    """Steht auf der Scan-Seite nachweislich nichts (leere Rückseite)? Nur dann ist „die OCR hat (fast) nichts
    gelesen“ kein Seitenverdacht. Dasselbe Maß wie beim Status der Schwärzung (analyse.seite_nachweislich_leer: jedes
    Pixel deutlich dunkler als das Papier, mit einem ebensolchen Nachbarn – sieht auch hell gedruckten Text und
    Bleistift). Befund Runde 3b: das frühere eigene Maß (Anteil der Pixel dunkler als Grau 180 bei 50 dpi über 0,0003)
    hielt gut lesbaren hellen Druck (Grau 150/160) für „keine Tinte“ – ein solcher Scan, auf dem die OCR nichts las,
    verließ die Prüfung ohne Seitenverdacht. Ein Pixelmaß, keine Erkennung: die Unabhängigkeit der Prüfung (Modulkopf)
    bleibt gewahrt. Spät importiert (kein Importzyklus mit analyse); im Zweifel (jeder Fehler, auch beim Import, und
    jede Antwort außer einem klaren Ja): nicht leer – die Seite bleibt Verdacht."""
    try:
        from .analyse import seite_nachweislich_leer
        return seite_nachweislich_leer(seite) is True
    except Exception:
        return False


def _rauschanteil(woerter: list) -> float:
    """Anteil der OCR-Wörter, die nur Bruchstücke sind (Striche, einzelne Zeichen, Satzzeichen)."""
    if not woerter:
        return 0.0
    rausch = 0
    for w in woerter:
        t = str(w[4]).strip()
        if len(t) <= 1 or not any(c.isalnum() for c in t) or re.fullmatch(r"[|\\/.,:;'‚’`´^°=_~-]+\w?", t):
            rausch += 1
    return rausch / len(woerter)


def _lesung_unplausibel(woerter) -> bool:
    """Ist die OCR-Lesung einer Scan-Seite Buchstabensalat (verdrehte Seite, Handschrift, unleserlich)?
    Maß und Schwellen der OCR selbst (anonymisierer.ocr: Anteil "starker" Wörter – häufige Wörter, Daten,
    Beträge …; aufrechte Seiten 0,12-0,60, verdrehte 0,00-0,02): ab MIN_TOKENS_WARNUNG Wörtern unplausibel,
    wenn die OCR die Lesung nicht als plausibel gelten ließe. Nötig, weil die Kontroll-OCR der Ausgabe mit der
    Ausrichtung des Originals liest und das selbst nicht meldet – hat schon die Analyse die Seite nicht lesen
    können, liest die Prüfung sonst denselben Salat, und keine Regel greift verlässlich."""
    bewertung = _ocr._lesung_bewerten([w[4] for w in woerter])
    return bewertung["tokens"] >= _ocr.MIN_TOKENS_WARNUNG and not _ocr._plausibel(bewertung)


def _personen_schwaerzungen(woerter: list, schwaerzungen: list) -> list:
    """Schwärzungsrechtecke, in denen die Kontroll-OCR einen (verlesenen) Personen-Platzhalter liest ("IPERSONAI",
    "|PERSON A|") – vor _ohne_platzhalter, das diese Wörter entfernt (Abnahme 4 AB4-14)."""
    aus = []
    for r in schwaerzungen:
        for w in woerter:
            mx, my = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
            if r.x0 <= mx <= r.x1 and r.y0 <= my <= r.y1 and _OCR_PERSONEN_PLATZHALTER_RE.search(str(w[4])):
                aus.append(fitz.Rect(r))
                break
    return aus


def _ohne_platzhalter(woerter: list, boxen: list) -> list:
    """OCR-Wörter ohne die mitgelesenen Platzhalter (Wortmitte im Platzhalter oder halb überdeckt)."""
    if not boxen:
        return woerter
    kaesten = [(b.x0, b.y0, b.x1, b.y1) for b in boxen]
    aus = []
    for w in woerter:
        x0, x1 = min(w[0], w[2]), max(w[0], w[2])
        y0, y1 = min(w[1], w[3]), max(w[1], w[3])
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        flaeche = max((x1 - x0) * (y1 - y0), 1e-6)
        verdeckt = False
        for bx0, by0, bx1, by1 in kaesten:
            if bx0 <= mx <= bx1 and by0 <= my <= by1:
                verdeckt = True
                break
            breite, hoehe = min(x1, bx1) - max(x0, bx0), min(y1, by1) - max(y0, by0)
            if breite > 0 and hoehe > 0 and breite * hoehe >= 0.5 * flaeche:
                verdeckt = True
                break
        if not verdeckt:
            aus.append(w)
    return aus


def _kasten(w) -> tuple:
    return min(w[0], w[2]), min(w[1], w[3]), max(w[0], w[2]), max(w[1], w[3])


def _nur_in_analyse(analyse: list, kontrolle: list, boxen: list) -> list:
    """Sicherheitsnetz der Kontroll-OCR (Torverletzung V-T7-02, GT-01): Wörter, die die Texterkennung der ANALYSE auf
    einer geänderten Scan-Seite außerhalb jeder Schwärzung und jedes Platzhalters gelesen hat und die die zweite
    Texterkennung der AUSGABE an ihrer Stelle nicht liest (die Schwärzungen daneben ändern deren Zeilenbildung: „14467“
    im eigenen PLZ-Feld stand im Bild, die Kontroll-OCR las es nicht mehr). Ein Wort gilt als gelesen, wenn sich ein
    Wort der Kontroll-OCR mit mindestens 30 % der kleineren Fläche mit ihm deckt."""
    sichtbar = [tuple(w) for w in _ohne_platzhalter([tuple(x) for x in analyse or ()], boxen)
                if len(w) >= 5 and str(w[4]).strip()]
    if not sichtbar:
        return []
    kaesten = sorted(_kasten(w) for w in kontrolle or () if len(w) >= 5 and str(w[4]).strip())
    anfaenge = [k[1] for k in kaesten]
    hoehe = max((k[3] - k[1] for k in kaesten), default=0.0)
    aus = []
    for w in sichtbar:
        x0, y0, x1, y1 = _kasten(w)
        flaeche = max((x1 - x0) * (y1 - y0), 1e-6)
        gelesen = False
        for i in range(bisect_left(anfaenge, y0 - hoehe), bisect_right(anfaenge, y1)):
            kx0, ky0, kx1, ky1 = kaesten[i]
            breite, hoch = min(x1, kx1) - max(x0, kx0), min(y1, ky1) - max(y0, ky0)
            if breite > 0 and hoch > 0 and breite * hoch >= 0.3 * min(flaeche, max((kx1 - kx0) * (ky1 - ky0), 1e-6)):
                gelesen = True
                break
        if not gelesen:
            aus.append(w)
    return aus


def _netz_verdacht(seite, nr: int, woerter: list, quelle: str, w, platzhalter, nie, abgewaehlt, profil, felder,
                   schwaerzungen, aktive, vorhanden: list) -> list:
    """Verdacht an den Wörtern, die nur die Analyse-OCR las (_nur_in_analyse): dieselben Regeln wie für die Seite, auf
    einem Seitenmodell nur aus diesen Wörtern (ohne Bildprüfungen); nur Stellen, die eines dieser Wörter berühren und
    noch keinen Verdacht an derselben Lage haben."""
    m = sm.seite_aufbauen(seite, nr, ocr_woerter=woerter, ocr_quelle=quelle)
    netz = _seite_pruefen(m, w, platzhalter or (), nie or (), abgewaehlt or (), profil, felder or (), schwaerzungen,
                          aktive=aktive)
    kaesten = [fitz.Rect(_kasten(x)) for x in woerter]
    alt = [fitz.Rect(r) for v in vorhanden for r in (v.rechtecke or ())]
    aus = []
    for v in netz:
        rects = [fitz.Rect(r) for r in (v.rechtecke or ())]
        if v.start < 0 or not any(r.intersects(k) for r in rects for k in kaesten):
            continue
        if any(r.intersects(a) for r in rects for a in alt):
            continue
        aus.append(v)
    return aus


def restrisiko_pruefen(ausgabe_pfad, ocr=None, platzhalter=None, profil: str = "hoch", nie=None, wissen=None, *,
                       ocr_modus=None, winkel=None, bildbereiche=None, ocr_woerter=None, abgewaehlt=None,
                       felder=None, abbruch=None, aktive=None, kammfelder=None, analyse_woerter=None,
                       organe: bool = True) -> list:
    """Prüft die AUSGABE unabhängig von der Erkennung auf übrig gebliebene personenbezogene Daten.

    ausgabe_pfad: geschwärzte PDF; ocr: OcrDienst (oder ein Ersatz mit woerter()); platzhalter: Ersatztexte des
    Laufs (nie Verdacht); profil: Schutzstufe (die Prüfung ist in jeder Stufe gleich empfindlich); nie: NIE-Liste
    der Nutzerin; wissen: Modul der Wissensbasis (Standard: anonymisierer.wissen).
    Von der Schwärzung zusätzlich übergeben (alle optional): ocr_modus {Seite: "seite"|"bilder"} und
    bildbereiche {Seite: [Rect]} aus dem Modell des Originals, winkel {Seite: Grad} (Ausrichtung des Originals –
    die Kontroll-OCR der Selbstkontrolle liegt damit schon im Zwischenspeicher), ocr_woerter {Seite: Wörter}
    für unveränderte Seiten (OCR der Analyse, kein zweiter OCR-Lauf), abgewaehlt [(Seite, Text)] (bewusst
    nicht geschwärzte Stellen), felder [Feld] (Formularfelder des Originals), abbruch (threading.Event), aktive
    (die gewählten Kategorien der Analyse: eine abgewählte Kategorie wie Religion ist kein Rest, Gegenprüfung V1),
    kammfelder {Seite: [{"rahmen", "kaesten", "gefuellt"}]} (Kammfelder der Scan-Seiten des Originals aus der OCR,
    Seitenkoordinaten: Lage und Füllung der Kästchen – in der Ausgabe verdecken Schwärzungen die Linien),
    analyse_woerter {Seite: Wörter} (OCR der Analyse für GEÄNDERTE Scan-Seiten: was sie außerhalb der Schwärzungen las
    und die Kontroll-OCR nicht, prüft das Sicherheitsnetz _nur_in_analyse mit), organe=False (die Analyse hat Nr. 6
    für das Dokument gesperrt – Kunde bzw. Immer-Liste in einer Organzeile –, der Verdacht in Organ-Aufzählungen
    bleibt; Abnahme 10, A10-L01).
    Rückgabe: Liste von Verdacht (seite 0-basiert, Rechtecke in Seitenkoordinaten nach remove_rotation)."""
    pfad = Path(ausgabe_pfad)
    w = _Wissen(wissen if wissen is not None else _wissen_laden())
    abgewaehlt_je_seite: dict = {}
    for eintrag in abgewaehlt or ():
        try:
            nr, text = (eintrag["seite"], eintrag["text"]) if isinstance(eintrag, dict) else eintrag
            abgewaehlt_je_seite.setdefault(int(nr), []).append(str(text))
        except Exception:
            continue
    felder_je_seite: dict = {}
    for feld in felder or ():
        try:
            nr = feld["seite"] if isinstance(feld, dict) else feld.seite
            felder_je_seite.setdefault(int(nr), []).append(feld)
        except Exception:
            continue
    verdacht: list = []
    doc = fitz.open(pfad)
    try:
        for nr in range(len(doc)):
            if abbruch is not None and abbruch.is_set():
                raise sm.Abgebrochen()
            seite = doc[nr]
            if seite.rotation:
                seite.remove_rotation()
            modus = ocr_modus.get(nr, "nein") if ocr_modus is not None else sm.ocr_entscheidung(seite)
            woerter, quelle, kontroll_ocr = None, "ocr", False
            if modus in ("seite", "bilder"):
                quelle = "ocr" if modus == "seite" else "bild"
                if ocr_woerter is not None and nr in ocr_woerter:
                    woerter = [tuple(x) for x in ocr_woerter[nr]]
                elif ocr is not None:
                    kontroll_ocr = True
                    if modus == "seite":
                        w_nr = winkel.get(nr) if isinstance(winkel, dict) else winkel
                        woerter = _ocr_woerter_holen(ocr, pfad, nr, winkel=w_nr)
                    else:
                        bereiche = (bildbereiche or {}).get(nr) if bildbereiche is not None else None
                        if bereiche is None:
                            bereiche = sm.bildbereiche(seite)
                        woerter = []
                        for bereich in bereiche:
                            woerter += _ocr_woerter_holen(ocr, pfad, nr, clip=fitz.Rect(bereich))
            schwaerzungen = _schwaerzungsrechtecke(seite)
            personen_schwaerzungen = []
            nur_analyse = []
            if modus in ("seite", "bilder"):
                boxen = _platzhalter_boxen(seite, nr, platzhalter) + schwaerzungen
                if kontroll_ocr and (analyse_woerter or {}).get(nr):
                    nur_analyse = _nur_in_analyse(analyse_woerter[nr], woerter, boxen)
                if woerter:
                    personen_schwaerzungen = _personen_schwaerzungen(woerter, schwaerzungen)
                    woerter = _ohne_platzhalter(woerter, boxen)
                if modus == "seite" and len(woerter or []) < SCAN_MIN_WOERTER:
                    # (fast) nichts gelesen – auch ganz ohne OCR (woerter None): Verdacht, außer die Seite ist
                    # nachweislich leer. Rauschen und Buchstabensalat bewerten erst ab viel mehr Wörtern.
                    if not _seite_nachweislich_leer(seite):
                        verdacht.append(Verdacht(nr, -1, -1, f"Seite {nr + 1}", GRUND_SEITE_UNGELESEN, []))
                elif modus == "seite" and len(woerter) >= SCAN_RAUSCHEN_MIN_WOERTER \
                        and _rauschanteil(woerter) > SCAN_RAUSCHEN_MAX:
                    verdacht.append(Verdacht(nr, -1, -1, f"Seite {nr + 1}", GRUND_SEITE_RAUSCHEN, []))
                elif modus == "seite" and _lesung_unplausibel(woerter):
                    verdacht.append(Verdacht(nr, -1, -1, f"Seite {nr + 1}", GRUND_SEITE_UNPLAUSIBEL, []))
            m = sm.seite_aufbauen(seite, nr, ocr_woerter=woerter, ocr_quelle=quelle)
            # Ausrichtung und Schräglage der OCR (10-Tupel) – dieselben, mit denen das Seitenmodell die Zeilen bildet
            ausrichtung = _ocr.ausrichtung_der_woerter(woerter) if any(len(x) >= 10 for x in woerter or ()) else None
            seite_verdacht = _seite_pruefen(m, w, platzhalter or (), nie or (), abgewaehlt_je_seite.get(nr, ()), profil,
                                            felder_je_seite.get(nr, ()), schwaerzungen,
                                            scan_seite=seite if modus == "seite" else None, ausrichtung=ausrichtung,
                                            aktive=aktive, kammfelder=(kammfelder or {}).get(nr) or (),
                                            personen_schwaerzungen=personen_schwaerzungen, organe_frei=organe)
            if nur_analyse:
                seite_verdacht += _netz_verdacht(seite, nr, nur_analyse, quelle, w, platzhalter, nie,
                                                 abgewaehlt_je_seite.get(nr, ()), profil, felder_je_seite.get(nr, ()),
                                                 schwaerzungen, aktive, seite_verdacht)
            verdacht += seite_verdacht
    finally:
        doc.close()
    return verdacht
