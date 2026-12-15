"""OFC_ROADMAP O1: Speicher des Fanclubs (Spiele, Rechnungen, Tickets) -- getrennt von der Buchhaltung.

- Ablage `fanclub/log.jsonl` auf der NAS (nicht im Git, Backup wie die anderen NAS-Daten), nur Ereignisse anhaengen:
  `ofc_spiel` (Spiel anlegen/aktualisieren), `ofc_ticket` (Ticket anlegen/aktualisieren). Der Stand ergibt sich aus der
  Faltung (spaetere Felder ueberschreiben fruehere).
- **Import** aus dem Saison-Ordner (`ofc.ordner_lesen`): `import_plan` zeigt, was neu/anders waere (Dry-Run), `import_anwenden`
  schreibt genau diese Ereignisse. Namen aus den Dateinamen werden **nur beim ersten Erfassen** eines Tickets uebernommen --
  danach gilt der Name in LUNA (ab O2 im Reiter aenderbar).
- Spiel-ID = Ordnername (bleibt beim Verschieben nach `Abgeschlossen` gleich).
- Keine Namen in Protokollen; nichts wird auf der Freigabe geaendert (O1 liest nur).
- O2: Name je Ticket aendern (`namen_plan` = Vorschau, `namen_setzen`, `rueckgaengig`); die Ticket-Datei wird nach
  `<Rechnungsnr>-<Pos>[A|B]-<Name>.pdf` umbenannt -- nie geloescht, nie ueberschrieben. Ereignis `ofc_name`
  (alt -> neu, Datei alt -> neu) = Protokoll und Grundlage fuer „Rueckgaengig“.
"""
from __future__ import annotations

import json
import os
import re
import threading
from datetime import date, datetime, timezone
from pathlib import Path

from . import ofc

_LOCK = threading.Lock()
SPIEL_FELDER = ("ordner", "pfad", "abgeschlossen", "spiel", "heim", "gast", "gegner", "heimspiel", "wettbewerb", "saison",
                "spieltag", "uhrzeit", "ort", "rechnungen")
TICKET_FELDER = ("spiel", "rechnungsnr", "pos", "block", "preisgruppe", "reihe", "sitz", "preis_cent", "datei", "ohne_rechnung")


class OfcStore:
    def __init__(self, ordner: Path):
        self.dir = Path(ordner)
        self.pfad = self.dir / "log.jsonl"

    def eintraege(self) -> list[dict]:
        if not self.pfad.exists():
            return []
        return [json.loads(z) for z in self.pfad.read_text(encoding="utf-8").splitlines() if z.strip()]

    def erfassen(self, typ: str, daten: dict, *, von: str = "") -> dict:
        e = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "typ": typ, "von": von, "daten": daten}
        with _LOCK:
            self.dir.mkdir(parents=True, exist_ok=True)
            with self.pfad.open("a", encoding="utf-8") as f:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        return e

    def stand(self) -> dict:
        spiele: dict = {}
        tickets: dict = {}
        zahlungen: dict = {}
        eingaenge: dict = {}
        aliase: dict = {}
        beitrag_status: dict = {}                                   # OFC-Kasse KA2: "nummer|jahr" -> {status, ts}
        beitrag_aliase: dict = {}                                   # KA1: Zahler (normiert) -> [Mitgliedsnummern]
        kasse: dict = {}                                            # KA3: Handbuchungen/Importzeilen (id -> Buchung)
        kasse_start: list = []                                      # KA3: Anfangsbestand (Historie, letzter gilt)
        kasse_kat: dict = {}                                        # KA3: Kategorie je Quelle (umgestellt per Klick)
        kasse_importe: dict = {}                                    # KA4: CSV-Importlaeufe
        einstellungen: dict = {}
        mails: dict = {}                                            # OFC_TICKETVERSAND TV3: gesendete Mails
        personen: dict = {}                                         # TV3b: externe Personen G<Nr> (Name, E-Mail)
        verzeichnis: dict = {}                                      # OFC_MITGLIEDER MV1: Mitglieder in LUNA (id -> Datensatz)
        abgelegt: dict = {}                                         # Mail-Ablage: Message-ID -> {art, ordner, ts}
        satzung: dict = {}                                          # OFC_PORTAL MP0a: Satzungsfassungen (id -> Fassung)
        beitrag_laeufe: dict = {}                                   # OFC_BEITRAGSLAUF B2: "art|jahr" -> letzter Lauf-Stand
        bewegungen: dict = {}                                       # KA7: weitere PayPal-Bewegungen aus Mails (id -> Stand)
        bewegung_regeln: dict = {}                                  # KA7: Haendler (normiert) -> gelernte Kategorie
        letzter_import = ""
        for i, e in enumerate(self.eintraege()):
            d, t = e["daten"], e["typ"]
            if t == "ofc_spiel":
                spiele.setdefault(d["id"], {"id": d["id"]}).update({k: v for k, v in d.items() if k != "id"})
            elif t == "ofc_ticket":
                tickets.setdefault(d["ticketnr"], {"ticketnr": d["ticketnr"]}).update({k: v for k, v in d.items() if k != "ticketnr"})
            elif t == "ofc_import":
                letzter_import = e["ts"]
            elif t == "ofc_zahlung":
                z = zahlungen.setdefault(d["id"], {"id": d["id"]})
                z.update({k: v for k, v in d.items() if k not in ("id", "hand_aktion", "grund")})
                if d.get("hand_aktion"):                            # E1/E2: Verlauf der Hand-Aenderungen (nichts geloescht)
                    z.setdefault("verlauf", []).append({"aktion": d["hand_aktion"], "grund": d.get("grund", ""),
                                                        "ts": e["ts"], "von": e.get("von", "")})
            elif t == "ofc_eingang":
                eingaenge.setdefault(d["id"], {"id": d["id"]}).update({k: v for k, v in d.items() if k != "id"})
            elif t == "ofc_alias":
                lst = aliase.setdefault(d["zahler"], [])
                if d["name"] not in lst:
                    lst.append(d["name"])
            elif t == "ofc_beitrag":
                beitrag_status[f"{d['nummer']}|{d['jahr']}"] = {"status": d["status"], "ts": e["ts"], "von": e.get("von", "")}
            elif t == "ofc_beitrag_alias":
                lst = beitrag_aliase.setdefault(d["zahler"], [])
                if d["nummer"] not in lst:
                    lst.append(d["nummer"])
            elif t == "ofc_kasse":
                kasse.setdefault(d["id"], {"id": d["id"], "ts": e["ts"]}).update({k: v for k, v in d.items() if k != "id"})
            elif t == "ofc_kasse_start":
                kasse_start.append(d | {"ts": e["ts"]})
            elif t == "ofc_kasse_kat":
                kasse_kat[d["quelle"]] = d["kategorie"]
            elif t == "ofc_kasse_import":
                kasse_importe.setdefault(d["id"], {"id": d["id"], "ts": e["ts"]}).update({k: v for k, v in d.items() if k != "id"})
            elif t == "ofc_einstellung":
                einstellungen.update(d)
            elif t == "ofc_wallet":                                 # OFC_TICKETVERSAND TV1: Wallet-Link je Ticket
                tk = tickets.setdefault(d["ticketnr"], {"ticketnr": d["ticketnr"]})
                tk.update(wallet=d.get("url", ""), wallet_quelle=d.get("quelle", ""))
            elif t == "ofc_verzeichnis":                            # OFC_MITGLIEDER MV1: eigenes Mitgliederverzeichnis
                verzeichnis.setdefault(d["id"], {"id": d["id"]}).update({k: v for k, v in d.items() if k != "id"})
            elif t == "ofc_person":                                 # TV3b: externe Person (G<Nr>), kein Mitglied
                personen.setdefault(d["id"], {"id": d["id"]}).update({k: v for k, v in d.items() if k != "id"})
            elif t == "ofc_bezahlt":                                # TV3c/TV6: von Hand bezahlt, nicht bezahlt oder zurueckgenommen
                tk = tickets.setdefault(d["ticketnr"], {"ticketnr": d["ticketnr"]})
                tk["hand_bezahlt"] = d | {"ts": e["ts"], "von": e.get("von", "")}
                tk.setdefault("hand_verlauf", []).append(tk["hand_bezahlt"])
            elif t == "ofc_satzung":                                # MP0a: Fassung anlegen/Entwurf aendern
                satzung.setdefault(d["id"], {"id": d["id"], "ts": e["ts"]}).update({k: v for k, v in d.items() if k != "id"})
            elif t == "ofc_satzung_freigabe":                       # MP0a: CEO-Freigabe (Vorstandsbeschluss)
                f = satzung.setdefault(d["id"], {"id": d["id"]})
                f.update(freigegeben_am=d.get("datum", ""), freigegeben_ts=e["ts"], freigabe_seq=i)
            elif t == "ofc_bewegung":
                bewegungen.setdefault(d["id"], {"id": d["id"], "ts": e["ts"]}).update({k: v for k, v in d.items() if k != "id"})
            elif t == "ofc_bewegung_regel":
                bewegung_regeln[d["name"]] = d["kategorie"]
            elif t == "ofc_beitrag_lauf":                           # B2: Versandlauf gestartet/angehalten/fertig
                lf = beitrag_laeufe.setdefault(f"{d['art']}|{d['jahr']}", {"art": d["art"], "jahr": d["jahr"], "nummern": []})
                lf.update(aktion=d["aktion"], ts=e["ts"], von=e.get("von", ""))
                if d["aktion"] == "start":
                    lf.update(nummern=list(d.get("nummern") or []), gestartet=e["ts"])
            elif t == "ofc_mail_abgelegt":                          # Mail-Ablage (CEO 2026-11-30): nur Message-ID, Art, Ordner
                abgelegt[d["message_id"]] = d | {"ts": e["ts"]}
            elif t == "ofc_mail":                                   # TV3: Versandprotokoll (ohne Mailtext)
                mails[d["id"]] = d | {"ts": e["ts"], "seq": i}
            elif t == "ofc_inhaber":                                # OFC_PORTAL MP1a: Begleitkarte (Inhaber != Besteller)
                tk = tickets.setdefault(d["ticketnr"], {"ticketnr": d["ticketnr"]})
                tk.update(begleit=bool(d.get("begleit")), inhaber=d.get("inhaber", "") if d.get("begleit") else "")
            elif t == "ofc_uebertragung":                           # OFC_PORTAL MP1: Ticket an andere Person uebertragen
                tk = tickets.setdefault(d["ticketnr"], {"ticketnr": d["ticketnr"]})
                tk.setdefault("uebertragungen", []).append(d | {"ts": e["ts"], "von": e.get("von", ""), "seq": i})
                tk["uebertragen_ts"], tk["uebertragen_seq"] = e["ts"], i
            elif t == "ofc_mitglied":                               # TV2: Mitgliedsnummer je Ticket (leer = Gast)
                tickets.setdefault(d["ticketnr"], {"ticketnr": d["ticketnr"]})["mitglied"] = d.get("nummer", "")
            elif t == "ofc_name":
                tk = tickets.setdefault(d["ticketnr"], {"ticketnr": d["ticketnr"]})
                tk.update(name=d["name_neu"], datei=d["datei_neu"])
                tk["letzte_aenderung"] = {"ts": e["ts"], "seq": i, "name_alt": d["name_alt"], "datei_alt": d["datei_alt"],
                                          "name_neu": d["name_neu"], "datei_neu": d["datei_neu"]}
        return {"spiele": spiele, "tickets": tickets, "zahlungen": zahlungen, "eingaenge": eingaenge, "aliase": aliase,
                "beitrag_status": beitrag_status, "beitrag_aliase": beitrag_aliase, "kasse": kasse, "kasse_start": kasse_start,
                "kasse_kat": kasse_kat, "kasse_importe": kasse_importe, "einstellungen": einstellungen, "mails": mails, "personen": personen, "verzeichnis": verzeichnis,
                "abgelegt": abgelegt, "satzung": satzung, "beitrag_laeufe": beitrag_laeufe,
                "bewegungen": bewegungen, "bewegung_regeln": bewegung_regeln, "letzter_import": letzter_import}


# -- Import -------------------------------------------------------------------------------------------------------------
def _spiel_aus_ordner(d: dict, pfad: str, fertig: bool) -> dict:
    rgs = [rg for rg in d.get("rechnungs_liste", []) if rg.get("erkannt") or rg.get("rechnungsnr")]
    haupt = next((rg for rg in rgs if rg.get("erkannt")), rgs[0] if rgs else {})
    s = {"id": d["ordner"], "ordner": d["ordner"], "pfad": pfad, "abgeschlossen": fertig,
         "rechnungen": [{k: rg.get(k, "") for k in ("rechnungsnr", "auftragsnr", "kundennr", "datum", "summe_cent", "anzahl",
                                                    "zahlart", "datei")} for rg in rgs]}
    for k in ("spiel", "heim", "gast", "gegner", "heimspiel", "wettbewerb", "saison", "spieltag", "uhrzeit", "ort"):
        s[k] = haupt.get(k, "" if k != "heimspiel" else None)
    if not s["spiel"]:
        s["spiel"] = d["ordner"]                                   # ohne Rechnung: Ordnername als Titel
    return s


def _tickets_aus_ordner(d: dict, spiel_id: str) -> list[dict]:
    pos = {t["ticketnr"]: t for rg in d.get("rechnungs_liste", []) for t in rg.get("tickets", [])}
    out, gesehen = [], set()
    for f in d["tickets"]:
        nr = f["ticketnr"]
        if not nr or nr in gesehen:
            continue
        gesehen.add(nr)
        p = pos.get(nr, {})
        rnr, _, posnr = nr.partition("-")
        out.append({"ticketnr": nr, "spiel": spiel_id, "rechnungsnr": rnr, "pos": int(posnr) if posnr.isdigit() else 0,
                    "block": p.get("block", ""), "preisgruppe": p.get("preisgruppe", ""), "reihe": p.get("reihe", ""),
                    "sitz": p.get("sitz", ""), "preis_cent": p.get("preis_cent", 0), "datei": f["datei"],
                    "ohne_rechnung": not p, "_name_datei": f.get("name", "")})
    for nr, p in pos.items():                                       # in der Rechnung, aber keine Datei im Ordner
        if nr not in gesehen:
            out.append({"ticketnr": nr, "spiel": spiel_id, "rechnungsnr": nr.split("-")[0], "pos": p["pos"],
                        "block": p["block"], "preisgruppe": p["preisgruppe"], "reihe": p["reihe"], "sitz": p["sitz"],
                        "preis_cent": p["preis_cent"], "datei": "", "ohne_rechnung": False, "_name_datei": ""})
    return out


def import_plan(store: OfcStore, saison: Path | None = None) -> dict:
    """Dry-Run: welche Spiele/Tickets waeren neu oder geaendert? -> {ok, spiele_neu, spiele_geaendert, tickets_neu,
    tickets_geaendert, namen_neu, ereignisse}. Nichts wird geschrieben."""
    saison = saison or ofc.nas_ordner()
    if not saison.is_dir():
        return {"ok": False, "hinweis": f"Saison-Ordner nicht gefunden ({saison.name}) -- Mount pruefen."}
    try:
        liste = ofc._spielordner(saison)
    except PermissionError:
        return {"ok": False, "hinweis": "Keine Leseberechtigung auf den Fanclub-Ordner (DSM: Benutzer nilskrueger berechtigen)."}
    st = store.stand()
    ev: list[tuple[str, dict]] = []
    sn, sg, tn, tg, nn, fehler = [], [], 0, 0, 0, []
    for ordner, fertig in liste:
        try:
            d = ofc.ordner_lesen(ordner)
        except Exception as exc:
            fehler.append({"ordner": ordner.name, "fehler": exc.__class__.__name__})
            continue
        pfad = f"{ofc.ABGESCHLOSSEN}/{ordner.name}" if fertig else ordner.name
        s = _spiel_aus_ordner(d, pfad, fertig)
        alt = st["spiele"].get(s["id"])
        if alt is None:
            ev.append(("ofc_spiel", s))
            sn.append(s["id"])
        else:
            diff = {k: s[k] for k in SPIEL_FELDER if alt.get(k) != s[k]}
            if diff:
                ev.append(("ofc_spiel", {"id": s["id"], **diff}))
                sg.append(s["id"])
        for t in _tickets_aus_ordner(d, s["id"]):
            name_datei = t.pop("_name_datei")
            alt_t = st["tickets"].get(t["ticketnr"])
            if alt_t is None:
                ev.append(("ofc_ticket", t | {"name": name_datei}))
                tn += 1
                nn += int(bool(name_datei))
            else:
                diff = {k: t[k] for k in TICKET_FELDER if alt_t.get(k) != t[k]}
                if diff:
                    ev.append(("ofc_ticket", {"ticketnr": t["ticketnr"], **diff}))
                    tg += 1
    return {"ok": True, "saison": saison.name, "spiele_neu": sn, "spiele_geaendert": sg, "tickets_neu": tn,
            "tickets_geaendert": tg, "namen_neu": nn, "fehler": fehler, "ereignisse": ev}


def import_anwenden(store: OfcStore, saison: Path | None = None, *, von: str = "") -> dict:
    plan = import_plan(store, saison)
    if not plan["ok"]:
        return plan
    for typ, daten in plan["ereignisse"]:
        store.erfassen(typ, daten, von=von)
    store.erfassen("ofc_import", {"saison": plan["saison"], "spiele_neu": len(plan["spiele_neu"]),
                                  "spiele_geaendert": len(plan["spiele_geaendert"]), "tickets_neu": plan["tickets_neu"],
                                  "tickets_geaendert": plan["tickets_geaendert"]}, von=von)
    return {k: v for k, v in plan.items() if k != "ereignisse"}


# -- Uebersicht -------------------------------------------------------------------------------------------------------
def _hinweise(s: dict, tks: list[dict], zahl: list[dict] | None = None) -> list[str]:
    h = []
    if zahl is not None and (s.get("rechnungen") or zahl):
        if not zahl and any(r.get("summe_cent") for r in s.get("rechnungen") or []):
            h.append("Eigene Zahlung nicht zugeordnet")
        if any(z.get("abbuchung") == "fehlgeschlagen" for z in zahl):
            h.append("Später bezahlen: Abbuchung fehlgeschlagen")
    if not s.get("rechnungen"):
        h.append("Rechnung fehlt im Ordner")
    ohne_rg = {t["rechnungsnr"] for t in tks if t.get("ohne_rechnung")}
    if ohne_rg and s.get("rechnungen"):
        h.append(f"{len(ohne_rg)} weitere Bestellung(en) ohne Rechnung")
    fehlt = sum(1 for t in tks if not t.get("datei"))
    if fehlt:
        h.append(f"{fehlt} Ticket-Datei(en) fehlen")
    ohne = sum(1 for t in tks if not t.get("name"))
    if ohne:
        h.append(f"{ohne} Ticket(s) ohne Namen")
    return h


def uebersicht(store: OfcStore, heute: date | None = None) -> dict:
    from .ofc_eingang import bezahlt_stand
    from .ofc_zahlung import zahlungs_status
    heute = heute or date.today()
    st = store.stand()
    zs = zahlungs_status(st, heute)
    bz = bezahlt_stand(st)["tickets"]
    je_z: dict = {}
    for z in zs:
        if z.get("spiel"):
            je_z.setdefault(z["spiel"], []).append(z)
    je: dict = {}
    for t in st["tickets"].values():
        je.setdefault(t["spiel"], []).append(t)
    spiele = []
    for s in st["spiele"].values():
        if s.get("verworfen"):
            continue
        tks = je.get(s["id"], [])
        tag = s.get("spieltag") or ""
        status = "abgeschlossen" if s.get("abgeschlossen") else ("vorbei" if tag and tag < heute.isoformat() else "offen")
        n_bez = sum(1 for t in tks if bz.get(t["ticketnr"], {}).get("bezahlt"))
        if status == "vorbei" and tks and n_bez == len(tks):
            status = "abschliessbar"                                   # O6/E7: Spieltag vorbei + alles bezahlt
        hinweise = _hinweise(s, tks, je_z.get(s["id"], []))
        if status == "offen" and tag:
            tage = (date.fromisoformat(tag) - heute).days
            ohne, unbez = sum(1 for t in tks if not t.get("name")), len(tks) - n_bez
            if 0 <= tage <= 3 and (ohne or unbez):                      # O6/E8: 3 Tage vorher nur im Reiter
                hinweise.insert(0, f"Spiel {'heute' if tage == 0 else 'in ' + str(tage) + ' Tag(en)'}: "
                                + " · ".join(x for x in (f"{ohne} ohne Namen" if ohne else "", f"{unbez} unbezahlt" if unbez else "") if x))
        spiele.append({k: s.get(k) for k in ("id", "spiel", "gegner", "heimspiel", "wettbewerb", "saison", "spieltag",
                                             "uhrzeit", "ort", "pfad")}
                      | {"status": status, "karten": len(tks), "mit_name": sum(1 for t in tks if t.get("name")),
                         "summe_cent": sum(r.get("summe_cent") or 0 for r in s.get("rechnungen") or []),
                         "bezahlt_cent": _bezahlt(je_z.get(s["id"], [])),
                         "karten_bezahlt": n_bez, "hinweise": hinweise,
                         "wallet": sum(1 for t in tks if t.get("wallet")), "mit_mitglied": sum(1 for t in tks if t.get("mitglied")),
                         "kennung": _kennung(s)["kennung"]})
    spiele.sort(key=lambda x: (x["status"] == "abgeschlossen", x.get("spieltag") or "9999"))
    offen = [x for x in spiele if x["status"] != "abgeschlossen"]
    return {"spiele": spiele, "letzter_import": st["letzter_import"],
            "verworfen": sorted(sid for sid, s in st["spiele"].items() if s.get("verworfen")),
            "zahlungen_offen": sum(1 for z in zs if z.get("zuordnung") == "offen"),
            "eingaenge_offen": sum(1 for e in st.get("eingaenge", {}).values() if e.get("zuordnung") == "offen"),
            "summe": {"spiele": len(spiele), "offen": len(offen), "karten": sum(x["karten"] for x in spiele),
                      "ohne_name": sum(x["karten"] - x["mit_name"] for x in offen),
                      "hinweise": sum(len(x["hinweise"]) for x in offen)}}


def spiel_detail(store: OfcStore, sid: str) -> dict | None:
    st = store.stand()
    s = st["spiele"].get(sid)
    if not s:
        return None
    from .ofc_eingang import bezahlt_stand
    from .ofc_zahlung import zahlungs_status
    bz = bezahlt_stand(st)["tickets"]
    tks = sorted((t | bz.get(t["ticketnr"], {}) for t in st["tickets"].values() if t["spiel"] == sid),
                 key=lambda t: (t["rechnungsnr"], t["pos"]))
    zahl = [z for z in zahlungs_status(st) if z.get("spiel") == sid]
    verlauf = [{"ticketnr": t["ticketnr"], "name": t.get("name", ""), **{k: h.get(k, "") for k in
                ("ts", "von", "bezahlt", "nicht_bezahlt", "art", "datum", "notiz")}}
               for t in tks for h in t.get("hand_verlauf") or []]
    verlauf = [x for _, x in sorted(enumerate(verlauf), key=lambda p: (p[1]["ts"], p[0]), reverse=True)]   # neueste oben
    from .ofc_zahlung import WEGE, auslagen
    ausl = {a["id"]: a for a in auslagen(st) if a["spiel_id"] == sid}
    for z in zahl:                                                       # E1/E2: Hand-Zahlung mit Weg und Erstattung
        if z.get("hand"):
            z["weg_text"] = WEGE.get(z.get("weg"), "")
            z["auslage"] = ausl.get(z["id"])
    zv = [{"zahlung": z["id"], "betrag_cent": z.get("betrag_cent", 0), **v} for z in st["zahlungen"].values()
          if z.get("hand") and z.get("spiel") == sid for v in z.get("verlauf") or []]
    zv = [x for _, x in sorted(enumerate(zv), key=lambda p: (p[1]["ts"], p[0]), reverse=True)]
    mails = [{k: m.get(k) for k in ("ts", "art", "nummer", "test", "status", "auto", "vor_zahlung")}
             | {"karten": len(m.get("tickets") or [])}
             for m in (st.get("mails") or {}).values() if m.get("spiel") == sid]   # Ganzseite: Mail-Protokoll ohne Adresse/Text
    mails = [x for _, x in sorted(enumerate(mails), key=lambda p: (p[1]["ts"] or "", p[0]), reverse=True)]   # neueste oben
    from .ofc_uebertragen import verlauf as _ue_verlauf
    return {"spiel": s | {"kennung": _kennung(s)}, "tickets": tks, "zahlungen": zahl, "bezahlt_cent": _bezahlt(zahl),
            "hinweise": _hinweise(s, tks, zahl), "hand_verlauf": verlauf, "zahlung_verlauf": zv, "mails": mails[:30],
            "uebertragungen": _ue_verlauf(st, sid)}


def _kennung(s: dict) -> dict:
    from .ofc_spielplan import kennung
    return kennung(s)


def mitglied_setzen(store: OfcStore, ticketnr: str, nummer: str, *, von: str = "") -> dict:
    """OFC_TICKETVERSAND TV2: Mitgliedsnummer am Ticket merken (leer = Gast/kein Mitglied). Nur wenn sie sich aendert."""
    tk = store.stand()["tickets"].get(ticketnr)
    if not tk:
        return {"ok": False, "hinweis": "Ticket nicht gefunden."}
    nummer = re.sub(r"\s+", "", str(nummer or ""))[:20]
    if (tk.get("mitglied") or "") == nummer:
        return {"ok": True, "geaendert": False}
    store.erfassen("ofc_mitglied", {"ticketnr": ticketnr, "nummer": nummer}, von=von)
    return {"ok": True, "geaendert": True}


def inhaber_setzen(store: OfcStore, ticketnr: str, begleit: bool, inhaber: str = "", *, von: str = "") -> dict:
    """OFC_PORTAL MP1a: Begleitkarte -- das Ticket gehoert einer anderen Person (Name auf dem Ticket), bestellt, bezahlt
    und zugestellt wird ueber den Besteller (`mitglied`). `inhaber` = optional Nummer/Person-ID der Begleitperson.
    Zahlung, Kasse, Zahlungsbitte und Ticketmail laufen unveraendert ueber den Besteller (eine Mail je Besteller)."""
    tk = store.stand()["tickets"].get(ticketnr)
    if not tk:
        return {"ok": False, "hinweis": "Ticket nicht gefunden."}
    begleit = bool(begleit)
    inhaber = re.sub(r"[^0-9A-Za-z-]", "", str(inhaber or ""))[:20] if begleit else ""
    if begleit and not (tk.get("mitglied") or "").strip():
        return {"ok": False, "hinweis": "Für eine Begleitkarte zuerst den Besteller wählen."}
    if begleit and inhaber and inhaber == tk.get("mitglied"):
        return {"ok": False, "hinweis": "Begleitperson und Besteller sind dieselbe Person."}
    if bool(tk.get("begleit")) == begleit and (tk.get("inhaber") or "") == inhaber:
        return {"ok": True, "geaendert": False}
    store.erfassen("ofc_inhaber", {"ticketnr": ticketnr, "begleit": begleit, "inhaber": inhaber}, von=von)
    return {"ok": True, "geaendert": True}


def bestellt_ueber(st: dict) -> dict:
    """MP1a/E14: Begleitperson (Nummer/ID) -> Besteller ihrer letzten Begleitkarte -- fuer den Vorschlag im Dialog."""
    out: dict = {}
    for t in st["tickets"].values():
        if t.get("begleit") and t.get("inhaber") and t.get("mitglied"):
            out[t["inhaber"]] = t["mitglied"]
    for v in (st.get("verbindungen_aktiv") or []):                       # OFC_PORTAL MP8/E22: verbundene Mitglieder
        out[v["mitglied"]] = v["besteller"]
    return out


_RE_MAIL = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+")


def person_speichern(store: OfcStore, vorname: str, nachname: str, email: str, pid: str = "", *, von: str = "") -> dict:
    """TV3b: externe Person (kein Mitglied) anlegen oder aendern. Gleiche E-Mail = dieselbe Person. -> {ok, id}"""
    vn, nn = name_sauber(vorname), name_sauber(nachname)
    mail = (email or "").strip()
    if not (vn or nn):
        return {"ok": False, "hinweis": "Vor- oder Nachname angeben."}
    if mail and not _RE_MAIL.fullmatch(mail):
        return {"ok": False, "hinweis": "E-Mail-Adresse ist ungültig."}
    pers = store.stand()["personen"]
    if pid and pid not in pers:
        return {"ok": False, "hinweis": "Person nicht gefunden."}
    if not pid and mail:
        pid = next((k for k, p in pers.items() if (p.get("email") or "").casefold() == mail.casefold()), "")
    if not pid:
        pid = "G" + str(1 + max((int(k[1:]) for k in pers if k[1:].isdigit()), default=0))
    alt = pers.get(pid, {})
    if (alt.get("vorname"), alt.get("nachname"), alt.get("email")) != (vn, nn, mail):
        store.erfassen("ofc_person", {"id": pid, "vorname": vn, "nachname": nn, "email": mail}, von=von)
    return {"ok": True, "id": pid}


BEZAHLT_ARTEN = {"bar": "Bar", "ueberweisung": "Überweisung", "paypal": "PayPal", "sonstiges": "Sonstiges"}


GRUND_MIN = 3                                            # TV6/E7: jede Hand-Aenderung braucht einen Grund


def bezahlt_markieren(store: OfcStore, ticketnrn: list[str], bezahlt: bool, *, nicht: bool = False, art: str = "bar",
                      datum: str = "", notiz: str = "", von: str = "") -> dict:
    """TV3c/TV6: Karten von Hand als bezahlt oder als NICHT bezahlt markieren (ueberstimmt auch eine zugeordnete
    PayPal-Zahlung) oder die Hand-Markierung zuruecknehmen (bezahlt=False, nicht=False). Immer mit Grund (E7). Nichts wird
    geloescht; die Kasse (= PayPal-Konto) und die Zuordnung der Eingaenge bleiben unberuehrt."""
    from datetime import date as _d
    st = store.stand()
    nrn = [n for n in dict.fromkeys(ticketnrn or []) if n in st["tickets"]]
    if not nrn:
        return {"ok": False, "hinweis": "Keine Karte gefunden."}
    grund = (notiz or "").strip()[:200]
    if len(grund) < GRUND_MIN:
        return {"ok": False, "hinweis": "Bitte einen Grund angeben (mindestens 3 Zeichen)."}
    if bezahlt and nicht:
        return {"ok": False, "hinweis": "Entweder bezahlt oder nicht bezahlt."}
    if bezahlt and art not in BEZAHLT_ARTEN:
        return {"ok": False, "hinweis": "Zahlart: Bar, Überweisung, PayPal oder Sonstiges."}
    datum = (datum or _d.today().isoformat())[:10]
    try:
        _d.fromisoformat(datum)
    except ValueError:
        return {"ok": False, "hinweis": "Datum als JJJJ-MM-TT."}
    n = 0
    for nr in nrn:
        alt = st["tickets"][nr].get("hand_bezahlt") or {}
        if bezahlt:
            if alt.get("bezahlt") and (alt.get("art"), alt.get("datum")) == (art, datum):
                continue
        elif nicht:
            if alt.get("nicht_bezahlt"):
                continue
        elif not alt.get("bezahlt") and not alt.get("nicht_bezahlt"):
            continue                                                 # nichts von Hand gesetzt -> nichts zurueckzunehmen
        store.erfassen("ofc_bezahlt", {"ticketnr": nr, "bezahlt": bool(bezahlt), "nicht_bezahlt": bool(nicht),
                                       "art": art if bezahlt else "", "datum": datum if bezahlt else "", "notiz": grund}, von=von)
        n += 1
    return {"ok": True, "geaendert": n}


def spieltag_setzen(store: OfcStore, sid: str, kennung: str, *, von: str = "") -> dict:
    """TV2/E2: Spieltag-Kennung eines Spiels von Hand (z. B. „11“, „P2“, „S1“); leer = wieder aus dem Spielplan."""
    from .ofc_spielplan import kennung_gueltig
    if sid not in store.stand()["spiele"]:
        return {"ok": False, "hinweis": "Spiel nicht gefunden."}
    k = (kennung or "").strip().upper()
    if k and not kennung_gueltig(k):
        return {"ok": False, "hinweis": "Erlaubt: 1–34 (Bundesliga), P1–P6 (Pokal) oder S1, S2 … (sonstige Spiele)."}
    store.erfassen("ofc_spiel", {"id": sid, "spieltag_nr": k}, von=von)
    return {"ok": True, "kennung": k}


def tickets_je_mitglied(store: OfcStore, nummer: str) -> dict:
    """TV2: alle Tickets eines Mitglieds (ueber die gemerkte Nummer) mit Spiel, Platz, Preis und Bezahlt-Stand."""
    from .ofc_eingang import bezahlt_stand
    st = store.stand()
    bz = bezahlt_stand(st)["tickets"]
    out = []
    for t in st["tickets"].values():
        if not nummer or (t.get("mitglied") or "") != nummer:
            continue
        s = st["spiele"].get(t.get("spiel"), {})
        b = bz.get(t["ticketnr"], {})
        out.append({"ticketnr": t["ticketnr"], "spiel_id": t.get("spiel"), "spiel": s.get("spiel", t.get("spiel", "")),
                    "spieltag": s.get("spieltag", ""), "kennung": _kennung(s)["kennung"] if s else "", "name": t.get("name", ""),
                    "block": t.get("block", ""), "reihe": t.get("reihe", ""), "sitz": t.get("sitz", ""),
                    "preis_cent": t.get("preis_cent") or 0, "bezahlt": bool(b.get("bezahlt")), "bezahlt_cent": b.get("bezahlt_cent", 0),
                    "wallet": bool(t.get("wallet")), "abgeschlossen": bool(s.get("abgeschlossen"))})
    out.sort(key=lambda x: x["spieltag"] or "9999", reverse=True)
    offen = sum(max(0, x["preis_cent"] - x["bezahlt_cent"]) for x in out if not x["bezahlt"])
    return {"ok": True, "nummer": nummer, "tickets": out, "anzahl": len(out), "offen_cent": offen,
            "spiele": len({x["spiel_id"] for x in out})}


def _bezahlt(zahl: list[dict]) -> int:
    return sum(-z["betrag_cent"] if z.get("art") == "erstattung" else z["betrag_cent"] for z in zahl)


def datei_pfad(store: OfcStore, sid: str, datei: str, saison: Path | None = None) -> Path | None:
    """Pfad einer Datei des Spiels auf der Freigabe -- nur Dateien, die das Spiel kennt (kein freier Pfad)."""
    saison = saison or ofc.nas_ordner()
    d = spiel_detail(store, sid)
    if not d or not datei:
        return None
    bekannt = {t["datei"] for t in d["tickets"] if t.get("datei")} | {r.get("datei") for r in d["spiel"].get("rechnungen") or []}
    if datei not in bekannt or "/" in datei or datei.startswith("."):
        return None
    p = (saison / d["spiel"]["pfad"] / datei).resolve()
    return p if p.is_file() and saison.resolve() in p.parents else None


# -- O2: Namen aendern und Dateien umbenennen ---------------------------------------------------------------------------
_VERBOTEN = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def name_sauber(name: str) -> str:
    """Name fuer LUNA und Dateiname: Leerraum zusammengefasst, Pfad-/Sonderzeichen raus, Umlaute bleiben, max. 80 Zeichen."""
    n = re.sub(r"\s+", " ", _VERBOTEN.sub(" ", name or "")).strip().strip(".").strip()
    return n[:80].strip()


def datei_fuer_name(ticketnr: str, datei_alt: str, name: str) -> str:
    """Neuer Dateiname; Rechnungsnr/Pos/Zusatz (A/B) aus dem bisherigen Dateinamen, sonst aus der Ticketnummer."""
    teile = ofc.datei_name(datei_alt) if datei_alt else {}
    kopf = f"{teile['rechnungsnr']}-{teile['pos']}{teile['zusatz']}" if teile else ticketnr
    return f"{kopf}-{name}.pdf" if name else f"{kopf}.pdf"


def _ordner_des_spiels(st: dict, sid: str, saison: Path) -> Path | None:
    s = st["spiele"].get(sid)
    if not s or not s.get("pfad"):
        return None
    o = (saison / s["pfad"]).resolve()
    return o if saison.resolve() in o.parents and o.is_dir() else None


def _gleich_ohne_gross(a: str, b: str) -> bool:
    return a.casefold() == b.casefold()


def namen_plan(store: OfcStore, ticketnr: str, name: str, saison: Path | None = None, *,
               datei_ziel: str | None = None, name_roh: bool = False) -> dict:
    """Dry-Run: aus welchem Namen/welcher Datei wird was? Prueft Datei vorhanden und Kollision. Schreibt nichts."""
    saison = saison or ofc.nas_ordner()
    st = store.stand()
    tk = st["tickets"].get(ticketnr)
    if not tk:
        return {"ok": False, "hinweis": "Ticket nicht gefunden."}
    neu = name if name_roh else name_sauber(name)
    alt_d = tk.get("datei", "")
    plan = {"ok": True, "ticketnr": ticketnr, "spiel": tk["spiel"], "name_alt": tk.get("name", ""), "name_neu": neu,
            "datei_alt": alt_d, "datei_neu": alt_d, "umbenennen": False}
    if not alt_d:                                                    # keine Datei im Ordner -> nur der Name in LUNA
        plan["hinweis"] = "Keine Ticket-Datei im Ordner – nur der Name in LUNA wird gespeichert."
        return plan
    ordner = _ordner_des_spiels(st, tk["spiel"], saison)
    if ordner is None or not (ordner / alt_d).is_file():
        return plan | {"ok": False, "hinweis": f"Datei „{alt_d}“ nicht gefunden – bitte zuerst „Ordner einlesen“."}
    ziel = datei_ziel if datei_ziel is not None else datei_fuer_name(ticketnr, alt_d, neu)
    if "/" in ziel or "\\" in ziel or ziel.startswith(".") or not ziel.lower().endswith(".pdf"):
        return plan | {"ok": False, "hinweis": "Ungültiger Dateiname."}
    plan["datei_neu"] = ziel
    if ziel != alt_d:
        kollision = [p.name for p in ordner.iterdir() if _gleich_ohne_gross(p.name, ziel) and p.name != alt_d]
        if kollision:
            return plan | {"ok": False, "hinweis": f"Im Ordner gibt es schon „{kollision[0]}“ – nichts geändert."}
        plan["umbenennen"] = True
    if plan["name_neu"] == plan["name_alt"] and not plan["umbenennen"]:
        plan["hinweis"] = "Keine Änderung."
    return plan


def _anwenden(store: OfcStore, plan: dict, saison: Path, von: str, rueck: bool) -> dict:
    if not plan["ok"] or (plan["name_neu"] == plan["name_alt"] and not plan["umbenennen"]):
        return plan
    with _LOCK:
        if plan["umbenennen"]:
            o = _ordner_des_spiels(store.stand(), plan["spiel"], saison)
            quelle, ziel = o / plan["datei_alt"], o / plan["datei_neu"]
            if ziel.exists() and not _gleich_ohne_gross(quelle.name, ziel.name):
                return plan | {"ok": False, "hinweis": "Zieldatei ist inzwischen vorhanden – nichts geändert."}
            try:
                os.rename(quelle, ziel)                              # nie loeschen; Kollision oben ausgeschlossen
            except OSError as exc:
                return plan | {"ok": False, "hinweis": f"Umbenennen nicht möglich ({exc.__class__.__name__}) – "
                                                       "Datei geöffnet oder keine Schreibrechte?"}
    store.erfassen("ofc_name", {k: plan[k] for k in ("ticketnr", "spiel", "name_alt", "name_neu", "datei_alt", "datei_neu")}
                   | {"rueckgaengig": rueck}, von=von)
    return plan | {"gespeichert": True}


def namen_setzen(store: OfcStore, ticketnr: str, name: str, saison: Path | None = None, *, von: str = "") -> dict:
    saison = saison or ofc.nas_ordner()
    return _anwenden(store, namen_plan(store, ticketnr, name, saison), saison, von, False)


def rueckgaengig_plan(store: OfcStore, ticketnr: str, saison: Path | None = None) -> dict:
    tk = store.stand()["tickets"].get(ticketnr) or {}
    la = tk.get("letzte_aenderung")
    if not la:
        return {"ok": False, "hinweis": "Keine Änderung zum Rückgängigmachen."}
    if la.get("seq", 0) < tk.get("uebertragen_seq", -1):                       # MP1: Name kam aus einer Uebertragung
        return {"ok": False, "hinweis": "Der Name kam aus einer Übertragung – bitte „Zurück an …“ nutzen."}
    return namen_plan(store, ticketnr, la["name_alt"], saison, name_roh=True,
                      datei_ziel=la["datei_alt"] if tk.get("datei") and la.get("datei_alt") else None)


def rueckgaengig(store: OfcStore, ticketnr: str, saison: Path | None = None, *, von: str = "") -> dict:
    saison = saison or ofc.nas_ordner()
    return _anwenden(store, rueckgaengig_plan(store, ticketnr, saison), saison, von, True)


def namen_vorschlaege(store: OfcStore, mitglieder: list[dict] | None = None) -> list[str]:
    """Mitglieder (OM) zuerst, dann bisher vergebene Namen -- ohne Dubletten."""
    out, gesehen = [], set()
    for n in [m.get("name", "") for m in (mitglieder or [])] + sorted(t.get("name", "") for t in store.stand()["tickets"].values()):
        k = n.strip().casefold()
        if n.strip() and k not in gesehen:
            gesehen.add(k)
            out.append(n.strip())
    return out


def spiel_verwerfen(store: OfcStore, sid: str, *, verworfen: bool = True, von: str = "") -> dict:
    """O3: Spiel im Reiter ausblenden (oder wieder zeigen). Nur ein Ereignis -- Ordner und Dateien bleiben unveraendert."""
    if sid not in store.stand()["spiele"]:
        return {"ok": False, "hinweis": "Spiel nicht gefunden."}
    store.erfassen("ofc_spiel", {"id": sid, "verworfen": verworfen}, von=von)
    return {"ok": True, "id": sid, "verworfen": verworfen}
