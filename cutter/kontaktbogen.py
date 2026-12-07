"""Kontaktbogen je Reel (CUTTER_ARBEITSWEISE W3, CEO-Go 2026-12-07).

Ein hochkantes Bild fuers iPhone: oben der Einstieg (Hook), darunter je Schnitt drei Standbilder -- kurz davor, auf
dem Schnitt, kurz danach -- und je Effekt/Punch-in das Bild auf dem Moment. Jede Zeile ist beschriftet (Zeit, Bildnummer,
Art). Grundlage ist die Ereignistabelle aus W2 (`cutter/ereignisse.py`). Standbilder per ffmpeg, Zusammensetzen mit
Pillow. Der CEO sieht so die Schnitte auf einen Blick, ohne das Video abzuspielen.
"""
from __future__ import annotations

import io
import subprocess
from pathlib import Path

FELD_B, FELD_H = 180, 320            # ein Standbild (9:16)
LUECKE = 8
TEXT_H = 34
RAND = 16
KOPF_H = 56
VERSATZ = 0.2                         # Sekunden vor/nach dem Schnitt
MAX_ZEILEN = 14                       # haelt das Bild unter Telegrams Grenzen (Breite + Hoehe <= 10000)
SCHRIFT = ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf")
HINTERGRUND, TEXTFARBE, NEBEN = (16, 22, 36), (240, 244, 252), (150, 165, 190)


def _zeit(sek: float) -> str:
    m, s = divmod(max(0.0, float(sek)), 60)
    return f"{int(m)}:{s:04.1f}".replace(".", ",")


def zeilen(tab: dict) -> list[dict]:
    """Was in den Bogen kommt: [{titel, zeiten: [sek, ...]}] aus der Ereignistabelle."""
    ende = float(tab["dauer_sek"])
    letzte = max(0.0, ende - 1.0 / tab.get("fps", 30))
    klemmen = lambda t: round(min(max(0.0, t), letzte), 3)          # noqa: E731
    ev = tab["ereignisse"]
    out = [{"titel": "Einstieg (Hook) · 0:00,0 · Bild 0", "zeiten": [0.0, klemmen(0.5), klemmen(1.0)]}]
    uebergang = {e["nach_clip"]: e for e in ev if e["art"] == "uebergang"}
    k = 0
    for e in ev:
        if e["art"] == "clip" and e["nr"] > 1:
            k += 1
            u = uebergang.get(e["nr"] - 1, {})
            ov = float(u.get("dauer") or 0)
            art = u.get("typ") or "hart"
            out.append({"titel": f"Schnitt {k} · {_zeit(e['sek'])} · Bild {e['bild']} · {art}",
                        "zeiten": [klemmen(e["sek"] - VERSATZ), klemmen(e["sek"] + ov / 2), klemmen(e["sek"] + ov + VERSATZ)]})
        elif e["art"] in ("effekt", "bewegung") and e.get("typ") != "push_in":
            out.append({"titel": f"{e['typ'].replace('_', '-').capitalize()} (Clip {e.get('nr')}) · {_zeit(e['sek'])} · Bild {e['bild']}",
                        "zeiten": [klemmen(e["sek"] - VERSATZ), klemmen(e["sek"]), klemmen(e["sek"] + VERSATZ)]})
    return out[:MAX_ZEILEN]


def standbild(video: Path, sek: float):
    """Ein Bild aus dem Video, auf FELD_B x FELD_H verkleinert (Pillow-Bild)."""
    from PIL import Image
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{sek:.3f}", "-i", str(video), "-frames:v", "1",
                        "-vf", f"scale={FELD_B}:{FELD_H}:force_original_aspect_ratio=decrease,"
                               f"pad={FELD_B}:{FELD_H}:(ow-iw)/2:(oh-ih)/2", "-f", "image2pipe", "-vcodec", "png", "-"],
                       capture_output=True, timeout=60)
    if r.returncode != 0 or not r.stdout:
        return Image.new("RGB", (FELD_B, FELD_H), (40, 40, 40))
    return Image.open(io.BytesIO(r.stdout)).convert("RGB")


def _schrift(groesse: int):
    from PIL import ImageFont
    for s in SCHRIFT:
        try:
            return ImageFont.truetype(s, groesse)
        except OSError:
            continue
    return ImageFont.load_default()


def erstellen(video, tab: dict, ziel, *, titel: str = "") -> dict:
    """Kontaktbogen als JPEG nach `ziel`. -> {ok, pfad, zeilen, breite, hoehe} oder {ok: False, fehler}. Wirft nie."""
    try:
        from PIL import Image, ImageDraw
        video, ziel = Path(video), Path(ziel)
        z = zeilen(tab)
        breite = RAND * 2 + 3 * FELD_B + 2 * LUECKE
        hoehe = KOPF_H + len(z) * (TEXT_H + FELD_H + LUECKE) + RAND
        bogen = Image.new("RGB", (breite, hoehe), HINTERGRUND)
        d = ImageDraw.Draw(bogen)
        gross, klein = _schrift(22), _schrift(16)
        d.text((RAND, 14), titel or f"Kontaktbogen · {_zeit(tab['dauer_sek'])} · {tab['bilder']} Bilder", font=gross, fill=TEXTFARBE)
        y = KOPF_H
        for zeile in z:
            d.text((RAND, y + 8), zeile["titel"], font=klein, fill=NEBEN)
            y += TEXT_H
            for i, t in enumerate(zeile["zeiten"]):
                bogen.paste(standbild(video, t), (RAND + i * (FELD_B + LUECKE), y))
            y += FELD_H + LUECKE
        ziel.parent.mkdir(parents=True, exist_ok=True)
        bogen.save(ziel, "JPEG", quality=82, optimize=True)
        return {"ok": True, "pfad": str(ziel), "zeilen": len(z), "breite": breite, "hoehe": hoehe}
    except Exception as exc:                                   # Bogen ist Beiwerk: nie das Reel gefaehrden
        return {"ok": False, "fehler": str(exc)[:200]}
