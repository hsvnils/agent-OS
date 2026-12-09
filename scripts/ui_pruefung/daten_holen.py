"""UI-Pruefung (UI_FEINSCHLIFF F0): Testdaten nur lesend von LUNA-OS auf der NAS holen.

Fuehrt per `ssh luna-nas` ein kleines Python-Programm aus, das die Anmeldung aus der NAS-.env liest (nie ausgibt) und die
Endpunkte aus `endpunkte.txt` (plus `fehlt.txt` des letzten Laufs) per GET von http://localhost:8765 abruft. Ergebnis:
`<Datenordner>/daten.json` (Standard ~/.cache/luna-ui-pruefung, nicht im Git -- enthaelt Geschaeftsdaten).
"""
import json
import os
import pathlib
import subprocess
import sys

HIER = pathlib.Path(__file__).resolve().parent
ORDNER = pathlib.Path(os.environ.get("UI_PRUEFUNG_DATEN", pathlib.Path.home() / ".cache" / "luna-ui-pruefung"))
FERN = r'''
import json, base64, urllib.request, sys
B = next(d for d in ("/volume1/docker/LUNA-OS", "/volume1/docker/ki-unternehmen") if __import__("os").path.isdir(d + "/orchestrator"))   # UMBENENNUNG U2
env = {}
for z in open(B + "/orchestrator/.env", encoding="utf-8").read().splitlines():
    if "=" in z and not z.lstrip().startswith("#"):
        k, v = z.split("=", 1); env[k.strip()] = v.strip().strip('"').strip("'")
auth = base64.b64encode((env.get("LUNA_OS_USER", "") + ":" + env.get("LUNA_OS_PASSWORD", "")).encode()).decode()
out = {}
for p in PFADE:
    try:
        rq = urllib.request.Request("http://localhost:8765" + p, headers={"Authorization": "Basic " + auth})
        out[p] = json.loads(urllib.request.urlopen(rq, timeout=90).read())
    except Exception as e:
        out[p] = {"_fehler": str(e)[:200]}
sys.stdout.write(json.dumps(out))
'''


def main():
    ORDNER.mkdir(parents=True, exist_ok=True)
    pfade = [z.strip() for z in (HIER / "endpunkte.txt").read_text().splitlines() if z.strip().startswith("/api/")]
    fehlt = ORDNER / "fehlt.txt"
    if fehlt.exists():
        pfade += [z.strip() for z in fehlt.read_text().splitlines() if z.startswith("/api/") and "/video" not in z and z.strip() != "/api/events"]
    pfade = sorted(set(pfade))
    r = subprocess.run(["ssh", "luna-nas", "python3", "-"], input=FERN.replace("PFADE", repr(pfade)),
                       capture_output=True, text=True, timeout=1800)
    neu = json.loads(r.stdout)
    alt = json.loads((ORDNER / "daten.json").read_text()) if (ORDNER / "daten.json").exists() else {}
    fehler = [k for k, v in neu.items() if isinstance(v, dict) and "_fehler" in v]
    alt.update({k: v for k, v in neu.items() if k not in fehler})
    (ORDNER / "daten.json").write_text(json.dumps(alt), encoding="utf-8")
    fehlt.unlink(missing_ok=True)
    print(f"{len(neu) - len(fehler)} Endpunkte geholt, {len(fehler)} mit Fehler: {fehler}")


if __name__ == "__main__":
    sys.exit(main())
