# Roadmap: Website hsvinside.de (oeffentliche Seite des Fanclubs HSVInside)

- Status: in Umsetzung
- Stand: 2026-12-01
- Arbeitsbranch: `ai/hsvinside-website-roadmap`
- Basiscommit: `5d214c0`
- Naechster Schritt: **online seit 2026-12-02** (`https://hsvinside.de`, 19 Dateien per FTPS, SSL Let's Encrypt im KAS, Pruefung von aussen ok, Live-Test CEO ok); offen: Gesamtabnahme/Abschluss, spaeter W5 optional.
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur
  aktuellen Arbeit. Sie aktiviert keine Umsetzung automatisch. Go pro Etappe (`governance/roadmap-workflow.md`).
  Veroeffentlichung ist ein CEO-Tor (`AGENTS.md` 4): LUNA liefert nur Entwuerfe, online geht erst nach Freigabe.

## Auftrag (CEO 2026-12-01)

„Plane die Roadmap fuer hsvinside.de, aktuell gibt es keine Seite.“ Hintergrund: Der Mitgliederbereich
(`OFC_PORTAL_ROADMAP.md`) geht als `mitglieder.hsvinside.de` nach aussen (MP6); die Hauptdomain `hsvinside.de` liegt
beim CEO bei All-Inkl und soll eine eigene oeffentliche Website bekommen.

## Bestand (read-only geprueft, 2026-12-01)

- Domain `hsvinside.de` bei All-Inkl (Vertrag des CEO); **keine Website** (CEO). Im KAS (Screenshot CEO 2026-12-01):
  Ziel derzeit **Weiterleitung 301 auf `fanclub-shop.de`**, SSL-Schutz **aus**, Status aktiv -- wird beim Start auf
  „Webspace“ umgestellt (CEO: „das koennen wir zuruecksetzen“). Postfach `moin@hsvinside.de` laeuft
  ueber All-Inkl (`governance/allinkl_mail.py`, `HsvInsideMail`) -- DNS-Aenderungen duerfen die Mail-Eintraege (MX,
  SPF) nicht beruehren.
- Inhalte, die es schon gibt: Satzung F2 als Text und PDF im HSVInside-Layout (`core/ofc_satzung.py`, gilt seit
  30.11.2026), Logo (`fanclub/satzung/logo.png`, NAS), Mitgliedschaften und Beitraege (Satzung, `ofc_antrag.ARTEN`),
  Hinweise zu Karten (`core/ofc_bewerbung.HINWEISE`), Entwuerfe Impressum/Datenschutz (`strategie/ofc-portal/01`, `02`,
  Anschrift eingetragen 2026-12-01, Fachperson offen).
- Farben/Stil des Mitgliederbereichs: Blau `#004087`, Rot `#e2001a`, ohne fremde Schriften/Skripte (`ofc_portal/server.py`).
- Keine Entscheidung zu einer Website im Register (`docs/entscheidungs-register.md`, geprueft 2026-12-01).

## Architektur (Vorschlag)

```
hsvinside.de / www.hsvinside.de  ── All-Inkl-Webspace (statische Dateien, HTTPS mit All-Inkl-Zertifikat)
        │  Links „Mitglied werden“ / „Mitgliederbereich“
        ▼
mitglieder.hsvinside.de          ── NAS (ofc-portal, Reverse-Proxy, MP6)  -- bleibt wie geplant
```

- **Getrennt vom Heimnetz:** Die Website liegt bei All-Inkl, nicht auf der NAS. Kein zusaetzlicher Port, keine
  Mitgliederdaten, keine Datenbank, kein Login. An den Port-Plaenen (E27: Port 80 nur fuer `mitglieder.`) aendert sich
  nichts.
- **Statische Seiten** aus dem Repo: Vorlagen + Inhalte in `website/`, ein kleines Build-Skript (nur
  Standardbibliothek) erzeugt fertige HTML-Dateien in `website/dist/`. Kein CMS, also keine Plugins und keine
  Sicherheitsupdates noetig.
- **Datenschutz von Anfang an:** keine Cookies, kein Tracking, keine eingebundenen Dienste Dritter (Schriften, Karten,
  Videos, Social-Media-Knoepfe nur als einfache Links).
- **Ein Ort fuer Recht:** Impressum und Datenschutz liegen auf `hsvinside.de`; der Mitgliederbereich verlinkt dorthin
  (vereinfacht MP6, Teil A Punkt 3).

## Entscheidungen (CEO 2026-12-01: W-E1 bis W-E8 wie empfohlen, W-E3 geaendert)

| Nr | Frage | Entscheidung |
|---|---|---|
| W-E1 | Wo liegt die Website? | **All-Inkl-Webspace** (nicht auf der NAS, kein Port zu Hause). |
| W-E2 | Technik | **Statische Seiten aus dem Repo**, kein CMS. |
| W-E3 | Wie kommen die Dateien zu All-Inkl? | **LUNA laedt hoch** (CEO: „hochladen … machst du!“): eigener FTP-Zugang bei All-Inkl **nur fuer den Website-Ordner**, nur verschluesselt (FTPS), Zugangsdaten traegt der CEO selbst in die `.env` des MACO470 ein (nie im Chat, nie im Git); jede Veroeffentlichung erst nach Freigabe der Fassung durch den CEO (Trockenlauf zeigt, was sich aendert). Neue feste Schnittstelle -> CISO-Auflagen siehe W4. |
| W-E4 | Seiten | **Start, Ueber uns, Mitgliedschaft, Karten & Fahrten, Satzung, Kontakt, Impressum, Datenschutz.** |
| W-E5 | Fotos von Personen | **Keine Fotos** (CEO: Rest nicht online); spaeter nur mit Einverstaendnis. |
| W-E6 | Kontakt | **Mail an moin@hsvinside.de** und **Instagram @hsvinside** (einfacher Link, nichts eingebettet). |
| W-E7 | Start der Website | **Zusammen mit MP6.** |
| W-E8 | Texte und Logo im oeffentlichen Git | **Ja**; keine Fotos, keine Zugangsdaten. |
| W-E9 (CEO 2026-12-01) | Welche Angaben ueber den Fanclub? | **Gruendung 2014, Instagram @hsvinside.** Keine Vorstandsnamen, kein Treffpunkt/Stammtisch, keine Fotos auf den Inhaltsseiten. Ausnahme (Pflicht): Impressum und Datenschutz nennen den CEO als Vorstand mit Anschrift (§ 5 DDG, E11a). |

## Seiten (Entwurf des Aufbaus)

1. **Start:** Logo, ein Satz wer wir sind („Offizieller Fanclub des Hamburger SV aus Tangstedt, seit 2014 …“), drei Wege:
   Mitglied werden · Mitgliederbereich · Kontakt; kurz die Vorteile (Gemeinschaft, Karten ueber den OFC fuer Gold/Foerder).
2. **Ueber uns:** seit 2014, wofuer der Fanclub steht, Offizieller Fanclub des HSV (ohne Namen, ohne Treffpunkt, W-E9).
3. **Mitgliedschaft:** Standard (kostenfrei), Gold (40 € im Jahr), Foerder (ab 40,01 €), erster Beitrag anteilig,
   Hinweis zum begrenzten HSV-Kontingent (auswaerts kaum, keine Stehplaetze), Knopf „Mitglied werden“ ->
   `https://mitglieder.hsvinside.de`.
4. **Karten & Fahrten:** wie Kartenbewerbung ueber den Mitgliederbereich funktioniert (1 Karte je Person,
   Mitbestellen, Zahlung per PayPal mit Verwendungszweck, 7 Tage), Block 28B/28C.
5. **Satzung:** gueltige Fassung als PDF zum Herunterladen (aus LUNA, Ausgabestand im Text).
6. **Kontakt:** moin@hsvinside.de, Instagram @hsvinside (einfacher Link).
7. **Impressum** und **Datenschutz** (Website + Mitgliederbereich in einem Dokument), nach Freigabe (MP0).
- Ueberall: Fusszeile mit Impressum/Datenschutz, responsiv (Rechner, iPad, iPhone), Favicon, Vorschau-Bild fuer
  geteilte Links (Open Graph), `robots.txt`/`sitemap.xml`, Weiterleitung `www` -> ohne `www` und `http` -> `https`
  (per `.htaccess`, dazu Sicherheits-Header).

## Scope

- Statische Website fuer `hsvinside.de` mit den Seiten oben, Build-Skript, Vorschau, Pruefung auf Rechner/iPad/iPhone.
- Texte als Entwuerfe zur Freigabe (Oeffentlichkeit = CEO-Tor).
- Anleitung fuer das Hochladen und die Einrichtung bei All-Inkl (macht der CEO).
- Verlinkung mit dem Mitgliederbereich; Impressum/Datenschutz zentral.

## Nicht-Scope

- Kein CMS, kein Shop, kein Kontaktformular, keine Kommentare, kein Login auf `hsvinside.de` (das ist der
  Mitgliederbereich).
- Keine Mitgliederdaten, keine Ticket- oder Zahlungsdaten auf der Website.
- Kein Tracking, keine Werbung, keine eingebundenen Dienste Dritter.
- DNS, KAS, Fritz!Box, DSM: richtet der CEO ein; Claude Code aendert dort nichts.
- Automatisches Veroeffentlichen ohne Freigabe (auch spaeter nur nach Klick des CEO).

## Etappen

### W0: Inhalte und Entscheidungen

- Status: erledigt 2026-12-01 -- Texte vom CEO freigegeben („Texte frei“, Ueberschrift „Moin & Willkommen bei HSVInside“),
  uebernommen nach `website/inhalt.json`.

- Ziel: W-E1 bis W-E8 entschieden; Inhaltsfragen beantwortet; LUNA schreibt alle Seitentexte als Entwurf
  (`strategie/website/`, nicht im Git bis zur Freigabe).
- Gate: CEO gibt die Texte frei (einzeln oder gesammelt).
- Aufwand: klein (LUNA), CEO-Zeit fuer Antworten und Freigabe.

### W1: Grundgeruest und Design

- Status: umgesetzt 2026-12-01 (CEO-Go „Go fuer W0 bis W2“). `website/bauen.py` (nur Standardbibliothek): 8 Seiten +
  404, Stil HSVInside (Blau/Rot-Band, Logo), ohne JavaScript, ohne fremde Quellen; `.htaccess` (HTTPS/www-Weiterleitung,
  HSTS, CSP `default-src 'none'`, weitere Header), `robots.txt`/`sitemap.xml`; Entwurf mit Band „Entwurf“, `noindex` und
  `Disallow`; `--pruefen` (tote Links, fremde Quellen, Skripte). Ausgabe `website/dist/` nicht im Git. Tests
  `test_website.py` (4, Gegenproben rot). Sichtpruefung Rechner/iPhone 402 px.

- Ziel: `website/` mit Vorlagen, Stil (HSVInside-Blau/Rot, Logo), Build-Skript `website/bauen.py` -> `website/dist/`,
  Platzhaltertexte; `.htaccess` mit HTTPS-/www-Weiterleitung und Sicherheits-Headern.
- Gate: Tests (Build erzeugt alle Seiten, keine externen Adressen ausser erlaubten Links, alle internen Links
  gueltig, Header in `.htaccess`); Sichtpruefung Rechner/iPad 820 px/iPhone 402 px headless; Doku-Check gruen.
- Verifikation: `python3 website/bauen.py --pruefen` -> „ok, 8 Seiten, 0 tote Links, 0 fremde Quellen“.
- Risiko: gering (nichts online). Aufwand: klein bis mittel.

### W2: Inhalte einsetzen

- Status: Logo (Web-Groessen, Favicon, Vorschaubild) in `website/assets/`; Satzung F2 als PDF (aus LUNA, Ausgabestand
  30.11.2026) nur in `strategie/website/` (nicht im Git, nennt den Vorstand); CEO 2026-12-01: „Satzung darf online“ -> Download auf der Seite „Satzung“;
  Handy-Ansicht ueberarbeitet (Menue zum Aufklappen ohne JavaScript, kompakte Schrift, volle Knoepfe; CEO-Hinweis); Texte eingesetzt als Entwurf -- nach Freigabe als `website/inhalt.json`.

- Ziel: freigegebene Texte, Satzung-PDF (aus LUNA, gueltige Fassung), Logo, ggf. Fotos (W-E5), Vorschau-Bild.
- Gate: Sichtabnahme durch den CEO (Vorschau-Datei/ZIP), Rechtschreibung, alle Links.
- Aufwand: klein.

### W3: Impressum und Datenschutz

- Status: umgesetzt 2026-12-01 (CEO-Go). Endfassung (vom CEO freigegeben, E11b) aus `strategie/website/recht.json` (nicht im
  Git: Name/Anschrift); `bauen.py --stand TT.MM.JJJJ` setzt das Datum, offene Platzhalter brechen den Bau ab. Gilt auch
  fuer den Mitgliederbereich (Portal verlinkt dorthin).

- Ziel: ein Impressum und eine Datenschutzerklaerung fuer Website **und** Mitgliederbereich (Entwuerfe aus
  `strategie/ofc-portal/01`, `02`, ergaenzt um die Website: Server-Protokolle bei All-Inkl, keine Cookies).
- Gate: Freigabe durch die Fachperson bzw. den CEO (MP0). Ohne Freigabe kein Start.
- Abhaengig von: MP0.

### W4: Hochladen durch LUNA und Veroeffentlichen (W-E3)

- Stand 2026-12-01: FTP-Benutzer vom CEO angelegt (nur Ordner `/hsvinside.de/`), Zugang in der MACO470-`.env`;
  `website/hochladen.py` gebaut (FTPS, Trockenlauf Standard, Pruefsummen-Liste `.luna-stand.json`, `--freigegeben`,
  Loeschen nur mit `--aufraeumen`, Protokoll `strategie/website/hochladen.jsonl`); Verbindungstest ok. Im Ordner lag
  eine alte Website (2019/2020, 178 Dateien in 63 Ordnern, u. a. `form-data`) -- auf CEO-Anweisung („alles alte …
  loeschen, damit wir bei 0 anfangen“) vollstaendig geloescht, Ordner leer. Trockenlauf: 19 Dateien neu. Hochladen
  erst am Starttag nach CEO-Freigabe. Tests `test_website_hochladen.py`.

- Ziel: (1) Anleitung fuer den CEO im KAS: eigenen **FTP-Benutzer nur fuer den Website-Ordner** anlegen, Zugangsdaten
  selbst in die `.env` des MACO470 eintragen (`HSVINSIDE_FTP_HOST`, `HSVINSIDE_FTP_USER`, `HSVINSIDE_FTP_PASSWORT`,
  `HSVINSIDE_FTP_ORDNER`); (2) `deploy/website.sh` bzw. `website/hochladen.py` (nur Standardbibliothek, `ftplib.FTP_TLS`,
  nur verschluesselt): Trockenlauf listet neue/geaenderte/ueberfluessige Dateien, Hochladen erst mit `--freigegeben`
  (nach CEO-Freigabe der Fassung), nie ausserhalb des Ordners, loescht nichts ausser mit eigener Bestaetigung;
  (3) beim Start stellt der CEO im KAS das Ziel von „Weiterleitung auf fanclub-shop.de“ auf **Webspace** (Ordner des
  FTP-Benutzers) und schaltet **SSL (Let's Encrypt)** ein, ebenso fuer `www`.
- CISO-Auflagen (neue feste Schnittstelle, `AGENTS.md` 5.7): nur FTPS, eigener Benutzer nur fuer den Website-Ordner,
  Zugang nur in der `.env` des MACO470 (nicht auf der NAS, nicht im Git), jeder Upload protokolliert (Dateien, Zeit,
  ohne Inhalte), Abschalten durch Loeschen des FTP-Benutzers im KAS; Eintrag in `docs/datenfluesse.md`,
  `governance/zugriffs-policy.md` und in die Liste fester Schnittstellen (`orchestrator/tests/test_netz_wache.py`).
- Gate: Trockenlauf vorab gezeigt; nach dem Hochladen `https://hsvinside.de` mit gueltigem Zertifikat, `http://` und
  `www.` leiten weiter, Header gesetzt, alle Seiten erreichbar (Pruefung ueber den Netz-Agenten, nur lesend); Mail an
  moin@ funktioniert weiter (Testmail hin und zurueck).
- Rueckweg: vorige Fassung erneut hochladen; im Notfall Domain-Ziel im KAS wieder auf Weiterleitung stellen; FTP-Benutzer
  loeschen beendet den Zugang sofort.
- Abhaengig von: W2, W3; Termin nach W-E7 (mit MP6).

### W5: Aktualisieren per Knopf in LUNA-OS (spaeter, optional)

- Ziel: Knopf „Website aktualisieren“ in LUNA-OS (zeigt den Trockenlauf, laedt nach Klick); neue Satzungsfassung ->
  Hinweis, die Website zu aktualisieren. Voraussetzung: W4 laeuft stabil. Eigene CEO-Freigabe, weil der Zugang dann
  auch auf der NAS liegen muesste.

## Antworten des CEO (2026-12-01)

1. Gruendung **2014**. 2. Vorstand: **keine Namen** auf den Inhaltsseiten. 3. Treffpunkt/Aktionen: **nicht online**.
4. Social Media: **Instagram @hsvinside**. 5. Fotos: **keine**. 6. Domain vorhanden, derzeit Weiterleitung auf
`fanclub-shop.de`, wird beim Start auf Webspace umgestellt. Offen: Webspace im Vertrag enthalten? (sieht LUNA beim
Anlegen des FTP-Benutzers bzw. der CEO im KAS; kostenpflichtig -> CEO-Tor).

## Reihenfolge, Aufwand, Kosten

W0 -> W1 -> W2 -> W3 (wartet auf MP0) -> W4 (FTP-Zugang + Start zusammen mit MP6, W-E7) -> W5 optional. W1 und W2 koennen sofort
nach W0 gebaut werden, unabhaengig von MP0. Aufwand gesamt grob 1-2 Arbeitstage (ohne W5). Kosten voraussichtlich 0 €
(Webspace und Zertifikat im All-Inkl-Vertrag); kostenpflichtig -> CEO-Tor.

## Dokumentationspflichten

`projekt_changelog.md`, Etappen-Status hier, `ROADMAP.md`, `docs/entscheidungs-register.md` (W-E1 bis W-E8),
`docs/datenfluesse.md` (Hochladen zu All-Inkl, Live-Pruefung ueber den Netz-Agenten), `governance/zugriffs-policy.md`
(W4: FTP-Zugang), `docs/bekannte-fehler.md` (Test-Baseline), `AGENTS.md` Abschnitt 7 (Ordner `website/`),
`OFC_PORTAL_ROADMAP.md` (MP6: Impressum/Datenschutz zentral auf hsvinside.de).

## Definition of Done

`https://hsvinside.de` ist mit freigegebenen Texten, Impressum und Datenschutz online, verlinkt den Mitgliederbereich,
setzt keine Cookies und laedt nichts von fremden Servern; der CEO hat auf Rechner, iPad und iPhone abgenommen; Status
„abgeschlossen“ traegt Claude Code ein.
