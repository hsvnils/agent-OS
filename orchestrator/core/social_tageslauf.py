"""SOCIAL_ZAHLEN_NETZ N1 (CEO 2026-12-07): eigener Taktgeber fuer den taeglichen Social-Media-Lauf.

Vorher hing der Lauf an der Buchhaltungs-Schleife und lief nur in der Stunde ab 5 Uhr: war der Bot da kurz aus oder fehlte
die Buchhaltungsdatei, fiel der ganze Tag aus; bei einem Meta-Fehler gab es keinen zweiten Versuch. Jetzt:

- eigener Tagesstatus `meta_zahlen/tageslauf.json` ({datum: {teil: {ok, versuche, zuletzt, fehler}}});
- Teile einzeln: `reichweite` (Wochen-Follower montags, Beitragszahl je Woche), `facebook`, `instagram`, `engagement`,
  `luecken` (N3: 30 Tage auf fehlende Tage pruefen, nachholen, Rest vermerken -- `core/social_luecken.py`);
- ab 5 Uhr; was nicht erledigt ist, wird stuendlich erneut versucht (bis 23 Uhr, hoechstens 8 Versuche je Teil und Tag);
- „erledigt“ heisst: die Zahlen des Tages sind wirklich gesichert (das entscheidet die Aufgabe selbst);
- die Engagement-Rate und der Luecken-Waechter laufen nach jedem Facebook-/Instagram-Versuch und gelten erst als erledigt,
  wenn beide erledigt sind (oder einer aufgegeben wurde);
- aufgegebene Teile meldet der Aufrufer einmal je Tag (`aufgegeben`).

Nur Ablaufsteuerung -- die eigentlichen Abrufe uebergibt der Bot als Funktionen (testbar ohne Meta).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

TEILE = ("reichweite", "facebook", "instagram", "youtube", "twitch", "tiktok", "engagement", "luecken")   # N6c YouTube, N7 Twitch, N6e TikTok
NACH_QUELLEN = ("engagement", "luecken")   # laufen erst, wenn Facebook und Instagram fertig sind (N3: Luecken zuletzt)
START_STUNDE, LETZTE_STUNDE = 5, 23
MAX_VERSUCHE = 8
ABSTAND_MINUTEN = 55                     # „stuendlich“ mit Spiel fuer den 5-Minuten-Takt der Bot-Schleife
AUFBEWAHREN_TAGE = 60


class Tagesstatus:
    def __init__(self, pfad: Path | str):
        self.pfad = Path(pfad)
        try:
            self.st = json.loads(self.pfad.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.st = {}

    def teil(self, datum: str, teil: str) -> dict:
        return (self.st.get(datum) or {}).get(teil) or {}

    def ergebnis(self, datum: str, teil: str, ok: bool, fehler: str, jetzt: datetime) -> None:
        x = self.st.setdefault(datum, {}).setdefault(teil, {"versuche": 0})
        x["versuche"] = x.get("versuche", 0) + 1
        x["zuletzt"] = jetzt.replace(tzinfo=None).isoformat(timespec="minutes")
        x["ok"] = bool(ok)
        x["fehler"] = "" if ok else str(fehler or "unbekannt")[:200]
        if ok and fehler:                               # erledigt mit Hinweis, z. B. „nicht eingerichtet“ (N6c)
            x["hinweis"] = str(fehler)[:200]
        else:
            x.pop("hinweis", None)

    def warten(self, datum: str, teil: str, grund: str, jetzt: datetime) -> None:
        """Gelaufen, aber noch nicht fertig, weil ein anderer Teil fehlt -- zaehlt nicht als Versuch."""
        x = self.st.setdefault(datum, {}).setdefault(teil, {"versuche": 0})
        x["zuletzt"], x["ok"], x["fehler"] = jetzt.replace(tzinfo=None).isoformat(timespec="minutes"), False, grund

    def speichern(self, heute: str) -> None:
        grenze = (datetime.fromisoformat(heute) - timedelta(days=AUFBEWAHREN_TAGE)).date().isoformat()
        self.st = {d: v for d, v in self.st.items() if d >= grenze}
        try:
            self.pfad.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.pfad.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.st, ensure_ascii=False, sort_keys=True, indent=1), encoding="utf-8")
            tmp.replace(self.pfad)
        except OSError:
            pass


NICHT_EINGERICHTET = "nicht eingerichtet"


def neu_einrichten(status: Tagesstatus, datum: str, teil: str) -> bool:
    """N6c: Ein Teil, der heute nur mangels Zugang „erledigt“ war, laeuft erneut, sobald der Zugang da ist (z. B. YouTube
    direkt nach der Zustimmung statt erst am naechsten Morgen). -> True, wenn zurueckgesetzt."""
    if status.teil(datum, teil).get("hinweis") == NICHT_EINGERICHTET:
        (status.st.get(datum) or {}).pop(teil, None)
        return True
    return False


def _aufgegeben(x: dict) -> bool:
    return not x.get("ok") and x.get("versuche", 0) >= MAX_VERSUCHE


def faellige_teile(status: Tagesstatus, jetzt: datetime) -> list[str]:
    """Teile, die jetzt (wieder) laufen sollen."""
    if not START_STUNDE <= jetzt.hour <= LETZTE_STUNDE:
        return []
    datum, out = jetzt.date().isoformat(), []
    naiv = jetzt.replace(tzinfo=None)
    for t in TEILE:
        x = status.teil(datum, t)
        if x.get("ok") or x.get("versuche", 0) >= MAX_VERSUCHE:
            continue
        if x.get("zuletzt"):
            try:
                if (naiv - datetime.fromisoformat(x["zuletzt"])).total_seconds() < ABSTAND_MINUTEN * 60:
                    continue
            except ValueError:
                pass
        out.append(t)
    return out


def tageslauf(status: Tagesstatus, jetzt: datetime, aufgaben: dict) -> dict:
    """Faellige Teile ausfuehren. `aufgaben[teil]()` -> (ok, fehlertext). -> {teil: (ok, fehler)} der gelaufenen Teile."""
    datum, gelaufen = jetzt.date().isoformat(), {}
    faellig = faellige_teile(status, jetzt)
    for t in faellig:
        if t in NACH_QUELLEN:
            continue
        try:
            ok, fehler = aufgaben[t]()
        except Exception as exc:                        # ein Teil darf die anderen nicht aufhalten
            ok, fehler = False, exc.__class__.__name__
        status.ergebnis(datum, t, ok, fehler, jetzt)
        gelaufen[t] = (bool(ok), fehler)
    fb, ig = status.teil(datum, "facebook"), status.teil(datum, "instagram")
    quellen_fertig = all(x.get("ok") or _aufgegeben(x) for x in (fb, ig))
    for t in NACH_QUELLEN:
        if status.teil(datum, t).get("ok") or not ("facebook" in gelaufen or "instagram" in gelaufen or t in faellig):
            continue
        if t == "luecken" and not quellen_fertig:       # erst pruefen, wenn der Tag selbst gesichert ist
            status.warten(datum, t, "wartet auf Facebook/Instagram", jetzt)
            gelaufen[t] = (False, "wartet auf Facebook/Instagram")
            continue
        try:
            ok, fehler = aufgaben[t]()
        except Exception as exc:
            ok, fehler = False, exc.__class__.__name__
        if ok and not quellen_fertig:                   # gerechnet, aber Facebook/Instagram folgen noch -> spaeter neu
            status.warten(datum, t, "wartet auf Facebook/Instagram", jetzt)
            gelaufen[t] = (False, "wartet auf Facebook/Instagram")
        else:
            status.ergebnis(datum, t, ok, fehler, jetzt)
            gelaufen[t] = (bool(ok), fehler)
    return gelaufen


def aufgegeben(status: Tagesstatus, datum: str) -> list[str]:
    """Teile, die heute endgueltig nicht gesichert werden konnten und noch nicht gemeldet sind (markiert sie als gemeldet)."""
    out = []
    for t in TEILE:
        x = status.teil(datum, t)
        if _aufgegeben(x) and not x.get("gemeldet"):
            x["gemeldet"] = True
            out.append(t)
    return out
