"""OFC_PORTAL MP3: oeffentliches Formular „Mitglied werden“ fuer mitglieder.hsvinside.de -- eigener Container `ofc-portal`.

Sicherheitskonzept 04 (CEO-bestaetigt 2026-11-30):
- nur Standardbibliothek, importiert nichts aus `orchestrator/`, keine Schluessel, keine Mails (die schickt LUNA-OS);
- liest nur den Auszug (`<daten>/auszug`: satzung.json, satzung.pdf, logo.png) und legt Auftraege in
  `<daten>/queue/eingang` ab; Ergebnis einer Bestaetigung liest es aus `<daten>/queue/ergebnis`;
- kein JavaScript, strenge Sicherheits-Header, Fallenfeld, Mindest-Ausfuellzeit (signierter Zeitstempel mit
  Prozess-Schluessel), Begrenzung je IP, Groessenlimit; der Bestaetigungslink wird erst per Knopf (POST) eingeloest,
  damit Mail-Scanner ihn nicht ausloesen."""
from __future__ import annotations

import hashlib
import hmac
import html
import json
import os
import re
import secrets
import time
import uuid
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

DATEN = Path(os.environ.get("PORTAL_DATEN", "/daten"))
PORT = int(os.environ.get("PORTAL_PORT", "8770"))
MAX_BODY = 32_000
MIN_SEKUNDEN = 5
_SCHLUESSEL = secrets.token_bytes(32)                            # nur im Speicher; Neustart = Formular neu laden
_GRENZEN = {"antrag": (5, 3600), "bestaetigen": (20, 3600)}
_ZAEHLER: dict = {}
ANREDEN = ("Herr", "Frau", "Divers", "Keine Angabe")
_MAIL = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+")

HEADER = {
    "Content-Security-Policy": "default-src 'none'; style-src 'self'; img-src 'self'; form-action 'self'; "
                               "frame-ancestors 'none'; base-uri 'none'",
    "X-Frame-Options": "DENY", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()", "Cache-Control": "no-store",
    "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Resource-Policy": "same-origin",
}

CSS = """:root{--b:#004087;--r:#e2001a;--t:#17202a;--g:#5b6470;--l:#dde3ea;--bg:#f4f7fb}
*{box-sizing:border-box}body{margin:0;font:16px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:var(--t);background:var(--bg)}
.band{height:6px;background:linear-gradient(90deg,var(--b) 50%,var(--r) 50%)}
main{max-width:720px;margin:0 auto;padding:16px 16px 48px}
.kopf{display:flex;gap:14px;align-items:center;margin:18px 0 8px}.kopf img{width:64px;height:64px}
h1{font-size:1.5rem;margin:0;color:var(--b)}h2{font-size:1.1rem;color:var(--b);margin:26px 0 8px}
.karte{background:#fff;border:1px solid var(--l);border-radius:14px;padding:16px;margin:12px 0}
label{display:block;font-weight:600;font-size:.92rem;margin:12px 0 4px}small,.hinweis{color:var(--g);font-weight:400}
input,select,textarea{width:100%;font:inherit;padding:11px 12px;border:1px solid #c5ced8;border-radius:10px;background:#fff}
textarea{min-height:90px}.zwei{display:grid;grid-template-columns:1fr 1fr;gap:0 12px}.drei{display:grid;grid-template-columns:1fr 2fr;gap:0 12px}
@media(max-width:520px){.zwei,.drei{grid-template-columns:1fr}}
.wahl label{display:flex;gap:10px;align-items:flex-start;font-weight:400;border:1px solid var(--l);border-radius:10px;padding:10px;margin:8px 0}
.wahl input,.haken input{width:auto;margin-top:4px}.haken{display:flex;gap:10px;align-items:flex-start;font-weight:400}
.fehler{color:#b00020;font-size:.88rem;margin-top:4px}.feldfehler input,.feldfehler select{border-color:#b00020}
.box-fehler{background:#fdecee;border:1px solid #f3b5bd;border-radius:10px;padding:10px 12px}
button{font:inherit;font-weight:700;color:#fff;background:var(--b);border:0;border-radius:999px;padding:13px 26px;margin-top:18px;cursor:pointer}
a{color:var(--b)}.falle{position:absolute;left:-9999px;height:0;overflow:hidden}
details{background:#fff;border:1px solid var(--l);border-radius:12px;padding:10px 14px}summary{cursor:pointer;font-weight:700;color:var(--b)}
.satzung{max-height:420px;overflow:auto;margin-top:8px}.satzung h3{font-size:1rem;margin:14px 0 4px}.satzung p{margin:4px 0}
.satzung p.ein{padding-left:16px}.fuss{color:var(--g);font-size:.85rem;margin-top:28px}"""


# -- Hilfen ---------------------------------------------------------------------------------------------------------
def e(t) -> str:
    return html.escape(str(t or ""), quote=True)


def _signatur(ts: str) -> str:
    return hmac.new(_SCHLUESSEL, ts.encode(), hashlib.sha256).hexdigest()[:32]


def zeit_marke() -> str:
    ts = str(int(time.time()))
    return f"{ts}.{_signatur(ts)}"


def zeit_ok(marke: str, jetzt: float | None = None) -> bool:
    ts, _, sig = (marke or "").partition(".")
    if not ts.isdigit() or not hmac.compare_digest(sig, _signatur(ts)):
        return False
    dauer = (jetzt or time.time()) - int(ts)
    return MIN_SEKUNDEN <= dauer <= 6 * 3600


def grenze_ok(art: str, ip: str, jetzt: float | None = None) -> bool:
    n, fenster = _GRENZEN[art]
    jetzt = jetzt or time.time()
    lst = [t for t in _ZAEHLER.get((art, ip), []) if t > jetzt - fenster]
    if len(lst) >= n:
        _ZAEHLER[(art, ip)] = lst
        return False
    _ZAEHLER[(art, ip)] = lst + [jetzt]
    return True


def satzung() -> dict | None:
    try:
        return json.loads((DATEN / "auszug" / "satzung.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _de(iso: str) -> str:
    return f"{iso[8:10]}.{iso[5:7]}.{iso[:4]}" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", iso or "") else ""


def _auftrag(daten: dict) -> str:
    ein = DATEN / "queue" / "eingang"
    ein.mkdir(parents=True, exist_ok=True)
    jid = f"{int(time.time())}-{uuid.uuid4().hex[:12]}"
    tmp = ein / f".{jid}.tmp"
    tmp.write_text(json.dumps(daten | {"id": jid}, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, ein / f"{jid}.json")
    return jid


# -- Vorpruefung (LUNA-OS prueft verbindlich nach) -------------------------------------------------------------------
def vorpruefen(d: dict, heute: date | None = None) -> dict:
    heute = heute or date.today()
    f: dict = {}
    g = lambda k: (d.get(k) or "").strip()
    if g("anrede") not in ANREDEN:
        f["anrede"] = "Bitte wählen."
    for k, t in (("vorname", "Vorname"), ("nachname", "Nachname"), ("strasse", "Straße und Hausnummer"), ("ort", "Ort")):
        if len(g(k)) < 2:
            f[k] = f"{t} fehlt."
    if not _MAIL.fullmatch(g("email")):
        f["email"] = "Bitte eine gültige E-Mail-Adresse."
    if len(re.sub(r"\D", "", g("handy"))) < 6:
        f["handy"] = "Bitte eine Handynummer."
    if not re.fullmatch(r"\d{4,5}", g("plz")):
        f["plz"] = "Postleitzahl prüfen."
    try:
        geb = date.fromisoformat(g("geburtstag"))
        alter = heute.year - geb.year - ((heute.month, heute.day) < (geb.month, geb.day))
        if not 0 <= alter <= 120:
            raise ValueError
        if alter < 18:
            if len(g("erz_name")) < 3:
                f["erz_name"] = "Unter 18: Name einer erziehungsberechtigten Person."
            if not _MAIL.fullmatch(g("erz_email")):
                f["erz_email"] = "Unter 18: E-Mail der erziehungsberechtigten Person."
            if g("erz_ok") != "1":
                f["erz_ok"] = "Unter 18: Zustimmung bestätigen."
    except ValueError:
        f["geburtstag"] = "Bitte das Geburtsdatum."
    if g("mitgliedschaft") not in ("standard", "gold", "foerder"):
        f["mitgliedschaft"] = "Bitte die Mitgliedschaft wählen."
    if g("mitgliedschaft") == "foerder":
        t = g("foerder_betrag").replace("€", "").replace(" ", "")
        t = t.replace(".", "").replace(",", ".") if "," in t else t
        try:
            if round(float(t) * 100) < 4001:
                raise ValueError
        except ValueError:
            f["foerder_betrag"] = "Förder: Betrag in Euro, mindestens 40,01 €."
    if g("hsv_mitglied") not in ("ja", "nein"):
        f["hsv_mitglied"] = "Bitte Ja oder Nein."
    if g("satzung_ok") != "1":
        f["satzung_ok"] = "Bitte die Satzung bestätigen."
    if g("datenschutz_ok") != "1":
        f["datenschutz_ok"] = "Bitte den Datenschutzhinweis bestätigen."
    return f


# -- Seiten ---------------------------------------------------------------------------------------------------------
def seite(titel: str, inhalt: str) -> bytes:
    logo = '<img src="/logo.png" alt="HSVInside-Logo">' if (DATEN / "auszug" / "logo.png").is_file() else ""
    return (f'<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,'
            f'initial-scale=1"><meta name="robots" content="noindex"><title>{e(titel)} · HSVInside</title>'
            f'<link rel="stylesheet" href="/style.css"></head><body><div class="band"></div><main>'
            f'<div class="kopf">{logo}<div><h1>{e(titel)}</h1><div class="hinweis">HSVInside · Offizieller Fanclub des Hamburger SV'
            f'</div></div></div>{inhalt}<div class="fuss">Fragen? moin@hsvinside.de</div></main></body></html>').encode()


def _satzung_html(s: dict) -> str:
    teile = []
    for p in s.get("paragraphen") or []:
        teile.append(f"<h3>§ {e(p['nr'])} {e(p['titel'])}</h3>" + "".join(
            f'<p class="{"ein" if re.match(r"^\(?[a-z]\)", a) else ""}">{e(a)}</p>' for a in p.get("absaetze") or []))
    return "".join(teile)


def formular(werte: dict | None = None, fehler: dict | None = None) -> bytes:
    s = satzung()
    if not s:
        return seite("Mitglied werden", '<div class="karte">Das Formular ist gerade nicht verfügbar. Bitte später noch einmal '
                                        'versuchen oder an moin@hsvinside.de schreiben.</div>')
    w, f = werte or {}, fehler or {}

    def feld(k, t, typ="text", pflicht=True, extra="", hinweis=""):
        return (f'<div class="{"feldfehler" if k in f else ""}"><label for="{k}">{e(t)}{"" if pflicht else " <small>(freiwillig)</small>"}'
                f'{" <small>" + e(hinweis) + "</small>" if hinweis else ""}</label><input id="{k}" name="{k}" type="{typ}" '
                f'value="{e(w.get(k))}" {extra}>{"<div class=fehler>" + e(f[k]) + "</div>" if k in f else ""}</div>')

    def auswahl(k, t, opts):
        o = "".join(f'<option value="{e(v)}" {"selected" if w.get(k) == v else ""}>{e(l)}</option>' for v, l in opts)
        return (f'<div class="{"feldfehler" if k in f else ""}"><label for="{k}">{e(t)}</label><select id="{k}" name="{k}">'
                f'<option value="">– bitte wählen –</option>{o}</select>{"<div class=fehler>" + e(f[k]) + "</div>" if k in f else ""}</div>')

    def haken(k, t):
        return (f'<label class="haken"><input type="checkbox" name="{k}" value="1" {"checked" if w.get(k) == "1" else ""}>'
                f'<span>{t}</span></label>{"<div class=fehler>" + e(f[k]) + "</div>" if k in f else ""}')

    art = w.get("mitgliedschaft", "")
    arten = "".join(f'<label><input type="radio" name="mitgliedschaft" value="{v}" {"checked" if art == v else ""}>'
                    f'<span><b>{t}</b><br><small>{h}</small></span></label>' for v, t, h in (
                        ("standard", "Standard", "kostenfrei"),
                        ("gold", "Gold", "40 € im Jahr – im ersten Jahr anteilig ab dem Beitrittsmonat; Gold-Mitglieder können sich auf HSV-Karten bewerben"),
                        ("foerder", "Förder", "eigener Jahresbeitrag ab 40,01 € – bitte unten den Betrag eintragen")))
    stand = _de(s.get("ausgabestand", ""))
    inhalt = (('<div class="box-fehler">Bitte prüfe die markierten Felder.</div>' if f else "")
              + '<p>Schön, dass du dabei sein willst! Fülle das Formular aus – danach bekommst du eine Mail, mit der du deine '
              'E-Mail-Adresse bestätigst. Erst dann geht dein Antrag an den Vorstand.</p>'
              + '<form method="post" action="/antrag" novalidate>'
              + f'<input type="hidden" name="t" value="{e(zeit_marke())}"><input type="hidden" name="satzung_fassung" value="{e(s["id"])}">'
              + '<div class="falle" aria-hidden="true"><label>Webseite<input name="webseite" tabindex="-1" autocomplete="off"></label></div>'
              + '<h2>Über dich</h2><div class="karte">'
              + auswahl("anrede", "Anrede", [(a, a) for a in ANREDEN])
              + '<div class="zwei">' + feld("vorname", "Vorname", extra='autocomplete="given-name"')
              + feld("nachname", "Nachname", extra='autocomplete="family-name"') + '</div>'
              + feld("geburtstag", "Geburtsdatum", "date", extra='autocomplete="bday"')
              + feld("email", "E-Mail-Adresse", "email", extra='autocomplete="email"')
              + feld("handy", "Handynummer", "tel", extra='autocomplete="tel"', hinweis="(Satzung § 9)")
              + feld("strasse", "Straße und Hausnummer", extra='autocomplete="street-address"')
              + '<div class="drei">' + feld("plz", "PLZ", extra='inputmode="numeric" autocomplete="postal-code"')
              + feld("ort", "Ort", extra='autocomplete="address-level2"') + '</div></div>'
              + '<h2>Mitgliedschaft</h2><div class="karte"><div class="wahl ' + ("feldfehler" if "mitgliedschaft" in f else "") + '">'
              + arten + '</div>' + ("<div class=fehler>" + e(f["mitgliedschaft"]) + "</div>" if "mitgliedschaft" in f else "")
              + feld("foerder_betrag", "Förder: Jahresbeitrag in Euro", extra='inputmode="decimal" placeholder="z. B. 60,00"',
                     pflicht=True, hinweis="(nur bei Förder, mindestens 40,01 €)")
              + auswahl("hsv_mitglied", "Bist du Mitglied beim HSV?", [("ja", "Ja"), ("nein", "Nein")])
              + feld("hsv_nr", "HSV-Mitgliedsnummer", pflicht=False)
              + feld("anderer_fanclub", "Bist du noch in einem anderen Fanclub?", pflicht=False)
              + '<div><label for="kommentar">Möchtest du uns noch etwas sagen? <small>(freiwillig)</small></label>'
              + f'<textarea id="kommentar" name="kommentar" maxlength="1000">{e(w.get("kommentar"))}</textarea></div></div>'
              + '<h2>Unter 18?</h2><div class="karte"><p class="hinweis">Nur ausfüllen, wenn du jünger als 18 bist – dann braucht es '
              'die Zustimmung einer erziehungsberechtigten Person (Satzung § 4).</p>'
              + feld("erz_name", "Name der erziehungsberechtigten Person", pflicht=False)
              + feld("erz_email", "E-Mail der erziehungsberechtigten Person", "email", pflicht=False)
              + haken("erz_ok", "Meine erziehungsberechtigte Person ist mit der Mitgliedschaft einverstanden.") + '</div>'
              + f'<h2>Satzung</h2><details><summary>Satzung lesen (Ausgabestand {e(stand)})</summary><div class="satzung">'
              + _satzung_html(s) + '</div></details>'
              + '<p><a href="/satzung.pdf" download>Satzung als PDF herunterladen</a></p><div class="karte">'
              + haken("satzung_ok", f"Ich habe die Satzung (Ausgabestand {e(stand)}) gelesen und erkenne sie an.")
              + haken("datenschutz_ok", "Ich bin einverstanden, dass der Fanclub meine Angaben für die Mitgliedschaft speichert "
                      "und einmal im Jahr an den Hamburger SV e.V. übermittelt (Satzung § 21). Meine Daten werden nicht für "
                      "Werbung genutzt und nicht mit KI ausgewertet.")
              + '</div><button type="submit">Antrag absenden</button></form>')
    return seite("Mitglied werden", inhalt)


# -- HTTP -----------------------------------------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "HSVInside"
    sys_version = ""

    def log_message(self, fmt, *args):                          # B15: keine Pfade/Tokens/Adressen ins Protokoll
        return

    def _ip(self) -> str:
        return self.client_address[0]

    def _senden(self, code: int, body: bytes, typ: str = "text/html; charset=utf-8", extra: dict | None = None) -> None:
        self.send_response(code)
        for k, v in (HEADER | {"Content-Type": typ, "Content-Length": str(len(body))} | (extra or {})).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ("/", "/mitglied-werden"):
            return self._senden(200, formular())
        if u.path == "/style.css":
            return self._senden(200, CSS.encode(), "text/css; charset=utf-8", {"Cache-Control": "max-age=3600"})
        if u.path in ("/logo.png", "/satzung.pdf"):
            p = DATEN / "auszug" / u.path.lstrip("/")
            if not p.is_file():
                return self._senden(404, seite("Nicht gefunden", "<p>Nicht gefunden.</p>"))
            typ = "image/png" if p.suffix == ".png" else "application/pdf"
            extra = {"Content-Disposition": 'attachment; filename="HSVInside-Satzung.pdf"'} if typ == "application/pdf" else {}
            return self._senden(200, p.read_bytes(), typ, extra | {"Cache-Control": "max-age=600"})
        if u.path == "/bestaetigen":
            t = (parse_qs(u.query).get("t") or [""])[0]
            if not re.fullmatch(r"[A-Za-z0-9_-]{20,100}", t):
                return self._senden(400, seite("Link ungültig", "<p>Dieser Link ist ungültig.</p>"))
            return self._senden(200, seite("Antrag bestätigen",
                                           '<div class="karte"><p>Fast geschafft: Bitte bestätige mit dem Knopf, dass diese '
                                           'E-Mail-Adresse dir gehört. Danach geht dein Antrag an den Vorstand.</p>'
                                           f'<form method="post" action="/bestaetigen"><input type="hidden" name="t" value="{e(t)}">'
                                           '<button type="submit">E-Mail-Adresse bestätigen</button></form></div>'))
        return self._senden(404, seite("Nicht gefunden", "<p>Diese Seite gibt es nicht.</p>"))

    def _formdaten(self) -> dict | None:
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None
        if n <= 0 or n > MAX_BODY or "application/x-www-form-urlencoded" not in (self.headers.get("Content-Type") or ""):
            return None
        roh = self.rfile.read(n).decode("utf-8", "replace")
        return {k: v[0] for k, v in parse_qs(roh, keep_blank_values=True, max_num_fields=60).items()}

    def do_POST(self):
        u = urlparse(self.path)
        d = self._formdaten()
        if d is None:
            return self._senden(400, seite("Fehler", "<p>Die Anfrage war nicht lesbar.</p>"))
        if u.path == "/antrag":
            if not grenze_ok("antrag", self._ip()):
                return self._senden(429, seite("Zu viele Anträge", "<p>Bitte versuche es in einer Stunde noch einmal.</p>"))
            if d.get("webseite") or not zeit_ok(d.get("t", "")):   # B5: Falle / zu schnell / altes Formular
                return self._senden(200, seite("Bitte noch einmal", '<div class="karte"><p>Bitte lade das Formular neu und sende '
                                               'es noch einmal ab.</p><p><a href="/">Zum Formular</a></p></div>'))
            s = satzung()
            fehler = vorpruefen(d)
            if not s or d.get("satzung_fassung") != s.get("id"):
                fehler["satzung_ok"] = "Die Satzung wurde inzwischen geändert – bitte noch einmal lesen und bestätigen."
                d["satzung_ok"] = ""
            if fehler:
                return self._senden(200, formular(d, fehler))
            felder = ("anrede", "vorname", "nachname", "email", "handy", "strasse", "plz", "ort", "geburtstag", "mitgliedschaft",
                      "foerder_betrag", "hsv_mitglied", "hsv_nr", "anderer_fanclub", "kommentar", "erz_name", "erz_email",
                      "erz_ok", "satzung_ok", "datenschutz_ok", "satzung_fassung")
            _auftrag({"art": "antrag", "daten": {k: str(d.get(k) or "")[:1000] for k in felder}})
            return self._senden(200, seite("Fast geschafft", '<div class="karte"><p><b>Danke!</b> Wir haben dir eine Mail '
                                           'geschickt. Bitte klicke dort auf den Link, um deine E-Mail-Adresse zu bestätigen – '
                                           'erst dann geht dein Antrag an den Vorstand.</p><p class="hinweis">Keine Mail da? '
                                           'Schau bitte auch im Spam-Ordner nach. Der Link gilt 24 Stunden.</p></div>'))
        if u.path == "/bestaetigen":
            if not grenze_ok("bestaetigen", self._ip()):
                return self._senden(429, seite("Zu viele Versuche", "<p>Bitte versuche es später noch einmal.</p>"))
            t = d.get("t", "")
            if not re.fullmatch(r"[A-Za-z0-9_-]{20,100}", t):
                return self._senden(400, seite("Link ungültig", "<p>Dieser Link ist ungültig.</p>"))
            jid = _auftrag({"art": "bestaetigung", "token": t})
            erg = DATEN / "queue" / "ergebnis" / f"{jid}.json"
            r = None
            for _ in range(40):                                   # bis 10 Sekunden auf LUNA-OS warten
                if erg.is_file():
                    try:
                        r = json.loads(erg.read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        r = None
                    break
                time.sleep(0.25)
            if r and r.get("ok"):
                return self._senden(200, seite("Antrag bestätigt", '<div class="karte"><p><b>Danke, deine E-Mail-Adresse ist '
                                               'bestätigt.</b> Dein Antrag ist beim Vorstand. Eine Eingangsbestätigung mit der '
                                               'Satzung als PDF kommt gleich per Mail.</p></div>'))
            if r and r.get("grund") == "abgelaufen":
                return self._senden(200, seite("Link abgelaufen", '<div class="karte"><p>Der Link ist leider abgelaufen. Bitte '
                                               'stelle den Antrag <a href="/">noch einmal</a>.</p></div>'))
            if r:
                return self._senden(200, seite("Link ungültig", '<div class="karte"><p>Dieser Link ist ungültig oder schon '
                                               'benutzt. Bei Fragen: moin@hsvinside.de</p></div>'))
            return self._senden(200, seite("Danke", '<div class="karte"><p>Danke! Wir bearbeiten deine Bestätigung – wenn der '
                                           'Link gültig war, kommt gleich eine Eingangsbestätigung per Mail.</p></div>'))
        return self._senden(404, seite("Nicht gefunden", "<p>Diese Seite gibt es nicht.</p>"))


def main() -> None:
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    srv.daemon_threads = True
    srv.serve_forever()
