# Roadmap: Firmenseite neu gestalten (Kopf, Kennzahlen, Reiter, Zeitachse)

- Status: in Umsetzung
- Stand: 2026-12-04
- Arbeitsbranch: `ai/plan-firmenseite` (Plan); Umsetzung je Etappe auf eigenem `ai/`-Branch
- Basiscommit: `21601cf`
- Naechster Schritt: F2-F5 mergen und deployen (CEO-Go), live pruefen (Kennzahlen, Als Naechstes, Zeitachse je ein Kunde und ein Lieferant), dann CEO-Sichtabnahme am Rechner und iPhone.
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur
  aktuellen Arbeit. Sie aktiviert keine Umsetzung automatisch.

## Auftrag (CEO, 2026-12-04)

Nach der Sichtabnahme der ganzseitigen Firmenseite: „Mache dir mal Gedanken, wie man die Seite besser und
uebersichtlicher gestalten kann. Zeig mir erst Beispiele, bevor du baust.“ Drei Entwuerfe vorgelegt (A Kopf + Kennzahlen +
Reiter, B Kacheln, C Zeitachse; Bilder und HTML in `strategie/entwuerfe/firmenseite/`, nicht im Git). CEO-Wahl:
**„A mit Zeitachse von C als Verlauf, Roadmap anlegen“.**

## Ist-Stand (Analyse 2026-12-04, read-only)

- **Aufbau heute** (`orchestrator/channels/web/static/app-v2.js`, `kundeDetail`): ganzseitig, ab 1100 px zwei Spalten
  (`.v2-kd`). Links To-dos, Projekte (U6), Belege & Zahlungen, Unterlagen (U1/U2), Akte, Gespraechsleitfaden,
  Kundenordner; rechts Ansprechpartner, „+ Angebot“, Stammdaten (Formular), Collab, Verlauf (Feldaenderungen).
- **Befunde aus der Sichtpruefung** (Screenshots 1440/820/402 px, `strategie/entwuerfe/firmenseite/`):
  1. Das Stammdaten-Formular ist immer offen (ueber 20 Felder) und nimmt die meiste Flaeche ein.
  2. Oben fehlt eine Zusammenfassung (Umsatz, offen, laufende Projekte, letzter Kontakt).
  3. Unterlagen und Akte zeigen dieselben Dateien doppelt (einzeln und in der Mail).
  4. Leere Bereiche (Leitfaden, Kundenordner, Collab) belegen ganze Bloecke.
  5. Faellige Rechnungen, Nachfass-Termine und To-dos der Firma stehen verstreut.
  6. Der „Verlauf“ zeigt nur Stammdaten-Aenderungen, nicht was mit der Firma passiert ist.
- **Vorhandene Datenquellen** (nur lesend, keine neue Speicherung noetig):
  - `GET /api/crm/kunden/<nr>`: Firma, Ansprechpartner, To-dos, `buchungen` (`_firma_buchungen`: Belege, Einnahmen/
    Ausgaben je Jahr aus dem Journal, erkannte Abos), Verlauf der Feldaenderungen.
  - `GET /api/crm/kunden/<nr>/projekte` (U6), `/unterlagen` (U1/U2), `/akte` (Mails, Uploads, Lieferungen, Kampagnen).
  - Hash-Kette `buchhaltung/log.jsonl`: Angebote, Auftraege, Rechnungen (inkl. Zahlungen `rechnung_bezahlt`),
    Mahnungen, Eingangsbelege, Akten-Ereignisse -- Grundlage fuer Kennzahlen und Zeitachse.
- **Umfang (NAS-Log, 2026-12-04):** 50 Firmen (32 Lieferanten, 16 Kunden, 2 Partner), 81 Akten-Dokumente bei 17 Firmen
  (meiste: L-00031 mit 17, K-00016 mit 16, K-00021 mit 10), 2835 Ereignisse in der Kette.
- **Register/Fehler:** `docs/entscheidungs-register.md` -- „Firmenseite ganzseitig“ (2026-12-04) bleibt gueltig; Belege
  ganzseitig (2026-09-28). Keine offenen Fehler zur Firmenseite in `docs/bekannte-fehler.md`.

## Ziel (Soll-Bild, Entwurf A + Zeitachse aus C)

```
┌ Kopf: Name · Typ · Nummer · Ort · Hauptkontakt        [Mail schreiben] [+ Angebot] [Vorstellung] [Leitfaden] […] ┐
├ Kennzahlen (4): Kunde: Umsatz Jahr · Offen · Laufende Projekte · Letzter Kontakt                                  │
│                 Lieferant: Ausgaben Jahr · Zu zahlen · Belege Jahr · Letzter Kontakt                              │
├ Reiter: Uebersicht | Projekte | Dokumente | Mails | Kontakt & Stammdaten | Verlauf                                │
└ Uebersicht: links laufende Projekte (Kette) + neueste Dokumente; rechts Als Naechstes, Ansprechpartner, Stammdaten │
```

- Rechner ab 1100 px zweispaltig in der Uebersicht, iPad/iPhone einspaltig; Reiter am iPhone seitlich wischbar.
- Leere Bereiche werden ausgeblendet; Leitfaden und Kundenordner sind als Knopf im Kopf bzw. im passenden Reiter
  erreichbar.

## Scope / Nicht-Scope

- **Scope:** Darstellung der Firmenseite in LUNA-OS V2 (`app-v2.js`, `style-v2.css`), neue **nur lesende** Endpunkte fuer
  Kennzahlen und Zeitachse, Tests, Doku.
- **Nicht-Scope:** keine neuen Speicher oder Ereignisse, keine Aenderung an Stammdaten-Feldern, Belegen, Buchungen oder an
  den Beleg-Detailseiten; keine KI; kein Telegram-Bot-Code; keine Live-Daten-Aenderung; `.env`/Zugriffe; alle CEO-Tor-
  Kategorien. U3 der Unterlagen-Roadmap (Korrektur/Nachholen) bleibt dort.

## Etappen

### Etappe F1: Kopf mit Kennzahlen und Knoepfen

- Status: umgesetzt 2026-12-04 (`ai/firmenseite-f1`): Kopfkarte (Name, Typ, Nummer, Ort, Hauptkontakt; Knoepfe Mail, + Angebot, Vorstellung, Leitfaden, „…“ mit Dokument hochladen/Kundenordner -- springen bis F2 zum Bereich), vier Kennzahlen aus `GET /api/crm/kunden/<nr>/kennzahlen` (`core/firma_kennzahlen.py`). Offen zaehlt wie Finanzen (Status offen, keine Stornorechnung, auch Teilrechnungen mit Folgerechnung). Laufende Projekte nach Stand: wartet auf Zahlung / geliefert ohne Rechnung / in Arbeit / Angebot offen. Dry-Run ueber alle 50 Firmen: keine negativen Werte, ~3 ms je Firma. Headless 1440/820/402 px ohne seitliches Scrollen.
- Ziel / Scope: Kopfkarte mit Name, Typ-Abzeichen, Nummer, Ort, Hauptkontakt und den Knoepfen Mail schreiben, + Angebot,
  Vorstellung, Leitfaden, „…“ (Dokument hochladen, Kundenordner, Recherche). Darunter vier Kennzahlen aus neuem Endpunkt
  `GET /api/crm/kunden/<nr>/kennzahlen` (nur lesend): Kunde/Partner = Umsatz laufendes Jahr (Journal, Einnahmen), Offen
  (offene Rechnungen + aeltestes Faelligkeitsdatum), laufende Projekte (aus U6), letzter Kontakt (neuestes Akten-Datum);
  Lieferant = Ausgaben laufendes Jahr, zu zahlen (offene Eingangsbelege), Belege im Jahr, letzter Kontakt. Geldwerte nur
  mit Recht `rechnungen` bzw. `belege`, sonst ausgeblendet.
- Gate: Test-Gate, Doku-Check; Tests je Firmentyp (Kunde, Lieferant), Rechte, alte Firmennummern; Gegenproben; Headless
  1440/820/402 px ohne seitliches Scrollen.
- Verifikation: `GET /api/crm/kunden/K-00016/kennzahlen` -> erwartet: offen = Summe der offenen Rechnungen von K-00016
  laut `GET /api/finanzen/rechnungen` (gleicher Wert), laufende Projekte = Anzahl Vorgaenge ohne Abschluss aus
  `/projekte`; fuer einen Lieferanten (z. B. L-00031) Ausgaben = Summe `je_jahr` aus `/api/crm/kunden/L-00031`.
- Dry-Run: Kennzahlen aller 50 Firmen gegen das NAS-Log berechnen (nur lesen) und Auffaelligkeiten (negative Werte, fehlende
  Firma) vor dem Merge pruefen.
- Risiko / Rueckweg: falsche Summe -> Werte kommen aus denselben Quellen wie Finanzen/Journal, Test gegen diese; reine
  Anzeige, Rueckweg per Git-Revert.
- Abhaengig von / Aufwand / Risiko: – / mittel / niedrig.

### Etappe F2: Reiter und Uebersicht

- Status: umgesetzt 2026-12-04 (`ai/firmenseite-f2-f5`): Reiter Uebersicht/Projekte (Lieferant: Belege & Zahlungen)/Dokumente/Mails/Kontakt & Stammdaten/Verlauf mit Anzahlen, je Browser gemerkt; Uebersicht mit laufenden Projekten (farbige Kette), 5 neuesten Dokumenten, „Als Naechstes“ (`firma_kennzahlen.naechstes`: ueberfaellige Rechnungen, Angebote nachfassen ohne Auftrag, gelieferte Auftraege ohne Rechnung, offene Eingangsbelege + To-dos), Ansprechpartner und Stammdaten kompakt. Suchtreffer „Unterlagen“ oeffnen den Reiter Dokumente. Dry-Run NAS: K-00009 RG-11052026 ueberfaellig, K-00016 RE-2026-0003 ueberfaellig, K-00001 AB-2026-0004 abrechnen.
- Ziel / Scope: Reiter Uebersicht · Projekte · Dokumente · Mails · Kontakt & Stammdaten · Verlauf (Anzahlen im Reiter).
  Uebersicht: links laufende Projekte als Schritt-Kette (Angebot -> Auftrag -> Rechnung, offene Schritte blass) und die
  5 neuesten Dokumente; rechts „Als Naechstes“ (offene To-dos der Firma, ueberfaellige Rechnungen, Nachfass-Termine
  versendeter Angebote), Ansprechpartner kompakt, Stammdaten kompakt (nur lesend). Reiter „Projekte“ zeigt alle
  Vorgaenge (U6) und den Gespraechsleitfaden; fuer Lieferanten heisst er „Belege & Zahlungen“. Letzter Reiter je Browser
  gemerkt (localStorage, nur Komfort); Suchtreffer aus „Unterlagen“ (U5) oeffnen direkt den Reiter Dokumente.
- Gate: Test-Gate; Tests fuer „Als Naechstes“ (Reihenfolge, nur diese Firma); Gegenproben; Headless 1440/820/402 px;
  CEO-Sichtabnahme.
- Verifikation: K-00009 (Kiez Alm) -> „Als Naechstes“ zeigt RG-11052026 als ueberfaellig; K-00021 (Alta Seta, Lieferant)
  -> Reiter heisst „Belege & Zahlungen“, Uebersicht ohne Projekte-Block.
- Risiko / Rueckweg: gewohnte Bereiche „verschwinden“ hinter Reitern -> Anzahlen im Reiter, Uebersicht zeigt das Wichtigste;
  Rueckweg per Git-Revert.
- Abhaengig von / Aufwand / Risiko: F1 / mittel / niedrig.

### Etappe F3: Dokumente und Mails getrennt

- Status: umgesetzt 2026-12-04 (`ai/firmenseite-f2-f5`): Reiter Mails nur Mails (Anhaenge als Zahl mit Sprung zu Dokumente, Original .eml), Dokumente = Unterlagen + Hochladen + Kundenordner; Lieferungen und Kampagnen stehen bei den Projekten (logischer als bei den Mails).
- Ziel / Scope: Reiter „Dokumente“ = Unterlagen (Erhalten/Gesendet, nach Art; U1/U2) plus Hochladen und Kundenordner;
  Reiter „Mails“ = die Mails der Akte (ohne die einzelnen Anhaenge noch einmal aufzulisten, Hinweis „3 Anhaenge“ mit
  Sprung in Dokumente), Lieferungen und Kampagnen. Damit stehen Dateien nicht mehr doppelt.
- Gate: Test-Gate; Sichtpruefung; jede Datei der Akte ist in genau einem Reiter als Datei erreichbar.
- Verifikation: K-00021 -> Dokumente 9 Dateien, Mails 10 Eintraege, keine Datei zweimal als Datei-Link.
- Risiko / Rueckweg: reine Anzeige.
- Abhaengig von / Aufwand / Risiko: F2 / klein / niedrig.

### Etappe F4: Kontakt & Stammdaten nur lesend, Bearbeiten auf Knopfdruck

- Status: umgesetzt 2026-12-04 (`ai/firmenseite-f2-f5`): Stammdaten als Lese-Ansicht (gefuellte Felder, leere als Hinweis), „Bearbeiten“ oeffnet das bisherige Formular (gleicher Speichern-Weg, Abbrechen laedt neu, ungespeicherte Aenderungen fragen beim Schliessen nach); „Fehlende Daten suchen“ und „Stammdaten bearbeiten“ auch im „…“-Menue; Collab nur, wenn verknuepft.
- Ziel / Scope: Reiter „Kontakt & Stammdaten“: Ansprechpartner (mit Mail/Verlauf/Bearbeiten wie heute), Stammdaten als
  Lese-Ansicht; „Bearbeiten“ oeffnet das bestehende Formular (gleiche Felder, gleicher Speichern-Weg `kunde-speichern`),
  „Abbrechen“ schliesst es ohne Speichern; Recherche-Vorschlaege und fehlende Felder bleiben sichtbar; Collab nur, wenn
  verknuepft.
- Gate: Test-Gate (bestehende Kunden-Tests gruen); Sichtpruefung; Speichern aendert dieselben Felder wie bisher.
- Verifikation: Stammdaten einer Testfirma ueber den Knopf aendern -> `GET /api/crm/kunden/<nr>` liefert den neuen Wert;
  ungespeicherte Aenderung + Schliessen fragt nach (wie heute im Angebots-Editor).
- Risiko / Rueckweg: Formular versteckt -> Knopf gut sichtbar, fehlende Pflichtangaben als Hinweis in der Uebersicht.
- Abhaengig von / Aufwand / Risiko: F2 / klein / niedrig.

### Etappe F5: Verlauf als Zeitachse

- Status: umgesetzt 2026-12-04 (`ai/firmenseite-f2-f5`): `core/zeitachse.py`, `GET /api/crm/kunden/<nr>/zeitachse?gruppe=&ab=` (50 je Seite); nach Monaten, Filter mit Anzahlen, jeder Eintrag oeffnet sein Ziel. Dry-Run NAS: ~4 ms je Firma, meiste Eintraege K-00007 (61).
- Ziel / Scope: Reiter „Verlauf“ = alles mit der Firma auf einer Zeitachse, nach Monaten gruppiert, neueste oben:
  Mails und Uploads der Akte, Dokumente (zu einer Mail zusammengefasst), Angebote (angelegt/versendet/angenommen/
  abgelehnt), Auftraege, Rechnungen (festgeschrieben/versendet), Zahlungen, Mahnungen, bei Lieferanten Eingangsbelege,
  Stammdaten-Aenderungen. Filter: Alles · Projekte & Belege · Dokumente · Mails · Zahlungen · Stammdaten. Neuer Endpunkt
  `GET /api/crm/kunden/<nr>/zeitachse` (nur lesend, Teile je Nutzerrecht, Seitenweise 50 Eintraege). Jeder Eintrag
  oeffnet sein Ziel (Beleg, Datei, Mail).
- Gate: Test-Gate; Tests fuer Reihenfolge, Filter, Rechte, alte Firmennummern, Zusammenfassung mehrerer Anhaenge;
  Gegenproben; Headless; CEO-Sichtabnahme.
- Verifikation: K-00001 -> Zeitachse enthaelt in dieser Reihenfolge ZE-2026-0001 (27.10.), RE-2026-0001 bezahlt,
  RE-2026-0001 versendet, AB-2026-0001, AN-2026-0001 angenommen/versendet; Filter „Zahlungen“ zeigt nur die Zahlung.
- Dry-Run: Zeitachse aller Firmen gegen das NAS-Log berechnen (nur lesen), Anzahl Eintraege je Firma und Laufzeit messen
  (Ziel < 0,5 s je Abruf ueber den externen Zugang).
- Risiko / Rueckweg: langsam bei vielen Ereignissen -> eine Faltung je Abruf, Seitenweise; reine Anzeige.
- Abhaengig von / Aufwand / Risiko: F2 / mittel / niedrig.

## Dokumentationspflicht

`projekt_changelog.md` (immer), Etappen-Status hier, `ROADMAP.md` (Verzeichnis/Status), `UI.md` Abschnitt 11 (Aufbau der
Firmenseite), `docs/datenfluesse.md` (neue Endpunkte `kennzahlen`, `zeitachse`), `docs/entscheidungs-register.md`
(Entwurf A + Zeitachse, 2026-12-04), `docs/bekannte-fehler.md` (Befunde, Baseline).

## Definition of Done

F1-F5 verifiziert, CEO-Sichtabnahme am Rechner und am iPhone (je ein Kunde und ein Lieferant), Kennzahlen stimmen mit
Finanzen/Journal ueberein, keine Datei doppelt, Zeitachse vollstaendig. Der CEO nimmt ab, der ausfuehrende Agent traegt
`abgeschlossen` ein.
