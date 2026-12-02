"""OFC_PORTAL MP3: oeffentliches Formular „Mitglied werden“ fuer mitglieder.hsvinside.de -- eigener Container `ofc-portal`.

Sicherheitskonzept 04 (CEO-bestaetigt 2026-11-30):
- nur Standardbibliothek, importiert nichts aus `orchestrator/`, keine Schluessel, keine Mails (die schickt LUNA-OS);
- liest nur den Auszug (`<daten>/auszug`: satzung.json, satzung.pdf, logo.png) und legt Auftraege in
  `<daten>/queue/eingang` ab; Ergebnis einer Bestaetigung liest es aus `<daten>/queue/ergebnis`;
- kein JavaScript, strenge Sicherheits-Header, Fallenfeld, Mindest-Ausfuellzeit (signierter Zeitstempel mit
  Prozess-Schluessel), Begrenzung je IP, Groessenlimit; der Bestaetigungslink wird erst per Knopf (POST) eingeloest,
  damit Mail-Scanner ihn nicht ausloesen.

OFC_PORTAL MP2 (CEO-Go 2026-12-01): Mitgliederbereich ohne Passwort. „Anmelden“ legt nur einen Auftrag ab (Antwort immer
gleich, B2); der Link aus der Mail wird per Knopf eingeloest. Die Sitzungskennung erzeugt das Portal, LUNA-OS bekommt
nur ihren Hash und traegt ihn in `auszug/sitzungen.json` ein. Jede Seite liest nur die Dateien der Mitgliedsnummern dieser
Sitzung (`auszug/m/<nr>.json`), nie eine Nummer aus der Adresse ohne Pruefung (B3); Ticket-PDFs nur, wenn die Kennung im
eigenen Datensatz steht (B4). Cookie HttpOnly, SameSite=Strict (Secure hinter HTTPS), Abmelden mit CSRF-Token (B9)."""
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
_GRENZEN = {"antrag": (5, 3600), "bestaetigen": (20, 3600), "anmelden": (10, 3600), "login": (20, 3600)}
COOKIE = "hsvi"
# MP6 Teil A: hinter dem Synology-Reverse-Proxy (erst am Starttag einschalten, siehe strategie/ofc-portal/05)
HINTER_PROXY = os.environ.get("PORTAL_HINTER_PROXY") == "1"
NUR_HTTPS = os.environ.get("PORTAL_NUR_HTTPS") == "1"
RECHT_URL = os.environ.get("PORTAL_RECHT_URL", "https://hsvinside.de").rstrip("/")
SITZUNG_SEKUNDEN = 30 * 86400
GOLD_HINWEIS = ("Das Kartenkontingent des HSV für Fanclubs ist sehr begrenzt: Karten für Auswärtsspiele gibt es kaum, "
                "Stehplätze gar nicht.")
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
.satzung p.ein{padding-left:16px}.fuss{color:var(--g);font-size:.85rem;margin-top:28px}
nav.reiter{display:flex;gap:6px;flex-wrap:wrap;margin:10px 0 4px}nav.reiter a{padding:8px 14px;border-radius:999px;background:#fff;
border:1px solid var(--l);text-decoration:none;font-weight:600;font-size:.92rem}nav.reiter a.an{background:var(--b);color:#fff;border-color:var(--b)}
.zeile{display:flex;justify-content:space-between;gap:12px;padding:10px 0;border-top:1px solid var(--l)}.zeile:first-child{border-top:0}
.zeile .r{text-align:right;white-space:nowrap}.knoepfe{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
.knopf{display:inline-block;font-weight:700;text-decoration:none;border-radius:999px;padding:9px 16px;background:var(--b);color:#fff}
.knopf.hell{background:#fff;color:var(--b);border:1px solid var(--b)}.marke{display:inline-block;font-size:.8rem;font-weight:700;
padding:2px 8px;border-radius:999px;background:#e8f0fa;color:var(--b)}.marke.ok{background:#e5f5ea;color:#17703a}
.marke.offen{background:#fdecee;color:#b00020}.leise{color:var(--g);font-size:.9rem}form.inline{display:inline}
form.inline button{margin:0;padding:8px 16px;background:#fff;color:var(--b);border:1px solid var(--b)}
.daten div{display:grid;grid-template-columns:150px 1fr;gap:8px;padding:6px 0;border-top:1px solid var(--l)}
.daten div:first-child{border-top:0}@media(max-width:520px){.daten div{grid-template-columns:1fr;gap:0}}
.daten .leise{font-size:.85rem}.box-ok{background:#e5f5ea;border:1px solid #b6dfc3;border-radius:10px;padding:10px 12px;margin:10px 0}
.zweck{font-family:ui-monospace,Menlo,Consolas,monospace;font-weight:700;background:#eef3f9;border-radius:6px;padding:1px 6px}
.gefahr{color:#b00020}button.rot{background:#b00020}"""


CSS_V = hashlib.sha256(CSS.encode()).hexdigest()[:10]      # neue Stile -> neue Adresse (kein alter Browser-Zwischenspeicher)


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


def _privat(ip: str) -> bool:
    import ipaddress
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.is_loopback or a.is_private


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
            f'<link rel="stylesheet" href="/style.css?v={CSS_V}"></head><body><div class="band"></div><main>'
            f'<div class="kopf">{logo}<div><h1>{e(titel)}</h1><div class="hinweis">HSVInside · Offizieller Fanclub des Hamburger SV'
            f'</div></div></div>{inhalt}<div class="fuss">Fragen? moin@hsvinside.de · <a href="{e(RECHT_URL)}/impressum/">Impressum</a> · '
            f'<a href="{e(RECHT_URL)}/datenschutz/">Datenschutz</a></div></main></body></html>').encode()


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
                        ("gold", "Gold", "40 € im Jahr – im ersten Jahr anteilig ab dem Beitrittsmonat; Gold-Mitglieder können sich auf HSV-Karten bewerben. " + GOLD_HINWEIS),
                        ("foerder", "Förder", "eigener Jahresbeitrag ab 40,01 € – bitte unten den Betrag eintragen; Förder-Mitglieder können sich wie Gold auf HSV-Karten bewerben")))
    stand = _de(s.get("ausgabestand", ""))
    inhalt = (('<div class="box-fehler">Bitte prüfe die markierten Felder.</div>' if f else "")
              + '<p class="leise">Schon Mitglied? <a href="/anmelden">Zum Mitgliederbereich</a></p>'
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
                      f'Werbung genutzt und nicht mit KI ausgewertet. Mehr in der <a href="{e(RECHT_URL)}/datenschutz/">'
                      "Datenschutzerklärung</a>.")
              + '</div><button type="submit">Antrag absenden</button></form>')
    return seite("Mitglied werden", inhalt)


# -- MP2: Mitgliederbereich -----------------------------------------------------------------------------------------
_SID = re.compile(r"^[A-Za-z0-9_-]{43}$")
_NR = re.compile(r"^[0-9A-Za-z-]{1,20}$")
_PDF = re.compile(r"^[0-9a-f]{32}$")


def _h(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


def csrf(sid: str) -> str:
    return _h("csrf|" + sid)[:32]


def sitzung_nrs(sid: str, jetzt: float | None = None) -> list[str]:
    """Mitgliedsnummern einer gueltigen Sitzung (laut LUNA-OS), sonst []."""
    if not _SID.match(sid or ""):
        return []
    try:
        s = json.loads((DATEN / "auszug" / "sitzungen.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    x = s.get(_h(sid)) if isinstance(s, dict) else None
    if not isinstance(x, dict):
        return []
    from datetime import datetime, timezone
    jetzt_iso = datetime.fromtimestamp(jetzt or time.time(), timezone.utc).isoformat(timespec="seconds")
    if str(x.get("ablauf") or "") <= jetzt_iso:
        return []
    return [str(n) for n in x.get("nrs") or [] if _NR.match(str(n))]


def mitglied(nr: str) -> dict | None:
    if not _NR.match(nr or ""):
        return None
    try:
        d = json.loads((DATEN / "auszug" / "m" / f"{nr}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) and str(d.get("nr")) == nr else None


def _euro(c) -> str:
    c = int(c or 0)
    return f"{c // 100:,}".replace(",", ".") + f",{c % 100:02d} €"


def _platz(t: dict) -> str:
    return " · ".join(x for x in (f"Block {t['block']}" if t.get("block") else "", f"Reihe {t['reihe']}" if t.get("reihe") else "",
                                   f"Platz {t['sitz']}" if t.get("sitz") else "") if x)


REITER = (("/mein", "Übersicht"), ("/mein/karten", "Karten"), ("/mein/tickets", "Tickets"), ("/mein/zahlungen", "Zahlungen"),
          ("/mein/daten", "Meine Daten"))
_STATUS = {"beworben": ("beworben", ""), "zugeteilt": ("Karte bekommen", "ok"), "abgesagt": ("leider keine Karte", "offen")}


def _spiel_kopf(sp: dict) -> str:
    ort = "Heimspiel" if sp.get("heim") is True else "Auswärtsspiel" if sp.get("heim") is False else ""
    zeit = f'{_de(sp.get("von", ""))[:6]}–{_de(sp.get("bis", ""))}' if sp.get("von") and sp.get("bis") else ""
    return (f'<b>{e(sp.get("titel"))}{" · " + e(ort) if ort else ""}{" gegen " + e(sp["gegner"]) if sp.get("gegner") else ""}</b>'
            f'<br><span class="leise">{e(zeit)}{" (Termin noch offen)" if zeit else ""}</span>')


def karten_seite(sid: str, nr: str, d: dict, q: str) -> str:
    k = d.get("karten") or {}
    c = f'<input type="hidden" name="c" value="{e(csrf(sid))}"><input type="hidden" name="nr" value="{e(nr)}">'
    namen, ber, bew = k.get("namen") or {}, k.get("berechtigt") or {}, k.get("bewerbungen") or {}
    ich = [nr] + [v["nr"] for v in (k.get("verbunden") or {}).get("aktiv", []) if v.get("rolle") == "besteller"]
    teile = []
    offen = [sp for sp in k.get("spiele") or [] if sp.get("offen")]
    if not ber.get(nr) or len(ich) > 1:
        for sp in offen:
            zeilen = []
            fuer_wahl = 0
            for n in ich:
                x = next((b for b in bew.get(sp["kennung"], []) if b["mitglied"] == n), None)
                name = e(namen.get(n) or n) + (" (du)" if n == nr else "")
                if x:
                    t, kl = _STATUS.get(x["status"], (x["status"], ""))
                    knopf = ""
                    if x["status"] == "beworben":
                        knopf = (f'<form class="inline" method="post" action="/mein/karten/zurueck">{c}'
                                 f'<input type="hidden" name="kennung" value="{e(sp["kennung"])}"><input type="hidden" name="mitglied" value="{e(n)}">'
                                 '<button type="submit">Zurückziehen</button></form>')
                    von = f' · angemeldet von {e(x["besteller_name"])}' if x.get("besteller") and x["besteller"] != nr else ""
                    zeilen.append(f'<div class="zeile"><div>{name}<br><span class="marke {kl}">{e(t)}</span>'
                                  f'<span class="leise">{von}</span></div><div class="r">{knopf}</div></div>')
                elif ber.get(n):
                    zeilen.append(f'<div class="zeile"><div>{name}<br><span class="leise">{e(" ".join(ber[n]))}</span></div></div>')
                else:
                    fuer_wahl += 1
                    zeilen.append(f'<label class="haken"><input type="checkbox" name="fuer" value="{e(n)}" form="b-{e(sp["kennung"])}">'
                                  f'<span>{name}</span></label>')
            knopf = (f'<form id="b-{e(sp["kennung"])}" method="post" action="/mein/karten/bewerben">{c}'
                     f'<input type="hidden" name="kennung" value="{e(sp["kennung"])}"><button type="submit">Bewerben</button></form>'
                     if fuer_wahl else "")
            teile.append(f'<div class="karte"><div>{_spiel_kopf(sp)}</div><p class="leise">Bewerben bis {e(_de(sp.get("frist", "")))}'
                         f'{" · " + e(sp["hinweis"]) if sp.get("hinweis") else ""}</p>{"".join(zeilen)}{knopf}</div>')
    if ber.get(nr) and len(ich) == 1:
        inhalt = ('<h2>Karten</h2><div class="karte"><p>' + e(" ".join(ber[nr])) + '</p><p class="leise">Gold- und '
                  'Fördermitglieder mit HSV-Mitgliedsnummer und bezahltem Beitrag können sich hier auf Karten bewerben.</p></div>')
    else:
        inhalt = '<h2>Offene Spiele</h2>' + ("".join(teile) or '<div class="karte"><p class="leise">Gerade ist keine Bewerbung '
                                                         'möglich. Neue Spiele stehen hier, sobald der HSV sie freigibt.</p></div>')
    alte = [(sp, bew.get(sp["kennung"], [])) for sp in k.get("spiele") or [] if not sp.get("offen") and bew.get(sp["kennung"])]
    if alte:
        inhalt += '<h2>Deine Bewerbungen</h2>' + "".join(
            f'<div class="karte"><div>{_spiel_kopf(sp)}</div>' + "".join(
                f'<div class="zeile"><div>{e(x["name"])}</div><div class="r"><span class="marke '
                f'{_STATUS.get(x["status"], ("", ""))[1]}">{e(_STATUS.get(x["status"], (x["status"], ""))[0])}</span></div></div>'
                for x in xs) + '</div>' for sp, xs in alte)
    inhalt += ('<details style="margin-top:14px"><summary>Wichtig zu den Karten</summary><ul>'
               + "".join(f"<li>{e(h)}</li>" for h in k.get("hinweise") or []) + '</ul></details>')
    # MP8: Mitbestellen
    v = k.get("verbunden") or {}
    mb = ['<h2>Mitbestellen</h2><div class="karte"><p>Du bestellst Karten auch für ein anderes Fanclub-Mitglied, z. B. für '
          'deine Partnerin oder deinen Partner? Trag hier die <b>HSVInside-Mitgliedsnummer</b> der Person ein. Sie sieht die '
          'Anfrage in ihrem Mitgliederbereich und nimmt sie an. Danach kannst du dich bei jedem Spiel für euch beide bewerben, '
          'zahlst einmal für alle Karten und bekommst die Tickets gemeinsam per Mail.</p>']
    for x in v.get("aktiv", []):
        t = (f'Du bestellst für <b>{e(x["name"])}</b> ({e(x["nr"])}) mit.' if x["rolle"] == "besteller"
             else f'<b>{e(x["name"])}</b> ({e(x["nr"])}) bestellt für dich mit.')
        mb.append(f'<div class="zeile"><div>{t}</div><div class="r"><form class="inline" method="post" action="/mein/verbindung">{c}'
                  f'<input type="hidden" name="vid" value="{e(x["vid"])}"><input type="hidden" name="aktion" value="loesen">'
                  '<button type="submit">Lösen</button></form></div></div>')
    belegt = bool(k.get("besteller")) or any(x["rolle"] == "besteller" for x in v.get("aktiv", []))
    for x in v.get("eingehend", []):
        aktionen = (("ablehnen", "Ablehnen"),) if belegt else (("annehmen", "Annehmen"), ("ablehnen", "Ablehnen"))
        mb.append(f'<div class="box-ok"><b>{e(x["name"])}</b> ({e(x["nr"])}) möchte für dich mitbestellen.'
                  + ('<br><span class="leise">Annehmen geht nicht, solange du selbst mit jemandem verbunden bist.</span>' if belegt else "")
                  + '<div class="knoepfe">' + "".join(
                      f'<form class="inline" method="post" action="/mein/verbindung">{c}<input type="hidden" name="vid" '
                      f'value="{e(x["vid"])}"><input type="hidden" name="aktion" value="{a}"><button type="submit">{t}</button></form>'
                      for a, t in aktionen) + '</div></div>')
    for x in v.get("ausgehend", []):
        mb.append(f'<div class="zeile"><div>Anfrage an Nummer {e(x["nr"])} – wartet auf Annahme.</div><div class="r">'
                  f'<form class="inline" method="post" action="/mein/verbindung">{c}<input type="hidden" name="vid" value="{e(x["vid"])}">'
                  '<input type="hidden" name="aktion" value="zurueckziehen"><button type="submit">Zurückziehen</button></form></div></div>')
    eigene = [x for x in v.get("aktiv", []) if x["rolle"] == "besteller"]
    if k.get("besteller"):
        mb.append('<p class="leise">Für dich bestellt schon ein anderes Mitglied mit – deshalb kannst du selbst niemanden hinzufügen.</p>')
    elif len(eigene) + len(v.get("ausgehend", [])) < int(k.get("max_verbunden") or 3):
        mb.append(f'<form method="post" action="/mein/verbinden">{c}<label for="ziel">HSVInside-Mitgliedsnummer</label>'
                  '<input id="ziel" name="ziel" inputmode="numeric" autocomplete="off" maxlength="20">'
                  '<button type="submit">Anfrage senden</button></form>')
    inhalt += "".join(mb) + "</div>"
    return inhalt


def bereich_seite(pfad: str, sid: str, nrs: list[str], nr: str, d: dict, meldung: str = "", fehler: dict | None = None,
                  werte: dict | None = None) -> bytes:
    fehler, werte = fehler or {}, werte or {}
    q = f"?nr={e(nr)}" if len(nrs) > 1 else ""
    nav = '<nav class="reiter">' + "".join(f'<a class="{"an" if pfad == p else ""}" href="{p}{q}">{t}</a>' for p, t in REITER) + "</nav>"
    wechsel = ""
    if len(nrs) > 1:
        andere = [(n, mitglied(n)) for n in nrs]
        wechsel = '<p class="leise">Unter dieser E-Mail-Adresse: ' + " · ".join(
            (f"<b>{e(m['vorname'])} ({e(n)})</b>" if n == nr else f'<a href="{pfad}?nr={e(n)}">{e(m["vorname"])} ({e(n)})</a>')
            for n, m in andere if m) + "</p>"
    abmelden = (f'<form class="inline" method="post" action="/abmelden"><input type="hidden" name="c" value="{e(csrf(sid))}">'
                '<button type="submit">Abmelden</button></form>')
    kopf = (f'<p>Moin {e(d.get("vorname"))}! Mitgliedsnummer <b>{e(nr)}</b> · {e(d.get("mitgliedschaft") or "Mitglied")}'
            + (f' · <span class="marke offen">Mitgliedschaft endet am {e(_de(d["ende"]))}</span>' if d.get("ende") else "")
            + "</p>" + wechsel + nav
            + (f'<div class="box-ok">{e(meldung)}</div>' if meldung else "")
            + (f'<div class="box-fehler">{e(fehler["_"])}</div>' if fehler.get("_") else "")
            + (f'<div class="box-ok">Deine Kündigung vom {e(_de(d["kuendigung_angefragt"]))} liegt beim Vorstand. Sie wird mit '
               'seiner Bestätigung per Mail wirksam.</div>' if d.get("kuendigung_angefragt") else ""))
    if pfad == "/mein":
        spiele: dict = {}
        for t in d.get("tickets") or []:                              # ein Eintrag je Spiel
            x = spiele.setdefault((t["datum"], t["spiel"]), {"t": t, "n": 0, "info": True})
            x["n"] += 1
            x["info"] = x["info"] and t.get("rolle") == "info"
        offen = [b for b in d.get("beitraege") or [] if b.get("offen_cent")]
        inhalt = '<h2>Deine nächsten Spiele</h2><div class="karte">' + ("".join(
            f'<div class="zeile"><div><b>{e(x["t"]["spiel"])}</b><br><span class="leise">{e(_de(x["t"]["datum"]))}'
            f'{" · " + e(x["t"]["uhrzeit"]) if x["t"].get("uhrzeit") else ""} · {x["n"]} Karte{"" if x["n"] == 1 else "n"}</span></div>'
            f'<div class="r"><span class="marke {"" if x["info"] else "ok"}">{"über " + e(x["t"].get("besteller") or "Besteller") if x["info"] else "bezahlt"}'
            '</span></div></div>' for x in list(spiele.values())[:5])
            or '<p class="leise">Gerade keine bezahlten Karten für kommende Spiele.</p>') + \
            '<p><a href="/mein/tickets' + q + '">Alle Tickets</a></p></div>'
        if offen:
            inhalt += '<h2>Offene Beiträge</h2><div class="karte">' + "".join(
                f'<div class="zeile"><div>Beitrag {e(b["jahr"])}<br><span class="leise">Verwendungszweck </span><span class="zweck">{e(b["zweck"])}</span></div>'
                f'<div class="r"><b>{_euro(b["offen_cent"])}</b><br><span class="marke offen">offen</span></div></div>' for b in offen) + '</div>'
        wa = d.get("whatsapp") or []
        if wa:
            inhalt += '<h2>WhatsApp</h2><div class="karte"><div class="knoepfe">' + "".join(
                f'<a class="knopf" href="{e(x["url"])}" rel="noopener noreferrer" target="_blank">{e(x["titel"])}</a>' for x in wa
                if str(x.get("url", "")).startswith("https://chat.whatsapp.com/")) + '</div></div>'
        if d.get("gold_hinweis"):
            inhalt += f'<p class="leise">{e(d["gold_hinweis"])}</p>'
    elif pfad == "/mein/tickets":
        def karte(t, download):
            knoepfe = ""
            if download and t.get("pdf"):
                knoepfe += f'<a class="knopf" href="/mein/ticket/{e(t["pdf"])}.pdf{q}">Ticket (PDF)</a>'
            if download and str(t.get("wallet") or "").startswith("https://"):
                knoepfe += f'<a class="knopf hell" href="{e(t["wallet"])}" rel="noopener noreferrer" target="_blank">In die Wallet</a>'
            info = ""
            if download and not knoepfe and t.get("rolle") != "info":
                info = '<br><span class="leise">Ticket folgt – sobald es da ist, steht es hier und kommt per Mail.</span>'
            if t.get("rolle") == "info":
                info = f'<br><span class="leise">Bestellt über {e(t.get("besteller") or "ein anderes Mitglied")} – das Ticket bekommt der Besteller.</span>'
            elif t.get("begleit"):
                info = f'<br><span class="leise">Begleitkarte für {e(t.get("name"))}</span>'
            return (f'<div class="zeile"><div><b>{e(t["spiel"])}</b><br><span class="leise">{e(_de(t["datum"]))}'
                    f'{" · " + e(t["uhrzeit"]) if t.get("uhrzeit") else ""}{" · " + e(_platz(t)) if _platz(t) else ""}</span>'
                    f'{info}{"<div class=knoepfe>" + knoepfe + "</div>" if knoepfe else ""}</div></div>')
        tk, vl = d.get("tickets") or [], d.get("verlauf") or []
        inhalt = ('<h2>Kommende Spiele</h2><div class="karte">' + ("".join(karte(t, True) for t in tk)
                  or '<p class="leise">Keine bezahlten Karten für kommende Spiele.</p>') + '</div>'
                  '<p class="leise">Hier stehen nur bezahlte Karten. Die Tickets kommen weiterhin auch per Mail.</p>')
        if vl:
            inhalt += '<h2>Ticketverlauf</h2><div class="karte">' + "".join(karte(t, False) for t in vl) + '</div>'
    elif pfad == "/mein/zahlungen":
        zl, bl = d.get("zahlungen") or [], d.get("beitraege") or []
        st_text = {"bezahlt": ("bezahlt", "ok"), "offen": ("offen", "offen"), "teilweise": ("teilweise bezahlt", "offen"),
                   "erlassen": ("erlassen", "")}
        inhalt = ('<h2>Beiträge</h2><div class="karte">' + ("".join(
            f'<div class="zeile"><div>Beitrag {e(b["jahr"])}<br><span class="leise">Verwendungszweck </span><span class="zweck">{e(b["zweck"])}</span></div>'
            f'<div class="r"><b>{_euro(b["soll_cent"])}</b><br><span class="marke {st_text.get(b["status"], ("", ""))[1]}">'
            f'{e(st_text.get(b["status"], (b["status"], ""))[0])}</span></div></div>' for b in bl)
            or '<p class="leise">Keine Beiträge erfasst (Standard-Mitgliedschaft ist kostenfrei).</p>') + '</div>'
            '<h2>Ticketzahlungen</h2><div class="karte">' + ("".join(
                f'<div class="zeile"><div><b>{e(z["spiel"])}</b><br><span class="leise">{e(_de(z["datum"]))} · {e(z["karten"])} '
                f'Karte{"" if z["karten"] == 1 else "n"} · {e(z["zahlart"])}</span>'
                f'{"<br><span class=leise>Verwendungszweck </span><span class=zweck>" + e(z["zweck"]) + "</span>" if z.get("zweck") else ""}</div>'
                f'<div class="r"><b>{_euro(z["betrag_cent"])}</b><br><span class="marke ok">bezahlt</span>'
                f'{"<br><span class=leise>am " + e(_de(z["bezahlt_am"])) + "</span>" if z.get("bezahlt_am") else ""}</div></div>'
                for z in zl) or '<p class="leise">Noch keine bezahlten Karten.</p>') + '</div>'
            '<p class="leise">Bitte nutze bei Zahlungen an den Fanclub immer genau den Verwendungszweck aus der jeweiligen '
            'Zahlungsaufforderung.</p>')
    elif pfad == "/mein/karten":
        inhalt = karten_seite(sid, nr, d, q)
    elif pfad == "/mein/kuendigen":
        if d.get("kuendigung_angefragt"):
            inhalt = '<p class="leise">Deine Kündigung ist schon beim Vorstand.</p>'
        elif d.get("ende"):
            inhalt = '<p class="leise">Deine Mitgliedschaft ist bereits gekündigt.</p>'
        else:
            inhalt = ('<h2>Mitgliedschaft kündigen</h2><div class="karte"><p>Schade, dass du gehen möchtest. So läuft es '
                      '(Satzung § 6):</p><ul><li>Deine Kündigung geht an den Vorstand. Wirksam wird sie mit seiner Bestätigung '
                      'per Mail – ohne Frist, zum Tag der Bestätigung.</li><li>Bereits gezahlte Beiträge werden nicht erstattet.</li>'
                      '<li>Bezahlte Karten für kommende Spiele bleiben gültig. Bestellte, noch nicht bezahlte Karten gehen an den '
                      'Fanclub zurück.</li></ul>'
                      f'<form method="post" action="/mein/kuendigen"><input type="hidden" name="c" value="{e(csrf(sid))}">'
                      f'<input type="hidden" name="nr" value="{e(nr)}">'
                      '<label for="nachricht">Möchtest du uns noch etwas sagen? <small>(freiwillig)</small></label>'
                      '<textarea id="nachricht" name="nachricht" maxlength="500"></textarea>'
                      '<label class="haken"><input type="checkbox" name="ok" value="1"><span>Ich möchte meine Mitgliedschaft '
                      f'(Nummer {e(nr)}) kündigen.</span></label>'
                      + (f'<div class="fehler">{e(fehler["ok"])}</div>' if "ok" in fehler else "")
                      + '<button class="rot" type="submit">Kündigung absenden</button></form></div>')
    else:
        w = {k: d.get(k, "") for k in ("handy", "strasse", "plz", "ort", "hsv_mitglied", "hsv_nr", "anderer_fanclub", "paypal")} | werte

        def feld(k, t, typ="text", extra=""):
            return (f'<div class="{"feldfehler" if k in fehler else ""}"><label for="{k}">{e(t)}</label><input id="{k}" name="{k}" '
                    f'type="{typ}" value="{e(w.get(k))}" {extra}>{"<div class=fehler>" + e(fehler[k]) + "</div>" if k in fehler else ""}</div>')
        fest = (("Mitgliedsnummer", d.get("nr")), ("Name", f'{d.get("anrede", "")} {d.get("vorname", "")} {d.get("nachname", "")}'.strip()),
                ("Geburtstag", _de(d.get("geburtstag", "")) or d.get("geburtstag")),
                ("Mitgliedschaft", (d.get("mitgliedschaft") or "") + (f' ({d["beitrag"]} € im Jahr)' if d.get("beitrag") else "")),
                ("Mitglied seit", d.get("seit")))
        sel = lambda v: "selected" if w.get("hsv_mitglied") == v else ""
        inhalt = ('<h2>Meine Daten</h2><div class="karte daten">' + "".join(
            f'<div><span class="leise">{e(k)}:</span><span>{e(v)}</span></div>' for k, v in fest if v) + '</div>'
            '<p class="leise">Name, Geburtstag oder Mitgliedschaft ändern? Bitte an moin@hsvinside.de schreiben.</p>'
            '<h2>Kontakt und Adresse</h2><div class="karte">'
            f'<form method="post" action="/mein/daten"><input type="hidden" name="c" value="{e(csrf(sid))}"><input type="hidden" name="nr" value="{e(nr)}">'
            + feld("handy", "Handynummer", "tel", 'autocomplete="tel"')
            + feld("strasse", "Straße und Hausnummer", extra='autocomplete="street-address"')
            + '<div class="drei">' + feld("plz", "PLZ", extra='inputmode="numeric" autocomplete="postal-code"')
            + feld("ort", "Ort", extra='autocomplete="address-level2"') + '</div>'
            + f'<div class="{"feldfehler" if "hsv_mitglied" in fehler else ""}"><label for="hsv_mitglied">HSV-Mitglied</label>'
            f'<select id="hsv_mitglied" name="hsv_mitglied"><option value="">– bitte wählen –</option><option value="ja" {sel("ja")}>Ja</option>'
            f'<option value="nein" {sel("nein")}>Nein</option></select>{"<div class=fehler>" + e(fehler["hsv_mitglied"]) + "</div>" if "hsv_mitglied" in fehler else ""}</div>'
            + feld("hsv_nr", "HSV-Mitgliedsnummer") + feld("anderer_fanclub", "Anderer Fanclub (freiwillig)")
            + feld("paypal", "PayPal-Adresse (nur wenn anders als deine E-Mail)", "email", 'autocomplete="off"')
            + '<button type="submit">Speichern</button></form></div>'
            '<h2>E-Mail-Adresse</h2><div class="karte">'
            f'<p>Aktuell: <b>{e(d.get("email"))}</b></p><form method="post" action="/mein/email">'
            f'<input type="hidden" name="c" value="{e(csrf(sid))}"><input type="hidden" name="nr" value="{e(nr)}">'
            + feld("email", "Neue E-Mail-Adresse", "email", 'autocomplete="email"')
            + '<p class="leise">Wir schicken einen Bestätigungslink an die neue Adresse und einen Hinweis an die bisherige. '
            'Erst nach dem Klick wird die neue Adresse übernommen.</p><button type="submit">Adresse ändern</button></form></div>'
            f'<p class="leise" style="margin-top:22px"><a class="gefahr" href="/mein/kuendigen{q}">Mitgliedschaft kündigen</a></p>')
    return seite("Mitgliederbereich", kopf + inhalt + f'<p style="margin-top:22px">{abmelden}</p>')


def anmelden_seite(hinweis: str = "") -> bytes:
    return seite("Mitgliederbereich", (f'<div class="box-fehler">{e(hinweis)}</div>' if hinweis else "")
                 + '<div class="karte"><p>Gib die E-Mail-Adresse ein, die beim Fanclub hinterlegt ist. Du bekommst einen '
                 'Anmelde-Link per Mail – ganz ohne Passwort.</p><form method="post" action="/anmelden">'
                 '<label for="email">E-Mail-Adresse</label><input id="email" name="email" type="email" autocomplete="email" required>'
                 '<button type="submit">Anmelde-Link schicken</button></form></div>'
                 '<p class="leise">Noch kein Mitglied? <a href="/">Mitglied werden</a></p>')


# -- HTTP -----------------------------------------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "HSVInside"
    sys_version = ""

    def log_message(self, fmt, *args):                          # B15: keine Pfade/Tokens/Adressen ins Protokoll
        return

    def _ip(self) -> str:
        """Echte Absender-IP fuer die Grenzen. Hinter dem Proxy (MP6) kaemen sonst alle Anfragen von derselben Adresse --
        dann zaehlt X-Real-IP bzw. der letzte Eintrag von X-Forwarded-For, aber NUR wenn die Verbindung selbst vom Proxy
        kommt (lokal/privat). Ohne Schalter wird kein Kopf beachtet (nicht faelschbar)."""
        peer = self.client_address[0]
        if not HINTER_PROXY or not _privat(peer):
            return peer
        x = (self.headers.get("X-Real-IP") or "").strip() or (self.headers.get("X-Forwarded-For") or "").split(",")[-1].strip()
        return x[:64] if re.fullmatch(r"[0-9A-Fa-f:.]{3,64}", x or "") else peer

    def _senden(self, code: int, body: bytes, typ: str = "text/html; charset=utf-8", extra: dict | None = None) -> None:
        self.send_response(code)
        hsts = {"Strict-Transport-Security": "max-age=31536000"} if self._https() else {}
        for k, v in (HEADER | hsts | {"Content-Type": typ, "Content-Length": str(len(body))} | (extra or {})).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _sid(self) -> str:
        for teil in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = teil.strip().partition("=")
            if k == COOKIE:
                return v.strip()
        return ""

    def _nrs(self) -> list[str]:
        return sitzung_nrs(self._sid())

    def _weiter(self, ziel: str, extra: dict | None = None) -> None:
        self._senden(303, b"", "text/plain; charset=utf-8", {"Location": ziel} | (extra or {}))

    def _https(self) -> bool:
        return NUR_HTTPS or (HINTER_PROXY and _privat(self.client_address[0]) and self.headers.get("X-Forwarded-Proto") == "https")

    def _cookie(self, wert: str, alter: int) -> str:
        sicher = "; Secure" if self._https() else ""
        return f"{COOKIE}={wert}; Path=/; Max-Age={alter}; HttpOnly; SameSite=Strict{sicher}"

    def _bereich(self, u) -> None:
        sid = self._sid()
        nrs = sitzung_nrs(sid)
        if not nrs:
            return self._weiter("/anmelden")
        wahl = (parse_qs(u.query).get("nr") or [""])[0]
        nr = wahl if wahl in nrs else nrs[0]                       # B3: nur Nummern dieser Sitzung
        d = mitglied(nr)
        if not d:
            return self._weiter("/anmelden")
        m = re.fullmatch(r"/mein/ticket/([0-9a-f]{32})\.pdf", u.path)
        if m:
            pid = m.group(1)
            if not any(t.get("pdf") == pid for t in d.get("tickets") or []):   # B4: nur eigene, bezahlte Tickets
                return self._senden(404, seite("Nicht gefunden", "<p>Dieses Ticket gibt es hier nicht.</p>"))
            p = DATEN / "auszug" / "t" / f"{pid}.pdf"
            if not p.is_file():
                return self._senden(404, seite("Nicht gefunden", "<p>Das Ticket ist gerade nicht verfügbar.</p>"))
            t = next(t for t in d["tickets"] if t.get("pdf") == pid)
            name = re.sub(r"[^A-Za-z0-9-]+", "-", f"HSVInside-Ticket-{t.get('datum', '')}")[:60]
            return self._senden(200, p.read_bytes(), "application/pdf",
                                {"Content-Disposition": f'attachment; filename="{name}.pdf"'})
        if u.path not in {p for p, _ in REITER} | {"/mein/kuendigen"}:
            return self._senden(404, seite("Nicht gefunden", "<p>Diese Seite gibt es nicht.</p>"))
        return self._senden(200, bereich_seite(u.path, sid, nrs, nr, d))

    def _aendern(self, pfad: str, d: dict) -> None:
        """MP4/MP5: Formular im Bereich -> Auftrag an LUNA-OS (Sitzung, CSRF und Nummer werden dort erneut geprueft)."""
        sid = self._sid()
        nrs = sitzung_nrs(sid)
        nr = d.get("nr", "")
        if not nrs or nr not in nrs or not hmac.compare_digest(d.get("c", ""), csrf(sid)):
            return self._weiter("/anmelden")
        if not grenze_ok("login", self._ip()):
            return self._senden(429, seite("Zu viele Versuche", "<p>Bitte versuche es später noch einmal.</p>"))
        zurueck = "/mein/kuendigen" if pfad == "/mein/kuendigen" else "/mein/karten" if pfad.startswith(("/mein/karten", "/mein/verbind")) else "/mein/daten"
        werte, fehler = {}, {}
        if pfad == "/mein/daten":
            felder = {k: str(d.get(k) or "")[:200] for k in ("handy", "strasse", "plz", "ort", "hsv_mitglied", "hsv_nr", "anderer_fanclub", "paypal")}
            werte = felder
            job = {"art": "daten", "felder": felder}
        elif pfad == "/mein/email":
            werte = {"email": str(d.get("email") or "")[:200]}
            if not _MAIL.fullmatch(werte["email"].strip()):
                fehler = {"email": "Bitte eine gültige E-Mail-Adresse."}
            job = {"art": "mail_aendern", "email": werte["email"].strip()}
        elif pfad == "/mein/karten/bewerben":
            job = {"art": "bewerben", "kennung": str(d.get("kennung") or "")[:4], "fuer": [str(x)[:20] for x in d.get("fuer[]") or []]}
            if not job["fuer"]:
                fehler = {"_": "Bitte mindestens eine Person auswählen."}
        elif pfad == "/mein/karten/zurueck":
            job = {"art": "bewerbung_zurueck", "kennung": str(d.get("kennung") or "")[:4], "mitglied": str(d.get("mitglied") or "")[:20]}
        elif pfad == "/mein/verbinden":
            job = {"art": "verbinden", "ziel": str(d.get("ziel") or "").strip()[:20]}
            if not re.fullmatch(r"[0-9A-Za-z-]{1,20}", job["ziel"]):
                fehler = {"_": "Bitte eine Mitgliedsnummer eintragen."}
        elif pfad == "/mein/verbindung":
            job = {"art": "verbindung", "vid": str(d.get("vid") or "")[:20], "aktion": str(d.get("aktion") or "")[:20]}
        else:
            if d.get("ok") != "1":
                fehler = {"ok": "Bitte bestätige, dass du kündigen möchtest."}
            job = {"art": "kuendigung", "nachricht": str(d.get("nachricht") or "")[:500]}
        meldung = ""
        if not fehler:
            r = self._warten(_auftrag(job | {"sitzung": _h(sid), "nr": nr})) or {}
            grund = r.get("grund")
            if r.get("ok"):
                meldung = {"gespeichert": "Gespeichert.", "unveraendert": "Keine Änderung.",
                           "gesendet": "Wir haben dir eine Mail an die neue Adresse geschickt. Bitte klicke dort auf den Link – "
                                       "erst dann wird sie übernommen.",
                           "angefragt": "Deine Kündigung ist beim Vorstand. Eine Eingangsbestätigung kommt per Mail.",
                           "schon": "Deine Kündigung ist schon beim Vorstand.",
                           "beworben": "Danke, deine Bewerbung ist eingegangen. Ob es Karten gibt, siehst du hier, sobald der HSV zugeteilt hat.",
                           "zurueckgezogen": "Bewerbung zurückgezogen.",
                           "angefragt": "Anfrage gesendet – wenn die Nummer zu einem Gold- oder Fördermitglied passt, sieht die Person sie jetzt in ihrem Mitgliederbereich.",
                           "aktiv": "Angenommen – ihr könnt euch jetzt gemeinsam bewerben.", "abgelehnt": "Abgelehnt.",
                           "geloest": "Verbindung gelöst."}.get(grund, "Erledigt.")
                werte = {}
                if pfad == "/mein/kuendigen":
                    zurueck = "/mein/daten"
            elif grund == "sitzung":
                return self._weiter("/anmelden")
            elif grund == "fehler":
                fehler = r.get("fehler") or {"_": "Bitte die Eingaben prüfen."}
            elif grund in ("nicht_berechtigt", "selbst_verbunden", "voll", "ziel_belegt", "unbekannt", "zu"):
                fehler = r.get("fehler") or {"_": {"nicht_berechtigt": "Mitbestellen ist für Gold- und Fördermitglieder möglich.",
                                                  "selbst_verbunden": "Für dich bestellt schon ein anderes Mitglied mit.",
                                                  "voll": "Du bestellst schon für die höchste Zahl an Mitgliedern mit.",
                                                  "ziel_belegt": "Das geht gerade nicht – die Person ist schon mit jemandem verbunden.",
                                                  "unbekannt": "Das ist nicht (mehr) möglich – bitte die Seite neu laden.",
                                                  "zu": "Für dieses Spiel ist keine Bewerbung (mehr) möglich."}[grund]}
            elif grund == "grenze":
                fehler = {"_": "Heute ging das schon zu oft. Bitte morgen noch einmal oder an moin@hsvinside.de schreiben."}
            else:
                fehler = {"_": "Das hat gerade nicht geklappt. Bitte später noch einmal versuchen."}
        m = mitglied(nr)
        if not m:
            return self._weiter("/anmelden")
        return self._senden(200, bereich_seite(zurueck, sid, nrs, nr, m, meldung, fehler, werte))

    @staticmethod
    def _warten(jid: str) -> dict | None:
        erg = DATEN / "queue" / "ergebnis" / f"{jid}.json"
        for _ in range(48):                                       # bis 12 Sekunden auf LUNA-OS warten
            if erg.is_file():
                try:
                    return json.loads(erg.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    return None
            time.sleep(0.25)
        return None

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ("/", "/mitglied-werden"):
            return self._senden(200, formular())
        if u.path == "/style.css":
            return self._senden(200, CSS.encode(), "text/css; charset=utf-8", {"Cache-Control": "max-age=86400"})
        if u.path in ("/logo.png", "/satzung.pdf"):
            p = DATEN / "auszug" / u.path.lstrip("/")
            if not p.is_file():
                return self._senden(404, seite("Nicht gefunden", "<p>Nicht gefunden.</p>"))
            typ = "image/png" if p.suffix == ".png" else "application/pdf"
            extra = {"Content-Disposition": 'attachment; filename="HSVInside-Satzung.pdf"'} if typ == "application/pdf" else {}
            return self._senden(200, p.read_bytes(), typ, extra | {"Cache-Control": "max-age=600"})
        if u.path == "/anmelden":
            if self._nrs():
                return self._weiter("/mein")
            return self._senden(200, anmelden_seite())
        if u.path == "/login":
            t = (parse_qs(u.query).get("t") or [""])[0]
            if not re.fullmatch(r"[A-Za-z0-9_-]{20,100}", t):
                return self._senden(400, seite("Link ungültig", "<p>Dieser Link ist ungültig.</p>"))
            return self._senden(200, seite("Anmelden", '<div class="karte"><p>Mit dem Knopf meldest du dich im '
                                           'Mitgliederbereich an.</p><form method="post" action="/login">'
                                           f'<input type="hidden" name="t" value="{e(t)}"><button type="submit">Jetzt anmelden'
                                           '</button></form></div>'))
        if u.path == "/mein" or u.path.startswith("/mein/"):
            return self._bereich(u)
        if u.path == "/mail-bestaetigen":
            t = (parse_qs(u.query).get("t") or [""])[0]
            if not re.fullmatch(r"[A-Za-z0-9_-]{20,100}", t):
                return self._senden(400, seite("Link ungültig", "<p>Dieser Link ist ungültig.</p>"))
            return self._senden(200, seite("Neue E-Mail-Adresse", '<div class="karte"><p>Mit dem Knopf bestätigst du deine neue '
                                           'E-Mail-Adresse bei deinem Fanclub HSVInside.</p><form method="post" action="/mail-bestaetigen">'
                                           f'<input type="hidden" name="t" value="{e(t)}"><button type="submit">Adresse bestätigen'
                                           '</button></form></div>'))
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
        q = parse_qs(roh, keep_blank_values=True, max_num_fields=60)
        return {k: v[0] for k, v in q.items()} | {"fuer[]": q.get("fuer", [])[:4]}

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
        if u.path == "/anmelden":
            if not grenze_ok("anmelden", self._ip()):
                return self._senden(429, seite("Zu viele Versuche", "<p>Bitte versuche es in einer Stunde noch einmal.</p>"))
            mail = (d.get("email") or "").strip()[:200]
            if not _MAIL.fullmatch(mail):
                return self._senden(200, anmelden_seite("Bitte eine gültige E-Mail-Adresse."))
            _auftrag({"art": "login", "email": mail})
            return self._senden(200, seite("Mitgliederbereich", '<div class="karte"><p><b>Danke!</b> Wenn die Adresse bei uns '
                                           'hinterlegt ist, kommt gleich eine Mail mit deinem Anmelde-Link. Er gilt 15 Minuten '
                                           'und nur einmal.</p><p class="leise">Keine Mail da? Schau bitte auch im Spam-Ordner '
                                           'nach – oder schreib an moin@hsvinside.de.</p></div>'))
        if u.path == "/login":
            if not grenze_ok("login", self._ip()):
                return self._senden(429, seite("Zu viele Versuche", "<p>Bitte versuche es später noch einmal.</p>"))
            t = d.get("t", "")
            if not re.fullmatch(r"[A-Za-z0-9_-]{20,100}", t):
                return self._senden(400, seite("Link ungültig", "<p>Dieser Link ist ungültig.</p>"))
            sid = secrets.token_urlsafe(32)
            jid = _auftrag({"art": "login_einloesen", "token": t, "sitzung": _h(sid)})
            r = self._warten(jid)
            if r and r.get("ok"):
                for _ in range(20):                               # bis LUNA-OS die Sitzung eingetragen hat
                    if sitzung_nrs(sid):
                        break
                    time.sleep(0.25)
                return self._weiter("/mein", {"Set-Cookie": self._cookie(sid, SITZUNG_SEKUNDEN)})
            grund = {"abgelaufen": "Der Link ist abgelaufen (er gilt 15 Minuten).", "benutzt": "Der Link wurde schon benutzt."}
            text = grund.get((r or {}).get("grund"), "Der Link ist ungültig." if r else "Das hat gerade nicht geklappt.")
            return self._senden(200, anmelden_seite(text + " Fordere einfach einen neuen an."))
        if u.path in ("/mein/daten", "/mein/email", "/mein/kuendigen", "/mein/karten/bewerben", "/mein/karten/zurueck",
                      "/mein/verbinden", "/mein/verbindung"):
            return self._aendern(u.path, d)
        if u.path == "/mail-bestaetigen":
            if not grenze_ok("login", self._ip()):
                return self._senden(429, seite("Zu viele Versuche", "<p>Bitte versuche es später noch einmal.</p>"))
            t = d.get("t", "")
            if not re.fullmatch(r"[A-Za-z0-9_-]{20,100}", t):
                return self._senden(400, seite("Link ungültig", "<p>Dieser Link ist ungültig.</p>"))
            r = self._warten(_auftrag({"art": "mail_bestaetigen", "token": t}))
            if r and r.get("ok"):
                return self._senden(200, seite("Neue E-Mail-Adresse", '<div class="karte"><p><b>Danke!</b> Deine neue E-Mail-Adresse '
                                               'ist gespeichert. Anmelde-Links kommen ab jetzt an diese Adresse.</p>'
                                               '<p><a href="/anmelden">Zum Mitgliederbereich</a></p></div>'))
            text = {"abgelaufen": "Der Link ist abgelaufen (er gilt 24 Stunden). Bitte ändere die Adresse im Mitgliederbereich noch einmal."}
            return self._senden(200, seite("Neue E-Mail-Adresse", f'<div class="karte"><p>{e(text.get((r or {}).get("grund"), "Dieser Link ist ungültig oder schon benutzt."))}'
                                           '</p><p class="leise">Fragen? moin@hsvinside.de</p></div>'))
        if u.path == "/abmelden":
            sid = self._sid()
            if _SID.match(sid) and hmac.compare_digest(d.get("c", ""), csrf(sid)):
                _auftrag({"art": "abmelden", "sitzung": _h(sid)})
            return self._weiter("/anmelden", {"Set-Cookie": self._cookie("", 0)})
        if u.path == "/bestaetigen":
            if not grenze_ok("bestaetigen", self._ip()):
                return self._senden(429, seite("Zu viele Versuche", "<p>Bitte versuche es später noch einmal.</p>"))
            t = d.get("t", "")
            if not re.fullmatch(r"[A-Za-z0-9_-]{20,100}", t):
                return self._senden(400, seite("Link ungültig", "<p>Dieser Link ist ungültig.</p>"))
            jid = _auftrag({"art": "bestaetigung", "token": t})
            r = self._warten(jid)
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
