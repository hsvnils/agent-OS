"""OFC_BEITRAGSLAUF B6 (CEO 2026-12-09): Benachrichtigung an das Mitglied, wenn der CEO die Mitgliedschaft aendert.

- Nach dem Speichern im Verzeichnis (Feld `mitgliedschaft` geaendert) zeigt LUNA-OS sofort eine Vorschau; gesendet wird
  nur per Klick auf „Senden“ (nie automatisch).
- Feste Vorlage, keine KI. Absender moin@hsvinside.de. Wechsel auf Gold/Foerder nennt den offenen Beitrag des
  Beitragsjahres mit Verwendungszweck „<Jahr>-<Nummer>“; Wechsel auf Standard bestaetigt: kein Beitrag mehr.
- Nicht an Gekuendigte (Archiv), Anfragen oder ohne Adresse. Je Aenderung hoechstens einmal (erneut nur bewusst).
  Gemeinsame Grenze von 30 OFC-Mails je Stunde. Protokoll `ofc_mail` art `mitgliedschaft` ohne Mailtext.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from . import ofc_beitraege as ob
from .ofc_versand import ABSENDER_NAME, LIMIT_STUNDE, PAYPAL, _euro, _letzte_stunde, maskiert

NAME = {"gold": "Gold", "standard": "Standard", "foerder": "Förder", "": "ohne Angabe"}
MAIL_ART = "mitgliedschaft"


def beitragsjahr(heute: date | None = None) -> int:
    """Ab November zaehlt schon das kommende Jahr (wie die Beitragsseite)."""
    heute = heute or date.today()
    return heute.year + (1 if heute.month >= 11 else 0)


def wechsel(store, pid: str) -> dict:
    """Letzter Wechsel der Mitgliedschaft aus dem Verlauf: {alt, neu, seq} (seq = Position des Ereignisses)."""
    werte = []
    for i, e in enumerate(store.eintraege()):
        d = e.get("daten") or {}
        if e.get("typ") == "ofc_verzeichnis" and d.get("id") == pid and "mitgliedschaft" in d:
            wert = str(d.get("mitgliedschaft") or "")
            if not werte or werte[-1][1] != wert:                   # gleicher Wert erneut gespeichert -> kein Wechsel
                werte.append((i, wert))
    if len(werte) < 2:
        return {}
    return {"alt": werte[-2][1], "neu": werte[-1][1], "seq": werte[-1][0]}


def text(p: dict, w: dict, offen_cent: int, jahr: int) -> tuple[str, str]:
    vorname = (p.get("vorname") or "").strip()
    alt, neu, nr = NAME.get(w["alt"], w["alt"]), NAME.get(w["neu"], w["neu"]), str(p.get("nummer") or "")
    if w["neu"] == "standard":
        betreff = "HSVInside: deine Mitgliedschaft ist jetzt Standard"
        t = (f"Moin {vorname},\n\n".replace(" ,", ",")
             + f"deine Mitgliedschaft bei HSVInside ist ab sofort eine kostenfreie Standard-Mitgliedschaft (vorher {alt}). "
             + f"Für dich fällt damit kein Jahresbeitrag mehr an. Du bleibst Mitglied mit deiner Mitgliedsnummer {nr}.\n\n"
             + (f"Möchtest du später wieder {alt}-Mitglied werden, melde dich einfach unter {PAYPAL}.\n\n" if w["alt"] in ("gold", "foerder") else "")
             + "Dein HSVInside-Vorstand\n")
        return betreff, t
    betreff = f"HSVInside: deine Mitgliedschaft ist jetzt {neu}"
    zahlung = (f"Dein Beitrag für {jahr} beträgt {_euro(offen_cent)}. Bitte zahle ihn innerhalb von 14 Tagen per PayPal an "
               f"{PAYPAL} mit dem Verwendungszweck {jahr}-{nr.zfill(4)}.\n\n") if offen_cent > 0 else ""
    t = (f"Moin {vorname},\n\n".replace(" ,", ",")
         + f"deine Mitgliedschaft bei HSVInside ist ab sofort eine {neu}-Mitgliedschaft (vorher {alt}). Schön, dass du dabei bist!\n\n"
         + zahlung
         + f"Bei Fragen erreichst du uns unter {PAYPAL}.\n\n"
         + "Dein HSVInside-Vorstand\n")
    return betreff, t


def _gesendet(st: dict, pid: str, seq: int) -> str:
    return max((m.get("ts", "") for m in (st.get("mails") or {}).values() if m.get("art") == MAIL_ART and m.get("pid") == pid
                and m.get("wechsel_seq") == seq and m.get("status") == "gesendet" and not m.get("test")), default="")


def vorschau(store, pid: str, daten: dict | None, *, heute: date | None = None) -> dict:
    """Vorschau der Mail zum letzten Wechsel -- sendet nichts."""
    st = store.stand()
    p = (st.get("verzeichnis") or {}).get(pid)
    if not p:
        return {"ok": False, "hinweis": "Eintrag nicht gefunden."}
    w = wechsel(store, pid)
    if not w:
        return {"ok": False, "hinweis": "Keine Änderung der Mitgliedschaft gefunden."}
    if p.get("status") != "mitglied":
        return {"ok": False, "hinweis": "Nur an aktive Mitglieder (nicht an Archiv oder Anfragen)."}
    adresse = (p.get("email") or "").strip()
    if "@" not in adresse:
        return {"ok": False, "hinweis": "Keine E-Mail-Adresse eingetragen."}
    jahr = beitragsjahr(heute)
    offen = ob.offene_beitraege(st, daten, jahr).get(f"{p.get('nummer')}|{jahr}", 0) if daten and w["neu"] != "standard" else 0
    betreff, t = text(p, w, offen, jahr)
    return {"ok": True, "pid": pid, "alt": w["alt"], "neu": w["neu"], "an": maskiert(adresse), "betreff": betreff, "text": t,
            "gesendet_am": _gesendet(st, pid, w["seq"]), "seq": w["seq"]}


def senden(store, postfach, pid: str, daten: dict | None, *, erneut: bool = False, von: str = "",
           jetzt: datetime | None = None, heute: date | None = None) -> dict:
    v = vorschau(store, pid, daten, heute=heute)
    if not v["ok"]:
        return v
    if v["gesendet_am"] and not erneut:
        return {"ok": False, "hinweis": f"Zu dieser Änderung schon am {v['gesendet_am'][:10]} gesendet."}
    st = store.stand()
    if _letzte_stunde(st, jetzt or datetime.now(timezone.utc)) >= LIMIT_STUNDE:
        return {"ok": False, "hinweis": f"Höchstens {LIMIT_STUNDE} Mails je Stunde – bitte später weiter."}
    p = st["verzeichnis"][pid]
    an = (p.get("email") or "").strip()
    r = postfach.mail_senden(an, v["betreff"], v["text"], bestaetigt=True, absender_name=ABSENDER_NAME, ofc_freigabe=True)
    store.erfassen("ofc_mail", {"id": "M-" + uuid.uuid4().hex[:10], "art": MAIL_ART, "pid": pid, "nummer": str(p.get("nummer") or ""),
                                "alt": v["alt"], "neu": v["neu"], "wechsel_seq": v["seq"], "an": maskiert(an), "test": False,
                                "status": "gesendet" if r.get("ok") else "fehler", "message_id": r.get("message_id", ""),
                                "hinweis": "" if r.get("ok") else str(r.get("hinweis", ""))[:200]}, von=von)
    return {"ok": bool(r.get("ok")), "an": maskiert(an), "hinweis": "" if r.get("ok") else (r.get("hinweis") or "Senden fehlgeschlagen.")}
