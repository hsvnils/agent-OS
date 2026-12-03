"""Zuschnitt aufs Motiv (CUTTER_AUSBAU C3a, CEO-Go 2026-12-03).

Querformat-Clips werden fuer 9:16 stark beschnitten. Bisher immer aus der Bildmitte -- liegt das Geschehen am Rand,
fehlt es im Reel. Jetzt: Bewegungsschwerpunkt je Clip bestimmen und den Ausschnitt **ruhig** dorthin fuehren.

Nur ffmpeg + Standardbibliothek, lokal, ohne KI:
1. `spur()`: ffmpeg liefert den Ausschnitt in 96x54 Graustufen mit 4 Bildern/s; je Bild wird der Unterschied zum
   vorigen Bild spaltenweise summiert -> waagerechter Schwerpunkt der Bewegung (0 = links, 1 = rechts) + Staerke.
2. `fuehrung()`: wenig Bewegung zieht zur Mitte, Glaettung ueber ~1,5 s, Schwenk hoechstens `MAX_TEMPO` Bildbreiten
   je Sekunde, kleine Wege (< `RUHE`) -> fester Ausschnitt. Keine Spruenge.
3. `ausdruck()`: stueckweise lineare Kurve als ffmpeg-Ausdruck fuer `crop=x=...` (Zeit `t`, Breite `iw`/`ow`).
Scheitert etwas, liefert `fuer_segment()` None -> der Cutter schneidet wie bisher aus der Mitte.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

ANALYSE_FPS = 4
ANALYSE_B, ANALYSE_H = 96, 54
GLAETTUNG_S = 1.5           # gleitender Mittelwert
MAX_TEMPO = 0.12            # hoechstens 12 % der Quellbreite je Sekunde (ruhiger Schwenk)
RUHE = 0.04                 # Weg kleiner als 4 % der Breite -> fester Ausschnitt
STAERKE_VOLL = 6.0          # mittlere Pixelaenderung (0-255), ab der der Schwerpunkt voll zaehlt
KNOTEN_S = 0.5              # Abstand der Stuetzpunkte im Ausdruck
MIN_RESERVE = 0.08          # Ausschnitt muss mindestens 8 % schmaler sein als das Bild, sonst lohnt es nicht


def lohnt(breite: int, hoehe: int, ziel_b: int = 1080, ziel_h: int = 1920) -> bool:
    """Nur bei echtem Querschnitt-Spielraum (Querformat, quadratisch): Ausschnittbreite < 92 % der Bildbreite."""
    if breite <= 0 or hoehe <= 0:
        return False
    skal_breite = breite * ziel_h / hoehe
    return skal_breite > 0 and ziel_b / skal_breite < 1 - MIN_RESERVE


def schwerpunkte(bilder: list[bytes], b: int = ANALYSE_B) -> list[tuple[float, float]]:
    """Je Bildpaar (Schwerpunkt 0..1, mittlere Aenderung 0..255). Erstes Bild hat keinen Vorgaenger."""
    out = []
    for alt, neu in zip(bilder, bilder[1:]):
        spalten = [0] * b
        for i, (x, y) in enumerate(zip(alt, neu)):
            spalten[i % b] += abs(x - y)
        summe = sum(spalten)
        if summe <= 0:
            out.append((0.5, 0.0))
            continue
        out.append((sum((i + 0.5) / b * s for i, s in enumerate(spalten)) / summe, summe / len(neu)))
    return out


def fuehrung(werte: list[tuple[float, float]], fps: float = ANALYSE_FPS) -> list[float]:
    """Rohwerte -> ruhige Spur der Ausschnittmitte (0..1), eine Zahl je Analysebild."""
    if not werte:
        return []
    roh = [0.5 + (x - 0.5) * min(1.0, st / STAERKE_VOLL) for x, st in werte]       # schwache Bewegung -> Mitte
    k = max(1, round(GLAETTUNG_S * fps / 2))
    glatt = [sum(roh[max(0, i - k):i + k + 1]) / len(roh[max(0, i - k):i + k + 1]) for i in range(len(roh))]
    schritt = MAX_TEMPO / fps
    spur = [glatt[0]]
    for z in glatt[1:]:
        spur.append(spur[-1] + max(-schritt, min(schritt, z - spur[-1])))
    if max(spur) - min(spur) < RUHE:
        mitte = sum(spur) / len(spur)
        spur = [mitte] * len(spur)
    return [max(0.0, min(1.0, s)) for s in spur]


def knoten(spur: list[float], fps: float = ANALYSE_FPS, dauer: float | None = None) -> list[tuple[float, float]]:
    """Stuetzpunkte (Zeit, Mitte) alle KNOTEN_S Sekunden, Anfang und Ende inklusive."""
    if not spur:
        return []
    ende = dauer if dauer is not None else (len(spur) - 1) / fps
    out, t = [], 0.0
    while t < ende:
        i = min(len(spur) - 1, max(0, round(t * fps) - 1))     # spur[i] = Wechsel von Bild i zu i+1
        out.append((round(t, 3), spur[i]))
        t += KNOTEN_S
    out.append((round(ende, 3), spur[-1]))
    return out


def ausdruck(kn: list[tuple[float, float]]) -> str:
    """ffmpeg-Ausdruck fuer crop-x: Mitte(t)*iw - ow/2, an den Bildrand begrenzt. Ohne Knoten: Bildmitte."""
    if not kn:
        return "(iw-ow)/2"
    if len({round(m, 4) for _, m in kn}) == 1:
        mitte = f"{kn[0][1]:.4f}"
    else:
        mitte = f"{kn[-1][1]:.4f}"
        for (t0, m0), (t1, m1) in reversed(list(zip(kn, kn[1:]))):
            d = max(t1 - t0, 1e-3)
            mitte = f"if(lt(t,{t1:.3f}),{m0:.4f}+({m1 - m0:.4f})*(t-{t0:.3f})/{d:.3f},{mitte})"
    return f"max(0,min(iw-ow,({mitte})*iw-ow/2))"


def spur(quelle: Path, start: float, dauer: float, vorfilter: str = "", timeout: int = 120) -> list[tuple[float, float]] | None:
    """Analysebilder per ffmpeg holen und auswerten. None bei Fehler."""
    filt = f"{vorfilter}fps={ANALYSE_FPS},scale={ANALYSE_B}:{ANALYSE_H},format=gray"
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.0, start):.3f}",
                            "-t", f"{max(0.1, dauer):.3f}", "-i", str(quelle), "-vf", filt, "-an",
                            "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    groesse = ANALYSE_B * ANALYSE_H
    if r.returncode != 0 or len(r.stdout) < 2 * groesse:
        return None
    bilder = [r.stdout[i:i + groesse] for i in range(0, len(r.stdout) - groesse + 1, groesse)]
    return schwerpunkte(bilder)


def fuer_segment(quelle: Path, start: float, dauer: float, vorfilter: str = "") -> str | None:
    """Fertiger crop-x-Ausdruck fuer ein Segment oder None (dann Bildmitte wie bisher)."""
    werte = spur(quelle, start, dauer, vorfilter)
    if not werte:
        return None
    return ausdruck(knoten(fuehrung(werte), dauer=dauer))
