"""UI-Pruefung (UI_FEINSCHLIFF F0): Messwerte eines Laufs zusammenfassen und optional mit einem frueheren Lauf vergleichen.

Aufruf:  python3 scripts/ui_pruefung/auswerten.py [--lauf aktuell] [--vergleich vorher] [--art reihe-luecke,kachel-leer]
"""
import argparse
import collections
import json
import os
import pathlib

ORDNER = pathlib.Path(os.environ.get("UI_PRUEFUNG_DATEN", pathlib.Path.home() / ".cache" / "luna-ui-pruefung"))


def befunde(lauf, arten=None):
    out = {}
    for f in sorted((ORDNER / lauf / "mess").glob("*.json")):
        d = json.loads(f.read_text())
        ansicht = f.name[:-5]
        b = [x for x in d.get("b", []) if not arten or x["art"] in arten]
        out[ansicht] = {"b": b, "fehler": d.get("fehler") or [], "ausfall": d.get("ausfall")}
    return out


def zeile(x):
    a = x["art"]
    if a == "kachel-leer":
        return f"leer {x['leer']}/{x['hoehe']} px «{x['titel']}» ({x['nachbarn']}er-Reihe)"
    if a == "reihe-luecke":
        return f"Luecke rechts {x['frei']} % nach {x['kacheln']}"
    if a == "inhalt-schmal":
        return f"Inhalt nur {x['anteil']} % von {x['breite']} px «{x['titel']}»"
    if a == "luecke-senkrecht":
        return f"senkrechte Luecke {x['px']} px"
    if a == "ueberlauf":
        return f"UEBERLAUF {x['SW']} > {x['W']}"
    return json.dumps(x, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lauf", default="aktuell")
    ap.add_argument("--vergleich")
    ap.add_argument("--art")
    a = ap.parse_args()
    arten = set(a.art.split(",")) if a.art else None
    jetzt = befunde(a.lauf, arten)
    zahl = collections.Counter(x["art"] for v in jetzt.values() for x in v["b"])
    print(f"Lauf {a.lauf}: {len(jetzt)} Pruefungen, Befunde {dict(zahl)}, "
          f"JS-Fehler {sum(1 for v in jetzt.values() if v['fehler'])}, Ausfaelle {sum(1 for v in jetzt.values() if v['ausfall'])}")
    if a.vergleich:
        vorher = befunde(a.vergleich, arten)
        for k in sorted(set(jetzt) | set(vorher)):
            alt = {zeile(x) for x in vorher.get(k, {}).get("b", [])}
            neu = {zeile(x) for x in jetzt.get(k, {}).get("b", [])}
            for z in sorted(alt - neu):
                print(f"  BEHOBEN  {k}: {z}")
            for z in sorted(neu - alt):
                print(f"  NEU      {k}: {z}")
        return
    for k, v in jetzt.items():
        if v["b"] or v["fehler"] or v["ausfall"]:
            print(f"== {k}" + (f" FEHLER={v['fehler'][:2]}" if v["fehler"] else "") + (" AUSFALL" if v["ausfall"] else ""))
            for x in v["b"]:
                print("   -", zeile(x))


if __name__ == "__main__":
    main()
