"""Folge-Hinweis ueber jedes Nachtlauf-Reel (CUTTER_AUSBAU C7, CEO-Go 2026-12-04, Variante G4).

Am Anfang gleitet ab 0,3 s die Pille „Folge @hanserautisch fuer mehr“ oben ins Bild (3,6 s), in den letzten 2,8 s
kommt der Abspann „Mehr Stadion-Momente? Folge @hanserautisch“.

Beide Bausteine sind fertige, durchsichtige Videos (VP9 mit Alpha) in `einblendungen/fertig/`. Sie wurden einmalig mit
HyperFrames auf dem MACO470 aus `einblendungen/folge_pille/` und `einblendungen/folge_abspann/` gerendert (Anleitung in
`einblendungen/README.md`). Im Betrieb laeuft deshalb kein HyperFrames und kein Browser, nur ffmpeg.
Alpha liest nur der Decoder `libvpx-vp9`, deshalb wird er fuer die Bausteine ausdruecklich gesetzt.

Schalter: `CUTTER_FOLGE_HINWEIS=0` schaltet ab. Scheitert das Ueberlagern, bleibt das Reel ohne Hinweis (kein Abbruch).
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

ORDNER = Path(__file__).resolve().parent / "einblendungen" / "fertig"
PILLE = ORDNER / "folge_pille.webm"
ABSPANN = ORDNER / "folge_abspann.webm"
ABSPANN_S = 2.8
PILLE_ZEIT = (0.3, 3.6)          # sichtbar ab 0,3 s fuer 3,6 s (W2: fuer die Ereignistabelle)


def an(env: dict | None) -> bool:
    wert = str((env or {}).get("CUTTER_FOLGE_HINWEIS", "1")).strip().lower()
    return wert not in ("0", "false", "nein", "off", "aus")


def _dauer(pfad: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(pfad)],
                       capture_output=True, text=True, timeout=60)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def filter_graph(dauer: float) -> str:
    """Pille ab 0 s, Abspann so verschoben, dass er mit dem Reel endet."""
    start = max(0.0, dauer - ABSPANN_S)
    return (f"[2:v]setpts=PTS-STARTPTS+{start:.3f}/TB[ab];"
            "[0:v][1:v]overlay=format=auto:eof_action=pass[p];"
            "[p][ab]overlay=format=auto:eof_action=pass,format=yuv420p[v]")


def einblenden(reel: Path, ziel: Path, *, timeout: int = 1200) -> dict:
    """Legt Pille und Abspann ueber `reel` und schreibt `ziel`. Ergebnis {"ok", "fehler"?, "abspann_ab"?}."""
    reel, ziel = Path(reel), Path(ziel)
    if not (PILLE.exists() and ABSPANN.exists()):
        return {"ok": False, "fehler": "Bausteine fehlen in cutter/einblendungen/fertig/"}
    dauer = _dauer(reel)
    if dauer <= ABSPANN_S:
        return {"ok": False, "fehler": f"Reel zu kurz fuer den Abspann ({dauer:.1f} s)"}
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(reel),
           "-c:v", "libvpx-vp9", "-i", str(PILLE), "-c:v", "libvpx-vp9", "-i", str(ABSPANN),
           "-filter_complex", filter_graph(dauer), "-map", "[v]", "-map", "0:a?",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "copy", "-t", f"{dauer:.3f}", "-movflags", "+faststart", str(ziel)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"ok": False, "fehler": f"ffmpeg: {e}"}
    if r.returncode != 0 or not ziel.exists() or ziel.stat().st_size == 0:
        return {"ok": False, "fehler": (r.stderr or "ffmpeg ohne Ausgabe").strip()[-300:]}
    return {"ok": True, "abspann_ab": round(dauer - ABSPANN_S, 2)}


def ueber_reel(reel: Path, env: dict | None) -> dict:
    """Nachtlauf: Hinweis drueberlegen und das Reel ersetzen. Bei Fehler bleibt das Original."""
    if not an(env):
        return {"ok": False, "aus": True}
    reel = Path(reel)
    tmp = reel.with_name(reel.stem + "_folge" + reel.suffix)
    res = einblenden(reel, tmp)
    if res.get("ok"):
        os.replace(tmp, reel)
    else:
        tmp.unlink(missing_ok=True)
    return res
