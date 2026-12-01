# Roadmap: Website hsvinside.de (oeffentliche Seite des Fanclubs HSVInside)

- Status: geplant
- Stand: 2026-12-01
- Arbeitsbranch: `ai/hsvinside-website-roadmap`
- Basiscommit: `5d214c0`
- Naechster Schritt: CEO beantwortet W-E1 bis W-E8 und die Inhaltsfragen (Abschnitt „Was LUNA vom CEO braucht“);
  danach Go fuer W1.
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur
  aktuellen Arbeit. Sie aktiviert keine Umsetzung automatisch. Go pro Etappe (`governance/roadmap-workflow.md`).
  Veroeffentlichung ist ein CEO-Tor (`AGENTS.md` 4): LUNA liefert nur Entwuerfe, online geht erst nach Freigabe.

## Auftrag (CEO 2026-12-01)

„Plane die Roadmap fuer hsvinside.de, aktuell gibt es keine Seite.“ Hintergrund: Der Mitgliederbereich
(`OFC_PORTAL_ROADMAP.md`) geht als `mitglieder.hsvinside.de` nach aussen (MP6); die Hauptdomain `hsvinside.de` liegt
beim CEO bei All-Inkl und soll eine eigene oeffentliche Website bekommen.

## Bestand (read-only geprueft, 2026-12-01)

- Domain `hsvinside.de` bei All-Inkl (Vertrag des CEO); **keine Website** (CEO). Postfach `moin@hsvinside.de` laeuft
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

## Entscheidungen (CEO) -- Empfehlung jeweils fett

| Nr | Frage | Empfehlung |
|---|---|---|
| W-E1 | Wo liegt die Website? | **All-Inkl-Webspace** (im Vertrag enthalten, eigenes Zertifikat, kein Port zu Hause). Alternative NAS: unnoetiges Risiko im Heimnetz. |
| W-E2 | Technik | **Statische Seiten aus dem Repo** (schnell, sicher, kostenlos). Alternative WordPress: Updates, Plugins, Angriffsflaeche, Pflegeaufwand. |
| W-E3 | Wie kommen die Dateien zu All-Inkl? | **Am Anfang laedst du sie hoch** (ZIP ueber den Dateimanager im KAS, Anleitung von LUNA). Spaeter optional ein eigener FTP-Zugang nur fuer den Website-Ordner, damit LUNA per Knopf aktualisiert (neuer Zugang = CEO-Tor, CISO). |
| W-E4 | Seiten | **Start, Ueber uns, Mitgliedschaft, Karten & Fahrten, Satzung, Kontakt, Impressum, Datenschutz** (Details unten). Spaeter moeglich: Termine/Spieltage, Galerie. |
| W-E5 | Fotos von Personen | **Nur mit Einverstaendnis der abgebildeten Personen** (Recht am eigenen Bild); Gruppenfotos aus dem Stadion ohne erkennbare Einzelne gehen eher. Fotos liegen nur auf der NAS, nicht im oeffentlichen Git. |
| W-E6 | Kontakt | **Nur per Mail an moin@hsvinside.de** (kein Kontaktformular, also kein Server-Code und keine Daten auf dem Webspace). Ob fuer das Impressum ein zweiter schneller Kontaktweg (z. B. Telefon) noetig ist, klaert die Fachperson. |
| W-E7 | Start der Website | **Zusammen mit MP6** (ein Termin: Website + Mitgliederbereich + Mail an alle Mitglieder). Alternative: Website vorher mit „Mitglied werden per Mail“ -- dann zwei Umstellungen. |
| W-E8 | Texte und Logo im oeffentlichen Git | **Ja** -- alles davon wird ohnehin veroeffentlicht. Nicht ins Git: Fotos von Personen, Zugangsdaten. |

## Seiten (Entwurf des Aufbaus)

1. **Start:** Logo, ein Satz wer wir sind („Offizieller Fanclub des Hamburger SV aus Tangstedt …“), drei Wege:
   Mitglied werden · Mitgliederbereich · Kontakt; kurz die Vorteile (Gemeinschaft, Karten ueber den OFC fuer Gold/Foerder).
2. **Ueber uns:** Geschichte (Gruendung), Vorstand, wofuer der Fanclub steht, Stammtisch/Treffpunkt (falls gewuenscht).
3. **Mitgliedschaft:** Standard (kostenfrei), Gold (40 € im Jahr), Foerder (ab 40,01 €), erster Beitrag anteilig,
   Hinweis zum begrenzten HSV-Kontingent (auswaerts kaum, keine Stehplaetze), Knopf „Mitglied werden“ ->
   `https://mitglieder.hsvinside.de`.
4. **Karten & Fahrten:** wie Kartenbewerbung ueber den Mitgliederbereich funktioniert (1 Karte je Person,
   Mitbestellen, Zahlung per PayPal mit Verwendungszweck, 7 Tage), Block 28B/28C.
5. **Satzung:** gueltige Fassung als PDF zum Herunterladen (aus LUNA, Ausgabestand im Text).
6. **Kontakt:** moin@hsvinside.de, Social-Media-Kanaele des Fanclubs als einfache Links (falls vorhanden).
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

- Ziel: W-E1 bis W-E8 entschieden; Inhaltsfragen beantwortet; LUNA schreibt alle Seitentexte als Entwurf
  (`strategie/website/`, nicht im Git bis zur Freigabe).
- Gate: CEO gibt die Texte frei (einzeln oder gesammelt).
- Aufwand: klein (LUNA), CEO-Zeit fuer Antworten und Freigabe.

### W1: Grundgeruest und Design

- Ziel: `website/` mit Vorlagen, Stil (HSVInside-Blau/Rot, Logo), Build-Skript `website/bauen.py` -> `website/dist/`,
  Platzhaltertexte; `.htaccess` mit HTTPS-/www-Weiterleitung und Sicherheits-Headern.
- Gate: Tests (Build erzeugt alle Seiten, keine externen Adressen ausser erlaubten Links, alle internen Links
  gueltig, Header in `.htaccess`); Sichtpruefung Rechner/iPad 820 px/iPhone 402 px headless; Doku-Check gruen.
- Verifikation: `python3 website/bauen.py --pruefen` -> „ok, 8 Seiten, 0 tote Links, 0 fremde Quellen“.
- Risiko: gering (nichts online). Aufwand: klein bis mittel.

### W2: Inhalte einsetzen

- Ziel: freigegebene Texte, Satzung-PDF (aus LUNA, gueltige Fassung), Logo, ggf. Fotos (W-E5), Vorschau-Bild.
- Gate: Sichtabnahme durch den CEO (Vorschau-Datei/ZIP), Rechtschreibung, alle Links.
- Aufwand: klein.

### W3: Impressum und Datenschutz

- Ziel: ein Impressum und eine Datenschutzerklaerung fuer Website **und** Mitgliederbereich (Entwuerfe aus
  `strategie/ofc-portal/01`, `02`, ergaenzt um die Website: Server-Protokolle bei All-Inkl, keine Cookies).
- Gate: Freigabe durch die Fachperson bzw. den CEO (MP0). Ohne Freigabe kein Start.
- Abhaengig von: MP0.

### W4: Veroeffentlichen

- Ziel: Anleitung fuer den CEO (KAS: Webspace-Ordner fuer `hsvinside.de` und `www`, Let's-Encrypt-Zertifikat im
  KAS einschalten, ZIP hochladen und entpacken); danach Pruefung von aussen.
- Gate: `https://hsvinside.de` zeigt die Startseite mit gueltigem Zertifikat; `http://` und `www.` leiten weiter;
  Header gesetzt; alle Seiten erreichbar; Mail an moin@ funktioniert weiter (Testmail hin und zurueck).
- Verifikation: Pruefskript `website/bauen.py --live` ueber den Netz-Agenten (nur lesend) + Testmail.
- Rueckweg: Ordner im KAS leeren bzw. alte Fassung wieder hochladen; Mail bleibt unberuehrt.
- Abhaengig von: W2, W3; Termin nach W-E7 (mit MP6).

### W5 (optional): Aktualisieren per Knopf

- Ziel: eigener FTP-Zugang bei All-Inkl nur fuer den Website-Ordner (CEO legt ihn an, Zugang nur in der `.env` des
  MACO470, CISO-Freigabe), `deploy/website.sh` mit Trockenlauf; LUNA-OS-Knopf „Website aktualisieren“ (zeigt, was
  sich aendert, laedt erst nach Klick hoch). Satzung aktualisiert sich dann mit einer neuen Fassung.
- Gate: Trockenlauf zeigt nur geaenderte Dateien; Hochladen nur nach Bestaetigung; Rueckweg alte Fassung.
- Risiko: Zugang zum Webspace -> eigener, eng begrenzter Zugang, abschaltbar. Aufwand: klein bis mittel.

## Was LUNA vom CEO braucht (Inhalte)

1. Gruendungsjahr und eine kurze Geschichte des Fanclubs (2-3 Saetze reichen, LUNA formuliert).
2. Wer soll als Vorstand genannt werden (nur du oder weitere Personen, mit deren Einverstaendnis)?
3. Gibt es einen Treffpunkt/Stammtisch, gemeinsame Fahrten, feste Aktionen, die genannt werden sollen?
4. Social-Media-Kanaele des Fanclubs (Instagram, Facebook …) fuer die Kontaktseite?
5. Fotos (falls gewuenscht) -- mit Einverstaendnis der Abgebildeten (W-E5).
6. Ist im All-Inkl-Vertrag Webspace fuer `hsvinside.de` enthalten (im KAS unter „Domain“ sichtbar)? Kosten: im
   bestehenden Vertrag voraussichtlich 0 €; falls nicht enthalten -> CEO-Tor mit Kostenvoranschlag.

## Reihenfolge, Aufwand, Kosten

W0 -> W1 -> W2 -> W3 (wartet auf MP0) -> W4 (Start zusammen mit MP6, W-E7) -> W5 optional. W1 und W2 koennen sofort
nach W0 gebaut werden, unabhaengig von MP0. Aufwand gesamt grob 1-2 Arbeitstage (ohne W5). Kosten voraussichtlich 0 €
(Webspace und Zertifikat im All-Inkl-Vertrag); kostenpflichtig -> CEO-Tor.

## Dokumentationspflichten

`projekt_changelog.md`, Etappen-Status hier, `ROADMAP.md`, `docs/entscheidungs-register.md` (W-E1 bis W-E8),
`docs/datenfluesse.md` (Hochladen zu All-Inkl, Live-Pruefung ueber den Netz-Agenten), `governance/zugriffs-policy.md`
(nur bei W5: FTP-Zugang), `docs/bekannte-fehler.md` (Test-Baseline), `AGENTS.md` Abschnitt 7 (Ordner `website/`),
`OFC_PORTAL_ROADMAP.md` (MP6: Impressum/Datenschutz zentral auf hsvinside.de).

## Definition of Done

`https://hsvinside.de` ist mit freigegebenen Texten, Impressum und Datenschutz online, verlinkt den Mitgliederbereich,
setzt keine Cookies und laedt nichts von fremden Servern; der CEO hat auf Rechner, iPad und iPhone abgenommen; Status
„abgeschlossen“ traegt Claude Code ein.
