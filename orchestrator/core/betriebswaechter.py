"""Betriebs-Monitoring Ende-zu-Ende (BETRIEB_ROADMAP Etappe 3, CEO-Go 2026-09-29).

Die Betriebswacht (`core/betriebswacht.py`) laeuft **im** Bot auf der NAS -- faellt die NAS oder der Bot aus, schweigt
sie mit. Dieser Waechter prueft deshalb **von aussen** (MACO470, `deploy/luna_waechter.py`, alle 15 Minuten):

  1. **LUNA-OS erreichbar** -- `GET /api/betrieb/status` auf der NAS antwortet.
  2. **Bot lebt**           -- der Bot schreibt im 15-Minuten-Abruf einen Herzschlag (`herzschlag_schreiben`).
  3. **Zustellung**         -- keine Telegram-Meldung haengt laenger als 30 Minuten in der Outbox
                               (`notifications/log.jsonl`: `queued` ohne `sent`; Lehre „erzeugt ist nicht angekommen“).
  4. **Backup**             -- der naechtliche `luna-backup.service` auf dem MACO470 lief erfolgreich (< 26 h).
  5. **Social-Zahlen**      -- der Social-Lauf im Bot hat Facebook und Instagram vor weniger als 26 h gesichert
                               (`meta_zahlen/tageslauf.json`, SOCIAL_ZAHLEN_NETZ N3).
  6. **Story-Lauf**         -- der stuendliche Story-Lauf hat sich vor weniger als 3 h gemeldet
                               (`meta_zahlen/stories_lauf.json`, SOCIAL_ZAHLEN_NETZ N4).
  7. **Clip-Laufwerk**      -- `/mnt/nas-clips` (NAS-Clip-Archiv fuer den Nachtlauf) ist eingehaengt und antwortet in
                               15 s (BF-127, CEO 2026-12-09); geprueft in einem eigenen Prozess, damit der Waechter nie haengt.

Gemeldet wird **direkt per Telegram vom MACO470** (zweiter Weg, unabhaengig von der NAS), nur bei Aenderungen: ein Befund
muss zwei Laeufe in Folge bestehen (kein Alarm beim Container-Neustart), dann eine Meldung; bleibt er, eine Erinnerung
je 24 h; ist er weg, „wieder in Ordnung“. Regelbasiert, kein LLM, keine Kosten.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta
from pathlib import Path

BOT_STUMM_MIN = 45          # drei verpasste 15-Minuten-Abrufe
ZUSTELLUNG_MIN = 30         # aelteste unzugestellte Meldung
BACKUP_STUNDEN = 26         # naechtlicher Lauf 03:20 + Puffer
SOCIAL_STUNDEN = 26         # SOCIAL_ZAHLEN_NETZ N3: Social-Lauf ab 05:00 + Puffer
STORIES_STUNDEN = 3         # SOCIAL_ZAHLEN_NETZ N4: Story-Lauf stuendlich -> drei verpasste Laeufe
ERINNERN_STUNDEN = 24

# Nutzersichtbar (Telegram) -> echte Umlaute; eigener Text fuer die Entwarnung (CEO-Hinweis 2026-09-29)
TEXTE = {
    "luna_os": "LUNA-OS auf der NAS ist nicht erreichbar (Container luna-os oder die NAS selbst).",
    "bot_stumm": "Der Telegram-Bot auf der NAS meldet sich nicht mehr (kein Herzschlag).",
    "zustellung": "Telegram-Meldungen werden nicht zugestellt (sie hängen in der Warteschlange).",
    "backup": "Das nächtliche Backup auf dem MACO470 ist ausgefallen oder fehlgeschlagen.",
    "social": "Die Social-Media-Zahlen wurden seit über 26 Stunden nicht gesichert (Social-Lauf im Bot).",
    "stories": "Der stündliche Story-Lauf hat sich seit über 3 Stunden nicht gemeldet (Instagram-Stories werden nicht gesichert).",
    "laufwerk": "Das Clip-Laufwerk /mnt/nas-clips auf dem MACO470 hängt oder fehlt – der nächtliche Reel-Schnitt ist gefährdet. "
                "Abhilfe: MACO470 neu starten.",
}
OK_TEXTE = {
    "luna_os": "LUNA-OS auf der NAS ist wieder erreichbar.",
    "bot_stumm": "Der Telegram-Bot auf der NAS meldet sich wieder.",
    "zustellung": "Telegram-Meldungen werden wieder zugestellt.",
    "backup": "Das Backup auf dem MACO470 ist wieder gelaufen.",
    "social": "Die Social-Media-Zahlen werden wieder gesichert.",
    "stories": "Der Story-Lauf meldet sich wieder.",
    "laufwerk": "Das Clip-Laufwerk /mnt/nas-clips antwortet wieder.",
}
LAUFWERK = "/mnt/nas-clips"
LAUFWERK_SEKUNDEN = 15


# -- NAS-Seite: Herzschlag (Bot) und Status (LUNA-OS) ----------------------------------------------------------------

def herzschlag_schreiben(pfad: Path, jetzt: float | None = None) -> None:
    """Vom Bot im 15-Minuten-Abruf: Zeitpunkt als Epoche (zeitzonenfrei) atomar schreiben."""
    pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp = pfad.with_suffix(".tmp")
    tmp.write_text(json.dumps({"ts": jetzt if jetzt is not None else time.time()}), encoding="utf-8")
    tmp.replace(pfad)


BRIEFING_STUNDE = 8           # Morgen-Briefing (deutsche Zeit); Briefing-Meldungen zaehlen erst ab dann als offen


def _naechstes_briefing(ts: str) -> str:
    """BF-52: Zeitstempel (Uhr des Containers, ohne Zone) -> naechstes Morgen-Briefing ab diesem Moment, wieder als
    Container-Ortszeit ohne Zone. So zaehlt eine nachts eingereihte Briefing-Meldung erst ab 08:00 als „haengend“."""
    from datetime import timedelta
    from zoneinfo import ZoneInfo
    try:
        t = datetime.fromisoformat(ts).astimezone()              # naive = Ortszeit des Prozesses (Container: UTC)
    except ValueError:
        return ts
    berlin = t.astimezone(ZoneInfo("Europe/Berlin"))
    b = berlin.replace(hour=BRIEFING_STUNDE, minute=0, second=0, microsecond=0)
    if b < berlin:
        b += timedelta(days=1)
    return b.astimezone(t.tzinfo).replace(tzinfo=None).isoformat(timespec="seconds")


def social_alter_h(tageslauf: Path, jetzt: float) -> float | None:
    """SOCIAL_ZAHLEN_NETZ N3: Stunden seit dem letzten Erfolg von Facebook UND Instagram -- je Quelle der juengste Erfolg,
    davon zaehlt der aeltere (beide muessen frisch sein). `zuletzt` ist deutsche Zeit ohne Zone. None = keine Datei oder
    noch nie beide erfolgreich (dann kein Alarm)."""
    from zoneinfo import ZoneInfo
    try:
        st = json.loads(tageslauf.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    juengste = {}
    for tag in st.values():
        for teil in ("facebook", "instagram"):
            x = (tag or {}).get(teil) or {}
            if x.get("ok") and x.get("zuletzt"):
                juengste[teil] = max(juengste.get(teil, ""), str(x["zuletzt"]))
    if len(juengste) < 2:
        return None
    try:
        letzter = datetime.fromisoformat(min(juengste.values())).replace(tzinfo=ZoneInfo("Europe/Berlin"))
    except ValueError:
        return None
    return round((jetzt - letzter.timestamp()) / 3600, 1)


def stories_alter_h(stories_lauf: Path, jetzt: float) -> float | None:
    """SOCIAL_ZAHLEN_NETZ N4: Stunden seit dem letzten Lebenszeichen des Story-Laufs (`ts` = Epoche). None = unbekannt."""
    try:
        return round((jetzt - float(json.loads(stories_lauf.read_text(encoding="utf-8"))["ts"])) / 3600, 1)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def status(herzschlag: Path, notifications_log: Path, *, jetzt: float | None = None,
           tageslauf: Path | None = None, stories_lauf: Path | None = None) -> dict:
    """Fuer `GET /api/betrieb/status`: Alter des Bot-Herzschlags und der aeltesten unzugestellten Meldung (Minuten),
    dazu das Alter der Social-Zahlen in Stunden (N3)."""
    jetzt = jetzt if jetzt is not None else time.time()
    try:
        bot_min = round((jetzt - float(json.loads(herzschlag.read_text(encoding="utf-8"))["ts"])) / 60, 1)
    except (OSError, ValueError, KeyError, TypeError):
        bot_min = None
    queued, sent = {}, set()
    try:
        for zeile in notifications_log.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(zeile)
            except ValueError:
                continue
            if e.get("typ") == "queued":
                ts = e.get("ts", "")
                if e.get("nach_briefing") and ts:          # BF-52: wartet absichtlich aufs Morgen-Briefing
                    ts = _naechstes_briefing(ts)
                queued[e.get("id")] = ts
            elif e.get("typ") == "sent":
                sent.add(e.get("id"))
    except OSError:
        pass
    jetzt_iso = datetime.fromtimestamp(jetzt).isoformat(timespec="seconds")
    offen = [ts for nid, ts in queued.items() if nid not in sent and ts and ts <= jetzt_iso]   # Briefing-Meldungen erst ab 08:00
    aelteste = None
    if offen:                                   # ts ohne Zeitzone = Uhr des Containers -> gegen dieselbe Uhr rechnen
        try:
            aelteste = round((datetime.fromtimestamp(jetzt) - datetime.fromisoformat(min(offen))).total_seconds() / 60, 1)
        except ValueError:
            aelteste = None
    return {"bot_alter_min": bot_min, "unzugestellt": len(offen), "aelteste_unzugestellt_min": aelteste,
            "social_alter_h": social_alter_h(tageslauf, jetzt) if tageslauf is not None else None,
            "stories_alter_h": stories_alter_h(stories_lauf, jetzt) if stories_lauf is not None else None}


# -- MACO470-Seite: pruefen und melden -------------------------------------------------------------------------------

def befunde(nas: dict | None, backup: dict | None, laufwerk: dict | None = None) -> list[str]:
    """`nas` = Antwort von /api/betrieb/status (None = nicht erreichbar); `backup` = {ok, alter_h} (None = unbekannt);
    `laufwerk` = {eingehaengt, lesbar} (None = nicht geprueft)."""
    out = []
    if nas is None:
        out.append("luna_os")
    else:
        if nas.get("bot_alter_min") is None or nas["bot_alter_min"] > BOT_STUMM_MIN:
            out.append("bot_stumm")
        if (nas.get("aelteste_unzugestellt_min") or 0) > ZUSTELLUNG_MIN:
            out.append("zustellung")
        if (nas.get("social_alter_h") or 0) > SOCIAL_STUNDEN:          # None = unbekannt -> kein Fehlalarm
            out.append("social")
        if (nas.get("stories_alter_h") or 0) > STORIES_STUNDEN:        # None = unbekannt -> kein Fehlalarm
            out.append("stories")
    if backup is not None and (not backup.get("ok") or (backup.get("alter_h") or 0) > BACKUP_STUNDEN):
        out.append("backup")
    if laufwerk is not None and not (laufwerk.get("eingehaengt") and laufwerk.get("lesbar")):
        out.append("laufwerk")
    return out


def eingehaengt(pfad: str, mounts_text: str) -> bool:
    """Steht `pfad` in /proc/mounts? (Liest nur die Tabelle, beruehrt das Laufwerk nicht.)"""
    return any(len(z.split()) > 1 and z.split()[1] == pfad for z in mounts_text.splitlines())


def laufwerk_status(pfad: str = LAUFWERK, *, sekunden: float = LAUFWERK_SEKUNDEN, mounts: str | None = None, popen=None) -> dict:
    """BF-127: ist das Laufwerk eingehaengt und antwortet `ls` innerhalb der Frist? Eigener Prozess; haengt er, wird er
    abgebrochen und **nicht** abgewartet (ein haengender CIFS-Zugriff liesse sonst den Waechter selbst haengen)."""
    import subprocess
    if mounts is None:
        try:
            mounts = Path("/proc/mounts").read_text(encoding="utf-8")
        except OSError:
            mounts = ""
    if not eingehaengt(pfad, mounts):
        return {"eingehaengt": False, "lesbar": False}
    p = (popen or subprocess.Popen)(["ls", pfad], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        rc = p.wait(timeout=sekunden)
    except subprocess.TimeoutExpired:
        try:
            p.kill()
        except Exception:
            pass
        return {"eingehaengt": True, "lesbar": False, "haengt": True}
    inhalt = (p.stdout.read() if p.stdout else b"").strip()
    return {"eingehaengt": True, "lesbar": rc == 0 and bool(inhalt)}


def entscheiden(aktuell: list[str], zustand: dict, jetzt: datetime) -> tuple[list[str], dict]:
    """-> (zu sendende Meldungen, neuer Zustand). Zustand: {schluessel: {"seit", "laeufe", "gemeldet"}}."""
    neu, meldungen = {}, []
    for k in aktuell:
        z = dict(zustand.get(k) or {"seit": jetzt.isoformat(timespec="minutes"), "laeufe": 0, "gemeldet": ""})
        z["laeufe"] = int(z.get("laeufe", 0)) + 1
        if z["laeufe"] >= 2:
            letzte = datetime.fromisoformat(z["gemeldet"]) if z.get("gemeldet") else None
            if letzte is None:
                meldungen.append(f"⚠️ {TEXTE[k]} (seit {datetime.fromisoformat(z['seit']).strftime('%d.%m. %H:%M')})")
                z["gemeldet"] = jetzt.isoformat(timespec="minutes")
            elif jetzt - letzte >= timedelta(hours=ERINNERN_STUNDEN):
                meldungen.append(f"⏰ Weiterhin: {TEXTE[k]} (seit {datetime.fromisoformat(z['seit']).strftime('%d.%m. %H:%M')})")
                z["gemeldet"] = jetzt.isoformat(timespec="minutes")
        neu[k] = z
    for k, z in zustand.items():
        if k not in neu and z.get("gemeldet"):
            meldungen.append(f"✅ Wieder in Ordnung: {OK_TEXTE.get(k, k)}")
    return meldungen, neu


def backup_info(systemctl_ausgabe: str, jetzt: datetime) -> dict | None:
    """Aus `systemctl show luna-backup.service -p Result -p ExecMainExitTimestamp` (+ `luna-backup.timer -p LastTriggerUSec`):
    {ok, alter_h} oder None. BF-128: Nach einem Neustart des MACO470 ist ExecMainExitTimestamp leer -- dann zaehlt der
    letzte Lauf des Zeitplans (bleibt ueber Neustarts erhalten, `Persistent=yes`), sonst Fehlalarm „Backup ausgefallen“."""
    felder = dict(z.split("=", 1) for z in systemctl_ausgabe.splitlines() if "=" in z)
    ergebnis, ende = felder.get("Result", ""), felder.get("ExecMainExitTimestamp", "").strip()
    if (not ende or ende == "n/a") and ergebnis == "success":
        ende = felder.get("LastTriggerUSec", "").strip()
    if not ergebnis:
        return None
    if not ende or ende == "n/a":
        return {"ok": False, "alter_h": None}
    try:                                         # z. B. "Tue 2026-09-29 03:20:42 CEST"
        zeit = datetime.strptime(" ".join(ende.split()[1:3]), "%Y-%m-%d %H:%M:%S")
    except (ValueError, IndexError):
        return None
    return {"ok": ergebnis == "success", "alter_h": round((jetzt - zeit).total_seconds() / 3600, 1)}
