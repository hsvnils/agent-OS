"""Ereignistabelle je Reel (CUTTER_ARBEITSWEISE W2, CEO-Go 2026-12-07).

Idee aus der Werbevideo-Anleitung: jedes Ereignis liegt auf einem festen Bild („Timing fest, Bild austauschbar“).
Die Tabelle wird aus den wirklich geschnittenen Stuecken gerechnet (Dauer je Segment, Uebergaenge mit Ueberlappung),
nicht aus Wunschwerten. Arten:

- `clip`      Beginn eines Clips in der Zeitleiste (mit Quelle und Ausschnitt)
- `uebergang` Schnitt zwischen zwei Clips; weiche Arten ueberlappen (`dauer`), harte nicht
- `bewegung`  Push-in ab Clip-Beginn, Punch-in auf dem Moment
- `effekt`    Shake, Speed Ramp oder Freeze auf dem Moment (bei Ramp ist die Zeitlupe eingerechnet)
- `ton`       Toneffekt (W4: Whoosh/Impact, Einsatz-Sekunde)
- `einblendung` Folge-Hinweis und Abspann (vom Nachtlauf ergaenzt)
- `ende`      letztes Bild

Zeiten in Sekunden ab Reel-Beginn und als Bildnummer bei 30 Bildern/s.
"""
from __future__ import annotations

from . import schnittplan as sp

FPS = sp.FPS
UEBERLAPPUNG = round(0.35 * FPS) / FPS   # Ueberblendung auf ganze Bilder gerundet (BF-92: ffmpeg_ops._stueckweise)
REIHENFOLGE = {"uebergang": 0, "clip": 1, "bewegung": 2, "effekt": 3, "ton": 4, "einblendung": 5, "ende": 6}


def bild(sek: float) -> int:
    return int(round(float(sek) * FPS))


def moment_ausgabe(eintrag: dict, quell_dauer: float) -> float | None:
    """Sekunde des Moments im fertigen Segment. Bei der Speed Ramp verschiebt die Zeitlupe davor den Moment nach hinten."""
    m = eintrag.get("moment") if eintrag else None
    if m is None:
        return None
    m = float(m)
    if eintrag.get("effekt") != "ramp":
        return m
    t = 0.0
    for von, bis, tempo in sp.ramp_stuecke(m, quell_dauer):
        if von >= m:
            break
        t += (min(bis, m) - von) / tempo
    return t


def tabelle(stuecke: list[dict], uebergaenge: list[str], *, ueberlappung: float = UEBERLAPPUNG) -> dict:
    """stuecke: je Segment {datei, start (Ausschnitt in der Quelle), quell_dauer, dauer (fertiges Segment), plan};
    uebergaenge: Art je Schnitt (hart/weich/zoom/whip) -> {fps, dauer_sek, bilder, ereignisse}."""
    if len(uebergaenge) != max(0, len(stuecke) - 1):
        raise ValueError("Anzahl der Uebergaenge passt nicht zu den Segmenten")
    ev: list[dict] = []
    t = 0.0
    for i, s in enumerate(stuecke):
        if i:
            art = uebergaenge[i - 1]
            ov = ueberlappung if art != "hart" else 0.0
            t -= ov
            ev.append({"art": "uebergang", "typ": art, "sek": t, "dauer": ov, "nach_clip": i})
        dauer = float(s["dauer"])
        ev.append({"art": "clip", "nr": i + 1, "datei": s.get("datei"), "quelle_ab": round(float(s.get("start") or 0), 3),
                   "sek": t, "dauer": dauer})
        p = s.get("plan") or {}
        if p.get("bewegung") == "push_in":
            ev.append({"art": "bewegung", "typ": "push_in", "nr": i + 1, "sek": t, "ziel": p.get("ziel")})
        m = moment_ausgabe(p, float(s.get("quell_dauer") or dauer))
        if p.get("bewegung") == "punch_in" and m is not None:
            ev.append({"art": "bewegung", "typ": "punch_in", "nr": i + 1, "sek": t + m, "ziel": p.get("ziel")})
        if p.get("effekt") and m is not None:
            ev.append({"art": "effekt", "typ": p["effekt"], "nr": i + 1, "sek": t + m})
        t += dauer
    ev.append({"art": "ende", "sek": t})
    return _fertig(ev, t)


def mit_einblendungen(tab: dict, *, pille: tuple[float, float] | None = None, abspann_ab: float | None = None) -> dict:
    """Folge-Hinweis (Start, Dauer) und Abspann-Beginn aus dem Nachtlauf ergaenzen."""
    ev = [e for e in tab["ereignisse"] if e["art"] != "einblendung"]
    if pille:
        ev.append({"art": "einblendung", "typ": "folge_pille", "sek": pille[0], "dauer": pille[1]})
    if abspann_ab is not None:
        ev.append({"art": "einblendung", "typ": "abspann", "sek": float(abspann_ab), "dauer": tab["dauer_sek"] - float(abspann_ab)})
    return _fertig(ev, tab["dauer_sek"])


def mit_ton(tab: dict, effekte: list[dict]) -> dict:
    """W4: eingemischte Toneffekte als Ereignisse `ton` (Einsatz-Sekunde) ergaenzen."""
    ev = [e for e in tab["ereignisse"] if e["art"] != "ton"]
    ev += [{"art": "ton", "typ": fx["typ"], "sek": fx["sek"], "auf": fx.get("auf")} for fx in effekte]
    return _fertig(ev, tab["dauer_sek"])


def _fertig(ev: list[dict], gesamt: float) -> dict:
    for e in ev:
        e["sek"] = round(float(e["sek"]), 3)
        e["bild"] = bild(e["sek"])
        if "dauer" in e:
            e["dauer"] = round(float(e["dauer"]), 3)
    ev.sort(key=lambda e: (e["sek"], REIHENFOLGE.get(e["art"], 9)))
    return {"fps": FPS, "dauer_sek": round(gesamt, 3), "bilder": bild(gesamt), "ereignisse": ev}


def schnittpunkte(tab: dict) -> list[int]:
    """Bildnummern, an denen ein neuer Clip beginnt (ohne den ersten)."""
    return [e["bild"] for e in tab["ereignisse"] if e["art"] == "clip" and e["nr"] > 1]


def abweichungen(alt: dict, neu: dict, *, ausser_clip: int | None = None) -> list[str]:
    """Vergleich zweier Tabellen nach einem Clip-Tausch: alles ausser den Ereignissen im getauschten Clip muss
    auf dasselbe Bild fallen. Rueckgabe: Liste der Abweichungen (leer = Timing gehalten)."""
    def schluessel(tab):
        return [(e["art"], e.get("typ"), e.get("nr"), e["bild"]) for e in tab["ereignisse"]
                if not (ausser_clip and e.get("nr") == ausser_clip and e["art"] in ("bewegung", "effekt"))]
    a, b = schluessel(alt), schluessel(neu)
    if len(a) != len(b):
        return [f"Anzahl der Ereignisse: {len(a)} -> {len(b)}"]
    return [f"{x[0]} {x[1] or ''} Clip {x[2] or '-'}: Bild {x[3]} -> {y[3]}" for x, y in zip(a, b) if x != y]
