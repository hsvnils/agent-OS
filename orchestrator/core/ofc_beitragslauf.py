"""OFC_BEITRAGSLAUF B1/B2 (CEO-Go 2026-12-08): Beitragsliste je Jahr mit Verwendungszweck und Zahlungsaufforderung per Mail.

Regeln (CEO E-B1 bis E-B4, Roadmap `OFC_BEITRAGSLAUF_ROADMAP.md`):
- Verwendungszweck „<Jahr>-<Mitgliedsnummer>“ (z. B. 2027-0001, § 5 (1) f der Satzung).
- Aufgefordert werden Gold- und Foerdermitglieder mit offenem Beitrag und E-Mail-Adresse, nicht Gekuendigte. Vorstand ohne
  Gold/Foerder und unklare Mitgliedschaft: „Rueckfrage“ -- nicht im Lauf, nur einzeln per Klick (E-B2 offen).
- Feste Vorlage (vom CEO am 2026-12-08 freigegeben), keine KI. Absender moin@hsvinside.de.
- Erst eine Testmail an moin@, dann Start nach Bestaetigung; je Mitglied hoechstens einmal (erneut nur einzeln und bewusst);
  hoechstens `ofc_versand.LIMIT_STUNDE` Mails je Stunde (gemeinsam mit allen OFC-Mails) -- der Rest folgt im
  15-Minuten-Lauf. Anhalten jederzeit. Protokoll `ofc_mail` ohne Mailtext, Adresse maskiert.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from . import ofc_beitraege as ob
from .ofc_versand import ABSENDER_NAME, LIMIT_STUNDE, PAYPAL, _euro, _letzte_stunde, maskiert

ART = "aufforderung"
MAIL_ART = "beitrag_aufforderung"
STUFE = {"gold": "Gold", "foerder": "Förder"}
MAX_FEHLVERSUCHE = 2


def zweck(jahr: int, nummer: str) -> str:
    return f"{int(jahr)}-{str(nummer).strip().zfill(4)}"


def text(m: dict, jahr: int) -> tuple[str, str]:
    """Zahlungsaufforderung (Mail 1, Wortlaut vom CEO freigegeben) -> (Betreff, Text)."""
    betrag = _euro(m["soll_cent"])
    vorname = (m.get("vorname") or (m.get("name") or "").split(" ")[0]).strip()
    stufe = STUFE.get(m["art"], m.get("art_text", ""))
    betreff = f"HSVInside: Mitgliedsbeitrag {jahr} – fällig zum 01.01.{jahr}"
    t = (f"Moin {vorname},\n\n".replace(" ,", ",")
         + f"dein Jahresbeitrag für deine {stufe}-Mitgliedschaft bei HSVInside beträgt "
         + f"für {jahr} {betrag}. Er ist zum 01.01.{jahr} fällig und muss spätestens am 14.01.{jahr} bei uns eingegangen sein "
         + "(§ 5 und § 11 unserer Satzung).\n\n"
         + f"So zahlst du:\n• per PayPal an {PAYPAL}\n• Betrag: {betrag}\n• Verwendungszweck: {zweck(jahr, m['nummer'])}\n\n"
         + "Bitte gib den Verwendungszweck genau so an, nur so können wir deine Zahlung automatisch zuordnen. "
         + "PayPal ist laut Satzung unser einziger Zahlungsweg.\n\n"
         + f"Möchtest du lieber von {stufe} auf die kostenfreie Standard-Mitgliedschaft wechseln, antworte bitte bis zum "
         + f"14.01.{jahr} kurz auf diese Mail. Ohne Rückmeldung und ohne Zahlung bis zum 14.01.{jahr} kündigen wir deine "
         + f"Mitgliedschaft zum 15.01.{jahr} (§ 7 (2) unserer Satzung).\n\n"
         + "Eine Rechnung im steuerlichen Sinn stellen wir nicht aus.\n\n"
         + "Danke, dass du dabei bist!\nDein HSVInside-Vorstand\n")
    return betreff, t


def erinnerung_text(m: dict, jahr: int) -> tuple[str, str]:
    """Erinnerung am 08.01. (Mail 2, an Mail 1 angeglichen; CEO-Go B4 2026-12-08) -> (Betreff, Text)."""
    betrag = _euro(m["soll_cent"])
    vorname = (m.get("vorname") or (m.get("name") or "").split(" ")[0]).strip()
    betreff = f"Erinnerung: Mitgliedsbeitrag {jahr} – bitte bis 14.01. zahlen"
    t = (f"Moin {vorname},\n\n".replace(" ,", ",")
         + f"wir haben deinen Mitgliedsbeitrag {jahr} ({betrag}) noch nicht erhalten. Bitte zahle ihn bis spätestens "
         + f"14.01.{jahr} per PayPal an {PAYPAL} mit dem Verwendungszweck {zweck(jahr, m['nummer'])}.\n\n"
         + f"Möchtest du lieber auf die kostenfreie Standard-Mitgliedschaft wechseln, antworte bitte bis zum 14.01.{jahr} "
         + f"kurz auf diese Mail. Ohne Rückmeldung und ohne Zahlung kündigen wir deine Mitgliedschaft zum 15.01.{jahr} "
         + "(§ 7 (2) unserer Satzung).\n\n"
         + "Hast du schon gezahlt, vielleicht ohne Verwendungszweck? Dann antworte kurz auf diese Mail, wir ordnen es zu.\n\n"
         + "Dein HSVInside-Vorstand\n")
    return betreff, t


def kuendigung_text(m: dict, jahr: int) -> tuple[str, str]:
    """Kuendigung (Mail 4, B5; nur nach CEO-Klick ab 15.01., § 7 (2) Satz 2 der Satzung F3) -> (Betreff, Text)."""
    vorname = (m.get("vorname") or (m.get("name") or "").split(" ")[0]).strip()
    tag = m.get("kuendigung_datum") or f"{jahr}-01-15"
    tag_de = f"{tag[8:10]}.{tag[5:7]}.{tag[:4]}"
    betreff = "HSVInside: Kündigung deiner Mitgliedschaft"
    t = (f"Moin {vorname},\n\n".replace(" ,", ",")
         + f"leider haben wir deinen Mitgliedsbeitrag {jahr} ({_euro(m['soll_cent'])}) trotz Zahlungsaufforderung und Erinnerung "
         + f"bis zum 14.01.{jahr} nicht erhalten, und du hast dich auch nicht für einen Wechsel auf die kostenfreie "
         + "Standard-Mitgliedschaft gemeldet. Der Vorstand kündigt deshalb deine Mitgliedschaft bei HSVInside wegen nicht "
         + f"bezahlter Mitgliedsbeiträge zum {tag_de} (§ 7 (2) unserer Satzung).\n\n"
         + ("Karten für kommende Spiele, die noch nicht bezahlt sind, gehen an den Fanclub zurück.\n\n" if m.get("karten_frei") else "")
         + "Du erhältst danach keine Vereinsnachrichten mehr. Hast du doch gezahlt, antworte bitte umgehend auf diese Mail, "
         + "dann klären wir das.\n\n"
         + "Danke für die gemeinsame Zeit!\nDein HSVInside-Vorstand\n")
    return betreff, t


ERINNERUNG = "erinnerung"
KUENDIGUNG = "kuendigung"
KUENDIGUNG_AB = (1, 15)                 # ab 15.01. (Berlin) vorgemerkt, Kuendigung nur per CEO-Klick
KONF = {ART: {"mail_art": MAIL_ART, "feld": "aufforderung", "am": "aufgefordert_am", "text": text, "wort": "aufgefordert"},
        ERINNERUNG: {"mail_art": "beitrag_erinnerung", "feld": "erinnerung", "am": "erinnert_am", "text": erinnerung_text,
                     "wort": "erinnert"},
        KUENDIGUNG: {"mail_art": "beitrag_kuendigung", "feld": "kuendigung", "am": "gekuendigt_mail_am", "text": kuendigung_text,
                     "wort": "gekündigt"}}


def _heute_berlin(jetzt: datetime | None = None):
    from zoneinfo import ZoneInfo
    return (jetzt or datetime.now(timezone.utc)).astimezone(ZoneInfo("Europe/Berlin")).date()


def kuendigung_ab(jahr: int):
    from datetime import date
    return date(int(jahr), *KUENDIGUNG_AB)


def _mails(st: dict, jahr: int, art: str = ART) -> list[dict]:
    ma = KONF[art]["mail_art"]
    return sorted((x for x in (st.get("mails") or {}).values() if x.get("art") == ma and x.get("jahr") == jahr),
                  key=lambda x: x.get("seq", 0))


def _lauf(st: dict, jahr: int, art: str = ART) -> dict | None:
    return (st.get("beitrag_laeufe") or {}).get(f"{art}|{jahr}")


def _person(daten: dict | None, nummer: str) -> dict:
    return next((p for p in (daten or {}).get("mitglieder") or [] if str(p.get("nummer")) == str(nummer)), {})


def ergaenzen(st: dict, j: dict, daten: dict | None, heute=None) -> dict:
    """B1: Beitragsliste (`ob.jahr_stand`) um Verwendungszweck sowie Aufforderungs- und (B4) Erinnerungs-Status je
    Mitglied ergaenzen, dazu die Zusammenfassung je Lauf. Aendert nichts im Speicher."""
    if not j.get("ok"):
        return j
    from .ofc_verzeichnis import gekuendigte_nummern
    jahr, gek = j["jahr"], gekuendigte_nummern(st)
    heute = heute or _heute_berlin()
    for m in j["mitglieder"]:
        m["zweck"] = zweck(jahr, m["nummer"]) if m.get("soll_cent") else ""
        m["adresse_maskiert"] = maskiert((_person(daten, m["nummer"]).get("email") or "").strip())
    for art, k in KONF.items():
        mails, lauf = _mails(st, jahr, art), _lauf(st, jahr, art)
        im_lauf = set(lauf["nummern"]) if lauf and lauf.get("aktion") == "start" else set()
        z = {"bereit": 0, "gesendet": 0, "wartet": 0, "rueckfrage": 0, "gesperrt": 0, "fehler": 0, "spaeter": 0}
        for m in j["mitglieder"]:
            echt = [x for x in mails if x.get("nummer") == m["nummer"] and not x.get("test")]
            ok = [x for x in echt if x.get("status") == "gesendet"]
            fehl = [x for x in echt if x.get("status") == "fehler"]
            m[k["am"]] = ok[-1]["ts"] if ok else ""
            adresse = (_person(daten, m["nummer"]).get("email") or "").strip()
            if not m.get("soll_cent") or not j.get("erfasst"):
                a, h = "", ""
            elif ok:
                a, h = "gesendet", ""
            elif m["status"] in ("bezahlt", "erlassen"):
                a, h = "", ""
            elif m["nummer"] in gek:
                a, h = "gesperrt", "Mitglied gekündigt – keine Nachrichten mehr."
            elif "@" not in adresse:
                a, h = "gesperrt", "Keine E-Mail-Adresse im Verzeichnis."
            elif m["art"] not in STUFE:
                a, h = "rueckfrage", ("Vorstand – nur einzeln senden (Entscheidung E-B2)." if m["art"] == "vorstand"
                                      else "Mitgliedschaft unklar – bitte erst klären, dann einzeln senden.")
            elif m["status"] == "teilweise":
                a, h = "rueckfrage", "Schon teilweise bezahlt – nur einzeln senden."
            elif len(fehl) >= MAX_FEHLVERSUCHE:
                a, h = "fehler", "Senden zweimal fehlgeschlagen – bitte Adresse prüfen, dann einzeln senden."
            elif m["nummer"] in im_lauf:
                a, h = "wartet", ""
            else:
                a, h = "bereit", ""
            if art == KUENDIGUNG and a in ("bereit", "rueckfrage") and heute < kuendigung_ab(jahr):
                z["spaeter"] += a == "bereit"                                  # vor dem 15.01. nur zaehlen
                a, h = "", ""
            elif art == KUENDIGUNG and a == "rueckfrage":
                h = "Nicht automatisch kündigen – bitte selbst prüfen."
            m[k["feld"]], m[k["feld"] + "_hinweis"] = a, h
            if a:
                z[a] += 1
        test = [x for x in mails if x.get("test") and x.get("status") == "gesendet"]
        j[k["feld"]] = z | {"test_am": test[-1]["ts"] if test else "", "limit_stunde": LIMIT_STUNDE,
                            "lauf": {x: lauf.get(x) for x in ("aktion", "ts", "gestartet")} | {"anzahl": len(lauf["nummern"])}
                            if lauf else None}
    j[ERINNERUNG]["automatik"] = automatik_an(st, jahr)
    j[ERINNERUNG]["termin"] = f"{jahr}-01-08T{ERINNERUNG_STUNDE:02d}:00"
    j[KUENDIGUNG]["ab"] = kuendigung_ab(jahr).isoformat()
    j[KUENDIGUNG]["frei"] = heute >= kuendigung_ab(jahr)
    return j


def _stand(store, daten: dict | None, jahr: int) -> dict:
    st = store.stand()
    return ergaenzen(st, ob.jahr_stand(st, daten, jahr), daten)


def vorschau(store, daten: dict | None, jahr: int, nummer: str = "", art: str = ART) -> dict:
    """Mail-Vorschau (ein Mitglied, sonst das erste bereite) und Empfaenger-Uebersicht -- sendet nichts."""
    f = KONF[art]["feld"]
    j = _stand(store, daten, jahr)
    if not j.get("ok"):
        return j
    if not j["erfasst"]:
        return {"ok": False, "hinweis": f"Beiträge vor {j['start_jahr']} liefen vor LUNA."}
    kand = [m for m in j["mitglieder"] if m.get(f)]
    beispiele = kand or ([m for m in j["mitglieder"] if m.get("aufforderung") in ("bereit", "wartet", "gesendet")]
                         if art == KUENDIGUNG else [])                       # B5: Vorschau/Testmail schon vor dem 15.01.
    m = next((x for x in beispiele if x["nummer"] == nummer), None) if nummer else \
        next((x for x in beispiele if x.get(f) in ("bereit", "wartet")), None) or next(iter(beispiele), None)
    if not m:
        return {"ok": False, "hinweis": "Niemand mit offenem Beitrag."}
    extra = {"kuendigung_datum": max(_heute_berlin(), kuendigung_ab(jahr)).isoformat()} if art == KUENDIGUNG else {}
    betreff, t = KONF[art]["text"](m | {"vorname": _person(daten, m["nummer"]).get("vorname", "")} | extra, jahr)
    return {"ok": True, "jahr": jahr, "art": art, "beispiel": {k: m[k] for k in ("nummer", "name", "art_text", "zweck")} | {"status": m.get(f, "")},
            "betreff": betreff, "text": t, "uebersicht": j[f],
            "nicht_im_lauf": [{"nummer": x["nummer"], "name": x["name"], "status": x[f], "hinweis": x[f + "_hinweis"]}
                              for x in kand if x[f] in ("rueckfrage", "gesperrt", "fehler")]}


def _senden(store, postfach, m: dict, daten: dict | None, jahr: int, *, test: bool, von: str, art: str = ART) -> dict:
    p = _person(daten, m["nummer"])
    an = PAYPAL if test else (p.get("email") or "").strip()
    extra = {}
    if art == KUENDIGUNG:
        extra = {"kuendigung_datum": max(_heute_berlin(), kuendigung_ab(jahr)).isoformat(),
                 "karten_frei": len(_karten_frei(store.stand(), m["nummer"]))}
    betreff, t = KONF[art]["text"](m | {"vorname": p.get("vorname", "")} | extra, jahr)
    r = postfach.mail_senden(an, ("[TEST] " if test else "") + betreff, t, bestaetigt=True, absender_name=ABSENDER_NAME,
                             ofc_freigabe=True)
    store.erfassen("ofc_mail", {"id": "M-" + uuid.uuid4().hex[:10], "art": KONF[art]["mail_art"], "jahr": jahr, "nummer": m["nummer"],
                                "betrag_cent": m["soll_cent"], "verwendungszweck": m["zweck"], "an": maskiert(an), "test": test,
                                "status": "gesendet" if r.get("ok") else "fehler", "message_id": r.get("message_id", ""),
                                "hinweis": "" if r.get("ok") else str(r.get("hinweis", ""))[:200]}, von=von)
    if art == KUENDIGUNG and r.get("ok") and not test:
        r = r | {"archiv": archivieren(store, m["nummer"], jahr, von=von)}
    return r


def _karten_frei(st: dict, nummer: str) -> list[str]:
    from .ofc_bereich import _kuendigung_tickets
    return _kuendigung_tickets(st, str(nummer), _heute_berlin())[0]


def archivieren(store, nummer: str, jahr: int, *, von: str = "") -> dict:
    """B5 nach gesendeter Kuendigungsmail: unbezahlte Karten kommender Spiele zurueck an den Fanclub (wie MP5/E10a), Mitglied
    ins Archiv „Gekuendigt (Archiv)“ (keine Nachrichten mehr), Beitrag des Jahres als „erlassen“ (zaehlt nicht mehr als offen)."""
    from .ofc_store import inhaber_setzen, mitglied_setzen
    from .ofc_verzeichnis import kuendigen
    st = store.stand()
    pid = next((i for i, p in (st.get("verzeichnis") or {}).items() if str(p.get("nummer")) == str(nummer)
                and p.get("status") != "archiv"), None)
    if not pid:
        return {"ok": False, "hinweis": "Nicht im Verzeichnis gefunden – bitte von Hand archivieren."}
    frei = _karten_frei(st, nummer)
    for tn in frei:
        if st["tickets"][tn].get("begleit"):
            inhaber_setzen(store, tn, False, von=von)
        mitglied_setzen(store, tn, "", von=von)
    r = kuendigen(store, pid, datum=_heute_berlin().isoformat(),
                  notiz=f"Kündigung wegen nicht bezahlter Mitgliedsbeiträge {jahr} (§ 7 (2))", von=von)
    ob.beitrag_setzen(store, str(nummer), int(jahr), "erlassen", von=von)
    return r | {"karten_frei": len(frei)}


def testmail(store, postfach, daten: dict | None, jahr: int, nummer: str = "", *, von: str = "",
             jetzt: datetime | None = None, art: str = ART) -> dict:
    """Testmail an moin@ selbst (Betreff mit [TEST]) mit den Daten eines echten Mitglieds -- Pflicht vor dem Start."""
    v = vorschau(store, daten, jahr, nummer, art)
    if not v["ok"]:
        return v
    if _letzte_stunde(store.stand(), jetzt or datetime.now(timezone.utc)) >= LIMIT_STUNDE:
        return {"ok": False, "hinweis": f"Höchstens {LIMIT_STUNDE} Mails je Stunde – bitte später weiter."}
    m = next(x for x in _stand(store, daten, jahr)["mitglieder"] if x["nummer"] == v["beispiel"]["nummer"])
    r = _senden(store, postfach, m, daten, jahr, test=True, von=von, art=art)
    return {"ok": bool(r.get("ok")), "an": maskiert(PAYPAL), "hinweis": "" if r.get("ok") else (r.get("hinweis") or "Senden fehlgeschlagen.")}


def starten(store, postfach, daten: dict | None, jahr: int, anzahl: int, *, von: str = "", jetzt: datetime | None = None,
            art: str = ART) -> dict:
    """Lauf starten: alle „bereit“ werden vorgemerkt; sofort so viele wie das Stundenlimit erlaubt, der Rest im 15-Minuten-
    Lauf. `anzahl` muss der angezeigten Zahl entsprechen (Schutz vor Ueberraschungen)."""
    j = _stand(store, daten, jahr)
    if not j.get("ok"):
        return j
    if not j["erfasst"]:
        return {"ok": False, "hinweis": f"Beiträge vor {j['start_jahr']} liefen vor LUNA."}
    f = KONF[art]["feld"]
    if art == KUENDIGUNG and not j[f]["frei"]:
        return {"ok": False, "hinweis": f"Kündigen erst ab {kuendigung_ab(jahr).strftime('%d.%m.%Y')}."}
    if not j[f]["test_am"]:
        return {"ok": False, "hinweis": "Bitte zuerst die Testmail an moin@ senden und prüfen."}
    lauf = j[f]["lauf"]
    if lauf and lauf["aktion"] == "start":
        return {"ok": False, "hinweis": "Der Versand läuft schon."}
    bereit = [m["nummer"] for m in j["mitglieder"] if m.get(f) == "bereit"]
    if not bereit:
        return {"ok": False, "hinweis": "Niemand mehr bereit – alle aufgefordert oder gesperrt."}
    if int(anzahl) != len(bereit):
        return {"ok": False, "hinweis": f"Die Zahl hat sich geändert ({len(bereit)} statt {anzahl}) – bitte neu laden."}
    store.erfassen("ofc_beitrag_lauf", {"art": art, "jahr": jahr, "aktion": "start", "nummern": bereit}, von=von)
    return {"ok": True, "vorgemerkt": len(bereit)} | schritt(store, postfach, daten, jahr, jetzt=jetzt, art=art)


def anhalten(store, jahr: int, *, von: str = "", art: str = ART) -> dict:
    lauf = _lauf(store.stand(), jahr, art)
    if not lauf or lauf.get("aktion") != "start":
        return {"ok": False, "hinweis": "Es läuft kein Versand."}
    store.erfassen("ofc_beitrag_lauf", {"art": art, "jahr": jahr, "aktion": "stopp"}, von=von)
    return {"ok": True}


def schritt(store, postfach, daten: dict | None, jahr: int, *, jetzt: datetime | None = None, art: str = ART) -> dict:
    """Wartende des laufenden Laufs senden, bis das Stundenlimit erreicht ist; zum Schluss „fertig“."""
    jetzt = jetzt or datetime.now(timezone.utc)
    f = KONF[art]["feld"]
    lauf = _lauf(store.stand(), jahr, art)
    if not lauf or lauf.get("aktion") != "start":
        return {"gesendet": 0, "fehler": 0, "offen": 0}
    if daten is None:                                                # Liste nicht lesbar -> naechster Lauf
        return {"gesendet": 0, "fehler": 0, "offen": len(lauf["nummern"]), "hinweis": "Mitgliederliste nicht lesbar."}
    gesendet = fehler = 0
    while True:
        j = _stand(store, daten, jahr)
        warten = [m for m in j.get("mitglieder") or [] if m.get(f) == "wartet"]
        if not warten:
            store.erfassen("ofc_beitrag_lauf", {"art": art, "jahr": jahr, "aktion": "fertig"}, von="auto")
            return {"gesendet": gesendet, "fehler": fehler, "offen": 0, "fertig": True}
        if _letzte_stunde(store.stand(), jetzt) >= LIMIT_STUNDE:
            return {"gesendet": gesendet, "fehler": fehler, "offen": len(warten)}
        r = _senden(store, postfach, warten[0], daten, jahr, test=False, von="auto", art=art)
        gesendet, fehler = gesendet + bool(r.get("ok")), fehler + (not r.get("ok"))


def einzeln(store, postfach, daten: dict | None, jahr: int, nummer: str, *, erneut: bool = False, von: str = "",
            jetzt: datetime | None = None, art: str = ART) -> dict:
    """Ein Mitglied einzeln anschreiben: Aufforderung (auch „Rueckfrage“, nach Fehler; schon Aufgeforderte nur mit „erneut“)
    oder (B5) Kuendigung -- nur „bereit“/„Fehler“, ab 15.01., nie erneut."""
    f = KONF[art]["feld"]
    j = _stand(store, daten, jahr)
    if not j.get("ok"):
        return j
    m = next((x for x in j["mitglieder"] if x["nummer"] == str(nummer)), None)
    if not m or not m.get(f):
        return {"ok": False, "hinweis": ("Kündigen erst ab " + kuendigung_ab(jahr).strftime("%d.%m.%Y") + " und nur bei offenem Beitrag."
                                         if art == KUENDIGUNG else "Für dieses Mitglied ist kein Beitrag offen.")}
    if m[f] == "gesperrt":
        return {"ok": False, "hinweis": m[f + "_hinweis"]}
    if art == KUENDIGUNG and m[f] not in ("bereit", "fehler"):
        return {"ok": False, "hinweis": m[f + "_hinweis"] or "Schon gekündigt."}
    if m[f] == "gesendet" and not erneut:
        return {"ok": False, "hinweis": f"Schon am {m[KONF[art]['am']][:10]} {KONF[art]['wort']} – zum erneuten Senden „erneut“ wählen."}
    if _letzte_stunde(store.stand(), jetzt or datetime.now(timezone.utc)) >= LIMIT_STUNDE:
        return {"ok": False, "hinweis": f"Höchstens {LIMIT_STUNDE} Mails je Stunde – bitte später weiter."}
    r = _senden(store, postfach, m, daten, jahr, test=False, von=von, art=art)
    return {"ok": bool(r.get("ok")), "an": m["adresse_maskiert"], "archiv": r.get("archiv"),
            "hinweis": "" if r.get("ok") else (r.get("hinweis") or "Senden fehlgeschlagen.")}


def lauf_alle(store, postfach, daten: dict | None, *, jetzt: datetime | None = None, melden=None) -> dict:
    """Im 15-Minuten-Lauf: B4-Termine pruefen (Trockenlauf 07.01., Start 08.01.) und jeden gestarteten Lauf fortsetzen.
    `melden(text)` legt eine Telegram-Nachricht an den CEO in die Outbox."""
    erinnerung_termine(store, daten, jetzt=jetzt, melden=melden)
    ergebnis = {}
    for k, lf in (store.stand().get("beitrag_laeufe") or {}).items():
        if lf.get("art") in KONF and lf.get("aktion") == "start":
            r = ergebnis[k] = schritt(store, postfach, daten, int(lf["jahr"]), jetzt=jetzt, art=lf["art"])
            if r.get("fertig") and lf["art"] == KUENDIGUNG and melden:
                z = (_stand(store, daten, int(lf["jahr"])).get(KUENDIGUNG) or {})
                melden(f"✂️ Kündigungen {lf['jahr']} fertig: {z.get('gesendet', 0)} gekündigt und archiviert"
                       + (f", {z.get('fehler')} Fehler" if z.get("fehler") else "") + ".")
            if r.get("fertig") and lf["art"] == ERINNERUNG and melden:
                j = _stand(store, daten, int(lf["jahr"]))
                z = j.get(ERINNERUNG) or {}
                melden(f"🎫 Beitrags-Erinnerung {lf['jahr']} fertig: {z.get('gesendet', 0)} Mitglieder erinnert"
                       + (f", {z.get('fehler')} Fehler" if z.get("fehler") else "")
                       + f". Noch offen: {(j.get('stand') or {}).get('offen', 0)}. Frist 14.01., Kündigung ab 15.01. nur per Klick.")
    return ergebnis


# -- B4: Erinnerung am 08.01. automatisch -------------------------------------------------------------------------------
ERINNERUNG_STUNDE = 10                  # 08.01. ab 10:00 (Berlin)
VORSCHAU_STUNDE = 18                    # 07.01. ab 18:00: Trockenlauf-Liste per Telegram
LETZTER_TAG = 13                        # nach dem 13.01. startet die Automatik nicht mehr (Frist 14.01.)
VORMERK_STUNDE = 9                      # 15.01. ab 09:00: Liste der Vorgemerkten per Telegram (B5)


def automatik_an(st: dict, jahr: int) -> bool:
    """Notbremse: `ofc_einstellung` beitrag_erinnerung_aus_<jahr> = True schaltet die automatische Erinnerung ab."""
    return not (st.get("einstellungen") or {}).get(f"beitrag_erinnerung_aus_{jahr}")


def automatik_setzen(store, jahr: int, an: bool, *, von: str = "") -> dict:
    store.erfassen("ofc_einstellung", {f"beitrag_erinnerung_aus_{jahr}": not an}, von=von)
    return {"ok": True, "jahr": jahr, "automatik": bool(an)}


def _berlin(jetzt: datetime) -> datetime:
    from zoneinfo import ZoneInfo
    return jetzt.astimezone(ZoneInfo("Europe/Berlin"))


def erinnerung_termine(store, daten: dict | None, *, jetzt: datetime | None = None, melden=None) -> dict:
    """07.01. ab 18 Uhr: Trockenlauf (wer morgen erinnert wird) per Telegram, einmal. 08.01. ab 10 Uhr (bis 13.01.): Lauf
    „erinnerung“ mit allen dann noch Offenen starten, einmal -- nur wenn die Automatik an ist und niemand angehalten hat."""
    lokal = _berlin(jetzt or datetime.now(timezone.utc))
    jahr = lokal.year
    if lokal.month != 1 or daten is None:
        return {"aktion": ""}
    st = store.stand()
    lauf = _lauf(st, jahr, ERINNERUNG)
    an = automatik_an(st, jahr)
    if lokal.day == 7 and lokal.hour >= VORSCHAU_STUNDE and not lauf:
        j = _stand(store, daten, jahr)
        bereit = [m["nummer"] for m in j.get("mitglieder") or [] if m.get("erinnerung") == "bereit"]
        store.erfassen("ofc_beitrag_lauf", {"art": ERINNERUNG, "jahr": jahr, "aktion": "vorschau", "nummern": bereit}, von="auto")
        if melden:
            melden(f"🎫 Morgen ab {ERINNERUNG_STUNDE} Uhr Beitrags-Erinnerung {jahr} an {len(bereit)} Mitglieder"
                   + (f" (Nr. {', '.join(bereit[:40])}{' …' if len(bereit) > 40 else ''})" if bereit else "")
                   + (". Automatik ist AUS – es geht nichts raus." if not an else
                      ". Notbremse: LUNA-OS → OFC → Beiträge → „Automatik aus“."))
        return {"aktion": "vorschau", "anzahl": len(bereit)}
    kl = _lauf(st, jahr, KUENDIGUNG)
    if lokal.day >= KUENDIGUNG_AB[1] and lokal.hour >= VORMERK_STUNDE and not kl:
        j = _stand(store, daten, jahr)
        vor = [m["nummer"] for m in j.get("mitglieder") or [] if m.get("kuendigung") == "bereit"]
        store.erfassen("ofc_beitrag_lauf", {"art": KUENDIGUNG, "jahr": jahr, "aktion": "vorschau", "nummern": vor}, von="auto")
        if melden:
            melden(f"✂️ Beiträge {jahr}: {len(vor)} Mitglieder ohne Zahlung und ohne Wechsel – zur Kündigung vorgemerkt"
                   + (f" (Nr. {', '.join(vor[:40])}{' …' if len(vor) > 40 else ''})" if vor else "")
                   + ". Kündigen nur per Klick: LUNA-OS → OFC → Beiträge." if vor else
                   f"✂️ Beiträge {jahr}: niemand zur Kündigung vorgemerkt – alle bezahlt oder umgestellt.")
        return {"aktion": "vormerken", "anzahl": len(vor)}
    if 8 <= lokal.day <= LETZTER_TAG and (lokal.day > 8 or lokal.hour >= ERINNERUNG_STUNDE) and an \
            and (not lauf or lauf.get("aktion") == "vorschau"):
        j = _stand(store, daten, jahr)
        if not j.get("ok") or not j.get("erfasst"):
            return {"aktion": ""}
        bereit = [m["nummer"] for m in j["mitglieder"] if m.get("erinnerung") == "bereit"]
        if not bereit:
            store.erfassen("ofc_beitrag_lauf", {"art": ERINNERUNG, "jahr": jahr, "aktion": "fertig"}, von="auto")
            if melden:
                melden(f"🎫 Beitrags-Erinnerung {jahr}: niemand mehr offen – keine Mail nötig.")
            return {"aktion": "fertig", "anzahl": 0}
        store.erfassen("ofc_beitrag_lauf", {"art": ERINNERUNG, "jahr": jahr, "aktion": "start", "nummern": bereit}, von="auto")
        return {"aktion": "start", "anzahl": len(bereit)}
    return {"aktion": ""}
