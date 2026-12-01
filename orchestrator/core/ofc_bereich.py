"""OFC_PORTAL MP2: Mitgliederbereich -- LUNA-Seite (Anmelde-Link, Sitzungen, Auszug je Mitglied).

Sicherheitskonzept 04 (CEO-bestaetigt 2026-11-30), E3/E12/E13/E15 (CEO 2026-12-01: wie empfohlen):
- Das Portal (`ofc_portal/`, eigener Container ohne Schluessel) liest nur den Auszug und legt Auftraege in die
  Warteschlange. LUNA-OS prueft, sendet die Mails aus moin@ und schreibt den Auszug.
- **Anmeldung ohne Passwort (B1/B2):** Link an die hinterlegte Adresse, 256 Bit, nur gehasht gespeichert
  (`<ordner>/login/links.json`, nur LUNA), einmalig, 15 Minuten; hoechstens 3 Links je Adresse und Stunde, 60 insgesamt.
  Das Portal antwortet immer gleich, ob die Adresse bekannt ist oder nicht.
- **Sitzung:** Das Portal erzeugt die Sitzungskennung selbst und schickt nur ihren Hash; LUNA traegt den Hash mit den
  Mitgliedsnummern in `auszug/sitzungen.json` ein (30 Tage). Teilen sich mehrere Mitglieder eine Adresse, sieht die
  Sitzung alle diese Mitglieder (sie lesen ohnehin dasselbe Postfach).
- **Auszug je Mitglied (B3/B4):** `auszug/m/<nr>.json` mit nur den eigenen Daten; Tickets nur **bezahlt** (E2), als
  Besteller mit Download (PDF-Kopie in `auszug/t/`, Wallet-Link) nur fuer kommende Spiele; Begleitkarten nur beim
  Besteller, eine Inhaberin mit eigener Nummer sieht sie nur zur Info ohne Download (E15); Zahlungen nach E12 (eigene
  Ticketzahlungen und Beitraege, keine Kassen- oder Fremddaten).
- **Gekuendigte (E13):** Anmeldung bis zum Ende der Mitgliedschaft (`gekuendigt_am` liegt in der Zukunft), danach kein
  Auszug, keine Sitzung, kein Link. Daten bleiben im LUNA-Verzeichnis.
- Kopien im Auszug werden bei jedem Lauf neu geschrieben; was nicht mehr dazugehoert (z. B. nach einer Uebertragung),
  wird aus dem Auszug entfernt. Originale im Fanclub-Ordner werden nie angefasst. Keine KI.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

LINK_MINUTEN = 15
SITZUNG_TAGE = 30
MAX_LINKS_JE_ADRESSE_STUNDE = 3
MAX_LINKS_STUNDE = 60
NEU_SEKUNDEN = 30                                                 # Auszug hoechstens alle 30 s neu (oder sofort nach Bedarf)
WA_PREFIX = "https://chat.whatsapp.com/"
GOLD_HINWEIS = ("Wichtig: Das Kartenkontingent des HSV für Fanclubs ist sehr begrenzt. Karten für Auswärtsspiele gibt es "
                "kaum, Stehplätze gar nicht.")
_GRUSS = "Viele Grüße\nHSVInside – Offizieller Fanclub des Hamburger SV\n"
_NR = re.compile(r"^[0-9A-Za-z-]{1,20}$")
_HASH = re.compile(r"^[0-9a-f]{64}$")


def _h(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


def _iso(d: datetime) -> str:
    return d.isoformat(timespec="seconds")


def _schreiben(p: Path, inhalt: bytes) -> bool:
    """Atomar schreiben, nur wenn sich etwas aendert. -> geaendert?"""
    try:
        if p.is_file() and p.read_bytes() == inhalt:
            return False
    except OSError:
        pass
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.parent / f".{p.name}.tmp"
    tmp.write_bytes(inhalt)
    os.replace(tmp, p)
    return True


def _json_lesen(p: Path, leer):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return leer


# -- Wer darf sich anmelden -----------------------------------------------------------------------------------------
def zugelassen(p: dict, heute: date) -> bool:
    """Aktives Mitglied mit Nummer und Mail; Gekuendigte nur bis zum Ende der Mitgliedschaft (E13)."""
    if not p.get("nummer") or not _NR.match(str(p["nummer"])) or "@" not in str(p.get("email") or ""):
        return False
    if p.get("status") == "mitglied":
        return True
    if p.get("status") == "archiv":
        try:
            return date.fromisoformat(str(p.get("gekuendigt_am") or "")[:10]) > heute
        except ValueError:
            return False
    return False


def mitglieder_zur_adresse(st: dict, email: str, heute: date) -> list[dict]:
    mail = (email or "").strip().casefold()
    if not mail:
        return []
    return sorted((p for p in (st.get("verzeichnis") or {}).values()
                   if zugelassen(p, heute) and str(p.get("email") or "").strip().casefold() == mail),
                  key=lambda p: str(p["nummer"]).zfill(8))


def whatsapp(st: dict, art: str) -> list[dict]:
    """E17 (CEO 2026-12-01): Gruppe fuer alle, Ticketinfos zusaetzlich fuer Gold und Foerder. Links nur auf der NAS."""
    e = st.get("einstellungen") or {}
    out = []
    if str(e.get("wa_gruppe") or "").startswith(WA_PREFIX):
        out.append({"titel": "WhatsApp-Gruppe des Fanclubs", "url": e["wa_gruppe"]})
    if art in ("gold", "foerder") and str(e.get("wa_tickets") or "").startswith(WA_PREFIX):
        out.append({"titel": "WhatsApp-Gruppe für Ticketinfos", "url": e["wa_tickets"]})
    return out


def whatsapp_setzen(store, gruppe: str, tickets: str, *, von: str = "") -> dict:
    g, t = (gruppe or "").strip(), (tickets or "").strip()
    for x in (g, t):
        if x and not re.fullmatch(re.escape(WA_PREFIX) + r"[A-Za-z0-9]{10,40}", x):
            return {"ok": False, "hinweis": f"Bitte einen Einladungslink der Form {WA_PREFIX}… eintragen."}
    e = store.stand().get("einstellungen") or {}
    if (e.get("wa_gruppe") or "") == g and (e.get("wa_tickets") or "") == t:
        return {"ok": True, "geaendert": False}
    store.erfassen("ofc_einstellung", {"wa_gruppe": g, "wa_tickets": t}, von=von)
    return {"ok": True, "geaendert": True}


# -- Auszug je Mitglied ---------------------------------------------------------------------------------------------
def _pdf_id(nr: str, ticketnr: str, datei: str) -> str:
    return _h(f"{nr}|{ticketnr}|{datei}")[:32]


def _pdf_quelle(st: dict, t: dict, saison: Path | None) -> Path | None:
    s = st["spiele"].get(t.get("spiel")) or {}
    datei = str(t.get("datei") or "")
    if not saison or not s.get("pfad") or not datei or "/" in datei or datei.startswith("."):
        return None
    try:
        p = (saison / s["pfad"] / datei).resolve()
        return p if p.is_file() and saison.resolve() in p.parents else None
    except OSError:
        return None


def _art(p: dict) -> str:
    from .ofc_beitraege import art
    a = p.get("mitgliedschaft") or ""
    return a if a in ("gold", "standard", "foerder") else art(a)


def mitglied_auszug(st: dict, p: dict, heute: date, *, bz: dict, saison: Path | None, beitraege: dict) -> tuple[dict, dict]:
    """-> (Datensatz fuer das Portal, {pdf_id: Quelle}) -- nur Daten dieses Mitglieds."""
    from .ofc_store import BEZAHLT_ARTEN, _kennung
    from .ofc_verzeichnis import MITGLIEDSCHAFTEN
    nr = str(p["nummer"])
    art = _art(p)
    tickets, zahl, pdfs = [], {}, {}
    namen = {str(x.get("nummer")): f"{x.get('vorname', '')} {x.get('nachname', '')}".strip()
             for x in (st.get("verzeichnis") or {}).values() if x.get("nummer")}
    eing_je_ticket: dict = {}
    for e in (st.get("eingaenge") or {}).values():
        if e.get("zuordnung") in ("auto", "manuell") and not e.get("ersetzt"):
            for tn in e.get("tickets") or []:
                eing_je_ticket.setdefault(tn, []).append(e.get("datum") or "")
    for t in st["tickets"].values():
        besteller = (t.get("mitglied") or "") == nr
        inhaberin = bool(t.get("begleit")) and (t.get("inhaber") or "") == nr and not besteller
        if not (besteller or inhaberin) or not (bz.get(t["ticketnr"]) or {}).get("bezahlt"):
            continue                                                       # E2: erst nach der Zahlung
        s = st["spiele"].get(t.get("spiel")) or {}
        if s.get("verworfen"):
            continue
        tag = str(s.get("spieltag") or "")[:10]
        try:
            kommend = date.fromisoformat(tag) >= heute - timedelta(days=1)
        except ValueError:
            kommend = False
        x = {"spiel": s.get("spiel") or "", "datum": tag, "uhrzeit": s.get("uhrzeit") or "", "kennung": _kennung(s)["kennung"],
             "heim": s.get("heimspiel"), "block": t.get("block", ""), "reihe": t.get("reihe", ""), "sitz": t.get("sitz", ""),
             "name": t.get("name", ""), "begleit": bool(t.get("begleit")), "rolle": "besteller" if besteller else "info",
             "pdf": "", "wallet": "", "kommend": kommend}
        if inhaberin:
            x["besteller"] = namen.get(t.get("mitglied") or "", "")
        if besteller and kommend:                                          # E15: Download nur beim Besteller
            q = _pdf_quelle(st, t, saison)
            if q:
                x["pdf"] = _pdf_id(nr, t["ticketnr"], t.get("datei", ""))
                pdfs[x["pdf"]] = q
            if str(t.get("wallet") or "").startswith("https://"):
                x["wallet"] = t["wallet"]
        tickets.append(x)
        if besteller:                                                      # E12: eigene Ticketzahlungen je Spiel
            z = zahl.setdefault(t.get("spiel"), {"spiel": x["spiel"], "datum": tag, "karten": 0, "betrag_cent": 0,
                                                 "bezahlt_am": "", "zahlart": set()})
            z["karten"] += 1
            z["betrag_cent"] += t.get("preis_cent") or 0
            hb = t.get("hand_bezahlt") or {}
            ue = [u for u in t.get("uebertragungen") or [] if u.get("bezahlt") and str(u.get("an_nummer") or "") == nr]
            if ue:
                z["zahlart"].add("Übertragen (privat an die vorherige Person)")
            elif hb.get("bezahlt"):
                z["zahlart"].add(BEZAHLT_ARTEN.get(hb.get("art"), "Sonstiges"))
                z["bezahlt_am"] = max(z["bezahlt_am"], str(hb.get("datum") or "")[:10])
            else:
                z["zahlart"].add("PayPal")
                z["bezahlt_am"] = max([z["bezahlt_am"], *[d[:10] for d in eing_je_ticket.get(t["ticketnr"], [])]])
    kommende = sorted((x for x in tickets if x["kommend"]), key=lambda x: x["datum"])
    vergangene = sorted((x for x in tickets if not x["kommend"]), key=lambda x: x["datum"], reverse=True)
    zahlungen = sorted(({**z, "zahlart": ", ".join(sorted(z["zahlart"]))} for z in zahl.values()),
                       key=lambda z: z["datum"], reverse=True)
    beitr = []
    for jahr, js in sorted(beitraege.items(), reverse=True):
        m = js.get(nr)
        if m and m.get("soll_cent") and m.get("status") not in ("nicht_erfasst", "frei"):
            beitr.append({"jahr": jahr, "soll_cent": m["soll_cent"], "bezahlt_cent": min(m.get("bezahlt_cent") or 0, m["soll_cent"])
                          if m.get("status") != "bezahlt" else m["soll_cent"], "offen_cent": m.get("offen_cent") or 0,
                          "status": m.get("status"), "zweck": f"{jahr}-{nr}", "faellig": m.get("faellig", "")})
    ende = str(p.get("gekuendigt_am") or "")[:10] if p.get("status") == "archiv" else ""
    d = {"nr": nr, "anrede": p.get("anrede", ""), "vorname": p.get("vorname", ""), "nachname": p.get("nachname", ""),
         "email": p.get("email", ""), "handy": p.get("handy", ""), "adresse": p.get("adresse", ""),
         "geburtstag": p.get("geburtstag", ""), "art": art, "mitgliedschaft": MITGLIEDSCHAFTEN.get(art, ""),
         "beitrag": p.get("beitrag", "") if art == "foerder" else "", "seit": p.get("seit", ""),
         "hsv_mitglied": p.get("hsv_mitglied", ""), "hsv_nr": p.get("hsv_nr", ""), "ende": ende,
         "whatsapp": whatsapp(st, art), "gold_hinweis": GOLD_HINWEIS if art in ("gold", "foerder") else "",
         "tickets": kommende, "verlauf": vergangene, "zahlungen": zahlungen, "beitraege": beitr}
    return d, pdfs


def _beitraege(st: dict, heute: date) -> dict:
    from .ofc_beitraege import jahr_stand, start_jahr
    from .ofc_verzeichnis import als_mitgliederliste
    daten = als_mitgliederliste(st)
    out = {}
    for jahr in range(start_jahr(st), heute.year + 1):
        js = jahr_stand(st, daten, jahr, heute)
        if js.get("ok"):
            out[jahr] = {m["nummer"]: m for m in js["mitglieder"]}
    return out


def sitzungen(ordner: Path) -> dict:
    s = _json_lesen(ordner / "auszug" / "sitzungen.json", {})
    return s if isinstance(s, dict) else {}


def auszug_mitglieder(store, ordner: Path, *, saison: Path | None = None, heute: date | None = None,
                      jetzt: datetime | None = None) -> dict:
    """Auszug neu schreiben: je zugelassenem Mitglied eine Datei, PDF-Kopien, Sitzungen ohne Abgelaufene/Gesperrte."""
    from .ofc_eingang import bezahlt_stand
    jetzt = jetzt or datetime.now(timezone.utc)
    heute = heute or jetzt.date()
    st = store.stand()
    erlaubt = {str(p["nummer"]): p for p in (st.get("verzeichnis") or {}).values() if zugelassen(p, heute)}
    bz = bezahlt_stand(st)["tickets"]
    beitr = _beitraege(st, heute)
    a = ordner / "auszug"
    n = {"mitglieder": 0, "pdf": 0, "geaendert": 0, "entfernt": 0}
    alle_pdfs: dict = {}
    for nr, p in erlaubt.items():
        d, pdfs = mitglied_auszug(st, p, heute, bz=bz, saison=saison, beitraege=beitr)
        alle_pdfs.update(pdfs)
        n["geaendert"] += _schreiben(a / "m" / f"{nr}.json", json.dumps(d, ensure_ascii=False, sort_keys=True).encode())
        n["mitglieder"] += 1
    for pid, q in alle_pdfs.items():
        ziel = a / "t" / f"{pid}.pdf"
        if not ziel.is_file():
            try:
                _schreiben(ziel, q.read_bytes())
            except OSError:
                continue
        n["pdf"] += 1
    for teil, gueltig in (("m", {f"{x}.json" for x in erlaubt}), ("t", {f"{x}.pdf" for x in alle_pdfs})):
        o = a / teil
        for f in o.iterdir() if o.is_dir() else []:                       # Kopien, die nicht mehr dazugehoeren
            if f.is_file() and f.name not in gueltig:
                f.unlink(missing_ok=True)
                n["entfernt"] += 1
    s = sitzungen(ordner)
    neu = {}
    for h, x in s.items():
        nrs = [nr for nr in x.get("nrs") or [] if nr in erlaubt]
        if _HASH.match(h) and nrs and str(x.get("ablauf") or "") > _iso(jetzt):
            neu[h] = {"nrs": nrs, "ablauf": x["ablauf"]}
    _schreiben(a / "sitzungen.json", json.dumps(neu, sort_keys=True).encode())
    n["sitzungen"] = len(neu)
    return n


# -- Anmelde-Links und Sitzungen (Auftraege aus der Warteschlange) --------------------------------------------------
def m5(vornamen: list[str], link: str) -> tuple[str, str]:
    """M5 (CEO-freigegeben 2026-11-30)."""
    v = " und ".join(x for x in vornamen if x) or "zusammen"
    return ("HSVInside: Dein Anmelde-Link",
            f"Moin {v},\n\nhier ist dein Link für den Mitgliederbereich:\n\n{link}\n\nEr gilt {LINK_MINUTEN} Minuten und nur "
            "einmal. Du hast keinen Link angefordert? Dann ignoriere diese Mail – ohne Klick passiert nichts.\n\n" + _GRUSS)


def _links(ordner: Path, jetzt: datetime) -> list[dict]:
    lst = _json_lesen(ordner / "login" / "links.json", [])
    grenze = _iso(jetzt - timedelta(days=1))                              # nach einem Tag ohne Nutzen -> nicht mehr gefuehrt
    return [x for x in lst if isinstance(x, dict) and str(x.get("erstellt") or "") >= grenze] if isinstance(lst, list) else []


def _links_speichern(ordner: Path, lst: list[dict]) -> None:
    _schreiben(ordner / "login" / "links.json", json.dumps(lst, sort_keys=True).encode())


def link_anfordern(store, postfach, ordner: Path, email: str, jetzt: datetime, url: str) -> str:
    """Auftrag `login`: Link nur an eine hinterlegte Adresse. Das Portal antwortet immer gleich (B2)."""
    if not url:
        return "ohne_url"
    heute = jetzt.date()
    ps = mitglieder_zur_adresse(store.stand(), email, heute)
    if not ps:
        return "unbekannt"
    mail = str(ps[0]["email"]).strip().casefold()
    lst = _links(ordner, jetzt)
    stunde = _iso(jetzt - timedelta(hours=1))
    if sum(1 for x in lst if x.get("email_cf") == mail and x.get("erstellt", "") >= stunde) >= MAX_LINKS_JE_ADRESSE_STUNDE:
        return "grenze_adresse"
    if sum(1 for x in lst if x.get("erstellt", "") >= stunde) >= MAX_LINKS_STUNDE:
        return "grenze_stunde"
    token = secrets.token_urlsafe(32)
    lst.append({"hash": _h(token), "email_cf": mail, "nrs": [str(p["nummer"]) for p in ps], "erstellt": _iso(jetzt),
                "ablauf": _iso(jetzt + timedelta(minutes=LINK_MINUTEN)), "benutzt": ""})
    _links_speichern(ordner, lst)
    betreff, text = m5([p.get("vorname", "") for p in ps], f"{url}/login?t={token}")
    try:
        r = postfach.mail_senden(ps[0]["email"], betreff, text, bestaetigt=True, ofc_freigabe=True)
    except Exception:
        r = {"ok": False}
    return "link" if r.get("ok") else "mail_fehler"


def link_einloesen(store, ordner: Path, token: str, sitzung_hash: str, jetzt: datetime, *, saison: Path | None = None) -> dict:
    """Auftrag `login_einloesen`: Link pruefen (einmalig, 15 min), Sitzung (nur Hash) fuer 30 Tage eintragen."""
    if not _HASH.match(sitzung_hash or ""):
        return {"ok": False, "grund": "ungueltig"}
    h = _h(str(token or ""))
    lst = _links(ordner, jetzt)
    x = next((x for x in lst if secrets.compare_digest(str(x.get("hash") or ""), h)), None)
    if not x:
        return {"ok": False, "grund": "ungueltig"}
    if x.get("benutzt"):
        return {"ok": False, "grund": "benutzt"}
    if str(x.get("ablauf") or "") < _iso(jetzt):
        return {"ok": False, "grund": "abgelaufen"}
    x["benutzt"] = _iso(jetzt)
    _links_speichern(ordner, lst)
    ps = mitglieder_zur_adresse(store.stand(), x.get("email_cf", ""), jetzt.date())   # Stand jetzt (E13)
    nrs = [str(p["nummer"]) for p in ps if str(p["nummer"]) in (x.get("nrs") or [])]
    if not nrs:
        return {"ok": False, "grund": "gesperrt"}
    s = sitzungen(ordner)
    s[sitzung_hash] = {"nrs": nrs, "ablauf": _iso(jetzt + timedelta(days=SITZUNG_TAGE))}
    _schreiben(ordner / "auszug" / "sitzungen.json", json.dumps(s, sort_keys=True).encode())
    auszug_mitglieder(store, ordner, saison=saison, jetzt=jetzt)
    return {"ok": True, "grund": "angemeldet"}


def abmelden(ordner: Path, sitzung_hash: str) -> str:
    s = sitzungen(ordner)
    if sitzung_hash in s:
        del s[sitzung_hash]
        _schreiben(ordner / "auszug" / "sitzungen.json", json.dumps(s, sort_keys=True).encode())
        return "abgemeldet"
    return "unbekannt"


_LETZTER: dict = {}


def auszug_faellig(ordner: Path, jetzt: datetime) -> bool:
    k = str(ordner)
    if _LETZTER.get(k) and (jetzt - _LETZTER[k]).total_seconds() < NEU_SEKUNDEN:
        return False
    _LETZTER[k] = jetzt
    return True


def status(store, ordner: Path, jetzt: datetime | None = None) -> dict:
    """Fuer LUNA-OS: nur Zaehlungen."""
    jetzt = jetzt or datetime.now(timezone.utc)
    st = store.stand()
    a = ordner / "auszug"
    lst = _links(ordner, jetzt)
    e = st.get("einstellungen") or {}
    return {"ok": True, "zugelassen": sum(1 for p in (st.get("verzeichnis") or {}).values() if zugelassen(p, jetzt.date())),
            "auszug": len(list((a / "m").glob("*.json"))) if (a / "m").is_dir() else 0,
            "pdf": len(list((a / "t").glob("*.pdf"))) if (a / "t").is_dir() else 0,
            "sitzungen": len(sitzungen(ordner)), "links_24h": len(lst), "links_benutzt_24h": sum(1 for x in lst if x.get("benutzt")),
            "wa_gruppe": e.get("wa_gruppe", ""), "wa_tickets": e.get("wa_tickets", "")}
