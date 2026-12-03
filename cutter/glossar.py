"""Whisper-Glossar fuer den Cutter (CEO 2026-12-03, Idee aus dem Artikel „The Ultimate Claude Video Editor Map“).

Whisper verhoert Eigennamen (Spieler, Verein, Marke). Das Glossar hilft auf zwei Wegen, beides lokal und ohne KI:
1. **Hinweis vorab:** die Begriffe gehen als Prompt an die Transkription (whisper.cpp `--prompt`, faster-whisper
   `initial_prompt`, Deepgram `keywords`). Das lenkt die Schreibweise, erzwingt aber nichts.
2. **Korrektur danach:** bekannte Hoerfehler werden als ganze Woerter ersetzt (Gross/Klein egal).

Datei: `cutter/glossar.json` (im Repo, nur oeffentliche Namen); eigener Pfad per Env `CUTTER_GLOSSAR`.
Fehlt die Datei oder ist sie kaputt, laeuft die Transkription unveraendert weiter (leeres Glossar).
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

STANDARD = Path(__file__).with_name("glossar.json")
PROMPT_MAX = 600            # Whisper nimmt nur ~224 Token Prompt; laenger wird abgeschnitten -> selbst kuerzen


def laden(pfad: str | Path | None = None) -> dict:
    p = Path(pfad or os.environ.get("CUTTER_GLOSSAR") or STANDARD)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"begriffe": [], "ersetzen": {}}
    begriffe = [str(b).strip() for b in d.get("begriffe") or [] if str(b).strip()]
    ersetzen = {str(k).strip(): str(v) for k, v in (d.get("ersetzen") or {}).items() if str(k).strip()}
    return {"begriffe": list(dict.fromkeys(begriffe)), "ersetzen": ersetzen}


def prompt(g: dict) -> str:
    """Hinweistext fuer Whisper: Begriffe kommagetrennt, auf ganze Begriffe gekuerzt."""
    out = ""
    for b in g.get("begriffe") or []:
        neu = f"{out}, {b}" if out else b
        if len(neu) + 1 > PROMPT_MAX:
            break
        out = neu
    return f"{out}." if out else ""


def korrigieren(text: str, g: dict) -> str:
    """Bekannte Hoerfehler ersetzen -- nur ganze Woerter, laengste Fehlform zuerst."""
    for falsch in sorted(g.get("ersetzen") or {}, key=len, reverse=True):
        muster = r"(?<!\w)" + r"\s+".join(re.escape(t) for t in falsch.split()) + r"(?!\w)"
        text = re.sub(muster, lambda _m, r=g["ersetzen"][falsch]: r, text, flags=re.IGNORECASE)
    return text


def segmente_korrigieren(segmente: list[dict], g: dict) -> list[dict]:
    if not g.get("ersetzen"):
        return segmente
    return [s | {"text": korrigieren(s.get("text", ""), g)} for s in segmente]
