"""Toneffekte auf Bildereignisse (CUTTER_ARBEITSWEISE W4, CEO-Go 2026-12-07).

Idee aus der Werbevideo-Anleitung: Ton-Akzente genau auf Bildereignisse. Die Effekte werden **in ffmpeg erzeugt**
(keine fremden Dateien, keine Lizenzfragen):

- `whoosh`  gefiltertes rosa Rauschen, an- und abschwellend, Hoehepunkt auf der Mitte des Uebergangs
- `impact`  kurzer tiefer Ton mit fallender Tonhoehe und schnellem Abklingen, Einsatz genau auf dem Moment

Schalter `CUTTER_TONEFFEKTE`: `aus` (Standard, Ton unveraendert), `an` (Whoosh bei Wisch-/Zoom-Uebergang, Impact bei
Punch-in und Shake), `voll` (zusaetzlich ein leiser Whoosh bei jeder Ueberblendung). Grundlage ist die Ereignistabelle
aus W2 (`cutter/ereignisse.py`). Danach wird die Lautheit wie gewohnt auf das Ziel gebracht (`ffmpeg_ops.ton_mastern`).
"""
from __future__ import annotations

from pathlib import Path

from . import ffmpeg_ops as fo

STUFEN = ("aus", "an", "voll")
HZ = fo.ZIEL_HZ_V2
WHOOSH_S = 0.5
IMPACT_S = 0.6
PEGEL = {"whoosh": 0.30, "whoosh_leise": 0.16, "impact": 0.55}     # Anteil im Mix -- dezent, Startwerte (Hoerabnahme)


def stufe(env: dict | None) -> str:
    wert = str((env or {}).get("CUTTER_TONEFFEKTE", "aus")).strip().lower()
    return wert if wert in STUFEN else "aus"


def plan(tab: dict, stufe_: str) -> list[dict]:
    """Welche Effekte wohin: [{typ, sek (Einsatz), auf (Ereignis-Sekunde), pegel}]."""
    if stufe_ == "aus" or not tab or not tab.get("ereignisse"):
        return []
    out: list[dict] = []
    for e in tab["ereignisse"]:
        if e["art"] == "uebergang" and e.get("typ") in ("whip", "zoom"):
            mitte = round(e["sek"] + float(e.get("dauer") or 0) / 2, 3)
            out.append({"typ": "whoosh", "auf": mitte, "sek": round(max(0.0, mitte - WHOOSH_S / 2), 3), "pegel": PEGEL["whoosh"]})
        elif stufe_ == "voll" and e["art"] == "uebergang" and e.get("typ") == "weich":
            mitte = round(e["sek"] + float(e.get("dauer") or 0) / 2, 3)
            out.append({"typ": "whoosh", "auf": mitte, "sek": round(max(0.0, mitte - WHOOSH_S / 2), 3), "pegel": PEGEL["whoosh_leise"]})
        elif (e["art"] == "bewegung" and e.get("typ") == "punch_in") or (e["art"] == "effekt" and e.get("typ") == "shake"):
            out.append({"typ": "impact", "auf": e["sek"], "sek": e["sek"], "pegel": PEGEL["impact"]})
    return out


def quelle(typ: str) -> str:
    """lavfi-Quelle eines Effekts (Stereo, 48 kHz)."""
    if typ == "whoosh":
        h = WHOOSH_S / 2
        return (f"anoisesrc=d={WHOOSH_S}:c=pink:r={HZ}:a=0.9,highpass=f=350,lowpass=f=5000,"
                f"afade=t=in:d={h}:curve=qsin,afade=t=out:st={h}:d={h}:curve=qsin,aformat=channel_layouts=stereo")
    if typ == "impact":
        return (f"aevalsrc='0.9*sin(2*PI*(48+90*exp(-t*28))*t)*exp(-t*8)':d={IMPACT_S}:s={HZ},"
                "lowpass=f=900,aformat=channel_layouts=stereo")
    raise ValueError(f"unbekannter Effekt {typ!r}")


def graph(effekte: list[dict]) -> str:
    """filter_complex: Eingang 0 = Reel; Effekte als eigene Quellen, verzoegert und mit dem Originalton gemischt."""
    teile, labels = [], []
    for i, fx in enumerate(effekte):
        ms = int(round(fx["sek"] * 1000))
        teile.append(f"{quelle(fx['typ'])},volume={fx['pegel']:.2f},adelay={ms}|{ms}[fx{i}]")
        labels.append(f"[fx{i}]")
    # Begrenzer nach dem Mischen: kurze Effekt-Spitzen duerfen die Lautheit des ganzen Reels nicht druecken
    teile.append(f"[0:a]{''.join(labels)}amix=inputs={len(effekte) + 1}:duration=first:normalize=0,"
                 "alimiter=limit=0.7:attack=2:release=60:level=false[a]")
    return ";".join(teile)


def einmischen(reel, tab: dict, *, stufe_: str, ziel_lufs: float, mastern: bool = True) -> dict:
    """Effekte ins fertige Reel mischen (Bild wird kopiert) und die Lautheit neu einstellen. Ersetzt `reel` nur bei
    Erfolg. -> {ok, effekte: [...]} bzw. {ok: False, fehler}. Ohne Effekte: nichts passiert."""
    effekte = plan(tab, stufe_)
    if not effekte:
        return {"ok": True, "effekte": []}
    reel = Path(reel)
    roh = reel.with_suffix(".fx.mkv")
    cmd = ["ffmpeg", "-y", "-i", str(reel), "-filter_complex", graph(effekte), "-map", "0:v:0", "-map", "[a]",
           "-c:v", "copy", "-c:a", "pcm_s16le", "-ar", str(HZ), "-ac", "2", str(roh)]
    try:
        if not fo._run(cmd):
            return {"ok": False, "fehler": fo.letzter_fehler[-300:]}
        tmp = reel.with_suffix(".fx.mp4")
        ok = fo.ton_mastern(roh, tmp, ziel_lufs=ziel_lufs) if mastern else fo._run(
            ["ffmpeg", "-y", "-i", str(roh), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", str(tmp)])
        if not ok:
            tmp.unlink(missing_ok=True)
            return {"ok": False, "fehler": fo.letzter_fehler[-300:]}
        tmp.replace(reel)
        return {"ok": True, "effekte": [{k: round(v, 3) if isinstance(v, float) else v for k, v in fx.items()} for fx in effekte]}
    finally:
        roh.unlink(missing_ok=True)
