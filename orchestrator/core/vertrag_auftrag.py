"""VERTRAGSWERK V3 (CEO-Go 2026-12-15): Kooperationsvertrag je Auftrag.

- Text = gepruefte Vorlage `kooperation` (`VertragStore.in_kraft`), Platzhalter aus Auftrag, Kunde und Firmendaten; Rechte,
  Exklusivitaet und Skript aus den gewaehlten Zuschlaegen. Fehlt etwas, wird nicht gesendet (`pruefen` nennt es).
- Die AGB haengen immer an (der Vertrag verweist auf sie).
- Ereignisse in der Buchhaltungs-Kette: `auftrag_vertrag_versendet` (PDF unveraendert in der Firmenakte; gleicher Inhalt
  noch einmal gesendet = dieselbe Version), `auftrag_vertrag_unterschrieben`, `auftrag_vertrag_erledigt` (ohne Unterschrift).
- CEO-Entscheidungen 2026-12-15: eine Korrekturschleife; Anzeigen waehrend des Leistungszeitraums; Nutzungsrechte ab
  Veroeffentlichung des jeweiligen Inhalts, Exklusivitaet ab der ersten Veroeffentlichung.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from . import agb_anhang, tkp_abrechnung
from . import zahlungsbedingungen as zb
from .beleg_pdf import datum_de, eur, menge_text

_MONATE = re.compile(r"(\d+)\s*Monate?")


def _art(name: str) -> str:
    k = name.lower()
    return ("ausserhalb" if "außerhalb" in k else "anzeige" if "whitelist" in k or "paid" in k else "exklusiv" if "exklusiv" in k
            else "skript" if "skript" in k else "repost" if "nutzungsrecht" in k and "social" in k
            else "express" if "express" in k else "")


def _zuschlaege(a: dict) -> dict[str, str]:
    """Gewaehlte Zuschlaege -> {Art: Dauer}; erkannt am Namen aus dem Katalog."""
    out = {}
    for z in a.get("zuschlaege") or []:
        n = str(z.get("name") or "")
        if _art(n):
            m = _MONATE.search(n)
            out[_art(n)] = f"{m.group(1)} Monate" if m else ""
    return out


def nutzungsrechte(a: dict) -> str:
    z, teile = _zuschlaege(a), []
    if "repost" in z:
        teile.append("die Inhalte auf seinen eigenen Social-Media-Kanälen zu veröffentlichen (Repost)"
                     + (f", für {z['repost']} ab Veröffentlichung des jeweiligen Inhalts" if z["repost"] else ""))
    if "anzeige" in z:
        teile.append("die Inhalte über das Profil des Auftragnehmers als Anzeige zu schalten (Whitelisting/Paid Ads), "
                     + (f"für {z['anzeige']} ab Veröffentlichung" if z["anzeige"] else "während des Leistungszeitraums"))
    if "ausserhalb" in z:
        teile.append("die Inhalte außerhalb von Social Media zu nutzen; Medien und Dauer werden in Textform abgestimmt")
    if not teile:
        return ("Der Kunde darf die Original-Beiträge über die Funktionen der Plattform teilen. Weitere Nutzungsrechte sind "
                "nicht vereinbart.")
    return "Der Kunde erhält das einfache, nicht übertragbare Recht, " + "; ".join(
        f"({i}) {t}" for i, t in enumerate(teile, 1)) + "."


def exklusivitaet(a: dict) -> str:
    z = _zuschlaege(a)
    if "exklusiv" not in z:
        return "Eine Exklusivität ist nicht vereinbart."
    return (f"Der Auftragnehmer wirbt für {z['exklusiv'] or 'die Dauer des Leistungszeitraums'}"
            + (" ab der ersten Veröffentlichung" if z["exklusiv"] else "")
            + " auf seinen Kanälen nicht für unmittelbare Wettbewerber des Kunden aus derselben Branche.")


def freigabe(a: dict) -> str:
    t = ("Der Auftragnehmer legt das Konzept vor der Produktion zur Freigabe vor. Der Kunde gibt innerhalb von fünf Werktagen "
         "frei oder teilt Änderungswünsche mit; eine Korrekturschleife ist im Preis enthalten. Weitere Änderungen werden "
         "gesondert vereinbart.")
    return t + (" Der Wortlaut folgt dem abgestimmten Skript des Kunden." if "skript" in _zuschlaege(a)
                else " Die Gestaltung liegt in der redaktionellen Verantwortung des Auftragnehmers.")


def verguetung(a: dict) -> str:
    w = int(a.get("ware_cent") or 0)
    if not w:
        return eur(a["summe_cent"])
    g = a["summe_cent"] - w
    return (f"{eur(a['summe_cent'])}, davon {eur(w)} in Ware ({(a.get('ware') or {}).get('text', '')})"
            + (f" und {eur(g)} in Geld" if g else ""))


def werte(a: dict, firma: dict, fd: dict, *, datum: str) -> dict:
    anschrift = lambda x: ", ".join(t for t in (x.get("strasse"), f"{x.get('plz') or ''} {x.get('ort') or ''}".strip()) if t)
    lv, lb = a.get("leistung_von"), a.get("leistung_bis")
    inh = fd.get("inhaber") or ""
    return {
        "Auftragnehmer": (fd.get("firma") or "") + (f", Inh. {inh}" if inh else ""),
        "Auftragnehmer_Anschrift": ", ".join(x for x in (fd.get("zusatz"), anschrift(fd)) if x),
        "Kunde": firma.get("name") or "", "Kunde_Anschrift": anschrift(firma),
        "Auftrag": f"{a['nummer']} vom {datum_de(a['datum'])}",
        "Leistungen": "; ".join(f"{menge_text(p['menge'])} × {p['beschreibung']}" + (f" ({p['detail']})" if p.get("detail") else "")
                                for p in a["positionen"]),
        "Leistungszeitraum": (f"{datum_de(lv)} bis {datum_de(lb)}" if lv and lb else f"ab {datum_de(lv)}" if lv
                              else f"bis {datum_de(lb)}" if lb else "nach Absprache"),
        "Freigabe": freigabe(a), "Verguetung": verguetung(a),
        "Zahlungsbedingungen": " ".join(x for x in (tkp_abrechnung.angebot_text(a), zb.text(
            a.get("zahlung"), a["geld_cent"], ab_datum=a["datum"], basis_cent=a.get("vorkasse_basis_cent"))) if x),
        "Nutzungsrechte": nutzungsrechte(a), "Exklusivitaet": exklusivitaet(a),
        "Ort": fd.get("ort") or "", "Datum": datum_de(datum)}


FELD = {"Auftragnehmer": "Firmendaten: Firma", "Auftragnehmer_Anschrift": "Firmendaten: Anschrift", "Kunde": "Firmenname des Kunden",
        "Kunde_Anschrift": "Anschrift des Kunden", "Leistungen": "Positionen im Auftrag", "Zahlungsbedingungen": "Zahlungsbedingungen im Auftrag"}


def pruefen(a: dict, firma: dict, fd: dict, v: dict | None, agb: dict | None, *, datum: str) -> dict:
    """-> {werte, fehlt, hinweise, inhalt}. `fehlt` sperrt das Senden, `hinweise` nicht."""
    w = werte(a, firma, fd, datum=datum)
    fehlt, hinweise = [], []
    if a["status"] != "beauftragt":
        fehlt.append(f"Der Auftrag ist {'geliefert' if a['status'] == 'erledigt' else a['status']} – ein Vertrag geht nur zu laufenden Aufträgen")
    if not v:
        fehlt.append("geprüfte Vorlage „Kooperationsvertrag“ (Vertragswerk)")
    if not agb:
        fehlt.append("geprüfte AGB (Vertragswerk) – der Vertrag verweist auf sie")
    for p in (v or {}).get("platzhalter") or []:
        if not w.get(p):
            fehlt.append(FELD.get(p, p))
    for wer, x in (("des Kunden", firma), ("in den Firmendaten", fd)):
        for k, t in (("strasse", "Straße"), ("plz", "PLZ"), ("ort", "Ort")):
            if not str(x.get(k) or "").strip():
                fehlt.append(f"{t} {wer}")
    z = _zuschlaege(a)
    if not a.get("leistung_bis"):
        if "anzeige" in z and not z["anzeige"] or "exklusiv" in z and not z["exklusiv"]:
            fehlt.append("Leistungszeitraum (bis) – danach richten sich Anzeigen bzw. Exklusivität")
        else:
            hinweise.append("Kein Ende des Leistungszeitraums eingetragen.")
    if "ausserhalb" in z:
        hinweise.append("Nutzung außerhalb Social: Medien und Dauer noch in Textform abstimmen.")
    for n in (str(x.get("name") or "") for x in a.get("zuschlaege") or []):
        if not _art(n):
            (fehlt if re.search("recht|nutzung", n.lower()) else hinweise).append(
                f"Der Zuschlag „{n}“ kommt im Vertragstext nicht vor" + (" (Nutzungsrechte wären falsch beschrieben)"
                                                                         if re.search("recht|nutzung", n.lower()) else ""))
    inhalt = hashlib.sha256(json.dumps([(v or {}).get("version"), (agb or {}).get("version"),
                                        {k: x for k, x in w.items() if k != "Datum"}], sort_keys=True,
                                       ensure_ascii=False).encode()).hexdigest()
    return {"werte": w, "fehlt": list(dict.fromkeys(fehlt)), "hinweise": hinweise, "inhalt": inhalt}


def falte(a: dict, typ: str, d: dict, ts: str) -> None:
    """Teil von `AuftragBuch._falte`."""
    vt = a.setdefault("vertraege", [])
    if typ == "auftrag_vertrag_versendet":
        if vt and vt[-1]["version"] == d["version"]:             # dieselbe Fassung noch einmal geschickt
            vt[-1].setdefault("erneut", []).append({"ts": ts, "an": d.get("an", "")})
            return
        vt.append({k: d.get(k) for k in ("version", "akte_id", "sha256", "inhalt", "vorlage", "agb", "an", "betreff", "mit_ab")} | {"ts": ts})
        a["vertrag_unterschrieben"] = a["vertrag_erledigt"] = None   # neue Fassung: Unterschrift wieder offen
    elif typ == "auftrag_vertrag_unterschrieben":
        a["vertrag_unterschrieben"] = {k: d.get(k) for k in ("akte_id", "datum", "version")} | {"ts": ts}
    elif typ == "auftrag_vertrag_erledigt":
        a["vertrag_erledigt"] = {"grund": d.get("grund", ""), "ts": ts}


def offen(a: dict) -> bool:
    return bool(a.get("vertraege")) and not a.get("vertrag_unterschrieben") and not a.get("vertrag_erledigt")


def version(a: dict, inhalt: str) -> tuple[int, bool]:
    """-> (Version, unveraendert): gleicher Inhalt wie zuletzt gesendet bleibt dieselbe Fassung."""
    vt = a.get("vertraege") or []
    if vt and vt[-1].get("inhalt") == inhalt:
        return vt[-1]["version"], True
    return len(vt) + 1, False


def dateiname(nummer: str, v: int = 1) -> str:
    return f"Kooperationsvertrag_{nummer}{f'_v{v}' if v > 1 else ''}.pdf"


def vermerken(bh, akte, a: dict, pdf_daten: bytes, p: dict, *, vorlage: dict, agb: dict, mail: dict, mit_ab: bool = False,
              von: str = "") -> dict:
    """Nach dem Versand: PDF unveraendert in die Firmenakte, Ereignis in die Kette."""
    v, gleich = version(a, p["inhalt"])
    if gleich:
        did = a["vertraege"][-1]["akte_id"]
    else:
        did = akte.hochladen(a["firma"], pdf_daten, dateiname(a["nummer"], v), art="vertrag", bezug=a["nummer"], von=von,
                             titel=f"Kooperationsvertrag {a['nummer']}" + (f" (Version {v})" if v > 1 else ""),
                             notiz=f"gesendet an {mail.get('an', '')}")["id"]
    bh.erfassen("auftrag_vertrag_versendet", {
        "nummer": a["nummer"], "version": v, "akte_id": did, "sha256": hashlib.sha256(pdf_daten).hexdigest(),
        "inhalt": p["inhalt"], "vorlage": vorlage["version"], "agb": agb, "mit_ab": mit_ab, **mail}, von=von)
    return {"version": v, "akte_id": did}


def unterschrieben(bh, akte, a: dict, daten: bytes, name: str, *, datum: str, von: str = "") -> dict:
    if not a.get("vertraege"):
        raise ValueError("Zu diesem Auftrag wurde noch kein Vertrag gesendet.")
    if a.get("vertrag_unterschrieben"):
        raise ValueError("Der unterschriebene Vertrag liegt schon in der Firmenakte.")
    if not (name or "").lower().endswith((".pdf", ".jpg", ".jpeg", ".png", ".heic")):
        raise ValueError("Bitte PDF oder Foto (JPG, PNG, HEIC) hochladen.")
    from datetime import date
    try:
        tag = date.fromisoformat(str(datum)[:10]).isoformat()
    except ValueError:
        raise ValueError("Datum der Unterschrift: JJJJ-MM-TT.") from None
    v = a["vertraege"][-1]["version"]
    did = akte.hochladen(a["firma"], daten, name, art="vertrag", datum=tag, bezug=a["nummer"], von=von,
                         titel=f"Kooperationsvertrag {a['nummer']} – unterschrieben")["id"]
    bh.erfassen("auftrag_vertrag_unterschrieben", {"nummer": a["nummer"], "akte_id": did, "datum": tag, "version": v}, von=von)
    return {"akte_id": did}


def erledigt(bh, a: dict, grund: str, *, von: str = "") -> dict:
    if not offen(a):
        raise ValueError("Hier ist keine Unterschrift offen.")
    if not str(grund or "").strip():
        raise ValueError("Bitte kurz begruenden.")
    bh.erfassen("auftrag_vertrag_erledigt", {"nummer": a["nummer"], "grund": str(grund).strip()[:300]}, von=von)
    return {"erledigt": a["nummer"]}


def mail_text(a: dict, ap: dict | None, fd: dict, *, vorlage: dict | None = None, signatur: str = "", kunde: str = "") -> tuple[str, str]:
    from .textbausteine import anrede_werte, rendern
    t = a.get("titel") or ""
    return rendern("vertrag", anrede_werte(ap) | {"kunde": kunde, "nummer": a["nummer"], "titel": t, "titel_zusatz": f" – {t}" if t else "",
                                                  "betrag": eur(a["summe_cent"])}, fd, vorlage=vorlage, signatur=signatur)


AB_SATZ = ("Den Kooperationsvertrag zum Auftrag finden Sie ebenfalls im Anhang. Bitte senden Sie ihn uns unterschrieben zurück.")


def pdf(v: dict, w: dict, fd: dict, *, kunde_name: str = "", logo: Path | None = None) -> bytes:
    nr = w["Auftrag"].split(" ")[0]
    return agb_anhang.paragraphen_pdf(
        v, w, fd, logo=logo, titel=v["titel"], unterzeile=f"zum Auftrag {w['Auftrag']}", fuss=f"Kooperationsvertrag · Auftrag {nr}",
        unterschriften=[(fd.get("inhaber") or "", fd.get("firma") or "Auftragnehmer"), (kunde_name, w["Kunde"])])
