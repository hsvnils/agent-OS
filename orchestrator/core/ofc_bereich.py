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


def mitglied_auszug(st: dict, p: dict, heute: date, *, bz: dict, saison: Path | None, beitraege: dict,
                    bew: dict | None = None, spiele: list | None = None) -> tuple[dict, dict]:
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
                                                 "bezahlt_am": "", "zahlart": set(),
                                                 "zweck": f"{x['kennung']}-{nr}" if x["kennung"] else ""})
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
         "geburtstag": p.get("geburtstag", ""), "art": art, "mitgliedschaft": MITGLIEDSCHAFTEN.get(art, "") or ("Vorstand" if p.get("vorstand") else ""),
         "beitrag": p.get("beitrag", "") if art == "foerder" else "", "seit": p.get("seit", ""),
         "hsv_mitglied": p.get("hsv_mitglied", ""), "hsv_nr": p.get("hsv_nr", ""), "ende": ende,
         "vorstand": bool(p.get("vorstand")), "anderer_fanclub": p.get("anderer_fanclub", ""), **adresse_teile(p.get("adresse", "")),
         "kuendigung_angefragt": p.get("kuendigung_angefragt", "") if p.get("status") == "mitglied" else "",
         "whatsapp": whatsapp(st, "gold" if p.get("vorstand") else art),
         "gold_hinweis": GOLD_HINWEIS if art in ("gold", "foerder") else "",
         "tickets": kommende, "verlauf": vergangene, "zahlungen": zahlungen, "beitraege": beitr,
         "paypal": p.get("paypal", "")}
    if bew is not None:                                                  # MP7/MP8: Karten und Mitbestellen
        from . import ofc_bewerbung as ob7
        ich = [nr] + ob7.verbunden_mit(bew, nr)
        d["karten"] = {"spiele": [s for s in spiele or [] if s["offen"] or any(
                           x.get("kennung") == s["kennung"] for x in bew["bewerbungen"].values() if nr in (x.get("mitglied"), x.get("besteller")))],
                       "bewerbungen": ob7.bewerbungen_fuer(st, bew, nr),
                       "berechtigt": {n: ob7.berechtigung(st, ob7._person(st, n) or {}, beitraege, heute) for n in ich},
                       "namen": {n: ob7._name(ob7._person(st, n)) for n in ich},
                       "verbunden": ob7.verbindungen_fuer(st, bew, nr), "besteller": ob7.besteller_von(bew, nr),
                       "hinweise": list(ob7.HINWEISE), "max_verbunden": ob7.MAX_VERBUNDEN}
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
    from . import ofc_bewerbung as ob7
    bew = ob7.stand(store)
    spiele = ob7.spieltage(store, jetzt)
    a = ordner / "auszug"
    n = {"mitglieder": 0, "pdf": 0, "geaendert": 0, "entfernt": 0}
    alle_pdfs: dict = {}
    for nr, p in erlaubt.items():
        d, pdfs = mitglied_auszug(st, p, heute, bz=bz, saison=saison, beitraege=beitr, bew=bew, spiele=spiele)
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


# -- MP4: eigene Daten aendern, E-Mail-Adresse mit Bestaetigung (E4) ------------------------------------------------
MAIL_STUNDEN = 24
MAX_MAILWECHSEL_TAG = 3
MAX_AENDERUNGEN_TAG = 20
_MAIL = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+")
_ADRESSE = re.compile(r"^(.*?),\s*(\d{4,5})\s+(.+)$")


def adresse_teile(adresse: str) -> dict:
    m = _ADRESSE.match(str(adresse or "").strip())
    return ({"strasse": m.group(1).strip(), "plz": m.group(2), "ort": m.group(3).strip()} if m
            else {"strasse": str(adresse or "").strip(), "plz": "", "ort": ""})


def _sitzung_ok(ordner: Path, sitzung_hash: str, nr: str, jetzt: datetime) -> bool:
    x = sitzungen(ordner).get(sitzung_hash) if _HASH.match(sitzung_hash or "") else None
    return bool(x) and str(nr) in (x.get("nrs") or []) and str(x.get("ablauf") or "") > _iso(jetzt)


def _person(st: dict, nr: str, heute: date) -> dict | None:
    return next((p for p in (st.get("verzeichnis") or {}).values() if str(p.get("nummer")) == str(nr) and zugelassen(p, heute)), None)


def _maskiert(a: str) -> str:
    from .ofc_versand import maskiert
    return maskiert(a)


def _senden(postfach, an: str, betreff: str, text: str) -> bool:
    try:
        return bool(postfach.mail_senden(an, betreff, text, bestaetigt=True, ofc_freigabe=True).get("ok"))
    except Exception:
        return False


def daten_aendern(store, ordner: Path, job: dict, jetzt: datetime, *, saison: Path | None = None) -> dict:
    """Auftrag `daten`: Handy, Adresse, HSV-Angaben, anderer Fanclub direkt uebernehmen (Verlauf im Verzeichnis, E4)."""
    from .ofc_verzeichnis import speichern
    nr = str(job.get("nr") or "")
    if not _sitzung_ok(ordner, str(job.get("sitzung") or ""), nr, jetzt):
        return {"ok": False, "grund": "sitzung"}
    st = store.stand()
    p = _person(st, nr, jetzt.date())
    if not p:
        return {"ok": False, "grund": "sitzung"}
    f = {k: str(v or "").strip()[:200] for k, v in (job.get("felder") or {}).items() if isinstance(v, (str, int))}
    fehler = {}
    if len(re.sub(r"\D", "", f.get("handy", ""))) < 6:
        fehler["handy"] = "Bitte eine Handynummer."
    if len(f.get("strasse", "")) < 3:
        fehler["strasse"] = "Straße und Hausnummer fehlen."
    if not re.fullmatch(r"\d{4,5}", f.get("plz", "")):
        fehler["plz"] = "Postleitzahl prüfen."
    if len(f.get("ort", "")) < 2:
        fehler["ort"] = "Ort fehlt."
    if f.get("hsv_mitglied", "") not in ("ja", "nein"):
        fehler["hsv_mitglied"] = "Bitte Ja oder Nein."
    if f.get("hsv_nr") and not re.fullmatch(r"[0-9A-Za-z-]{3,20}", f["hsv_nr"]):
        fehler["hsv_nr"] = "HSV-Mitgliedsnummer prüfen."
    if f.get("paypal") and not _MAIL.fullmatch(f["paypal"]):
        fehler["paypal"] = "PayPal-Adresse prüfen (E-Mail-Adresse)."
    if fehler:
        return {"ok": False, "grund": "fehler", "fehler": fehler}
    heute = jetzt.date().isoformat()
    n = sum(1 for e in store.eintraege() if e.get("typ") == "ofc_verzeichnis" and e.get("von") == f"portal:{nr}"
            and str(e.get("ts") or "")[:10] == heute)
    if n >= MAX_AENDERUNGEN_TAG:
        return {"ok": False, "grund": "grenze"}
    neu = {"handy": f["handy"], "adresse": f"{f['strasse']}, {f['plz']} {f['ort']}", "hsv_mitglied": f["hsv_mitglied"],
           "hsv_nr": f.get("hsv_nr", ""), "anderer_fanclub": f.get("anderer_fanclub", "")}
    if "paypal" in f:                                                    # E24: PayPal-Adresse (darf von der Mail abweichen)
        neu["paypal"] = f["paypal"]
    r = speichern(store, p["id"], neu, von=f"portal:{nr}")
    if not r.get("ok"):
        return {"ok": False, "grund": "fehler", "fehler": {"_": r.get("hinweis", "")}}
    if r.get("geaendert"):
        auszug_mitglieder(store, ordner, saison=saison, jetzt=jetzt)
    return {"ok": True, "grund": "gespeichert" if r.get("geaendert") else "unveraendert"}


def m6(vorname: str, link: str) -> tuple[str, str]:
    return ("HSVInside: Bitte bestätige deine neue E-Mail-Adresse",
            f"Moin {vorname},\n\ndu möchtest deine E-Mail-Adresse bei deinem Fanclub HSVInside auf diese Adresse ändern. Bitte bestätige das "
            f"hier:\n\n{link}\n\nDer Link gilt {MAIL_STUNDEN} Stunden. Bis dahin bleibt deine bisherige Adresse gespeichert.\n\n" + _GRUSS)


def m7(vorname: str, neu_maskiert: str) -> tuple[str, str]:
    return ("HSVInside: Änderung deiner E-Mail-Adresse",
            f"Moin {vorname},\n\nim Mitgliederbereich wurde gerade eine Änderung deiner E-Mail-Adresse auf {neu_maskiert} "
            "angestoßen.\nWarst du das, ist alles gut – sie wird übernommen, sobald du sie bestätigst.\nWarst du das nicht? Dann "
            "antworte bitte sofort auf diese Mail, wir sperren die Änderung.\n\n" + _GRUSS)


def _wechsel(ordner: Path) -> list[dict]:
    lst = _json_lesen(ordner / "login" / "mailwechsel.json", [])
    return lst if isinstance(lst, list) else []


def _wechsel_speichern(ordner: Path, lst: list[dict], jetzt: datetime) -> None:
    grenze = _iso(jetzt - timedelta(days=30))                            # nach 30 Tagen nicht mehr gefuehrt (wie MP3)
    _schreiben(ordner / "login" / "mailwechsel.json",
               json.dumps([x for x in lst if str(x.get("erstellt") or "") >= grenze], sort_keys=True).encode())


def mail_aendern(store, postfach, ordner: Path, job: dict, jetzt: datetime, url: str) -> dict:
    """Auftrag `mail_aendern`: M6 mit Link an die NEUE, M7 an die ALTE Adresse; uebernommen erst nach Klick (B7)."""
    nr = str(job.get("nr") or "")
    if not _sitzung_ok(ordner, str(job.get("sitzung") or ""), nr, jetzt):
        return {"ok": False, "grund": "sitzung"}
    if not url:
        return {"ok": False, "grund": "ohne_url"}
    p = _person(store.stand(), nr, jetzt.date())
    neu = str(job.get("email") or "").strip()[:200]
    if not p:
        return {"ok": False, "grund": "sitzung"}
    if not _MAIL.fullmatch(neu):
        return {"ok": False, "grund": "fehler", "fehler": {"email": "Bitte eine gültige E-Mail-Adresse."}}
    if neu.casefold() == str(p.get("email") or "").strip().casefold():
        return {"ok": False, "grund": "fehler", "fehler": {"email": "Das ist schon deine Adresse."}}
    lst = _wechsel(ordner)
    tag = _iso(jetzt - timedelta(days=1))
    if sum(1 for x in lst if x.get("nr") == nr and x.get("erstellt", "") >= tag) >= MAX_MAILWECHSEL_TAG:
        return {"ok": False, "grund": "grenze"}
    for x in lst:                                                        # ein neuer Wunsch ersetzt offene alte
        if x.get("nr") == nr and not x.get("erledigt"):
            x["erledigt"] = "ersetzt"
    token = secrets.token_urlsafe(32)
    lst.append({"hash": _h(token), "nr": nr, "pid": p["id"], "neu": neu, "alt": p.get("email", ""), "erstellt": _iso(jetzt),
                "ablauf": _iso(jetzt + timedelta(hours=MAIL_STUNDEN)), "erledigt": ""})
    _wechsel_speichern(ordner, lst, jetzt)
    ok6 = _senden(postfach, neu, *m6(p.get("vorname", ""), f"{url}/mail-bestaetigen?t={token}"))
    _senden(postfach, p.get("email", ""), *m7(p.get("vorname", ""), _maskiert(neu)))
    return {"ok": ok6, "grund": "gesendet" if ok6 else "mail_fehler"}


def mail_bestaetigen(store, ordner: Path, token: str, jetzt: datetime, *, saison: Path | None = None) -> dict:
    """Auftrag `mail_bestaetigen`: Link einloesen -> neue Adresse ins Verzeichnis (Verlauf)."""
    from .ofc_verzeichnis import speichern
    h = _h(str(token or ""))
    lst = _wechsel(ordner)
    x = next((x for x in lst if secrets.compare_digest(str(x.get("hash") or ""), h)), None)
    if not x:
        return {"ok": False, "grund": "ungueltig"}
    if x.get("erledigt"):
        return {"ok": x["erledigt"] == "bestaetigt", "grund": "schon" if x["erledigt"] == "bestaetigt" else "ungueltig"}
    if str(x.get("ablauf") or "") < _iso(jetzt):
        return {"ok": False, "grund": "abgelaufen"}
    p = (store.stand().get("verzeichnis") or {}).get(x.get("pid"))
    if not p or not zugelassen(p, jetzt.date()) or str(p.get("nummer")) != x.get("nr"):
        return {"ok": False, "grund": "ungueltig"}
    r = speichern(store, p["id"], {"email": x["neu"]}, von=f"portal:{x['nr']}")
    if not r.get("ok"):
        return {"ok": False, "grund": "ungueltig"}
    x["erledigt"], x["bestaetigt"] = "bestaetigt", _iso(jetzt)
    _wechsel_speichern(ordner, lst, jetzt)
    auszug_mitglieder(store, ordner, saison=saison, jetzt=jetzt)
    return {"ok": True, "grund": "bestaetigt"}


def mailwechsel_offen(ordner: Path, jetzt: datetime | None = None) -> list[dict]:
    jetzt = jetzt or datetime.now(timezone.utc)
    return [{"nr": x["nr"], "neu": _maskiert(x.get("neu", "")), "erstellt": x.get("erstellt", ""), "hash": x["hash"][:16]}
            for x in _wechsel(ordner) if not x.get("erledigt") and str(x.get("ablauf") or "") >= _iso(jetzt)]


def mailwechsel_sperren(ordner: Path, kennung: str, jetzt: datetime | None = None) -> dict:
    """CEO (M7: „wir sperren die Aenderung“): offenen Wechsel sperren -- der Link gilt dann nicht mehr."""
    jetzt = jetzt or datetime.now(timezone.utc)
    lst = _wechsel(ordner)
    x = next((x for x in lst if not x.get("erledigt") and str(x.get("hash", ""))[:16] == kennung), None)
    if not x:
        return {"ok": False, "hinweis": "Keine offene Änderung gefunden."}
    x["erledigt"], x["gesperrt"] = "gesperrt", _iso(jetzt)
    _wechsel_speichern(ordner, lst, jetzt)
    return {"ok": True}


# -- MP5: Kuendigungsanfrage (E5, E10, E10a) -------------------------------------------------------------------------
def m8(vorname: str, nummer: str) -> tuple[str, str]:
    return ("HSVInside: Deine Kündigung ist eingegangen",
            f"Moin {vorname},\n\ndeine Kündigung (Mitgliedsnummer {nummer}) ist bei uns angekommen. Sie wird wirksam, sobald "
            "der Vorstand sie bestätigt – du bekommst dann eine eigene Mail (Satzung § 6).\n\n" + _GRUSS)


def m9(vorname: str, nummer: str, datum: date, bezahlt_kommend: bool, unbezahlt: bool) -> tuple[str, str]:
    t = (f"Moin {vorname},\n\nhiermit bestätigen wir deine Kündigung. Deine Mitgliedschaft (Nummer {nummer}) endet mit dem "
         f"heutigen Tag, {datum.strftime('%d.%m.%Y')}.\nBereits gezahlte Beiträge werden nach unserer Satzung (§ 6 Abs. 3) "
         "nicht erstattet.\n")
    if bezahlt_kommend:
        t += "Deine bereits bezahlten Karten für kommende Spiele bleiben gültig.\n"
    if unbezahlt:
        t += "Bestellte, noch nicht bezahlte Karten gehen an den Fanclub zurück – du musst sie nicht mehr bezahlen.\n"
    return "HSVInside: Kündigung bestätigt", t + "\nDanke, dass du dabei warst – und immer: Nur der HSV!\n\n" + _GRUSS


def kuendigung_anfragen(store, postfach, ordner: Path, job: dict, jetzt: datetime, *, saison: Path | None = None) -> dict:
    """Auftrag `kuendigung`: als Anfrage im Verzeichnis vermerken (Status bleibt Mitglied), M8 an das Mitglied."""
    nr = str(job.get("nr") or "")
    if not _sitzung_ok(ordner, str(job.get("sitzung") or ""), nr, jetzt):
        return {"ok": False, "grund": "sitzung"}
    p = _person(store.stand(), nr, jetzt.date())
    if not p or p.get("status") != "mitglied":
        return {"ok": False, "grund": "sitzung"}
    if p.get("kuendigung_angefragt"):
        return {"ok": True, "grund": "schon"}
    store.erfassen("ofc_verzeichnis", {"id": p["id"], "kuendigung_angefragt": jetzt.date().isoformat(),
                                       "kuendigung_nachricht": str(job.get("nachricht") or "").strip()[:500]}, von=f"portal:{nr}")
    m = _senden(postfach, p.get("email", ""), *m8(p.get("vorname", ""), nr))
    store.erfassen("ofc_mitglied_mail", {"pid": p["id"], "art": "kuendigung_eingang", "status": "gesendet" if m else "fehler"},
                   von="portal")
    auszug_mitglieder(store, ordner, saison=saison, jetzt=jetzt)
    return {"ok": True, "grund": "angefragt"}


def _kuendigung_tickets(st: dict, nr: str, heute: date) -> tuple[list[str], bool]:
    """(unbezahlte Karten kommender Spiele dieses Bestellers, gibt es bezahlte kommende?)"""
    from .ofc_eingang import bezahlt_stand
    bz = bezahlt_stand(st)["tickets"]
    offen, bezahlt = [], False
    for t in st["tickets"].values():
        if (t.get("mitglied") or "") != nr:
            continue
        s = st["spiele"].get(t.get("spiel")) or {}
        try:
            kommend = date.fromisoformat(str(s.get("spieltag") or "")[:10]) >= heute
        except ValueError:
            continue
        if not kommend or s.get("verworfen"):
            continue
        if (bz.get(t["ticketnr"]) or {}).get("bezahlt"):
            bezahlt = True
        else:
            offen.append(t["ticketnr"])
    return sorted(offen), bezahlt


def kuendigungen_offen(st: dict) -> list[dict]:
    return sorted(({"id": p["id"], "nummer": p.get("nummer", ""), "name": f"{p.get('vorname', '')} {p.get('nachname', '')}".strip(),
                    "am": p["kuendigung_angefragt"], "nachricht": p.get("kuendigung_nachricht", "")}
                   for p in (st.get("verzeichnis") or {}).values()
                   if p.get("kuendigung_angefragt") and p.get("status") == "mitglied"), key=lambda x: x["am"])


def kuendigung_vorschau(store, pid: str, heute: date | None = None) -> dict:
    heute = heute or date.today()
    st = store.stand()
    p = (st.get("verzeichnis") or {}).get(pid)
    if not p or not p.get("kuendigung_angefragt") or p.get("status") != "mitglied":
        return {"ok": False, "hinweis": "Keine offene Kündigungsanfrage."}
    offen, bezahlt = _kuendigung_tickets(st, str(p.get("nummer")), heute)
    betreff, text = m9(p.get("vorname", ""), str(p.get("nummer")), heute, bezahlt, bool(offen))
    return {"ok": True, "an": _maskiert(p.get("email", "")), "betreff": betreff, "text": text, "karten_frei": len(offen),
            "bezahlt_kommend": bezahlt}


def kuendigung_bestaetigen(store, postfach, pid: str, *, mail: bool = True, heute: date | None = None, von: str = "") -> dict:
    """CEO bestaetigt (E5/E10): unbezahlte Karten kommender Spiele gehen an den Fanclub zurueck (E10a, Besteller leer),
    Mitglied ins Archiv mit heutigem Datum (MV2 `kuendigen`), M9."""
    from .ofc_store import inhaber_setzen, mitglied_setzen
    from .ofc_verzeichnis import kuendigen
    heute = heute or date.today()
    v = kuendigung_vorschau(store, pid, heute)
    if not v.get("ok"):
        return v
    st = store.stand()
    p = st["verzeichnis"][pid]
    offen, bezahlt = _kuendigung_tickets(st, str(p.get("nummer")), heute)
    for tn in offen:
        if st["tickets"][tn].get("begleit"):
            inhaber_setzen(store, tn, False, von=von)
        mitglied_setzen(store, tn, "", von=von)
    r = kuendigen(store, pid, datum=heute.isoformat(), notiz="Kündigung über den Mitgliederbereich", von=von)
    if not r.get("ok"):
        return r
    store.erfassen("ofc_verzeichnis", {"id": pid, "kuendigung_angefragt": "", "kuendigung_bestaetigt": heute.isoformat()}, von=von)
    gesendet = False
    if mail:
        gesendet = _senden(postfach, p.get("email", ""), *m9(p.get("vorname", ""), str(p.get("nummer")), heute, bezahlt, bool(offen)))
        store.erfassen("ofc_mitglied_mail", {"pid": pid, "art": "kuendigung", "status": "gesendet" if gesendet else "fehler"}, von=von)
    return {"ok": True, "karten_frei": len(offen), "mail": gesendet}


def kuendigung_ablehnen(store, pid: str, grund: str, *, von: str = "") -> dict:
    p = (store.stand().get("verzeichnis") or {}).get(pid)
    if not p or not p.get("kuendigung_angefragt"):
        return {"ok": False, "hinweis": "Keine offene Kündigungsanfrage."}
    grund = (grund or "").strip()[:200]
    if len(grund) < 3:
        return {"ok": False, "hinweis": "Bitte einen Grund angeben."}
    store.erfassen("ofc_verzeichnis", {"id": pid, "kuendigung_angefragt": "", "kuendigung_abgelehnt": date.today().isoformat(),
                                       "kuendigung_ablehnung_grund": grund}, von=von)
    return {"ok": True}


# -- MP7/MP8: Auftraege aus dem Portal ------------------------------------------------------------------------------
def karten_auftrag(store, postfach, ordner: Path, job: dict, jetzt: datetime, *, saison: Path | None = None) -> dict:
    """`verbinden`, `verbindung` (annehmen/ablehnen/zurueckziehen/loesen), `bewerben`, `bewerbung_zurueck` --
    immer mit gueltiger Sitzung und eigener Nummer."""
    from . import ofc_bewerbung as ob7
    nr = str(job.get("nr") or "")
    if not _sitzung_ok(ordner, str(job.get("sitzung") or ""), nr, jetzt) or not _person(store.stand(), nr, jetzt.date()):
        return {"ok": False, "grund": "sitzung"}
    art = job.get("art")
    if art == "verbinden":
        r = ob7.verbinden(store, nr, str(job.get("ziel") or ""), jetzt)
        if r.get("vid"):
            ob7.verbindung_mail(store, postfach, ob7.stand(store)["verbindungen"][r["vid"]], "anfrage")
        r = {k: v for k, v in r.items() if not k.startswith("_") and k != "vid"}
    elif art == "verbindung":
        r = ob7.verbindung_aktion(store, nr, str(job.get("vid") or ""), str(job.get("aktion") or ""))
        if r.get("grund") == "geloest":
            ob7.verbindung_mail(store, postfach, r["verbindung"], "geloest")
        r.pop("verbindung", None)
    elif art == "bewerben":
        fuer = job.get("fuer") if isinstance(job.get("fuer"), list) else []
        r = ob7.bewerben(store, nr, str(job.get("kennung") or ""), [str(x)[:20] for x in fuer][:4], jetzt)
    else:
        r = ob7.zurueckziehen(store, nr, str(job.get("kennung") or ""), str(job.get("mitglied") or ""), jetzt)
    auszug_mitglieder(store, ordner, saison=saison, jetzt=jetzt)
    return r


# -- E18: einmalige Info-Mail an alle Mitglieder (Start mit MP6) ----------------------------------------------------
E18_JE_STUNDE = 30                      # CEO 2026-12-02 (vorher 20); Anmelde-Links bleiben bei 60 je Stunde
WEBSITE = "https://hsvinside.de"
MITGLIEDERBEREICH = "https://mitglieder.hsvinside.de"


def e18_empfaenger(st: dict, heute: date) -> list[dict]:
    """Je E-Mail-Adresse eine Mail. Aktive Mitglieder (mehrere unter einer Adresse gemeinsam) bekommen M14; offene
    Anfragen ohne Mitgliedsnummer (CEO 2026-12-02) bekommen M15 mit ihren gespeicherten Angaben -- ausser ihre Adresse
    gehoert schon einem aktiven Mitglied."""
    from .ofc_verzeichnis import eintraege
    mg: dict = {}
    an: dict = {}
    for p in eintraege(st):
        mail = str(p.get("email") or "").strip().casefold()
        if not _MAIL.fullmatch(mail) or p.get("geloescht_am"):
            continue
        if p.get("status") == "mitglied" and zugelassen(p, heute):
            mg.setdefault(mail, []).append(p)
        elif p.get("status") == "anfrage" and not p.get("nummer"):
            an.setdefault(mail, []).append(p)
    out = []
    for mail, ps in sorted(mg.items()):
        ps.sort(key=lambda p: str(p["nummer"]).zfill(8))
        arten = {_art(p) for p in ps} | ({"gold"} if any(p.get("vorstand") for p in ps) else set())
        out.append({"art": "mitglied", "schluessel": hashlib.sha256(mail.encode()).hexdigest()[:16], "an": ps[0]["email"],
                    "vornamen": [p.get("vorname", "") for p in ps], "nrs": [str(p["nummer"]) for p in ps],
                    "tickets": bool(arten & {"gold", "foerder"})})
    for mail, ps in sorted(an.items()):
        if mail in mg:
            continue
        ps.sort(key=lambda p: str(p.get("anfrage_am") or ""))
        out.append({"art": "anfrage", "schluessel": hashlib.sha256(mail.encode()).hexdigest()[:16], "an": ps[0]["email"],
                    "vornamen": [p.get("vorname", "") for p in ps], "nrs": [], "pids": [p["id"] for p in ps],
                    "tickets": False, "personen": ps})
    return out


_FALSCH = ("Du bist gar nicht mehr Mitglied im Fanclub HSVInside oder hast diese Mail aus einem anderen Grund bekommen, obwohl sie "
           "nicht für dich gedacht ist? Dann gib uns bitte kurz Bescheid – einfach auf diese Mail antworten. Dann ist beim "
           "Umzug in unser neues System etwas durcheinandergeraten, und wir bringen es in Ordnung.\n\n")


def m14(st: dict, e: dict) -> tuple[str, str]:
    if e.get("art") == "anfrage":
        return m15(e)
    v = " und ".join(x for x in e["vornamen"] if x) or "zusammen"
    wa = whatsapp(st, "gold" if e["tickets"] else "standard")
    t = (f"Moin {v},\n\ndein Fanclub HSVInside hat jetzt eine eigene Website und einen Mitgliederbereich:\n\n"
         f"{WEBSITE} – alles rund um den Fanclub\n"
         f"{MITGLIEDERBEREICH} – dein Mitgliederbereich: Tickets, Zahlungen, deine Daten"
         + (" und die Bewerbung auf Karten" if e["tickets"] else "") + ".\n"
         "Anmelden geht ohne Passwort: E-Mail-Adresse eingeben, Link aus der Mail anklicken, fertig. Schau bei der "
         "Gelegenheit gern einmal unter „Meine Daten“, ob alles noch stimmt.\n\n")
    if wa:
        t += "Unsere WhatsApp-Gruppen:\n" + "".join(f"{x['titel']}: {x['url']}\n" for x in wa) + "\n"
    if e["tickets"]:
        t += ("Kartenbewerbungen laufen ab jetzt über den Mitgliederbereich (nicht mehr über das Google-Formular).\n\n"
              + _FAQ_KARTEN)
    t += _FAQ_NEU
    return "HSVInside: Website, Mitgliederbereich und WhatsApp-Gruppen", t + _FALSCH + _GRUSS


# E18-FAQ (CEO 2026-12-02: „Wie werden Tickets reserviert? Wie funktioniert das mit dem Mitbestellen für den Partner?“ und
# „dass wir neue Mitglieder aufnehmen können und wie sie sich bewerben“). Inhalte = Regeln aus `ofc_bewerbung.py`/Portal.
_FAQ_KARTEN = (
    "Häufige Fragen zu den Karten\n\n"
    "Wie bewerbe ich mich auf Karten?\n"
    "Sobald der HSV für ein Spiel Karten für Fanclubs anbietet, schalten wir das Spiel im Mitgliederbereich unter „Karten“ "
    "frei. Du bewirbst dich dort bis zur angezeigten Frist (in der Regel zwei Tage vor der Frist des HSV) und kannst die "
    "Bewerbung bis dahin auch wieder zurückziehen. Wichtig: Trag unter „Meine Daten“ deine HSV-Mitgliedsnummer ein – ohne "
    "sie können wir nicht bestellen.\n\n"
    "Wie geht es nach der Bewerbung weiter?\n"
    "Wir sammeln alle Bewerbungen und bestellen gemeinsam beim HSV – möglichst so, dass wir zusammen sitzen (Nordtribüne, "
    "Block 28B oder 28C). Die Bewerbung ist noch keine Garantie: Das Kontingent ist begrenzt, auswärts gibt es oft nur sehr "
    "wenige Karten und Stehplätze gar nicht. Sobald der HSV zugeteilt hat, bekommst du per Mail eine Zusage oder Absage.\n\n"
    "Wie bezahle ich?\n"
    "Mit der Zusage kommt eine Zahlungsaufforderung. Du zahlst per PayPal an moin@hsvinside.de mit dem dort genannten "
    "Verwendungszweck innerhalb von 7 Tagen – sonst gehen die Karten an andere Mitglieder. Nach deiner Zahlung schicken "
    "wir dir die Tickets per Mail (als PDF und für die Wallet) und du findest sie auch im Mitgliederbereich.\n\n"
    "Wie viele Karten bekomme ich?\n"
    "Je Person und HSV-Mitgliedsnummer genau eine Karte. Bewerben können sich Gold- und Fördermitglieder, deren "
    "Mitgliedsbeitrag für das laufende Jahr bezahlt ist.\n\n"
    "Wie bestelle ich für meine Partnerin, meinen Partner oder Freunde mit?\n"
    "Die Person muss selbst Gold- oder Fördermitglied im Fanclub HSVInside sein. Trag im Mitgliederbereich unter "
    "„Mitbestellen“ einmal ihre HSVInside-Mitgliedsnummer ein; sie sieht die Anfrage in ihrem Mitgliederbereich und nimmt "
    "sie an. Danach bewirbst du dich bei jedem Spiel mit einem Klick für euch beide, zahlst einmal für alle Karten und "
    "bekommst die Tickets gemeinsam in einer Mail. Du kannst für bis zu drei Mitglieder mitbestellen; lösen könnt ihr die "
    "Verbindung jederzeit, beide Seiten.\n\n")
_FAQ_NEU = (
    "Können Freunde oder Familie auch Mitglied werden?\n"
    f"Ja, wir nehmen gern neue Mitglieder auf! Der Antrag geht online über {MITGLIEDERBEREICH} („Mitglied werden“): Formular "
    "ausfüllen, Satzung lesen und bestätigen, dann die E-Mail-Adresse über den Link in der Bestätigungsmail bestätigen. "
    "Danach entscheidet der Vorstand über die Aufnahme und meldet sich per Mail. Es gibt die Mitgliedschaft Standard "
    "(kostenfrei), Gold (40 € im Jahr, im ersten Jahr anteilig) und Förder (eigener Beitrag ab 40,01 € im Jahr); auf "
    "Karten bewerben können sich Gold- und Fördermitglieder.\n\n")


def _de_datum(x) -> str:
    x = str(x or "").strip()
    return f"{x[8:10]}.{x[5:7]}.{x[:4]}" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x) else x


_ANGABEN = (("Name", lambda p: f"{p.get('anrede', '')} {p.get('vorname', '')} {p.get('nachname', '')}".strip()),
            ("E-Mail", lambda p: p.get("email", "")), ("Handy", lambda p: p.get("handy", "")),
            ("Adresse", lambda p: p.get("adresse", "")), ("Geburtstag", lambda p: _de_datum(p.get("geburtstag"))),
            ("Gewünschte Mitgliedschaft", lambda p: {"gold": "Gold", "standard": "Standard", "foerder": "Förder"}.get(
                p.get("mitgliedschaft") or "", p.get("mitgliedschaft") or "")),
            ("HSV-Mitglied", lambda p: {"ja": "Ja", "nein": "Nein"}.get(str(p.get("hsv_mitglied") or "").lower(), "")),
            ("HSV-Mitgliedsnummer", lambda p: p.get("hsv_nr", "")), ("Anderer Fanclub", lambda p: p.get("anderer_fanclub", "")),
            ("Angefragt am", lambda p: _de_datum(p.get("anfrage_am"))))


def m15(e: dict) -> tuple[str, str]:
    """M15 (CEO 2026-12-02): offene Anfrage aus dem alten Formular -- gespeicherte Angaben zeigen, drei Wege anbieten."""
    v = " und ".join(x for x in e["vornamen"] if x) or "zusammen"
    angaben = "\n\n".join("\n".join(f"{l}: {f(p)}" for l, f in _ANGABEN if str(f(p) or "").strip()) for p in e["personen"])
    t = (f"Moin {v},\n\ndu hattest dich für eine Mitgliedschaft in unserem Fanclub HSVInside interessiert – danke dafür! "
         "Aufgrund einer internen Umstrukturierung starten wir erst jetzt wieder richtig durch und möchten deshalb "
         "nachfragen, ob dein Interesse noch besteht. Anträge laufen ab jetzt über unser neues Online-Formular, und der "
         f"Fanclub HSVInside hat eine eigene Website: {WEBSITE}\n\nDiese Angaben haben wir von dir gespeichert:\n\n{angaben}\n\n"
         "Wie möchtest du weitermachen?\n\n"
         f"1. Du möchtest Mitglied werden: Stell den Antrag bitte einfach neu über {MITGLIEDERBEREICH} – dort liest und "
         "bestätigst du auch unsere Satzung. Deine alte Anfrage erledigen wir dann.\n"
         "2. Deine Angaben stimmen nicht mehr: Nimm am einfachsten auch den neuen Antrag mit den richtigen Daten – oder "
         "antworte kurz auf diese Mail mit den Korrekturen.\n"
         "3. Du möchtest nicht (mehr) Mitglied werden: Antworte bitte mit „Bitte löschen“ – dann löschen wir deine Angaben.\n\n"
         "Du hast nie eine Anfrage gestellt? Dann gib uns bitte kurz Bescheid – dann ist beim Umzug in unser neues System "
         "etwas durcheinandergeraten, und wir löschen den Eintrag.\n\n")
    return "HSVInside: Deine Anfrage zur Mitgliedschaft", t + _GRUSS


def e18_status(st: dict, heute: date) -> dict:
    gesendet = {m.get("schluessel") for m in (st.get("mails") or {}).values() if m.get("art") == "e18" and m.get("status") == "gesendet"}
    alle = e18_empfaenger(st, heute)
    e = st.get("einstellungen") or {}
    return {"adressen": len(alle), "mitglieder": sum(1 for x in alle if x["art"] == "mitglied"),
            "anfragen": sum(1 for x in alle if x["art"] == "anfrage"),
            "gesendet": sum(1 for x in alle if x["schluessel"] in gesendet),
            "offen": sum(1 for x in alle if x["schluessel"] not in gesendet), "text_frei": e.get("texte_e18") is True,
            "laeuft": e.get("e18_versand") == "an"}


def e18_lauf(store, postfach, jetzt: datetime) -> dict:
    """Im Portal-Takt: nur wenn Text freigegeben UND Versand gestartet; hoechstens 30 Mails je Stunde, jede Adresse einmal."""
    import uuid
    st = store.stand()
    e = st.get("einstellungen") or {}
    if e.get("texte_e18") is not True or e.get("e18_versand") != "an" or postfach is None:
        return {"ok": True, "gesendet": 0}
    mails = [m for m in (st.get("mails") or {}).values() if m.get("art") == "e18"]
    grenze = _iso(jetzt - timedelta(hours=1))
    frei = E18_JE_STUNDE - sum(1 for m in mails if str(m.get("ts") or "") >= grenze)
    fertig = {m.get("schluessel") for m in mails if m.get("status") == "gesendet"}
    n = 0
    for x in e18_empfaenger(st, jetzt.date()):
        if n >= frei:
            break
        if x["schluessel"] in fertig:
            continue
        ok = _senden(postfach, x["an"], *m14(st, x))
        store.erfassen("ofc_mail", {"id": "M-" + uuid.uuid4().hex[:10], "art": "e18", "schluessel": x["schluessel"],
                                    "gruppe": x["art"], "nummer": ",".join(x["nrs"]), "pids": x.get("pids", []),
                                    "status": "gesendet" if ok else "fehler"}, von="LUNA")
        n += 1
    neu = store.stand()
    if e18_status(neu, jetzt.date())["offen"] == 0:                  # alle Adressen erledigt -> Versand beenden
        store.erfassen("ofc_einstellung", {"e18_versand": "fertig"}, von="LUNA")
    return {"ok": True, "gesendet": n}
