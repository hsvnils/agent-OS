"""Beauftragung / Auftragsbestaetigung (KUNDEN_FINANZEN_ROADMAP.md, Etappe 4): aus einem angenommenen Angebot `AN-`
wird ein Auftrag `AB-JJJJ-NNNN` -- Bruecke zur Rechnung (Etappe 5).

Ereignisse in der Buchhaltungs-Kette:
- `auftrag_angelegt` -- uebernimmt Firma, Ansprechpartner, Titel, Positionen, Zuschlaege, Rabatt und Textbausteine aus dem
  Angebot (eingefroren) plus Leistungszeitraum/Notiz; genau **ein** Auftrag je Angebot;
- `auftrag_geaendert` -- Leistungszeitraum und Notiz solange „beauftragt"; alle Formularfelder (Positionen, Preise,
  Zahlungsbedingungen …) solange der Auftrag **nicht versendet** ist (BELEG_BEARBEITBAR B1, CEO 2026-10-06) und keine
  festgeschriebene Rechnung bzw. keine erfassten Postings daran haengen;
- `auftrag_entsperrt` -- versendeten Auftrag mit Begruendung wieder zum Bearbeiten oeffnen (B2): neue Fassung (Version 2 …),
  gesperrt ab dem naechsten Versand;
- `auftrag_pdf_abgelegt` / `auftrag_status` (erledigt, storniert; gesendet = Mail-Daten) -- wie bei Angeboten.
"""
from __future__ import annotations

from datetime import date

from .angebote import (AngebotStore, _bloecke, _empfaenger, _summen_zeilen, anrede_moin, inhalt_hash, pdf_posten, pdf_posten_standard,
                       summen, ware_hinweis)
from .beleg_pdf import HINWEIS_19, beleg_pdf, datum_de, eur, hanserautisch_pdf
from .buchhaltung import Buchhaltung, jetzt
from .kunden import KundenStore
from . import agb_anhang, tkp_abrechnung, vertrag_auftrag
from . import zahlungsbedingungen as zb

STATUS = ("beauftragt", "erledigt", "storniert")
_UEBERNAHME = ("firma", "ansprechpartner", "titel", "positionen", "zuschlaege", "rabatt_prozent", "layout", "bloecke", "ware",
               "zahlung", "abrechnung")                       # TKP_ABRECHNUNG T1: Abrechnungsart mit dem Auftrag eingefroren
FORMULAR = _UEBERNAHME + ("datum", "einleitung")               # B1: im Formular aenderbar, solange nicht versendet


def _datum(v, feld: str) -> str:
    if v in (None, ""):
        return ""
    try:
        return date.fromisoformat(str(v)[:10]).isoformat()
    except ValueError:
        raise ValueError(f"{feld}: ungueltiges Datum (JJJJ-MM-TT).") from None


class AuftragBuch:
    def __init__(self, bh: Buchhaltung, kunden: KundenStore, angebote: AngebotStore):
        self.bh, self.kunden, self.angebote = bh, kunden, angebote

    # -- Faltung -------------------------------------------------------------------------------------------------

    @staticmethod
    def _falte(eintraege: list[dict]) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for e in eintraege:
            t, d = e["typ"], e["daten"]
            spur = {"ts": e["ts"], "von": e.get("von", ""), "typ": t}
            if t == "auftrag_angelegt":
                out[d["nummer"]] = dict(d) | {"status": "beauftragt", "angelegt": e["ts"], "pdfs": [], "verlauf": [spur]}
            elif not str(t).startswith("auftrag_") or d.get("nummer") not in out:
                continue
            elif t == "auftrag_geaendert":
                a = out[d["nummer"]]
                a.update(d.get("felder", {}))
                if "positionen" in d.get("felder", {}):
                    a["positionen_geaendert"] = e["ts"]
                a["verlauf"].append(spur | {"felder": sorted(d.get("felder", {}))} | ({"grund": d["grund"]} if d.get("grund") else {}))
            elif t == "auftrag_entsperrt":                # B2: versendeten Auftrag mit Begruendung neu bearbeiten
                a = out[d["nummer"]]
                a["fassung"] = int(a.get("fassung") or 1) + 1
                a["entsperrt"] = {"grund": d.get("grund", ""), "ts": e["ts"]}
                a["verlauf"].append(spur | {"grund": d.get("grund", ""), "fassung": a["fassung"]})
            elif t == "auftrag_pdf_abgelegt":
                a = out[d["nummer"]]
                a["pdfs"].append({k: d.get(k) for k in ("pfad", "sha256", "an")} | {"ts": e["ts"]}
                                 | ({"agb": d["agb"]} if d.get("agb") else {}))       # VERTRAGSWERK V4
                a["verlauf"].append(spur | {"an": d.get("an", "")})
            elif t == "auftrag_bericht":                  # PROJEKTBERICHT P3: Entwurf (Fazit, Haken Stunden/km)
                a = out[d["nummer"]]
                a["bericht"] = {k: d.get(k) for k in ("fazit", "stunden", "km", "auto")} | {"geaendert": e["ts"]}
            elif t == "auftrag_bericht_versendet":        # P3: eingefrorenes PDF in der Firmenakte
                a = out[d["nummer"]]
                a.setdefault("berichte", []).append({k: d.get(k) for k in ("akte_id", "sha256", "an", "betreff", "version")}
                                                    | {"ts": e["ts"]})
                a["verlauf"].append(spur | {"an": d.get("an", "")})
            elif t == "auftrag_folge_erledigt":           # P4: „Folgeauftrag anfragen?“ erledigt (14 Tage nach Bericht)
                a = out[d["nummer"]]
                a["folge_erledigt"] = e["ts"]
                a["verlauf"].append(spur | {"grund": d.get("notiz", "")})
            elif t == "auftrag_kundenstimme_entwurf":     # P4: Bitte um Kundenstimme als Gmail-Entwurf (nicht gesendet)
                a = out[d["nummer"]]
                a["kundenstimme_entwurf"] = e["ts"]
                a["verlauf"].append(spur | {"an": d.get("an", "")})
            elif t == "auftrag_bericht_entfaellt":        # P3: bewusst kein Bericht (z. B. reiner Dreh ohne Postings)
                a = out[d["nummer"]]
                a["bericht_entfaellt"] = d.get("grund", "")
                a["verlauf"].append(spur | {"grund": d.get("grund", "")})
            elif t.startswith("auftrag_vertrag_"):        # VERTRAGSWERK V3
                vertrag_auftrag.falte(out[d["nummer"]], t, d, e["ts"])
                out[d["nummer"]]["verlauf"].append(spur | {"an": d.get("an", ""), "grund": d.get("grund") or (
                    f"an {d['an']}" if d.get("an") else "")})
            elif t == "auftrag_status":
                a = out[d["nummer"]]
                if d["status"] in STATUS:
                    a["status"] = d["status"]
                    a[d["status"] + "_am"] = e["ts"]
                    if d["status"] == "erledigt":                # Etappe 30: „Geliefert“ mit Lieferdatum
                        a["geliefert_am"] = d.get("datum") or e["ts"][:10]
                    elif d["status"] == "beauftragt":            # wieder geoeffnet (Nachlieferung)
                        a["geliefert_am"] = ""
                if d.get("mail"):
                    a["gesendet_mail"] = d["mail"]
                    a["gesendet_am"] = e["ts"]
                    a["entsperrt"] = None                        # mit dem Versand wieder festgeschrieben
                a["verlauf"].append(spur | {"status": d["status"], "grund": d.get("grund", "")}
                                    | ({"mail_an": d["mail"].get("an", ""), "betreff": d["mail"].get("betreff", "")}
                                       if d.get("mail") else {}))
        return out

    def _anreichern(self, a: dict) -> dict:
        from .beleg_pdf import positions_summe
        pos = [p | {"gesamt_cent": positions_summe(p["menge"], p["einzelpreis_cent"])} for p in a["positionen"]]
        sm = summen(a["positionen"], a.get("zuschlaege") or [], a.get("rabatt_prozent") or 0)
        w = min(int((a.get("ware") or {}).get("wert_cent") or 0), sm["gesamt_cent"])
        return a | tkp_abrechnung.anreichern(a, sm, sm["gesamt_cent"] - w) | {
                    "positionen": pos, "summen": sm, "summe_cent": sm["gesamt_cent"], "inhalt": inhalt_hash(a),
                    "ware_cent": w, "geld_cent": sm["gesamt_cent"] - w}

    # -- Lesen ---------------------------------------------------------------------------------------------------

    def liste(self) -> list[dict]:
        firmen = {f["nummer"]: f["name"] for f in self.kunden.firmen()}
        e = self.bh.eintraege()
        out = []
        for a in abschluss(self._falte(e), e).values():
            r = self._anreichern(a)
            out.append({k: r.get(k) for k in ("nummer", "angebot", "firma", "titel", "datum", "leistung_von",
                                               "leistung_bis", "status", "summe_cent", "abgeschlossen")}
                       | {"firma_name": firmen.get(a["firma"], "")})
        return sorted(out, key=lambda x: x["nummer"], reverse=True)

    def auftrag(self, nummer: str) -> dict | None:
        e = self.bh.eintraege()
        a = abschluss(self._falte(e), e).get((nummer or "").strip().upper())
        return self._anreichern(a) | {"sperre": self.sperre(a, e), "fassung": int(a.get("fassung") or 1)} if a else None

    # -- Schreiben -----------------------------------------------------------------------------------------------

    def aus_angebot(self, angebot_nr: str, *, leistung_von: str = "", leistung_bis: str = "", notiz: str = "",
                    von: str = "") -> dict:
        """Auftrag aus einem **angenommenen** Angebot anlegen (genau einer je Angebot)."""
        angebot_nr = (angebot_nr or "").strip().upper()
        lv, lb = _datum(leistung_von, "Leistung von"), _datum(leistung_bis, "Leistung bis")
        if lv and lb and lb < lv:
            raise ValueError("Leistungszeitraum: Ende liegt vor dem Beginn.")
        heute = jetzt().date()

        def pruefe(eintraege):
            a = AngebotStore._falte(eintraege).get(angebot_nr)
            if not a:
                raise KeyError(angebot_nr)
            if a["status"] != "angenommen":
                raise ValueError(f"{angebot_nr} ist {a['status']} -- ein Auftrag entsteht nur aus einem angenommenen Angebot.")
            if a.get("auftrag"):
                raise ValueError(f"Zu {angebot_nr} gibt es schon den Auftrag {a['auftrag']}.")

        def daten(eintraege):                                 # unter der Sperre: Stand des Angebots uebernehmen
            a = AngebotStore._falte(eintraege)[angebot_nr]
            d = {k: a.get(k) for k in _UEBERNAHME} | {"angebot": angebot_nr, "datum": heute.isoformat(),
                                                      "leistung_von": lv, "leistung_bis": lb,
                                                      "notiz": str(notiz or "").strip()[:2000]}
            r = AngebotStore._anreichern(a, heute)
            vk = zb.vorkasse_cent(a.get("zahlung"), r.get("vorkasse_basis_cent", r["geld_cent"]))
            if vk:                                            # Etappe 18: Vorkasse-Betrag und -Frist einfrieren
                d |= {"vorkasse_cent": vk, "vorkasse_faellig": zb.vorkasse_frist(a["zahlung"], heute)}
            return d

        ev = self.bh.mit_nummer("AB", "auftrag_angelegt", daten, jahr=heute.year, bezug=angebot_nr, von=von,
                                pruefe=pruefe)
        return {"nummer": ev["daten"]["nummer"]}

    def anlegen(self, daten: dict, *, leistung_von: str = "", leistung_bis: str = "", notiz: str = "",
                von: str = "") -> dict:
        """Etappe 31 (CEO 2026-10-02: „Nicht jeder Auftrag braucht ein Angebot“): Auftrag direkt anlegen -- gleiche
        Felder und Pruefregeln wie ein Angebot (Firma, Ansprechpartner, Titel, Positionen, Zuschlaege/Rabatt, Layout,
        Ware, Zahlungsbedingungen inkl. Vorkasse), Feld „angebot“ bleibt leer."""
        from .angebote import _kopf, _positionen, _schalter
        if not isinstance(daten, dict):
            raise ValueError("Ungueltige Eingabe.")
        lv, lb = _datum(leistung_von, "Leistung von"), _datum(leistung_bis, "Leistung bis")
        if lv and lb and lb < lv:
            raise ValueError("Leistungszeitraum: Ende liegt vor dem Beginn.")
        heute = jetzt().date()
        katalog = getattr(self.angebote, "katalog", None)
        kopf = {"ansprechpartner": "", "titel": "", "zuschlaege": [], "rabatt_prozent": 0,
                "layout": "hanserautisch" if katalog else "standard"}
        kopf.update({k: v for k, v in _kopf(daten).items() if k in _UEBERNAHME})
        if not str(kopf.get("titel") or "").strip():
            raise ValueError("Bitte einen Titel angeben (z. B. „Social-Media-Kampagne Herbst“).")
        self.angebote._ziel_vorschlag(kopf, daten.get("zahlung"), kopf.get("firma") or "")
        if kopf["layout"] == "hanserautisch" and "bloecke" not in kopf:
            from .angebote import _bloecke
            kopf["bloecke"] = _bloecke(katalog.laden()["texte"] if katalog else {})
        _schalter(kopf, daten)
        pos = _positionen(daten.get("positionen"))
        sm = summen(pos, kopf.get("zuschlaege") or [], kopf.get("rabatt_prozent") or 0)
        geld = sm["gesamt_cent"] - min(int((kopf.get("ware") or {}).get("wert_cent") or 0), sm["gesamt_cent"])

        def pruefe(eintraege):
            self.angebote._pruefe_bezug(eintraege, kopf)

        def bauen(eintraege):
            d = {k: kopf.get(k) for k in _UEBERNAHME if k in kopf} | {
                "positionen": pos, "angebot": "", "datum": heute.isoformat(), "leistung_von": lv, "leistung_bis": lb,
                "notiz": str(notiz or "").strip()[:2000]}
            vk = zb.vorkasse_cent(kopf.get("zahlung"), tkp_abrechnung.vorkasse_basis(kopf | {"positionen": pos}, geld))
            if vk:
                d |= {"vorkasse_cent": vk, "vorkasse_faellig": zb.vorkasse_frist(kopf["zahlung"], heute)}
            return d

        ev = self.bh.mit_nummer("AB", "auftrag_angelegt", bauen, jahr=heute.year, bezug=kopf["firma"], von=von,
                                pruefe=pruefe)
        return {"nummer": ev["daten"]["nummer"]}

    @staticmethod
    def sperre(a: dict, eintraege: list[dict]) -> dict:
        """Ist das Formular des Auftrags gesperrt? (BELEG_BEARBEITBAR B1/B2) -> {"grund": Text, "art": versendet|fest} oder {}.
        `versendet` laesst sich mit Begruendung entsperren (B2), `fest` nicht (Rechnung/Postings haengen am Inhalt)."""
        from .rechnungen import RechnungStore
        if a["status"] != "beauftragt":
            return {"art": "fest", "grund": f"{a['nummer']} ist {'geliefert' if a['status'] == 'erledigt' else a['status']} – nur lesen."}
        re = sorted(r["nummer"] for r in RechnungStore._falte(eintraege)[1].values()
                    if r.get("auftrag") == a["nummer"] and r["status"] != "storniert")
        if re:
            return {"art": "fest", "grund": f"Zu {a['nummer']} gibt es die Rechnung {', '.join(re)} – der Auftrag bleibt so, "
                                            "Abweichungen regelt die Rechnung."}
        praefix = a["nummer"] + "-P"
        if any(str(e["typ"]).startswith("posting_") and str(e["daten"].get("id", "")).startswith(praefix) for e in eintraege):
            return {"art": "fest", "grund": "Zu diesem Auftrag sind schon Postings erfasst – die Positionen bleiben so."}
        if a.get("gesendet_am") and not a.get("entsperrt"):
            return {"art": "versendet", "grund": f"Versendet am {datum_de(a['gesendet_am'][:10])} – ändern nur über „✎ Bearbeiten …“ "
                                                 "mit Begründung (neue Fassung)."}
        return {}

    def aendern(self, nummer: str, felder: dict, *, von: str = "") -> dict:
        """Leistungszeitraum/Notiz solange beauftragt; alle Formularfelder nur, solange das Formular nicht gesperrt ist
        (nicht versendet bzw. mit Begruendung entsperrt, keine festgeschriebene Rechnung, keine Postings)."""
        from .angebote import _kopf, _positionen, _schalter
        nummer = (nummer or "").strip().upper()
        if not isinstance(felder, dict):
            raise ValueError("Ungueltige Eingabe.")
        neu = {}
        if "leistung_von" in felder:
            neu["leistung_von"] = _datum(felder["leistung_von"], "Leistung von")
        if "leistung_bis" in felder:
            neu["leistung_bis"] = _datum(felder["leistung_bis"], "Leistung bis")
        if "notiz" in felder:
            neu["notiz"] = str(felder["notiz"] or "").strip()[:2000]
        form = {k: v for k, v in _kopf(felder).items() if k in FORMULAR}
        if "positionen" in felder:
            form["positionen"] = _positionen(felder["positionen"])
        schalter = {k: felder[k] for k in ("zeige_kalkulation", "zeige_kennzahlen", "tkp_zeigen", "omr_zeigen") if k in felder}
        if "zahlung" in form:
            firma = form.get("firma") or (self.auftrag(nummer) or {}).get("firma") or ""
            self.angebote._ziel_vorschlag(form, felder.get("zahlung"), firma)
        diff: dict = {}

        def pruefe(eintraege):
            a = self._falte(eintraege).get(nummer)
            if not a:
                raise KeyError(nummer)
            if a["status"] != "beauftragt":
                raise ValueError(f"{nummer} ist {a['status']} und kann nicht mehr geaendert werden.")
            if schalter and (a.get("bloecke") or form.get("bloecke")):
                basis = {"bloecke": form.get("bloecke") or a.get("bloecke")}
                _schalter(basis, schalter)
                form["bloecke"] = basis["bloecke"]
            diff.update({k: v for k, v in (neu | form).items() if a.get(k) != v})
            if set(diff) & set(FORMULAR):
                sp = self.sperre(a, eintraege)
                if sp:
                    raise ValueError(sp["grund"])
            rest = a | diff
            if rest.get("leistung_von") and rest.get("leistung_bis") and rest["leistung_bis"] < rest["leistung_von"]:
                raise ValueError("Leistungszeitraum: Ende liegt vor dem Beginn.")
            if not rest.get("positionen"):
                raise ValueError("Mindestens eine Position.")
            if {"firma", "ansprechpartner"} & set(diff):
                self.angebote._pruefe_bezug(eintraege, rest)
            if {"positionen", "zuschlaege", "rabatt_prozent", "ware", "zahlung", "datum", "abrechnung"} & set(diff):
                sm = summen(rest["positionen"], rest.get("zuschlaege") or [], rest.get("rabatt_prozent") or 0)
                geld = sm["gesamt_cent"] - min(int((rest.get("ware") or {}).get("wert_cent") or 0), sm["gesamt_cent"])
                vk = zb.vorkasse_cent(rest.get("zahlung"), tkp_abrechnung.vorkasse_basis(rest, geld))   # neue Fassung
                vk_neu = {"vorkasse_cent": vk, "vorkasse_faellig": zb.vorkasse_frist(rest["zahlung"], rest["datum"]) if vk else ""}
                diff.update({k: v for k, v in vk_neu.items() if (a.get(k) or (0 if k == "vorkasse_cent" else "")) != v})
            if not diff:
                raise _Nichts()
        daten = {"nummer": nummer, "felder": diff}
        try:
            self.bh.erfassen_geprueft("auftrag_geaendert", daten, von=von, pruefe=pruefe)
        except _Nichts:
            return {"geaendert": []}
        return {"geaendert": sorted(diff)}

    def entsperren(self, nummer: str, grund: str, *, von: str = "") -> dict:
        """B2: versendeten Auftrag mit Begruendung wieder zum Bearbeiten oeffnen -> neue Fassung, gesperrt ab dem naechsten Versand."""
        nummer, grund = (nummer or "").strip().upper(), str(grund or "").strip()[:500]
        if not grund:
            raise ValueError("Bitte kurz begruenden, warum der versendete Auftrag geaendert wird.")
        fassung = {}

        def pruefe(eintraege):
            a = self._falte(eintraege).get(nummer)
            if not a:
                raise KeyError(nummer)
            sp = self.sperre(a, eintraege)
            if sp.get("art") != "versendet":
                raise ValueError(sp.get("grund") or f"{nummer} ist nicht gesperrt -- einfach im Formular aendern.")
            fassung["n"] = int(a.get("fassung") or 1) + 1
        self.bh.erfassen_geprueft("auftrag_entsperrt", {"nummer": nummer, "grund": grund}, von=von, pruefe=pruefe)
        return {"fassung": fassung["n"]}

    def status_setzen(self, nummer: str, status: str, *, grund: str = "", mail: dict | None = None,
                      von: str = "", datum: str = "") -> dict:
        """erledigt (= „Geliefert“, Etappe 30, mit Lieferdatum) / storniert (nur aus „beauftragt“); `beauftragt` =
        wieder oeffnen (nur aus „erledigt“, mit Grund); `status="gesendet"` protokolliert nur den Mailversand."""
        nummer = (nummer or "").strip().upper()
        if status not in ("erledigt", "storniert", "gesendet", "beauftragt"):
            raise ValueError("Status muss geliefert, storniert, wieder offen oder gesendet sein.")
        if status == "beauftragt" and not str(grund or "").strip():
            raise ValueError("Bitte kurz begruenden, warum der Auftrag wieder geoeffnet wird.")
        if status == "erledigt" and datum:
            try:
                datum = date.fromisoformat(str(datum)[:10]).isoformat()
            except ValueError:
                raise ValueError("Lieferdatum ungueltig.") from None
            if datum > jetzt().date().isoformat():
                raise ValueError("Das Lieferdatum liegt in der Zukunft.")

        def pruefe(eintraege):
            a = self._falte(eintraege).get(nummer)
            if not a:
                raise KeyError(nummer)
            noetig = "erledigt" if status == "beauftragt" else "beauftragt"
            if status != "gesendet" and a["status"] != noetig:
                raise ValueError(f"{nummer}: von „{a['status']}“ nicht nach „{status}“ moeglich.")
        daten = {"nummer": nummer, "status": status} | ({"datum": datum} if status == "erledigt" and datum else {})
        if grund:
            daten["grund"] = str(grund).strip()[:500]
        if mail:
            daten["mail"] = mail
        self.bh.erfassen_geprueft("auftrag_status", daten, von=von, pruefe=pruefe)
        return {"status": status}

    def agb(self, a: dict) -> dict | None:
        """VERTRAGSWERK V4: AGB-Version dieser Auftragsbestaetigung. Schon versendet: die von damals (auch „keine“);
        mit Angebot: die des Angebots (kein Nachschieben nach der Annahme); direkter Auftrag: die geltende gepruefte,
        aber nur solange er laeuft (geliefert/storniert ohne versendete AB: keine, sie war nie vereinbart)."""
        from .vertraege import VertragStore
        if a.get("pdfs"):
            return a["pdfs"][-1].get("agb")
        if a.get("angebot"):
            an = self.angebote.angebot(a["angebot"])
            return self.angebote.agb(an) if an else None
        return agb_anhang.aktuell(VertragStore(self.bh)) if a["status"] == "beauftragt" else None

    def teile(self, a: dict) -> dict:
        """Texte und Kopfdaten fuer PDF und Belegblatt (DIGITALER_BELEG D2)."""
        f = self.kunden.firma(a["firma"]) or {}
        ap = next((x for x in f.get("ansprechpartner_liste", []) if x["nummer"] == a.get("ansprechpartner")), None)
        lv, lb = a.get("leistung_von"), a.get("leistung_bis")
        zeitraum = (f"{datum_de(lv)} – {datum_de(lb)}" if lv and lb else f"ab {datum_de(lv)}" if lv
                    else f"bis {datum_de(lb)}" if lb else "")
        einleitung = ("vielen Dank für Ihren Auftrag. Hiermit bestätigen wir die Beauftragung"
                      + (f" auf Grundlage unseres Angebots {a['angebot']}" if a.get("angebot") else "")   # Etappe 31
                      + (f" für den Leistungszeitraum {zeitraum}" if zeitraum else "") + ".")
        agb = self.agb(a)
        hinweise = ([HINWEIS_19] + ware_hinweis(a["summe_cent"], a.get("ware"))
                    + [x for x in [tkp_abrechnung.angebot_text(a),
                                   zb.text(a.get("zahlung"), a["geld_cent"], ab_datum=a["datum"],
                                           basis_cent=a.get("vorkasse_basis_cent"))] if x]
                    + [x for x in [agb_anhang.verweis(agb, "auftrag")] if x]
                    + ([f"Anmerkung: {a['notiz']}"] if a.get("notiz") else []))
        infos = ([("Datum", datum_de(a["datum"])), ("Auftrag", a["nummer"])] + ([("Angebot", a["angebot"])] if a.get("angebot") else [])
                 + [("Kundennummer", a["firma"])] + ([("Leistung", zeitraum)] if zeitraum else [])
                 + ([("Version", str(a["fassung"]))] if int(a.get("fassung") or 1) > 1 else [])   # B2
                 + ([("AGB", agb_anhang.anzeige(agb))] if agb else []))                        # nur Belegblatt (V4)
        return {"firma": f, "ap": ap, "zeitraum": zeitraum, "einleitung": einleitung, "hinweise": hinweise, "infos": infos,
                "anrede": anrede_moin(ap, f.get("name", ""))}

    def pdf(self, nummer: str, firmendaten: dict) -> bytes:
        a = self.auftrag(nummer)
        if not a:
            raise KeyError(nummer)
        t = self.teile(a)
        f, ap, zeitraum, einleitung, hinweise = (t[k] for k in ("firma", "ap", "zeitraum", "einleitung", "hinweise"))
        if a.get("layout") == "hanserautisch":
            b = a.get("bloecke") or _bloecke({})
            gruppen: dict[str, tuple] = {}
            for p in a["positionen"]:
                g = gruppen.setdefault(p.get("gruppe") or "Leistungen",
                                       (p.get("gruppe") or "Leistungen", p.get("gruppe_farbe", "blau"), []))
                g[2].append({"name": p["beschreibung"], "detail": p.get("detail", ""), "menge": p["menge"],
                             "einheit": p.get("einheit", "") if p.get("einheit", "").lower() == "monat" else "",
                             "betrag_cent": p["gesamt_cent"]} | pdf_posten(p))
            return hanserautisch_pdf(
                art="Auftragsbestätigung", nummer=a["nummer"], firma=firmendaten, logo=self.bh.dir / "logo.jpg",
                empfaenger=_empfaenger(f, ap), untertitel=a.get("titel") or b.get("untertitel", ""),
                infos=[f"Tangstedt, den {datum_de(a['datum'])}", f"Auftrag: {a['nummer']}"] + ([f"Angebot: {a['angebot']}"] if a.get("angebot") else [])
                      + [f"Kundennummer: {a['firma']}"] + ([f"Leistung: {zeitraum}"] if zeitraum else [])
                      + ([f"Version: {a['fassung']}"] if int(a.get("fassung") or 1) > 1 else []),
                anrede=anrede_moin(ap, f.get("name", "")), einleitung=einleitung, texte=b | {"fuss": b.get("fuss", "")},
                zeige_kalkulation=False, zeige_kennzahlen=False, gruppen=list(gruppen.values()), summen=a["summen"],
                zuschlag_liste=None, fuss_zusatz=" ".join(hinweise[1:]))
        return beleg_pdf(
            art="Auftragsbestätigung", nummer=a["nummer"], firma=firmendaten, logo=self.bh.dir / "logo.jpg", empfaenger=_empfaenger(f, ap),
            infos=[("Datum", datum_de(a["datum"]))] + ([("Angebot", a["angebot"])] if a.get("angebot") else []) + [("Kundennummer", a["firma"]),
                   ("Leistung", zeitraum)] + ([("Version", str(a["fassung"]))] if int(a.get("fassung") or 1) > 1 else []),
            einleitung=anrede_moin(ap, f.get("name", "")) + "\n\n" + einleitung, positionen=[x | pdf_posten_standard(x) for x in a["positionen"]],
            summe_cent=a["summe_cent"], hinweise=hinweise, schluss="", summen_zeilen=_summen_zeilen(a["summen"]),
            gesamt_label=a["summen"].get("gesamt_label", "Gesamtbetrag"))

    def pdf_ablegen(self, nummer: str, pdf: bytes, *, an: str = "", von: str = "") -> dict:
        a = self.auftrag(nummer)
        if not a:
            raise KeyError(nummer)
        agb = self.agb(a)                                       # V4: Version mit dem PDF festschreiben
        ev = self.bh.beleg_ablegen(pdf, f"Auftragsbestaetigung_{a['nummer']}.pdf", jahr=int(a["datum"][:4]),
                                   art="geschaeftsbrief", bezug=a["nummer"], von=von)
        d = ev["daten"]
        self.bh.erfassen("auftrag_pdf_abgelegt", {"nummer": a["nummer"], "pfad": d["pfad"], "sha256": d["sha256"],
                                                  "an": an} | ({"agb": agb} if agb else {}), von=von)
        return {"pfad": d["pfad"]}


class _Nichts(Exception):
    pass


def abschluss(auftraege: dict[str, dict], eintraege: list[dict]) -> dict[str, dict]:
    """PROJEKTBERICHT P3 (CEO 2026-10-02): **abgeschlossen** = geliefert, Bericht versendet (oder bewusst entfallen) und
    alle Rechnungen zum Auftrag bezahlt. Der Status bleibt „erledigt“ (Geliefert); `abgeschlossen` kommt dazu."""
    from .rechnungen import RechnungStore
    re_je: dict[str, list] = {}
    for r in RechnungStore._falte(eintraege)[1].values():
        if r.get("auftrag") and r["status"] != "storniert" and r.get("art") != "storno":
            re_je.setdefault(r["auftrag"], []).append(r)
    for a in auftraege.values():
        rs = re_je.get(a["nummer"], [])
        bezahlt = any(r.get("art", "rechnung") == "rechnung" for r in rs) and all(r["status"] == "bezahlt" for r in rs)
        bericht = "versendet" if a.get("berichte") else "entfaellt" if a.get("bericht_entfaellt") else ""
        a["abschluss"] = {"geliefert": a["status"] == "erledigt", "bericht": bericht, "bezahlt": bezahlt}
        a["abgeschlossen"] = a["status"] == "erledigt" and bool(bericht) and bezahlt
    return auftraege


def auftrag_mail_text(a: dict, ap: dict | None, firmendaten: dict, *, vorlage: dict | None = None,
                      signatur: str = "", kunde: str = "") -> tuple[str, str]:
    from .textbausteine import anrede_werte, rendern
    t = a.get("titel") or ""
    w = anrede_werte(ap) | {"kunde": kunde, "nummer": a["nummer"], "titel": t, "titel_zusatz": f" – {t}" if t else "",
                            "betrag": eur(a["summe_cent"]), "angebot": a.get("angebot") or "",
                            "zu_angebot": f"zu unserem Angebot {a['angebot']}" if a.get("angebot") else ""}
    betreff, text = rendern("auftrag", w, firmendaten, vorlage=vorlage, signatur=signatur)
    if int(a.get("fassung") or 1) > 1 and "version" not in betreff.lower():   # B2: neue Fassung nach dem Versand
        betreff += f" (Version {a['fassung']})"
    return betreff, text
