"""OFC_PORTAL MP1 (CEO-Go 2026-11-30, E6-E8 wie empfohlen): Ticket an eine andere Person uebertragen -- nur in LUNA-OS durch
den CEO, mit Pflicht-Grund und Verlauf. Umgeschrieben wird nur in unserem System (E8: nicht bei Eventim/HSV).

- **bezahlt:** bleibt bezahlt; die neue Person zahlt privat an die alte. Kasse, PayPal-Zuordnung und Eingaenge bleiben
  unveraendert (es wird kein Zahlungs-Ereignis geschrieben).
- **nicht bezahlt (E7):** das Ticket ist fuer die neue Person offen (Zahlungsbitte mit ihrer Nummer); die alte Person hat
  es nicht mehr in ihrer Gruppe. **Teilzahlung:** nur nach ausdruecklicher Rueckfrage (`teil_ok`).
- Ticketname = neue Person, die Ticket-Datei wird wie bei O2 umbenannt (nie loeschen); eine Begleitkarte wird aufgehoben.
- Frueher gesendete Ticketmails zaehlen fuer die neue Person nicht (Versand an sie per Knopf bzw. Automatik bei bezahlt).
Zurueck-Uebertragen = eine weitere Uebertragung mit Grund. Keine KI, keine Mail, kein Loeschen."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from .ofc_store import GRUND_MIN, OfcStore, inhaber_setzen, mitglied_setzen, namen_plan, namen_setzen, name_sauber


def _person(st: dict, nummer: str, mitglieder: list[dict] | None) -> dict | None:
    """Nummer -> {nummer, name, extern} aus Mitgliederliste bzw. externen Personen; None, wenn unbekannt/mehrdeutig."""
    if nummer.startswith("G"):
        p = (st.get("personen") or {}).get(nummer)
        if not p:
            return None
        return {"nummer": nummer, "name": f"{p.get('vorname', '')} {p.get('nachname', '')}".strip(), "extern": True}
    treffer = [m for m in (mitglieder or []) if str(m.get("nummer") or "").strip() == nummer]
    if len(treffer) != 1:
        return None
    return {"nummer": nummer, "name": (treffer[0].get("name") or "").strip(), "extern": False}


def _name(st: dict, nummer: str, mitglieder: list[dict] | None) -> str:
    p = _person(st, nummer, mitglieder) if nummer else None
    return (p or {}).get("name", "")


def plan(store: OfcStore, ticketnr: str, an: str, mitglieder: list[dict] | None, saison: Path | None = None) -> dict:
    """Dry-Run: was passiert bei der Uebertragung? Schreibt nichts."""
    from .ofc_eingang import bezahlt_stand
    from .ofc_verzeichnis import gekuendigte_nummern
    st = store.stand()
    tk = st["tickets"].get(ticketnr)
    if not tk:
        return {"ok": False, "hinweis": "Ticket nicht gefunden."}
    s = st["spiele"].get(tk.get("spiel")) or {}
    alt = (tk.get("mitglied") or "").strip()
    an = "".join(str(an or "").split())[:20]
    if not alt:
        return {"ok": False, "hinweis": "Das Ticket hat noch keine Person – bitte bei ✏️ Person zuordnen."}
    if s.get("verworfen"):
        return {"ok": False, "hinweis": "Das Spiel ist verworfen."}
    if not an:
        return {"ok": False, "hinweis": "Bitte die neue Person wählen."}
    if an == alt:
        return {"ok": False, "hinweis": "Das Ticket gehört schon dieser Person."}
    neu = _person(st, an, mitglieder)
    if not neu:
        return {"ok": False, "hinweis": "Neue Person nicht gefunden (Mitgliederliste oder bekannte externe Person)."}
    if an in gekuendigte_nummern(st):
        return {"ok": False, "hinweis": "Das Mitglied ist gekündigt."}
    if not name_sauber(neu["name"]):
        return {"ok": False, "hinweis": "Die neue Person hat keinen Namen."}
    b = bezahlt_stand(st)["tickets"].get(ticketnr, {})
    bezahlt, teil = bool(b.get("bezahlt")), (b.get("bezahlt_cent") or 0) if not b.get("bezahlt") else 0
    np = namen_plan(store, ticketnr, neu["name"], saison)
    if not np["ok"]:
        return {"ok": False, "hinweis": np.get("hinweis", "Ticket-Datei nicht umbenennbar.")}
    alt_name = _name(st, alt, mitglieder) or tk.get("name", "")
    if bezahlt:
        folge = f"Bleibt bezahlt – {neu['name']} zahlt privat an {alt_name or 'die bisherige Person'}. Kasse und PayPal unverändert."
    elif teil:
        folge = (f"Teilzahlung ({teil // 100},{teil % 100:02d} €) vorhanden – sie bleibt am Ticket, {neu['name']} soll den Rest "
                 "zahlen. Nur nach Rückfrage.")
    else:
        folge = f"Nicht bezahlt – das Ticket ist jetzt für {neu['name']} offen (Zahlungsbitte mit Nr. {an})."
    return {"ok": True, "ticketnr": ticketnr, "spiel": tk.get("spiel"), "von": alt, "von_name": alt_name, "an": an,
            "an_name": neu["name"], "an_extern": neu["extern"], "bezahlt": bezahlt, "teil_cent": teil,
            "begleit_aufheben": bool(tk.get("begleit")), "name_alt": np["name_alt"], "name_neu": np["name_neu"],
            "datei_alt": np["datei_alt"], "datei_neu": np["datei_neu"], "umbenennen": np["umbenennen"], "folge": folge}


def uebertragen(store: OfcStore, ticketnr: str, an: str, grund: str, mitglieder: list[dict] | None, *,
                teil_ok: bool = False, saison: Path | None = None, von: str = "") -> dict:
    """Uebertragung ausfuehren (Bestaetigung prueft die Schnittstelle). Reihenfolge: erst die Datei umbenennen (scheitert das,
    bleibt alles wie es war), dann Verlauf, Person und Begleitkarte."""
    grund = (grund or "").strip()[:200]
    if len(grund) < GRUND_MIN:
        return {"ok": False, "hinweis": "Bitte einen Grund angeben (mindestens 3 Zeichen)."}
    p = plan(store, ticketnr, an, mitglieder, saison)
    if not p["ok"]:
        return p
    if p["teil_cent"] and not teil_ok:
        return p | {"ok": False, "rueckfrage": "teilzahlung",
                    "hinweis": "Auf das Ticket ist schon ein Teil bezahlt. Trotzdem übertragen? Der bezahlte Teil bleibt am Ticket."}
    if p["name_neu"] != p["name_alt"] or p["umbenennen"]:
        r = namen_setzen(store, ticketnr, p["an_name"], saison, von=von)
        if not r.get("ok"):
            return {"ok": False, "hinweis": r.get("hinweis", "Ticket-Datei nicht umbenennbar – nichts geändert.")}
    store.erfassen("ofc_uebertragung", {"ticketnr": ticketnr, "von_nummer": p["von"], "von_name": p["von_name"],
                                        "an_nummer": p["an"], "an_name": p["an_name"], "grund": grund,
                                        "datum": date.today().isoformat(), "bezahlt": p["bezahlt"],
                                        "teil_cent": p["teil_cent"]}, von=von)
    mitglied_setzen(store, ticketnr, p["an"], von=von)
    if p["begleit_aufheben"]:
        inhaber_setzen(store, ticketnr, False, von=von)
    return p | {"gespeichert": True}


def verlauf(st: dict, sid: str) -> list[dict]:
    """Alle Uebertragungen eines Spiels, neueste oben."""
    out = [u | {"ticketnr": t["ticketnr"]} for t in st["tickets"].values() if t.get("spiel") == sid
           for u in t.get("uebertragungen") or []]
    return [x for _, x in sorted(enumerate(out), key=lambda p: (p[1].get("ts", ""), p[0]), reverse=True)]
