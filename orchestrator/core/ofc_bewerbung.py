"""OFC_PORTAL MP8 (Mitglieder verbinden) und MP7 (Kartenbewerbung im Mitgliederbereich), CEO-Go 2026-12-01.

MP8 (E22, E25): Ein Mitglied (Besteller) traegt im eigenen Bereich die HSVInside-Nummer eines anderen Mitglieds ein; die
Anfrage erscheint im Bereich der anderen Person, die annimmt oder ablehnt. Danach kann der Besteller sich fuer beide
bewerben (2 Karten), zahlt einmal mit `<Spieltag>-<Nr. Besteller>` und bekommt beide Tickets in einer Mail (je Person
gegliedert). Grenzen: beide Gold/Foerder (oder Vorstand), je Person hoechstens ein Besteller, je Besteller hoechstens 3
Verbundene, ein Verbundener ist selbst kein Besteller; Loesen jederzeit von beiden Seiten. Die Antwort auf eine Anfrage
verraet nicht, ob es die Nummer gibt (kein Ausforschen); hoechstens 5 Anfragen je Tag.

MP7 (E19-E21, E23, E24): Spieltage mit offenem HSV-Bewerbungsformular (MP9) sind fuer Mitglieder offen bis **HSV-Frist
minus 2 Tage** (CEO kann je Spieltag oeffnen/schliessen und die Frist setzen). Bewerben duerfen Gold/Foerder (und
Vorstand) mit HSV-Mitgliedsnummer und ohne offenen Beitrag des laufenden Jahres -- **1 Karte je Person**, fuer sich und
verbundene Mitglieder. Zurueckziehen bis zur Frist. Vergabe macht der CEO (zugeteilt/abgesagt), Mails nur mit
freigegebenen Texten. Keine KI.
"""
from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timedelta

MAX_VERBUNDEN = 3
MAX_ANFRAGEN_TAG = 5
FRIST_VORLAUF_TAGE = 2
_NR = re.compile(r"^[0-9A-Za-z-]{1,20}$")
HINWEISE = (
    "Wir können nur 1 Ticket pro Person und pro HSV-Mitgliedsnummer bestellen.",
    "Bitte trage deine HSV-Mitgliedsnummer unter „Meine Daten“ ein – ohne sie können wir nicht bestellen.",
    "Stehplätze für Heimspiele können nicht bestellt werden.",
    "Das Kontingent hängt bei Heimspielen vom HSV und bei Auswärtsspielen von der Stadiongröße des Gastgebers ab – "
    "auswärts gibt es oft nur sehr wenige Karten.",
    "Wir bestellen möglichst so, dass alle aus dem Fanclub zusammen sitzen (Nordtribüne, Block 28B oder 28C).",
    "Die Bewerbung ist noch keine Bestellung und keine Garantie auf Karten.",
    "Bei nicht gezahltem Mitgliedsbeitrag können wir keine Karten bestellen.",
    "Bezahlt wird per PayPal an moin@hsvinside.de mit dem Verwendungszweck aus der Zahlungsaufforderung, innerhalb von "
    "7 Tagen – sonst gehen die Karten an andere Mitglieder.",
)


# -- Stand aus dem Fanclub-Protokoll --------------------------------------------------------------------------------
def stand(store) -> dict:
    verb, bew, spiele = {}, {}, {}
    for e in store.eintraege():
        t, d = e.get("typ"), e.get("daten") or {}
        if t == "ofc_verbindung":
            verb.setdefault(d["id"], {"id": d["id"], "erstellt": e["ts"]}).update(
                {k: v for k, v in d.items() if k != "id"} | {"geaendert": e["ts"]})
        elif t == "ofc_bewerbung":
            bid = f"{d['kennung']}|{d['mitglied']}"
            x = bew.setdefault(bid, {"id": bid, "erstellt": e["ts"]})
            x.update({k: v for k, v in d.items()} | {"geaendert": e["ts"]})
            if d.get("status") == "beworben" and d.get("besteller"):            # neue Bewerbung (nicht CEO-Zuruecksetzen)
                x["beworben_am"] = e["ts"]
        elif t == "ofc_bewerbung_spiel":
            spiele.setdefault(d["kennung"], {}).update({k: v for k, v in d.items() if k != "kennung"})
    return {"verbindungen": verb, "bewerbungen": bew, "spiele": spiele}


def _person(st: dict, nr: str) -> dict | None:
    nr = str(nr or "").strip()
    if not nr:
        return None
    ps = [p for p in (st.get("verzeichnis") or {}).values() if p.get("nummer")]
    return next((p for p in ps if str(p["nummer"]) == nr), None) or (
        next((p for p in ps if str(p["nummer"]).isdigit() and int(p["nummer"]) == int(nr)), None) if nr.isdigit() else None)


def _name(p: dict | None) -> str:
    return f"{(p or {}).get('vorname', '')} {(p or {}).get('nachname', '')}".strip()


def _ticket_art(p: dict) -> bool:
    from .ofc_bereich import _art
    return _art(p) in ("gold", "foerder") or bool(p.get("vorstand"))


def aktive(b: dict) -> list[dict]:
    return [v for v in b["verbindungen"].values() if v.get("status") == "aktiv"]


def verbunden_mit(b: dict, nr: str) -> list[str]:
    """Nummern, fuer die `nr` als Besteller mitbewerben darf."""
    return [v["mitglied"] for v in aktive(b) if v["besteller"] == nr]


def besteller_von(b: dict, nr: str) -> str:
    return next((v["besteller"] for v in aktive(b) if v["mitglied"] == nr), "")


# -- MP8: Verbinden -------------------------------------------------------------------------------------------------
def _berlin_tag(zeit) -> str:
    """BF-116: Kalendertag in deutscher Zeit. Zeitstempel im Speicher sind UTC (mit Zone); `jetzt` ohne Zone gilt als
    Ortszeit des Rechners (Container: UTC, MACO470: Berlin). Vorher wurde UTC-Datum gegen Ortsdatum verglichen ->
    zwischen 0 und 1 bzw. 2 Uhr zaehlte die Tagesgrenze den falschen Tag."""
    from zoneinfo import ZoneInfo
    if isinstance(zeit, str):
        try:
            zeit = datetime.fromisoformat(zeit)
        except ValueError:
            return zeit[:10]
    if zeit.tzinfo is None:
        zeit = zeit.astimezone()
    return zeit.astimezone(ZoneInfo("Europe/Berlin")).date().isoformat()


def verbinden(store, nr: str, ziel: str, jetzt: datetime) -> dict:
    """Anfrage stellen. Ergebnis fuer das Portal immer `angefragt` (kein Ausforschen); intern `grund`."""
    from .ofc_bereich import zugelassen
    st, b = store.stand(), stand(store)
    ziel = str(ziel or "").strip()[:20]
    heute = date.fromisoformat(_berlin_tag(jetzt))
    if sum(1 for v in b["verbindungen"].values()
           if v.get("besteller") == nr and _berlin_tag(v["erstellt"]) == heute.isoformat()) >= MAX_ANFRAGEN_TAG:
        return {"ok": False, "grund": "grenze"}
    p, z = _person(st, nr), _person(st, ziel) if _NR.match(ziel) else None
    if not p or not zugelassen(p, heute) or not _ticket_art(p):
        return {"ok": False, "grund": "nicht_berechtigt"}                 # dem Mitglied zeigen (eigene Lage)
    still = {"ok": True, "grund": "angefragt"}                              # gleiche Antwort fuer das Portal
    ziel = str((z or {}).get("nummer") or ziel)
    if not z or ziel == nr or not zugelassen(z, heute) or not _ticket_art(z):
        return still | {"_intern": "ziel"}
    if besteller_von(b, nr):
        return {"ok": False, "grund": "selbst_verbunden"}
    if besteller_von(b, ziel) or verbunden_mit(b, ziel):
        return still | {"_intern": "ziel_belegt"}
    if len(verbunden_mit(b, nr)) >= MAX_VERBUNDEN:
        return {"ok": False, "grund": "voll"}
    if any(v.get("status") == "angefragt" and v["besteller"] == nr and v["mitglied"] == ziel for v in b["verbindungen"].values()):
        return still
    vid = "V-" + uuid.uuid4().hex[:10]
    store.erfassen("ofc_verbindung", {"id": vid, "besteller": nr, "mitglied": ziel, "status": "angefragt"}, von=f"portal:{nr}")
    return still | {"vid": vid}


def verbindung_aktion(store, nr: str, vid: str, aktion: str, *, von: str = "") -> dict:
    """annehmen/ablehnen (nur die angefragte Person), zurueckziehen (nur der Besteller), loesen (beide Seiten oder CEO)."""
    b = stand(store)
    v = b["verbindungen"].get(vid)
    if not v:
        return {"ok": False, "grund": "unbekannt"}
    ceo = nr == ""
    if aktion in ("annehmen", "ablehnen"):
        if v.get("status") != "angefragt" or v["mitglied"] != nr:
            return {"ok": False, "grund": "unbekannt"}
        if aktion == "annehmen":
            if besteller_von(b, nr) or verbunden_mit(b, nr):
                return {"ok": False, "grund": "ziel_belegt"}
            if len(verbunden_mit(b, v["besteller"])) >= MAX_VERBUNDEN:
                return {"ok": False, "grund": "voll"}
        neu = "aktiv" if aktion == "annehmen" else "abgelehnt"
    elif aktion == "zurueckziehen":
        if v.get("status") != "angefragt" or v["besteller"] != nr:
            return {"ok": False, "grund": "unbekannt"}
        neu = "zurueckgezogen"
    elif aktion == "loesen":
        if v.get("status") != "aktiv" or not (ceo or nr in (v["besteller"], v["mitglied"])):
            return {"ok": False, "grund": "unbekannt"}
        neu = "geloest"
    else:
        return {"ok": False, "grund": "unbekannt"}
    store.erfassen("ofc_verbindung", {"id": vid, "status": neu, "durch": nr or "CEO"}, von=von or f"portal:{nr}")
    return {"ok": True, "grund": neu, "verbindung": v | {"status": neu}}


def verbindungen_fuer(st: dict, b: dict, nr: str) -> dict:
    """Fuer den Auszug eines Mitglieds: aktive Verbindungen (mit Namen), eingehende Anfragen (mit Namen des Bestellers),
    eigene offene Anfragen (nur Nummer)."""
    out = {"aktiv": [], "eingehend": [], "ausgehend": []}
    for v in b["verbindungen"].values():
        if v.get("status") == "aktiv" and nr in (v["besteller"], v["mitglied"]):
            andere = v["mitglied"] if v["besteller"] == nr else v["besteller"]
            out["aktiv"].append({"vid": v["id"], "nr": andere, "name": _name(_person(st, andere)),
                                 "rolle": "besteller" if v["besteller"] == nr else "mitglied"})
        elif v.get("status") == "angefragt" and v["mitglied"] == nr:
            out["eingehend"].append({"vid": v["id"], "nr": v["besteller"], "name": _name(_person(st, v["besteller"]))})
        elif v.get("status") == "angefragt" and v["besteller"] == nr:
            out["ausgehend"].append({"vid": v["id"], "nr": v["mitglied"]})
    return out


# -- MP7: Spieltage zur Bewerbung -----------------------------------------------------------------------------------
def spieltage(store, jetzt: datetime) -> list[dict]:
    """Spieltage mit offenem HSV-Formular (MP9) bzw. vom CEO geoeffnet, mit Frist fuer Mitglieder (E20)."""
    from .ofc_hsv import _kennung_text, stand_lesen
    ang = stand_lesen(store)["angebote"]
    ueber = stand(store)["spiele"]
    out = []
    for k in sorted(set(ang) | set(ueber), key=lambda k: (k.startswith("P"), k.zfill(3))):
        a, u = ang.get(k, {}), ueber.get(k, {})
        frist = u.get("frist") or ""
        if not frist and a.get("frist"):
            try:
                frist = (date.fromisoformat(a["frist"][:10]) - timedelta(days=FRIST_VORLAUF_TAGE)).isoformat()
            except ValueError:
                frist = ""
        offen = u["offen"] if isinstance(u.get("offen"), bool) else a.get("status") == "offen"
        laeuft = bool(offen) and (not frist or jetzt.date().isoformat() <= frist)
        out.append({"kennung": k, "titel": _kennung_text(k), "gegner": a.get("gegner", ""), "heim": a.get("heim"),
                    "von": a.get("von", ""), "bis": a.get("bis", ""), "frist": frist, "hsv_frist": a.get("frist", ""),
                    "offen": laeuft, "geoeffnet": bool(offen), "hinweis": str(u.get("hinweis") or "")[:300],
                    "von_hand": isinstance(u.get("offen"), bool) or bool(u.get("frist"))})
    return out


def spiel_setzen(store, kennung: str, *, offen=None, frist: str | None = None, hinweis: str | None = None, von: str = "") -> dict:
    from .ofc_spielplan import kennung_gueltig
    k = str(kennung or "").strip().upper()
    if not kennung_gueltig(k):
        return {"ok": False, "hinweis": "Spieltag unbekannt."}
    d: dict = {"kennung": k}
    if offen is not None:
        d["offen"] = offen if isinstance(offen, bool) else None
    if frist is not None:
        if frist:
            try:
                date.fromisoformat(frist[:10])
            except ValueError:
                return {"ok": False, "hinweis": "Frist als JJJJ-MM-TT."}
        d["frist"] = frist[:10]
    if hinweis is not None:
        d["hinweis"] = str(hinweis).strip()[:300]
    store.erfassen("ofc_bewerbung_spiel", d, von=von)
    return {"ok": True}


def berechtigung(st: dict, p: dict, beitraege: dict, heute: date) -> list[str]:
    """E19: Gruende, warum sich jemand (noch) nicht bewerben kann; leer = darf."""
    from .ofc_bereich import zugelassen
    g = []
    if not zugelassen(p, heute) or p.get("status") != "mitglied" or p.get("kuendigung_angefragt"):
        return ["Mitgliedschaft nicht aktiv."]
    if not _ticket_art(p):
        g.append("Bewerben können sich Gold- und Fördermitglieder.")
    if not str(p.get("hsv_nr") or "").strip():
        g.append("HSV-Mitgliedsnummer fehlt (unter „Meine Daten“ eintragen).")
    m = (beitraege.get(heute.year) or {}).get(str(p.get("nummer")))
    if m and m.get("status") in ("offen", "teilweise"):
        g.append(f"Beitrag {heute.year} ist noch offen (Verwendungszweck {heute.year}-{p.get('nummer')}).")
    return g


def bewerben(store, nr: str, kennung: str, fuer: list[str], jetzt: datetime, *, beitraege: dict | None = None) -> dict:
    """Bewerbung fuer sich und/oder verbundene Mitglieder (1 Karte je Person)."""
    st, b = store.stand(), stand(store)
    sp = next((x for x in spieltage(store, jetzt) if x["kennung"] == kennung), None)
    if not sp or not sp["offen"]:
        return {"ok": False, "grund": "zu", "fehler": {"_": "Für dieses Spiel ist keine Bewerbung (mehr) möglich."}}
    if beitraege is None:
        from .ofc_bereich import _beitraege
        beitraege = _beitraege(st, jetzt.date())
    erlaubt = {nr, *verbunden_mit(b, nr)}
    fuer = [f for f in dict.fromkeys(str(x) for x in fuer or []) if f]
    if not fuer:
        return {"ok": False, "grund": "fehler", "fehler": {"_": "Bitte mindestens eine Person auswählen."}}
    if any(f not in erlaubt for f in fuer):
        return {"ok": False, "grund": "fehler", "fehler": {"_": "Nur für dich und verbundene Mitglieder."}}
    fehler, neu = {}, []
    for f in fuer:
        p = _person(st, f)
        gruende = berechtigung(st, p, beitraege, jetzt.date()) if p else ["unbekannt"]
        x = b["bewerbungen"].get(f"{kennung}|{f}")
        if gruende:
            fehler[f] = f"{_name(p)}: " + " ".join(gruende)
        elif x and x.get("status") in ("beworben", "zugeteilt"):
            fehler[f] = f"{_name(p)} ist für dieses Spiel schon angemeldet."
        else:
            neu.append(f)
    if fehler:
        return {"ok": False, "grund": "fehler", "fehler": {"_": " ".join(fehler.values())}}
    for f in neu:
        store.erfassen("ofc_bewerbung", {"kennung": kennung, "mitglied": f, "besteller": nr, "status": "beworben"}, von=f"portal:{nr}")
    return {"ok": True, "grund": "beworben", "anzahl": len(neu)}


def zurueckziehen(store, nr: str, kennung: str, mitglied: str, jetzt: datetime) -> dict:
    b = stand(store)
    x = b["bewerbungen"].get(f"{kennung}|{mitglied}")
    sp = next((s for s in spieltage(store, jetzt) if s["kennung"] == kennung), None)
    if not x or x.get("status") != "beworben" or nr not in (x.get("besteller"), x.get("mitglied")):
        return {"ok": False, "grund": "fehler", "fehler": {"_": "Keine offene Bewerbung."}}
    if not sp or not sp["offen"]:
        return {"ok": False, "grund": "fehler", "fehler": {"_": "Die Frist ist vorbei – bitte an moin@hsvinside.de schreiben."}}
    store.erfassen("ofc_bewerbung", {"kennung": kennung, "mitglied": mitglied, "status": "zurueckgezogen"}, von=f"portal:{nr}")
    return {"ok": True, "grund": "zurueckgezogen"}


def bewerbungen_fuer(st: dict, b: dict, nr: str) -> dict:
    """Fuer den Auszug: je Spieltag die Bewerbungen, die dieses Mitglied betreffen (als Besteller oder selbst)."""
    out: dict = {}
    for x in b["bewerbungen"].values():
        if x.get("status") == "zurueckgezogen" or nr not in (x.get("besteller"), x.get("mitglied")):
            continue
        out.setdefault(x["kennung"], []).append({"mitglied": x["mitglied"], "name": _name(_person(st, x["mitglied"])),
                                                 "status": x["status"], "besteller": x.get("besteller", ""),
                                                 "besteller_name": _name(_person(st, x.get("besteller", "")))})
    return out


# -- CEO: Liste je Spieltag und Vergabe (E21) -----------------------------------------------------------------------
def liste(store, kennung: str) -> dict:
    st, b = store.stand(), stand(store)
    karten: dict = {}
    for t in st["tickets"].values():                                        # Hilfe: Karten dieser Saison bisher
        for n in {t.get("mitglied") or "", t.get("inhaber") or "" if t.get("begleit") else ""} - {""}:
            karten[n] = karten.get(n, 0) + 1
    ls = laut_spiel(st, kennung)
    out = []
    for x in b["bewerbungen"].values():
        if x["kennung"] != kennung or x.get("status") == "zurueckgezogen":
            continue
        p = _person(st, x["mitglied"]) or {}
        vorschlag = ("zugeteilt" if _nr(x["mitglied"]) in ls["inhaber"] else "abgesagt") if ls["tickets"] else ""
        out.append({"id": x["id"], "mitglied": x["mitglied"], "name": _name(p), "hsv_nr": p.get("hsv_nr", ""),
                    "besteller": x.get("besteller", ""), "besteller_name": _name(_person(st, x.get("besteller", ""))),
                    "status": x["status"], "beworben_am": x.get("beworben_am", x["erstellt"]), "karten_saison": karten.get(x["mitglied"], 0),
                    "laut_spiel": vorschlag})
    out.sort(key=lambda x: (x["besteller"] if x["besteller"] else x["mitglied"], x["besteller"] != x["mitglied"], x["beworben_am"]))
    beworben = {_nr(x["mitglied"]) for x in out}
    ohne = sorted(_name(_person(st, n)) or n for n in ls["inhaber"] - beworben)
    return {"ok": True, "kennung": kennung, "bewerbungen": out, "anzahl": len(out),
            "zugeteilt": sum(1 for x in out if x["status"] == "zugeteilt"),
            "spiel": {"tickets": ls["tickets"], "spiele": ls["spiele"], "ohne_bewerbung": ohne}}


def _nr(n) -> str:
    """Mitgliedsnummer vergleichbar machen: „0004“ == „4“."""
    n = re.sub(r"\s+", "", str(n or ""))
    return str(int(n)) if n.isdigit() else n.upper()


def laut_spiel(st: dict, kennung: str) -> dict:
    """CEO 2026-12-02: Zuteilung aus den Namen ablesen, die der CEO am Spiel eintraegt. Ticket-Inhaber = die gemerkte
    Mitgliedsnummer am Ticket bzw. bei einer Begleitkarte der Inhaber (Nummer oder Personen-ID). Nur Vorschlag -- gespeichert
    wird erst mit „Vergabe speichern“. Ohne eingetragene Tickets kein Vorschlag (niemand bekommt vorschnell eine Absage)."""
    from .ofc_spielplan import kennung as spiel_kennung
    k = str(kennung or "").strip().upper()
    sids = {sid for sid, s in (st.get("spiele") or {}).items() if k and spiel_kennung(s)["kennung"] == k}
    pid_nr = {pid: p.get("nummer", "") for pid, p in (st.get("verzeichnis") or {}).items()}
    inhaber, n = set(), 0
    for t in (st.get("tickets") or {}).values():
        if t.get("spiel") not in sids:
            continue
        n += 1
        wer = (t.get("inhaber") or "") if t.get("begleit") else (t.get("mitglied") or "")
        wer = pid_nr.get(wer, wer)
        if _nr(wer):
            inhaber.add(_nr(wer))
    return {"tickets": n, "spiele": len(sids), "inhaber": inhaber}


def csv_liste(store, kennung: str) -> bytes:
    import csv
    import io
    f = io.StringIO()
    w = csv.writer(f, delimiter=";")
    w.writerow(["Name", "HSV-Mitgliedsnummer", "HSVInside-Nummer", "bestellt über", "Status", "beworben am"])
    for x in liste(store, kennung)["bewerbungen"]:
        w.writerow([x["name"], x["hsv_nr"], x["mitglied"], x["besteller_name"] if x["besteller"] != x["mitglied"] else "",
                    x["status"], x["beworben_am"][:10]])
    return ("﻿" + f.getvalue()).encode("utf-8")


def vergeben(store, kennung: str, zuteilung: dict, *, von: str = "") -> dict:
    b = stand(store)
    n = 0
    for bid, status in (zuteilung or {}).items():
        x = b["bewerbungen"].get(bid)
        if not x or x["kennung"] != kennung or status not in ("zugeteilt", "abgesagt", "beworben") or x.get("status") == status \
                or x.get("status") == "zurueckgezogen":
            continue
        store.erfassen("ofc_bewerbung", {"kennung": kennung, "mitglied": x["mitglied"], "status": status}, von=von)
        n += 1
    return {"ok": True, "geaendert": n}


# -- Mails (nur mit freigegebenen Texten, Einstellung `texte_mp78`) --------------------------------------------------
_GRUSS = "Viele Grüße\nHSVInside – Offizieller Fanclub des Hamburger SV\n"


def texte_frei(st: dict) -> bool:
    return (st.get("einstellungen") or {}).get("texte_mp78") is True


def m10(vorname: str, besteller: str, nummer: str) -> tuple[str, str]:
    return ("HSVInside: Anfrage zum Mitbestellen von Karten",
            f"Moin {vorname},\n\n{besteller} (Mitgliedsnummer {nummer}) möchte sich künftig auch für dich auf Karten "
            "bewerben und deine Karten mitbezahlen. Ob du das möchtest, entscheidest du im Mitgliederbereich unter "
            "„Karten“ → „Mitbestellen“ (annehmen oder ablehnen).\n\nDu kennst die Person nicht? Dann lehne einfach ab.\n\n" + _GRUSS)


def m11(vorname: str, andere: str) -> tuple[str, str]:
    return ("HSVInside: Mitbestellen beendet",
            f"Moin {vorname},\n\ndie Verbindung zum Mitbestellen mit {andere} wurde beendet. Bewerbungen für Karten laufen ab "
            "jetzt wieder getrennt.\n\n" + _GRUSS)


def m13(vorname: str, spiel: str, zu: list[str], ab: list[str]) -> tuple[str, str]:
    t = f"Moin {vorname},\n\nhier das Ergebnis deiner Kartenbewerbung für {spiel}:\n\n"
    if zu:
        t += "Karte bekommen:\n" + "".join(f"- {n}\n" for n in zu) + "\n"
    if ab:
        t += "Leider keine Karte (das Kontingent des HSV war zu klein):\n" + "".join(f"- {n}\n" for n in ab) + "\n"
    if zu:
        t += ("Die Zahlungsaufforderung mit Betrag und Verwendungszweck kommt, sobald wir die Karten bestellt haben. Bitte "
              "zahle dann innerhalb von 7 Tagen.\n\n")
    return f"HSVInside: Deine Kartenbewerbung – {spiel}", t + _GRUSS


def vergabe_mails(store, postfach, kennung: str, spiel: str, *, von: str = "") -> dict:
    """Je Besteller EINE Mail mit allen Personen (E25). Nur mit freigegebenen Texten; jede Bewerbung nur einmal."""
    st = store.stand()
    if not texte_frei(st):
        return {"ok": False, "hinweis": "Mailtexte für Bewerbungen sind noch nicht freigegeben."}
    gesendet = {(m.get("kennung"), m.get("mitglied"), m.get("status")) for m in (st.get("mails") or {}).values()
                if m.get("art") == "bewerbung"}
    gruppen: dict = {}
    for x in liste(store, kennung)["bewerbungen"]:
        if x["status"] in ("zugeteilt", "abgesagt") and (kennung, x["mitglied"], x["status"]) not in gesendet:
            gruppen.setdefault(x["besteller"] or x["mitglied"], []).append(x)
    n = 0
    for best, xs in gruppen.items():
        p = _person(st, best)
        if not p or "@" not in str(p.get("email") or ""):
            continue
        betreff, text = m13(p.get("vorname", ""), spiel, [x["name"] for x in xs if x["status"] == "zugeteilt"],
                            [x["name"] for x in xs if x["status"] == "abgesagt"])
        try:
            ok = bool(postfach.mail_senden(p["email"], betreff, text, bestaetigt=True, ofc_freigabe=True).get("ok"))
        except Exception:
            ok = False
        for x in xs:
            store.erfassen("ofc_mail", {"id": "M-" + uuid.uuid4().hex[:10], "art": "bewerbung", "kennung": kennung,
                                        "mitglied": x["mitglied"], "nummer": best, "status": x["status"] if ok else "fehler"}, von=von)
        n += ok
    return {"ok": True, "gesendet": n}


def verbindung_mail(store, postfach, v: dict, art: str) -> bool:
    """M10 an die angefragte Person bzw. M11 an die jeweils andere Seite -- nur mit freigegebenen Texten."""
    st = store.stand()
    if not texte_frei(st) or postfach is None:
        return False
    if art == "anfrage":
        an, b = _person(st, v["mitglied"]), _person(st, v["besteller"])
        betreff, text = m10((an or {}).get("vorname", ""), _name(b), v["besteller"])
    else:
        durch = v.get("durch", "")
        ziel = v["mitglied"] if durch == v["besteller"] else v["besteller"]
        andere = v["besteller"] if ziel == v["mitglied"] else v["mitglied"]
        an = _person(st, ziel)
        betreff, text = m11((an or {}).get("vorname", ""), _name(_person(st, andere)))
    if not an or "@" not in str(an.get("email") or ""):
        return False
    try:
        return bool(postfach.mail_senden(an["email"], betreff, text, bestaetigt=True, ofc_freigabe=True).get("ok"))
    except Exception:
        return False
