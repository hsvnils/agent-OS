"""MAILVERSAND_ALLINKL M1: Kundenmails ueber das eigene Postfach bei All-Inkl (luna@hanserautisch.de) statt Gmail.

Gleicher Aufruf wie `GoogleWorkspace.mail_senden` (an, betreff, text, anhaenge, absender_name, bestaetigt) -- die
Senden-Ablaeufe (PDF-Ablage, Firmenakte, Status, Erinnerungen) bleiben unveraendert. Versand per SMTP (SSL 465 bzw.
STARTTLS 587), danach Ablage der identischen Mail per IMAP in „Gesendet“ und als .eml ueber `mail_roh`.

Welcher Weg gilt, entscheidet allein der Schalter `KUNDENVERSAND` (gmail | allinkl) in `orchestrator/.env`; es gibt
**keinen automatischen Rueckfall** auf Gmail, damit kein Kunde Mails von zwei Absendern bekommt. Zugangsdaten nur aus
der `.env`, nie in Fehlertexten oder Logs.
"""
from __future__ import annotations

import email
import imaplib
import re
import smtplib
import ssl
import time
import uuid
from email.message import EmailMessage
from email.utils import formatdate

SCHLUESSEL = ("ALLINKL_SMTP_HOST", "ALLINKL_IMAP_HOST", "ALLINKL_MAIL_USER", "ALLINKL_MAIL_PASSWORT", "ALLINKL_ABSENDER")
GESENDET_KANDIDATEN = ("Gesendet", "Sent", "INBOX.Gesendet", "INBOX.Sent", "Gesendete Objekte", "Sent Items")


def kundenversand(env: dict) -> str:
    """'allinkl' oder 'gmail' (Standard) -- nur der Schalter zaehlt."""
    return "allinkl" if (env.get("KUNDENVERSAND") or "").strip().lower() == "allinkl" else "gmail"


def versandweg(env: dict, google):
    """Kundenversand nach Schalter: All-Inkl (muss eingerichtet sein -- sonst klarer Fehler statt Rueckfall) oder Gmail."""
    if kundenversand(env) != "allinkl":
        return google
    a = AllInklMail(env)
    if not a.verfuegbar():
        raise ValueError("Kundenversand steht auf All-Inkl, aber das Postfach ist nicht eingerichtet (fehlt in der .env: "
                         + ", ".join(a.fehlend() or ["ALLINKL_ABSENDER"]) + ").")
    return a


def nachricht(an: str, betreff: str, text: str, anhaenge: list | None, absender: str, domain: str,
              kennung: str) -> EmailMessage:
    """Message-ID = <kennung@domain> -- aus der gespeicherten Kennung wieder herleitbar (Antworten, M2)."""
    from ..core.empfaenger import kopf
    to, cc, _bcc, _alle = kopf(an)                              # EMPFAENGER_MEHRERE: BCC steht nie im Kopf
    msg = EmailMessage()
    msg["From"] = absender
    msg["To"] = to
    if cc:
        msg["Cc"] = cc
    msg["Subject"] = betreff
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = f"<{kennung}@{domain or 'localhost'}>"
    from ..core.textbausteine import mail_inhalt
    mail_inhalt(msg, text)                                    # Text + ggf. HTML mit klickbaren Links (Signatur)
    for name, daten, typ in anhaenge or []:
        haupt, _, unter = (typ or "application/octet-stream").partition("/")
        msg.add_attachment(daten, maintype=haupt, subtype=unter or "octet-stream", filename=name)
    return msg


class AllInklMail:
    """Versandweg „All-Inkl“. `smtp_fabrik`/`imap_fabrik` sind fuer Tests austauschbar (kein echter Versand)."""

    kanal = "allinkl"

    def __init__(self, env: dict, *, smtp_fabrik=None, imap_fabrik=None):
        g = lambda k, d="": (env.get(k) or d).strip()
        self.smtp_host, self.smtp_port = g("ALLINKL_SMTP_HOST"), int(g("ALLINKL_SMTP_PORT", "465") or 465)
        self.imap_host, self.imap_port = g("ALLINKL_IMAP_HOST"), int(g("ALLINKL_IMAP_PORT", "993") or 993)
        self.user, self._pw = g("ALLINKL_MAIL_USER"), env.get("ALLINKL_MAIL_PASSWORT") or ""
        self.adresse, self.ordner = g("ALLINKL_ABSENDER"), g("ALLINKL_GESENDET_ORDNER")
        self._smtp = smtp_fabrik or self._smtp_echt
        self._imap = imap_fabrik or (lambda: imaplib.IMAP4_SSL(self.imap_host, self.imap_port,
                                                               ssl_context=ssl.create_default_context(), timeout=30))
        self._roh: dict[str, bytes] = {}

    # -- Zustand --------------------------------------------------------------------------------------------------

    def fehlend(self) -> list[str]:
        werte = {"ALLINKL_SMTP_HOST": self.smtp_host, "ALLINKL_IMAP_HOST": self.imap_host,
                 "ALLINKL_MAIL_USER": self.user, "ALLINKL_MAIL_PASSWORT": self._pw, "ALLINKL_ABSENDER": self.adresse}
        return [k for k in SCHLUESSEL if not werte[k]]

    def verfuegbar(self) -> bool:
        return not self.fehlend() and "@" in self.adresse

    def absender(self, name: str = "") -> str:
        return f"{name} <{self.adresse}>" if name else self.adresse

    # -- Senden ---------------------------------------------------------------------------------------------------

    def _smtp_echt(self):
        ctx = ssl.create_default_context()
        if self.smtp_port == 465:
            return smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, context=ctx, timeout=30)
        s = smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=30)
        s.starttls(context=ctx)
        return s

    def mail_senden(self, an: str, betreff: str, text: str, *, bestaetigt: bool = False,
                    anhaenge: list | None = None, absender_name: str = "") -> dict:
        """Gated wie Gmail: ohne bestaetigt=True nur Vorschau. Rueckgabe: id = Kennung (Message-ID <id@domain>), thread_id leer
        (Antworten erkennt erst M2 per IMAP -- der Gmail-Verlaufs-Poll ueberspringt leere thread_ids)."""
        if not self.verfuegbar():
            return {"ok": False, "hinweis": "All-Inkl-Postfach ist nicht eingerichtet (fehlt in der .env: "
                                            + ", ".join(self.fehlend() or ["ALLINKL_ABSENDER"]) + ")."}
        if not bestaetigt:
            return {"ok": False, "bestaetigung_noetig": True, "vorschau": {"an": an, "betreff": betreff, "text": text},
                    "hinweis": "Senden braucht CEO-Bestaetigung -- erneut mit bestaetigt=true aufrufen."}
        kennung = "luna-" + uuid.uuid4().hex[:24]                  # dateinamen-tauglich (Archiv-.eml)
        from ..core.empfaenger import kopf
        try:
            alle = kopf(an)[3]
        except ValueError as exc:
            return {"ok": False, "hinweis": str(exc)}
        msg = nachricht(an, betreff, text, anhaenge, self.absender(absender_name), self.adresse.partition("@")[2], kennung)
        roh = msg.as_bytes()
        try:
            s = self._smtp()
            try:
                s.login(self.user, self._pw)
                s.send_message(msg, to_addrs=alle)            # An + CC + BCC (BCC nur hier, nie im Kopf)
            finally:
                try:
                    s.quit()
                except Exception:
                    pass
        except smtplib.SMTPAuthenticationError:
            return {"ok": False, "hinweis": "All-Inkl hat die Anmeldung abgelehnt -- Benutzer/Passwort in der .env pruefen."}
        except smtplib.SMTPRecipientsRefused:
            return {"ok": False, "hinweis": "Der Mailserver hat den Empfaenger abgelehnt -- Adresse pruefen."}
        except Exception as exc:                            # ohne Fehlertext (koennte Zugangsdaten enthalten)
            return {"ok": False, "hinweis": f"Senden ueber All-Inkl fehlgeschlagen ({exc.__class__.__name__})."}
        self._roh[kennung] = roh
        ablage = self._gesendet_ablegen(roh)
        return {"ok": True, "gesendet": True, "id": kennung, "message_id": msg["Message-ID"], "thread_id": "", "kanal": self.kanal,
                "absender": self.adresse, "gesendet_ordner": ablage}

    def _gesendet_ablegen(self, roh: bytes) -> str:
        """Kopie in „Gesendet“ (IMAP APPEND, als gelesen). Fehler hier stoppen den Versand nicht -- die Mail ist raus,
        die .eml liegt trotzdem in der Firmenakte; Rueckgabe = Ordnername oder ''."""
        try:
            i = self._imap()
            try:
                i.login(self.user, self._pw)
                ordner = self.ordner or self._sent_ordner(i)
                if not ordner:
                    return ""
                typ, _ = i.append(_imap_name(ordner), r"(\Seen)", imaplib.Time2Internaldate(time.time()), roh)
                return ordner if typ == "OK" else ""
            finally:
                try:
                    i.logout()
                except Exception:
                    pass
        except Exception:
            return ""

    @staticmethod
    def _sent_ordner(i) -> str:
        typ, zeilen = i.list()
        if typ != "OK":
            return ""
        namen = []
        for z in zeilen or []:
            z = z.decode("utf-8", "replace") if isinstance(z, bytes) else str(z)
            m = re.match(r'\((?P<flags>[^)]*)\)\s+(?:"[^"]*"|NIL)\s+(?P<name>.+)$', z)
            if not m:
                continue
            name = m["name"].strip().strip('"')
            if "\\sent" in m["flags"].lower():
                return name
            namen.append(name)
        return next((k for k in GESENDET_KANDIDATEN if k in namen), "")

    def mail_roh(self, kennung: str) -> dict:
        """Die eben gesendete Mail (identische Bytes) zum Archivieren als .eml."""
        roh = self._roh.get(kennung)
        return {"ok": True, "roh": roh} if roh else {"ok": False, "hinweis": "Mail nicht im Zwischenspeicher."}

    def posteingang(self, *, tage: int = 30, max_mails: int = 200) -> list[dict]:
        """MAILVERSAND_ALLINKL M2: Mails im Posteingang der letzten `tage` als Rohdaten -- nur lesen (BODY.PEEK, der
        Gelesen-Status bleibt unveraendert, nichts wird verschoben oder geloescht). Rueckgabe [{uid, roh}]."""
        from datetime import date, timedelta
        if not self.verfuegbar():
            return []
        monate = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        d = date.today() - timedelta(days=tage)
        seit = f"{d.day:02d}-{monate[d.month - 1]}-{d.year}"              # IMAP will englische Monate (unabh. von Locale)
        out = []
        i = self._imap()
        try:
            i.login(self.user, self._pw)
            typ, _ = i.select("INBOX", readonly=True)
            if typ != "OK":
                return []
            typ, daten = i.uid("SEARCH", None, "SINCE", seit)
            uids = (daten[0].split() if typ == "OK" and daten and daten[0] else [])[-max_mails:]
            for uid in uids:
                typ, teile = i.uid("FETCH", uid, "(BODY.PEEK[])")
                roh = next((t[1] for t in teile or [] if isinstance(t, tuple) and len(t) > 1), None) if typ == "OK" else None
                if roh:
                    out.append({"uid": uid.decode() if isinstance(uid, bytes) else str(uid), "roh": roh})
        finally:
            try:
                i.logout()
            except Exception:
                pass
        return out

    def verbindung_pruefen(self) -> dict:
        """Nur Anmeldung an SMTP und IMAP (kein Versand) -- fuer den Einrichtungs-Check."""
        if not self.verfuegbar():
            return {"ok": False, "fehlend": self.fehlend()}
        out = {"ok": True, "smtp": False, "imap": False, "gesendet_ordner": ""}
        try:
            s = self._smtp()
            try:
                s.login(self.user, self._pw)
                out["smtp"] = True
            finally:
                s.quit()
        except Exception as exc:
            out["smtp_fehler"] = exc.__class__.__name__
        try:
            i = self._imap()
            try:
                i.login(self.user, self._pw)
                out["imap"] = True
                out["gesendet_ordner"] = self.ordner or self._sent_ordner(i)
            finally:
                i.logout()
        except Exception as exc:
            out["imap_fehler"] = exc.__class__.__name__
        out["ok"] = out["smtp"] and out["imap"] and bool(out["gesendet_ordner"])
        return out


def _imap_name(ordner: str) -> str:
    return f'"{ordner}"' if " " in ordner and not ordner.startswith('"') else ordner


# -- KONTAKTE K5: Absender nils@hanserautisch.de (zweiter Zugang, CISO-geprueft) -------------------------------------
NILS_SCHLUESSEL = ("ALLINKL_SMTP_HOST", "ALLINKL_IMAP_HOST", "NILS_MAIL_USER", "NILS_MAIL_PASSWORT")
_LUNA_KENNUNG = re.compile(rb"<luna-[0-9a-f]{24}@", re.I)


class NilsMail(AllInklMail):
    """Postfach des CEO (nils@) -- gleicher All-Inkl-Server, eigener Zugang aus `NILS_MAIL_USER`/`NILS_MAIL_PASSWORT`.

    Auflagen des CISO (K5): Senden nur nach CEO-Klick (wie luna@), Kopie in „Gesendet“ von nils@; der Posteingang wird
    **nur** nach Antworten auf von LUNA gesendete Mails durchsucht -- der Server filtert per IMAP-SEARCH auf eine
    LUNA-Kennung in `In-Reply-To`/`References`, LUNA prueft die Kopfzeilen nach und laedt erst dann den Inhalt
    (BODY.PEEK, Gelesen-Status bleibt). Alle anderen Mails werden nie heruntergeladen. Nichts wird verschoben/geloescht."""

    kanal = "allinkl-nils"

    def __init__(self, env: dict, *, smtp_fabrik=None, imap_fabrik=None):
        super().__init__(env, smtp_fabrik=smtp_fabrik, imap_fabrik=imap_fabrik)
        g = lambda k, d="": (env.get(k) or d).strip()
        self.user, self._pw = g("NILS_MAIL_USER"), env.get("NILS_MAIL_PASSWORT") or ""
        self.adresse, self.ordner = g("NILS_MAIL_ABSENDER") or self.user, g("NILS_GESENDET_ORDNER")

    def fehlend(self) -> list[str]:
        werte = {"ALLINKL_SMTP_HOST": self.smtp_host, "ALLINKL_IMAP_HOST": self.imap_host,
                 "NILS_MAIL_USER": self.user, "NILS_MAIL_PASSWORT": self._pw}
        return [k for k in NILS_SCHLUESSEL if not werte[k]]

    def posteingang(self, *, tage: int = 30, max_mails: int = 200) -> list[dict]:
        from datetime import date, timedelta
        if not self.verfuegbar():
            return []
        monate = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        d = date.today() - timedelta(days=tage)
        seit = f"{d.day:02d}-{monate[d.month - 1]}-{d.year}"
        out = []
        i = self._imap()
        try:
            i.login(self.user, self._pw)
            typ, _ = i.select("INBOX", readonly=True)
            if typ != "OK":
                return []
            typ, daten = i.uid("SEARCH", None, "SINCE", seit, "OR", "HEADER", "In-Reply-To", "<luna-",
                               "HEADER", "References", "<luna-")
            uids = (daten[0].split() if typ == "OK" and daten and daten[0] else [])[-max_mails:]
            for uid in uids:
                typ, teile = i.uid("FETCH", uid, "(BODY.PEEK[HEADER.FIELDS (IN-REPLY-TO REFERENCES)])")
                kopf = next((t[1] for t in teile or [] if isinstance(t, tuple) and len(t) > 1), b"") if typ == "OK" else b""
                if not _LUNA_KENNUNG.search(kopf or b""):
                    continue                                 # Server-Treffer ohne echte Kennung -> Inhalt nie laden
                typ, teile = i.uid("FETCH", uid, "(BODY.PEEK[])")
                roh = next((t[1] for t in teile or [] if isinstance(t, tuple) and len(t) > 1), None) if typ == "OK" else None
                if roh:
                    out.append({"uid": uid.decode() if isinstance(uid, bytes) else str(uid), "roh": roh})
        finally:
            try:
                i.logout()
            except Exception:
                pass
        return out

    def geschaeftsmails(self, *, tage: int = 14, ist_partner, max_mails: int = 400) -> list[dict]:
        """NILS_MAIL_ABGLEICH (CEO-Go 2026-12-02, Weg A): Posteingang UND Gesendet von nils@ -- es werden zuerst NUR die
        Kopfzeilen From/To/Cc gelesen; den Inhalt laedt LUNA nur, wenn `ist_partner(adresse)` fuer einen Absender
        (Posteingang) bzw. einen Empfaenger (Gesendet) zutrifft (bekannte Firma/Ansprechpartner). Private Mails werden
        nie heruntergeladen. Nur lesend (BODY.PEEK), nichts verschoben/geloescht. -> [{uid, ordner, richtung, roh}]"""
        from datetime import date, timedelta
        from email.utils import getaddresses
        if not self.verfuegbar():
            return []
        monate = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        d = date.today() - timedelta(days=tage)
        seit = f"{d.day:02d}-{monate[d.month - 1]}-{d.year}"
        out = []
        i = self._imap()
        try:
            i.login(self.user, self._pw)
            gesendet = self.ordner or self._sent_ordner(i)
            for ordner, richtung, kopf_felder in (("INBOX", "ein", ("From",)), (gesendet, "aus", ("To", "Cc"))):
                if not ordner:
                    continue
                typ, _ = i.select(ordner if ordner == "INBOX" else _imap_name(ordner), readonly=True)
                if typ != "OK":
                    continue
                typ, daten = i.uid("SEARCH", None, "SINCE", seit)
                for uid in (daten[0].split() if typ == "OK" and daten and daten[0] else [])[-max_mails:]:
                    typ, teile = i.uid("FETCH", uid, "(BODY.PEEK[HEADER.FIELDS (FROM TO CC)])")
                    kopf = next((t[1] for t in teile or [] if isinstance(t, tuple) and len(t) > 1), b"") if typ == "OK" else b""
                    k = email.message_from_bytes(kopf or b"")
                    adressen = [a.lower() for _, a in getaddresses([str(k.get(h)) for h in kopf_felder if k.get(h)]) if a]
                    if not any(ist_partner(a) for a in adressen):
                        continue                                   # privat/unbekannt -> Inhalt nie laden
                    typ, teile = i.uid("FETCH", uid, "(BODY.PEEK[])")
                    roh = next((t[1] for t in teile or [] if isinstance(t, tuple) and len(t) > 1), None) if typ == "OK" else None
                    if roh:
                        out.append({"uid": uid.decode() if isinstance(uid, bytes) else str(uid), "ordner": ordner,
                                    "richtung": richtung, "roh": roh})
        finally:
            try:
                i.logout()
            except Exception:
                pass
        return out


# -- OFC_ROADMAP O0: Postfach moin@hsvinside.de (Fanclub), nur lesend, nur PayPal/Eventim/HSV ------------------------
HSVINSIDE_SCHLUESSEL = ("HSVINSIDE_IMAP_HOST", "HSVINSIDE_MAIL_USER", "HSVINSIDE_MAIL_PASSWORT")
HSVINSIDE_ABSENDER_STANDARD = ("paypal.de", "paypal.com", "eventim.de", "eventim.com", "hsv.de")
# DMARC-Sammelberichte (CEO 2026-12-09: „wegsortieren“): DNS `_dmarc.hsvinside.de` rua=mailto:moin@hsvinside.de. Erkannt NUR am
# Betreff (Standard „Report Domain: hsvinside.de Submitter: … Report-ID: …“); Inhalt und Anhang werden nie geladen.
DMARC_BETREFF = re.compile(r"report\s+domain:\s*hsvinside\.de\b|dmarc[^\n]{0,60}hsvinside\.de|hsvinside\.de[^\n]{0,60}dmarc", re.I)


_ORDNER_AUS_OHNE_GESENDET = re.compile(r"(?i)(papierkorb|trash|gel[oö]scht|deleted|spam|junk|entw[uü]rf|draft|archiv-spam)")
_ORDNER_AUS = re.compile(r"(?i)(papierkorb|trash|gel[oö]scht|deleted|spam|junk|gesendet|sent|entw[uü]rf|draft|archiv-spam)")


def _domain_erlaubt(von: str, domains) -> bool:
    from email.utils import parseaddr
    d = parseaddr(von or "")[1].rpartition("@")[2].lower().strip()
    return bool(d) and any(d == x or d.endswith("." + x) for x in domains)


class HsvInsideMail(AllInklMail):
    """Fanclub-Postfach (OFC). Auflagen CISO (E1, 2026-11-24): **nur lesen** (`select readonly`, `BODY.PEEK`), Server-Suche
    nur nach Absendern der erlaubten Domains (PayPal, Eventim, HSV; erweiterbar per `HSVINSIDE_ABSENDER`), Absender-Kopf
    wird nachgeprueft, erst dann der Inhalt geladen -- alle anderen Mails werden nie heruntergeladen; nichts loeschen.
    Senden nur nach TV3-Auflagen. Ablage (CEO 2026-11-30, revidiert E1 teilweise): nur `ablegen()` aus `core/ofc_ablage.py`
    darf vollstaendig verarbeitete Mails im Posteingang als gelesen markieren und in `LUNA/...` verschieben -- nie loeschen,
    nie EXPUNGE, abschaltbar (`OFC_MAIL_ABLAGE`). Host darf ein anderer All-Inkl-Server sein (`HSVINSIDE_IMAP_HOST`)."""

    kanal = "hsvinside"

    def __init__(self, env: dict, *, imap_fabrik=None):
        super().__init__(env, imap_fabrik=imap_fabrik)
        g = lambda k, d="": (env.get(k) or d).strip()
        self.imap_host = g("HSVINSIDE_IMAP_HOST") or g("ALLINKL_IMAP_HOST")
        self.imap_port = int(g("HSVINSIDE_IMAP_PORT", "993") or 993)
        self.user, self._pw = g("HSVINSIDE_MAIL_USER"), env.get("HSVINSIDE_MAIL_PASSWORT") or ""
        self.adresse = self.user
        # OFC_TICKETVERSAND TV3 (CEO-Go 2026-11-26): Senden ueber denselben All-Inkl-Server, Kopie in „Gesendet“ von moin@
        self.smtp_host = g("HSVINSIDE_SMTP_HOST") or self.imap_host
        self.smtp_port = int(g("HSVINSIDE_SMTP_PORT", "465") or 465)
        self.ordner = g("HSVINSIDE_GESENDET_ORDNER")
        self._mailversand_an = g("OFC_MAILVERSAND", "1").lower() not in ("0", "false", "aus", "off", "no")
        extra = [x.strip().lower().lstrip("@") for x in g("HSVINSIDE_ABSENDER").split(",") if x.strip()]
        self.domains = tuple(dict.fromkeys(list(HSVINSIDE_ABSENDER_STANDARD) + extra))
        if imap_fabrik is None:
            self._imap = lambda: imaplib.IMAP4_SSL(self.imap_host, self.imap_port, ssl_context=ssl.create_default_context(),
                                                   timeout=30)

    def fehlend(self) -> list[str]:
        werte = {"HSVINSIDE_IMAP_HOST": self.imap_host, "HSVINSIDE_MAIL_USER": self.user, "HSVINSIDE_MAIL_PASSWORT": self._pw}
        return [k for k in HSVINSIDE_SCHLUESSEL if not werte[k]]

    def mail_senden(self, an: str, betreff: str, text: str, *, bestaetigt: bool = False, anhaenge: list | None = None,
                    absender_name: str = "", ofc_freigabe: bool = False) -> dict:
        """TV3-Auflagen (CISO 2026-11-26): Senden NUR aus dem OFC-Versand (`ofc_freigabe=True`, gesetzt allein von
        `core/ofc_versand.py` nach CEO-Klick), nur mit Bestaetigung, genau EIN Empfaenger (kein CC/BCC), abschaltbar
        mit `OFC_MAILVERSAND=0`. Lesen bleibt unveraendert nur lesend."""
        if not ofc_freigabe:
            return {"ok": False, "hinweis": "Aus dem Fanclub-Postfach sendet LUNA nur Zahlungsbitten und Tickets aus der OFC-Ansicht."}
        if not self._mailversand_an:
            return {"ok": False, "hinweis": "Mailversand aus dem Fanclub-Postfach ist abgeschaltet (OFC_MAILVERSAND=0)."}
        an = (an or "").strip()
        if not re.fullmatch(r"[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+", an):
            return {"ok": False, "hinweis": "Genau eine gültige E-Mail-Adresse nötig."}
        return AllInklMail.mail_senden(self, an, betreff, text, bestaetigt=bestaetigt, anhaenge=anhaenge,
                                       absender_name=absender_name or "HSVInside")

    def verbindung_pruefen(self) -> dict:
        """Nur IMAP-Anmeldung + Ordner INBOX nur lesend oeffnen -- keine Mail wird gelesen."""
        if not self.verfuegbar():
            return {"ok": False, "fehlend": self.fehlend()}
        try:
            i = self._imap()
            try:
                i.login(self.user, self._pw)
                typ, _ = i.select("INBOX", readonly=True)
                return {"ok": typ == "OK", "imap": True}
            finally:
                try:
                    i.logout()
                except Exception:
                    pass
        except Exception as exc:
            return {"ok": False, "imap": False, "imap_fehler": exc.__class__.__name__}

    def _ordner(self, i, *, mit_gesendet: bool = False) -> list[str]:
        """Alle waehlbaren Ordner (IMAP LIST) ohne Papierkorb, Spam, Gesendet und Entwuerfe; INBOX zuerst. Ohne LIST nur INBOX.
        `mit_gesendet` (OFC_NACHRICHTEN, E-N3): „Gesendet“ zusaetzlich."""
        try:
            typ, zeilen = i.list()
        except Exception:
            return ["INBOX"]
        if typ != "OK" or not zeilen:
            return ["INBOX"]
        out = []
        for z in zeilen:
            if not isinstance(z, bytes):
                continue
            m = re.match(rb'^\(([^)]*)\)\s+(?:"[^"]*"|NIL)\s+(.+)$', z.strip())
            if not m:
                continue
            flags = m.group(1).decode("ascii", "replace").lower()
            name = m.group(2).decode("utf-8", "replace").strip()
            if name.startswith('"') and name.endswith('"'):
                name = name[1:-1].replace('\\"', '"')
            ohne = ("\\trash", "\\junk", "\\drafts") + (() if mit_gesendet else ("\\sent",))
            if "\\noselect" in flags or any(f in flags for f in ohne):
                continue
            if (_ORDNER_AUS_OHNE_GESENDET if mit_gesendet else _ORDNER_AUS).search(name):
                continue
            out.append(name)
        out = sorted(set(out), key=lambda n: (n.upper() != "INBOX", n.lower()))
        return out or ["INBOX"]

    def _suche(self, domains: tuple | None = None) -> list:
        """IMAP-SEARCH: (FROM d1) ODER (FROM d2) ... -- verschachteltes OR, wie IMAP es verlangt."""
        domains = domains or self.domains
        teile: list = ["FROM", domains[-1]]
        for d in reversed(domains[:-1]):
            teile = ["OR", "FROM", d] + teile
        return teile

    def posteingang(self, *, tage: int = 90, max_mails: int = 500, nur: tuple | None = None,
                    nur_ordner: tuple | None = None) -> list[dict]:
        """`nur`: Teilmenge der erlaubten Domains (z. B. nur `hsv.de` fuer O3) -- nie mehr als erlaubt.
        `nur_ordner`: nur diese Ordner lesen (Ablage: nur INBOX)."""
        from datetime import date, timedelta
        if not self.verfuegbar():
            return []
        domains = tuple(d for d in (nur or self.domains) if d in self.domains)
        if not domains:
            return []
        monate = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        d = date.today() - timedelta(days=tage)
        seit = f"{d.day:02d}-{monate[d.month - 1]}-{d.year}"
        out, gesehen = [], set()
        i = self._imap()
        try:
            i.login(self.user, self._pw)
            for ordner in self._ordner(i):              # CEO 2026-11-26: alle Ordner (ohne Papierkorb/Spam/Gesendet/Entwuerfe)
                if nur_ordner and ordner not in nur_ordner:
                    continue
                typ, _ = i.select(ordner if ordner == "INBOX" else _imap_name(ordner), readonly=True)
                if typ != "OK":
                    continue
                typ, daten = i.uid("SEARCH", None, "SINCE", seit, *self._suche(domains))
                uids = (daten[0].split() if typ == "OK" and daten and daten[0] else [])[-max_mails:]
                for uid in uids:
                    if len(out) >= max_mails:
                        break
                    typ, teile = i.uid("FETCH", uid, "(BODY.PEEK[HEADER.FIELDS (FROM MESSAGE-ID)])")
                    kopf = next((t[1] for t in teile or [] if isinstance(t, tuple) and len(t) > 1), b"") if typ == "OK" else b""
                    k = email.message_from_bytes(kopf or b"")
                    von = str(k.get("From") or "").strip() or (kopf or b"").decode("utf-8", "replace").partition(":")[2].strip()
                    if not _domain_erlaubt(von, domains):
                        continue                             # Server-Treffer, aber Absender nicht erlaubt -> nie laden
                    mid = str(k.get("Message-ID") or "").strip()
                    if mid and mid in gesehen:
                        continue                             # dieselbe Mail in zwei Ordnern nur einmal
                    typ, teile = i.uid("FETCH", uid, "(BODY.PEEK[])")
                    roh = next((t[1] for t in teile or [] if isinstance(t, tuple) and len(t) > 1), None) if typ == "OK" else None
                    if roh:
                        gesehen.add(mid)
                        u = uid.decode() if isinstance(uid, bytes) else str(uid)
                        out.append({"uid": u if ordner == "INBOX" else f"{ordner}:{u}", "roh": roh, "ordner": ordner})
        finally:
            try:
                i.logout()
            except Exception:
                pass
        return out

    def kopf_zaehlung(self, adressen: set, *, tage: int = 3650, eigene: tuple = ("hsvinside.de",)) -> dict:
        """OFC_NACHRICHTEN N0 (CEO-Go 2026-12-09): nur zaehlen, wie viele Mails in allen Ordnern (mit „Gesendet“, ohne
        Papierkorb/Spam/Entwuerfe) von oder an `adressen` gingen. Laedt **nur** Kopfzeilen From/To/Cc/Date (`BODY.PEEK[
        HEADER.FIELDS]`), nur lesend; Rueckgabe nur Zahlen -- keine Adresse, kein Name, kein Betreff."""
        from datetime import date, timedelta
        from email.utils import getaddresses, parsedate_to_datetime
        if not self.verfuegbar():
            return {"ok": False, "hinweis": "Postfach nicht eingerichtet."}
        adressen = {a.strip().lower() for a in adressen if a and "@" in a}
        monate = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        d = date.today() - timedelta(days=tage)
        seit = f"{d.day:02d}-{monate[d.month - 1]}-{d.year}"
        z = {"ordner": 0, "mails_gesamt": 0, "rein": 0, "raus": 0, "personen_rein": 0, "personen_raus": 0, "jahre": {}}
        pers_rein, pers_raus, gesehen = set(), set(), set()
        i = self._imap()
        try:
            i.login(self.user, self._pw)
            for ordner in self._ordner(i, mit_gesendet=True):
                typ, _ = i.select(ordner if ordner == "INBOX" else _imap_name(ordner), readonly=True)
                if typ != "OK":
                    continue
                z["ordner"] += 1
                typ, daten = i.uid("SEARCH", None, "SINCE", seit)
                uids = daten[0].split() if typ == "OK" and daten and daten[0] else []
                for k in range(0, len(uids), 200):
                    menge = b",".join(uids[k:k + 200])
                    typ, teile = i.uid("FETCH", menge, "(BODY.PEEK[HEADER.FIELDS (FROM TO CC DATE MESSAGE-ID)])")
                    for t in teile or []:
                        if not (isinstance(t, tuple) and len(t) > 1):
                            continue
                        m = email.message_from_bytes(t[1] or b"")
                        mid = str(m.get("Message-ID") or "").strip()
                        if mid and mid in gesehen:
                            continue
                        gesehen.add(mid)
                        z["mails_gesamt"] += 1
                        von = {a.lower() for _, a in getaddresses([str(m.get("From") or "")]) if a}
                        an = {a.lower() for _, a in getaddresses([str(m.get("To") or ""), str(m.get("Cc") or "")]) if a}
                        r_von, r_an = von & adressen, an & adressen
                        eigen = any(a.endswith("@" + e) for a in von for e in eigene)
                        if not (r_von or (eigen and r_an)):
                            continue
                        if r_von:
                            z["rein"] += 1
                            pers_rein |= r_von
                        else:
                            z["raus"] += 1
                            pers_raus |= r_an
                        try:
                            j = str(parsedate_to_datetime(str(m.get("Date") or "")).year)
                        except Exception:
                            j = "?"
                        z["jahre"][j] = z["jahre"].get(j, 0) + 1
        finally:
            try:
                i.logout()
            except Exception:
                pass
        z.update(personen_rein=len(pers_rein), personen_raus=len(pers_raus), personen=len(pers_rein | pers_raus), ok=True)
        return z

    def mails_von(self, adressen: set, *, tage: int = 3650, max_neu: int = 100, bekannt: set | frozenset = frozenset()) -> list[dict]:
        """OFC_NACHRICHTEN N1 (CEO-Go 2026-12-09, E-N1): Mails **von** Adressen aus dem Verzeichnis -- alle Ordner ohne
        Gesendet/Papierkorb/Spam/Entwuerfe, nur lesend. Zuerst nur From/Message-ID (`BODY.PEEK[HEADER.FIELDS]`); den Inhalt
        (`BODY.PEEK[]`) nur, wenn der Absender in `adressen` steht und die Message-ID noch nicht `bekannt` ist; alle anderen
        Mails werden nie heruntergeladen. Hoechstens `max_neu` je Aufruf. -> [{roh, ordner, message_id}]"""
        from datetime import date, timedelta
        from email.utils import getaddresses
        if not self.verfuegbar():
            return []
        adressen = {a.strip().lower() for a in adressen if a and "@" in a}
        monate = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        d = date.today() - timedelta(days=tage)
        seit = f"{d.day:02d}-{monate[d.month - 1]}-{d.year}"
        out, gesehen = [], set(bekannt)
        i = self._imap()
        try:
            i.login(self.user, self._pw)
            for ordner in self._ordner(i):
                if len(out) >= max_neu:
                    break
                typ, _ = i.select(ordner if ordner == "INBOX" else _imap_name(ordner), readonly=True)
                if typ != "OK":
                    continue
                typ, daten = i.uid("SEARCH", None, "SINCE", seit)
                uids = daten[0].split() if typ == "OK" and daten and daten[0] else []
                for k in range(0, len(uids), 200):
                    if len(out) >= max_neu:
                        break
                    typ, teile = i.uid("FETCH", b",".join(uids[k:k + 200]), "(UID BODY.PEEK[HEADER.FIELDS (FROM MESSAGE-ID)])")
                    for t in teile or []:
                        if len(out) >= max_neu:
                            break
                        if not (isinstance(t, tuple) and len(t) > 1):
                            continue
                        m_uid = re.search(rb"UID (\d+)", t[0] or b"")
                        k_ = email.message_from_bytes(t[1] or b"")
                        mid = str(k_.get("Message-ID") or "").strip()
                        von = {a.lower() for _, a in getaddresses([str(k_.get("From") or "")]) if a}
                        if not m_uid or not mid or mid in gesehen or not (von & adressen):
                            continue                         # fremd oder schon gespeichert -> Inhalt nie laden
                        typ, voll = i.uid("FETCH", m_uid.group(1), "(BODY.PEEK[])")
                        roh = next((x[1] for x in voll or [] if isinstance(x, tuple) and len(x) > 1), None) if typ == "OK" else None
                        if roh:
                            gesehen.add(mid)
                            out.append({"roh": roh, "ordner": ordner, "message_id": mid})
        finally:
            try:
                i.logout()
            except Exception:
                pass
        return out

    def _gesendet_ordner(self, i) -> list[str]:
        """Nur die Ordner fuer gesendete Mails (Merkmal \\Sent oder Name „Gesendet“/„Sent“), ohne Papierkorb/Spam/Entwuerfe."""
        try:
            typ, zeilen = i.list()
        except Exception:
            return []
        out = []
        for z in zeilen or []:
            if not isinstance(z, bytes):
                continue
            m = re.match(rb'^\(([^)]*)\)\s+(?:"[^"]*"|NIL)\s+(.+)$', z.strip())
            if not m:
                continue
            flags = m.group(1).decode("ascii", "replace").lower()
            name = m.group(2).decode("utf-8", "replace").strip()
            if name.startswith('"') and name.endswith('"'):
                name = name[1:-1].replace('\\"', '"')
            if "\\noselect" in flags or _ORDNER_AUS_OHNE_GESENDET.search(name):
                continue
            if "\\sent" in flags or re.search(r"(?i)(^|[/.])(gesendet|gesendete[^/.]*|sent[^/.]*)$", name):
                out.append(name)
        return sorted(set(out))

    def mails_an(self, adressen: set, *, tage: int = 3650, max_neu: int = 100, bekannt: set | frozenset = frozenset(),
                 eigene: tuple = ("hsvinside.de",)) -> list[dict]:
        """OFC_NACHRICHTEN N2 (E-N3): gesendete Mails **an** Adressen aus dem Verzeichnis -- nur Ordner „Gesendet“, nur lesend.
        Zuerst nur From/To/Cc/Message-ID; Inhalt nur, wenn der Absender eine eigene Adresse ist, ein Empfaenger (To/Cc) in
        `adressen` steht und die Message-ID noch nicht `bekannt` ist. Hoechstens `max_neu` je Aufruf."""
        from datetime import date, timedelta
        from email.utils import getaddresses
        if not self.verfuegbar():
            return []
        adressen = {a.strip().lower() for a in adressen if a and "@" in a}
        monate = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        d = date.today() - timedelta(days=tage)
        seit = f"{d.day:02d}-{monate[d.month - 1]}-{d.year}"
        out, gesehen = [], set(bekannt)
        i = self._imap()
        try:
            i.login(self.user, self._pw)
            for ordner in self._gesendet_ordner(i):
                if len(out) >= max_neu:
                    break
                typ, _ = i.select(_imap_name(ordner), readonly=True)
                if typ != "OK":
                    continue
                typ, daten = i.uid("SEARCH", None, "SINCE", seit)
                uids = daten[0].split() if typ == "OK" and daten and daten[0] else []
                for k in range(0, len(uids), 200):
                    if len(out) >= max_neu:
                        break
                    typ, teile = i.uid("FETCH", b",".join(uids[k:k + 200]), "(UID BODY.PEEK[HEADER.FIELDS (FROM TO CC MESSAGE-ID)])")
                    for t in teile or []:
                        if len(out) >= max_neu:
                            break
                        if not (isinstance(t, tuple) and len(t) > 1):
                            continue
                        m_uid = re.search(rb"UID (\d+)", t[0] or b"")
                        k_ = email.message_from_bytes(t[1] or b"")
                        mid = str(k_.get("Message-ID") or "").strip()
                        von = {a.lower() for _, a in getaddresses([str(k_.get("From") or "")]) if a}
                        an = {a.lower() for _, a in getaddresses([str(k_.get("To") or ""), str(k_.get("Cc") or "")]) if a}
                        eigen = any(a.endswith("@" + e) for a in von for e in eigene)
                        if not m_uid or not mid or mid in gesehen or not eigen or not (an & adressen):
                            continue                         # nicht von uns, an niemanden aus dem Verzeichnis oder schon da
                        typ, voll = i.uid("FETCH", m_uid.group(1), "(BODY.PEEK[])")
                        roh = next((x[1] for x in voll or [] if isinstance(x, tuple) and len(x) > 1), None) if typ == "OK" else None
                        if roh:
                            gesehen.add(mid)
                            out.append({"roh": roh, "ordner": ordner, "message_id": mid})
        finally:
            try:
                i.logout()
            except Exception:
                pass
        return out

    def dmarc_berichte(self, *, tage: int = 400, max_mails: int = 1000) -> list[dict]:
        """DMARC-Sammelberichte im **Posteingang** (CEO 2026-12-09) -- Server-Suche nach `hsvinside.de` im Betreff, dann nur die
        Kopfzeilen Subject/Message-ID/Date laden (`BODY.PEEK[HEADER.FIELDS]`) und den Betreff gegen `DMARC_BETREFF` pruefen.
        Inhalt/Anhang werden nie geladen; nur lesend. -> [{message_id, jahr}] fuer die Ablage (`core/ofc_ablage.py`)."""
        from datetime import date, timedelta
        from email import policy
        from email.utils import parsedate_to_datetime
        if not self.verfuegbar():
            return []
        monate = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        d = date.today() - timedelta(days=tage)
        seit = f"{d.day:02d}-{monate[d.month - 1]}-{d.year}"
        out = []
        i = self._imap()
        try:
            i.login(self.user, self._pw)
            typ, _ = i.select("INBOX", readonly=True)
            if typ != "OK":
                return []
            typ, daten = i.uid("SEARCH", None, "SINCE", seit, "SUBJECT", "hsvinside.de")
            for uid in (daten[0].split() if typ == "OK" and daten and daten[0] else [])[-max_mails:]:
                typ, teile = i.uid("FETCH", uid, "(BODY.PEEK[HEADER.FIELDS (SUBJECT MESSAGE-ID DATE)])")
                kopf = next((t[1] for t in teile or [] if isinstance(t, tuple) and len(t) > 1), b"") if typ == "OK" else b""
                k = email.message_from_bytes(kopf or b"", policy=policy.default)
                if not DMARC_BETREFF.search(str(k.get("Subject") or "")):
                    continue
                mid = str(k.get("Message-ID") or "").strip()
                try:
                    jahr = str(parsedate_to_datetime(str(k.get("Date") or "")).year)
                except Exception:
                    jahr = str(date.today().year)
                if mid:
                    out.append({"message_id": mid, "jahr": jahr})
        finally:
            try:
                i.logout()
            except Exception:
                pass
        return out

    def rueckmeldungen(self, *, tage: int = 60, max_mails: int = 300) -> list[dict]:
        """Zustellfehler (CEO 2026-12-02): NUR Fehlermeldungen des Mailservers (Absender MAILER-DAEMON bzw. postmaster) aus
        dem Posteingang -- nur lesend (BODY.PEEK). Die Auswertung (`core/ofc_zustellung.py`) uebernimmt nur Adresse und
        Fehlercode, keinen Mailtext."""
        from datetime import date, timedelta
        from email.utils import parseaddr
        if not self.verfuegbar():
            return []
        monate = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        d = date.today() - timedelta(days=tage)
        seit = f"{d.day:02d}-{monate[d.month - 1]}-{d.year}"
        out = []
        i = self._imap()
        try:
            i.login(self.user, self._pw)
            typ, _ = i.select("INBOX", readonly=True)
            if typ != "OK":
                return []
            typ, daten = i.uid("SEARCH", None, "SINCE", seit, "OR", "FROM", "mailer-daemon", "FROM", "postmaster")
            for uid in (daten[0].split() if typ == "OK" and daten and daten[0] else [])[-max_mails:]:
                typ, teile = i.uid("FETCH", uid, "(BODY.PEEK[HEADER.FIELDS (FROM)])")
                kopf = next((t[1] for t in teile or [] if isinstance(t, tuple) and len(t) > 1), b"") if typ == "OK" else b""
                von = parseaddr(email.message_from_bytes(kopf or b"").get("From") or "")[1].lower()
                if von.partition("@")[0] not in ("mailer-daemon", "postmaster"):
                    continue                                  # Server-Treffer, aber kein Mailserver-Absender -> nie laden
                typ, teile = i.uid("FETCH", uid, "(BODY.PEEK[])")
                roh = next((t[1] for t in teile or [] if isinstance(t, tuple) and len(t) > 1), None) if typ == "OK" else None
                if roh:
                    out.append({"uid": uid.decode() if isinstance(uid, bytes) else str(uid), "roh": roh})
        finally:
            try:
                i.logout()
            except Exception:
                pass
        return out

    def ablegen(self, eintraege: list[dict], *, ofc_freigabe: bool = False) -> dict:
        """Ablage (CEO 2026-11-30): je {message_id, ziel: [Teile]} die Mail im **Posteingang** per Message-ID suchen, als
        gelesen markieren (`\\Seen`) und per `UID MOVE` in den Zielordner verschieben (wird bei Bedarf angelegt).
        Nie loeschen, nie EXPUNGE; ohne MOVE-Faehigkeit des Servers nur als gelesen markieren. Nur aus `core/ofc_ablage.py`
        (`ofc_freigabe=True`). -> {ok, abgelegt: [{message_id, ordner, verschoben}], fehler}"""
        if not ofc_freigabe:
            return {"ok": False, "hinweis": "Ablegen nur aus der OFC-Ablage."}
        if not self.verfuegbar() or not eintraege:
            return {"ok": True, "abgelegt": [], "fehler": 0}
        out, fehler = [], 0
        i = self._imap()
        try:
            i.login(self.user, self._pw)
            trenner = "/"
            try:
                typ, zeilen = i.list()
                for z in zeilen or []:
                    m = re.match(rb'^\([^)]*\)\s+"([^"]+)"', z.strip()) if isinstance(z, bytes) else None
                    if m:
                        trenner = m.group(1).decode("ascii", "replace") or "/"
                        break
            except Exception:
                pass
            faehig = ""
            try:                                                 # nach dem Login neu fragen: vorher nennt der Server MOVE oft nicht
                typ, dat = i.capability()
                if typ == "OK" and dat and dat[0]:
                    faehig = (dat[0].decode("ascii", "replace") if isinstance(dat[0], bytes) else str(dat[0])).upper()
            except Exception:
                pass
            if not faehig:
                try:
                    faehig = " ".join(str(c) for c in (i.capabilities or ())).upper()
                except Exception:
                    faehig = ""
            move = "MOVE" in faehig.split()
            typ, _ = i.select("INBOX")                          # schreibend: nur fuer Flag + MOVE
            if typ != "OK":
                return {"ok": False, "hinweis": "Posteingang nicht erreichbar.", "abgelegt": [], "fehler": len(eintraege)}
            angelegt: set = set()
            for e in eintraege:
                mid = str(e.get("message_id") or "").strip()
                teile = [re.sub(r"[^A-Za-z0-9 _-]", "", str(x)).strip() for x in e.get("ziel") or []]
                if not mid or not teile or not all(teile) or not re.fullmatch(r"<[^<>\s\"]+>", mid):
                    fehler += 1
                    continue
                ordner = trenner.join(teile)
                try:
                    typ, daten = i.uid("SEARCH", None, "HEADER", "Message-ID", f'"{mid}"')
                    uids = daten[0].split() if typ == "OK" and daten and daten[0] else []
                    if not uids:
                        continue                                 # nicht (mehr) im Posteingang -> nichts zu tun
                    verschoben = False
                    for uid in uids:
                        i.uid("STORE", uid, "+FLAGS", "(\\Seen)")
                    if move:
                        if ordner not in angelegt:
                            for k in range(1, len(teile) + 1):  # Zwischenordner anlegen (existiert er schon: egal)
                                try:
                                    i.create(_imap_name(trenner.join(teile[:k])))
                                except Exception:
                                    pass
                            angelegt.add(ordner)
                        ok = all(i.uid("MOVE", uid, _imap_name(ordner))[0] == "OK" for uid in uids)
                        verschoben = ok
                        if not ok:
                            fehler += 1
                    out.append({"message_id": mid, "ordner": ordner if verschoben else "", "verschoben": verschoben})
                except Exception:
                    fehler += 1
        finally:
            try:
                i.logout()
            except Exception:
                pass
        return {"ok": True, "abgelegt": out, "fehler": fehler, "move": move}


HSVINSIDE_NILS_SCHLUESSEL = ("HSVINSIDE_IMAP_HOST", "HSVINSIDE_NILS_MAIL_USER", "HSVINSIDE_NILS_MAIL_PASSWORT")


class HsvInsideNilsMail(HsvInsideMail):
    """OFC_NACHRICHTEN N0b (CEO 2026-12-09, E-N8): zweites Fanclub-Postfach nils@hsvinside.de (eigenes Postfach, gleicher
    All-Inkl-Server). Auflagen wie moin@, aber enger: **nur** Verbindungspruefung und Kopf-Zaehlung (`kopf_zaehlung`, spaeter
    N1/N2: Kopf zuerst, Inhalt nur bei Adresse aus dem Verzeichnis). **Nie senden, nie verschieben/markieren**, keine PayPal-/
    HSV-Auswertung. Zugang `HSVINSIDE_NILS_MAIL_USER`/`HSVINSIDE_NILS_MAIL_PASSWORT` nur in der NAS-`.env` (CEO traegt ein);
    abschaltbar mit `OFC_NACHRICHTEN_NILS=0`."""

    kanal = "hsvinside_nils"

    def __init__(self, env: dict, *, imap_fabrik=None):
        super().__init__(env, imap_fabrik=imap_fabrik)
        g = lambda k, d="": (env.get(k) or d).strip()
        self.user, self._pw = g("HSVINSIDE_NILS_MAIL_USER"), env.get("HSVINSIDE_NILS_MAIL_PASSWORT") or ""
        self.adresse = self.user
        self._an = g("OFC_NACHRICHTEN_NILS", "1").lower() not in ("0", "false", "aus", "off", "no")
        self._mailversand_an = False

    def fehlend(self) -> list[str]:
        werte = {"HSVINSIDE_IMAP_HOST": self.imap_host, "HSVINSIDE_NILS_MAIL_USER": self.user, "HSVINSIDE_NILS_MAIL_PASSWORT": self._pw}
        return [k for k in HSVINSIDE_NILS_SCHLUESSEL if not werte[k]]

    def verfuegbar(self) -> bool:
        return self._an and super().verfuegbar()

    def mail_senden(self, *a, **k) -> dict:
        return {"ok": False, "hinweis": "Aus nils@hsvinside.de sendet LUNA nie."}

    def ablegen(self, *a, **k) -> dict:
        return {"ok": False, "hinweis": "In nils@hsvinside.de verschiebt LUNA nichts.", "abgelegt": [], "fehler": 0}

    def posteingang(self, *a, **k) -> list[dict]:
        return []                                          # keine PayPal-/HSV-Auswertung aus diesem Postfach

    def dmarc_berichte(self, *a, **k) -> list[dict]:
        return []

    def rueckmeldungen(self, *a, **k) -> list[dict]:
        return []
