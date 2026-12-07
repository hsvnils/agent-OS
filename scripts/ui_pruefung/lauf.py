"""UI-Pruefung (UI_FEINSCHLIFF F0): alle Ansichten messen und abbilden (Edge ohne Fenster, drei parallel).

Aufruf:  python3 scripts/ui_pruefung/lauf.py [--nur-mess] [--groessen iphone,rechner,ipad] [Ansicht ...]
Erwartet laufenden `server.py`. Ergebnis im Datenordner unter `<Lauf>/mess/*.json` und `<Lauf>/bild/*.png`
(Lauf-Name per --name, Standard „aktuell“). Auswertung: `auswerten.py`.
"""
import argparse
import concurrent.futures as cf
import html
import json
import os
import pathlib
import re
import shutil
import subprocess
import threading
import urllib.parse

HIER = pathlib.Path(__file__).resolve().parent
ORDNER = pathlib.Path(os.environ.get("UI_PRUEFUNG_DATEN", pathlib.Path.home() / ".cache" / "luna-ui-pruefung"))
EDGE = os.environ.get("UI_PRUEFUNG_EDGE", "/mnt/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
WIN_TEMP = os.environ.get("UI_PRUEFUNG_WINTEMP", r"C:\Users\Nils\AppData\Local\Temp\lgaudit")
LIN_TEMP = pathlib.Path(os.environ.get("UI_PRUEFUNG_LINTEMP", "/mnt/c/Users/Nils/AppData/Local/Temp/lgaudit"))
FENSTER = {"iphone": (500, 874), "ipad": (820, 1180), "rechner": (1440, 900)}


def url(groesse, seite, js, extra):
    q = {"seite": seite, **({"js": js} if js else {}), **extra}
    basis = "http://localhost:8898/rahmen?" if groesse == "iphone" else "http://localhost:8898/?"
    return basis + urllib.parse.urlencode(q)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ansichten", nargs="*")
    ap.add_argument("--nur-mess", action="store_true")
    ap.add_argument("--groessen", default="iphone,rechner")
    ap.add_argument("--name", default="aktuell")
    ap.add_argument("--theme", default="light")
    a = ap.parse_args()
    ziel = ORDNER / a.name
    (ziel / "mess").mkdir(parents=True, exist_ok=True)
    (ziel / "bild").mkdir(parents=True, exist_ok=True)
    LIN_TEMP.mkdir(parents=True, exist_ok=True)
    views = [z.split("|") for z in (HIER / "ansichten.txt").read_text().splitlines() if z.strip()]
    if a.ansichten:
        views = [v for v in views if v[0] in a.ansichten]
    frei, lock = ["a", "b", "c"], threading.Lock()

    def edge(prof, args, timeout=120):
        return subprocess.run([EDGE, "--headless=new", "--hide-scrollbars", f"--user-data-dir={WIN_TEMP}\\{prof}", *args],
                              capture_output=True, text=True, timeout=timeout)

    def job(v, groesse):
        with lock:
            prof = frei.pop()
        try:
            name, seite, js = (v + ["", ""])[:3]
            w, h0 = FENSTER[groesse]
            extra = {"mess": "1", "theme": a.theme, **({"h": str(h0)} if groesse == "iphone" else {})}
            r = edge(prof, ["--virtual-time-budget=11000", f"--window-size={w},{h0}", "--dump-dom", url(groesse, seite, js, extra)])
            m = re.search(r'<pre id="MESS">(.*?)</pre>', r.stdout, re.S)
            d = json.loads(html.unescape(m.group(1))) if m else {"ausfall": "kein MESS"}
            (ziel / "mess" / f"{name}.{groesse}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1))
            if not a.nur_mess:
                h = max(h0, min(int(d.get("H") or h0) + 20, 6000))
                datei = f"{name}.{groesse}.png"
                extra = {"theme": a.theme, **({"h": str(h)} if groesse == "iphone" else {})}
                edge(prof, ["--virtual-time-budget=11000", f"--window-size={w},{h}", f"--screenshot={WIN_TEMP}\\{datei}",
                            url(groesse, seite, js, extra)])
                if (LIN_TEMP / datei).exists():
                    shutil.move(str(LIN_TEMP / datei), ziel / "bild" / datei)
            return name, groesse, len(d.get("b", [])), d.get("fehler") or ""
        except Exception as e:      # noqa: BLE001 -- ein Ausfall darf den Lauf nicht abbrechen
            return v[0], groesse, "FEHLER", str(e)[:80]
        finally:
            with lock:
                frei.append(prof)

    with cf.ThreadPoolExecutor(3) as ex:
        for f in cf.as_completed([ex.submit(job, v, g) for v in views for g in a.groessen.split(",")]):
            print(*f.result(), flush=True)


if __name__ == "__main__":
    main()
