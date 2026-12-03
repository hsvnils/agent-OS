"""Clip-Beschreibungen als Text (CUTTER_AUSBAU C5, CEO 2026-12-03: „Lokal -- Geschwindigkeit ist unwichtig, das kann
stetig, aber langsam sein“).

Stufe 1 (dieses Modul, lokal, ohne KI, kostenlos): je Clip einmal messen und als Text mit Zeitmarken speichern --
laute Momente (Lautheitsverlauf), Szenenwechsel, Bewegung (Staerke und Lage), Kameraschwenk und Sprache (lokales
Whisper mit Glossar). Auswahl und Hook-Suche lesen das, statt den Clip neu anzusehen.
Stufe 2 (CEO-Go 2026-12-03): Bildbeschreibung von 2-3 Standbildern je Clip mit dem lokalen Bildmodell `gemma3:12b`
ueber Ollama auf dem MACO470 (`CUTTER_BILD_URL`, `CUTTER_BILD_MODELL`; `CUTTER_BILD=0` schaltet ab). Nichts geht nach
aussen; laeuft Ollama nicht, wird der Bildteil spaeter nachgeholt. Das Modell bleibt nur kurz geladen (`keep_alive`),
damit das Backoffice-Modell Platz hat.

Speicher: `<REEL_STATE>/clip_texte.jsonl` (append-only), Schluessel = Datei-Signatur (echter Pfad, Groesse,
Aenderungszeit). Aendert sich eine Datei, wird sie neu beschrieben; die juengste Zeile gilt.
Stetig: Der Cutter-Worker beschreibt im Leerlauf je Runde einen Clip (`CUTTER_CLIP_TEXTE=0` schaltet ab);
von Hand: `python -m cutter.clip_texte --max 20`.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import statistics
import subprocess
import time
import urllib.request
from pathlib import Path

from . import ffmpeg_ops as fo

DATEI = "clip_texte.jsonl"
STAND = 1                       # Version der Beschreibung; hoehere Version -> Clip wird neu beschrieben
HOEHEPUNKT_LU = 6.0             # laut = mindestens 6 LU ueber dem Median des Clips
HOEHEPUNKT_ABSTAND = 3.0        # Sekunden zwischen zwei Hoehepunkten
MAX_HOEHEPUNKTE = 3
MIN_ABSCHNITT = 2               # Bild-Abschnitte unter 2 s gehen im Nachbarn auf
RUHIG, VIEL = 1.5, 6.0
BILD_URL = "http://192.168.178.184:11434"   # Ollama auf dem MACO470 (aus WSL nur ueber die LAN-Adresse erreichbar)
BILD_MODELL = "gemma3:12b"                  # gemessen 2026-12-03: ~10 s je Bild; gemma3:27b laedt nicht (zu gross)
BILD_PROMPT = ("Du siehst ein Standbild aus einem Fan-Video im Fussballstadion (Hamburger SV). Beschreibe in hoechstens "
               "zwei kurzen deutschen Saetzen, was zu sehen ist (z. B. Spielszene, Tor, Jubel, Choreo, Pyro, Fangesang, "
               "Spieler, Fahnen). Danach eine Zeile 'Stichworte:' mit 3-6 Stichworten. Keine Namen erfinden.")          # mittlere Pixelaenderung (motiv.schwerpunkte): darunter ruhig, darueber viel Bewegung


def signatur(pfad) -> str:
    """Geraeteunabhaengig (NAS sieht `/reelsrc/...`, MACO470 `/mnt/nas-clips/...`): Spielordner/Datei, Groesse,
    Aenderungszeit in ganzen Sekunden (CIFS und Btrfs speichern unterschiedlich fein)."""
    p = Path(os.path.realpath(pfad))
    st = p.stat()
    return f"{p.parent.name}/{p.name}|{st.st_size}|{int(st.st_mtime)}"


def zeit(t: float) -> str:
    t = max(0, int(round(t)))
    return f"{t // 60}:{t % 60:02d}"


# -- Messen ------------------------------------------------------------------------------------------------------

def lautheit_verlauf(pfad: Path, timeout: int = 300) -> list[tuple[float, float]]:
    """Momentan-Lautheit (Zeit, LUFS) aus ebur128, ca. 10 Werte je Sekunde. [] bei Fehler/ohne Ton."""
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(pfad), "-vn", "-af",
                            "ebur128=framelog=info", "-f", "null", "-"], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return []
    return [(float(t), float(m)) for t, m in re.findall(r"\bt:\s*([\d.]+)\s+TARGET:.*?\bM:\s*(-?[\d.]+)", r.stderr or "")]


def lautester_aus(verlauf: list[tuple[float, float]]) -> tuple[float, float] | None:
    """Wie `ffmpeg_ops.lies_lautesten`: Stelle mit hoechstem Momentan-Pegel, None unter -60 LUFS."""
    if not verlauf:
        return None
    pegel, t = max((m, t) for t, m in verlauf)
    return None if pegel < -60 else (round(max(0.0, t - 0.2), 2), pegel)


def hoehepunkte(verlauf: list[tuple[float, float]]) -> list[dict]:
    """Laute Momente: Spitzen >= HOEHEPUNKT_LU ueber dem Median, mit Abstand, lauteste zuerst."""
    werte = [(t, m) for t, m in verlauf if m > -70]
    if len(werte) < 5:
        return []
    median = statistics.median(m for _, m in werte)
    out: list[dict] = []
    for t, m in sorted(werte, key=lambda x: -x[1]):
        if m - median < HOEHEPUNKT_LU or len(out) >= MAX_HOEHEPUNKTE:
            break
        if all(abs(t - h["t"]) >= HOEHEPUNKT_ABSTAND for h in out):
            out.append({"t": round(max(0.0, t - 0.2), 2), "lufs": round(m, 1), "ueber_median": round(m - median, 1)})
    return out


def bewegung(werte: list[tuple[float, float]], fps: float, dauer: float) -> list[dict]:
    """Je Sekunde Staerke und Lage -> zusammengefasste Abschnitte {von, bis, art, lage}."""
    sek: list[tuple[str, str]] = []
    for s in range(max(1, int(round(dauer)))):
        teil = werte[int(s * fps):int((s + 1) * fps)]
        if not teil:
            break
        staerke = sum(st for _, st in teil) / len(teil)
        x = sum(xx * st for xx, st in teil) / max(1e-9, sum(st for _, st in teil))
        art = "ruhig" if staerke < RUHIG else ("viel Bewegung" if staerke > VIEL else "Bewegung")
        lage = "" if art == "ruhig" else ("links" if x < 0.4 else "rechts" if x > 0.6 else "Mitte")
        sek.append((art, lage))
    out: list[dict] = []
    for i, (art, lage) in enumerate(sek):
        if out and out[-1]["art"] == art and out[-1]["lage"] == lage:
            out[-1]["bis"] = i + 1
        else:
            out.append({"von": i, "bis": i + 1, "art": art, "lage": lage})
    return _zusammenfassen(out)


def _zusammenfassen(abschnitte: list[dict], mindest: int = MIN_ABSCHNITT) -> list[dict]:
    """Abschnitte unter `mindest` Sekunden gehen im vorigen (am Anfang: im naechsten) auf; danach Gleiches verbinden."""
    out: list[dict] = []
    for a in abschnitte:
        if out and a["bis"] - a["von"] < mindest:
            out[-1]["bis"] = a["bis"]
        elif out and out[-1]["bis"] - out[-1]["von"] < mindest and len(out) == 1:
            out[-1] = dict(a, von=out[-1]["von"])
        elif out and out[-1]["art"] == a["art"] and out[-1]["lage"] == a["lage"]:
            out[-1]["bis"] = a["bis"]
        else:
            out.append(dict(a))
    return out


def beschreiben(pfad, *, sprache: bool = True) -> dict | None:
    """Clip messen und beschreiben. None, wenn die Datei nicht lesbar ist."""
    from . import motiv
    pfad = Path(pfad)
    info = fo.probe(pfad)
    if info is None or info.dauer <= 0:
        return None
    verlauf = lautheit_verlauf(pfad) if info.hat_audio else []
    hoch = hoehepunkte(verlauf)
    lautester = lautester_aus(verlauf)
    szenen = [round(t, 2) for t in fo.szenen_zeiten(pfad)]
    spur = motiv.spur(pfad, 0.0, info.dauer) or []
    abschnitte = bewegung(spur, motiv.ANALYSE_FPS, info.dauer)
    worte: list[dict] = []
    geprueft = not info.hat_audio                 # ohne Ton gibt es nichts zu hoeren
    if sprache and info.hat_audio:
        from . import glossar
        from . import transkription as tr
        if tr.verfuegbar():
            worte = tr.transkribiere(pfad, glossar=glossar.laden())
            geprueft = True
    d = {"stand": STAND, "pfad": str(pfad), "spiel": pfad.parent.name, "dauer": round(info.dauer, 2),
         "format": f"{info.breite}x{info.hoehe}", "ton": info.hat_audio,
         "lautester": {"t": lautester[0], "lufs": lautester[1]} if lautester else None,
         "hoehepunkte": hoch, "szenen": szenen, "bewegung": abschnitte, "sprache": worte,
         "sprache_geprueft": geprueft}
    d["text"] = als_text(d)
    return d


def bild_zeiten(d: dict) -> list[float]:
    """2-3 Standbilder: lautester Moment (sonst 30 %), Mitte, 80 % -- mindestens 2 s auseinander."""
    dauer = float(d.get("dauer") or 0)
    if dauer <= 0:
        return []
    l = (d.get("lautester") or {}).get("t")
    kand = [l if l is not None else dauer * 0.3, dauer * 0.5, dauer * 0.8]
    out: list[float] = []
    for t in kand:
        t = round(min(max(0.0, t), max(0.0, dauer - 0.1)), 2)
        if all(abs(t - x) >= 2.0 for x in out):
            out.append(t)
    return out


def standbild(pfad: Path, t: float, timeout: int = 60) -> bytes:
    """Ein JPEG (896 px breit, Eingabegroesse von Gemma 3) per ffmpeg. b'' bei Fehler."""
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(pfad),
                            "-frames:v", "1", "-vf", "scale=896:-2", "-f", "image2pipe", "-vcodec", "mjpeg", "-"],
                           capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return b""
    return r.stdout if r.returncode == 0 else b""


def bildmodell_bereit(url: str = BILD_URL, modell: str = BILD_MODELL, timeout: float = 3.0) -> bool:
    """Ollama erreichbar und Modell vorhanden?"""
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/tags", timeout=timeout) as r:
            namen = {m.get("name") for m in json.loads(r.read()).get("models", [])}
    except Exception:
        return False
    return modell in namen or f"{modell}:latest" in namen


def frage_bildmodell(jpeg: bytes, url: str = BILD_URL, modell: str = BILD_MODELL, timeout: int = 600) -> str:
    body = json.dumps({"model": modell, "prompt": BILD_PROMPT, "images": [base64.b64encode(jpeg).decode()],
                       "stream": False, "keep_alive": "1m", "options": {"num_predict": 120, "temperature": 0.2}}).encode()
    req = urllib.request.Request(url.rstrip("/") + "/api/generate", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return str(json.loads(r.read()).get("response") or "").strip()


def zerlegen(antwort: str) -> tuple[str, list[str]]:
    """Antwort -> (Beschreibung, Stichworte)."""
    text, worte = [], []
    for zeile in antwort.splitlines():
        z = zeile.strip().strip("*").strip()
        if z.lower().startswith("stichworte"):
            worte = [w.strip(" .*") for w in z.split(":", 1)[-1].split(",") if w.strip(" .*")]
        elif z:
            text.append(z)
    return " ".join(text)[:400], worte[:8]


def bild_beschreiben(pfad: Path, d: dict, *, url: str = BILD_URL, modell: str = BILD_MODELL, frage=None) -> dict | None:
    """Stufe 2: Standbilder beschreiben -> {modell, bilder: [{t, text, stichworte}], stichworte}. None bei Fehler."""
    frage = frage or (lambda jpeg: frage_bildmodell(jpeg, url, modell))
    bilder, alle = [], []
    for t in bild_zeiten(d):
        jpeg = standbild(pfad, t)
        if not jpeg:
            continue
        try:
            text, worte = zerlegen(frage(jpeg))
        except Exception:
            return None                                   # Modell weg -> spaeter erneut versuchen
        bilder.append({"t": t, "text": text, "stichworte": worte})
        for w in worte:
            if w.lower() not in {x.lower() for x in alle}:
                alle.append(w)
    return {"modell": modell, "bilder": bilder, "stichworte": alle} if bilder else None


def als_text(d: dict) -> str:
    """Lesbare Beschreibung mit Zeitmarken (fuer Menschen und fuer LUNA)."""
    z = [f"{d.get('spiel', '')}: {Path(str(d.get('pfad', ''))).name}, {float(d.get('dauer') or 0):.0f} s, {d.get('format', '')}"
         + ("" if d.get("ton") else ", ohne Ton")]
    if d.get("hoehepunkte"):
        z.append("Laute Momente: " + ", ".join(
            f"{zeit(h['t'])} (+{h['ueber_median']:.0f} LU{', sehr laut – Jubel?' if h['ueber_median'] >= 12 else ''})"
            for h in d["hoehepunkte"]))
    elif d.get("ton"):
        z.append("Ton gleichmaessig, kein herausragender Moment")
    if d.get("szenen"):
        z.append(f"{len(d['szenen'])} Szenenwechsel: " + ", ".join(zeit(t) for t in d["szenen"][:8]))
    if d.get("bewegung"):
        teile = []
        for b in d["bewegung"]:
            schwenk = b["art"] == "viel Bewegung" and b["lage"] == "Mitte" and b["bis"] - b["von"] >= 3
            art = "Kameraschwenk oder Gewusel" if schwenk else b["art"]
            teile.append(f"{zeit(b['von'])}–{zeit(b['bis'])} {art}" + (f" {b['lage']}" if b["lage"] else ""))
        z.append("Bewegung: " + "; ".join(teile))
    if d.get("ton") and not d.get("sprache_geprueft"):
        z.append("Sprache: noch nicht geprueft (keine Spracherkennung auf diesem Geraet)")
    for b in (d.get("bild") or {}).get("bilder") or []:
        z.append(f"Bildinhalt {zeit(b['t'])}: {b['text']}")
    if (d.get("bild") or {}).get("stichworte"):
        z.append("Stichworte: " + ", ".join(d["bild"]["stichworte"]))
    if d.get("sprache"):
        z.append("Sprache: " + " ".join(f"{zeit(w['start'])} „{w['text'].strip()}“" for w in d["sprache"][:6]))
    return "\n".join(z)


# -- Speicher ----------------------------------------------------------------------------------------------------

class ClipTexte:
    def __init__(self, state_dir):
        self.pfad = Path(state_dir) / DATEI

    def alle(self) -> dict[str, dict]:
        out: dict[str, dict] = {}
        if not self.pfad.exists():
            return out
        for zeile in self.pfad.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(zeile)
            except ValueError:
                continue
            if e.get("sig"):
                out[e["sig"]] = e
        return out

    def holen(self, pfad) -> dict | None:
        try:
            e = self.alle().get(signatur(pfad))
        except OSError:
            return None
        return e if e and e.get("stand", 0) >= STAND else None

    def speichern(self, pfad, d: dict) -> None:
        self.pfad.parent.mkdir(parents=True, exist_ok=True)
        with self.pfad.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"sig": signatur(pfad), "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **d},
                               ensure_ascii=False) + "\n")


def clips(source) -> list[Path]:
    """Alle Videos der Spielordner (eine Ebene), sortiert."""
    from . import reel_source as rq
    out: list[Path] = []
    src = Path(source)
    if not src.is_dir():
        return out
    for d in sorted(p for p in src.iterdir() if p.is_dir() and rq.ist_spielordner(p.name)):
        out += sorted(p for p in d.iterdir() if p.is_file() and p.suffix.lower() in fo.VIDEO_EXT
                      and not p.name.startswith("."))
    return out


def weiter(source, state_dir, *, max_n: int = 1, sprache: bool = True, bild: bool = False,
           bild_url: str = BILD_URL, bild_modell: str = BILD_MODELL) -> list[str]:
    """Bis zu `max_n` Clips beschreiben oder ergaenzen (Sprache bzw. Bildinhalt nachholen). -> Namen. Wirft nie.
    Vorhandene Messwerte bleiben, nur fehlende Teile werden nachgerechnet."""
    store = ClipTexte(state_dir)
    nachholen = False
    if sprache:                                   # Sprache nachholen, sobald es eine Spracherkennung gibt
        from . import transkription as tr
        nachholen = bool(tr.verfuegbar())
    bild = bild and bildmodell_bereit(bild_url, bild_modell)
    try:
        vorhanden = {s: e for s, e in store.alle().items() if e.get("stand", 0) >= STAND}
    except OSError:
        return []
    fertig: list[str] = []
    for p in clips(source):
        if len(fertig) >= max_n:
            break
        try:
            e = vorhanden.get(signatur(p))
            neu_messen = e is None or (nachholen and e.get("ton") and not e.get("sprache_geprueft"))
            bild_fehlt = bild and not (e or {}).get("unlesbar") and not (e or {}).get("bild")
            if not neu_messen and not bild_fehlt:
                continue
            if neu_messen:
                d = beschreiben(p, sprache=sprache)
                if d is None:
                    d = {"stand": STAND, "pfad": str(p), "unlesbar": True, "text": f"{p.name}: nicht lesbar"}
                if e and e.get("bild"):
                    d["bild"] = e["bild"]                 # Bildinhalt bleibt beim Nachholen der Sprache
            else:
                d = {k: v for k, v in e.items() if k not in ("sig", "ts")}
            if bild and not d.get("unlesbar") and not d.get("bild"):
                b = bild_beschreiben(p, d, url=bild_url, modell=bild_modell)
                if b:
                    d["bild"] = b
                    d["text"] = als_text(d)
                elif not neu_messen:
                    continue                              # nichts Neues -> nicht speichern, spaeter erneut
            elif neu_messen and d.get("bild") and not d.get("unlesbar"):
                d["text"] = als_text(d)                   # uebernommener Bildinhalt gehoert in den Text
            store.speichern(p, d)
            fertig.append(p.name)
        except Exception:
            continue
    return fertig


def main(argv=None) -> int:
    from .pipeline import _lade_env
    env = _lade_env()
    p = argparse.ArgumentParser(description="Clip-Beschreibungen (C5) fuer das Reel-Archiv erzeugen.")
    p.add_argument("--source", default=env.get("REEL_SOURCE", "/mnt/nas-clips"))
    p.add_argument("--state", default=env.get("REEL_STATE", "~/ReelState"))
    p.add_argument("--max", type=int, default=5, help="Hoechstens so viele Clips in diesem Lauf (Default 5).")
    p.add_argument("--ohne-sprache", action="store_true", help="Kein Whisper (schneller).")
    p.add_argument("--zeigen", default="", help="Beschreibung eines Clips (Pfad) ausgeben statt zu rechnen.")
    a = p.parse_args(argv)
    state = Path(a.state).expanduser()
    if a.zeigen:
        e = ClipTexte(state).holen(a.zeigen)
        print(e["text"] if e else "(noch keine Beschreibung)")
        return 0
    for name in weiter(Path(a.source).expanduser(), state, max_n=a.max, sprache=not a.ohne_sprache):
        print("beschrieben:", name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
