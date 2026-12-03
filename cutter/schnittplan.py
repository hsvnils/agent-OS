"""Schnittplan je Reel (CUTTER_AUSBAU C3, CEO-Go 2026-12-03 „Rest von C3 Schnittplan“).

Ein JSON-Plan legt je Clip genau eine Bewegung und hoechstens einen Effekt fest, je Schnitt die Uebergangsart. Regeln und
Startwerte aus dem Skill `davinci-resolve-schnitt` (Werte am Material pruefen, keine Gesetze):

- Bewegungen: `push_in` (langsam, S-Kurve), `punch_in` (110/120 % in 6 Bildern auf einen lauten Moment, Ease-out, haelt bis
  zum Schnitt), `statisch`.
- Effekte (genau einer je Reel, auf dem lautesten Moment): `shake` (Impact, 0,4 s abklingend), `ramp` (Speed Ramp
  100 -> 40 -> 100 %, nur bei Quellen ab 50 Bildern/s -- sonst ruckelt die Zeitlupe), `freeze` (Standbild am Clip-Ende,
  Baustein, im Standardplan nicht genutzt).
- Uebergaenge: `hart`, `weich` (Cross Dissolve), `zoom`, `whip` -- Standard: weich nur beim Spielwechsel (CEO 2026-12-03).
- Dosierregel: hoechstens eine Hauptbewegung je Einstellung; Zoom und Shake/Ramp nie zugleich.
- Zoom nur innerhalb der Pixelreserve der Quelle (4K quer in 9:16 ~12 %, 1080p quer praktisch keine; 5 % sind immer
  erlaubt). Ein Plan, der eine Regel verletzt, wird abgelehnt -> der Cutter schneidet wie bisher.
"""
from __future__ import annotations

BEWEGUNGEN = ("push_in", "punch_in", "statisch")
EFFEKTE = ("shake", "ramp", "freeze")
UEBERGAENGE = ("hart", "weich", "zoom", "whip")
XFADE = {"weich": "fade", "zoom": "zoomin", "whip": "smoothleft"}

FPS = 30
PUSH_ZIEL = 1.12
PUNCH_STUFEN = (1.10, 1.20)
PUNCH_BILDER = 6                 # 4-8 Frames laut Skill
SHAKE_BILDER = 12                # Abklingen 6-12 Frames, gesamt ~0,4 s
SHAKE_PX = 24                    # Ausschlag in Pixeln des (doppelt grossen) zoompan-Eingangs
SHAKE_ZOOM = 1.04                # kleiner fester Rand, damit der Shake nie ueber das Bild hinaus geht
RAMP_TEMPO = 0.4                 # 25-40 % laut Skill
RAMP_VOR, RAMP_NACH = 0.3, 0.5   # Sekunden vor/nach dem Moment in Zeitlupe
RAMP_KANTE, RAMP_KANTE_TEMPO = 0.15, 0.7
RAMP_MIN_FPS = 50.0
FREEZE_S = 0.6
MIN_RESERVE = 1.05               # 5 % Zoom sind immer vertretbar (Mikrobewegung)
MAX_ZOOM = 1.20
IMPACT_MIN_LU = 10.0             # Hoehepunkt muss deutlich lauter als der Rest des Clips sein


def reserve(breite: int, hoehe: int, ziel_b: int = 1080, ziel_h: int = 1920) -> float:
    """Wie weit sich ohne Hochrechnen hineinzoomen laesst (>= MIN_RESERVE, <= MAX_ZOOM)."""
    if breite <= 0 or hoehe <= 0:
        return MIN_RESERVE
    fuellen = max(ziel_b / breite, ziel_h / hoehe)          # Skalierung, um 9:16 ganz zu fuellen
    return round(max(MIN_RESERVE, min(MAX_ZOOM, 1 / fuellen)), 3)


# -- Plan bauen ---------------------------------------------------------------------------------------------------

def erstellen(clips: list[dict], *, uebergang_art: str = "weich") -> dict:
    """clips: [{datei, dauer, breite, hoehe, fps, spiel, moment (s ab Ausschnitt-Start oder None), ueber_median (LU)}]
    in Reel-Reihenfolge -> Plan {clips: [...], uebergaenge: [...]}."""
    plan_clips: list[dict] = []
    kandidaten = [(c.get("ueber_median") or 0, i) for i, c in enumerate(clips)
                  if c.get("moment") is not None and (c.get("ueber_median") or 0) >= IMPACT_MIN_LU]
    impact = max(kandidaten)[1] if kandidaten else None
    stufe = 0
    for i, c in enumerate(clips):
        r = reserve(c.get("breite", 0), c.get("hoehe", 0))
        e: dict = {"datei": c.get("datei"), "reserve": r, "effekt": None}
        if i == impact:
            if (c.get("fps") or 0) >= RAMP_MIN_FPS:
                e |= {"bewegung": "statisch", "effekt": "ramp", "moment": round(c["moment"], 2)}
            else:
                e |= {"bewegung": "statisch", "effekt": "shake", "moment": round(c["moment"], 2)}
        elif c.get("moment") is not None and (c.get("ueber_median") or 0) >= 6 and r >= PUNCH_STUFEN[0]:
            ziel = PUNCH_STUFEN[stufe % 2] if r >= PUNCH_STUFEN[1] else PUNCH_STUFEN[0]
            stufe += 1
            e |= {"bewegung": "punch_in", "ziel": ziel, "moment": round(c["moment"], 2)}
        elif i % 2 == 0 or i == 0:
            e |= {"bewegung": "push_in", "ziel": round(min(PUSH_ZIEL, r), 3)}
        else:
            e |= {"bewegung": "statisch"}
        plan_clips.append(e)
    uebergaenge = []
    for a, b in zip(clips, clips[1:]):
        uebergaenge.append(uebergang_art if a.get("spiel") != b.get("spiel") else "hart")
    return {"version": 1, "clips": plan_clips, "uebergaenge": uebergaenge}


def pruefen(plan: dict, clips: list[dict]) -> list[str]:
    """Regelverstoesse als Liste; leer = gueltig."""
    fehler: list[str] = []
    pc = plan.get("clips") or []
    if len(pc) != len(clips):
        return [f"Plan hat {len(pc)} Clips, Reel hat {len(clips)}"]
    if len(plan.get("uebergaenge") or []) != max(0, len(clips) - 1):
        fehler.append("Anzahl der Uebergaenge passt nicht zu den Schnitten")
    effekte = [i for i, e in enumerate(pc) if e.get("effekt")]
    if len(effekte) > 1:
        fehler.append(f"Mehr als ein Effekt je Reel ({len(effekte)})")
    for i, (e, c) in enumerate(zip(pc, clips)):
        name = e.get("datei") or i
        r = reserve(c.get("breite", 0), c.get("hoehe", 0))
        if e.get("bewegung") not in BEWEGUNGEN:
            fehler.append(f"{name}: unbekannte Bewegung {e.get('bewegung')!r}")
        if e.get("effekt") not in (None, *EFFEKTE):
            fehler.append(f"{name}: unbekannter Effekt {e.get('effekt')!r}")
        if e.get("bewegung") in ("push_in", "punch_in") and float(e.get("ziel") or 0) > r + 1e-6:
            fehler.append(f"{name}: Zoom {e.get('ziel')} ueber der Pixelreserve {r}")
        if e.get("effekt") and e.get("bewegung") != "statisch":
            fehler.append(f"{name}: Effekt und Bewegung zugleich")
        if e.get("effekt") == "ramp" and (c.get("fps") or 0) < RAMP_MIN_FPS:
            fehler.append(f"{name}: Speed Ramp braucht >= {RAMP_MIN_FPS:.0f} Bilder/s (Quelle {c.get('fps')})")
        if e.get("bewegung") == "punch_in" or e.get("effekt") in ("shake", "ramp"):
            m = e.get("moment")
            if m is None or not 0 <= float(m) <= float(c.get("dauer") or 0):
                fehler.append(f"{name}: Moment fehlt oder liegt ausserhalb des Ausschnitts")
    for u in plan.get("uebergaenge") or []:
        if u not in UEBERGAENGE:
            fehler.append(f"unbekannter Uebergang {u!r}")
    return fehler


# -- Ausdruecke fuer ffmpeg ---------------------------------------------------------------------------------------

def zoom_ausdruck(e: dict, dauer: float) -> str:
    """zoompan-z fuer die Bewegung (`on` = Bildnummer im Segment)."""
    frames = max(2, round(dauer * FPS))
    b = e.get("bewegung")
    if e.get("effekt") == "shake":
        return f"{SHAKE_ZOOM:.4f}"
    if b == "push_in":
        n = max(1, frames - 1)
        p = f"min(on/{n},1)"
        return f"1+{float(e['ziel']) - 1:.4f}*{p}*{p}*(3-2*{p})"
    if b == "punch_in":
        n0 = max(0, min(frames - 1, round(float(e["moment"]) * FPS)))
        p = f"min(max((on-{n0})/{PUNCH_BILDER},0),1)"
        return f"1+{float(e['ziel']) - 1:.4f}*(1-(1-{p})*(1-{p}))"
    return "1"


def versatz_ausdruck(e: dict, achse: str = "x") -> str:
    """zoompan-x/y: mittig; beim Shake ein abklingender Ausschlag ab dem Moment."""
    basis = "iw/2-(iw/zoom/2)" if achse == "x" else "ih/2-(ih/zoom/2)"
    if e.get("effekt") != "shake":
        return basis
    n0 = round(float(e["moment"]) * FPS)
    w = "2.3" if achse == "x" else "3.1"
    return (f"{basis}+if(between(on,{n0},{n0 + SHAKE_BILDER}),"
            f"{SHAKE_PX}*exp(-(on-{n0})/4)*sin((on-{n0})*{w}),0)")


def ramp_stuecke(moment: float, dauer: float) -> list[tuple[float, float, float]]:
    """(von, bis, tempo) im Quell-Ausschnitt: normal, Kante, Zeitlupe, Kante, normal -- an die Clipgrenzen geklemmt."""
    a = max(0.0, moment - RAMP_VOR)
    b = min(dauer, moment + RAMP_NACH)
    punkte = [0.0, max(0.0, a - RAMP_KANTE), a, b, min(dauer, b + RAMP_KANTE), dauer]
    tempi = [1.0, RAMP_KANTE_TEMPO, RAMP_TEMPO, RAMP_KANTE_TEMPO, 1.0]
    return [(round(x, 3), round(y, 3), t) for x, y, t in zip(punkte, punkte[1:], tempi) if y - x > 1e-3]


def ramp_setpts(stuecke: list[tuple[float, float, float]]) -> str:
    """setpts-Ausdruck: Quellzeit T -> neue Zeit (stueckweise linear, stetig)."""
    teile, start_neu = [], 0.0
    for von, bis, tempo in stuecke:
        teile.append((von, bis, start_neu, tempo))
        start_neu += (bis - von) / tempo
    ausdruck = f"{teile[-1][2]:.4f}+(T-{teile[-1][0]:.4f})/{teile[-1][3]}"
    for von, bis, neu, tempo in reversed(teile[:-1]):
        ausdruck = f"if(lt(T,{bis:.4f}),{neu:.4f}+(T-{von:.4f})/{tempo},{ausdruck})"
    return f"({ausdruck})/TB"


def ramp_dauer(stuecke: list[tuple[float, float, float]]) -> float:
    return sum((bis - von) / tempo for von, bis, tempo in stuecke)


def atempo_kette(tempo: float) -> str:
    """atempo kann nur 0,5-2,0 je Stufe -> 0,4 = 0,5 x 0,8."""
    teile, rest = [], tempo
    while rest < 0.5:
        teile.append("atempo=0.5")
        rest /= 0.5
    teile.append(f"atempo={rest:.4f}")
    return ",".join(teile)


def ramp_ton(stuecke: list[tuple[float, float, float]], eingang: str = "[0:a]", ausgang: str = "[ra]") -> str:
    """filter_complex-Teil: Ton je Stueck schneiden, Zeitlupenstuecke mit atempo dehnen, wieder zusammensetzen."""
    n = len(stuecke)
    teile = [f"{eingang}asplit={n}" + "".join(f"[rs{i}]" for i in range(n))]
    for i, (von, bis, tempo) in enumerate(stuecke):
        tempo_teil = "" if tempo == 1.0 else "," + atempo_kette(tempo)
        teile.append(f"[rs{i}]atrim={von:.4f}:{bis:.4f},asetpts=PTS-STARTPTS{tempo_teil}[rt{i}]")
    teile.append("".join(f"[rt{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1{ausgang}")
    return ";".join(teile)
