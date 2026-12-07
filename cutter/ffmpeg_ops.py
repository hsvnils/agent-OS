"""FFmpeg-Bausteine fuer den Cutter Agent (laeuft lokal auf dem Mac, kostenlos).

Reine Subprozess-Aufrufe an ffmpeg/ffprobe -- keine Python-Medien-Bibliothek, keine Cloud.
Erzeugt aus beliebigen Clips ein einheitliches **9:16-Instagram-Format** (1080x1920) mit
unscharfem Hintergrund (klassischer Reel-Look), normalisiertem Ton und sauberen Schnitten.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

BREITE, HOEHE, FPS = 1080, 1920, 30
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm", ".hevc", ".mts"}

# Crop-to-Fill: Bild wird vergroessert, bis es das 9:16-Format ganz fuellt, dann mittig beschnitten.
# KEIN Strecken (Seitenverhaeltnis bleibt), KEINE Blur-Balken. Plus dezenter Farb-Grade (Kontrast/Saettigung).
_GRADE = "eq=contrast=1.06:saturation=1.12:brightness=0.01"
_FUELLEN = (f"scale={BREITE}:{HOEHE}:force_original_aspect_ratio=increase,"
            f"crop={BREITE}:{HOEHE},setsar=1,fps={FPS}")
# Sanfter, langsamer Zoom (Ken-Burns) -- gibt B-Roll Leben. Quelle vorher leicht groesser skalieren.
_ZOOM = (f"scale={int(BREITE*1.25)}:{int(HOEHE*1.25)}:force_original_aspect_ratio=increase,"
         f"crop={int(BREITE*1.25)}:{int(HOEHE*1.25)},"
         f"zoompan=z='min(zoom+0.0008,1.18)':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
         f"s={BREITE}x{HOEHE}:fps={FPS},setsar=1")

# CUTTER_AUSBAU C2 (CUTTER_STIL=v2): Werte aus dem Skill `davinci-resolve-schnitt`, Startwerte.
ZIEL_LUFS_V2 = -14.0        # Sprache und normaler Ton
ZIEL_LUFS_BROLL = -24.0     # reine B-Roll: Stadion-Atmo hoerbar, aber Platz fuer die Musik aus der App
ZIEL_TP_V2 = -1.5           # 0,5 dB Reserve, damit nach dem AAC-Encoding -1 dBTP gehalten wird
ZIEL_HZ_V2 = 48000
ZOOM_ZIEL_V2 = 1.12
TON_BLENDE_V2 = 0.05        # kurze Tonblende je Clip gegen Knackser am harten Schnitt
# CUTTER_AUSBAU C4 (CEO-Go 2026-12-03): Pegel je Clip angleichen + Ton-Ketten. Startwerte aus dem Skill.
ZIEL_SEGMENT_ATMO = -24.0       # Stadion-Ton je Clip vor dem Mastern (Dynamik im Clip bleibt)
ZIEL_SEGMENT_SPRACHE = -16.0    # Sprache 8 dB ueber der Atmo
MAX_PEGEL_KORREKTUR = 12.0      # nie mehr als +-12 dB je Clip (Rauschen leiser Clips nicht hochziehen)
LIMIT_SEGMENT = 0.891           # -1 dBFS: Limiter gegen Uebersteuern bei lauten Gesaengen

letzter_fehler = ""         # Grund des letzten gescheiterten ffmpeg-Aufrufs (BF-92: wurde frueher verworfen)


def s_kurve(p: float) -> float:
    """Weicher Verlauf 0 -> 1 (Ease an beiden Enden), statt linear."""
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


def zoom_ausdruck(frames: int, ziel: float = ZOOM_ZIEL_V2) -> str:
    """ffmpeg-Ausdruck fuer den Push-in: 1.0 im ersten Bild, `ziel` im letzten, dazwischen S-Kurve."""
    n = max(1, frames - 1)
    p = f"min(on/{n},1)"
    return f"1+{ziel - 1:.4f}*{p}*{p}*(3-2*{p})"


def _vertikal_filter_v2(zoom: bool, dauer: float, motiv_x: str | None = None, *, z: str | None = None,
                        zx: str | None = None, zy: str | None = None) -> str:
    """9:16 fuellen, bei B-Roll Push-in. `fps` VOR zoompan, sonst laufen 60-fps-Clips in halber Geschwindigkeit.
    `motiv_x` (C3a): crop-x-Ausdruck aus `cutter/motiv.py` -- Ausschnitt folgt dem Motiv statt der Bildmitte.
    `z`/`zx`/`zy` (C3 Schnittplan): eigene zoompan-Ausdruecke fuer Bewegung und Shake."""
    x = f":x='{motiv_x}'" if motiv_x else ""
    if not zoom:
        return (f"scale={BREITE}:{HOEHE}:force_original_aspect_ratio=increase,crop={BREITE}:{HOEHE}{x},"
                f"setsar=1,fps={FPS},{_GRADE}")
    frames = max(2, round(dauer * FPS))
    return (f"fps={FPS},scale={BREITE * 2}:{HOEHE * 2}:force_original_aspect_ratio=increase,"
            f"crop={BREITE * 2}:{HOEHE * 2}{x},"
            f"zoompan=z='{z or zoom_ausdruck(frames)}':d=1:x='{zx or 'iw/2-(iw/zoom/2)'}':y='{zy or 'ih/2-(ih/zoom/2)'}':"
            f"s={BREITE}x{HOEHE}:fps={FPS},setsar=1,{_GRADE}")


def _vertikal_filter(zoom: bool) -> str:
    return (f"{_ZOOM},{_GRADE}" if zoom else f"{_FUELLEN},{_GRADE}")


@dataclass
class ClipInfo:
    pfad: Path
    dauer: float
    hat_audio: bool
    breite: int
    hoehe: int
    fps: float = 30.0          # C3: Speed Ramp nur bei Quellen ab 50 Bildern/s


def ffmpeg_vorhanden() -> bool:
    for werkzeug in ("ffmpeg", "ffprobe"):
        try:
            subprocess.run([werkzeug, "-version"], capture_output=True, check=True)
        except (OSError, subprocess.CalledProcessError):
            return False
    return True


def hat_filter(name: str) -> bool:
    """Prueft, ob ein ffmpeg-Filter im Build vorhanden ist (z. B. 'subtitles' braucht libass)."""
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True)
        return any(f" {name} " in line for line in (r.stdout or "").splitlines())
    except (OSError, subprocess.SubprocessError):
        return False


def probe(pfad: Path) -> ClipInfo | None:
    """Liest Dauer/Aufloesung/Audio per ffprobe. None bei unlesbarer Datei."""
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-print_format", "json",
             "-show_format", "-show_streams", str(pfad)],
            capture_output=True, text=True, timeout=60)
        d = json.loads(r.stdout or "{}")
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    streams = d.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    if v is None:
        return None
    hat_audio = any(s.get("codec_type") == "audio" for s in streams)
    try:
        dauer = float(d.get("format", {}).get("duration") or v.get("duration") or 0)
    except (TypeError, ValueError):
        dauer = 0.0
    try:
        zaehler, nenner = (v.get("r_frame_rate") or "30/1").split("/")
        fps = float(zaehler) / float(nenner or 1)
    except (ValueError, ZeroDivisionError):
        fps = 30.0
    return ClipInfo(pfad=Path(pfad), dauer=dauer, hat_audio=hat_audio,
                    breite=int(v.get("width") or 0), hoehe=int(v.get("height") or 0), fps=fps if fps > 0 else 30.0)


def clips_im_ordner(ordner: Path) -> list[Path]:
    """Alle Video-Dateien eines Ordners, alphabetisch (Reihenfolge = Dateiname)."""
    return sorted(p for p in Path(ordner).iterdir()
                  if p.is_file() and p.suffix.lower() in VIDEO_EXT and not p.name.startswith("."))


def _schwarzrand_crop(quelle: Path, start: float, dauer: float) -> str | None:
    """Erkennt eingebrannte schwarze Raender (cropdetect) -> 'crop=W:H:X:Y' oder None.

    Nur wenn wirklich ein Rand entfernt wird (>=4 % einer Dimension), damit nichts faelschlich
    beschnitten wird. So fuellt der Inhalt nach dem Scale-to-Fill garantiert ohne schwarze Balken.
    """
    info = probe(quelle)
    if not info or not info.breite or not info.hoehe:
        return None
    mid = max(0.0, start + dauer / 2)
    try:
        r = subprocess.run(["ffmpeg", "-ss", f"{mid:.2f}", "-t", "2", "-i", str(quelle),
                            "-vf", "cropdetect=limit=24:round=2:reset=0", "-f", "null", "-"],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    crops = [line.split("crop=")[1].strip().split()[0]
             for line in (r.stderr or "").splitlines() if "crop=" in line]
    if not crops:
        return None
    try:
        w, h, x, y = (int(v) for v in crops[-1].split(":"))
    except ValueError:
        return None
    if w <= 0 or h <= 0:
        return None
    if h <= info.hoehe * 0.96 or w <= info.breite * 0.96:     # echter Rand vorhanden
        return f"crop={w}:{h}:{x}:{y}"
    return None


def _motiv_ausdruck(quelle: Path, start: float, dauer: float, vorfilter: str) -> str | None:
    """C3a: crop-x-Ausdruck fuer das Motiv, nur wenn der Ausschnitt echten Spielraum hat. Nie ein Fehler."""
    try:
        from . import motiv
        m = re.match(r"crop=(\d+):(\d+):", vorfilter or "")
        if m:
            b, h = int(m.group(1)), int(m.group(2))
        else:
            info = probe(quelle)
            b, h = (info.breite, info.hoehe) if info else (0, 0)
        if not motiv.lohnt(b, h, BREITE, HOEHE):
            return None
        return motiv.fuer_segment(quelle, start, dauer, vorfilter)
    except Exception:
        return None


def segment_lautheit(quelle: Path, start: float, dauer: float, timeout: int = 120) -> float | None:
    """C4: integrierte Lautheit (LUFS) des Ausschnitts. None bei Stille (< -70), zu kurz oder Fehler."""
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-ss", f"{max(0.0, start):.3f}", "-t",
                            f"{max(0.1, dauer):.3f}", "-i", str(quelle), "-vn", "-af",
                            "loudnorm=I=-24:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                           capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    text = r.stderr or ""
    i, j = text.rfind("{"), text.rfind("}")
    if r.returncode != 0 or i < 0 or j <= i:
        return None
    try:
        wert = float(json.loads(text[i:j + 1])["input_i"])
    except (ValueError, KeyError, TypeError):
        return None
    return wert if math.isfinite(wert) and wert > -70 else None


def pegel_korrektur(gemessen: float | None, art: str) -> float:
    """dB, um den Clip auf das Ziel seiner Art zu bringen; begrenzt. Ohne Messung keine Korrektur."""
    if gemessen is None:
        return 0.0
    ziel = ZIEL_SEGMENT_SPRACHE if art == "sprache" else ZIEL_SEGMENT_ATMO
    return round(max(-MAX_PEGEL_KORREKTUR, min(MAX_PEGEL_KORREKTUR, ziel - gemessen)), 2)


def ton_kette(art: str, korrektur_db: float = 0.0) -> str:
    """C4: Sprache = Hochpass 80 Hz, Rauschminderung, De-Esser, Kompressor 3:1; Atmo = Hochpass 40 Hz (Wind,
    Trittschall). Beide: Pegel angleichen, Limiter -1 dBFS (ohne Auto-Pegel)."""
    pegel = f"volume={korrektur_db:.2f}dB"
    grenze = f"alimiter=limit={LIMIT_SEGMENT}:level=false"
    if art == "sprache":
        return (f"highpass=f=80,afftdn=nf=-25,deesser,{pegel},"
                f"acompressor=threshold=-20dB:ratio=3:attack=10:release=150,{grenze}")
    return f"highpass=f=40,{pegel},{grenze}"


def segment_normalisieren(quelle: Path, ziel: Path, *, start: float, dauer: float,
                          hat_audio: bool, zoom: bool = False, randschnitt: bool = True,
                          stil: str = "v1", ton_blende: bool = False, motiv: bool = False,
                          ton: str | None = None, pegel_db: float = 0.0, plan: dict | None = None) -> bool:
    """Schneidet [start, start+dauer], entfernt schwarze Raender, fuellt 9:16 (Crop-to-Fill), graded.

    `zoom=True` legt einen sanften Ken-Burns-Zoom drueber (fuer B-Roll). `randschnitt` entfernt
    eingebrannte schwarze Balken vor dem Fuellen. Clips ohne Ton bekommen eine stille Tonspur.
    `stil="v2"`: Push-in mit S-Kurve und 48 kHz; `ton_blende` blendet den Ton an den Clip-Enden kurz (harter Schnitt).
    """
    v2 = stil == "v2"
    hz = ZIEL_HZ_V2 if v2 else 44100
    plan = plan if v2 else None                         # C3: Schnittplan nur in Stil v2
    effekt = (plan or {}).get("effekt")
    stuecke = None
    if effekt == "ramp":
        from . import schnittplan as sp
        stuecke = sp.ramp_stuecke(float(plan["moment"]), dauer)
    freeze = 0.0
    if effekt == "freeze":
        from . import schnittplan as sp
        freeze = sp.FREEZE_S
    aus_dauer = (sp.ramp_dauer(stuecke) if stuecke else dauer + freeze)
    # Freeze und Ramp: der Ton laeuft in Echtzeit aus der Quelle weiter (nie gedehnt, CEO 2026-12-04)
    ein_dauer = max(dauer, aus_dauer)
    vorfilter = ""
    if randschnitt:
        crop = _schwarzrand_crop(quelle, start, dauer)
        if crop:
            vorfilter = crop + ","
    cmd = ["ffmpeg", "-y", "-ss", f"{max(0.0, start):.3f}", "-t", f"{max(0.1, ein_dauer):.3f}",
           "-i", str(quelle)]
    if not hat_audio:
        cmd += ["-f", "lavfi", "-t", f"{max(0.1, aus_dauer):.3f}", "-i",
                f"anullsrc=channel_layout=stereo:sample_rate={hz}"]
    motiv_x = _motiv_ausdruck(quelle, start, dauer, vorfilter) if (v2 and motiv) else None
    if plan:
        from . import schnittplan as sp
        bild = _vertikal_filter_v2(True, aus_dauer, motiv_x, z=sp.zoom_ausdruck(plan, aus_dauer),
                                   zx=sp.versatz_ausdruck(plan, "x"), zy=sp.versatz_ausdruck(plan, "y"))
    else:
        bild = _vertikal_filter_v2(zoom, dauer, motiv_x) if v2 else _vertikal_filter(zoom)
    vor = ""
    if stuecke:
        vor = f"trim=duration={dauer:.3f},setpts=PTS-STARTPTS,setpts='{sp.ramp_setpts(stuecke)}',"
    elif freeze:
        vor = f"trim=duration={dauer:.3f},setpts=PTS-STARTPTS,"
    nach = f",tpad=stop_mode=clone:stop_duration={freeze:.3f}" if freeze else ""
    vf = vorfilter + vor + bild + nach
    af = [ton_kette(ton, pegel_db)] if (ton and hat_audio) else []          # C4: Ton-Kette je Clip
    if (freeze or stuecke) and hat_audio:                # Quelle endet evtl. vorher: Rest mit Stille fuellen
        af.append("apad")
    if ton_blende:
        ende = max(0.0, aus_dauer - TON_BLENDE_V2)
        af.append(f"afade=t=in:d={TON_BLENDE_V2},afade=t=out:st={ende:.3f}:d={TON_BLENDE_V2}")
    cmd += ["-vf", vf, "-r", str(FPS), "-map", "0:v:0", "-map", ("1:a:0" if not hat_audio else "0:a:0?")]
    if af:
        cmd += ["-af", ",".join(af)]
    if freeze or stuecke:
        cmd += ["-t", f"{aus_dauer:.3f}"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", str(hz), "-ac", "2",
            "-shortest", "-movflags", "+faststart", str(ziel)]
    return _run(cmd)


def dauer_von(pfad: Path) -> float:
    info = probe(pfad)
    return info.dauer if info else 0.0


def auf_groesse_begrenzen(pfad: Path, *, max_mb: float = 48.0) -> bool:
    """Re-encodet das Reel auf eine Ziel-Bitrate, falls > max_mb (Telegram-Bot-Limit ist 50 MB).

    Gibt True zurueck, wenn die Datei danach unter dem Limit liegt.
    """
    try:
        mb = Path(pfad).stat().st_size / 1024 / 1024
    except OSError:
        return False
    if mb <= max_mb:
        return True
    d = dauer_von(pfad) or 1.0
    ziel_bits = max_mb * 8 * 1024 * 1024 * 0.93           # etwas Reserve
    vbit = max(800_000, int(ziel_bits / d) - 128_000)     # minus Audio ~128k
    tmp = Path(pfad).with_suffix(".tmp.mp4")
    ok = _run(["ffmpeg", "-y", "-i", str(pfad),
               "-c:v", "libx264", "-preset", "medium", "-b:v", str(vbit),
               "-maxrate", str(int(vbit * 1.5)), "-bufsize", str(int(vbit * 2)), "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(tmp)])
    if ok and tmp.exists():
        tmp.replace(pfad)
        return Path(pfad).stat().st_size / 1024 / 1024 <= max_mb
    tmp.unlink(missing_ok=True)
    return False


def zusammenfuegen_xfade(segmente: list[Path], ziel: Path, *, uebergang: float = 0.35,
                         leiser_ton: bool = False) -> bool:
    """Fuegt Segmente mit weichen Uebergaengen (xfade) + Audio-Crossfade (acrossfade) zusammen.

    Tasteful rotierende Uebergaenge (Crossfade/Smooth-Slides). Lautheit am Ende normalisiert.
    """
    n = len(segmente)
    if n == 0:
        return False
    if n == 1:
        af = "loudnorm=I=-16:TP=-1.5:LRA=11"
        if leiser_ton:
            af = "volume=0.15," + af
        return _run(["ffmpeg", "-y", "-i", str(segmente[0]), "-af", af,
                     "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                     "-c:a", "aac", "-ar", "44100", "-ac", "2", "-movflags", "+faststart", str(ziel)])

    filters, vlabel, alabel = _xfade_graph(segmente, uebergang)
    af = f"{alabel}aresample=44100" + (",volume=0.15" if leiser_ton else "") + \
        ",loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
    filters.append(af)

    cmd = ["ffmpeg", "-y"]
    for s in segmente:
        cmd += ["-i", str(s)]
    cmd += ["-filter_complex", ";".join(filters), "-map", vlabel, "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "44100", "-ac", "2", "-movflags", "+faststart", str(ziel)]
    return _run(cmd)


def _xfade_graph(segmente: list[Path], uebergang: float) -> tuple[list[str], str, str]:
    """Filter fuer weiches Ueberblenden aller Schnitte -> (Filter, Video-Label, Ton-Label)."""
    return _uebergang_graph(segmente, [True] * (len(segmente) - 1), uebergang)


def _uebergang_graph(segmente: list[Path], weich_an: list[bool], uebergang: float,
                     arten: list[str] | None = None) -> tuple[list[str], str, str]:
    """Filter mit Uebergang je Schnitt (CEO 2026-12-03, Kombi B+C): `weich_an[i]` gilt fuer den Schnitt zwischen
    Segment i und i+1 -- True = Ueberblenden, False = harter Schnitt. Hart verbundene Segmente werden erst per
    `concat` zu Bloecken, die Bloecke dann per xfade/acrossfade verbunden. -> (Filter, Video-Label, Ton-Label)."""
    T, n = uebergang, len(segmente)
    dauern = [max(0.5, dauer_von(s)) for s in segmente]
    bloecke: list[list[int]] = [[0]]
    for i in range(1, n):
        if weich_an[i - 1]:
            bloecke.append([i])
        else:
            bloecke[-1].append(i)
    filters: list[str] = []
    labels: list[tuple[str, str, float]] = []
    gemischt = len(bloecke) < n                         # concat aendert die Zeitbasis -> fuer xfade angleichen
    for b, glieder in enumerate(bloecke):
        if len(glieder) == 1:
            i = glieder[0]
            if gemischt:
                filters.append(f"[{i}:v]settb=AVTB[sv{i}]")
            labels.append((f"[sv{i}]" if gemischt else f"[{i}:v]", f"[{i}:a]", dauern[i]))
            continue
        ein = "".join(f"[{i}:v][{i}:a]" for i in glieder)
        filters.append(f"{ein}concat=n={len(glieder)}:v=1:a=1[bc{b}][ba{b}];[bc{b}]settb=AVTB[bv{b}]")
        labels.append((f"[bv{b}]", f"[ba{b}]", sum(dauern[i] for i in glieder)))
    weiche = [i for i in range(n - 1) if weich_an[i]]     # Schnitt-Index je weichem Uebergang (C3: Art je Schnitt)
    vlabel, alabel, cum = labels[0]
    for k in range(1, len(labels)):                     # Video: xfade-Kette mit kumulativem Offset
        out = f"[v{k}]"
        offset = max(0.1, cum - T)
        art = (arten[weiche[k - 1]] if arten else None) or "fade"
        filters.append(f"{vlabel}{labels[k][0]}xfade=transition={art}:duration={T}:offset={offset:.3f}{out}")
        vlabel, cum = out, cum + labels[k][2] - T
    for k in range(1, len(labels)):                     # Audio: acrossfade-Kette
        out = f"[a{k}]"
        filters.append(f"{alabel}{labels[k][1]}acrossfade=d={T}{out}")
        alabel = out
    return filters, vlabel, alabel


def messe_lautheit(pfad: Path, *, ziel_lufs: float, ziel_tp: float = ZIEL_TP_V2, lra: float = 11) -> dict | None:
    """Erster loudnorm-Durchgang: liefert die Messwerte als dict, None bei Fehler."""
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(pfad), "-vn", "-af",
                            f"loudnorm=I={ziel_lufs}:TP={ziel_tp}:LRA={lra}:print_format=json", "-f", "null", "-"],
                           capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.SubprocessError):
        return None
    text = r.stderr or ""
    i, j = text.rfind("{"), text.rfind("}")
    if r.returncode != 0 or i < 0 or j <= i:
        return None
    try:
        return json.loads(text[i:j + 1])
    except ValueError:
        return None


def loudnorm_filter(m: dict | None, *, ziel_lufs: float, ziel_tp: float = ZIEL_TP_V2, lra: float = 11) -> str:
    """Filter fuer den zweiten Durchgang. Stille oder fehlende Messung: nur auf 48 kHz wandeln, nie hochziehen."""
    try:
        werte = [float(m[k]) for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")]
    except (KeyError, TypeError, ValueError):
        return f"aresample={ZIEL_HZ_V2}"
    if not all(math.isfinite(w) for w in werte) or werte[0] < -70:
        return f"aresample={ZIEL_HZ_V2}"
    i, tp, l, thresh, offset = werte
    return (f"loudnorm=I={ziel_lufs}:TP={ziel_tp}:LRA={lra}:measured_I={i}:measured_TP={tp}:measured_LRA={l}:"
            f"measured_thresh={thresh}:offset={offset}:linear=true,aresample={ZIEL_HZ_V2}")


def ton_mastern(roh: Path, ziel: Path, *, ziel_lufs: float) -> bool:
    """Zweistufige Lautheit: messen, dann gezielt anheben. Das Bild wird nur kopiert."""
    af = loudnorm_filter(messe_lautheit(roh, ziel_lufs=ziel_lufs), ziel_lufs=ziel_lufs)
    return _run(["ffmpeg", "-y", "-i", str(roh), "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy", "-af", af,
                 "-c:a", "aac", "-b:a", "192k", "-ar", str(ZIEL_HZ_V2), "-ac", "2", "-movflags", "+faststart", str(ziel)])


UEBERGANG_FPS = 30


def _stueckweise(segmente: list[Path], weich_an: list[bool], uebergang: float, arten: list[str] | None,
                 roh: Path, bild: list[str]) -> bool:
    """BF-92 (CEO-Go 2026-12-07): Ueberblenden ohne alle Clips gleichzeitig zu oeffnen. Der fruehere Filtergraph hielt
    alle Segmente offen und lief auf der NAS (wenig freier Speicher) mal 15, mal ueber 20 Minuten -> Zeitgrenze, harter
    Notweg (5 von 8 Naechten). Jetzt: je Segment der Mittelteil, je weichem Schnitt ein kurzes Uebergangsstueck aus
    nur zwei Eingaengen (letzte/erste N Bilder, xfade + acrossfade), alles mit denselben Einstellungen kodiert und
    per concat ohne Neukodieren aneinandergehaengt. Ueberblend-Laenge auf ganze Bilder gerundet."""
    fps = UEBERGANG_FPS
    tf = max(1, round(uebergang * fps))
    t = tf / fps
    bilder = [round(dauer_von(x) * fps) for x in segmente]
    vor = [False] + list(weich_an)
    nach = list(weich_an) + [False]
    if any(n - (tf if v else 0) - (tf if w else 0) < 1 for n, v, w in zip(bilder, vor, nach)):
        return False                                       # Segment zu kurz fuer zwei Ueberblendungen
    enc = bild[:-1]                                        # gleiche Kodierung wie der harte Weg, ohne Zieldatei
    arbeit = roh.with_suffix(".stuecke")
    arbeit.mkdir(exist_ok=True)
    stuecke: list[Path] = []
    try:
        for i, seg in enumerate(segmente):
            a, b = (tf if vor[i] else 0), bilder[i] - (tf if nach[i] else 0)
            kern = arbeit / f"k{i:03d}.mkv"
            graph = (f"[0:v]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[v];"
                     f"[0:a]atrim=start={a / fps:.6f}:end={b / fps:.6f},asetpts=PTS-STARTPTS[a]")
            if not _run(["ffmpeg", "-y", "-i", str(seg), "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
                         *enc, str(kern)]):
                return False
            stuecke.append(kern)
            if nach[i]:
                art = (arten[i] if arten and i < len(arten) else None) or "fade"   # Art je Schnitt (C3)
                ueb = arbeit / f"u{i:03d}.mkv"
                n = bilder[i]
                graph = (f"[0:v]trim=start_frame={n - tf}:end_frame={n},setpts=PTS-STARTPTS,settb=AVTB[x];"
                         f"[1:v]trim=end_frame={tf},setpts=PTS-STARTPTS,settb=AVTB[y];"
                         f"[x][y]xfade=transition={art}:duration={t:.6f}:offset=0[v];"
                         f"[0:a]atrim=start={(n - tf) / fps:.6f}:end={n / fps:.6f},asetpts=PTS-STARTPTS[p];"
                         f"[1:a]atrim=end={t:.6f},asetpts=PTS-STARTPTS[q];[p][q]acrossfade=d={t:.6f}[a]")
                if not _run(["ffmpeg", "-y", "-i", str(seg), "-i", str(segmente[i + 1]), "-filter_complex", graph,
                             "-map", "[v]", "-map", "[a]", *enc, str(ueb)]):
                    return False
                stuecke.append(ueb)
        liste = arbeit / "liste.txt"
        liste.write_text("".join(f"file '{x.as_posix()}'\n" for x in stuecke), encoding="utf-8")
        return _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(liste), "-c", "copy", str(roh)])
    finally:
        for x in arbeit.glob("*"):
            x.unlink(missing_ok=True)
        arbeit.rmdir()


def zusammenfuegen_v2(segmente: list[Path], ziel: Path, *, weich: bool, ziel_lufs: float,
                      untertitel_ass: Path | None = None, uebergang: float = 0.35,
                      weich_an: list[bool] | None = None, arten: list[str] | None = None) -> bool:
    """CUTTER_STIL=v2: Schnitt (hart oder weich), danach Ton in eigenem Schritt auf das Ziel bringen.
    `weich_an` (je Schnitt True/False) blendet nur an diesen Stellen ueber, sonst hart (Modus `spielwechsel`)."""
    if not segmente:
        return False
    weich = weich and len(segmente) > 1 and untertitel_ass is None
    if weich:
        weich_an = list(weich_an) if weich_an is not None else [True] * (len(segmente) - 1)
        if len(weich_an) != len(segmente) - 1:
            raise ValueError("weich_an braucht einen Eintrag je Schnitt")
        weich = any(weich_an)
    roh, liste = ziel.with_suffix(".roh.mkv"), ziel.with_suffix(".concat.txt")
    bild = ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "pcm_s16le", "-ar", str(ZIEL_HZ_V2), "-ac", "2", str(roh)]
    if weich:                                   # BF-92: stueckweise statt ein Graph ueber alle Segmente
        try:
            return _stueckweise(segmente, weich_an, uebergang, arten, roh, bild) and ton_mastern(roh, ziel, ziel_lufs=ziel_lufs)
        finally:
            roh.unlink(missing_ok=True)
    else:                                       # Concat liest nacheinander und braucht kaum Speicher
        liste.write_text("".join(f"file '{s.as_posix()}'\n" for s in segmente), encoding="utf-8")
        cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(liste)]
        if untertitel_ass is not None and hat_filter("subtitles"):
            cmd += ["-vf", f"subtitles={untertitel_ass.as_posix()}"]
        cmd += bild
    try:
        return _run(cmd) and ton_mastern(roh, ziel, ziel_lufs=ziel_lufs)
    finally:
        roh.unlink(missing_ok=True)
        liste.unlink(missing_ok=True)


def lautester_moment(pfad: Path, *, timeout: int = 180) -> tuple[float, float] | None:
    """Sucht die lauteste Stelle eines Clips -> (Sekunde, Pegel in LUFS). None bei Stille oder Fehler."""
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(pfad), "-vn", "-af",
                            "ebur128=framelog=info", "-f", "null", "-"],
                           capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return lies_lautesten(r.stderr or "")


def lies_lautesten(text: str) -> tuple[float, float] | None:
    """Zieht aus der ebur128-Ausgabe die Stelle mit dem hoechsten Momentan-Pegel (Fenster 0,4 s)."""
    werte = [(float(m), float(t)) for t, m in re.findall(r"\bt:\s*([\d.]+)\s+TARGET:.*?\bM:\s*(-?[\d.]+)", text)]
    if not werte:
        return None
    pegel, zeit = max(werte)
    return None if pegel < -60 else (round(max(0.0, zeit - 0.2), 2), pegel)


def zusammenfuegen(segmente: list[Path], ziel: Path, *, untertitel_ass: Path | None = None,
                   leiser_ton: bool = False) -> bool:
    """Fuegt normalisierte Segmente zusammen, normalisiert die Lautheit, brennt optional Untertitel ein."""
    liste = ziel.parent / "_concat.txt"
    liste.write_text("".join(f"file '{s.as_posix()}'\n" for s in segmente), encoding="utf-8")
    vf = []
    # Untertitel nur einbrennen, wenn das ffmpeg-Build den subtitles-Filter (libass) hat.
    if untertitel_ass is not None and hat_filter("subtitles"):
        vf.append(f"subtitles={untertitel_ass.as_posix()}")
    af = ["loudnorm=I=-16:TP=-1.5:LRA=11"]
    if leiser_ton:
        af.append("volume=0.15")  # B-Roll: Ton leise lassen (Musik kommt in Instagram dazu)
    cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(liste)]
    if vf:
        cmd += ["-vf", ",".join(vf)]
    cmd += ["-af", ",".join(af),
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "44100", "-ac", "2", "-movflags", "+faststart", str(ziel)]
    ok = _run(cmd)
    liste.unlink(missing_ok=True)
    return ok


def stille_spannen(pfad: Path, *, mindest_stille: float = 0.6, schwelle_db: int = -32) -> list[tuple]:
    """Erkennt Sprech-/Stille-Grenzen via ffmpeg silencedetect -> Liste (start, ende) der Stille."""
    try:
        r = subprocess.run(
            ["ffmpeg", "-i", str(pfad), "-af",
             f"silencedetect=noise={schwelle_db}dB:d={mindest_stille}", "-f", "null", "-"],
            capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.SubprocessError):
        return []
    spannen, start = [], None
    for line in (r.stderr or "").splitlines():
        if "silence_start:" in line:
            try:
                start = float(line.split("silence_start:")[1].strip().split()[0])
            except (ValueError, IndexError):
                start = None
        elif "silence_end:" in line and start is not None:
            try:
                ende = float(line.split("silence_end:")[1].split("|")[0].strip())
                spannen.append((start, ende))
            except (ValueError, IndexError):
                pass
            start = None
    return spannen


def szenen_zeiten(pfad: Path, *, schwelle: float = 0.3, timeout: int = 300) -> list[float]:
    """Szenenwechsel-Zeitpunkte (Sekunden) via ffmpeg scene-Detection. Best-effort -> [] bei Fehler.

    Dependency-frei (nutzt das vorhandene ffmpeg, kein OpenCV): der `select='gt(scene,..)'`-Filter markiert
    Frames mit hohem Bildunterschied, `showinfo` schreibt deren `pts_time` nach stderr.
    """
    try:
        r = subprocess.run(
            ["ffmpeg", "-hide_banner", "-nostats", "-i", str(pfad),
             "-filter:v", f"select='gt(scene,{schwelle})',showinfo", "-an", "-f", "null", "-"],
            capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return []
    return _parse_szenen_pts(r.stderr or "")


def _parse_szenen_pts(text: str) -> list[float]:
    """Zieht die pts_time-Werte aus der showinfo-Ausgabe -> sortierte Sekunden-Liste."""
    zeiten: list[float] = []
    for teil in text.split("pts_time:")[1:]:
        stueck = teil.strip()
        if not stueck:
            continue
        try:
            zeiten.append(float(stueck.split()[0]))
        except (ValueError, IndexError):
            continue
    return sorted(zeiten)


def _run(cmd: list[str]) -> bool:
    global letzter_fehler
    letzter_fehler = ""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=1200)
    except (OSError, subprocess.SubprocessError) as exc:
        letzter_fehler = f"{type(exc).__name__}: {exc}"[:300]
        return False
    if r.returncode != 0:                       # Rueckgabe -9 = vom System beendet (z. B. Speicher voll)
        letzter_fehler = f"Rueckgabe {r.returncode}: {(r.stderr or '')[-500:]}"
    return r.returncode == 0
