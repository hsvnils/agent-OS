"""Reel-Pipeline (Stufe A+B, Orchestrator) -- taeglicher Lauf am Mac.

**Seit 2026-12-03 (CEO: „generell an den Videoeinsendungen von Spielen bedienen, auch spieluebergreifend“)** sucht der
automatische Lauf ueber ALLE Spielordner; die Auswahl streut reihum ueber die Spiele (`reel_select.waehle_clips`), der
Index wird dabei ueber die Datei-Signatur zwischengespeichert. Der fruehere Einzelspiel-Lauf bleibt mit `--ein-spiel`
(oder Env `REEL_EIN_SPIEL=1`) bzw. gezielt mit `--spiel` erhalten.

Einzelspiel-Ablauf: **ein Spielordner pro Reel auswaehlen** (rotierend, am laengsten nicht dran zuerst) -> nur diesen
Ordner indizieren -> Tages-Thema + Clip-Auswahl (Anti-Doppel) -> ausgewaehlte Clips in einen Arbeitsordner
verlinken -> bestehende Cutter-Pipeline schneidet ein 45s-Reel -> Ablage in `outbox/<datum>/reel.mp4` +
`metadata.json` -> genutzte Clips + Spiel protokollieren (`state/used.jsonl`, `state/used_games.jsonl`).

Ein Reel = ein Spiel. So bleibt jedes Reel thematisch geschlossen und der Index-Aufbau ist schnell
(nur ein Ordner statt des ganzen Archivs).

**Kein Upload, keine Veroeffentlichung.** Das fertige Reel wartet auf die 1-Tap-Freigabe (Stufe C/D).
Rein lokal/gratis. Pfade per CLI/Env konfigurierbar (Quelle liegt auf der gemounteten NAS).

CLI:  python -m cutter.reel_daily [--source ..] [--outbox ..] [--state ..] [--dauer 45] [--datum YYYY-MM-DD]
      [--spiel "HSV vs FCB - 2026-05-01"]  # gezielt EIN Spiel (Default: automatische Rotation)
Env:  REEL_SOURCE / REEL_OUTBOX / REEL_STATE
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

from . import ffmpeg_ops as fo
from . import melden
from . import qualitaet
from . import reel_select as rs
from . import reel_source as rq
from .pipeline import schneide_ordner


def _stage(clips: list[dict], arbeit: Path) -> list[Path]:
    """Verlinkt die ausgewaehlten Clips (in Reihenfolge) in einen Arbeitsordner. Numerisches Praefix haelt
    die Reihenfolge (die Pipeline sortiert nach Dateiname, wenn Gemini aus ist). Symlink -> kein Kopieren
    grosser Dateien; bei fehlgeschlagenem Symlink (z. B. Cross-Device) wird hart kopiert."""
    staged: list[Path] = []
    for i, c in enumerate(clips):
        quelle = Path(c["pfad"])
        if not quelle.exists():
            continue
        ziel = arbeit / f"{i:03d}_{quelle.name}"
        try:
            os.symlink(quelle, ziel)
        except OSError:
            try:
                shutil.copy2(quelle, ziel)
            except OSError:
                continue
        staged.append(ziel)
    return staged


def _lade_allowlist(state: Path) -> set | None:
    """Optionale explizite Allowlist `state/source_allowlist.txt` (ein Ordnername je Zeile, '#'=Kommentar).
    Fehlt sie -> None (dann greift die Spielordner-Heuristik)."""
    p = state / "source_allowlist.txt"
    if not p.exists():
        return None
    namen = {ln.strip() for ln in p.read_text("utf-8").splitlines() if ln.strip() and not ln.startswith("#")}
    return namen or None


def _spielordner(source: Path, allowlist: set | None, *, nur_mit_video: bool = True) -> list[str]:
    """Namen aller in Frage kommenden Spielordner in `source` (sortiert). Ist `allowlist` gesetzt, zaehlen
    nur diese Ordner; sonst die per `ist_spielordner` erkannten. Nur der Ordner-SCAN, kein ffprobe -> schnell.

    `nur_mit_video` (Default) laesst Ordner **ohne** Videodatei weg. Grund: Die Rotation in `waehle_spiel`
    stellt nie genutzte Spiele nach vorn -- ein leerer oder reiner Foto-Ordner wird also gewaehlt, liefert
    0 Clips, der Lauf bricht ab und der Ordner bleibt „nie genutzt". Er blockiert damit **jede folgende
    Nacht** aufs Neue (beobachtet 11./12.08.2026: „HSV 5 vs Braunschweig 3" leer, „B04 vs HSV" nur Fotos)."""
    if not source.exists():
        return []
    namen: list[str] = []
    for d in sorted(p for p in source.iterdir() if p.is_dir()):
        if allowlist is not None:
            if d.name not in allowlist:
                continue
        elif not rq.ist_spielordner(d.name):
            continue
        if nur_mit_video and not fo.clips_im_ordner(d):     # nur Ordner-Listing, kein ffprobe
            continue
        namen.append(d.name)
    return namen


def waehle_spiel(spiele: list[str], used_games_pfad: Path, seed: str) -> str | None:
    """Waehlt EIN Spiel: das am laengsten nicht genutzte zuerst (nie genutzt = ganz vorn) -> alle Spiele
    kommen der Reihe nach durch, kein Doppel bis alle dran waren. Gleichstand -> deterministisch je `seed`."""
    if not spiele:
        return None
    last: dict[str, float] = {}
    p = Path(used_games_pfad)
    if p.exists():
        for line in p.read_text("utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except Exception:
                continue
            s = ev.get("spiel")
            if s:
                last[s] = max(last.get(s, 0.0), float(ev.get("ts", 0)))
    rnd = random.Random(seed)
    return sorted(spiele, key=lambda s: (last.get(s, 0.0), rnd.random()))[0]


def lauf(*, state: Path, **kw) -> dict:
    """NACHTLAUF N2: nur ein Lauf je Zustands-Ordner zugleich (Nachtlauf und Themen-Reel des Workers teilen ihn auf dem
    MACO470) -- der zweite wartet, bis der erste fertig ist."""
    import fcntl
    state = Path(state)
    state.mkdir(parents=True, exist_ok=True)
    with (state / "lauf.lock").open("w") as sperre:
        fcntl.flock(sperre, fcntl.LOCK_EX)
        return _lauf(state=state, **kw)


def _lauf(*, source: Path, outbox: Path, state: Path, tag: date | None = None,
          ziel_dauer: float = 45.0, clip_laenge: float = 4.6, gemini: bool = False,
          transkribieren: bool = False, schnell_index: bool = False, spiel: str | None = None,
          thema_name: str | None = None, alle_spiele: bool = False, min_dauer: float = 15.0,
          sperre_zentral: bool = False, probe: bool = False) -> dict:
    """Ein Reel erzeugen. Gibt einen Bericht (dict). Kein Upload.

    `clip_laenge` steuert das Tempo: ohne Transkription ist jeder Clip B-Roll dieser Laenge -> ziel_dauer /
    clip_laenge ergibt die Clip-Anzahl (Default ~4,6s -> ~9-10 Clips fuer ein 45s-Reel).
    `spiel`: gezielt EIN Spielordner (Name); ohne Angabe waehlt die Rotation automatisch eines aus.
    `thema_name`: gezieltes Thema (z. B. "Torjubel"); ohne Angabe die Tages-Rotation.
    `alle_spiele`: ueber ALLE Spiele hinweg suchen statt aus einem Ordner (manuelle Themen-Reels).
    `min_dauer`: Mindestlaenge in Sekunden (Default 15). Kuerzere Reels werden NICHT eingereicht.
    """
    tag = tag or date.today()
    source = Path(source)
    state = Path(state)
    state.mkdir(parents=True, exist_ok=True)
    index_pfad = state / "clip_index.json"
    used_pfad = state / "used.jsonl"
    used_games_pfad = state / "used_games.jsonl"

    # Einzelspiel (schnell, thematisch geschlossen) ODER ueber alle Spiele (manueller Themen-Reel).
    allow = _lade_allowlist(state)
    verfuegbar = _spielordner(source, allow)
    if not verfuegbar:
        return {"ok": False, "fehler": f"Keine Spielordner in der Quelle gefunden: {source}"}
    if alle_spiele:
        gewaehlt, index_allow, label = None, set(verfuegbar), "alle Spiele"
    else:
        gewaehlt = spiel or waehle_spiel(verfuegbar, used_games_pfad, tag.isoformat())
        if gewaehlt not in verfuegbar:
            return {"ok": False, "fehler": f"Spielordner '{gewaehlt}' nicht gefunden. "
                                           f"Verfuegbar: {', '.join(verfuegbar[:20])}"}
        index_allow, label = {gewaehlt}, gewaehlt

    # Alle Spiele: Index ueber die Datei-Signatur weiterverwenden (sonst jede Nacht das ganze Archiv neu proben).
    idx_res = rq.baue_index(source, index_pfad, neu=not alle_spiele, allowlist=index_allow,
                            energie_analyse=not schnell_index)
    if not idx_res.get("ok"):
        return idx_res
    index = rq.lade_index(index_pfad)
    if not index:
        return {"ok": False, "fehler": f"Keine Clips gefunden ({label})."}

    thema = rs.thema_by_name(thema_name) or rs.thema_fuer_tag(tag)
    genutzt = rs.lade_genutzte(used_pfad)
    gesperrt = rs.lade_gesperrte(used_pfad, tag)       # CEO 2026-12-07: Rohvideo fruehestens nach 10 Tagen wieder
    inhalte_fremd: set = set()
    if sperre_zentral:                                  # N1: auch was das andere Geraet bei LUNA-OS gemeldet hat
        rel, inhalte_fremd = rs.fremde_sperre(_reels_bei_luna(), tag)
        gesperrt |= {str(Path(source) / r) for r in rel}
    # Nur so viele Clips waehlen (+ kleiner Puffer), wie ins Budget passen -> keine unnoetige Clip-Analyse.
    max_clips = int(ziel_dauer / max(1.0, clip_laenge)) + 3
    auswahl = rs.waehle_clips(index, thema, genutzt=genutzt, gesperrt=gesperrt, inhalte_fremd=inhalte_fremd,
                              max_clips=max_clips,
                              seed=(thema_name or "") + tag.isoformat())
    if not auswahl:
        if index and not rs.ohne_gesperrte(index, gesperrt, inhalte_fremd):
            return {"ok": False, "fehler": f"Keine freien Clips ({label}): alle Rohvideos wurden in den letzten "
                                           f"{rs.SPERR_TAGE} Tagen schon genutzt."}
        return {"ok": False, "fehler": "Keine passenden Clips fuer die Auswahl."}

    tag_dir = Path(outbox) / tag.isoformat()
    tag_dir.mkdir(parents=True, exist_ok=True)
    ausgabe = tag_dir / "reel.mp4"

    arbeit = Path(tempfile.mkdtemp(prefix="reel_"))
    try:
        staged = _stage(auswahl, arbeit)
        if not staged:
            return {"ok": False, "fehler": "Kein Clip konnte bereitgestellt werden (Pfade pruefen)."}
        # Themen-Mix ueber Spiele: unsere Reihenfolge steht schon -> keine Gemini-Umsortierung (Default).
        # Transkription standardmaessig AUS (Fan-Montage mit Originalton -> viel schneller, kein Whisper).
        gruppen = {f"{i:03d}_{Path(c['pfad']).name}": c["spiel"] for i, c in enumerate(auswahl) if c.get("spiel")}
        bericht = schneide_ordner(arbeit, ausgabe, ziel_dauer=ziel_dauer, broll_dauer=clip_laenge,
                                  gemini=gemini, transkribieren=transkribieren, gruppen=gruppen, clip_texte_dir=state)
    finally:
        shutil.rmtree(arbeit, ignore_errors=True)

    if not bericht.get("ok"):
        return {"ok": False, "fehler": bericht.get("fehler", "Schnitt fehlgeschlagen."), "schnitt": bericht}

    # Mindestlaenge erzwingen: zu kurze Reels werden NICHT eingereicht (globale Regel, Default 15 s).
    dauer = float(bericht.get("dauer_sek") or 0)
    if dauer < min_dauer:
        return {"ok": False, "zu_kurz": True, "dauer_sek": dauer, "thema": thema[0], "spiel": label,
                "fehler": f"Reel nur {dauer:.0f}s (Mindestlaenge {min_dauer:.0f}s) — nicht eingereicht. "
                          f"Zu wenige/zu kurze passende Clips ({label})."}

    # C7 (CEO 2026-12-04): Folge-Hinweis am Anfang + Abspann; scheitert es, bleibt das Reel ohne Hinweis.
    from . import folge_hinweis
    from .pipeline import _lade_env
    env_fh = {**_lade_env(), **{k: v for k, v in os.environ.items() if k == "CUTTER_FOLGE_HINWEIS"}}
    bericht["folge_hinweis"] = folge_hinweis.ueber_reel(ausgabe, env_fh)

    # Welche Clips wurden tatsaechlich verwendet (Pipeline kann am Budget kuerzen)? -> ueber Staging-Namen.
    verwendet_namen = {d["datei"] for d in bericht.get("details", [])}
    verwendet = [c for c, s in zip(auswahl, staged) if s.name in verwendet_namen] or auswahl

    spiele = sorted({c.get("spiel", "?") for c in verwendet}) or ([gewaehlt] if gewaehlt else [])
    caption = posting_text(spiele)
    tabelle, ablauf = _tabelle_und_ablauf(bericht, {s.name: c["pfad"] for c, s in zip(auswahl, staged)})
    meta = {"datum": tag.isoformat(), "thema": thema[0], "caption": caption,
            "status": "fertig_wartet_auf_freigabe", "fb_video_id": None,
            "ziel_dauer": ziel_dauer, "dauer_sek": bericht.get("dauer_sek"), "reel": str(ausgabe),
            "verwendete_clips": [c["pfad"] for c in verwendet],
            "spiel": label, "spiele": spiele, "schnitt": bericht, "ereignisse": tabelle, "ablauf": ablauf}
    kb = None
    if tabelle:                                         # W3: Kontaktbogen (Schnitte auf einen Blick)
        from . import kontaktbogen
        kb = kontaktbogen.erstellen(ausgabe, tabelle, tag_dir / "kontaktbogen.jpg",
                                    titel=f"{thema[0]} · {tag.isoformat()}")
        meta["kontaktbogen"] = kb.get("pfad") if kb.get("ok") else None
    (tag_dir / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), "utf-8")

    if not probe:                                      # N2: Probelauf sperrt nichts
        with used_pfad.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.time(), "datum": tag.isoformat(), "thema": thema[0],
                                "spiel": label, "clips": [c["pfad"] for c in verwendet]}) + "\n")
    if gewaehlt and not probe:                         # Spiel-Rotation nur bei Einzelspiel protokollieren
        with used_games_pfad.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.time(), "datum": tag.isoformat(), "spiel": gewaehlt}) + "\n")

    return {"ok": True, "datum": tag.isoformat(), "thema": thema[0], "spiel": label, "reel": str(ausgabe),
            "verwendet": len(verwendet), "dauer_sek": bericht.get("dauer_sek"), "caption": caption,
            "spiele": spiele, "metadata": str(tag_dir / "metadata.json"), "qualitaet": bericht.get("qualitaet"),
            "kontaktbogen": (kb or {}).get("pfad") if (kb or {}).get("ok") else None,
            "clips_info": [{"rel": rs.relativ(c["pfad"], source), "groesse": (c.get("sig") or [0, 0])[1] or None,
                            "dauer": c.get("dauer")} for c in verwendet]}


def nacht_reel_vorhanden(tag: date, reels: list[dict] | None = None) -> bool:
    """NACHTLAUF N3: Gibt es fuer `tag` schon ein Nachtlauf-Reel bei LUNA-OS (vom MACO470)? LUNA-OS nicht erreichbar oder
    keine Antwort -> False (dann schneidet die NAS lieber selbst)."""
    reels = _reels_bei_luna() if reels is None else reels
    return any(r.get("art") == "nacht" and str(r.get("datum") or "")[:10] == tag.isoformat() for r in reels or [])


def _reels_bei_luna() -> list[dict]:
    """N1: eingereichte Reels (mit Clips) von LUNA-OS. Nicht erreichbar -> leer (dann gilt nur die eigene Liste)."""
    try:
        br = _bruecke()
        return (br.reel_liste() or []) if br.aktiv() else []
    except Exception:
        return []


def _tabelle_und_ablauf(bericht: dict, pfade: dict) -> tuple[dict | None, dict | None]:
    """W2: Ereignistabelle (mit Folge-Hinweis, falls eingeblendet) und Ablauf mit echten Quellpfaden fuer den Clip-Tausch."""
    from . import ereignisse, folge_hinweis
    tab, ablauf = bericht.get("ereignisse"), bericht.get("ablauf")
    if not (isinstance(tab, dict) and tab.get("ereignisse") and ablauf):
        return None, None
    fh = bericht.get("folge_hinweis") or {}
    if fh.get("ok"):
        tab = ereignisse.mit_einblendungen(tab, pille=folge_hinweis.PILLE_ZEIT, abspann_ab=fh.get("abspann_ab"))
    ablauf = {"uebergaenge": ablauf["uebergaenge"],
              "clips": [dict(c, pfad=pfade.get(c["datei"], c["datei"])) for c in ablauf["clips"]]}
    return tab, ablauf


def tauschen(metadata, nr: int, durch, *, ausgabe=None, state=None) -> dict:
    """W2 Clip-Tausch: Clip `nr` (ab 1) eines fertigen Reels durch `durch` ersetzen -- alle anderen Ereignisse bleiben
    auf demselben Bild (gleiche Ausschnitte, gleicher Plan, gleiche Uebergaenge). Der neue Clip bekommt einen
    Ausschnitt gleicher Laenge, ohne Effekt. Ergebnis: neues Reel daneben (`reel_tausch_<nr>.mp4`) + Metadaten.
    Kein Upload, die Freigabe bleibt beim CEO."""
    from . import ereignisse, folge_hinweis
    from .pipeline import _lade_env
    metadata = Path(metadata)
    meta = json.loads(metadata.read_text("utf-8"))
    ab, alt = meta.get("ablauf"), meta.get("ereignisse")
    if not ab or not alt:
        return {"ok": False, "fehler": "Dieses Reel hat noch keine Ereignistabelle (vor W2 geschnitten)."}
    clips = ab["clips"]
    if not 1 <= int(nr) <= len(clips):
        return {"ok": False, "fehler": f"Clip {nr} gibt es nicht (1-{len(clips)})."}
    durch = Path(durch)
    if not durch.exists():
        return {"ok": False, "fehler": f"Datei nicht gefunden: {durch}"}
    nr = int(nr)
    hinweis = None
    if state:
        if str(durch) in rs.lade_gesperrte(Path(state) / "used.jsonl", date.fromisoformat(meta["datum"])):
            hinweis = f"Achtung: {durch.name} lief in den letzten {rs.SPERR_TAGE} Tagen schon (Sperre); von Hand gewaehlt."
    ausgabe = Path(ausgabe) if ausgabe else Path(meta["reel"]).with_name(f"reel_tausch_{nr}.mp4")
    arbeit = Path(tempfile.mkdtemp(prefix="tausch_"))
    try:
        fest, gruppen, pfade = [], {}, {}
        for i, c in enumerate(clips):
            neu = i == nr - 1
            quelle = durch if neu else Path(c["pfad"])
            ziel = arbeit / f"{i:03d}_{quelle.name}"
            try:
                os.symlink(quelle, ziel)
            except OSError:
                shutil.copy2(quelle, ziel)
            pfade[ziel.name] = str(quelle)
            gruppen[ziel.name] = (durch.parent.name if neu else c.get("spiel")) or ""
            f = dict(c)
            if neu:                                     # gleiche Laenge im fertigen Video, ohne Effekt/Zeitlupe
                f = {"typ": "broll", "quell_dauer": c["dauer"], "start": 0.0, "neu": True}
            fest.append(f)
        bericht = schneide_ordner(arbeit, ausgabe, gemini=False, transkribieren=False, gruppen=gruppen,
                                  fest=fest, fest_uebergaenge=ab["uebergaenge"])
    finally:
        shutil.rmtree(arbeit, ignore_errors=True)
    if not bericht.get("ok"):
        return {"ok": False, "fehler": bericht.get("fehler", "Schnitt fehlgeschlagen."), "schnitt": bericht}
    if any(e["art"] == "einblendung" for e in alt["ereignisse"]):    # Hinweis wie im Original
        bericht["folge_hinweis"] = folge_hinweis.ueber_reel(ausgabe, _lade_env())
    tab, ablauf_neu = _tabelle_und_ablauf(bericht, pfade)
    abw = ereignisse.abweichungen(alt, tab, ausser_clip=nr) if tab else ["keine Ereignistabelle"]
    neu_meta = dict(meta, reel=str(ausgabe), status="fertig_wartet_auf_freigabe", fb_video_id=None, schnitt=bericht,
                    ereignisse=tab, ablauf=ablauf_neu, getauscht={"nr": nr, "alt": clips[nr - 1]["pfad"], "neu": str(durch)},
                    verwendete_clips=[c["pfad"] for c in (ablauf_neu or {}).get("clips", [])])
    if tab:                                             # W3: Kontaktbogen auch fuer die getauschte Fassung
        from . import kontaktbogen
        kb = kontaktbogen.erstellen(ausgabe, tab, ausgabe.with_name(f"kontaktbogen_tausch_{nr}.jpg"),
                                    titel=f"Tausch Clip {nr} · {meta.get('datum', '')}")
        neu_meta["kontaktbogen"] = kb.get("pfad") if kb.get("ok") else None
    meta_pfad = ausgabe.with_name(f"metadata_tausch_{nr}.json")
    meta_pfad.write_text(json.dumps(neu_meta, ensure_ascii=False, indent=2), "utf-8")
    if state:                                           # Sperre: der neue Clip gilt ab dem Reel-Datum als genutzt
        with (Path(state) / "used.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.time(), "datum": meta["datum"], "thema": meta.get("thema"),
                                "spiel": "tausch", "clips": [str(durch)]}) + "\n")
    return {"ok": not abw, "reel": str(ausgabe), "metadata": str(meta_pfad), "abweichungen": abw,
            "hinweis": hinweis, "dauer_sek": (tab or {}).get("dauer_sek")}


def _bruecke():
    from .luna_bridge import LunaBridge
    from .pipeline import _lade_env
    env = _lade_env()
    for k in ("LUNA_OS_URL", "LUNA_OS_USER", "LUNA_OS_PASSWORD"):   # Prozess-Env darf .env ueberschreiben
        if os.environ.get(k):                                       # (NAS-Job im Container: localhost:8765)
            env[k] = os.environ[k]
    return LunaBridge.from_env(env)


def gebremst(br=None) -> dict | None:
    """REELS_ROADMAP (CEO 2026-10-01): warten schon genug Reels (ab 10), schneidet der Nachtlauf nicht und meldet
    das als „uebersprungen“ (die Betriebs-Wacht zaehlt das nicht als Ausfall). LUNA-OS nicht erreichbar -> None =
    wie bisher schneiden."""
    br = br or _bruecke()
    b = br.reel_bremse() if br.aktiv() else None
    if not b or not b.get("bremse"):
        return None
    br.reel_uebersprungen(grund=f"{b.get('wartet')} Reels warten auf Freigabe", wartet=b.get("wartet"))
    return b


def _einreichen(res: dict, *, art: str | None = None) -> dict:
    """Reicht das fertige Reel bei LUNA-OS zur CEO-Freigabe ein (ueber die Mac-Bruecke). Best-effort."""
    br = _bruecke()
    if not br.aktiv():
        return {"eingereicht": False, "hinweis": "LUNA-OS-Bruecke inaktiv (LUNA_OS_URL/PASSWORD fehlt)."}
    meta = {k: res.get(k) for k in ("datum", "thema", "caption", "dauer_sek", "spiele")}
    meta["clips"] = res.get("clips_info") or []                # N1: Sperre fuer beide Geraete
    if art:
        meta["art"] = art                                      # N3: "nacht" -> die NAS erkennt das Reel der Nacht
    r = br.reel_einreichen(res["reel"], meta, kontaktbogen=res.get("kontaktbogen"), metadata=res.get("metadata"))
    return {"eingereicht": bool(r and r.get("ok")), "reel_id": (r or {}).get("id")}


def _melde_fehlschlag(res: dict) -> bool:
    """Meldet einen ergebnislosen naechtlichen Lauf per Telegram. Best-effort -- wirft nie.

    Ohne diese Meldung faellt ein Ausfall erst bei einer Pruefung auf: der Lauf schreibt seinen Fehler nur
    nach stdout, und der DSM-Zeitplan verschluckt ihn (so blieben 11./12.08.2026 unbemerkt ohne Reel)."""
    try:
        from .pipeline import _lade_env
        env = _lade_env()
        token = os.environ.get("TELEGRAM_BOT_TOKEN") or env.get("TELEGRAM_BOT_TOKEN", "")
        chat = os.environ.get("TELEGRAM_ALLOWED_CHAT_ID") or env.get("TELEGRAM_ALLOWED_CHAT_ID", "")
        if not (token and chat):
            return False
        grund = str(res.get("fehler") or res.get("hinweis") or "unbekannt")
        zusatz = f" ({res.get('dauer_sek'):.0f}s statt Mindestlaenge)" if res.get("zu_kurz") else ""
        return melden.sende_text(token, chat, f"🎬 Naechtliches Reel: kein Reel entstanden{zusatz} — {grund}")
    except Exception:
        return False


def _melde_qualitaet(res: dict) -> bool:
    """CUTTER_AUSBAU C1: Auffaelligkeiten des naechtlichen Reels per Telegram. Nur bei Befund, wirft nie."""
    try:
        text = qualitaet.als_text(res.get("qualitaet"))
        if not text:
            return False
        from .pipeline import _lade_env
        env = _lade_env()
        token = os.environ.get("TELEGRAM_BOT_TOKEN") or env.get("TELEGRAM_BOT_TOKEN", "")
        chat = os.environ.get("TELEGRAM_ALLOWED_CHAT_ID") or env.get("TELEGRAM_ALLOWED_CHAT_ID", "")
        if not (token and chat):
            return False
        return melden.sende_text(token, chat, f"🎬 Reel {res.get('spiel') or res.get('thema') or ''}\n{text}")
    except Exception:
        return False


POSTING_HASHTAGS = ("#hsv", "#hanserautisch", "#Volksparkstadion")


def posting_text(spiele: list[str]) -> str:
    """CEO 2026-12-03: Posting-Text = ausschliesslich `#hsv #hanserautisch #Volksparkstadion` und die Hashtags der
    enthaltenen Spiele (z. B. `#HSVFCB`), sonst kein Text. Doppelte (auch in anderer Schreibweise) fallen weg."""
    tags = list(POSTING_HASHTAGS)
    for s in spiele or []:
        t = rq.spiel_hashtag(s)
        if t and t.lower() not in {x.lower() for x in tags}:
            tags.append(t)
    return " ".join(tags)


def _pfad(cli: str | None, env_key: str, fallback: str) -> Path:
    """CLI vor Prozess-Umgebung vor `.env` (N2: der Timer auf dem MACO470 startet ohne eigene Umgebung)."""
    if cli:
        return Path(cli).expanduser()
    if os.environ.get(env_key):
        return Path(os.environ[env_key]).expanduser()
    from .pipeline import _lade_env
    return Path(_lade_env().get(env_key) or fallback).expanduser()


CLIP_TEXTE_NACHT = 20


def clip_texte_nachts(source: Path, state: Path, env) -> list[str]:
    """C5: je Lauf bis zu `REEL_CLIP_TEXTE_NACHT` (Standard 20) noch nicht beschriebene Clips beschreiben -- ohne
    Sprache (auf der NAS kein Whisper). `CUTTER_CLIP_TEXTE=0` schaltet ab. Wirft nie."""
    if str(env.get("CUTTER_CLIP_TEXTE", "1")).strip().lower() in ("0", "false", "off", "aus"):
        return []
    try:
        n = int(env.get("REEL_CLIP_TEXTE_NACHT") or CLIP_TEXTE_NACHT)
        from .clip_texte import weiter
        return weiter(source, state, max_n=max(0, n), sprache=False)
    except Exception:
        return []


def alle_spiele_modus(spiel: str | None, alle: bool, ein_spiel: bool, env) -> bool:
    """CEO 2026-12-03: Standard ist spieluebergreifend. Einzelspiel nur gezielt (`--spiel`) oder ausdruecklich
    (`--ein-spiel` / `REEL_EIN_SPIEL=1`)."""
    if alle:
        return True
    if spiel or ein_spiel:
        return False
    return str(env.get("REEL_EIN_SPIEL", "")).strip().lower() not in ("1", "true", "ja", "an", "on")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Reel-Pipeline -- taegliches themenbasiertes 45s-Reel (kein Upload).")
    p.add_argument("--source", default=None, help="Quell-Verzeichnis (Spiel-Unterordner). Env REEL_SOURCE.")
    p.add_argument("--outbox", default=None, help="Ausgabe-Verzeichnis. Env REEL_OUTBOX.")
    p.add_argument("--state", default=None, help="Status-Verzeichnis (Index/used). Env REEL_STATE.")
    p.add_argument("--dauer", type=float, default=45.0, help="Ziel-Gesamtlaenge in Sekunden (Default 45).")
    p.add_argument("--clip-laenge", type=float, default=4.6,
                   help="Laenge je Clip in Sekunden -> steuert die Anzahl (Default 4.6 -> ~9-10 Clips).")
    p.add_argument("--datum", default=None, help="Datum YYYY-MM-DD (Default heute) -- fuer Tests/Nachlauf.")
    p.add_argument("--spiel", default=None,
                   help="Gezielt EIN Spielordner (exakter Name). Ohne Angabe: automatische Rotation.")
    p.add_argument("--thema", default=None,
                   help="Gezieltes Thema (z. B. 'Torjubel'). Ohne Angabe: Tages-Rotation.")
    p.add_argument("--alle-spiele", action="store_true",
                   help="Ueber ALLE Spiele hinweg suchen (seit 2026-12-03 ohnehin Standard ohne --spiel).")
    p.add_argument("--ein-spiel", action="store_true",
                   help="Frueherer Lauf: EIN Spiel je Reel (Rotation). Auch per Env REEL_EIN_SPIEL=1.")
    p.add_argument("--min-dauer", type=float, default=15.0,
                   help="Mindestlaenge in Sekunden (Default 15). Kuerzere Reels werden nicht eingereicht.")
    p.add_argument("--mit-gemini", action="store_true", help="Gemini-Reihenfolge zulassen (Default aus).")
    p.add_argument("--mit-transkript", action="store_true",
                   help="Whisper-Transkription an (Sprach-Trimmen; Default aus -> schneller).")
    p.add_argument("--einreichen", action="store_true",
                   help="Fertiges Reel zur CEO-Freigabe an LUNA-OS senden (Stufe C). Kein Auto-Posten.")
    p.add_argument("--schnell-index", action="store_true",
                   help="Index ohne Szenen-/Ton-Analyse (nur Auflösung/Dauer) -> viel schneller beim Erst-"
                        "Aufbau grosser Archive (NAS). Inhaltserkennung uebernimmt Gemini-Tagging.")
    p.add_argument("--nur-falls-fehlt", action="store_true",
                   help="N3 (NAS als Ersatz): nur schneiden, wenn fuer heute noch kein Nachtlauf-Reel bei LUNA-OS ist.")
    p.add_argument("--probe", action="store_true",
                   help="N2: Probelauf -- schneiden und messen, aber nichts einreichen und nichts als genutzt sperren.")
    p.add_argument("--tauschen", default=None, metavar="METADATA",
                   help="W2: Clip eines fertigen Reels tauschen (Pfad zur metadata.json), mit --nr und --durch.")
    p.add_argument("--nr", type=int, default=None, help="Nummer des Clips (ab 1) fuer --tauschen.")
    p.add_argument("--durch", default=None, help="Neuer Clip (Pfad) fuer --tauschen.")
    a = p.parse_args(argv)

    if a.tauschen:
        if not (a.nr and a.durch):
            p.error("--tauschen braucht --nr und --durch")
        res = tauschen(a.tauschen, a.nr, a.durch, state=_pfad(a.state, "REEL_STATE", "~/ReelState"))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    source = _pfad(a.source, "REEL_SOURCE", "~/ReelSource")
    outbox = _pfad(a.outbox, "REEL_OUTBOX", "~/ReelOutbox")
    state = _pfad(a.state, "REEL_STATE", "~/ReelState")
    tag = date.fromisoformat(a.datum) if a.datum else None

    if a.nur_falls_fehlt and nacht_reel_vorhanden(tag or date.today()):   # N3: der MACO470 war schon da
        print(json.dumps({"ok": True, "uebersprungen": True, "grund": "Nachtlauf-Reel vom MACO470 vorhanden"},
                         ensure_ascii=False))
        return 0
    clip_texte_nachts(source, state, os.environ)          # C5: stetig neue Clips beschreiben (auch bei Bremse)
    if a.einreichen and not (a.spiel or a.thema) and (b := gebremst()):   # nur der automatische Nachtlauf
        print(json.dumps({"ok": True, "uebersprungen": True, "wartet": b.get("wartet")}, ensure_ascii=False))
        return 0
    res = lauf(source=source, outbox=outbox, state=state, tag=tag, ziel_dauer=a.dauer,
               clip_laenge=a.clip_laenge, gemini=a.mit_gemini, transkribieren=a.mit_transkript,
               schnell_index=a.schnell_index, spiel=a.spiel, thema_name=a.thema,
               alle_spiele=alle_spiele_modus(a.spiel, a.alle_spiele, a.ein_spiel, os.environ), min_dauer=a.min_dauer,
               sperre_zentral=a.einreichen or a.probe, probe=a.probe)
    if a.probe:
        a.einreichen = False
    if a.einreichen and res.get("ok"):
        res.update(_einreichen(res, art=None if (a.spiel or a.thema) else "nacht"))
        _melde_qualitaet(res)
    elif a.einreichen:
        _melde_fehlschlag(res)          # Stille ist der zweite Fehler: der naechtliche Lauf muss sich melden
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
