"""OFC_PORTAL MP6 Teil C / Website W4: Pruefung von aussen (CISO-Pruefliste, nur lesend).

Prueft die eigenen Adressen `https://mitglieder.hsvinside.de` und `https://hsvinside.de` (feste eigene Ziele, Teil der
MP6-Pruefliste; kein freier Webzugriff): Zertifikat (urllib prueft es), Weiterleitung http->https und www->ohne,
Sicherheits-Header, keine LUNA-OS-Pfade, keine Verzeichnislisten, Mitgliederbereich ohne Anmeldung gesperrt, alle
Website-Seiten erreichbar. Gibt eine Liste ok/FEHLER aus; aendert nichts, sendet keine Formulare.

Aufruf: `python3 scripts/ofc_aussenpruefung.py [--portal URL] [--website URL]`
"""
from __future__ import annotations

import argparse
import sys
import urllib.error
import urllib.request

PORTAL = "https://mitglieder.hsvinside.de"
WEBSITE = "https://hsvinside.de"
HEADER_PFLICHT = ("Content-Security-Policy", "X-Frame-Options", "Strict-Transport-Security", "X-Content-Type-Options",
                  "Referrer-Policy")
LUNA_PFADE = ("/api/ofc/uebersicht", "/static/app-v2.js", "/api/me", "/login.html")
SEITEN = ("/", "/ueber-uns/", "/mitgliedschaft/", "/karten/", "/satzung/", "/kontakt/", "/impressum/", "/datenschutz/",
          "/assets/HSVInside-Satzung.pdf")


class _KeinWeiter(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_OPENER = urllib.request.build_opener(_KeinWeiter)


def abruf(url: str) -> tuple[int, dict]:
    """-> (Status, Header) ohne Weiterleitungen zu folgen."""
    req = urllib.request.Request(url, headers={"User-Agent": "HSVInside-Pruefung/1.0"})
    try:
        with _OPENER.open(req, timeout=15) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}


def pruefen(portal: str = PORTAL, website: str = WEBSITE, *, hole=abruf) -> list[tuple[bool, str]]:
    out: list[tuple[bool, str]] = []

    def check(ok: bool, text: str):
        out.append((bool(ok), text))

    for name, basis in (("Mitgliederbereich", portal), ("Website", website)):
        try:
            code, h = hole(basis + "/")
        except Exception as exc:                                     # Zertifikat ungueltig, nicht erreichbar ...
            check(False, f"{name}: {basis}/ nicht erreichbar ({exc.__class__.__name__})")
            continue
        check(code == 200, f"{name}: Startseite {code}")
        for k in HEADER_PFLICHT:
            check(k.lower() in h, f"{name}: Header {k}")
        try:
            code, h = hole(basis.replace("https://", "http://", 1) + "/")
            if name == "Website":
                check(code in (301, 302, 307, 308) and h.get("location", "").startswith("https://"), f"{name}: http -> https ({code})")
            else:                   # Port 80 beantwortet die NAS (Let's Encrypt) -- dort steht nur eine Weiterleitungsseite
                check(code in (200, 301, 302, 307, 308, 404) and "set-cookie" not in h, f"{name}: http ohne Portal und ohne Cookie ({code})")
        except Exception as exc:
            check(False, f"{name}: http nicht pruefbar ({exc.__class__.__name__})")
    for p in LUNA_PFADE:
        try:
            code, _ = hole(portal + p)
            check(code == 404, f"Mitgliederbereich: kein LUNA-OS-Pfad {p} ({code})")
        except Exception as exc:
            check(False, f"Mitgliederbereich: {p} ({exc.__class__.__name__})")
    for p in ("/mein", "/mein/tickets"):
        code, h = hole(portal + p)
        check(code == 303 and h.get("location", "").endswith("/anmelden"), f"Mitgliederbereich: {p} ohne Anmeldung gesperrt ({code})")
    for p in SEITEN:
        code, _ = hole(website + p)
        check(code == 200, f"Website: {p} ({code})")
    code, _ = hole(website + "/assets/")
    check(code in (403, 404), f"Website: keine Verzeichnisliste /assets/ ({code})")
    try:
        code, h = hole(website.replace("https://", "https://www.", 1) + "/")
        check(code in (301, 308) and h.get("location", "").startswith(website), f"Website: www -> ohne www ({code})")
    except Exception as exc:
        check(False, f"Website: www nicht pruefbar ({exc.__class__.__name__})")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Pruefung von aussen (MP6/W4)")
    ap.add_argument("--portal", default=PORTAL)
    ap.add_argument("--website", default=WEBSITE)
    a = ap.parse_args(argv)
    erg = pruefen(a.portal.rstrip("/"), a.website.rstrip("/"))
    for ok, t in erg:
        print(("ok     " if ok else "FEHLER ") + t)
    fehler = sum(1 for ok, _ in erg if not ok)
    print(f"\n{len(erg) - fehler} ok, {fehler} Fehler")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
