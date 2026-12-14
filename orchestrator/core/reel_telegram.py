"""Reel-Freigabe per Telegram (CEO 2026-12-03: „Sende mir das Video auch immer per Telegram und frage mich dort
mit Buttons, ob ich freigeben will oder nicht“).

Der Bot (einziger Telegram-Poller) bietet jedes neu eingereichte Reel als Video mit zwei Knoepfen an:
„✅ Freigeben“ (`rel:<id>:ja`) und „❌ Ablehnen“ (`rel:<id>:nein`). Freigeben laeuft wie in LUNA-OS: Status
`freigegeben`, danach Facebook-Upload (`reel_posten.posten`). Posten bleibt CEO-Tor -- es passiert nur nach dem Klick.
Die LUNA-OS-App Reels bleibt daneben gueltig; wer zuerst entscheidet, gilt.

Nur Reels, die hoechstens `FRISCH_STUNDEN` alt sind, werden angeboten (beim Einfuehren kein Schwall alter Reels).
Je Reel hoechstens `MAX_VERSUCHE` Sendeversuche; Ereignisse `telegram` im Reel-Log.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

FRISCH_STUNDEN = 36
SENDEN_AB_STUNDE = 9          # CEO 2026-12-14: Reels aus dem Nachtlauf erst ab 9 Uhr (Berlin) per Telegram, nicht um 3 Uhr
MAX_VERSUCHE = 3


def _stunde() -> int:
    return datetime.now(ZoneInfo("Europe/Berlin")).hour


def offene(store, jetzt: datetime | None = None) -> list[dict]:
    """Wartende Reels, die noch nicht per Telegram angeboten wurden (juengste zuletzt). Vor `SENDEN_AB_STUNDE` (Berlin)
    keine -- sie warten und gehen ab 9 Uhr raus (FRISCH_STUNDEN deckt die Nacht ab)."""
    if (jetzt.hour if jetzt else _stunde()) < SENDEN_AB_STUNDE:
        return []
    jetzt = jetzt or datetime.now()
    grenze = (jetzt - timedelta(hours=FRISCH_STUNDEN)).isoformat(timespec="seconds")
    versuche: dict[str, int] = {}
    erledigt: set[str] = set()
    for ev in store._events():
        if ev.get("typ") == "telegram":
            if ev.get("ok"):
                erledigt.add(ev.get("id"))
            else:
                versuche[ev.get("id")] = versuche.get(ev.get("id"), 0) + 1
    out = [r for r in store._falten().values()
           if r.get("status") == "wartet" and (r.get("eingereicht") or "") >= grenze
           and r["id"] not in erledigt and versuche.get(r["id"], 0) < MAX_VERSUCHE
           and r.get("video") and Path(r["video"]).exists()]
    return sorted(out, key=lambda r: r.get("eingereicht") or "")


def text(r: dict) -> str:
    dauer = r.get("dauer_sek")
    kopf = f"🎬 Neues Reel ({r.get('thema') or 'Auto'}" + (f", {float(dauer):.0f} s" if dauer else "") + ")"
    spiele = [s for s in (r.get("spiele") or []) if s and s != "?"]
    zeilen = [kopf]
    if spiele:
        zeilen.append("Spiele: " + ", ".join(spiele))
    zeilen += ["", "Posting-Text:", r.get("caption") or "(leer)", "", "Freigeben = wird auf Facebook gepostet."]
    return "\n".join(zeilen)


def knoepfe(rid: str) -> dict:
    return {"inline_keyboard": [[{"text": "✅ Freigeben", "callback_data": f"rel:{rid}:ja"},
                                 {"text": "❌ Ablehnen", "callback_data": f"rel:{rid}:nein"}]]}


def video_felder(reply_markup: dict, dauer: float | None = None) -> dict:
    """Zusatzfelder fuer sendVideo. Cutter-Ausgabe ist immer 1080x1920; ohne Masse zerrt die App das Bild (BF-94).
    Gesendet wird ueber die bestehende Telegram-Schnittstelle des Bots (`_send_document`), keine eigene."""
    f = {"supports_streaming": "true", "width": "1080", "height": "1920", "reply_markup": json.dumps(reply_markup)}
    if dauer:
        f["duration"] = str(max(1, round(float(dauer))))
    return f


BOGEN_TEXT = "🧩 Kontaktbogen: alle Schnitte auf einen Blick (je Schnitt: kurz davor, auf dem Schnitt, kurz danach)."


def anbieten(store, token: str, chat_id: str, *, senden, jetzt: datetime | None = None, bild_senden=None) -> list[str]:
    """Alle offenen Reels anbieten. -> IDs der erfolgreich gesendeten. Wirft nie. `bild_senden` (W3): schickt nach dem
    Video den Kontaktbogen hinterher (best-effort, eigenes Ereignis `telegram_bogen`)."""
    gesendet = []
    for r in offene(store, jetzt):
        try:
            res = senden(token, chat_id, Path(r["video"]), text(r), knoepfe(r["id"]), r.get("dauer_sek"))
        except Exception as exc:
            res = {"ok": False, "description": str(exc)[:200]}
        ok = bool(res.get("ok"))
        store._append({"typ": "telegram", "id": r["id"], "ok": ok,
                       **({"message_id": ((res.get("result") or {}).get("message_id"))} if ok else
                          {"fehler": str(res.get("description") or "unbekannt")[:200]})})
        if ok:
            gesendet.append(r["id"])
            bogen = r.get("kontaktbogen")
            if bild_senden and bogen and Path(bogen).exists():
                try:
                    rb = bild_senden(token, chat_id, Path(bogen), BOGEN_TEXT)
                except Exception as exc:
                    rb = {"ok": False, "description": str(exc)[:200]}
                store._append({"typ": "telegram_bogen", "id": r["id"], "ok": bool(rb.get("ok")),
                               **({} if rb.get("ok") else {"fehler": str(rb.get("description") or "unbekannt")[:200]})})
    return gesendet


def knopf(store, rid: str, aktion: str) -> tuple[str, bool]:
    """Klick auswerten. -> (Antworttext, jetzt posten?). Nur wartende Reels lassen sich entscheiden."""
    r = store.holen(rid)
    if not r:
        return "Reel nicht gefunden.", False
    if r.get("status") != "wartet":
        return f"Schon entschieden: {r.get('status')}.", False
    if aktion == "ja":
        store.status_setzen(rid, "freigegeben", quelle="Telegram")
        return "✅ Freigegeben – wird jetzt auf Facebook gepostet.", True
    if aktion == "nein":
        store.status_setzen(rid, "abgelehnt", quelle="Telegram")
        return "❌ Abgelehnt – wird nicht gepostet.", False
    return "Unbekannte Aktion.", False
