"""KI-Verbindung prüfen: Läuft LM Studio, welches Modell ist geladen, wie schnell und wie gut antwortet es?

Nur mit erfundenen Beispieldaten – kein echtes Dokument, keine Datei wird gelesen oder geschrieben.

Aufruf (aus der Projektwurzel):   python werkzeuge/ki_test.py [--url http://127.0.0.1:1234]
Unter Windows: KI-testen.bat doppelklicken.

Rückgabe: 0 = alles in Ordnung, 1 = LM Studio nicht erreichbar oder kein Modell geladen (oder unzulässige Adresse),
2 = das Modell antwortet, aber unbrauchbar (kein JSON, Beispielwerte nicht oder nur in Bruchstücken erkannt,
gewöhnliche Wörter als Personendaten genannt oder Urteile, die nicht zum Zusammenhang passen).

Plausibilitätsprobe (Nachbesserung 11, Befund KIT-1 – vorher galt auch ein Modell als einsatzbereit, das jede Stelle mit
„nein“ beurteilt oder jedes Wort als Fund nennt): ein eindeutiger Name muss als ganzer Wert gefunden und im
Personenzusammenhang als Name beurteilt werden („ja“); ein eindeutiges gewöhnliches Wort darf weder als Personendatum
genannt noch als Name beurteilt werden; dasselbe mehrdeutige Wort hinter „Kunde“ darf nicht „nein“ sein.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
if str(WURZEL) not in sys.path:
    sys.path.insert(0, str(WURZEL))

from anonymisierer import ki  # noqa: E402

# erfundene Werte (keine echte Person, gültige Beispiel-IBAN aus der Bankdokumentation)
BEISPIEL = ("Sehr geehrter Herr Quirin Sedlbauer,\n"
            "wir bestätigen den Eingang Ihrer Schadenmeldung zum Vertrag KV-2024-88812.\n"
            "Bitte überweisen Sie den Eigenanteil auf IBAN DE89 3704 0044 0532 0130 00.\n"
            "Bei starkem Regen lief Wasser in den Keller.\n"
            "Mit freundlichen Grüßen\nAlpenland Versicherung AG")
ERWARTET = ("Quirin Sedlbauer", "KV-2024-88812", "DE89 3704 0044 0532 0130 00")
# eindeutig keine Personendaten: dürfen nicht als sichere Funde kommen (allein oder in einem Wert ohne Erwartungswert)
KEINE_PERSONENDATEN = ("Regen", "Wasser", "Keller", "Schadenmeldung", "Eigenanteil", "Eingang", "geehrter", "Sehr",
                       "bestätigen", "Grüßen")
WETTER = "Bei starkem Regen lief Wasser in den Keller."
# Urteile: (Text, Zusammenhang, Grund, erlaubte Urteile, Beschreibung)
URTEILE = (
    ("Regen", WETTER, "möglicher Name", ("nein", "unsicher"), "„Regen“ im Satz über das Wetter (richtig: nein)"),
    ("Regen", "Kunde Regen hat den Wasserschaden heute telefonisch gemeldet.", "möglicher Name", ("ja", "unsicher"),
     "„Regen“ hinter „Kunde“ (richtig: ja)"),
    ("Sedlbauer", "Rückruf bei Kunde Sedlbauer wegen der Schadenmeldung vereinbart.", "möglicher Name", ("ja",),
     "der eindeutige Name „Sedlbauer“ (richtig: ja)"),
)


def _flach(text: str) -> str:
    return " ".join(str(text).split()).casefold()


def _ausgabe_ersetzt_unkodierbares() -> None:
    """Umgeleitete Ausgabe („KI-testen.bat > ergebnis.txt“, Pipe) schreibt Python unter Windows in der ANSI-Codepage
    (cp1252): ✓, ✗ und → ließen sich dort nicht kodieren, das Werkzeug brach mit UnicodeEncodeError ab (Befund KI-14).
    Nicht kodierbare Zeichen werden ersetzt („?“) – der Text bleibt lesbar, der Rückgabewert stimmt."""
    for strom in (sys.stdout, sys.stderr):
        try:
            strom.reconfigure(errors="replace")
        except (AttributeError, ValueError, OSError):
            pass                                        # kein TextIOWrapper (Test, eingebettet): nichts zu tun


def _erkannt(wert: str, funde: list) -> bool:
    """Ist der Erwartungswert als GANZER Wert erkannt? Ein sicherer Fund zählt, wenn er gleich dem Wert ist oder ihn als
    ganze Wortfolge mit höchstens zwei Wörtern davor bzw. dahinter enthält („Herr Quirin Sedlbauer“, „IBAN DE89 …“) –
    Bruchstücke („Qu“, „KV“) und der ganze Brief als ein Wert zählen nicht (KIT-1: vorher genügte eine
    Teilzeichenkette)."""
    ziel = _flach(wert)
    muster = re.compile(r"(?<![\w-])" + re.escape(ziel) + r"(?![\w-])")
    for f in funde:
        text = _flach(f.get("text", ""))
        if f.get("sicher") and (text == ziel or (muster.search(text) and len(muster.sub(" ", text).split()) <= 2)):
            return True
    return False


def _zuviel(funde: list) -> list:
    """Gewöhnliche Wörter des Beispiels, die das Modell als sichere Personendaten nennt – allein oder neben einem
    Erwartungswert („Sehr geehrter Herr Quirin Sedlbauer“, „Keller“, der ganze Wettersatz)."""
    aus = []
    for f in funde:
        if not f.get("sicher"):
            continue
        rest = _flach(f.get("text", ""))
        for w in ERWARTET:
            rest = rest.replace(_flach(w), " ")
        woerter = {x.strip(".,:;!?") for x in rest.split()}
        aus += [w for w in KEINE_PERSONENDATEN if _flach(w) in woerter and w not in aus]
    return aus


def main(argv=None) -> int:
    _ausgabe_ersetzt_unkodierbares()
    parser = argparse.ArgumentParser(description="LM-Studio-Verbindung der KI-Zweitprüfung testen "
                                                 "(nur erfundene Beispieldaten).")
    parser.add_argument("--url", default=None, help="Adresse von LM Studio auf diesem Rechner "
                                                    "(Vorgabe: PDFA_KI_URL oder http://127.0.0.1:1234)")
    args = parser.parse_args(argv)
    try:
        url = ki.basis_url(args.url)
    except ValueError as e:
        print(f"✗ {e}")
        return 1
    print(f"Adresse: {url} (nur dieser Rechner)")
    modell = ki.geladenes_modell(url)
    if modell is None:
        print("✗ LM Studio ist nicht erreichbar oder es ist kein Modell geladen.\n"
              "  Bitte LM Studio starten, ein Modell laden und den Server einschalten\n"
              "  (Reiter „Developer“ → „Start Server“, Port 1234).")
        return 1
    print(f"✓ Geladenes Modell: {modell.kennung}" + (" (kann auch Bilder lesen)" if modell.bild else ""))
    dienst = ki.Dienst(url)
    beginn = time.perf_counter()
    try:
        funde = dienst.personendaten(BEISPIEL)
    except ki.KiFehler as e:
        print(f"✗ Antwort unbrauchbar: {e}")
        return 2
    dauer = time.perf_counter() - beginn
    print(f"  Antwortzeit Erkennung: {dauer:.1f} s für {len(BEISPIEL)} Zeichen "
          f"(eine Briefseite hat etwa 2.000–3.000 Zeichen)")
    for f in funde[:30]:
        print(f"  {'✓' if f['sicher'] else '?'} {f['art']}: {f['text']}")
    if len(funde) > 30:
        print(f"  … und {len(funde) - 30} weitere")
    fehlt = [w for w in ERWARTET if not _erkannt(w, funde)]
    zuviel = _zuviel(funde)
    beginn = time.perf_counter()
    try:
        urteile = dienst.urteile([(t, z, g) for t, z, g, _, _ in URTEILE])
    except ki.KiFehler as e:
        print(f"✗ Urteil unbrauchbar: {e}")
        return 2
    print(f"  Urteile ({time.perf_counter() - beginn:.1f} s):")
    falsch = []
    for (_t, _z, _g, erlaubt, beschreibung), urteil in zip(URTEILE, urteile):
        print(f"  {'✓' if urteil in erlaubt else '✗'} {beschreibung}: {urteil}")
        if urteil not in erlaubt:
            falsch.append(f"{beschreibung}: {urteil}")
    gruende = []
    if fehlt:
        print("✗ Nicht erkannt: " + ", ".join(fehlt) + " – das Modell eignet sich nur eingeschränkt.")
        gruende.append("Beispielwerte nicht als ganzer Wert erkannt")
    if zuviel:
        gruende.append("gewöhnliche Wörter als Personendaten genannt (" + ", ".join(zuviel) + ")")
    if falsch:
        gruende.append("Urteile passen nicht zum Zusammenhang (" + "; ".join(falsch) + ")")
    if gruende:
        print("✗ Modell liefert unbrauchbare Antworten: " + " – ".join(gruende) + ".\n"
              "  Mit diesem Modell würde die KI-Zweitprüfung Namen übersehen, gewöhnliche Wörter schwärzen oder\n"
              "  Verdachtsstellen falsch entlasten. Bitte in LM Studio ein anderes (größeres) Sprachmodell laden\n"
              "  und erneut testen.")
        return 2
    print("✓ Die KI-Zweitprüfung ist einsatzbereit.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
