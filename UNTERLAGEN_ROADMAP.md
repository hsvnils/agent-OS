# Roadmap: Unterlagen je Firma (erhalten / gesendet, nach Art sortiert)

- Status: in Umsetzung
- Stand: 2026-12-04
- Arbeitsbranch: `ai/plan-unterlagen` (Plan); Umsetzung je Etappe auf eigenem `ai/`-Branch
- Basiscommit: `d84a5ec`
- Naechster Schritt: CEO-Sichtabnahme U3 (✎ am iPhone, nachgeholte Dateien bei MAIL-SPORTS/HSV/Transgourmet/Fantastic Frames); danach Roadmap abschliessen.
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur
  aktuellen Arbeit. Sie aktiviert keine Umsetzung automatisch.

## Auftrag (CEO, 2026-12-04)

„Schaffe einen Bereich an den Datensaetzen von Lieferanten/Kunden/Partnern, wo du die Dokumente, die vom Kunden kamen oder
die an den Kunden gegangen sind, aufsortiert hast und anzeigst. Das koennen Info-PDFs sein, Angebote vom Lieferanten usw.“
Anlass: Die Muster-Unterlagen von Alta Seta (5 Entwuerfe, Zertifikat, Banderole, Preisuebersicht) landeten als
Eingangsrechnungen (BF-109) statt sichtbar bei der Firma. Vorschlag am 2026-12-04 vom CEO bestaetigt („passt so“).

## Ist-Stand (Analyse 2026-12-04, read-only, Belege)

- **Firmenakte** (`orchestrator/core/firmenakte.py`, KUNDEN_FINANZEN Etappe 24): Ereignisse `akte_dokument`,
  `akte_anhaenge`, `akte_mail_offen`/`akte_mail_zugeordnet` im Buchhaltungs-Log; Dateien unter `buchhaltung/belege/`.
  Anzeige in LUNA-OS V2 an der Firma als „📁 Akte -- Dokumente & Mails“ (`app-v2.js` `akteLaden`, API
  `GET /api/crm/kunden/{nummer}/akte`): **eine Zeile je Mail**, Link auf die Mail-PDF und ggf. die `.eml`; Anhaenge werden
  **nicht einzeln** gezeigt.
- **Bestand NAS** (Lauf 2026-12-04): 74 Akten-Dokumente an 17 Firmen (71 Mails, 2 Berichte, 1 Anwaltsschreiben;
  69 aus Mail, 5 hochgeladen). Anhaenge einzeln abgelegt (seit BF-107, 2026-12-03): nur 1 Mail (Alta Seta, 8 Dateien).
  In 22 weiteren Akten-Mails stecken Anhaenge nur in der `.eml`: 22 PDF, 25 JPG, 24 PNG (viele davon vermutlich
  Signatur-Bilder), 2 AI.
- **Gesendet** ist verteilt: Angebote (`angebote.py`, `angebot_mail_archiviert` 7x), Rechnungen (`rechnung_versendet` 3x),
  Mahnungen (`mahnung_versendet` 4x), Projektberichte (`auftrag_bericht_versendet` 2x), Vorstellungsmails
  (`vorstellung_gesendet` 4x), Kontaktmails (`kontakt_mail_gesendet` 3x); dazu Mails des CEO an die Firma mit LUNA in CC
  (liegen schon in der Akte, Richtung ergibt sich aus dem Absender).
- **Belegart-Erkennung** (BF-109, `eingangsbelege.anhang_ist_rechnung`) liefert das Muster fuer die Art-Erkennung: Regeln auf
  Dateiname + ausgelesenem Text, ohne KI.

## Ziel

An jeder Firma (Kunde `K-`, Lieferant `L-`, Partner `P-`) ein Bereich **„🗂 Unterlagen“**:

1. **Jede Datei einzeln** (Mail-Anhang oder Upload) mit Datum, Dateiname, Vorschau/Download und Link zur Herkunfts-Mail.
2. **Nach Richtung getrennt:** „Von <Firma> erhalten“ und „An <Firma> gesendet“.
3. **Nach Art sortiert:** Angebot/Preisliste, Info-/Produktunterlagen, Entwurf/Design, Zertifikat, Vertrag, Praesentation,
   Rechnung, Bild/Foto, Sonstiges -- erkannt aus Dateiname und Inhalt (Regeln, keine KI).
4. **Korrigierbar:** Art und Richtung je Datei per Klick aenderbar; die Korrektur bleibt (eigenes Ereignis, nie ueberschrieben).
5. **Nachholend:** vorhandene Akten-Mails einmal auswerten.
6. Rechner, iPad (820 px) und iPhone (402 px, Safe Areas) gleich bedienbar.

## Scope / Nicht-Scope

- **Scope:** Firmenakte (Code, API, LUNA-OS V2), Lesen der vorhandenen Stores fuer „gesendet“, Tests, Doku.
- **Nicht-Scope:** Mails versenden oder beantworten (LUNA legt nur ab); Aenderung an Belegen/Buchhaltungsbuchungen;
  Loeschen von Dateien (Korrektur ist ein neues Ereignis, das Original bleibt); KI-Auswertung von Dokumenten (erst nach
  eigener CEO-Entscheidung, Datenschutz-Check 2026-09-29); OFC-Mitgliederdaten; `.env`/Zugriffe; Telegram-Bot; Zeitplaene.
  Schutzbereiche nach `governance/roadmap-workflow.md` B4.

## Etappen

### Etappe U1: Erhaltene Unterlagen einzeln, nach Art sortiert anzeigen

- Status: umgesetzt (2026-12-04, Branch `ai/unterlagen-u1`; Deploy und CEO-Sichtabnahme offen)
- Ziel / Scope: Neues Modul `orchestrator/core/unterlagen.py`: aus den Akten-Dokumenten eine Liste aller Einzeldateien
  bilden (Mail-Anhaenge aus `dateien` ohne Mail-PDF/`.eml`; Uploads), Richtung „erhalten“ fuer Mails mit Absender bei der
  Firma (Adressen/Domains wie `firma_zu_adresse`), „gesendet“ fuer Mails des CEO an die Firma; Art per Regeln
  (Dateiname + Text aus `eingangsbelege.auslesen`, Ergebnis je Datei zwischengespeichert ueber den SHA-256, damit nicht
  jedes Oeffnen neu OCR macht). API `GET /api/crm/kunden/{nummer}/unterlagen`, Datei-Abruf je Einzeldatei.
  LUNA-OS V2: Karte „🗂 Unterlagen“ an der Firma mit Reitern „Erhalten“ / „Gesendet“, darin Gruppen je Art, Filter.
  Die bisherige „📁 Akte“ bleibt (Mails chronologisch).
- Nicht-Scope: gesendete Angebote/Rechnungen aus den Fach-Stores (U2), Korrektur und Nachholen alter `.eml` (U3).
- Gate: Test-Gate (Baseline, kein neuer roter Test), Doku-Check gruen; Tests fuer Art-Erkennung an nachgebauten Texten
  (Angebot, Preisliste, Entwurf/Dessin, Zertifikat, Datenblatt, Vertrag, Praesentation, Rechnung, Foto) mit Gegenproben;
  API-Test (Richtung, Gruppen, Datei-Abruf nur fuer die eigene Firma); Headless-Sichtpruefung Rechner/820/402 px.
- Verifikation: nach Deploy `GET /api/crm/kunden/K-00021/unterlagen` -> erwartet: 8 Dateien unter „erhalten“, Arten
  5x Entwurf/Design, 1x Zertifikat, 1x Angebot/Preisliste, 1x Bild/Foto; Sichtabnahme durch den CEO am iPhone.
- Dry-Run: Auswertung read-only gegen eine Kopie des NAS-Logs (keine Schreibvorgaenge; die Art-Zwischenspeicherung liegt
  ausserhalb des Buchhaltungs-Logs).
- Risiko / Rueckweg: Fehlsortierung -> U3 bringt die Korrektur; reine Anzeige, keine Daten veraendert; Rueckweg = Karte
  ausblenden (Code-Revert), Akte unveraendert.
- Abhaengig von / Aufwand / Risiko: keine / mittel / niedrig.
- **Stand 2026-12-04:** `orchestrator/core/unterlagen.py` (Art per Regeln auf Endung, Dateiname, Text; Richtung aus dem Absender, eigene Adressen und eigene Firmen-Domain = gesendet; Uploads Bericht/Konzept/Leitfaden = gesendet), Zwischenspeicher `buchhaltung/unterlagen_art.json`, API `GET /api/crm/kunden/{nummer}/unterlagen`, Karte „📑 Unterlagen“ ueber der Akte mit Reitern „📥 Erhalten“/„📤 Gesendet“ und Gruppen je Art (`app-v2.js` v210, `style-v2.css` v108). Die 8 echten Alta-Seta-Texte ergeben 5x Entwurf, Zertifikat, Angebot, Bild. Nebenbei behoben: Link „Original (.eml)“ in der Akte zeigte seit BF-107 auf den ersten Anhang statt auf die Originalmail. Tests `test_unterlagen.py` (6, Gegenproben rot), headless Sichtpruefung Rechner/820/402 px ohne seitliches Scrollen.

### Etappe U2: Gesendete Unterlagen aus Angeboten, Rechnungen, Berichten

- Status: umgesetzt 2026-12-04 (`ai/unterlagen-u2`): versendete Angebote (abgelegtes PDF), festgeschriebene Rechnungen und Mahnungen/Zahlungserinnerungen mit PDF; Berichte, Konzepte, Vorstellungs- und Kontaktmails stehen schon als Akten-Dokumente unter „Gesendet“. Neue Art „Mahnung/Zahlungserinnerung“. Nur fuer Nutzer mit Recht auf Angebote bzw. Rechnungen. Dry-Run NAS: 7 Firmen mit gesendeten Belegen (u. a. Kiez Alm: Rechnung + 3 Mahnungen).
- Ziel / Scope: Unter „Gesendet“ zusaetzlich die versendeten eigenen Dokumente der Firma aus den Fach-Stores verlinken:
  Angebote (`angebot_mail_archiviert`, PDF), Rechnungen (`rechnung_versendet`), Mahnungen (`mahnung_versendet`),
  Projektberichte (`auftrag_bericht_versendet`), Vorstellungsmails mit Mediadaten (`vorstellung_gesendet`), Kontaktmails
  (`kontakt_mail_gesendet`) -- mit Datum, Empfaenger-Adresse und Link auf das gespeicherte PDF. Nur Verweise, keine Kopien.
- Gate: Test-Gate, Doku-Check; je Quelle ein Test (erscheint bei der richtigen Firma, nicht bei anderen); Sichtpruefung.
- Verifikation: `GET /api/crm/kunden/<Firma mit versendeter Rechnung>/unterlagen` -> erwartet: die versendete Rechnung
  unter „gesendet“, Art Rechnung, Datum = Versanddatum.
- Dry-Run: Liste der je Firma gefundenen gesendeten Dokumente gegen das NAS-Log (read-only) dem CEO zeigen.
- Risiko / Rueckweg: falsche Firma -> Zuordnung kommt aus den Stammdaten der Belege (Firmennummer), nicht aus Mailadressen;
  reine Anzeige.
- Abhaengig von / Aufwand / Risiko: U1 / mittel / niedrig.

### Etappe U3: Korrigieren und Nachholen

- Status: umgesetzt 2026-12-04 (`ai/unterlagen-u3`): (a) Korrektur je Datei (✎ in den Unterlagen: Art, Richtung, Ausblenden; Ereignis `unterlage_korrigiert`, je Feld gilt die letzte; Ausgeblendete eingeklappt mit „Einblenden“, auch aus der Suche raus); (b) Nachholen: `GET /api/crm/akte/nachholen` (Trockenlauf) und `POST` mit `bestaetigt` -- je Firma jede Datei nur einmal (an der neuesten Mail). Trockenlauf NAS 2026-12-04: 30 Dateien aus 5 Mails (L-00031 MAIL-SPORTS 23 Produktbilder, K-00018 HSV 3 PDFs, L-00019 Transgourmet 2 PDFs, K-00016 Fantastic Frames 2). Produktiver Lauf nach CEO-Go am 2026-12-04: 30 Dateien abgelegt (K-00016 2, K-00018 3, L-00019 2, L-00031 17 + 6), Trockenlauf danach 0; IK_HRTS2026_1 (K-00021) per Korrektur auf Entwurf.
- Ziel / Scope: (a) Art und Richtung je Datei aenderbar (Ereignis `unterlage_korrigiert`, letzte Korrektur gilt, Verlauf
  bleibt). (b) Einmaliges Nachholen: Anhaenge der 22 alten Akten-Mails aus der `.eml` als Einzeldateien ablegen
  (`akte_anhaenge`, wie BF-107; Signatur-Bilder wie dort ausgelassen), idempotent ueber den SHA-256.
- Gate: Test-Gate, Doku-Check; Tests fuer Korrektur (bleibt nach Neuauswertung), Nachholen (idempotent, keine Signatur-Bilder,
  kein Doppel); Gegenproben.
- Verifikation: Dry-Run-Liste „Mail -> Anhaenge, die abgelegt wuerden“ (Anzahl je Firma) vom CEO bestaetigt; nach dem Lauf
  `GET .../unterlagen` je betroffener Firma -> erwartet: genau die Dateien aus der bestaetigten Liste.
- Dry-Run: Pflicht, siehe Verifikation; produktiver Lauf nur nach eigenem CEO-Go (produktiver Datenwrite, D4).
- Risiko / Rueckweg: zu viele Bilder -> Filter nachschaerfen; abgelegte Dateien sind additive Ereignisse (kein Loeschen),
  Ausblenden per Korrektur „Sonstiges/ausblenden“.
- Abhaengig von / Aufwand / Risiko: U1 / mittel / mittel (produktiver Write im Buchhaltungs-Log).

### Etappe U4: Keine ER-Nummer fuer Dokumente, die keine Belege sind

- Status: umgesetzt 2026-12-04 (`ai/unterlagen-u2`): verworfene Eingangsbelege nur noch bei Suche nach der exakten ER-Nummer
- Ziel / Scope: Verworfene Eingangsbelege (z. B. die 8 Alta-Seta-Dokumente vom 2026-12-03) erscheinen in der globalen Suche
  nicht mehr als „ER-… · Ausgaben“; die Dateien sind ueber die Unterlagen der Firma zu finden. Nur bei Suche nach der
  exakten ER-Nummer bleibt der verworfene Eintrag auffindbar (Nachvollziehbarkeit). Die Nummer selbst bleibt in der
  Hash-Kette (GoBD: lueckenlos, kein Loeschen); neue Nicht-Belege bekommen seit BF-109/BF-113 gar keine ER-Nummer mehr.
- Gate: Test-Gate; Test „verworfen nicht in der Suche, ausser exakte Nummer“; Gegenprobe.
- Verifikation: `GET /api/suche?q=Alta` -> erwartet: keine Gruppe „Ausgaben“ mehr.
- Risiko / Rueckweg: reine Anzeige.
- Abhaengig von / Aufwand / Risiko: – / klein / niedrig.

### Etappe U5: Globale Suche findet Akte und Unterlagen

- Status: umgesetzt 2026-12-04 (`ai/unterlagen-u2`): Suchgruppe „Unterlagen“ (Name, Art, Firma, Mail-Betreff); Art aus dem Zwischenspeicher, sonst aus dem Dateinamen
- Ziel / Scope: Neue Suchgruppe „Unterlagen“: jede Akten-Datei einzeln, durchsuchbar nach Dateiname, Art (z. B.
  „Zertifikat“, „Entwurf“), Firma und Mail-Betreff; Treffer zeigt Datei · Firma · Art, Klick oeffnet die Firma. Die Art
  kommt aus dem Zwischenspeicher der Unterlagen (kein Auslesen waehrend der Suche).
- Gate: Test-Gate; Tests fuer Treffer nach Name, Art und Firma, Rechte (nur Modul Kunden); Gegenprobe.
- Verifikation: `GET /api/suche?q=Zertifikat` -> erwartet: `25.HDE.38269-de.pdf · ALTA SETA`.
- Risiko / Rueckweg: reine Anzeige.
- Abhaengig von / Aufwand / Risiko: U1 / klein / niedrig.

### Etappe U6: Projekte auf der Firmenseite

- Status: umgesetzt 2026-12-04 (`ai/unterlagen-u2`): Karte „Projekte“ oben auf der Firmenseite, `core/projekte.py`, `GET /api/crm/kunden/<nr>/projekte`; Dry-Run NAS: 11 Vorgaenge bei 7 Firmen (z. B. K-00001: AN-2026-0001 -> AB-2026-0001 -> RE-2026-0001 -> ZE-2026-0001). Headless geprueft (1440/820/402 px, kein seitliches Scrollen).
- Ziel / Scope: Neue Karte „Projekte“ oben auf der Firmenseite: je Vorgang eine Zeile Angebot -> Auftrag -> Rechnung(en)
  -> Mahnung(en) mit Titel, Betrag und Status, jede Nummer anklickbar (oeffnet den Beleg); dazu Auftraege und Rechnungen
  ohne Angebot. Neuer Endpunkt `GET /api/crm/kunden/<nr>/projekte` (nur lesend, Teile je Nutzerrecht). Dokumente stehen
  darunter in „Unterlagen“ und „Akte“.
- Gate: Test-Gate; Tests fuer Kette, Firma mit alter Nummer, Rechte; Gegenproben; Sichtpruefung Rechner/iPad/iPhone.
- Verifikation: `GET /api/crm/kunden/K-00001/projekte` -> erwartet: AN-2026-0001 -> Auftrag -> RE-2026-0001 -> ZE-2026-0001.
- Risiko / Rueckweg: reine Anzeige.
- Abhaengig von / Aufwand / Risiko: – / mittel / niedrig.

## Dokumentationspflicht

`projekt_changelog.md` (immer), Etappen-Status hier, `ROADMAP.md` (Verzeichnis/Status), `docs/datenfluesse.md` (neue API,
Zwischenspeicher der Art-Erkennung), `docs/entscheidungs-register.md` (Regeln statt KI fuer die Art-Erkennung, Richtung aus
Absender), `docs/bekannte-fehler.md` (Befunde), `AGENTS.md` Abschnitt 7 nur, falls ein neuer Ordner entsteht.

## Definition of Done

Alle Etappen (U1-U6) verifiziert, CEO-Sichtabnahme am iPhone und am Rechner, Alta Seta und eine Firma mit versendeten
Rechnungen zeigen erhaltene und gesendete Unterlagen richtig sortiert. Der CEO nimmt ab, der ausfuehrende Agent traegt
`abgeschlossen` ein.
