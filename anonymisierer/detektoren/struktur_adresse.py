"""Anschriften: »struktur.adressblock«, »struktur.anschriftfeld« und die Firmen-Entscheidung für die
Muster »muster.strasse« / »muster.plzort« (Vertrag Abschnitt 3, Gutachten EQ-15).

Kunde oder Organisation? Anschriften von Versicherern, Banken, Behörden und Firmen sind keine
Personendaten; schwärzt man sie, verliert die KI den Zusammenhang und die Nutzerin muss sie einzeln
abhaken. Ein Anschriftenteil gehört zu einer Organisation, wenn seine Zeile, sein Block oder (bei
einem Block ohne Person) der Block direkt darüber eine Rechtsform (GmbH, AG, VVaG, a.G. …), ein
Organisationswort (…versicherung, …kasse, Bank, Amtsgericht, Kundenservice …), Registerangaben (HRB,
Sitz, Vorstand, USt-IdNr.), eine Web-Adresse oder eine Organisation der Erlaubnisliste
(wissen.ist_allowlist, daten/versicherer_und_organisationen.txt) enthält – und keine Anredezeile
(Herrn, Frau, Familie) dabeisteht. Kundenanschriften gehen IMMER weg. Ein Kundendatenblock (Formularzeilen mit
Personen-Feldname und Namen bzw. Geburtsdatum, etwa im EDV-Ausdruck "VERSICHERUNGSNEHMER   HAAS, FIETE") ist nie
Briefkopf: Registerwörter darin ("BANKVERBINDUNG") und der Firmenkopf darüber machen seine Anschrift nicht zur
Firmenanschrift (personen_formzeile).

Umsetzung: »muster.strasse« und »muster.plzort« werden mit ersetzt=True neu registriert – dieselben
Muster, aber als Stellen (muster.stellen; keine Stelle über einen Spaltentrenner, dazu die zeilenweise
Lesart; ohne Stellen-Schnittstelle der bisher registrierte Detektor), danach entfallen Treffer in
Firmenkontext und offensichtliche Fehlgriffe ("HRB 16963 / Vorstand" ist keine PLZ mit Ort). Unbekannte Firmen-
anschriften (Firmenhinweis, aber keine Organisation der Erlaubnisliste) bleiben stehen und werden als
Vorschlag in dok.struktur_vorschlaege vermerkt, damit die Oberfläche sie zeigen kann.

»struktur.adressblock«: Block bzw. Zeilenfolge, deren letzte Zeile PLZ + Ort ist (auch Postfach, c/o,
eingerückte "neue Anschrift"), und Zeilen mit Trennern ("Name · Straße 1 · 12345 Ort", "Name, Straße 1,
12345 Ort, Tel. …"): die Zeile davor ist die Straße – auch ohne Straßenwort ("Alt-Moabit 63", "Platz
der Republik 99 a") –, die Zeilen davor sind Namen.
»struktur.anschriftfeld«: das Anschriftfeld nach DIN 5008 (Form A: 27–72 mm, Form B: 45–90 mm von oben,
20–105 mm von links, ±8 mm Toleranz) auf der ersten Seite und Seiten mit Briefkopf: Empfängerzeilen
(ohne Anrede- und Firmenzeilen) sind Namen, Straße, Ort.
"""

from __future__ import annotations

import bisect
import functools
import re

from ..seitenmodell import SPALTENTRENNER
from . import REGISTER, Treffer, detektor, registrieren
from .struktur import (_GREMIUM_RE, _ORG_ROLLEN_RE, HAUSNUMMER_VOR_PLZ_RE, STRASSENNAME_ALLEIN_RE, adresszusatz,
                       etiketten_ab, lage, namen_spanne, ort_verlaengern, plz_ort_kappen,
                       plz_ort_spannen, strasse_spanne, _muster, _wissen)

MM = 72 / 25.4

# Rechtsformen und Organisationswörter (ganze Wörter bzw. Wortenden; der Wortanfang davor höchstens 40 Zeichen – auf
# einer Zeile aus Tausenden "Ab-Ab-…" sonst quadratisch, Gegenprüfung L3)
_RECHTSFORM_RE = re.compile(
    r"(?<![\wäöüß])(?:GmbH|gGmbH|mbH|AG|KG|KGaA|OHG|oHG|GbR|SE|eG|e\.[ ]?G\.|e\.[ ]?V\.|a\.[ ]?G\.|VVaG|"
    r"V\.a\.G\.|AöR|KdöR|Ltd\.?|Inc\.?|Corp\.?|S\.A\.|S\.p\.A\.|B\.V\.|N\.V\.|PartG(?:mbB)?|UG)(?![\wäöüß])"
    r"|&[ ]?Co\.")
_ORGANISATION_RE = re.compile(
    r"(?i)(?<![\wäöüß])[\wäöüß\-]{0,40}(?:versicherung|versicherungen|versicherungs-ag|assekuranz|kasse|bank|"
    r"genossenschaft|gericht|finanzamt|landratsamt|bürgeramt|standesamt|stadtverwaltung|gemeindeverwaltung|"
    r"kreisverwaltung|ministerium|bundesamt|landesamt|jobcenter|polizeipräsidium|polizeidirektion|"
    r"polizeiinspektion|polizeirevier|klinikum|krankenhaus|universität|hochschule|stiftung|verband|kammer|"
    r"kundenservice|servicecenter|service-center|hauptverwaltung|niederlassung|geschäftsstelle|direktion|"
    r"versicherungsgruppe|konzern|holding|rentenversicherung)(?![\wäöüß])"
    r"|(?<![\wäöüß])(?:www\.|https?://)|service-?telefon|hotline|(?<![\wäöüß])(?:HRB|HRA)(?![\wäöüß])|"
    r"amtsgericht|registergericht|handelsregister|sitz der gesellschaft|(?<![\wäöüß])sitz:|vorstand|"
    r"aufsichtsrat|geschäftsführ|ust-?id")
_ANREDE_ZEILE_RE = re.compile(r"^(?:An[ ]+)?(?:Herrn?|Frau|Familie|Fam\.|Eheleute|Herrn und Frau|Frau und Herrn|"
                              r"Herr und Frau)(?![\wäöüß])")
_TRENNER_RE = re.compile(r"[ ]+[·•|][ ]+|[ ]*[·•][ ]*|,[ ]+|[ ]+[-–][ ]+|[ ]+:[ ]+")
_REGISTER_DAVOR_RE = re.compile(r"(?i)(?:HRB|HRA|GnR|VR|PR|Nr\.?|Reg\.?|Register\w*|Amtsgericht[ \w]*)[ :]*$")


# ----------------------------------------------------------------------
# Firmenkontext je Seite
# ----------------------------------------------------------------------
_SEGMENT_RE = re.compile(r"[ ]*(?:[·•|,;:\t]|[ ][-–][ ])[ ]*")


# Sparte bzw. Produkt einer Versicherung als ein Wort ("Wohngebäudeversicherung", "Hausratversicherung",
# "Kfz-Versicherung", "Teilkasko", "Privathaftpflicht"): steht zwar in der Erlaubnisliste (Produktbegriffe), ist aber
# keine Organisation – eine Titelzeile "Wohngebäudeversicherung – Eigentümerwechsel" macht die Privat- oder
# Objektanschrift darunter nicht zur Firmenanschrift (Nachbesserung 9, Abnahme 7 A7U-04: dort ohne Meldung verworfen)
_SPARTE_RE = re.compile(r"(?i)(?:[\wäöüß]+-)?[\wäöüß]*(?:versicherung|versicherungen|kasko|haftpflicht|rechtsschutz|"
                        r"schutzbrief|police)")


@functools.lru_cache(maxsize=8192)
def _allowlist_in(zeile: str) -> bool:
    """Ist ein Abschnitt der Zeile (zwischen "·", ",", "|" …) ganz eine Organisation der Erlaubnisliste
    ("Debeka", "HUK-COBURG Allgemeine Versicherung AG", "Allianz Lebensversicherungs-AG")? Einzelne Wörter
    zählen nur, wenn sie kein Vor- oder Nachname sind; Kürzel der Liste (ING, AO) nur in Versalien und
    nicht als Teil eines Titels ("Dipl.-Ing.")."""
    if _wissen is None or not zeile.strip():
        return False
    if "  " in zeile:
        zeile = re.sub(r"[ ]{2,}", " ", zeile)       # lange Leerzeichenfolgen: Trennen bleibt linear (L3)
    try:
        for teil in _SEGMENT_RE.split(zeile):
            teil = teil.strip(" .()")
            if len(teil) < 3 or not any(c.isalpha() for c in teil) or any(c.isdigit() for c in teil):
                continue
            ohne_form = _RECHTSFORM_RE.sub("", teil).strip(" .,")
            kandidat = ohne_form or teil
            if not _wissen.ist_allowlist(kandidat):
                continue
            if kandidat == teil and _SPARTE_RE.fullmatch(kandidat):
                continue                              # Sparte, keine Organisation (Abnahme 7 A7U-04)
            woerter = kandidat.split()
            if len(woerter) == 1:
                w = woerter[0]
                eintrag = _wissen.index("versicherer_und_organisationen").eintrag_fuer(w) or ""
                if eintrag.isupper() and not w.isupper():
                    continue                          # "Ing" ist nicht die Bank ING
                if len(w) < 4 and not w.isupper():
                    continue
                if _wissen.ist_nachname(w) or _wissen.ist_vorname(w):
                    continue
            return True
    except Exception:
        return False
    return False


# Bestimmungswörter einer Versicherungssparte ("Hausratversicherung", "Kfz-Versicherung", "Wohngebäudeversicherung"):
# das Wort ist eine Sparte, keine Organisation (Nachbesserung 9, Abnahme 7 A7U-04) – nicht "Rentenversicherung" (die
# Deutsche Rentenversicherung ist eine Behörde) und kein Name ("Bayernversicherung", "Provinzial")
_SPARTE_STAMM_RE = re.compile(
    r"(?i)(?:hausrat|wohngebäude|wohngebaeude|gebäude|gebaeude|unfall|kinderunfall|seniorenunfall|haftpflicht|"
    r"privathaftpflicht|betriebshaftpflicht|berufshaftpflicht|tierhalterhaftpflicht|hundehalterhaftpflicht|"
    r"pferdehalterhaftpflicht|jagdhaftpflicht|haus-und-grundbesitzerhaftpflicht|kfz|kraftfahrt|kraftfahrzeug|auto|"
    r"motorrad|wohnmobil|oldtimer|fahrrad|e-bike|ebike|boots|rechtsschutz|verkehrsrechtsschutz|lebens|risikolebens|"
    r"kapitallebens|kranken|krankenzusatz|zahnzusatz|pflege|pflegezusatz|berufsunfähigkeits|berufsunfaehigkeits|"
    r"erwerbsunfähigkeits|erwerbsunfaehigkeits|reise|reiserücktritts|reiseruecktritts|reisekranken|auslandskranken|"
    r"tier|tierkranken|hunde|pferde|glas|elementar|elementarschaden|photovoltaik|bauherren|bauherrenhaftpflicht|"
    r"bauleistungs|gewässerschaden|gewaesserschaden|inhalts|geschäftsinhalts|geschaeftsinhalts|"
    r"betriebsunterbrechungs|cyber|handy|smartphone|elektronik|garantie|sach|vermögensschaden|vermoegensschaden|"
    r"d&o|wohnungs|mietausfall|leitungswasser|sturm|feuer)-?$")


def _nur_sparte(wort: str) -> bool:
    """Ist das Organisationswort eine Versicherungssparte ("Hausratversicherung", "Kfz-Versicherung")?"""
    m = re.fullmatch(r"(?i)([\wäöüß\-]+?)(?:versicherung|versicherungen)", wort)
    return m is not None and _SPARTE_STAMM_RE.fullmatch(m.group(1)) is not None


def firmen_beleg(zeile: str) -> str | None:
    """Art des Firmenbelegs einer Zeile: "rechtsform", "organisation", "allowlist" oder None. Eine Versicherungssparte
    allein ("Wohngebäudeversicherung – Eigentümerwechsel") ist kein Beleg (Nachbesserung 9, Abnahme 7 A7U-04: die
    Privat- oder Objektanschrift darunter blieb sonst still)."""
    if _RECHTSFORM_RE.search(zeile):
        return "rechtsform"
    if any(not _nur_sparte(m.group(0)) for m in _ORGANISATION_RE.finditer(zeile)):
        return "organisation"
    if _allowlist_in(zeile):
        return "allowlist"
    return None


# Ab dieser Länge bestimmt der Firmenkontext die Belege einer Zeile einmal (_LangeZeile) statt je Anschriften-Treffer
# den Zeilenanfang neu zu durchsuchen
_LANGE_ZEILE = 300
_WORTZEICHEN_RE = re.compile(r"[\wäöüß]")
_ZIFFER_RE = re.compile(r"\d")


class _LangeZeile:
    """Firmenbelege einer langen Zeile, einmal bestimmt, für firmen_beleg auf ihren Anfängen (Abnahme N11): der erste
    Treffer von Rechtsform und Organisationswort in der ganzen Zeile und die Abschnitte zwischen den Trennern
    (_SEGMENT_RE, wie _allowlist_in sie bildet) mit ihrem Ergebnis. Ein Anfang hat einen Beleg, wenn ein Treffer der
    ganzen Zeile vor dem Schnitt endet oder ein ganzer Abschnitt davor eine Organisation ist; nur wo der Schnitt in
    einem Treffer, mitten in einem Wort oder im letzten Abschnitt liegt, wird der Ausschnitt selbst geprüft – so bleibt
    das Ergebnis dasselbe wie firmen_beleg auf dem Ausschnitt, die Arbeit je Anfang aber klein."""

    def __init__(self, zt: str):
        self.zt = zt
        self.erste = [rx.search(zt) for rx in (_RECHTSFORM_RE, _ORGANISATION_RE)]
        self.trenner_anfang, self.trenner_ende, self.org_bis, self.ziffer = [], [], [], []
        pos, org = 0, False
        for t in list(_SEGMENT_RE.finditer(zt)) + [None]:
            ende = len(zt) if t is None else t.start()
            z = _ZIFFER_RE.search(zt, pos, ende)
            self.ziffer.append(z.start() if z is not None else None)    # erste Ziffer des Abschnitts
            if t is None:
                break
            org = org or _allowlist_in(zt[pos:ende])
            self.trenner_anfang.append(t.start())
            self.trenner_ende.append(t.end())
            self.org_bis.append(org)                    # ein Abschnitt bis zu diesem Trenner ist eine Organisation
            pos = t.end()

    def beleg_im_anfang(self, laenge: int) -> bool:
        zt = self.zt
        if laenge < len(zt) and laenge > 0 and _WORTZEICHEN_RE.match(zt, laenge):
            return bool(firmen_beleg(zt[:laenge]))      # Schnitt mitten im Wort: der Wortrest zählt nicht
        for m in self.erste:
            if m is not None and m.end() <= laenge:
                return True
            if m is not None and m.start() < laenge:
                return bool(firmen_beleg(zt[:laenge]))  # der Schnitt liegt im ersten Treffer
        # Abschnitte, deren Trenner ganz vor dem Schnitt liegt (drei Zeichen Abstand: ein angeschnittener Trenner wird
        # mit dem letzten Abschnitt geprüft)
        k = bisect.bisect_right(self.trenner_ende, laenge - 3) - 1
        if k >= 0 and self.org_bis[k]:
            return True
        a = self.trenner_ende[k] if k >= 0 else 0      # der angeschnittene Abschnitt k + 1 beginnt hier
        b = self.trenner_anfang[k + 1] if k + 1 < len(self.trenner_anfang) else len(zt)
        z = self.ziffer[k + 1]
        if z is not None and z < min(laenge, b):
            # mit einer Ziffer vor dem Schnitt ist der Abschnitt keine Organisation (_allowlist_in); bleibt nur ein
            # angeschnittener Trenner mit dem kurzen Rest dahinter
            return b < laenge and _allowlist_in(zt[b:laenge])
        return _allowlist_in(zt[a:laenge])


def _ist_personenzeile(text: str) -> bool:
    inhalt = text.strip()
    if not inhalt or any(c.isdigit() for c in inhalt):
        return False
    sp = namen_spanne(inhalt, 0, len(inhalt))
    return bool(sp and (sp.bekannt or sp.woerter >= 2) and sp.ende - sp.start >= 0.7 * len(inhalt.rstrip(",. ")))


_REGISTER_RE = re.compile(r"(?i)(?<![\wäöüß])(?:HRB|HRA)(?![\wäöüß])|amtsgericht|registergericht|handelsregister|"
                          r"sitz der gesellschaft|(?<![\wäöüß])sitz:|vorstand|aufsichtsrat|geschäftsführ|ust-?id|"
                          r"(?<![\wäöüß])www\.|https?://|service-?telefon|bankverbindung")


# Feldnamen von Mitarbeitern, Gremien und Organisationen (auch der Aussteller einer Rechnung): kein Beleg für einen
# Kundendatenblock
_KEIN_KUNDENFELD_RE = re.compile(r"(?i)ansprechpart|sachbearbeit|bearbeiter|berater|betreuer|vermittler|makler|"
                                 r"agentur|zeichen|vorstand|aufsichtsrat|geschäftsführ|geschaftsfuhr|inhaber|"
                                 r"prokur|vertreten|vorsitz|rechnungssteller|aussteller|leistungserbringer")


def personen_formzeile(seite, z, mit_anschrift: bool = False) -> bool:
    """Formularzeile eines Kundendatenblocks: Personen-Feldname am Zeilenanfang mit einem Namen dahinter
    ("VERSICHERUNGSNEHMER   HAAS, FIETE", "Name: Erika Muster") oder Geburtsdatum-Feldname mit Datum; mit_anschrift:
    auch mit der Anschrift hinter dem Namen ("Versicherungsnehmer: Annelie Stöberl, Kastanienallee 9, …" – nur der Teil
    bis zum ersten Komma muss ein Name sein). Briefkopf und Fußzeile tragen solche Zeilen nie – Mitarbeiter- und
    Gremienfelder ("Ansprechpartner:", "Vorstand:") zählen nicht. Breite Lücken im Namen (OCR-Zellen eines
    EDV-Ausdrucks: "NWOSU, ⇥⇥ TESFAY") zählen wie ein Leerzeichen."""
    text = seite.text
    roh = text[z.start:z.ende]
    anfang = z.start + len(roh) - len(roh.lstrip())
    ets = [et for et in etiketten_ab(seite, z.start, z.ende) if et.arten]
    if not ets or ets[0].start != anfang:
        return False
    et = ets[0]
    if _KEIN_KUNDENFELD_RE.search(et.eintrag) or _ORG_ROLLEN_RE.match(et.eintrag) or _GREMIUM_RE.match(et.eintrag):
        return False
    ende = ets[1].start if len(ets) > 1 else z.ende
    wert = re.sub(r"[ ]*\t+[ ]*", " ", text[et.ende:ende]).strip(" \t:.")
    if not wert:
        return False
    if "datum_geburt" in et.arten:
        return bool(re.match(r"\d{1,2}\.\d{1,2}\.\d{2,4}", wert))
    if mit_anschrift and "," in wert:
        wert = wert.split(",", 1)[0]
    return "person" in et.arten and _ist_personenzeile(wert)


def _adressartig(text: str) -> bool:
    """Kann die Zeile zu einem Anschriftenblock gehören (Name, Firma, Abteilung, Straße, c/o)? Nicht:
    Formularzeilen mit "Etikett:", nummerierte Überschriften, Sätze."""
    t = text.strip()
    if not t or len(t) > 70 or len(t.split()) > 7:
        return False
    if re.search(r"[A-Za-zÄÖÜäöüß)][ ]?:(?:[ \t]|$)", t) and not re.match(r"(?i)z\.[ ]?hd|c/o", t):
        return False
    if re.match(r"\d{1,2}\.[ ]", t):
        return False
    if t.endswith(".") and len(t.split()) > 3 and not _RECHTSFORM_RE.search(t):
        return False
    return True


class _Firmenkontext:
    """Je Zeile der Seite: gehört eine Anschrift in dieser Zeile zu einer Organisation?

    Beleg in der Zeile selbst (vor bzw. in der Anschrift), in den Zeilen des Anschriftenblocks darüber
    (gleiche Spalte, kleine Lücken, nur blockartige Zeilen – keine Formularzeilen, Überschriften, Sätze)
    oder – im Briefkopf und in der Fußzeile – Registerangaben im selben Block. Eine Anredezeile oder ein
    Personenname im Block darüber macht die Anschrift zur Personenanschrift."""

    def __init__(self, seite):
        self.seite = seite
        text = seite.text
        self.zeilen = {z.id: z for z in seite.zeilen}
        self.zeilen_text = {z.id: text[z.start:z.ende] for z in seite.zeilen}
        self.beleg = {zid: firmen_beleg(t) for zid, t in self.zeilen_text.items()}
        je_block: dict = {}
        for z in seite.zeilen:
            je_block.setdefault(z.block, []).append(z.id)
        self.block_von = {z.id: z.block for z in seite.zeilen}
        # Formularzeilen eines Kundendatenblocks ("VERSICHERUNGSNEHMER   HAAS, FIETE", "Geb.-Datum: …")
        self.kundenzeile = {z.id: personen_formzeile(seite, z) for z in seite.zeilen}
        # Registerangaben zählen nur in kleinen Blöcken (Briefkopf, Fußzeilen-Spalte), nicht in einem Block,
        # der die ganze Seite umfasst (reiner Text: eine Seite = ein Block), und nicht in einem Kundendatenblock
        # ("BANKVERBINDUNG  IBAN …" unter Name und Geburtsdatum des Kunden)
        self.block_register = {b: len(ids) <= 6 and any(_REGISTER_RE.search(self.zeilen_text[zid]) for zid in ids)
                               and not any(self.kundenzeile[zid] for zid in ids)
                               for b, ids in je_block.items()}
        self.lg = lage(seite)
        self._firma: dict = {}
        self._lange_zeile: dict = {}

    def firma(self, zid: int, bis: int | None = None) -> bool:
        """bis: Ende der Anschrift in der Zeile (Seitenoffset) – nur der Text davor zählt als Beleg."""
        schluessel = (zid, bis)
        if schluessel not in self._firma:
            self._firma[schluessel] = self._berechnen(zid, bis)
        return self._firma[schluessel]

    def _beleg_im_anfang(self, zid: int, laenge: int) -> bool:
        """firmen_beleg(Zeilentext[:laenge]); auf langen Zeilen über _LangeZeile (dasselbe Ergebnis, linear)."""
        zt = self.zeilen_text[zid]
        if laenge >= len(zt):
            return bool(self.beleg.get(zid))
        if len(zt) <= _LANGE_ZEILE:
            return bool(firmen_beleg(zt[:laenge]))
        info = self._lange_zeile.get(zid)
        if info is None:
            info = self._lange_zeile[zid] = _LangeZeile(zt)
        return info.beleg_im_anfang(laenge)

    def _berechnen(self, zid: int, bis: int | None) -> bool:
        z = self.zeilen.get(zid)
        if z is None:
            return False
        laenge = len(self.zeilen_text[zid]) if bis is None else max(0, min(bis, z.ende) - z.start)
        if self._beleg_im_anfang(zid, laenge):
            return True
        if self.kundenzeile.get(zid) or personen_formzeile(self.seite, z, mit_anschrift=True):
            return False                              # "Versicherungsnehmer: Annelie Stöberl, Kastanienallee 9, …"
                                                      # unter "Kfz-Versicherung": die Anschrift des Kunden in seiner
                                                      # Formularzeile, kein Firmenblock darüber (Gegenprüfung K1)
        lg = self.lg
        box = lg.zeilen_box.get(zid)
        if box is None:
            return False
        # Briefkopf und Fußzeile: Registerangaben im selben Block
        hoehe = lg.hoehe_seite
        if (box[1] < 0.2 * hoehe or box[3] > 0.85 * hoehe) and self.block_register.get(self.block_von.get(zid)):
            return True
        # Anschriftenblock darüber
        h = max(lg.hoehe, 4.0)
        aktuell = zid
        for _ in range(4):
            oben = None
            for kandidat in lg.zeilen_darueber(aktuell, 2.2 * h):
                ob = lg.zeilen_box.get(kandidat)
                if ob is None or ob[2] < box[0] - h or ob[0] > box[0] + 3 * h:
                    continue
                oben = kandidat
                break
            if oben is None:
                return False
            t = self.zeilen_text.get(oben, "")
            if self.kundenzeile.get(oben) or not _adressartig(t):
                return False                          # Formularzeile des Kunden darüber: Kundendatenblock
            if _ANREDE_ZEILE_RE.match(t.strip()) or re.match(r"(?i)c/o\b", t.strip()):
                return False                          # Anrede oder "c/o <Person>": Postanschrift einer Person
            if self.beleg.get(oben):
                return True
            if _ist_personenzeile(t):
                return False
            aktuell = oben
        return False


def firmenkontext(seite) -> _Firmenkontext:
    zw = getattr(seite, "_struktur_firmen", None)
    if zw is None or zw.seite.text is not seite.text:
        zw = _Firmenkontext(seite)
        try:
            seite._struktur_firmen = zw
        except AttributeError:
            pass
    return zw


def _vorschlag(dok, start: int, ende: int, kategorie: str, grund: str):
    """Nicht geschwärzte Firmenanschrift für die Oberfläche vermerken (dok.struktur_vorschlaege)."""
    try:
        liste = dok.__dict__.setdefault("struktur_vorschlaege", [])
    except AttributeError:
        return
    eintrag = {"start": start, "ende": ende, "kategorie": kategorie, "quelle": "struktur.firmenanschrift",
               "grund": grund}
    if eintrag not in liste:
        liste.append(eintrag)


# ----------------------------------------------------------------------
# Muster-Treffer prüfen: Firmenkontext und Fehlgriffe
# ----------------------------------------------------------------------
def _plz_ort_bereinigen(dok, t: Treffer):
    """Fehlgriffe des PLZ-Musters: Registernummer davor ("HRB 16963"), Etikett oder Allerweltswort als Ort
    ("17205 USt-IdNr", "16963\\nVorstand"); Ort, der in die Nachbarspalte läuft, wird gekürzt.
    Liefert den (ggf. gekürzten) Treffer oder None."""
    text = dok.text
    roh = text[t.start:t.ende]
    m = re.match(r"(?:(?:D|DE|A|AT|CH|L|FL)[-\s])?\d{4,5}", roh)
    if not m:
        return t
    davor = text[max(0, t.start - 40):t.start].rsplit("\n", 1)[-1]
    if _REGISTER_DAVOR_RE.search(davor):
        return None
    ende = plz_ort_kappen(text, t.start, t.ende)
    if ende is None:
        return None
    if ende == t.ende:
        zeile_ende = text.find("\n", ende)
        ende = ort_verlaengern(text, ende, zeile_ende if zeile_ende >= 0 else len(text))
    if ende != t.ende:
        return t._replace(ende=ende)
    return t


def firmen_filter(dok, treffer: list, kategorie: str) -> list:
    """Muster-Treffer ohne Firmenanschriften und Fehlgriffe."""
    aus = []
    privat_index: dict = {}                 # je Zeile einmal (Nachbesserung 11, A10-LZ-01: sonst je Treffer die ganze Zeile)
    for t in treffer:
        if kategorie == "plzort":
            t = _plz_ort_bereinigen(dok, t)
            if t is None:
                continue
        nr = dok.seite_von(t.start)
        seite = dok.seiten[nr]
        lokal = t.start - dok.seiten_start[nr]
        zeile = seite.zeile_von(lokal)
        if zeile is None:
            aus.append(t)
            continue
        fk = firmenkontext(seite)
        bis = min(t.ende - dok.seiten_start[nr], zeile.ende)
        if fk.firma(zeile.id, bis) and not _privat_davor(seite.text, zeile.start, lokal,
                                                          _privat_index(privat_index, nr, seite.text, zeile)):
            if not _bekannte_organisation(fk, zeile.id):
                _vorschlag(dok, t.start, t.ende, t.kategorie, "vermutlich Firmenanschrift – nicht geschwärzt")
            continue
        aus.append(t)
    return aus


# Anschrift einer Person in einer Zeile mit Firmenkontext (Nachbesserung 10, GP-V03): hinter „wohnhaft“, „privat“ …
# im selben Abschnitt der Zeile ist sie sicher keine Firmenanschrift – ein normaler Fund. Direkt hinter dem Namen einer
# Person („Geschäftsführer: Max Bauer, Lindenallee 3“) ist es mehrdeutig (auch die Anschrift des Ausstellers: „Ansprech-
# partner: Anton Seidl, Fichtenstr. 9“): weiter angeboten, die Selbstkontrolle meldet sie (restrisiko._anschriften)
_PRIVAT_DAVOR_RE = re.compile(r"(?i)(?<![\wäöüß])(?:wohnhaft|wohnt|wohnend|privat(?:anschrift|adresse|wohnung)?|"
                              r"wohnsitz|wohnanschrift|meldeanschrift|heimanschrift)(?![\wäöüß])")


_ABSCHNITT_TRENNER_RE = re.compile(r"[·|;\t]")
_PRIVAT_WORT_MAX = 20                       # längstes Wort von _PRIVAT_DAVOR_RE: 15 Zeichen


class _PrivatZeile:
    """Abschnittstrenner und „wohnhaft“/„privat“-Wörter einer Zeile, einmal gesucht (Nachbesserung 11, A10-LZ-01).
    Die Wörter bestehen nur aus Buchstaben und sind beidseits von Nicht-Wortzeichen begrenzt: ein Treffer der ganzen
    Zeile, der vor der Anschrift endet, ist derselbe wie im Abschnitt davor; Treffer, die bis an die Anschrift reichen,
    sucht _privat_davor im kurzen Fenster davor."""
    __slots__ = ("anfang", "ende", "trenner", "anfaenge", "enden")

    def __init__(self, text: str, anfang: int, ende: int):
        zeile = text[anfang:ende]
        self.anfang, self.ende = anfang, ende
        self.trenner = [anfang + m.start() for m in _ABSCHNITT_TRENNER_RE.finditer(zeile)]
        treffer = [(anfang + m.start(), anfang + m.end()) for m in _PRIVAT_DAVOR_RE.finditer(zeile)]
        self.anfaenge = [s for s, _ in treffer]
        self.enden = [e for _, e in treffer]


def _privat_index(cache: dict, nr: int, text: str, zeile) -> _PrivatZeile:
    schluessel = (nr, zeile.start)
    idx = cache.get(schluessel)
    if idx is None:
        idx = cache[schluessel] = _PrivatZeile(text, zeile.start, zeile.ende)
    return idx


def _privat_davor(text: str, zeilen_anfang: int, pos: int, index: "_PrivatZeile | None" = None) -> bool:
    """Steht im Abschnitt der Zeile vor der Anschrift (ab dem letzten ·, |, ; oder Tabulator) „wohnhaft“, „privat“,
    „Wohnsitz“ …? Mit `index` (dieselbe Zeile) ohne erneutes Lesen der ganzen Zeile, Ergebnis gleich."""
    if index is None or index.anfang != zeilen_anfang or not (zeilen_anfang <= pos <= index.ende):
        return _PRIVAT_DAVOR_RE.search(_ABSCHNITT_TRENNER_RE.split(text[zeilen_anfang:pos])[-1]) is not None
    i = bisect.bisect_left(index.trenner, pos)
    a = index.trenner[i - 1] + 1 if i else zeilen_anfang
    j = bisect.bisect_left(index.anfaenge, a)
    if j < len(index.anfaenge) and index.enden[j] < pos:
        return True
    w0 = max(a, pos - _PRIVAT_WORT_MAX)
    if w0 == zeilen_anfang:
        return _PRIVAT_DAVOR_RE.search(text[zeilen_anfang:pos]) is not None
    return _PRIVAT_DAVOR_RE.search(text, w0, pos) is not None


def _bekannte_organisation(fk: _Firmenkontext, zid: int) -> bool:
    """Organisation der Erlaubnisliste in der Zeile oder den zwei Zeilen darüber?"""
    if _allowlist_in(fk.zeilen_text.get(zid, "")):
        return True
    h = max(fk.lg.hoehe, 4.0)
    return any(_allowlist_in(fk.zeilen_text.get(o, "")) for o in fk.lg.zeilen_darueber(zid, 2.5 * h)[:2])


def _filter_detektor(alt, kategorie: str):
    def erkennen(dok, kontext):
        return firmen_filter(dok, list(alt(dok, kontext) or []), kategorie)
    erkennen.__name__ = f"muster_{kategorie}_ohne_firmen"
    erkennen.__doc__ = (f"Muster »{kategorie}« wie bisher, ohne Anschriften von Organisationen "
                        f"(Briefkopf, Fußzeile, Firmenblock) und ohne Fehlgriffe.")
    return erkennen


_BETRAG_DANACH_RE = re.compile(r"[,.]\d")


def _zeilenweise(text: str) -> str | None:
    """Text mit jeder Tabellenzelle auf eigener Zeile (Spaltentrenner -> Leerzeichen + Umbruch, längentreu)."""
    if SPALTENTRENNER not in text:
        return None
    return text.replace(SPALTENTRENNER, " " * (len(SPALTENTRENNER) - 1) + "\n")


def _stellen_detektor(kategorie: str, alt):
    """Muster »kategorie« als Stellen (muster.stellen) statt als wiedergesuchte Fundtexte: Stellen über einen
    Spaltentrenner zählen nicht (sie verschlucken Nachbarzellen), dazu die zeilenweise Lesart – wie bei den
    übrigen Mustern (detektoren/muster_spans.py). Ohne Stellen-Schnittstelle (z. B. Muster in Tests ersetzt)
    gilt der bisherige Detektor `alt`."""
    def erkennen(dok, kontext):
        funktion = next((e[3] for e in getattr(_muster, "KATEGORIEN", ()) if e[0] == kategorie), None)
        if _muster is None or not hasattr(_muster, "stellen") or kategorie not in getattr(_muster, "SPANNEN", {}) \
                or getattr(funktion, "kategorie", None) != kategorie:
            return list(alt(dok, kontext) or []) if alt is not None else []
        text = dok.text
        gesehen = {}
        for lesart in (text, _zeilenweise(text)):
            if lesart is None:
                continue
            for st in _muster.stellen(kategorie, lesart, nur_streng=True):
                if st.ende <= st.start:
                    continue
                if SPALTENTRENNER in text[st.start:st.ende] and not (
                        kategorie == "plzort" and getattr(_muster, "plz_ort_zellenpaar", lambda *_: False)(
                            text, st.start, st.ende)):
                    continue                          # Trenner nur zwischen PLZ-Zelle und Ort-Zelle
                if kategorie == "strasse" and _BETRAG_DANACH_RE.match(text, st.ende):
                    continue                          # "Am Kurpark 946,21": Betrag, keine Hausnummer
                gesehen.setdefault((st.start, st.ende), st)
        return [Treffer(s, e, kategorie, f"muster.{kategorie}", st.sicherheit if st.sicherheit is not None else 0.75)
                for (s, e), st in sorted(gesehen.items())]
    return erkennen


def _rueckfall_detektor(kategorie: str):
    """Falls kein Muster-Detektor registriert ist: muster.finde_* über den Vergleicher verorten."""
    from ..seitenmodell import ganzwort_stellen

    def erkennen(dok, kontext):
        if _muster is None:
            return []
        funktion = _muster.finde_strasse if kategorie == "strasse" else _muster.finde_plz_ort
        treffer = []
        for t in dict.fromkeys(x.strip() for x in funktion(dok.text) if x and x.strip()):
            for s, e in ganzwort_stellen(dok, t, "begriff"):
                treffer.append(Treffer(s, e, kategorie, f"muster.{kategorie}", 0.75))
        return treffer
    return erkennen


def _neu_registrieren():
    for kategorie in ("strasse", "plzort"):
        name = f"muster.{kategorie}"
        alt = next((e for e in REGISTER if e.name == name), None)
        funktion = alt.funktion if alt is not None else _rueckfall_detektor(kategorie)
        if getattr(funktion, "__name__", "").endswith("_ohne_firmen"):
            continue                                  # schon umhüllt (erneuter Import)
        registrieren(name, alt.kategorien if alt else {kategorie}, alt.profile if alt else None,
                     _filter_detektor(_stellen_detektor(kategorie, funktion), kategorie), ersetzt=True)


_neu_registrieren()


# ----------------------------------------------------------------------
# Adressblöcke
# ----------------------------------------------------------------------
QUELLE_BLOCK = "struktur.adressblock"
QUELLE_FELD = "struktur.anschriftfeld"


def _zeilen_text(seite, z) -> str:
    return seite.text[z.start:z.ende]


_adresszusatz = adresszusatz


def _segment_werte(seite, start: int, ende: int, fk: _Firmenkontext, zid: int) -> list:
    """Zeile mit Trennern ("Name · Straße 1 · 12345 Ort"): Werte der Segmente vor PLZ + Ort; ein kurzer Adresszusatz
    zwischen Straße und PLZ ("Kaiserstraße 17, 3. OG links, 83022 Rosenheim") gehört zur Anschrift."""
    text = seite.text
    segmente = []
    pos = start
    for m in _TRENNER_RE.finditer(text, start, ende):
        if m.start() > pos:
            segmente.append((pos, m.start()))
        pos = m.end()
    if pos < ende:
        segmente.append((pos, ende))
    if len(segmente) < 2:
        return []
    aus = []
    for k, (s, e) in enumerate(segmente):
        plz = plz_ort_spannen(text, s, e)
        if not plz or plz[0][0] - s > 2:
            continue
        aus.append((plz[0][0], plz[0][1], "plzort", None))
        if k >= 1:
            j = k - 1
            s2, e2 = segmente[j]
            st = strasse_spanne(text, s2, e2)
            # ein oder mehrere Zusätze zwischen Straße und PLZ ("…, Hinterhaus, 3. OG links, 83022 …"; NP-08)
            zusaetze = []
            while not (st and st[1] >= e2 - 1) and j >= 1 and len(zusaetze) < 3 and _adresszusatz(text[s2:e2]):
                zusaetze.append((s2, e2))
                j -= 1
                s2, e2 = segmente[j]
                st = strasse_spanne(text, s2, e2)
            if zusaetze and st and st[1] >= e2 - 1:
                for zs0, ze0 in zusaetze:
                    zs = zs0 + len(text[zs0:ze0]) - len(text[zs0:ze0].lstrip())
                    aus.append((zs, zs + len(text[zs0:ze0].strip()), "strasse", None))
            elif zusaetze:
                j, (s2, e2) = k - 1, segmente[k - 1]
                st = strasse_spanne(text, s2, e2)
            if st and st[1] >= e2 - 1:
                aus.append((st[0], st[1], "strasse", None))
                if j >= 1:
                    s3, e3 = segmente[j - 1]
                    sp = namen_spanne(text, s3, e3)
                    if sp and sp.ende >= e3 - 1 and sp.start - s3 <= 25:
                        aus.append((sp.start, sp.ende, "namen", text[sp.start:sp.ende] if sp.woerter > 1 else None))
        break
    return aus


def _block_werte(seite, lg, z_plz, plz_spanne, fk: _Firmenkontext, im_fenster: bool) -> list:
    """Zeilen über einer PLZ-Zeile (gleiche Spalte, kleine Lücken): Straße, dann 1–3 Namenszeilen."""
    text = seite.text
    aus = []
    box = lg.zeilen_box.get(z_plz.id)
    if box is None:
        return aus
    h = max(lg.hoehe, 4.0)
    zeilen_nach_id = {z.id: z for z in seite.zeilen}
    oben = []
    aktuell = z_plz.id
    for _ in range(5):
        kandidat = None
        for zid in lg.zeilen_darueber(aktuell, 1.9 * h):
            ob = lg.zeilen_box.get(zid)
            if ob is None:
                continue
            if abs(ob[0] - box[0]) <= 2.0 * h:
                kandidat = zid
                break
        if kandidat is None:
            break
        oben.append(kandidat)
        aktuell = kandidat
    if not oben:
        return aus
    # Straße / Postfach
    z_str = zeilen_nach_id[oben[0]]
    zt = _zeilen_text(seite, z_str)
    if fk.firma(z_str.id, z_str.ende):
        return aus
    st = strasse_spanne(text, z_str.start, z_str.ende)
    rest = 1
    # Zusatz als eigene Zeile zwischen Straße und PLZ ("Schusterweg 12" ⏎ "Rückgebäude, 1. OG" ⏎ "83229 Aschau …";
    # Nachprüfung NP-08): die Zeile gehört zur Anschrift, die Straße steht eine Zeile höher
    if not (st and st[1] >= z_str.ende - 1) and len(oben) >= 2 and zt.strip() \
            and all(adresszusatz(t) for t in re.split(r"[,;]", zt) if t.strip()):
        z2 = zeilen_nach_id[oben[1]]
        st2 = strasse_spanne(text, z2.start, z2.ende)
        if st2 and st2[1] >= z2.ende - 1 and not fk.firma(z2.id, z2.ende):
            zs = z_str.start + len(zt) - len(zt.lstrip())
            aus.append((zs, zs + len(zt.strip()), "strasse", None))
            z_str, zt, st, rest = z2, _zeilen_text(seite, z2), st2, 2
    if st and st[1] >= z_str.ende - 1 and len(zt.strip()) <= 60:
        aus.append((st[0], st[1], "strasse", None))
    elif re.match(r"(?i)c/o|z\.[ ]?hd", zt.strip()):
        rest = 0
    else:
        return aus
    # Namen darüber (bis Anrede, Firmenzeile, Lücke)
    for zid in oben[rest:rest + 3]:
        z = zeilen_nach_id[zid]
        zt = _zeilen_text(seite, z).strip()
        if not zt or _ANREDE_ZEILE_RE.match(zt) and len(zt.split()) <= 3 and not namen_spanne(text, z.start, z.ende):
            break
        if firmen_beleg(zt):
            break
        m = re.match(r"(?i)(?:c/o|z\.[ ]?hd\.?|zu händen)[ ]*", zt)
        anfang = z.start + (len(_zeilen_text(seite, z)) - len(_zeilen_text(seite, z).lstrip()))
        if m:
            anfang += m.end()
        sp = namen_spanne(text, anfang, z.ende)
        if sp is None:
            if _ANREDE_ZEILE_RE.match(zt):
                break
            continue
        if sp.ende - sp.start < 0.6 * len(text[anfang:z.ende].strip()):
            break
        if not (im_fenster or sp.bekannt or sp.woerter >= 2):
            break
        aus.append((sp.start, sp.ende, "namen", text[sp.start:sp.ende] if sp.woerter > 1 else None))
        if _ANREDE_ZEILE_RE.match(zt):
            break
    return aus


def _strasse_ueber_plz_zeile(seite, lg, z_plz, plz_start: int, fk: _Firmenkontext) -> list:
    """Nur eine Hausnummer vor der PLZ ("4, 83080 Oberaudorf") und darüber in derselben Spalte eine Zeile, die allein
    ein Straßenname ist ("Edelweißstraße"): die umgebrochene Anschrift – Straßenname und Hausnummer (Gegenprüfung
    LK-12, Probe tab03; auf Scans liest die Texterkennung jede Zelle als eigene Zeile)."""
    text = seite.text
    nummer = HAUSNUMMER_VOR_PLZ_RE.fullmatch(text, z_plz.start, plz_start)
    box = lg.zeilen_box.get(z_plz.id)
    if nummer is None or box is None:
        return []
    h = max(lg.hoehe, 4.0)
    zeilen_nach_id = {z.id: z for z in seite.zeilen}
    for zid in lg.zeilen_darueber(z_plz.id, 1.9 * h):
        ob = lg.zeilen_box.get(zid)
        if ob is None or abs(ob[0] - box[0]) > 2.0 * h:
            continue
        z = zeilen_nach_id.get(zid)
        if z is None or fk.firma(z.id, z.ende):
            return []
        zt = text[z.start:z.ende]
        name = zt.strip().rstrip(",").rstrip()
        if not STRASSENNAME_ALLEIN_RE.fullmatch(name):
            return []
        s = z.start + zt.index(name)
        return [(s, s + len(name), "strasse", f"{name} {nummer.group(1)}"),
                (nummer.start(1), nummer.end(1), "strasse", f"{name} {nummer.group(1)}")]
    return []


def _anschriftfeld(seite, y0: float, x1: float) -> bool:
    """Liegt eine Zeile im Anschriftfeld nach DIN 5008 (Form A oder B, ±8 mm)?"""
    return 19 * MM <= y0 <= 98 * MM and x1 <= 125 * MM


@detektor(QUELLE_BLOCK, {"namen", "strasse", "plzort"})
def adressblock(dok, kontext):
    """Kundenanschriften: Block mit PLZ-Zeile am Ende, Zeilen mit Trennern; Firmenanschriften bleiben."""
    treffer = []
    for nr, seite in enumerate(dok.seiten):
        text = seite.text
        if not text.strip() or _muster is None:
            continue
        lg = lage(seite)
        fk = firmenkontext(seite)
        for z in seite.zeilen:
            zt = text[z.start:z.ende]
            if not re.search(r"\d{4,5}", zt):
                continue
            plz = plz_ort_spannen(text, z.start, z.ende)
            if not plz:
                continue
            if fk.firma(z.id, plz[0][1]):
                continue
            werte = []
            segmente = _segment_werte(seite, z.start, z.ende, fk, z.id)
            werte += segmente
            erste = plz[0]
            if 0 < erste[0] - z.start <= 12:
                werte += _strasse_ueber_plz_zeile(seite, lg, z, erste[0], fk)
            if erste[0] - z.start <= 3 and not segmente:
                box = lg.zeilen_box.get(z.id)
                im_fenster = bool(box) and nr == 0 and _anschriftfeld(seite, box[1], box[2])
                werte.append((erste[0], erste[1], "plzort", None))
                werte += _block_werte(seite, lg, z, erste, fk, im_fenster)
            quelle = QUELLE_BLOCK
            for a, b, kat, gruppe in werte:
                if kat not in kontext.aktive and kontext.aktive:
                    continue
                treffer.append(Treffer(dok.global_(nr, a), dok.global_(nr, b), kat, quelle, 0.75, gruppe))
    return treffer
