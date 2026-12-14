"""OFC_PORTAL MP10 (CEO-Go 2026-12-01): Loeschfristen aus der Datenschutzerklaerung einhalten (E28, E29).

- **Abgelehnte Antraege:** 3 Monate nach der Ablehnung (`abgelehnt_am`).
- **Ehemalige Mitglieder:** ab 1. Januar des zweiten Jahres nach dem Ende der Mitgliedschaft (Ende 2026 -> faellig ab
  01.01.2028), also „bis zum Ende des folgenden Kalenderjahres“.
- LUNA zeigt, was faellig ist; **geloescht wird nur nach Bestaetigung des CEO** (Loeschen = CEO-Tor), je Person, mit
  Trockenlauf vorab.
- **Wie geloescht wird:** Das Fanclub-Protokoll (`fanclub/log.jsonl`) wird nur angehaengt. Deshalb macht LUNA in **allen**
  Verzeichnis-Eintraegen dieser Person die persoenlichen Felder unkenntlich und schreibt das Protokoll einmal atomar neu
  (unter derselben Sperre wie jeder Schreibvorgang). Mitgliedsnummer, Status, Mitgliedschaft und Daten (seit/bis)
  bleiben, damit Kasse, Beitraege und Statistik stimmen. Dazu die Kopie des Antrags in `ofc_portal_daten/offen/`.
- **Nachrichten (OFC_NACHRICHTEN N4, 2026-12-14):** gespeicherte Mails und Anhaenge der Person werden mit entfernt
  (geteilte Mails nur entkoppelt), siehe `ofc_nachrichten.loeschen_person`.
- **Nicht erfasst** (Belege der Fanclub-Kasse, bewusst): Name auf Eintrittskarten und Ticket-Dateien, Zahlernamen aus
  PayPal-Eingaengen. Backups laufen nach 30 Tagen aus (`deploy/backup-from-nas.sh`).
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timezone
from pathlib import Path

PERSONENFELDER = ("anrede", "vorname", "nachname", "email", "handy", "adresse", "geburtstag", "hsv_nr", "anderer_fanclub",
                  "kommentar", "erz_name", "erz_email", "paypal", "kuendigung_nachricht", "kuendigung_ablehnung_grund",
                  "antrag_hinweis", "naechste_zahlung", "zeile")
GELOESCHT = "(gelöscht)"
ABGELEHNT_MONATE = 3


def _plus_monate(d: date, n: int) -> date:
    m = d.month - 1 + n
    j, m = d.year + m // 12, m % 12 + 1
    tage = (date(j + (m == 12), m % 12 + 1, 1) - date(j, m, 1)).days
    return date(j, m, min(d.day, tage))


def _datum(s) -> date | None:
    try:
        return date.fromisoformat(str(s or "")[:10])
    except ValueError:
        return None


def faellig(st: dict, heute: date | None = None) -> list[dict]:
    heute = heute or date.today()
    out = []
    for p in (st.get("verzeichnis") or {}).values():
        if p.get("geloescht_am"):
            continue
        ab = None
        if p.get("status") == "abgelehnt" and _datum(p.get("abgelehnt_am")):
            ab, grund = _plus_monate(_datum(p["abgelehnt_am"]), ABGELEHNT_MONATE), "abgelehnter Antrag (3 Monate)"
        elif p.get("status") == "archiv" and _datum(p.get("gekuendigt_am")):
            ab, grund = date(_datum(p["gekuendigt_am"]).year + 2, 1, 1), "ehemaliges Mitglied (Ende des Folgejahres)"
        if ab and ab <= heute:
            out.append({"id": p["id"], "nummer": str(p.get("nummer") or ""), "name": f"{p.get('vorname', '')} {p.get('nachname', '')}".strip(),
                        "grund": grund, "faellig_ab": ab.isoformat(), "status": p.get("status")})
    return sorted(out, key=lambda x: x["faellig_ab"])


def _offen_dateien(ordner: Path | None, email: str) -> list[Path]:
    o = (ordner / "offen") if ordner else None
    if not o or not o.is_dir() or not email:
        return []
    out = []
    for f in o.glob("A-*.json"):
        try:
            if json.loads(f.read_text(encoding="utf-8")).get("email_cf") == email.strip().casefold():
                out.append(f)
        except (OSError, ValueError):
            continue
    return out


WUNSCH_STATUS = ("anfrage", "abgelehnt", "archiv")


def vorschau(store, pid: str, *, portal: Path | None = None, heute: date | None = None, auf_wunsch: bool = False) -> dict:
    """Trockenlauf: was wuerde unkenntlich gemacht (nur Zaehlungen und Feldnamen). `auf_wunsch` (CEO 2026-12-02):
    Loeschung auf Bitte der Person -- nur fuer Anfragen, abgelehnte und gekuendigte, nie fuer aktive Mitglieder. Seit
    2026-12-02 auch direkt aus der Mitgliederliste fuer Ausgetretene im Archiv (Grund „vorzeitig geloescht“)."""
    st = store.stand()
    p0 = (st.get("verzeichnis") or {}).get(pid)
    if auf_wunsch and p0 and p0.get("status") in WUNSCH_STATUS and not p0.get("geloescht_am"):
        f = {"id": pid, "nummer": str(p0.get("nummer") or ""), "name": f"{p0.get('vorname', '')} {p0.get('nachname', '')}".strip(),
             "grund": "ehemaliges Mitglied, vorzeitig gelöscht" if p0.get("status") == "archiv" else "auf Wunsch der Person", "faellig_ab": (heute or date.today()).isoformat(), "status": p0.get("status")}
    else:
        f = next((x for x in faellig(st, heute) if x["id"] == pid), None)
    if not f:
        return {"ok": False, "hinweis": "Für diese Person ist (noch) keine Löschung fällig." if not auf_wunsch
                else "Auf Wunsch löschen geht nur bei Anfragen, abgelehnten Anträgen und gekündigten Mitgliedern."}
    ereignisse, felder = 0, set()
    for e in store.eintraege():
        if e.get("typ") == "ofc_verzeichnis" and (e.get("daten") or {}).get("id") == pid:
            hier = {k for k in PERSONENFELDER if (e["daten"].get(k) not in (None, "", GELOESCHT))}
            if hier:
                ereignisse += 1
                felder |= hier
    p = st["verzeichnis"][pid]
    from .ofc_nachrichten import NachrichtenStore, vorschau_person
    return {"ok": True, **f, "ereignisse": ereignisse, "felder": sorted(felder),
            "antrag_kopien": len(_offen_dateien(portal, p.get("email", ""))),
            "nachrichten": vorschau_person(NachrichtenStore(store.dir), pid)}


def loeschen(store, pid: str, *, portal: Path | None = None, heute: date | None = None, von: str = "",
             auf_wunsch: bool = False) -> dict:
    """Nach CEO-Bestaetigung: persoenliche Felder in allen Verzeichnis-Eintraegen der Person unkenntlich machen. Eine
    Anfrage wird dabei als erledigt markiert (Status `abgelehnt`), damit sie aus der Liste der offenen Anfragen faellt."""
    from .ofc_store import _LOCK
    heute = heute or date.today()
    v = vorschau(store, pid, portal=portal, heute=heute, auf_wunsch=auf_wunsch)
    if not v.get("ok"):
        return v
    email = store.stand()["verzeichnis"][pid].get("email", "")
    with _LOCK:
        zeilen = store.pfad.read_text(encoding="utf-8").splitlines()
        neu, n = [], 0
        for z in zeilen:
            if not z.strip():
                continue
            e = json.loads(z)
            d = e.get("daten") or {}
            if e.get("typ") == "ofc_verzeichnis" and d.get("id") == pid:
                for k in PERSONENFELDER:
                    if k in d and d[k] not in (None, ""):
                        d[k] = GELOESCHT if k == "vorname" else ""
                        n += 1
                z = json.dumps(e, ensure_ascii=False)
            neu.append(z)
        stempel = datetime.now(timezone.utc).isoformat(timespec="seconds")
        neu.append(json.dumps({"ts": stempel, "typ": "ofc_verzeichnis", "von": von,
                               "daten": {"id": pid, "vorname": GELOESCHT, "geloescht_am": heute.isoformat()}
                               | ({"status": "abgelehnt", "abgelehnt_am": heute.isoformat()} if v["status"] == "anfrage" else {})},
                              ensure_ascii=False))
        neu.append(json.dumps({"ts": stempel, "typ": "ofc_loeschung", "von": von,
                               "daten": {"id": pid, "nummer": v["nummer"], "grund": v["grund"], "felder": n}}, ensure_ascii=False))
        tmp = store.pfad.with_name(".log.jsonl.loeschen.tmp")
        tmp.write_text("\n".join(neu) + "\n", encoding="utf-8")
        os.replace(tmp, store.pfad)
    kopien = 0
    for f in _offen_dateien(portal, email):
        f.unlink(missing_ok=True)
        kopien += 1
    from .ofc_nachrichten import NachrichtenStore, loeschen_person
    nach = loeschen_person(NachrichtenStore(store.dir), pid)          # OFC_NACHRICHTEN N4
    return {"ok": True, "felder": n, "antrag_kopien": kopien, "nummer": v["nummer"], "nachrichten": nach}
