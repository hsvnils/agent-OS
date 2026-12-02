"""OFC_PORTAL MP3 (CEO-Go 2026-11-30): Mitgliedsantrag ueber das oeffentliche Formular -- LUNA-Seite.

Ablauf (Sicherheitskonzept 04, CEO-bestaetigt):
1. Das Formular laeuft im eigenen Container `ofc-portal` (ohne Schluessel). Es legt Antraege und Bestaetigungs-Klicks als
   Auftrag in `ofc_portal_daten/queue/eingang/` ab und liest nur den Auszug `ofc_portal_daten/auszug/` (gueltige Satzung,
   PDF, Logo).
2. LUNA-OS prueft den Antrag erneut, legt ihn **unbestaetigt** in `ofc_portal_daten/offen/` ab (nicht im Fanclub-Protokoll)
   und schickt Mail M1 mit Bestaetigungslink (24 Stunden, Token nur gehasht gespeichert).
3. Nach dem Klick wird daraus eine Anfrage im LUNA-Verzeichnis (Status `anfrage`, mit bestaetigter Satzungsfassung);
   Mail M2 mit der Satzung als PDF; Hinweis in der Glocke (kein Telegram).
4. Aufnehmen/Ablehnen macht der CEO in LUNA-OS (M3 mit anteiligem erstem Beitrag nach E9c, M4 optional).
Grenzen: je Adresse hoechstens 2 Bestaetigungsmails am Tag, insgesamt 30 pro Stunde. Keine KI.
Loeschen (CEO-Freigabe 2026-11-30, „erst nach 30 Tagen loeschen“): **nicht bestaetigte** Antraege (offen/abgelaufen) und die
Transportkopien der Warteschlange (`erledigt/`, `ergebnis/`) 30 Tage nach dem Eingang -- sonst nichts. Bestaetigte Antraege
und alles im Fanclub-Protokoll bleiben."""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

GUELTIG_STUNDEN = 24
LOESCHEN_TAGE = 30                                               # CEO 2026-11-30: unbestaetigte Antraege nach 30 Tagen loeschen
MAX_JE_ADRESSE_TAG = 2
MAX_JE_STUNDE = 30
FOERDER_MIN_CENT = 4001
ARTEN = {"standard": "Standard (kostenfrei)", "gold": "Gold (40 € im Jahr)", "foerder": "Förder (eigener Betrag)"}
ANREDEN = ("Herr", "Frau", "Divers", "Keine Angabe")
_MAIL = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+")
_GRUSS = "Viele Grüße\nHSVInside – Offizieller Fanclub des Hamburger SV\n"


def an(env=None) -> bool:
    """Schalter `OFC_PORTAL_AN` (Standard aus): ohne ihn verarbeitet LUNA keine Formular-Auftraege."""
    return ((env if env is not None else os.environ).get("OFC_PORTAL_AN") or "0").strip().lower() in ("1", "ja", "an", "true")


def portal_url(env=None) -> str:
    return ((env if env is not None else os.environ).get("OFC_PORTAL_URL") or "").strip().rstrip("/")


def _jetzt() -> datetime:
    return datetime.now(timezone.utc)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _euro(cent: int) -> str:
    return f"{cent // 100:,}".replace(",", ".") + f",{cent % 100:02d} €"


def _cent(text: str) -> int | None:
    t = re.sub(r"[€\s]", "", str(text or "")).replace(".", "").replace(",", ".") if "," in str(text or "") \
        else re.sub(r"[€\s]", "", str(text or ""))
    try:
        return int(round(float(t) * 100)) if t else None
    except ValueError:
        return None


def _alter(geburt: date, heute: date) -> int:
    return heute.year - geburt.year - ((heute.month, heute.day) < (geburt.month, geburt.day))


# -- Pruefung (Portal prueft vor, LUNA entscheidet) ---------------------------------------------------------------------
def pruefen(d: dict, heute: date, satzung_id: str) -> tuple[dict, dict]:
    """Formulardaten -> (saubere Felder, Fehler je Feld). Pflicht nach E9/E9a/E9c."""
    f = {k: re.sub(r"\s+", " ", str(d.get(k) or "")).strip()[:300] for k in
         ("anrede", "vorname", "nachname", "email", "handy", "strasse", "plz", "ort", "geburtstag", "mitgliedschaft",
          "foerder_betrag", "hsv_mitglied", "hsv_nr", "anderer_fanclub", "erz_name", "erz_email", "satzung_fassung")}
    f["kommentar"] = str(d.get("kommentar") or "").strip()[:1000]
    fehler: dict = {}
    if f["anrede"] not in ANREDEN:
        fehler["anrede"] = "Bitte wählen."
    for k, t in (("vorname", "Vorname"), ("nachname", "Nachname"), ("strasse", "Straße und Hausnummer"), ("ort", "Ort")):
        if len(f[k]) < 2:
            fehler[k] = f"{t} fehlt."
    if not _MAIL.fullmatch(f["email"]):
        fehler["email"] = "Bitte eine gültige E-Mail-Adresse."
    if len(re.sub(r"\D", "", f["handy"])) < 6:
        fehler["handy"] = "Bitte eine Handynummer (Satzung § 9)."
    if not re.fullmatch(r"\d{4,5}", f["plz"]):
        fehler["plz"] = "Postleitzahl prüfen."
    geb = None
    try:
        geb = date.fromisoformat(f["geburtstag"])
    except ValueError:
        m = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", f["geburtstag"])
        if m:
            try:
                geb = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
            except ValueError:
                geb = None
    if not geb or not (0 <= _alter(geb, heute) <= 120):
        fehler["geburtstag"] = "Bitte das Geburtsdatum."
    else:
        f["geburtstag"] = geb.strftime("%d.%m.%Y")
        f["minderjaehrig"] = _alter(geb, heute) < 18
        if f["minderjaehrig"]:
            if len(f["erz_name"]) < 3:
                fehler["erz_name"] = "Unter 18: Name einer erziehungsberechtigten Person."
            if not _MAIL.fullmatch(f["erz_email"]):
                fehler["erz_email"] = "Unter 18: E-Mail der erziehungsberechtigten Person."
            if str(d.get("erz_ok") or "") not in ("1", "on", "ja", "true"):
                fehler["erz_ok"] = "Unter 18: Zustimmung der Erziehungsberechtigten bestätigen."
        else:
            f["erz_name"] = f["erz_email"] = ""
    if f["mitgliedschaft"] not in ARTEN:
        fehler["mitgliedschaft"] = "Bitte die Mitgliedschaft wählen."
    if f["mitgliedschaft"] == "foerder":
        c = _cent(f["foerder_betrag"])
        if c is None or c < FOERDER_MIN_CENT:
            fehler["foerder_betrag"] = "Förder: Betrag in Euro, mindestens 40,01 €."
        else:
            f["foerder_betrag"] = _euro(c)
    else:
        f["foerder_betrag"] = ""
    f["hsv_mitglied"] = f["hsv_mitglied"].lower()
    if f["hsv_mitglied"] not in ("ja", "nein"):
        fehler["hsv_mitglied"] = "HSV-Mitglied: Ja oder Nein."
    if f["hsv_mitglied"] != "ja":
        f["hsv_nr"] = ""
    for k, t in (("satzung_ok", "Bitte die Satzung bestätigen."), ("datenschutz_ok", "Bitte den Datenschutzhinweis bestätigen.")):
        if str(d.get(k) or "") not in ("1", "on", "ja", "true"):
            fehler[k] = t
    if not satzung_id or f["satzung_fassung"] != satzung_id:
        fehler["satzung_fassung"] = "Die Satzung wurde inzwischen geändert – bitte das Formular neu laden."
    return f, fehler


def beitrag_erstes_jahr(art: str, foerder: str, aufnahme: date) -> tuple[int, int]:
    """E9c: anteilig pro angefangenem Monat bis 31.12. -> (Cent, Monate). Standard = 0."""
    jahr_cent = 4000 if art == "gold" else (_cent(foerder) or 0) if art == "foerder" else 0
    monate = 13 - aufnahme.month
    return (int(round(jahr_cent * monate / 12)), monate) if jahr_cent else (0, monate)


# -- Auszug fuer das Portal (nur oeffentliche Daten) --------------------------------------------------------------------
def auszug_schreiben(store, ordner: Path, logo: Path | None) -> bool:
    """Gueltige Satzung (Text + PDF) und Logo fuer das Formular. Schreibt nur bei Aenderung (atomar). -> geaendert?"""
    from .ofc_satzung import gueltige, pdf
    g = gueltige(store.stand())
    ziel = ordner / "auszug"
    ziel.mkdir(parents=True, exist_ok=True)
    if not g:
        return False
    daten = {"id": g["id"], "ausgabestand": g.get("ausgabestand", ""), "titel": g.get("titel", ""),
             "untertitel": g.get("untertitel", ""), "paragraphen": g.get("paragraphen") or []}
    roh = json.dumps(daten, ensure_ascii=False, sort_keys=True)
    alt = (ziel / "satzung.json").read_text(encoding="utf-8") if (ziel / "satzung.json").is_file() else ""
    logo_neu = logo and logo.is_file() and (not (ziel / "logo.png").is_file()
                                            or (ziel / "logo.png").read_bytes() != logo.read_bytes())
    if roh == alt and not logo_neu:
        return False

    def schreiben(name: str, inhalt: bytes) -> None:
        tmp = ziel / f".{name}.tmp"
        tmp.write_bytes(inhalt)
        os.replace(tmp, ziel / name)

    if logo_neu:
        schreiben("logo.png", logo.read_bytes())
    schreiben("satzung.pdf", pdf(g, logo if logo and logo.is_file() else None))
    schreiben("satzung.json", roh.encode())
    return True


# -- Mails (freigegebene Texte M1-M4, CEO 2026-11-30) ------------------------------------------------------------------
def m1(vorname: str, link: str) -> tuple[str, str]:
    return ("HSVInside: Bitte bestätige deine E-Mail-Adresse",
            f"Moin {vorname},\n\ndanke für deinen Antrag auf Mitgliedschaft im Fanclub HSVInside! Bitte bestätige kurz, dass diese E-Mail-Adresse "
            f"dir gehört:\n\n{link}\n\nDer Link gilt 24 Stunden. Erst danach geht dein Antrag an den Vorstand.\n"
            "Du hast keinen Antrag gestellt? Dann ignoriere diese Mail einfach – ohne Bestätigung speichern wir nichts dauerhaft.\n\n"
            + _GRUSS)


def _art_text(f: dict) -> str:
    return {"standard": "Standard (kostenfrei)", "gold": "Gold", "foerder": "Förder"}.get(f.get("mitgliedschaft"), "") + (
        f" mit {f['foerder_betrag']} im Jahr" if f.get("mitgliedschaft") == "foerder" and f.get("foerder_betrag") else "")


def m2(f: dict, stand: str) -> tuple[str, str]:
    return ("HSVInside: Dein Mitgliedsantrag ist da",
            f"Moin {f['vorname']},\n\ndein Antrag ist bei uns angekommen. Der Vorstand schaut ihn sich an und du bekommst Bescheid, "
            f"sobald er entschieden ist.\n\nDeine Angaben: {_art_text(f)}\nBestätigt hast du die Satzung in der Fassung vom "
            f"{stand} (im Anhang als PDF).\n\n" + _GRUSS)


def m3(p: dict, nummer: str, aufnahme: date, wa: list[dict] | None = None) -> tuple[str, str]:
    from .ofc_versand import PAYPAL
    art = p.get("mitgliedschaft") or ""
    cent, monate = beitrag_erstes_jahr(art, p.get("foerder_betrag") or p.get("beitrag") or "", aufnahme)
    monat = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November",
             "Dezember")[aufnahme.month - 1]
    text = (f"Moin {p.get('vorname', '')},\n\nherzlich willkommen in deinem Fanclub HSVInside! Der Vorstand hat deinen Antrag angenommen.\n\n"
            f"Deine Mitgliedsnummer: {nummer}\nMitgliedschaft: {_art_text(p) or '–'}\nMitglied seit: {aufnahme.strftime('%d.%m.%Y')}\n\n")
    if cent:
        jahr_cent = 4000 if art == "gold" else _cent(p.get("foerder_betrag") or p.get("beitrag") or "") or 0
        frist = aufnahme + timedelta(days=14)
        text += (f"Dein erster Beitrag für {aufnahme.year}: {_euro(cent)} ({monate} von 12 Monaten, anteilig ab {monat}).\n"
                 f"Bitte zahle ihn innerhalb von 14 Tagen, also bis {frist.strftime('%d.%m.%Y')}, per PayPal an {PAYPAL}.\n"
                 f"Verwendungszweck: {aufnahme.year}-{nummer}\n"
                 f"Ab {aufnahme.year + 1} ist der Jahresbeitrag von {_euro(jahr_cent)} jeweils zum 01.01. fällig (spätestens bis "
                 f"zum 14.01.), dann mit dem Verwendungszweck {aufnahme.year + 1}-{nummer}.\n\n")
    if wa:                                                       # E17 (CEO 2026-12-01): WhatsApp-Gruppen
        text += "".join(f"{x['titel']}: {x['url']}\n" for x in wa) + "\n"
    if art in ("gold", "foerder"):                               # CEO 2026-12-01: Erwartung zu HSV-Karten
        from .ofc_bereich import GOLD_HINWEIS
        text += ("Als " + ("Gold" if art == "gold" else "Förder") + "-Mitglied kannst du dich auf HSV-Karten bewerben. "
                 + GOLD_HINWEIS + "\n\n")
    text += ("Bitte nutze bei Zahlungen an den Fanclub immer genau den Verwendungszweck aus der jeweiligen Zahlungsaufforderung – "
             "so können wir deine Zahlung sofort zuordnen.\nÄndern sich E-Mail-Adresse oder Handynummer, sag uns bitte Bescheid "
             "(Satzung § 9) – bald auch selbst im Mitgliederbereich.\n\nDie Satzung findest du im Anhang.\n\n" + _GRUSS)
    return f"HSVInside: Willkommen im Fanclub – deine Mitgliedsnummer {nummer}", text


def m4(vorname: str) -> tuple[str, str]:
    return ("HSVInside: Dein Mitgliedsantrag",
            f"Moin {vorname},\n\ndanke für dein Interesse an unserem Fanclub HSVInside. Leider können wir deinen Antrag nicht annehmen.\n"
            "(Nach unserer Satzung § 4 Abs. 2 nennen wir dafür keine Gründe.)\n\n" + _GRUSS)


def _satzung_anhang(store, logo: Path | None) -> tuple[list, str]:
    from .ofc_satzung import _de, gueltige, pdf
    g = gueltige(store.stand())
    if not g:
        return [], ""
    stand = _de(g.get("ausgabestand", ""))
    return [(f"HSVInside-Satzung-{g.get('ausgabestand', '')}.pdf", pdf(g, logo), "application/pdf")], stand


def _senden(postfach, an_: str, betreff: str, text: str, anhaenge: list | None = None) -> dict:
    try:
        return postfach.mail_senden(an_, betreff, text, bestaetigt=True, anhaenge=anhaenge or None, ofc_freigabe=True)
    except Exception as exc:                                      # ohne Fehlertext (koennte Zugangsdaten enthalten)
        return {"ok": False, "hinweis": exc.__class__.__name__}


# -- Warteschlange --------------------------------------------------------------------------------------------------
def _offen(ordner: Path) -> list[dict]:
    o = ordner / "offen"
    out = []
    for p in sorted(o.glob("A-*.json")) if o.is_dir() else []:
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return out


def _offen_speichern(ordner: Path, a: dict) -> None:
    o = ordner / "offen"
    o.mkdir(parents=True, exist_ok=True)
    tmp = o / f".{a['id']}.tmp"
    tmp.write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, o / f"{a['id']}.json")


def _ergebnis(ordner: Path, job: str, daten: dict) -> None:
    e = ordner / "queue" / "ergebnis"
    e.mkdir(parents=True, exist_ok=True)
    tmp = e / f".{job}.tmp"
    tmp.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, e / f"{job}.json")


def _erledigt(ordner: Path, datei: Path) -> None:
    z = ordner / "queue" / "erledigt"
    z.mkdir(parents=True, exist_ok=True)
    os.replace(datei, z / datei.name)                            # nie loeschen


def _antrag(store, postfach, ordner: Path, job: dict, jetzt: datetime, env) -> str:
    from .ofc_satzung import gueltige
    g = gueltige(store.stand())
    f, fehler = pruefen(job.get("daten") or {}, jetzt.date(), (g or {}).get("id", ""))
    if fehler:
        return "ungueltig"
    url = portal_url(env)
    if not url:
        return "ohne_url"
    mail = f["email"].casefold()
    alle = _offen(ordner)
    tag, stunde = (jetzt - timedelta(days=1)).isoformat(), (jetzt - timedelta(hours=1)).isoformat()
    if sum(1 for a in alle if a.get("email_cf") == mail and a.get("erstellt", "") >= tag) >= MAX_JE_ADRESSE_TAG:
        return "grenze_adresse"
    if sum(1 for a in alle if a.get("erstellt", "") >= stunde) >= MAX_JE_STUNDE:
        return "grenze_stunde"
    token = secrets.token_urlsafe(32)
    a = {"id": "A-" + uuid.uuid4().hex[:12], "erstellt": jetzt.isoformat(timespec="seconds"), "email_cf": mail,
         "token_hash": _hash(token), "ablauf": (jetzt + timedelta(hours=GUELTIG_STUNDEN)).isoformat(timespec="seconds"),
         "status": "unbestaetigt", "daten": f}
    betreff, text = m1(f["vorname"], f"{url}/bestaetigen?t={token}")
    r = _senden(postfach, f["email"], betreff, text)
    a["m1"] = "gesendet" if r.get("ok") else "fehler"
    _offen_speichern(ordner, a)
    return "m1" if r.get("ok") else "mail_fehler"


def anfrage_anlegen(store, f: dict, satzung: str, *, von: str = "portal") -> str:
    """Bestaetigter Antrag -> Eintrag im LUNA-Verzeichnis (Status `anfrage`). -> Verzeichnis-ID."""
    from .ofc_verzeichnis import eintraege
    st = store.stand()
    mail = f["email"].casefold()
    gleich = [p for p in eintraege(st) if (p.get("email") or "").casefold() == mail and p.get("status") in ("mitglied", "anfrage")]
    hinweis = "; ".join(f"gleiche E-Mail wie {'Nr. ' + str(p['nummer']) if p.get('nummer') else 'offene Anfrage'}"
                        for p in gleich)
    pid = "P-" + uuid.uuid4().hex[:10]
    eintrag = {"id": pid, "status": "anfrage", "quelle": "formular", "anfrage_am": date.today().isoformat(),
               "anrede": f["anrede"] if f["anrede"] != "Keine Angabe" else "", "vorname": f["vorname"], "nachname": f["nachname"],
               "email": f["email"], "handy": f["handy"], "adresse": f"{f['strasse']}, {f['plz']} {f['ort']}",
               "geburtstag": f["geburtstag"], "mitgliedschaft": f["mitgliedschaft"], "foerder_betrag": f["foerder_betrag"],
               "beitrag": f["foerder_betrag"] if f["mitgliedschaft"] == "foerder" else "", "hsv_mitglied": f["hsv_mitglied"],
               "hsv_nr": f["hsv_nr"], "anderer_fanclub": f["anderer_fanclub"], "kommentar": f["kommentar"],
               "erz_name": f.get("erz_name", ""), "erz_email": f.get("erz_email", ""), "satzung_fassung": satzung,
               "antrag_hinweis": hinweis}
    store.erfassen("ofc_verzeichnis", eintrag, von=von)
    return pid


def _bestaetigung(store, postfach, ordner: Path, job: dict, jetzt: datetime, logo: Path | None) -> dict:
    from .ofc_satzung import gueltige
    h = _hash(str(job.get("token") or ""))
    a = next((x for x in _offen(ordner) if secrets.compare_digest(x.get("token_hash", ""), h)), None)
    if not a:
        return {"ok": False, "grund": "ungueltig"}
    if a.get("status") == "bestaetigt":
        return {"ok": True, "grund": "schon"}
    if a.get("ablauf", "") < jetzt.isoformat():
        a["status"] = "abgelaufen"
        _offen_speichern(ordner, a)
        return {"ok": False, "grund": "abgelaufen"}
    g = gueltige(store.stand()) or {}
    satzung = f"{g.get('id', '')} (Ausgabestand {g.get('ausgabestand', '')})"
    pid = anfrage_anlegen(store, a["daten"], satzung)
    store.erfassen("ofc_antrag", {"antrag": a["id"], "pid": pid, "satzung": g.get("id", ""),
                                  "minderjaehrig": bool(a["daten"].get("minderjaehrig"))}, von="portal")
    a.update(status="bestaetigt", bestaetigt=jetzt.isoformat(timespec="seconds"), pid=pid)
    anh, stand = _satzung_anhang(store, logo)
    betreff, text = m2(a["daten"], stand)
    a["m2"] = "gesendet" if _senden(postfach, a["daten"]["email"], betreff, text, anh).get("ok") else "fehler"
    _offen_speichern(ordner, a)
    return {"ok": True, "grund": "bestaetigt"}


def aufraeumen(ordner: Path, jetzt: datetime) -> dict:
    """CEO-Freigabe 2026-11-30: nach 30 Tagen loeschen -- nicht bestaetigte Antraege und Kopien der Warteschlange.
    MP10 (CEO-Go 2026-12-01): auch die Kopie eines bestaetigten Antrags 30 Tage nach der Bestaetigung (die Daten stehen
    dann im Verzeichnis und folgen dessen Loeschfristen)."""
    grenze = jetzt - timedelta(days=LOESCHEN_TAGE)
    n = {"antraege": 0, "warteschlange": 0}
    for a in _offen(ordner):
        if a.get("status") != "bestaetigt" and a.get("erstellt", "9") < grenze.isoformat():
            (ordner / "offen" / f"{a['id']}.json").unlink(missing_ok=True)
            n["antraege"] += 1
        elif a.get("status") == "bestaetigt" and a.get("bestaetigt", "9") < grenze.isoformat():
            (ordner / "offen" / f"{a['id']}.json").unlink(missing_ok=True)   # MP10: Kopie, Daten stehen im Verzeichnis
            n["kopien"] = n.get("kopien", 0) + 1
    for teil in ("erledigt", "ergebnis"):
        d = ordner / "queue" / teil
        for f in d.glob("*.json") if d.is_dir() else []:
            try:
                alt = datetime.fromtimestamp(f.stat().st_mtime, timezone.utc) < grenze
            except OSError:
                alt = False
            if alt:
                f.unlink(missing_ok=True)
                n["warteschlange"] += 1
    return n


_LETZTES_AUFRAEUMEN: dict = {}


def lauf(store, postfach, ordner: Path, *, logo: Path | None = None, env=None, jetzt: datetime | None = None,
         saison: Path | None = None) -> dict:
    """Auftraege des Portals abarbeiten (alle paar Sekunden). Nur mit `OFC_PORTAL_AN=1`."""
    if not an(env):
        return {"ok": True, "aus": True}
    jetzt = jetzt or _jetzt()
    try:
        auszug_schreiben(store, ordner, logo)
    except Exception:
        pass
    from . import ofc_bereich as bereich                          # MP2: Mitgliederbereich
    if bereich.auszug_faellig(ordner, jetzt):                      # hoechstens alle 30 s
        try:
            bereich.auszug_mitglieder(store, ordner, saison=saison, jetzt=jetzt)
        except Exception:
            pass
        try:                                                       # E18: Info-Mail an alle (nur nach Freigabe + Start)
            bereich.e18_lauf(store, postfach, jetzt)
        except Exception:
            pass
    k = str(ordner)
    if not _LETZTES_AUFRAEUMEN.get(k) or jetzt - _LETZTES_AUFRAEUMEN[k] > timedelta(hours=1):   # hoechstens stuendlich
        _LETZTES_AUFRAEUMEN[k] = jetzt
        try:
            aufraeumen(ordner, jetzt)
        except Exception:
            pass
    ein = ordner / "queue" / "eingang"
    zaehler: dict = {}
    for datei in sorted(ein.glob("*.json")) if ein.is_dir() else []:
        try:
            job = json.loads(datei.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            job = {}
        art, jid = job.get("art"), re.sub(r"[^A-Za-z0-9-]", "", str(job.get("id") or datei.stem))[:40]
        if art == "antrag" and postfach.verfuegbar():
            z = _antrag(store, postfach, ordner, job, jetzt, env)
        elif art == "bestaetigung" and postfach.verfuegbar():
            r = _bestaetigung(store, postfach, ordner, job, jetzt, logo)
            _ergebnis(ordner, jid, r)
            z = r["grund"]
        elif art == "login" and postfach.verfuegbar():
            z = bereich.link_anfordern(store, postfach, ordner, str(job.get("email") or "")[:200], jetzt, portal_url(env))
        elif art == "login_einloesen":
            r = bereich.link_einloesen(store, ordner, str(job.get("token") or "")[:200], str(job.get("sitzung") or ""), jetzt,
                                       saison=saison)
            _ergebnis(ordner, jid, r)
            z = r["grund"]
        elif art == "abmelden":
            z = bereich.abmelden(ordner, str(job.get("sitzung") or ""))
        elif art == "daten":                                     # MP4
            r = bereich.daten_aendern(store, ordner, job, jetzt, saison=saison)
            _ergebnis(ordner, jid, r)
            z = r["grund"]
        elif art == "mail_aendern" and postfach.verfuegbar():
            r = bereich.mail_aendern(store, postfach, ordner, job, jetzt, portal_url(env))
            _ergebnis(ordner, jid, r)
            z = r["grund"]
        elif art == "mail_bestaetigen":
            r = bereich.mail_bestaetigen(store, ordner, str(job.get("token") or "")[:200], jetzt, saison=saison)
            _ergebnis(ordner, jid, r)
            z = r["grund"]
        elif art == "kuendigung" and postfach.verfuegbar():      # MP5
            r = bereich.kuendigung_anfragen(store, postfach, ordner, job, jetzt, saison=saison)
            _ergebnis(ordner, jid, r)
            z = r["grund"]
        elif art in ("verbinden", "verbindung", "bewerben", "bewerbung_zurueck"):   # MP7/MP8
            r = bereich.karten_auftrag(store, postfach, ordner, job, jetzt, saison=saison)
            _ergebnis(ordner, jid, r)
            z = r["grund"]
        elif art in ("antrag", "bestaetigung", "login", "mail_aendern", "kuendigung"):
            continue                                             # Postfach fehlt -> spaeter erneut
        else:
            z = "unbekannt"
        zaehler[z] = zaehler.get(z, 0) + 1
        _erledigt(ordner, datei)
    return {"ok": True, "zaehler": zaehler}


# -- Aufnahme / Ablehnung (CEO in LUNA-OS) --------------------------------------------------------------------------
def willkommen_senden(store, postfach, pid: str, logo: Path | None) -> dict:
    """M3 nach dem Aufnehmen (nur auf CEO-Klick)."""
    p = (store.stand().get("verzeichnis") or {}).get(pid)
    if not p or p.get("status") != "mitglied" or not p.get("nummer"):
        return {"ok": False, "hinweis": "Kein aufgenommenes Mitglied."}
    if not _MAIL.fullmatch(p.get("email") or ""):
        return {"ok": False, "hinweis": "Keine gültige E-Mail-Adresse."}
    from .ofc_bereich import whatsapp
    betreff, text = m3(p, str(p["nummer"]), date.today(), whatsapp(store.stand(), p.get("mitgliedschaft") or ""))
    anh, _ = _satzung_anhang(store, logo)
    r = _senden(postfach, p["email"], betreff, text, anh)
    store.erfassen("ofc_mitglied_mail", {"pid": pid, "art": "willkommen", "status": "gesendet" if r.get("ok") else "fehler"},
                   von="LUNA-OS")
    return {"ok": bool(r.get("ok")), "hinweis": "" if r.get("ok") else (r.get("hinweis") or "Mail nicht gesendet.")}


def ablehnung_senden(store, postfach, pid: str) -> dict:
    p = (store.stand().get("verzeichnis") or {}).get(pid)
    if not p or p.get("status") != "abgelehnt":
        return {"ok": False, "hinweis": "Keine abgelehnte Anfrage."}
    betreff, text = m4(p.get("vorname", ""))
    r = _senden(postfach, p.get("email", ""), betreff, text)
    store.erfassen("ofc_mitglied_mail", {"pid": pid, "art": "ablehnung", "status": "gesendet" if r.get("ok") else "fehler"},
                   von="LUNA-OS")
    return {"ok": bool(r.get("ok")), "hinweis": "" if r.get("ok") else (r.get("hinweis") or "Mail nicht gesendet.")}


def offene_formular_anfragen(st: dict) -> int:
    return sum(1 for p in (st.get("verzeichnis") or {}).values() if p.get("status") == "anfrage" and p.get("quelle") == "formular")
