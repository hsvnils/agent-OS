"""Cutter-Pipeline: Ordner mit Clips -> automatisches 9:16-Instagram-Reel.

Vollautomatisch, lokal, kostenlos. Pro Clip wird erkannt, ob Sprache enthalten ist:
- **Sprech-Clip:** Stille am Rand wird getrimmt, der Inhalt bekommt eingebrannte Untertitel.
- **B-Roll-Clip:** ein praegnanter Ausschnitt wird gewaehlt, Ton leise (Musik kommt in Instagram dazu).
Optional ordnet Gemini (gratis) die Clips zu einer stimmigen Reihenfolge. Ausgabe: ein MP4 + Bericht.

Liefert KEINE Veroeffentlichung -- nur die fertige Datei (Instagram-Posten bleibt CEO-Tor).
"""
from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import ffmpeg_ops as fo
from . import qualitaet
from . import transkription as tr

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Auswahl:
    clip: fo.ClipInfo
    typ: str            # "sprache" | "broll"
    start: float
    dauer: float
    transkript: list = field(default_factory=list)   # [{start,ende,text}] (lokal, nur Sprache)
    pegel: float | None = None                       # v2: Pegel der lautesten Stelle (nur B-Roll)
    moment: float | None = None                      # C3: lautester Moment (Sekunde im Clip)
    ueber_median: float | None = None                # C3: wie viel lauter als der Rest des Clips (LU)


def schneide_ordner(ordner, ausgabe=None, *, ziel_dauer: float = 45.0,
                    max_sprache: float = 14.0, broll_dauer: float = 3.2,
                    transkribieren: bool = True, gemini: bool = True,
                    untertitel: bool = False, sprache: str = "de", stil: str | None = None,
                    uebergang: str | None = None, gruppen: dict | None = None,
                    clip_texte_dir=None, fest: list[dict] | None = None,
                    fest_uebergaenge: list[str] | None = None) -> dict:
    """Schneidet alle Clips eines Ordners zu einem Reel. Gibt einen Bericht (dict) zurueck.

    `stil` v1/v2 und `uebergang` weich/hart/spielwechsel: Ohne Angabe gelten `CUTTER_STIL` und `CUTTER_UEBERGANG`,
    Standard seit CEO-Wahl 2026-12-03 (C2, „Kombi aus B und C“) **v2 + spielwechsel**: harte Schnitte innerhalb
    eines Spiels, Ueberblenden nur beim Wechsel in ein anderes Spiel; Clips eines Spiels stehen dafuer beieinander.
    `gruppen` ordnet Dateinamen einem Spiel zu (Nachtlauf); ohne Eintrag zaehlt der echte Ordner der Datei.
    `fest` (CUTTER_ARBEITSWEISE W2, Clip-Tausch): je Datei des Ordners (in Ordner-Reihenfolge) Ausschnitt, Art und
    Plan-Eintrag eines frueheren Schnitts -> keine neue Auswahl/Reihenfolge/Kuerzung, gleiche Zeitleiste; ein Eintrag mit
    `neu` bekommt einen frischen Ausschnitt gleicher Laenge. `fest_uebergaenge` legt die Uebergaenge fest."""
    ordner = Path(ordner)
    if not fo.ffmpeg_vorhanden():
        return {"ok": False, "fehler": "ffmpeg/ffprobe nicht gefunden (brew install ffmpeg)."}
    clips = fo.clips_im_ordner(ordner)
    if not clips:
        return {"ok": False, "fehler": f"Keine Video-Clips in {ordner} gefunden."}

    env = _lade_env()
    stil = _wahl(stil or env.get("CUTTER_STIL"), ("v1", "v2"), "v2")
    modus = _wahl(uebergang or env.get("CUTTER_UEBERGANG"), ("weich", "hart", "spielwechsel"), "spielwechsel")
    if stil == "v1" and modus == "spielwechsel":           # v1 kennt nur Ueberblenden (Vorgabe 2026-06-27)
        modus = "weich"
    weich = modus == "weich"
    aus = ("0", "false", "nein", "off", "aus")
    motiv = stil == "v2" and str(env.get("CUTTER_MOTIV", "1")).strip().lower() not in aus
    mit_plan = stil == "v2" and str(env.get("CUTTER_PLAN", "1")).strip().lower() not in aus           # C3
    uebergang_art = _wahl(env.get("CUTTER_UEBERGANG_ART"), ("weich", "zoom", "whip"), "weich")
    ton_c4 = stil == "v2" and str(env.get("CUTTER_TON", "1")).strip().lower() not in aus      # C4
    weg = tr.verfuegbar() if transkribieren else ""

    texte = _clip_texte(env, clip_texte_dir)                # C5: gespeicherte Beschreibungen statt neu messen
    auswahlen: list[Auswahl] = []
    if fest is not None:                                    # W2: Clip-Tausch mit fester Zeitleiste
        if len(fest) != len(clips):
            return {"ok": False, "fehler": f"Ablauf hat {len(fest)} Clips, Ordner hat {len(clips)}."}
        for pfad, f in zip(clips, fest):
            info = fo.probe(pfad)
            dauer = float(f["quell_dauer"])
            if info is None or info.dauer + 0.01 < dauer:
                return {"ok": False, "fehler": f"{pfad.name}: zu kurz fuer den Platz ({dauer:.1f} s noetig)."}
            start = float(f.get("start") or 0)
            if f.get("neu"):
                start = max(0.0, min(_broll_start(info, dauer, env), info.dauer - dauer))
            auswahlen.append(Auswahl(info, f.get("typ") or "broll", start, dauer))
    for pfad in (clips if fest is None else []):
        info = fo.probe(pfad)
        if info is None or info.dauer <= 0:
            continue
        auswahlen.append(_clip_auswaehlen(info, weg, max_sprache, broll_dauer, sprache, env, stil,
                                          beschreibung=_beschreibung(texte, pfad)))

    if not auswahlen:
        return {"ok": False, "fehler": "Keine lesbaren Clips."}
    ohne_ton = []
    if fest is None and stil == "v2" and any(a.clip.hat_audio for a in auswahlen):     # Clips ohne Tonspur meiden (CEO 2026-12-04)
        ohne_ton = [a.clip.pfad.name for a in auswahlen if not a.clip.hat_audio]
        auswahlen = [a for a in auswahlen if a.clip.hat_audio]

    reihenfolge_methode = "dateiname"
    if fest is None and gemini and env.get("GEMINI_API_KEY") and len(auswahlen) > 1:
        order = None
        # OPT-IN Video-Verstaendnis (CUTTER_VIDEO_KI=1): Clips werden zu Gemini hochgeladen (CEO-Tor, Paid-Tier).
        if str(env.get("CUTTER_VIDEO_KI", "")).strip().lower() in ("1", "true", "yes", "on"):
            try:
                from .gemini_video import GeminiVideoClient, reihenfolge_via_video
                order = reihenfolge_via_video(
                    auswahlen, GeminiVideoClient(env["GEMINI_API_KEY"],
                                                 env.get("CUTTER_VIDEO_MODEL", "gemini-2.5-flash-lite")))
                if order:
                    reihenfolge_methode = "gemini-video"
            except Exception:
                order = None
        if order is None:                                  # Fallback: Text-Reihenfolge (nur Transkript)
            order = _gemini_reihenfolge(auswahlen, env["GEMINI_API_KEY"])
            if order:
                reihenfolge_methode = "gemini-text"
        if order:
            auswahlen = [auswahlen[i] for i in order if 0 <= i < len(auswahlen)] or auswahlen

    if fest is not None:
        reihenfolge_methode = "fest"
    else:
        if stil == "v2" and reihenfolge_methode == "dateiname":
            auswahlen, verschoben = _staerkster_nach_vorn(auswahlen)
            if verschoben:
                reihenfolge_methode = "staerkster-clip-vorn"
        if modus == "spielwechsel":
            auswahlen = _spiele_zusammen(auswahlen, gruppen)
        auswahlen = _auf_budget(auswahlen, ziel_dauer)

    # C4: Lautheit je Ausschnitt einmal messen (auch fuer den Schnittplan: wie stark ragt der Moment heraus)
    arten_ton = [("sprache" if a.typ == "sprache" else "atmo") if (ton_c4 and a.clip.hat_audio) else None
                 for a in auswahlen]
    gemessen_alle = [fo.segment_lautheit(a.clip.pfad, a.start, a.dauer) if art else None
                     for a, art in zip(auswahlen, arten_ton)]
    plan, plan_fehler = (_schnittplan(auswahlen, gruppen, gemessen_alle, uebergang_art) if mit_plan else (None, []))
    if fest is not None and mit_plan:                       # W2: frueheren Plan uebernehmen, neuer Clip ohne Effekt
        from . import schnittplan as sp
        plan_clips = []
        for a, f in zip(auswahlen, fest):
            e = dict(f.get("plan") or {}) if not f.get("neu") else {}
            if not e:
                e = {"reserve": sp.reserve(a.clip.breite, a.clip.hoehe), "effekt": None, "bewegung": "statisch"}
            e["datei"] = a.clip.pfad.name
            plan_clips.append(e)
        plan, plan_fehler = {"version": 1, "clips": plan_clips, "uebergaenge": list(fest_uebergaenge or [])}, []

    # Segmente normalisieren + Untertitel-Zeiten global aufbauen.
    arbeit = Path(tempfile.mkdtemp(prefix="cutter_"))
    segmente, ass_events, cursor, spiele_der_segmente, ton_bericht = [], [], 0.0, [], []
    plan_genutzt: list[dict] = []
    stuecke: list[dict] = []                               # W2: Grundlage der Ereignistabelle
    for i, a in enumerate(auswahlen):
        seg = arbeit / f"seg_{i:03d}.mp4"
        art = arten_ton[i]
        gemessen = gemessen_alle[i]
        korrektur = fo.pegel_korrektur(gemessen, art) if art else 0.0
        eintrag = plan["clips"][i] if plan else None
        if not fo.segment_normalisieren(a.clip.pfad, seg, start=a.start, dauer=a.dauer,
                                        hat_audio=a.clip.hat_audio, zoom=(a.typ == "broll"),
                                        stil=stil, ton_blende=(stil == "v2" and not weich), motiv=motiv,
                                        ton=art, pegel_db=korrektur, plan=eintrag):
            continue
        if eintrag:
            plan_genutzt.append(eintrag)
        if art:
            ton_bericht.append({"datei": a.clip.pfad.name, "art": art, "gemessen_lufs": gemessen,
                                "korrektur_db": korrektur})
        spiele_der_segmente.append(_gruppe(a, gruppen))
        if a.typ == "sprache":
            for t in a.transkript:
                gs = cursor + max(0.0, t["start"] - a.start)
                ge = cursor + min(a.dauer, t["ende"] - a.start)
                if ge > gs and t.get("text"):
                    ass_events.append((gs, ge, t["text"]))
        segmente.append(seg)
        seg_dauer = fo.dauer_von(seg) if eintrag and eintrag.get("effekt") in ("ramp", "freeze") else a.dauer
        stuecke.append({"datei": a.clip.pfad.name, "start": round(a.start, 3), "quell_dauer": round(a.dauer, 3),
                        "dauer": round(seg_dauer, 3), "typ": a.typ, "spiel": _gruppe(a, gruppen), "plan": eintrag})
        cursor += seg_dauer
    if not segmente:
        return {"ok": False, "fehler": "Segment-Erzeugung fehlgeschlagen."}

    if ausgabe is None:
        ausgabe = ordner / f"{ordner.name}_reel.mp4"
    ausgabe = Path(ausgabe)

    # Untertitel nur auf Wunsch (Default aus). Einbrennen braucht ffmpeg mit libass -- sonst .srt daneben.
    ass = srt = None
    if untertitel and ass_events:
        srt = ausgabe.with_suffix(".srt")
        _schreibe_srt(ass_events, srt)
        if fo.hat_filter("subtitles"):
            ass = arbeit / "untertitel.ass"
            _schreibe_ass(ass_events, ass)

    nur_broll = all(a.typ == "broll" for a in auswahlen)
    schnitt_weg, uebergang_fehler = "weich", None
    ton_ziel = fo.ZIEL_LUFS_BROLL if nur_broll else fo.ZIEL_LUFS_V2
    weich_an = [x != y for x, y in zip(spiele_der_segmente, spiele_der_segmente[1:])]
    if fest_uebergaenge is not None and len(fest_uebergaenge) == len(weich_an):   # W2: Uebergaenge wie im Original
        weich_an = [u != "hart" for u in fest_uebergaenge]
    arten_xf = None
    if plan:                                           # C3: Uebergangsart je Schnitt laut Plan
        from .schnittplan import XFADE
        plan["clips"] = plan_genutzt
        plan["uebergaenge"] = (list(fest_uebergaenge) if fest_uebergaenge is not None and len(fest_uebergaenge) == len(weich_an)
                               else [(uebergang_art if w else "hart") for w in weich_an])
        arten_xf = [XFADE.get(u, "fade") for u in plan["uebergaenge"]]
    if stil == "v2":
        if modus == "spielwechsel" and not ass and any(weich_an):
            schnitt_weg = "spielwechsel"
            ok = fo.zusammenfuegen_v2(segmente, ausgabe, weich=True, weich_an=weich_an, ziel_lufs=ton_ziel,
                                      arten=arten_xf)
        else:
            schnitt_weg = "weich" if (weich and not ass and len(segmente) > 1) else "hart"
            ok = fo.zusammenfuegen_v2(segmente, ausgabe, weich=(schnitt_weg == "weich"), ziel_lufs=ton_ziel,
                                      untertitel_ass=ass)
        if not ok and schnitt_weg in ("weich", "spielwechsel"):
            schnitt_weg, uebergang_fehler = "hart_notweg", fo.letzter_fehler
            ok = fo.zusammenfuegen_v2(segmente, ausgabe, weich=False, ziel_lufs=ton_ziel)
    elif untertitel and ass:                       # Untertitel-Einbrennen nur im Hart-Schnitt-Pfad
        schnitt_weg = "hart"
        ok = fo.zusammenfuegen(segmente, ausgabe, untertitel_ass=ass, leiser_ton=nur_broll)
    else:                                          # Standard: weiche Uebergaenge + Effekte
        ok = fo.zusammenfuegen_xfade(segmente, ausgabe, leiser_ton=nur_broll)
        if not ok:                                 # Fallback: harte Schnitte, falls Uebergaenge scheitern
            schnitt_weg, uebergang_fehler = "hart_notweg", fo.letzter_fehler
            ok = fo.zusammenfuegen(segmente, ausgabe, leiser_ton=nur_broll)
    if ok:                                         # Unter Telegram-Limit (50 MB) halten
        fo.auf_groesse_begrenzen(ausgabe, max_mb=48)

    tabelle, ablauf = None, None
    if ok:                                             # W2: Ereignistabelle aus den wirklich geschnittenen Stuecken
        from . import ereignisse
        n = len(stuecke)
        if schnitt_weg == "spielwechsel":
            arten = plan["uebergaenge"] if plan else [("weich" if w else "hart") for w in weich_an]
        else:
            arten = [("weich" if schnitt_weg == "weich" else "hart")] * max(0, n - 1)
        try:
            tabelle = ereignisse.tabelle(stuecke, list(arten))
            ablauf = {"clips": stuecke, "uebergaenge": list(arten)}
        except (ValueError, KeyError, TypeError) as exc:
            tabelle = {"fehler": str(exc)[:200]}

    toneffekte_bericht = None
    if ok and isinstance(tabelle, dict) and tabelle.get("ereignisse"):   # W4: Ton-Akzente auf Bildereignisse
        from . import toneffekte
        fx_stufe = toneffekte.stufe(env)
        if fx_stufe != "aus":
            toneffekte_bericht = toneffekte.einmischen(ausgabe, tabelle, stufe_=fx_stufe, ziel_lufs=ton_ziel)
            if toneffekte_bericht.get("ok"):
                tabelle = ereignisse.mit_ton(tabelle, toneffekte_bericht.get("effekte") or [])

    if ok:                                         # CUTTER_AUSBAU C1: fertiges Video messen (meldet nur, sperrt nicht)
        try:
            kontroll_ziel = ton_ziel if stil == "v2" else (None if nur_broll else qualitaet.ZIEL_LUFS)
            qualitaets_bericht = qualitaet.pruefe_video(ausgabe, ziel_lufs=kontroll_ziel)
            if ass_events:                             # W4: Sprache gegen Hintergrund (nur wo transkribiert wurde)
                qualitaets_bericht["sprache_abstand"] = qualitaet.miss_sprache_abstand(
                    ausgabe, [(a_, b_) for a_, b_, _ in ass_events])
        except Exception as exc:
            qualitaets_bericht = {"gemessen": False, "ok": None, "fehler": str(exc)[:300], "befunde": []}
    else:
        qualitaets_bericht = None

    if untertitel and ass_events:
        untertitel_status = "eingebrannt" if (ok and ass) else (f"als .srt ({srt.name})" if srt else False)
    else:
        untertitel_status = False
    return {
        "ok": ok,
        "ausgabe": str(ausgabe) if ok else None,
        "transkriptions_weg": weg or "keiner (keine Untertitel)",
        "reihenfolge": reihenfolge_methode,
        "clips_gesamt": len(clips),
        "verwendet": len(segmente),
        "ohne_ton_ausgelassen": ohne_ton,
        "dauer_sek": round(cursor, 1),
        "untertitel": untertitel_status,
        "srt": str(srt) if (srt and not ass) else None,
        "details": [{"datei": a.clip.pfad.name, "typ": a.typ,
                     "ausschnitt": f"{a.start:.1f}-{a.start + a.dauer:.1f}s"}
                    for a in auswahlen[:len(segmente)]],
        "qualitaet": qualitaets_bericht,
        "stil": stil,
        "motiv": motiv,
        "ton": ton_bericht if ton_c4 else None,
        "schnittplan": plan,
        "schnittplan_abgelehnt": plan_fehler or None,
        "schnitt_weg": schnitt_weg,
        "ueberblendungen": (sum(weich_an) if schnitt_weg == "spielwechsel" else
                            len(segmente) - 1 if schnitt_weg == "weich" else 0),
        "uebergang_fehler": uebergang_fehler,
        "ereignisse": tabelle,
        "toneffekte": toneffekte_bericht,
        "ablauf": ablauf,
        "hinweis": "Fertiges Reel als Datei. Instagram-Posten + Musik machst du in der App (CEO-Tor).",
    }


def _wahl(wert, erlaubt: tuple, standard: str) -> str:
    wert = str(wert or "").strip().lower()
    return wert if wert in erlaubt else standard


def _dauer_bis_grenze(info, transkript: list, start: float, max_sprache: float) -> float:
    """v2: Laenge eines Sprech-Clips, die nicht mitten im Satz endet (Satzende, sonst laengste Sprechpause)."""
    ende = min(info.dauer, transkript[-1]["ende"] + 0.2)
    if ende - start <= max_sprache:
        return max(1.0, ende - start)
    grenze = start + max_sprache
    passend = [t["ende"] + 0.2 for t in transkript if t["ende"] + 0.2 <= grenze and t["ende"] - start >= 1.0]
    if passend:
        return max(passend) - start
    pausen = [(a + b) / 2 for a, b in fo.stille_spannen(info.pfad, mindest_stille=0.25) if start + 1.0 <= (a + b) / 2 <= grenze]
    return (max(pausen) - start) if pausen else max_sprache


def _staerkster_nach_vorn(auswahlen: list) -> tuple[list, bool]:
    """v2: Bei reiner B-Roll kommt der Clip mit der lautesten Stelle als Hook an den Anfang, Rest bleibt in Reihenfolge."""
    if not auswahlen or not all(a.typ == "broll" for a in auswahlen):
        return auswahlen, False
    mit_pegel = [a for a in auswahlen if a.pegel is not None]
    if not mit_pegel:
        return auswahlen, False
    bester = max(mit_pegel, key=lambda a: a.pegel)
    if bester is auswahlen[0]:
        return auswahlen, False
    return [bester] + [a for a in auswahlen if a is not bester], True


def _gruppe(a, gruppen: dict | None) -> str:
    """Spiel eines Clips: aus `gruppen` (Dateiname -> Spiel), sonst der echte Ordner (Symlinks aufgeloest)."""
    name = a.clip.pfad.name
    if gruppen and name in gruppen:
        return str(gruppen[name])
    return str(Path(os.path.realpath(a.clip.pfad)).parent)


def _spiele_zusammen(auswahlen: list, gruppen: dict | None) -> list:
    """Clips desselben Spiels hintereinander (Reihenfolge der Spiele = erstes Auftreten, innerhalb unveraendert),
    damit harte Schnitte im Spiel und Ueberblenden nur beim Spielwechsel einen Rhythmus ergeben."""
    reihen: dict[str, list] = {}
    for a in auswahlen:
        reihen.setdefault(_gruppe(a, gruppen), []).append(a)
    return [a for liste in reihen.values() for a in liste]


def _schnittplan(auswahlen: list, gruppen: dict | None, gemessen: list, uebergang_art: str) -> tuple[dict | None, list]:
    """C3: Plan aus den Auswahlen bauen und pruefen. Ungueltig -> (None, Fehler) = schneiden wie bisher."""
    from . import schnittplan as sp
    clips = []
    for a, g in zip(auswahlen, gemessen):
        moment = (a.moment - a.start) if a.moment is not None else None
        if moment is not None and not 0 <= moment <= a.dauer:
            moment = None
        ueber = a.ueber_median
        if ueber is None and a.pegel is not None and g is not None:
            ueber = round(a.pegel - g, 1)                 # ohne Beschreibung: Spitze gegen den Mittelwert
        clips.append({"datei": a.clip.pfad.name, "dauer": a.dauer, "breite": a.clip.breite, "hoehe": a.clip.hoehe,
                      "fps": getattr(a.clip, "fps", 30.0), "spiel": _gruppe(a, gruppen),
                      "moment": moment if a.typ == "broll" else None, "ueber_median": ueber})
    plan = sp.erstellen(clips, uebergang_art=uebergang_art)
    fehler = sp.pruefen(plan, clips)
    return (None, fehler) if fehler else (plan, [])


def _clip_texte(env: dict, state=None) -> dict:
    """C5: alle gespeicherten Clip-Beschreibungen (Signatur -> Eintrag); leer ohne Zustandsordner oder bei Fehler."""
    try:
        from .clip_texte import STAND, ClipTexte
        state = state or env.get("REEL_STATE") or os.environ.get("REEL_STATE")
        if not state or str(env.get("CUTTER_CLIP_TEXTE", "1")).strip().lower() in ("0", "false", "off", "aus"):
            return {}
        return {k: v for k, v in ClipTexte(Path(state).expanduser()).alle().items() if v.get("stand", 0) >= STAND}
    except Exception:
        return {}


def _beschreibung(texte: dict, pfad) -> dict | None:
    if not texte:
        return None
    try:
        from .clip_texte import signatur
        return texte.get(signatur(pfad))
    except OSError:
        return None


def _clip_auswaehlen(info, weg, max_sprache, broll_dauer, sprache, env, stil: str = "v1",
                     beschreibung: dict | None = None) -> Auswahl:
    """Erkennt Sprache und waehlt den besten Ausschnitt des Clips. Mit `beschreibung` (C5) werden lautester
    Moment und Szenenwechsel aus dem Speicher gelesen statt neu gemessen."""
    transkript = []
    if weg and info.hat_audio and info.dauer >= 0.8:
        transkript = tr.transkribiere(info.pfad, sprache=sprache,
                                      deepgram_key=env.get("DEEPGRAM_API_KEY", ""))
    if transkript and sum(len(t["text"]) for t in transkript) >= 8:
        start = max(0.0, transkript[0]["start"] - 0.2)
        ende = min(info.dauer, transkript[-1]["ende"] + 0.2)
        dauer = min(max_sprache, max(1.0, ende - start))
        if stil == "v2":
            dauer = _dauer_bis_grenze(info, transkript, start, max_sprache)
        return Auswahl(info, "sprache", start, dauer, transkript)
    # B-Roll: szenenbewusst den praegnantesten Ausschnitt waehlen (Fallback: ab ~20 %).
    if not beschreibung and stil == "v2" and info.hat_audio:     # C3: eine Messung fuer Moment UND Hoehepunkte
        from . import clip_texte as ct
        verlauf = ct.lautheit_verlauf(info.pfad)
        l = ct.lautester_aus(verlauf)
        beschreibung = {"lautester": {"t": l[0], "lufs": l[1]} if l else None, "hoehepunkte": ct.hoehepunkte(verlauf),
                        "szenen": None}
    if beschreibung and "lautester" in beschreibung:
        l = beschreibung.get("lautester")
        moment = (l["t"], l["lufs"]) if (l and stil == "v2" and info.hat_audio) else None
    else:
        moment = fo.lautester_moment(info.pfad) if (stil == "v2" and info.hat_audio) else None
    if moment:                                     # v2: lauteste Stelle (Tor, Jubel) liegt bei 40 % des Ausschnitts
        reserve = max(0.0, info.dauer - broll_dauer)   # nicht in die ersten Wackler nach dem Aufnahmestart
        start = max(min(0.5, reserve), min(moment[0] - 0.4 * broll_dauer, reserve))
    else:
        start = _broll_start(info, broll_dauer, env, szenen=(beschreibung or {}).get("szenen"))
    dauer = min(broll_dauer, max(0.8, info.dauer - start))
    ueber = None
    if moment and beschreibung:
        ueber = max((h.get("ueber_median") or 0 for h in beschreibung.get("hoehepunkte") or []
                     if abs(h.get("t", -99) - moment[0]) < 1.0), default=None)
    return Auswahl(info, "broll", start, dauer, [], pegel=moment[1] if moment else None,
                   moment=moment[0] if moment else None, ueber_median=ueber)


def _broll_start(info, broll_dauer: float, env: dict, szenen: list | None = None) -> float:
    """Waehlt den B-Roll-Start szenenbewusst: laengste zusammenhaengende Szene, kurz nach dem Schnitt.

    Fallback (zu kurz / abgeschaltet / keine Szenen erkannt): der bisherige ~20-%-Start. Rein lokal/gratis
    ueber ffmpeg. Abschaltbar per `CUTTER_SZENEN=0` bzw. CLI `--ohne-szenen`.
    """
    default = min(max(0.0, info.dauer * 0.2), max(0.0, info.dauer - 0.5))
    if str(env.get("CUTTER_SZENEN", "1")).strip().lower() in ("0", "false", "no", "off"):
        return default
    if info.dauer < max(2.0, broll_dauer + 0.5):          # zu kurz -> nichts zu suchen
        return default
    cuts = szenen if szenen is not None else fo.szenen_zeiten(info.pfad)
    if not cuts:
        return default
    grenzen = [0.0] + [c for c in cuts if 0.0 < c < info.dauer] + [info.dauer]
    bestes, best_len = None, 0.0
    for a, b in zip(grenzen, grenzen[1:]):
        if (b - a) > best_len:
            best_len, bestes = (b - a), (a, b)
    if bestes is None:
        return default
    a, b = bestes
    start = min(a + 0.3, max(a, b - broll_dauer))         # Uebergang ueberspringen, Platz fuer broll_dauer lassen
    return max(0.0, min(start, max(0.0, info.dauer - 0.5)))


def _auf_budget(auswahlen: list, ziel_dauer: float) -> list:
    """Begrenzt die Gesamtlaenge: verwirft am Ende, bis das Reel unter der Ziel-Dauer liegt."""
    out, summe = [], 0.0
    for a in auswahlen:
        if summe + a.dauer > ziel_dauer and out:
            break
        out.append(a)
        summe += a.dauer
    return out


def _lade_env() -> dict:
    env = {}
    p = ROOT / "orchestrator" / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                env[k.strip()] = v.strip().strip('"').strip("'")
    # Cutter-Schalter duerfen per Prozess-Umgebung (CLI / launchd) gesetzt werden.
    for k in ("CUTTER_VIDEO_KI", "CUTTER_VIDEO_MODEL", "CUTTER_SZENEN", "CUTTER_STIL", "CUTTER_UEBERGANG", "CUTTER_MOTIV", "CUTTER_TON",
              "CUTTER_PLAN", "CUTTER_UEBERGANG_ART"):
        if os.environ.get(k):
            env[k] = os.environ[k]
    return env


def _gemini_reihenfolge(auswahlen: list, key: str) -> list | None:
    """Fragt Gemini (gratis) nach einer stimmigen Reihenfolge -> Liste von Indizes. None bei Fehler."""
    try:
        import json as _json

        import openai
        from orchestrator.core.model_router import GEMINI_BASE_URL
        liste = []
        for i, a in enumerate(auswahlen):
            txt = " ".join(t["text"] for t in a.transkript)[:160] if a.transkript else "(ohne Sprache)"
            liste.append(f"{i}: [{a.typ}] {a.clip.pfad.name} -- {txt}")
        prompt = (
            "Du bist Profi-Video-Cutter fuer Instagram-Reels. Ordne die folgenden Clips zu einer "
            "spannenden Reihenfolge (Hook zuerst, dann Aufbau). Antworte NUR mit einer JSON-Liste von "
            "Indizes, z. B. [2,0,1,3].\n\n" + "\n".join(liste))
        client = openai.OpenAI(api_key=key, base_url=GEMINI_BASE_URL)
        r = client.chat.completions.create(model="gemini-2.5-flash",
                                           messages=[{"role": "user", "content": prompt}])
        txt = (r.choices[0].message.content or "").strip()
        i, j = txt.find("["), txt.rfind("]")
        order = _json.loads(txt[i:j + 1]) if i >= 0 and j > i else None
        if isinstance(order, list) and all(isinstance(x, int) for x in order):
            return order
    except Exception:
        return None
    return None


def _ass_zeit(s: float) -> str:
    s = max(0.0, s)
    h = int(s // 3600); m = int((s % 3600) // 60); sek = s % 60
    return f"{h:d}:{m:02d}:{sek:05.2f}"


def _srt_zeit(s: float) -> str:
    s = max(0.0, s)
    h = int(s // 3600); m = int((s % 3600) // 60); sek = int(s % 60); ms = int((s - int(s)) * 1000)
    return f"{h:02d}:{m:02d}:{sek:02d},{ms:03d}"


def _schreibe_srt(events: list, pfad: Path) -> None:
    """Schreibt eine .srt-Untertiteldatei (Sidecar, falls Einbrennen nicht moeglich)."""
    bloecke = []
    for i, (gs, ge, text) in enumerate(events, 1):
        text = (text or "").replace("\n", " ").strip()
        bloecke.append(f"{i}\n{_srt_zeit(gs)} --> {_srt_zeit(ge)}\n{text}\n")
    pfad.write_text("\n".join(bloecke), encoding="utf-8")


def _schreibe_ass(events: list, pfad: Path) -> None:
    """Schreibt eine .ass-Untertiteldatei (gross, zentriert, gut lesbar -- Reel-Stil)."""
    kopf = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV\n"
        "Style: Reel,Arial,64,&H00FFFFFF,&H00000000,&H64000000,1,1,4,2,2,60,60,300\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    zeilen = []
    for gs, ge, text in events:
        text = text.replace("\n", " ").replace("{", "(").replace("}", ")").strip()
        zeilen.append(f"Dialogue: 0,{_ass_zeit(gs)},{_ass_zeit(ge)},Reel,,0,0,0,,{text}")
    pfad.write_text(kopf + "\n".join(zeilen) + "\n", encoding="utf-8")
