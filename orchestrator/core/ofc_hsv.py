"""OFC_PORTAL MP9 (CEO-Go 2026-12-01): HSV-OFC-Seite und Bewerbungsstand -- nur LUNA-OS, nur fuer den CEO.

- **Seite:** `https://www.hsv.de/fans/fankultur-und-fanclubs/offizielle-fanclubs/ofc-ticketbestellungen` holt LUNA
  **taeglich** ueber den Netz-Agenten (Auftragsart `seiten`, feste Adresse, Rohinhalt) und wertet sie **regelbasiert** aus
  (kein Modell): je Spieltag Heim/Auswaerts, Gegner, Zeitraum, Status (keine Bewerbung / Frist abgelaufen / offen mit Link
  und Frist). Aenderungen -> Ereignis `ofc_hsv_angebot`. Neuer Bewerbungslink -> To-do fuer den CEO (Frist minus 1 Tag) und
  Glocke. Die Formular-Links sind Vorstandsdaten: nur im Fanclub-Speicher auf der NAS, nie im Git.
- **Mails:** HSV-Mails ohne Ticket-/Rechnungs-PDF aus moin@ werden regelbasiert gelesen (auch rueckwirkend bis 365 Tage):
  Bewerbung eingegangen (angefragte Karten), Zusage (Karten, Bestellzeitraum), Absage -> Ereignis `ofc_hsv_mail`
  (nur erkannte Felder, kein Mailtext). Nicht Erkanntes zeigt die Vorschau mit Betreff, damit die Regeln nachgeschaerft
  werden koennen; der CEO kann den Stand je Spieltag auch von Hand setzen (`ofc_hsv_stand`).
- **Uebersicht je Spieltag:** HSV-Status, angefragt, zugesagt (Bestellfenster), abgesagt, bestellt (Karten im OFC-Reiter)
  und der naechste Schritt.
"""
from __future__ import annotations

import email
import html
import os
import re
from datetime import date, datetime, timedelta
from email import policy
from email.utils import parsedate_to_datetime

SEITE = "https://www.hsv.de/fans/fankultur-und-fanclubs/offizielle-fanclubs/ofc-ticketbestellungen"
LINK_HOSTS = ("umfrage.hsv.de", "www.hsv.de", "hsv.de", "id.hsv.de")
MAIL_DOMAINS = ("hsv.de", "service.hsv.de")
_P = re.compile(r"<p\b[^>]*>(.*?)</p>", re.S | re.I)
_A = re.compile(r"<a\b[^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", re.S | re.I)
_TAG = re.compile(r"<[^>]+>")
_DATUM = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{2,4})")
_POKAL = {"1. runde": "P1", "erste runde": "P1", "2. runde": "P2", "zweite runde": "P2", "achtelfinale": "P3",
          "viertelfinale": "P4", "halbfinale": "P5", "finale": "P6"}


def an(env=None) -> bool:
    return ((env if env is not None else os.environ).get("OFC_HSV_AN") or "1").strip().lower() not in ("0", "aus", "nein", "false")


def _text(h: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG.sub(" ", re.sub(r"<br\s*/?>", " | ", h, flags=re.I)))).strip()


def _jahr(j: str) -> int:
    return int(j) + 2000 if len(j) == 2 else int(j)


def _iso(t: str, m: str, j: str) -> str:
    try:
        return date(_jahr(j), int(m), int(t)).isoformat()
    except ValueError:
        return ""


def kennung_aus_text(t: str) -> str:
    m = re.search(r"(\d{1,2})\.\s*Spieltag", t)
    if m and 1 <= int(m.group(1)) <= 34:
        return m.group(1)
    if re.search(r"pokal", t, re.I):
        for wort, k in sorted(_POKAL.items(), key=lambda x: -len(x[0])):
            if wort in t.lower():
                return k
    return ""


def link_ok(url: str) -> bool:
    m = re.match(r"^https://([^/]+)/", url or "")
    return bool(m) and m.group(1).lower() in LINK_HOSTS


# -- Seite auswerten ------------------------------------------------------------------------------------------------
def seite_lesen(roh_html: str) -> list[dict]:
    """HTML der HSV-OFC-Seite -> je Spieltag ein Eintrag (regelbasiert; unbekannte Absaetze werden ignoriert)."""
    out, gesehen = [], set()
    for p in _P.findall(roh_html or ""):
        t = _text(p)
        k = kennung_aus_text(t)
        if not k or k in gesehen or not re.search(r"Heimspiel|Auswärtsspiel|Auswaertsspiel", t):
            continue
        gesehen.add(k)
        g = re.search(r"(Heimspiel|Auswärtsspiel|Auswaertsspiel)\s+gegen\s+(?:den |die |das )?([^|]+?)\s*\|", t)
        z = re.search(r"(\d{1,2})\.(\d{1,2})\.\s*[-–]\s*(\d{1,2})\.(\d{1,2})\.(\d{2,4})", t)
        bis = _iso(z.group(3), z.group(4), z.group(5)) if z else ""
        von = ""
        if z and bis:
            j = _jahr(z.group(5)) - (1 if int(z.group(2)) > int(z.group(4)) else 0)
            von = _iso(z.group(1), z.group(2), str(j))
        links = [(u, _text(x)) for u, x in _A.findall(p)]
        formular = next((u for u, x in links if "bewerbung" in x.lower() and link_ok(u)), "")
        f = re.search(r"Bewerbungsfrist:\s*(\d{1,2})\.(\d{1,2})\.(\d{4})(?:\s*\((\d{1,2})[.:](\d{2}))?", t)
        frist = ""
        if f:
            d = _iso(f.group(1), f.group(2), f.group(3))
            frist = f"{d}T{int(f.group(4) or 23):02d}:{f.group(5) or '59'}" if d else ""
        if formular:
            status = "offen"
        elif re.search(r"Bewerbungsfrist abgelaufen", t, re.I):
            status = "abgelaufen"
        elif re.search(r"Keine OFC-Bewerbung", t, re.I):
            status = "keine"
        else:
            status = "unbekannt"
        out.append({"kennung": k, "heim": bool(g and g.group(1) == "Heimspiel"), "gegner": (g.group(2).strip() if g else "")[:80],
                    "von": von, "bis": bis, "status": status, "link": formular[:500], "frist": frist})
    return out


def stand_lesen(store) -> dict:
    """Angebote, Mails und Hand-Stand aus dem Fanclub-Protokoll (eigene Ereignisse, nicht im allgemeinen Stand)."""
    angebote, mails, hand, laeufe = {}, {}, {}, []
    for e in store.eintraege():
        t, d = e.get("typ"), e.get("daten") or {}
        if t == "ofc_hsv_angebot":
            angebote.setdefault(d["kennung"], {}).update(d | {"geaendert": e["ts"]})
        elif t == "ofc_hsv_mail":
            mails[d["message_id"]] = d | {"ts": e["ts"]}
        elif t == "ofc_hsv_stand":
            hand.setdefault(d["kennung"], {}).update({k: v for k, v in d.items() if k != "kennung"} | {"ts": e["ts"], "von": e.get("von", "")})
        elif t == "ofc_hsv_lauf":
            laeufe.append(d | {"ts": e["ts"]})
    return {"angebote": angebote, "mails": mails, "hand": hand, "laeufe": laeufe[-20:]}


def angebote_anwenden(store, eintraege: list[dict], *, heute: date, aufgabe=None, von: str = "auto",
                      erledigt: set | None = None) -> dict:
    """Neue/geaenderte Spieltage speichern; neuer Bewerbungslink -> To-do (ueber `aufgabe(titel, faellig, notiz)`)."""
    alt = stand_lesen(store)["angebote"]
    n = {"neu": 0, "geaendert": 0, "todo": 0}
    felder = ("heim", "gegner", "von", "bis", "status", "link", "frist")
    for x in eintraege:
        a = alt.get(x["kennung"])
        if a and all(a.get(k) == x.get(k) for k in felder):
            continue
        store.erfassen("ofc_hsv_angebot", x, von=von)
        n["neu" if not a else "geaendert"] += 1
        if (x["status"] == "offen" and x["link"] and (not a or a.get("link") != x["link"]) and aufgabe
                and x["kennung"] not in (erledigt or set())):                 # schon angefragt -> kein To-do
            frist = x["frist"][:10]
            try:
                faellig = (date.fromisoformat(frist) - timedelta(days=1)).isoformat() if frist else heute.isoformat()
            except ValueError:
                faellig = heute.isoformat()
            ort = "Heimspiel" if x["heim"] else "Auswärtsspiel"
            aufgabe(f"OFC: HSV-Kartenbewerbung {_kennung_text(x['kennung'])} ({ort} gegen {x['gegner']})", faellig,
                    f"Bewerbungsformular des HSV: {x['link']}\nFrist laut HSV: {_frist_text(x['frist'])}.\n"
                    "Stand und Mails dazu: LUNA-OS -> OFC -> HSV-Bewerbungen.")
            n["todo"] += 1
    return n


def _kennung_text(k: str) -> str:
    return f"Pokal {k[1:]}. Runde" if k.startswith("P") else f"{k}. Spieltag"


def _frist_text(f: str) -> str:
    return f"{f[8:10]}.{f[5:7]}.{f[:4]}, {f[11:16]} Uhr" if len(f) >= 16 else (f or "–")


# -- Mails ----------------------------------------------------------------------------------------------------------
_ZUSAGE = re.compile(r"zusage|zugeteilt|zuteilung|vorverkaufsrecht|freigeschaltet|buchungszeitraum|bestellzeitraum|"
                     r"kannst du .{0,40}(buchen|bestellen)|könnt ihr .{0,40}(buchen|bestellen)", re.I)
_ABSAGE = re.compile(r"absage|leider .{0,60}(nicht|keine)|nicht berücksichtigt|keine tickets? zu", re.I)
_BEWERBUNG = re.compile(r"bewerbung|teilnahme|eingegangen|erhalten|eingangsbestätigung|vielen dank", re.I)
_ANZAHL = re.compile(r"(?:anzahl[^0-9\n]{0,40}(\d{1,3}))|(?:(\d{1,3})\s*(?:tickets?|karten|sitzplätze|plätze)\b)", re.I)


def _mailtext(m) -> tuple[str, bool]:
    teile, pdf = [], False
    for t in m.walk():
        ct = t.get_content_type()
        if ct == "application/pdf" or str(t.get_filename() or "").lower().endswith(".pdf"):
            pdf = True
        elif ct in ("text/plain", "text/html") and not t.is_attachment():
            try:
                x = t.get_content()
            except Exception:
                continue
            teile.append(_text(x) if ct == "text/html" else re.sub(r"[ \t]+", " ", x))
    return "\n".join(teile), pdf


def _domain(von: str) -> str:
    m = re.search(r"@([A-Za-z0-9.-]+)", von or "")
    return m.group(1).lower() if m else ""


def _kennung_ueber_datum(text: str) -> str:
    from .ofc_spielplan import SPIELE
    for t, mo, j in _DATUM.findall(text):
        d = _iso(t, mo, j)
        if not d:
            continue
        treffer = [s[0] for s in SPIELE if abs((date.fromisoformat(s[1]) - date.fromisoformat(d)).days) <= 1]
        if len(treffer) == 1:
            return treffer[0]
    return ""


_GENERISCH = {"fc", "sv", "1.", "fsv", "tsg", "vfb", "rb", "sc", "bayer", "borussia", "eintracht", "hamburger", "hsv", "von",
               "und", "der", "die", "das", "dfb", "pokal", "runde", "1899", "04", "05", "07"}
_SYNONYM = {"bvb": "dortmund", "gladbach": "mönchengladbach", "mainz05": "mainz", "koeln": "köln", "muenchen": "münchen",
            "fcb": "bayern", "s04": "schalke", "sge": "frankfurt", "svw": "bremen", "werder": "bremen", "fcu": "union",
            "tsg": "hoffenheim", "vfb": "stuttgart", "rbl": "leipzig", "b04": "leverkusen", "scp": "paderborn"}
_IGNORIEREN = re.compile(r"meinung|umfrage|newsletter|gewinnspiel|mitgliedschaft verlängern", re.I)


def _woerter(t: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-zäöüß0-9.]+", t.lower()):
        w = _SYNONYM.get(w, w)
        if w not in _GENERISCH and len(w) > 2 and not w.isdigit():
            out.add(w)
    return out


def saison_start() -> str:
    from .ofc_spielplan import SPIELE
    return (date.fromisoformat(min(s[1] for s in SPIELE)) - timedelta(days=90)).isoformat()


def kennung_aus_paarung(betreff: str) -> str:
    """„HSV - Gegner“ (Heim) bzw. „Gegner - HSV“ (Auswaerts) im Betreff -> Spieltag dieser Saison; Pokal nur bei „Pokal“."""
    from .ofc_spielplan import SPIELE
    teil = betreff.split("|")[-1]
    teil = re.sub(r"\(.*?\)|\bam\b.*$|DFB[ -]?Pokal.*$|!", " ", teil, flags=re.I)
    m = re.match(r"\s*(.+?)\s+[-–]\s+(.+?)\s*$", teil)
    if not m:
        return ""
    links, rechts = m.group(1), m.group(2)
    hsv = lambda x: bool(re.search(r"\bHSV\b|Hamburger SV", x, re.I))
    if hsv(links) == hsv(rechts):
        return ""
    heim, gegner = hsv(links), _woerter(rechts if hsv(links) else links)
    pokal = bool(re.search(r"pokal", betreff, re.I))
    treffer = [k for k, _d, h, g in SPIELE
               if k.startswith("P") == pokal and (h == "Hamburger SV") == heim
               and gegner & _woerter(g if h == "Hamburger SV" else h)]
    return treffer[0] if len(treffer) == 1 else ""


def kennung_aus_gegner(betreff: str, datum: str) -> str:
    """Ohne Paarung (z. B. „Zusage OFC-Ticketbestellung FC Bayern“): naechstes Spiel gegen diesen Gegner ab dem Maildatum."""
    from .ofc_spielplan import SPIELE
    if not datum:
        return ""
    w = _woerter(betreff.split("|")[-1])
    pokal = bool(re.search(r"pokal", betreff, re.I))
    treffer = sorted((d, k) for k, d, h, g in SPIELE if k.startswith("P") == pokal and d >= datum
                     and w & _woerter(g if h == "Hamburger SV" else h))
    return treffer[0][1] if treffer else ""


def mail_lesen(roh: bytes) -> dict | None:
    """HSV-Mail ohne Ticket-/Rechnungs-PDF -> erkannte Felder (art: bewerbung|zusage|absage|"" = unerkannt). None = keine
    passende Mail (Ticket-/Rechnungsmail oder fremder Absender)."""
    try:
        m = email.message_from_bytes(roh, policy=policy.default)
    except Exception:
        return None
    if _domain(str(m.get("From") or "")) not in MAIL_DOMAINS:
        return None
    text, pdf = _mailtext(m)
    if pdf:
        return None
    betreff = re.sub(r"\s+", " ", str(m.get("Subject") or "")).strip()
    alles = f"{betreff}\n{text}"
    if not re.search(r"\bOFC\b|fanclub|bewerbung|kontingent|vorverkaufsrecht", alles, re.I) or _IGNORIEREN.search(betreff):
        return None                                                     # Newsletter, Umfrage, Service ohne Bezug
    try:
        datum = parsedate_to_datetime(str(m.get("Date") or "")).date().isoformat()
    except Exception:
        datum = ""
    if datum and datum < saison_start():
        return None                                                     # Vorsaison: gehoert zu keinem Spieltag dieser Saison
    if re.search(r"ticketanfrage|kartenanfrage|bewerbung", betreff, re.I):   # Live 2026-12-01: „Eure OFC-Ticketanfrage | …“
        art = "bewerbung"
    elif re.search(r"zusage", betreff, re.I):
        art = "zusage"
    elif re.search(r"absage", betreff, re.I):
        art = "absage"
    else:
        art = "zusage" if _ZUSAGE.search(alles) else "absage" if _ABSAGE.search(alles) else "bewerbung" if _BEWERBUNG.search(alles) else ""
    k = (kennung_aus_text(alles) or _kennung_ueber_datum(betreff) or kennung_aus_paarung(betreff)
         or kennung_aus_gegner(betreff, datum) or _kennung_ueber_datum(alles))
    a = _ANZAHL.search(text) or _ANZAHL.search(betreff)
    anzahl = int(a.group(1) or a.group(2)) if a else 0
    ab = bis = ""
    for wort, zahl in re.findall(r"\b(ab|vom|von|bis)\s+(?:dem |zum )?(?:\w+, )?(\d{1,2}\.\d{1,2}\.\d{2,4})", text, re.I):
        d = _iso(*zahl.split("."))
        if wort.lower() in ("ab", "vom", "von") and not ab:
            ab = d
        elif wort.lower() == "bis" and not bis:
            bis = d
    return {"message_id": str(m.get("Message-ID") or "").strip()[:300], "datum": datum, "betreff": betreff[:200],
            "art": art, "kennung": k, "anzahl": anzahl if 0 < anzahl <= 50 else 0,
            "bestell_ab": ab if art == "zusage" else "", "bestell_bis": bis if art == "zusage" else ""}


def mails_vorschau(mails: list[dict]) -> dict:
    """Fuer den CEO: alle passenden HSV-Mails mit erkannten Feldern (Betreff ja, Mailtext nein)."""
    out = [x for x in (mail_lesen(m.get("roh") or b"") for m in mails) if x]
    out.sort(key=lambda x: x["datum"], reverse=True)
    return {"ok": True, "mails": out, "erkannt": sum(1 for x in out if x["art"] and x["kennung"]),
            "unerkannt": sum(1 for x in out if not (x["art"] and x["kennung"]))}


_MAILFELDER = ("art", "kennung", "anzahl", "bestell_ab", "bestell_bis")


def mails_anwenden(store, mails: list[dict], *, von: str = "auto") -> dict:
    """Erkanntes speichern; aendert sich die Erkennung einer schon gespeicherten Mail (bessere Regeln), wird sie neu
    geschrieben bzw. mit leerer Art ueberschrieben (nichts geloescht, Verlauf bleibt im Protokoll)."""
    bekannt = stand_lesen(store)["mails"]
    gesehen = {}
    for m in mails:
        x = mail_lesen(m.get("roh") or b"")
        if x is None:
            x = _mid_ohne(m.get("roh") or b"")
        if x and x.get("message_id"):
            gesehen[x["message_id"]] = x
    n = 0
    for mid, x in gesehen.items():
        ok = bool(x.get("art") and x.get("kennung"))
        alt = bekannt.get(mid)
        if ok and (not alt or any(alt.get(k) != x.get(k) for k in _MAILFELDER)):
            store.erfassen("ofc_hsv_mail", {k: v for k, v in x.items() if k != "betreff"}, von=von)
            n += 1
        elif not ok and alt and alt.get("art"):
            store.erfassen("ofc_hsv_mail", {"message_id": mid, "datum": alt.get("datum", ""), "art": "", "kennung": "",
                                            "anzahl": 0, "bestell_ab": "", "bestell_bis": ""}, von=von)
            n += 1
    return {"ok": True, "neu": n}


def _mid_ohne(roh: bytes) -> dict | None:
    try:
        m = email.message_from_bytes(roh, policy=policy.default)
    except Exception:
        return None
    mid = str(m.get("Message-ID") or "").strip()[:300]
    return {"message_id": mid, "art": "", "kennung": ""} if mid else None


def hand_setzen(store, kennung: str, d: dict, *, von: str = "") -> dict:
    """CEO setzt den Stand eines Spieltags von Hand (falls eine Mail nicht erkannt wurde)."""
    k = str(kennung or "").strip().upper()
    from .ofc_spielplan import kennung_gueltig
    if not kennung_gueltig(k):
        return {"ok": False, "hinweis": "Spieltag unbekannt."}
    neu = {}
    for f in ("angefragt", "zugesagt"):
        if f in d:
            try:
                v = int(d[f] or 0)
            except (TypeError, ValueError):
                return {"ok": False, "hinweis": "Anzahl als Zahl."}
            if not 0 <= v <= 50:
                return {"ok": False, "hinweis": "Anzahl 0 bis 50."}
            neu[f] = v
    for f in ("bestell_ab", "bestell_bis"):
        if f in d:
            v = str(d[f] or "")[:10]
            if v:
                try:
                    date.fromisoformat(v)
                except ValueError:
                    return {"ok": False, "hinweis": "Datum als JJJJ-MM-TT."}
            neu[f] = v
    if "abgesagt" in d:
        neu["abgesagt"] = bool(d["abgesagt"])
    if not neu:
        return {"ok": False, "hinweis": "Nichts zu speichern."}
    store.erfassen("ofc_hsv_stand", {"kennung": k} | neu, von=von)
    return {"ok": True}


# -- Uebersicht -----------------------------------------------------------------------------------------------------
def uebersicht(store, heute: date | None = None) -> dict:
    from .ofc_spielplan import SPIELE
    from .ofc_store import _kennung
    heute = heute or date.today()
    s = stand_lesen(store)
    st = store.stand()
    bestellt: dict = {}
    for sp in st["spiele"].values():
        if sp.get("verworfen"):
            continue
        k = _kennung(sp)["kennung"]
        if k:
            bestellt[k] = bestellt.get(k, 0) + sum(1 for t in st["tickets"].values() if t.get("spiel") == sp["id"])
    je: dict = {}
    for x in sorted(s["mails"].values(), key=lambda x: x.get("datum", "")):
        if not x.get("art") or not x.get("kennung"):
            continue
        z = je.setdefault(x["kennung"], {})
        if x["art"] == "bewerbung":
            z["angefragt"] = {"anzahl": x.get("anzahl", 0), "datum": x.get("datum", ""), "quelle": "mail"}
        elif x["art"] == "zusage":
            z["zugesagt"] = {"anzahl": x.get("anzahl", 0), "datum": x.get("datum", ""), "ab": x.get("bestell_ab", ""),
                             "bis": x.get("bestell_bis", ""), "quelle": "mail"}
        elif x["art"] == "absage":
            z["abgesagt"] = {"datum": x.get("datum", ""), "quelle": "mail"}
    for k, h in s["hand"].items():
        z = je.setdefault(k, {})
        if "angefragt" in h:
            z["angefragt"] = {"anzahl": h["angefragt"], "datum": h["ts"][:10], "quelle": "hand"} if h["angefragt"] else None
        if "zugesagt" in h or "bestell_ab" in h or "bestell_bis" in h:
            alt = z.get("zugesagt") or {}
            z["zugesagt"] = {"anzahl": h.get("zugesagt", alt.get("anzahl", 0)), "datum": h["ts"][:10],
                             "ab": h.get("bestell_ab", alt.get("ab", "")), "bis": h.get("bestell_bis", alt.get("bis", "")),
                             "quelle": "hand"} if (h.get("zugesagt", alt.get("anzahl", 0)) or h.get("bestell_ab")) else None
        if "abgesagt" in h:
            z["abgesagt"] = {"datum": h["ts"][:10], "quelle": "hand"} if h["abgesagt"] else None
    plan = {sp[0]: sp for sp in SPIELE}
    kennungen = sorted(set(s["angebote"]) | set(je),
                       key=lambda k: (plan.get(k, ("", "9999"))[1], k.zfill(3)))
    zeilen = []
    for k in kennungen:
        a, z, p = s["angebote"].get(k, {}), je.get(k, {}), plan.get(k)
        datum = (p[1] if p else "") or a.get("bis", "")
        gegner = a.get("gegner") or (p[3] if p and p[2] == "Hamburger SV" else p[2] if p else "")
        heim = a.get("heim") if a else (p[2] == "Hamburger SV" if p else None)
        offen_frist = a.get("status") == "offen" and (a.get("frist") or "9999") >= heute.isoformat()
        vorbei = bool(datum) and datum < heute.isoformat()
        if z.get("abgesagt"):
            schritt = "Absage vom HSV"
        elif vorbei and not bestellt.get(k):
            schritt = "Spiel vorbei"
        elif bestellt.get(k):
            schritt = "bestellt"
        elif z.get("zugesagt"):
            schritt = "Zusage – jetzt im Bestellfenster bestellen" if (z["zugesagt"].get("ab") or "") <= heute.isoformat() else "Zusage – Bestellfenster abwarten"
        elif z.get("angefragt"):
            schritt = "angefragt – Antwort des HSV abwarten"
        elif offen_frist:
            schritt = "Bewerbung beim HSV noch offen"
        elif a.get("status") == "keine":
            schritt = "keine OFC-Bewerbung möglich"
        elif a.get("status") == "abgelaufen":
            schritt = "Frist abgelaufen"
        else:
            schritt = ""
        zeilen.append({"kennung": k, "titel": _kennung_text(k), "datum": datum, "gegner": gegner, "heim": heim,
                       "status": a.get("status", ""), "frist": a.get("frist", ""), "link": a.get("link", ""),
                       "zeitraum": [a.get("von", ""), a.get("bis", "")], "angefragt": z.get("angefragt"),
                       "zugesagt": z.get("zugesagt"), "abgesagt": z.get("abgesagt"), "bestellt": bestellt.get(k, 0),
                       "schritt": schritt, "offen": schritt == "Bewerbung beim HSV noch offen",
                       "vorbei": bool(datum) and datum < heute.isoformat()})
    letzter = s["laeufe"][-1] if s["laeufe"] else {}
    return {"ok": True, "spieltage": zeilen, "offen": sum(1 for x in zeilen if x["offen"]), "letzter_lauf": letzter,
            "seite": SEITE}


def offene_bewerbungen(store, heute: date | None = None) -> int:
    try:
        return uebersicht(store, heute)["offen"]
    except Exception:
        return 0


# -- Lauf -----------------------------------------------------------------------------------------------------------
def lauf(store, postfach, *, netz=None, aufgabe=None, jetzt: datetime | None = None, tage: int = 60, von: str = "auto") -> dict:
    """Seite ueber den Netz-Agenten holen und auswerten, HSV-Mails lesen. Fehler ohne Text nach aussen."""
    jetzt = jetzt or datetime.now()
    r: dict = {"ok": True}
    try:                                                                     # zuerst Mails: was schon angefragt ist
        if postfach is not None and postfach.verfuegbar():
            r["mails_neu"] = mails_anwenden(store, postfach.posteingang(tage=tage, nur=MAIL_DOMAINS), von=von)["neu"]
    except Exception as exc:
        r["mail_fehler"] = exc.__class__.__name__
    try:
        if netz is None:
            from .netz_auftraege import NetzAuftraege
            netz = NetzAuftraege()
        roh = netz.seite(SEITE, warten_s=180)
        eintraege = seite_lesen(roh)
        r["seite"] = len(eintraege)
        erledigt = {x["kennung"] for x in uebersicht(store, jetzt.date())["spieltage"]
                    if x["angefragt"] or x["zugesagt"] or x["abgesagt"]}
        r |= angebote_anwenden(store, eintraege, heute=jetzt.date(), aufgabe=aufgabe, von=von, erledigt=erledigt)
    except Exception as exc:
        r.update(ok=False, seite_fehler=exc.__class__.__name__)
    store.erfassen("ofc_hsv_lauf", {"datum": jetzt.date().isoformat(), "ok": r["ok"], "seite": r.get("seite", 0),
                                    "mails_neu": r.get("mails_neu", 0), "fehler": r.get("seite_fehler", "")}, von=von)
    return r


def faellig(store, jetzt: datetime | None = None, *, ab_stunde: int = 7) -> bool:
    """Taeglich einmal ab 07:00."""
    jetzt = jetzt or datetime.now()
    if jetzt.hour < ab_stunde:
        return False
    laeufe = stand_lesen(store)["laeufe"]
    return not any(x.get("datum") == jetzt.date().isoformat() for x in laeufe)
