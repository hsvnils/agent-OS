"""Uebergabe an DaVinci Resolve Free per FCPXML (CUTTER_AUSBAU C6, CEO-Go 2026-12-03).

Resolve Free laesst sich nicht per Skript steuern (Skript-API/MCP nur in Studio). Der Cutter schreibt deshalb zum Reel
eine FCPXML-Datei (Version 1.9), die der CEO per `Datei > Importieren > Timeline` oeffnet und nacharbeitet.

Was in der Datei steht (die Probe zeigt, was Resolve davon uebernimmt):
- Zeitachse 1080x1920, 30 Bilder/s; je Clip Quelldatei, Ausschnitt (Start/Dauer) und „Fuellen“ auf 9:16;
- harte Schnitte, Ueberblendung (Cross Dissolve) nur beim Spielwechsel;
- Push-in bei B-Roll als Zoom-Keyframes (1,00 -> 1,12);
- Lautstaerke je Clip (Pegelkorrektur aus C4) und eine Marke mit dem Spielnamen bei jedem Spielwechsel.

Pfade: Resolve laeuft unter Windows. `src_url()` setzt Linux-Pfade per Zuordnung in Windows-Dateiadressen um
(Standard: `/mnt/nas-clips` -> `file://192.168.178.129/SocialMediaTeam`, ueberschreibbar).
"""
from __future__ import annotations

import argparse
import json
import subprocess
from fractions import Fraction
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import quoteattr

FPS = 30
BREITE, HOEHE = 1080, 1920
UEBERGANG_S = 0.35
ZOOM = (1.0, 1.12)
CROSS_DISSOLVE = "FxPlug:4731E73A-8DAC-4113-9A30-AE85B1761265"
ZUORDNUNG_STANDARD = {"/mnt/nas-clips": "file://192.168.178.129/SocialMediaTeam"}


def zeit(sek: float, fps: Fraction = Fraction(FPS)) -> str:
    """Sekunden als FCPXML-Zeit auf ganze Bilder gerundet, z. B. 2.5 s bei 30 fps -> '75/30s'."""
    bilder = round(Fraction(sek).limit_denominator(100000) * fps)
    t = Fraction(bilder) / fps
    return f"{t.numerator}/{t.denominator}s" if t.denominator != 1 else f"{t.numerator}s"


def src_url(pfad, zuordnung: dict[str, str] | None = None) -> str:
    """Linux-Pfad -> Datei-Adresse fuer Resolve unter Windows. Laengste passende Zuordnung gewinnt."""
    p = str(pfad)
    for vor, ziel in sorted((zuordnung or ZUORDNUNG_STANDARD).items(), key=lambda x: -len(x[0])):
        if p == vor or p.startswith(vor.rstrip("/") + "/"):
            rest = p[len(vor.rstrip("/")):]
            return ziel.rstrip("/") + quote(rest)
    return "file://" + quote(p)


def quelle(pfad) -> dict:
    """Bildrate, Masse, Dauer, Ton per ffprobe."""
    r = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(pfad)],
                       capture_output=True, text=True, timeout=60)
    d = json.loads(r.stdout or "{}")
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), None)
    try:
        fps = Fraction(v.get("r_frame_rate") or "30/1")
    except (ValueError, ZeroDivisionError):
        fps = Fraction(30)
    return {"fps": fps if fps > 0 else Fraction(30), "breite": int(v.get("width") or 0), "hoehe": int(v.get("height") or 0),
            "dauer": float(d.get("format", {}).get("duration") or 0), "ton": a is not None,
            "hz": int((a or {}).get("sample_rate") or 48000), "kanaele": int((a or {}).get("channels") or 2)}


def bauen(segmente: list[dict], *, name: str, quellen: dict | None = None, zuordnung: dict | None = None) -> str:
    """segmente: [{pfad, start, dauer, spiel, zoom(bool), pegel_db(float)}] in Reel-Reihenfolge."""
    quellen = quellen if quellen is not None else {}
    res, assets, ids = [f'    <format id="r0" name="FFVideoFormat1080x1920p30" frameDuration="1/{FPS}s" '
                        f'width="{BREITE}" height="{HOEHE}"/>',
                        f'    <effect id="x1" name="Cross Dissolve" uid="{CROSS_DISSOLVE}"/>'], [], {}
    for s in segmente:
        p = str(s["pfad"])
        if p in ids:
            continue
        q = quellen.get(p) or quelle(p)
        quellen[p] = q
        n = len(ids) + 1
        ids[p] = f"a{n}"
        fd = 1 / q["fps"]
        res.append(f'    <format id="f{n}" frameDuration="{fd.numerator}/{fd.denominator}s" width="{q["breite"]}" '
                   f'height="{q["hoehe"]}"/>')
        assets.append(f'    <asset id="a{n}" name={quoteattr(Path(p).name)} src={quoteattr(src_url(p, zuordnung))} '
                      f'start="0s" duration="{zeit(q["dauer"], q["fps"])}" hasVideo="1" format="f{n}"'
                      + (f' hasAudio="1" audioSources="1" audioChannels="{q["kanaele"]}" audioRate="{q["hz"]}"' if q["ton"] else "")
                      + "/>")
    spine, t, vorher = [], 0.0, None
    for i, s in enumerate(segmente):
        q = quellen[str(s["pfad"])]
        if vorher is not None and s.get("spiel") != vorher and t > UEBERGANG_S:
            spine.append(f'        <transition name="Cross Dissolve" offset="{zeit(t - UEBERGANG_S / 2)}" '
                         f'duration="{zeit(UEBERGANG_S)}"><filter-video ref="x1" name="Cross Dissolve"/></transition>')
        kinder = ['          <adjust-conform type="fill"/>']
        if s.get("zoom"):
            a, b = s["start"], s["start"] + s["dauer"]
            kinder.append('          <adjust-transform scale="1 1"><param name="scale"><keyframeAnimation>'
                          f'<keyframe time="{zeit(a, q["fps"])}" value="{ZOOM[0]} {ZOOM[0]}" interp="ease"/>'
                          f'<keyframe time="{zeit(b, q["fps"])}" value="{ZOOM[1]} {ZOOM[1]}" interp="ease"/>'
                          '</keyframeAnimation></param></adjust-transform>')
        if s.get("pegel_db"):
            kinder.append(f'          <adjust-volume amount="{float(s["pegel_db"]):+.1f}dB"/>')
        if s.get("spiel") != vorher:
            kinder.append(f'          <marker start="{zeit(s["start"], q["fps"])}" duration="{zeit(1 / FPS)}" '
                          f'value={quoteattr(str(s.get("spiel") or ""))}/>')
        spine.append(f'        <asset-clip ref="{ids[str(s["pfad"])]}" name={quoteattr(Path(str(s["pfad"])).name)} '
                     f'offset="{zeit(t)}" start="{zeit(s["start"], q["fps"])}" duration="{zeit(s["dauer"])}" format="f{list(ids).index(str(s["pfad"])) + 1}">\n'
                     + "\n".join(kinder) + "\n        </asset-clip>")
        t += round(s["dauer"] * FPS) / FPS
        vorher = s.get("spiel")
    return ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<!DOCTYPE fcpxml>\n<fcpxml version=\"1.9\">\n  <resources>\n"
            + "\n".join(res + assets) + "\n  </resources>\n  <library>\n    <event name=\"Hanserautisch\">\n"
            f"      <project name={quoteattr(name)}>\n"
            f"        <sequence format=\"r0\" duration=\"{zeit(t)}\" tcStart=\"0s\" tcFormat=\"NDF\" audioLayout=\"stereo\" audioRate=\"48k\">\n"
            "      <spine>\n" + "\n".join(spine) + "\n      </spine>\n        </sequence>\n      </project>\n"
            "    </event>\n  </library>\n</fcpxml>\n")


def aus_metadata(meta: dict) -> list[dict]:
    """Segmente aus der `metadata.json` eines Reels (Nachtlauf/Variante): Reihenfolge, Ausschnitt, Spiel, Pegel."""
    clips = {Path(c).name: c for c in meta.get("verwendete_clips") or []}
    pegel = {t["datei"]: t.get("korrektur_db") for t in (meta.get("schnitt") or {}).get("ton") or []}
    out = []
    for d in (meta.get("schnitt") or {}).get("details") or []:
        name = d["datei"].split("_", 1)[1] if d["datei"][:3].isdigit() and "_" in d["datei"] else d["datei"]
        if name not in clips:
            continue
        a, b = (float(x) for x in d["ausschnitt"].rstrip("s").split("-"))
        out.append({"pfad": clips[name], "start": a, "dauer": b - a, "spiel": Path(clips[name]).parent.name,
                    "zoom": d.get("typ") == "broll", "pegel_db": pegel.get(d["datei"])})
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="FCPXML fuer DaVinci Resolve aus der metadata.json eines Reels.")
    p.add_argument("metadata", help="Pfad zur metadata.json des Reels")
    p.add_argument("-o", "--ausgabe", default="", help="Ziel (.fcpxml); Standard neben der metadata.json")
    p.add_argument("--zuordnung", action="append", default=[], help="Pfad-Zuordnung LINUX=URL, mehrfach moeglich")
    a = p.parse_args(argv)
    meta = json.loads(Path(a.metadata).read_text(encoding="utf-8"))
    zuo = dict(z.split("=", 1) for z in a.zuordnung) or None
    ziel = Path(a.ausgabe or Path(a.metadata).with_name("reel.fcpxml"))
    ziel.write_text(bauen(aus_metadata(meta), name=f"Reel {meta.get('datum', '')}", zuordnung=zuo), encoding="utf-8")
    print(ziel)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
