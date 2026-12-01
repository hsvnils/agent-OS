"""Website hsvinside.de (HSVINSIDE_WEBSITE_ROADMAP W1/W2): statische Seiten aus Inhalt + Vorlagen.

- Nur Standardbibliothek; erzeugt fertige Dateien in `website/dist/` (HTML, CSS, Bilder, Satzung-PDF, `.htaccess`,
  `robots.txt`, `sitemap.xml`, `404.html`). Kein JavaScript, keine Cookies, nichts von fremden Servern (W-E2).
- Inhalt: `website/inhalt.json` (freigegebene Texte, im Git). Fehlt sie, nimmt das Skript den Entwurf
  `strategie/website/texte.json` (nicht im Git) und setzt auf jede Seite ein Band „Entwurf“.
- Impressum und Datenschutz kommen erst mit W3 (Freigabe MP0); bis dahin Platzhalter.
- Satzung-PDF: aus LUNA (gueltige Fassung), abgelegt in `strategie/website/` (nicht im Git, weil sie den Vorstand nennt).
- `--pruefen`: alle internen Links vorhanden, keine fremden Quellen, kein Skript, nur erlaubte externe Links.

Aufruf: `python3 website/bauen.py [--inhalt PFAD] [--ziel PFAD] [--pruefen]`
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
ROOT = HIER.parent
DOMAIN = "https://hsvinside.de"
ERLAUBT_EXTERN = ("https://mitglieder.hsvinside.de", "https://www.instagram.com/hsvinside/", "mailto:moin@hsvinside.de")

SEITEN = (  # (Pfad, Titel, Menue)
    ("", "Start", "Start"),
    ("ueber-uns/", "Über uns", "Über uns"),
    ("mitgliedschaft/", "Mitgliedschaft", "Mitgliedschaft"),
    ("karten/", "Karten & Fahrten", "Karten"),
    ("satzung/", "Satzung", "Satzung"),
    ("kontakt/", "Kontakt", "Kontakt"),
    ("impressum/", "Impressum", ""),
    ("datenschutz/", "Datenschutz", ""),
)

CSS = """:root{--b:#004087;--b2:#0a2f5c;--r:#e2001a;--t:#17202a;--g:#5b6470;--l:#dde3ea;--bg:#f4f7fb}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;font:17px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--t);background:var(--bg)}
a{color:var(--b)}img{max-width:100%;height:auto}
.band{height:6px;background:linear-gradient(90deg,var(--b) 50%,var(--r) 50%)}
.entwurf{background:#fff4d6;color:#6b4b00;text-align:center;font-size:.85rem;font-weight:600;padding:6px 12px}
.innen{max-width:960px;margin:0 auto;padding:0 16px}
header{background:#fff;border-bottom:1px solid var(--l)}
.kopf{display:flex;align-items:center;gap:12px;padding:12px 0}
.kopf a.marke{display:flex;align-items:center;gap:12px;text-decoration:none;color:var(--b)}
.kopf img{width:52px;height:52px}.kopf b{font-size:1.2rem;letter-spacing:.2px}.kopf small{display:block;color:var(--g);font-size:.8rem;font-weight:400}
nav ul{list-style:none;margin:0;padding:0 0 12px;display:flex;flex-wrap:wrap;gap:6px}
nav a{display:block;padding:7px 14px;border-radius:999px;border:1px solid var(--l);background:#fff;text-decoration:none;font-weight:600;font-size:.92rem}
nav a[aria-current]{background:var(--b);border-color:var(--b);color:#fff}
main{padding:24px 0 48px}
h1{color:var(--b);font-size:2rem;line-height:1.2;margin:8px 0 14px}h2{color:var(--b);font-size:1.3rem;margin:28px 0 10px}
.held{display:grid;grid-template-columns:1fr 240px;gap:28px;align-items:center;background:#fff;border:1px solid var(--l);
border-radius:18px;padding:28px}.held img{width:240px;height:240px}
.held p{font-size:1.1rem;margin:0 0 18px}
@media(max-width:700px){.held{grid-template-columns:1fr;text-align:center;padding:22px}.held img{width:150px;height:150px;margin:0 auto;order:-1}
h1{font-size:1.6rem}}
.knoepfe{display:flex;flex-wrap:wrap;gap:10px}@media(max-width:700px){.held .knoepfe{justify-content:center}}
.knopf{display:inline-block;padding:12px 22px;border-radius:999px;background:var(--b);color:#fff;font-weight:700;text-decoration:none}
.knopf.hell{background:#fff;color:var(--b);border:2px solid var(--b)}.knopf.rot{background:var(--r)}
.raster{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:18px}
@media(max-width:820px){.raster{grid-template-columns:1fr}}
.karte{background:#fff;border:1px solid var(--l);border-radius:14px;padding:18px}
.karte h3{margin:0 0 6px;color:var(--b);font-size:1.1rem}.karte p{margin:0}
.preis{font-weight:800;color:var(--r);font-size:1.15rem;margin:2px 0 8px}
ol.schritte{list-style:none;counter-reset:s;padding:0;margin:0;display:grid;gap:12px}
ol.schritte li{counter-increment:s;background:#fff;border:1px solid var(--l);border-radius:14px;padding:14px 16px 14px 58px;position:relative}
ol.schritte li::before{content:counter(s);position:absolute;left:16px;top:14px;width:28px;height:28px;border-radius:50%;
background:var(--b);color:#fff;font-weight:800;display:flex;align-items:center;justify-content:center}
ul.liste{padding-left:20px}ul.liste li{margin:6px 0}
.recht h2{font-size:1.1rem;margin:22px 0 6px}.recht p{margin:6px 0;overflow-wrap:anywhere}
.hinweis{background:#fdecee;border:1px solid #f3b5bd;border-radius:12px;padding:12px 16px}
footer{background:var(--b2);color:#dfe8f3;font-size:.9rem}footer .innen{padding:22px 16px;display:flex;flex-wrap:wrap;gap:8px 20px;align-items:center}
footer a{color:#fff}footer .grow{flex:1;min-width:200px}
/* Handy (Mobil zuerst geprueft auf 402 px, iPhone 17 Pro): Menue zum Aufklappen, kompakte Schrift, volle Knoepfe */
header{position:relative}.menue{display:none;margin-left:auto}
.menue summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:8px;padding:9px 14px;border-radius:999px;
border:1px solid var(--l);font-weight:700;color:var(--b);font-size:.95rem;-webkit-tap-highlight-color:transparent}
.menue summary::-webkit-details-marker{display:none}
.strich,.strich::before,.strich::after{display:block;width:18px;height:2px;background:var(--b);border-radius:2px;position:relative}
.strich::before,.strich::after{content:"";position:absolute;left:0}.strich::before{top:-6px}.strich::after{top:6px}
.menue[open] summary{background:var(--b);color:#fff;border-color:var(--b)}
.menue[open] .strich,.menue[open] .strich::before,.menue[open] .strich::after{background:#fff}
.menue nav{position:absolute;left:0;right:0;top:100%;background:#fff;border-bottom:1px solid var(--l);
box-shadow:0 10px 24px rgba(10,47,92,.12);z-index:5;padding:8px 16px 14px}
.menue nav ul{flex-direction:column;gap:4px;padding:0}.menue nav a{border:0;border-radius:10px;padding:12px 14px;font-size:1rem}
@media(max-width:700px){
body{font-size:16px;line-height:1.55}.nav-gross{display:none}.menue{display:block}
.kopf{padding:10px 0;gap:10px}.kopf img{width:44px;height:44px}.kopf b{font-size:1.08rem}.kopf small{font-size:.74rem}
main{padding:16px 0 36px}h1{font-size:1.5rem;margin:4px 0 10px}h2{font-size:1.18rem;margin:22px 0 8px}
.held{padding:20px 18px;gap:14px;border-radius:16px}.held img{width:116px;height:116px}.held p{font-size:1rem;margin-bottom:16px}
.held .knoepfe{flex-direction:column}.knopf{display:block;text-align:center;width:100%;padding:13px 18px}
.raster{gap:10px;margin-top:12px}.karte{padding:15px 16px;border-radius:12px}
ol.schritte li{padding:13px 14px 13px 52px}ol.schritte li::before{left:13px;top:13px}
ul.liste{padding-left:18px}footer .grow{flex-basis:100%}footer .innen{gap:6px 18px}}
"""


def e(t) -> str:
    return html.escape(str(t or ""), quote=True)


def _rel(von: str, zu: str) -> str:
    """Relativer Link zwischen Seiten (funktioniert lokal als Datei und auf dem Server)."""
    tiefe = von.count("/")
    return ("../" * tiefe) + (zu or "") + ("index.html" if zu.endswith("/") or zu == "" else "")


def rahmen(pfad: str, titel: str, inhalt_html: str, s: dict, entwurf: bool) -> str:
    a = lambda datei: _rel(pfad, "").replace("index.html", "") + datei
    nav = "".join(f'<li><a href="{e(_rel(pfad, p))}"{" aria-current=page" if p == pfad else ""}>{e(m)}</a></li>'
                  for p, _t, m in SEITEN if m)
    aktuell = "Menü"
    titel_voll = s["titel"] if pfad == "" else f"{titel} · HSVInside"
    return (f'<!doctype html><html lang="de"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(titel_voll)}</title>'
            f'<meta name="description" content="{e(s["beschreibung"])}">'
            + ('<meta name="robots" content="noindex">' if entwurf else "")
            + f'<link rel="canonical" href="{DOMAIN}/{pfad}">'
            f'<meta property="og:title" content="{e(titel_voll)}"><meta property="og:description" content="{e(s["beschreibung"])}">'
            f'<meta property="og:image" content="{DOMAIN}/assets/og-bild.png"><meta property="og:url" content="{DOMAIN}/{pfad}">'
            f'<meta property="og:type" content="website"><meta name="theme-color" content="#004087">'
            f'<link rel="icon" href="{e(a("assets/favicon-32.png"))}"><link rel="apple-touch-icon" href="{e(a("assets/apple-touch-icon.png"))}">'
            f'<link rel="stylesheet" href="{e(a("style.css"))}"></head><body>'
            + ('<div class="entwurf">Entwurf – noch nicht veröffentlicht</div>' if entwurf else "")
            + f'<div class="band"></div><header><div class="innen"><div class="kopf"><a class="marke" href="{e(_rel(pfad, ""))}">'
            f'<img src="{e(a("assets/logo-320.png"))}" alt="" width="52" height="52"><span><b>HSVInside</b>'
            f'<small>Offizieller Fanclub des Hamburger SV</small></span></a>'
            f'<details class="menue"><summary aria-label="Menü öffnen"><span class="strich"></span>{e(aktuell)}</summary>'
            f'<nav aria-label="Hauptmenü"><ul>{nav}</ul></nav></details></div>'
            f'<nav class="nav-gross" aria-label="Hauptmenü"><ul>{nav}</ul></nav></div></header>'
            f'<main><div class="innen">{inhalt_html}</div></main>'
            f'<footer><div class="innen"><span class="grow">© HSVInside · Offizieller Fanclub des Hamburger SV · seit 2014</span>'
            f'<a href="{e(_rel(pfad, "impressum/"))}">Impressum</a><a href="{e(_rel(pfad, "datenschutz/"))}">Datenschutz</a>'
            f'<a href="https://www.instagram.com/{e(s["instagram"])}/" rel="noopener noreferrer">Instagram</a></div></footer>'
            f'</body></html>')


def _absaetze(xs) -> str:
    return "".join(f"<p>{e(x)}</p>" for x in xs)


def inhalt_seite(pfad: str, i: dict) -> str:
    s = i["seite"]
    mitglied = f'<a class="knopf" href="{e(s["mitglieder_url"])}/">'
    if pfad == "":
        st = i["start"]
        return (f'<section class="held"><div><h1>{e(st["ueberschrift"])}</h1><p>{e(st["einleitung"])}</p><div class="knoepfe">'
                f'{mitglied}Mitglied werden</a><a class="knopf hell" href="{e(s["mitglieder_url"])}/anmelden">Zum Mitgliederbereich</a>'
                f'</div></div><img src="assets/logo-640.png" alt="Logo HSVInside" width="240" height="240"></section>'
                '<div class="raster">' + "".join(f'<div class="karte"><h3>{e(t)}</h3><p>{e(x)}</p></div>' for t, x in st["punkte"])
                + '</div>')
    if pfad == "ueber-uns/":
        return f'<h1>Über uns</h1>{_absaetze(i["ueber_uns"]["absaetze"])}<p>{mitglied}Mitglied werden</a></p>'
    if pfad == "mitgliedschaft/":
        m = i["mitgliedschaft"]
        return (f'<h1>Mitgliedschaft</h1><p>{e(m["einleitung"])}</p><div class="raster">'
                + "".join(f'<div class="karte"><h3>{e(n)}</h3><div class="preis">{e(p)}</div><p>{e(t)}</p></div>' for n, p, t in m["arten"])
                + '</div><h2>Gut zu wissen</h2><ul class="liste">' + "".join(f"<li>{e(x)}</li>" for x in m["hinweise"])
                + f'</ul><p>{mitglied}{e(m["knopf"])}</a></p>')
    if pfad == "karten/":
        k = i["karten"]
        return (f'<h1>Karten & Fahrten</h1><p>{e(k["einleitung"])}</p><h2>So funktioniert’s</h2><ol class="schritte">'
                + "".join(f"<li><b>{e(t)}</b><br>{e(x)}</li>" for t, x in k["schritte"])
                + '</ol><h2>Wichtig</h2><ul class="liste">' + "".join(f"<li>{e(x)}</li>" for x in k["regeln"])
                + f'</ul><p><a class="knopf" href="{e(s["mitglieder_url"])}/anmelden">Zum Mitgliederbereich</a></p>')
    if pfad == "satzung/":
        z = i["satzung"]
        return (f'<h1>Satzung</h1><p>{e(z["einleitung"])}</p><div class="karte"><h3>Satzung des HSVInside</h3>'
                f'<p>{e(z["stand"])} · PDF</p><p style="margin-top:12px"><a class="knopf" href="../assets/HSVInside-Satzung.pdf" '
                'download>Satzung herunterladen</a></p></div>')
    if pfad == "kontakt/":
        return (f'<h1>Kontakt</h1><p>{e(i["kontakt"]["einleitung"])}</p><div class="raster">'
                f'<div class="karte"><h3>E-Mail</h3><p><a href="mailto:{e(s["mail"])}">{e(s["mail"])}</a></p></div>'
                f'<div class="karte"><h3>Instagram</h3><p><a href="https://www.instagram.com/{e(s["instagram"])}/" rel="noopener noreferrer">'
                f'@{e(s["instagram"])}</a></p></div></div>')
    if pfad in ("impressum/", "datenschutz/"):
        r = i.get(pfad.strip("/"))
        titel = "Impressum" if pfad == "impressum/" else "Datenschutzerklärung"
        if not r:
            return f'<h1>{titel}</h1><p class="hinweis">Wird vor dem Start ergänzt (nach Prüfung).</p>'
        return f'<h1>{titel}</h1><div class="recht">' + "".join(
            f"<h2>{e(b['titel'])}</h2>{_absaetze(b['absaetze'])}" if b.get("titel") else _absaetze(b["absaetze"]) for b in r) + "</div>"
    raise ValueError(pfad)


HTACCESS = """# hsvinside.de -- erzeugt von website/bauen.py (HSVINSIDE_WEBSITE_ROADMAP W1)
Options -Indexes
ErrorDocument 404 /404.html
RewriteEngine On
RewriteCond %{HTTPS} !=on [OR]
RewriteCond %{HTTP_HOST} ^www\\. [NC]
RewriteRule ^ https://hsvinside.de%{REQUEST_URI} [L,R=301]
<IfModule mod_headers.c>
Header always set Strict-Transport-Security "max-age=31536000"
Header always set Content-Security-Policy "default-src 'none'; style-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
Header always set X-Frame-Options "DENY"
Header always set X-Content-Type-Options "nosniff"
Header always set Referrer-Policy "strict-origin-when-cross-origin"
Header always set Permissions-Policy "camera=(), microphone=(), geolocation=(), interest-cohort=()"
</IfModule>
"""


SATZUNG_PDF = ROOT / "strategie" / "website" / "HSVInside-Satzung.pdf"   # nicht im Git (enthaelt den Vorstand)


def bauen(i: dict, ziel: Path, *, entwurf: bool = False, satzung: Path | None = None) -> list[str]:
    if ziel.exists():
        shutil.rmtree(ziel)
    (ziel / "assets").mkdir(parents=True)
    for f in (HIER / "assets").iterdir():
        if f.is_file():
            shutil.copy2(f, ziel / "assets" / f.name)
    satzung = satzung or SATZUNG_PDF
    if satzung.is_file():
        shutil.copy2(satzung, ziel / "assets" / "HSVInside-Satzung.pdf")
    (ziel / "style.css").write_text(CSS, encoding="utf-8")
    geschrieben = []
    for pfad, titel, _m in SEITEN:
        o = ziel / pfad / "index.html"
        o.parent.mkdir(parents=True, exist_ok=True)
        o.write_text(rahmen(pfad, titel, inhalt_seite(pfad, i), i["seite"], entwurf), encoding="utf-8")
        geschrieben.append(pfad or "/")
    (ziel / "404.html").write_text(rahmen("", "Seite nicht gefunden", '<h1>Seite nicht gefunden</h1><p>Diese Seite gibt es '
                                          'nicht. <a href="/">Zur Startseite</a></p>', i["seite"], entwurf)
                                   .replace('href="assets/', 'href="/assets/').replace('src="assets/', 'src="/assets/')
                                   .replace('href="style.css"', 'href="/style.css"'), encoding="utf-8")
    (ziel / ".htaccess").write_text(HTACCESS, encoding="utf-8")
    (ziel / "robots.txt").write_text(("User-agent: *\nDisallow: /\n" if entwurf else
                                      f"User-agent: *\nAllow: /\nSitemap: {DOMAIN}/sitemap.xml\n"), encoding="utf-8")
    (ziel / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                      + "".join(f"<url><loc>{DOMAIN}/{p}</loc></url>" for p, _t, _m in SEITEN)
                                      + "</urlset>\n", encoding="utf-8")
    return geschrieben


_LINK = re.compile(r'(?:href|src)="([^"]+)"')


def pruefen(ziel: Path) -> dict:
    """Interne Links vorhanden, keine fremden Quellen (src), nur erlaubte externe Links, kein Skript."""
    tote, fremd, skripte, seiten = [], [], [], 0
    for f in sorted(ziel.rglob("*.html")):
        seiten += 1
        t = f.read_text(encoding="utf-8")
        if re.search(r"<script|<iframe|@import|url\(http", t, re.I):
            skripte.append(str(f.relative_to(ziel)))
        for m in re.finditer(r'(href|src)="([^"]+)"', t):
            art, u = m.group(1), m.group(2)
            if u.startswith(("http://", "https://", "mailto:", "//")):
                if art == "src" or (not u.startswith(ERLAUBT_EXTERN) and not u.startswith(DOMAIN)):
                    fremd.append(f"{f.relative_to(ziel)}: {u}")
                continue
            if f.name == "404.html" and u.startswith("/"):
                ziel_datei = ziel / u.lstrip("/")
            else:
                ziel_datei = (f.parent / u.split("#")[0])
            if ziel_datei.is_dir():
                ziel_datei = ziel_datei / "index.html"
            if not ziel_datei.exists():
                tote.append(f"{f.relative_to(ziel)}: {u}")
    css = (ziel / "style.css").read_text(encoding="utf-8") if (ziel / "style.css").exists() else ""
    if re.search(r"@import|url\(", css):
        fremd.append("style.css: externe Quelle")
    return {"ok": not (tote or fremd or skripte), "seiten": seiten, "tote_links": tote, "fremde_quellen": fremd, "skripte": skripte}


RECHT = ROOT / "strategie" / "website" / "recht.json"   # W3: Impressum/Datenschutz (CEO-frei, nicht im Git: Name/Anschrift)


def recht_laden(stand: str = "") -> dict:
    """W3: freigegebene Endfassung von Impressum und Datenschutz; „Stand“ = Datum der Veroeffentlichung."""
    if not RECHT.is_file():
        return {}
    from datetime import date
    d = json.loads(RECHT.read_text(encoding="utf-8"))
    tag = stand or date.today().strftime("%d.%m.%Y")
    out = {}
    for k in ("impressum", "datenschutz"):
        out[k] = [{"titel": b.get("titel", ""), "absaetze": [a.replace("<<Datum der Veröffentlichung>>", tag) for a in b["absaetze"]]}
                  for b in d.get(k) or []]
        if any("<<" in a for b in out[k] for a in b["absaetze"]):
            raise ValueError(f"{k}: offener Platzhalter in {RECHT}")
    return out


def inhalt_laden(pfad: Path | None, stand: str = "") -> tuple[dict, bool]:
    if pfad:
        return json.loads(Path(pfad).read_text(encoding="utf-8")), "website/inhalt.json" not in str(pfad)
    frei = HIER / "inhalt.json"
    if frei.exists():
        return json.loads(frei.read_text(encoding="utf-8")) | recht_laden(stand), False
    return json.loads((ROOT / "strategie" / "website" / "texte.json").read_text(encoding="utf-8")), True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Website hsvinside.de bauen")
    ap.add_argument("--inhalt", type=Path)
    ap.add_argument("--ziel", type=Path, default=HIER / "dist")
    ap.add_argument("--pruefen", action="store_true")
    ap.add_argument("--stand", default="", help="Datum fuer „Stand“ im Datenschutz (TT.MM.JJJJ), Standard heute")
    a = ap.parse_args(argv)
    i, entwurf = inhalt_laden(a.inhalt, a.stand)
    seiten = bauen(i, a.ziel, entwurf=entwurf)
    r = pruefen(a.ziel)
    print(f"{'Entwurf' if entwurf else 'Freigegeben'}: {len(seiten)} Seiten nach {a.ziel}")
    if a.pruefen or not r["ok"]:
        print(f"{'ok' if r['ok'] else 'FEHLER'}, {r['seiten']} Seiten, {len(r['tote_links'])} tote Links, "
              f"{len(r['fremde_quellen'])} fremde Quellen, {len(r['skripte'])} Skripte")
        for x in r["tote_links"] + r["fremde_quellen"] + r["skripte"]:
            print("  -", x)
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
