# Roadmap: OFC-Nachrichtenverlauf -- alle Mails mit einem Mitglied am Mitglied in LUNA-OS

- Status: in Umsetzung
- Stand: 2026-12-18
- Arbeitsbranch: `ai/plan-mitglieder-nachrichten` (Plan); Umsetzung je Etappe auf eigenem Branch `ai/ofc-nachrichten-n<n>`
- Basiscommit: `473a739`
- Naechster Schritt: N4 gebaut (Branch `ai/ofc-nachrichten-n4`) -> Push, Merge, Deploy (luna-os). Danach ist die Roadmap
  umgesetzt; offen bleibt die Sichtabnahme N3/Geschaefts-Chat durch den CEO (Sammeltermin OFC-Abnahme).
- Nachtrag 2026-12-18 (CEO): beantwortete Mails gelten als gelesen, dazu Knoepfe „Gelesen“ je Person, fuer alle und in der Glocke
  (Branch `ai/ofc-mails-gelesen`).
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur aktuellen Arbeit.
  Sie aktiviert keine Umsetzung automatisch.

## Auftrag (CEO, 2026-12-09)

„Ich wuerde gern die Mails von Mitgliedern an den Mitgliedern im System abspeichern. Dann kann ich im System den gesamten
Nachrichtenverlauf mit einem Mitglied sehen.“

## Analyse (read-only, 2026-12-09)

- **Heute liest LUNA aus moin@ bewusst nur Mails von PayPal, Eventim und HSV** (`governance/allinkl_mail.py`
  `HsvInsideMail.posteingang`, Absender-Domains `HSVINSIDE_ABSENDER_STANDARD`, Zeile 351; Server-Suche nach `FROM`, Kopf wird
  nachgeprueft, erst dann der Inhalt geladen). Ordner Gesendet/Entwuerfe/Papierkorb/Spam werden nie gelesen. Das ist eine
  CISO-Auflage (`governance/zugriffs-policy.md`, Zeile 35) -- Mitgliedermails sind damit **ein neuer Zugriff** (CEO-Tor).
- **Vorbild gibt es schon:** Postfach nils@ (KONTAKTE K6, `NilsMail`, CISO-Pruefung 2026-11-19 / Erweiterung 2026-12-02):
  zuerst nur die Kopfzeilen From bzw. To/Cc lesen, den Inhalt **nur** laden, wenn die Adresse zu einem Kontakt in LUNA gehoert;
  private Mails werden nie heruntergeladen; readonly; abschaltbar; Tests mit Gegenproben. Dasselbe Muster passt hier.
- **Ausgehende Mails:** LUNA protokolliert eigene Mails an Mitglieder (`ofc_mail`, `ofc_mitglied_mail`) **ohne Mailtext**
  (bisherige Regel). Kopien aller gesendeten Mails liegen aber im Ordner „Gesendet“ von moin@ -- auch die, die der CEO von Hand
  (z. B. im Mailprogramm) schreibt. Fuer einen vollstaendigen Verlauf ist „Gesendet“ die beste Quelle.
- **Zuordnung:** E-Mail-Adresse im LUNA-Verzeichnis (Feld `email`, zusaetzlich `paypal`) -> Mitglied. Gilt auch fuer Anfragen
  und Archiv (ehemalige Mitglieder).
- **Loeschfristen:** MP10 (`core/ofc_loeschung.py`) macht persoenliche Felder unkenntlich; gespeicherte Nachrichten muessen dort
  mit geloescht werden (E29: ehemalige Mitglieder bis Ende des Folgejahres).
- **Keine KI:** Nachrichten gehen an kein Modell und nicht per Telegram (nur ein Hinweis „neue Mail von Nr. X“, falls gewuenscht).

## Entscheidungen fuer den CEO

| Nr. | Frage | Empfehlung |
|---|---|---|
| E-N1 | **Entschieden (CEO 2026-12-09): wie empfohlen.** Zugriff: Darf LUNA Mails von Mitgliedern aus moin@ lesen? (neuer Zugriff, CISO-Auflagen) | **Ja, nach dem nils@-Muster:** erst nur Absender-Kopf, Inhalt nur bei Adresse aus dem Verzeichnis; alles andere wird nie geladen; readonly, nichts verschieben/markieren; Schalter `OFC_NACHRICHTEN=0`. |
| E-N2 | **Entschieden (CEO 2026-12-09): wie empfohlen.** Wessen Mails? | Aktive Mitglieder, offene Anfragen **und** Archiv (ehemalige) -- jeweils ueber `email` und `paypal`. |
| E-N3 | **Entschieden (CEO 2026-12-09): wie empfohlen.** Ausgang: woher? | **Ordner „Gesendet“ von moin@** lesen (nur Mails an Adressen aus dem Verzeichnis) -- zeigt alles, auch von Hand geschriebene Mails. Die bisherige Regel „Protokoll ohne Mailtext“ bleibt fuer `ofc_mail`; der Text kommt aus „Gesendet“. |
| E-N4 | **Entschieden (CEO 2026-12-09): wie empfohlen.** Rueckwirkend? | **Alle vorhandenen Mails** in moin@ einmalig einlesen, danach laufend im 15-Minuten-Takt. |
| E-N5 | **Entschieden (CEO 2026-12-09): wie empfohlen.** Anhaenge? | Speichern auf der NAS (`fanclub/nachrichten/`, im Backup), je Datei bis 10 MB, nur PDF/Bilder/Office; groessere nur als Name und Groesse. |
| E-N6 | **Entschieden (CEO 2026-12-09): wie empfohlen.** Aufbewahrung? | Wie die Mitgliedsdaten: Loeschung mit MP10 (ehemalige ab Ende des Folgejahres, „auf Wunsch“ sofort). |
| E-N7 | **Entschieden (CEO 2026-12-09): wie empfohlen.** Hinweis bei neuer Mail eines Mitglieds? | Zaehler in der Glocke von LUNA-OS (ohne Namen/Text), **kein** Telegram mit Inhalt. Antworten aus LUNA-OS heraus: spaeter, eigene Etappe. |
| E-N8 | Mails ueber nils@hsvinside.de | **Entschieden (CEO 2026-12-09): eigenes Postfach, einbeziehen.** Gleiche Regeln wie moin@ (Eingang und „Gesendet“, Kopf zuerst, Inhalt nur bei Adresse aus dem Verzeichnis, nur lesend, nie verschieben/loeschen, abschaltbar). Eigener Zugang: `HSVINSIDE_NILS_MAIL_USER` / `HSVINSIDE_NILS_MAIL_PASSWORT` in der NAS-`.env` (gleicher All-Inkl-Server), traegt der CEO selbst ein, sobald die Etappe es braucht; CISO-Auflagen wie moin@. Im Verlauf steht, ueber welches Postfach eine Mail lief. |

Recht/Datenschutz: Die Datenschutzerklaerung des Fanclubs sollte die Speicherung der Korrespondenz nennen (Zweck: Vereins-
verwaltung). Der CLO-Agent liefert dazu nur einen Entwurf; die Freigabe bleibt beim CEO (AGENTS.md 4).

## Etappen

### N0 Bestandsaufnahme (klein, Risiko niedrig -- nur lesend, nur Zahlen)
- **Gebaut 2026-12-09 (CEO-Go):** `HsvInsideMail.kopf_zaehlung` (alle Ordner inkl. Gesendet, nur Kopfzeilen, readonly, Dubletten einmal, Ausgang nur von eigenen Adressen) und Endpunkt `GET /api/ofc/nachrichten/bestand` (nur CEO, nur Zahlen). Anhaenge werden in N0 nicht gezaehlt (wuerde die Mailstruktur laden). Tests `test_ofc_nachrichten.py` (Gegenproben rot).
- **Ergebnis 2026-12-09 (moin@, alle Ordner mit Gesendet):** 13 Ordner, 1.372 Mails gesamt; **14 von Mitgliedern** (13 Personen), **264 an Mitglieder** (128 Personen; ueberwiegend LUNA-Mails wie Zahlungsaufforderung, Tickets, Portal); nach Jahr 2024: 4, 2025: 4, 2026: 270; 132 bekannte Adressen. Dauer 4 s.
- Nach Freigabe E-N1: zaehlen, wie viele Mails in moin@ (alle Ordner inkl. Gesendet) zu Adressen aus dem Verzeichnis gehoeren,
  Zeitraum, Anhaenge -- **nur Zahlen**, nichts gespeichert, kein Inhalt geladen.
- Gate: Zahlen dem CEO gezeigt.

### N0b Zugang nils@hsvinside.de (klein -- CEO traegt Zugangsdaten ein)
- **Gebaut 2026-12-09:** Klasse `HsvInsideNilsMail` (eigener Zugang, nur Pruefen und Zaehlen, nie senden/verschieben, Schalter `OFC_NACHRICHTEN_NILS`), Endpunkte `GET /api/ofc/nachrichten/pruefen?postfach=nils` und `.../bestand?postfach=nils`. Tests in `test_ofc_nachrichten.py` (Gegenproben rot).
- **Ergebnis 2026-12-09 (nils@hsvinside.de, 5 Ordner mit Gesendet; nach Passwort-Korrektur durch den CEO):** 1.979 Mails gesamt; **154 von Mitgliedern** (58 Personen), **170 an Mitglieder** (74 Personen), 76 Personen insgesamt; nach Jahr 2020: 11, 2021: 11, 2022: 21, 2023: 167, 2024: 68, 2025: 41, 2026: 5. Dauer 7 s. Die Korrespondenz mit Mitgliedern laeuft ueberwiegend ueber dieses Postfach.
- Nach Go: Lesefunktion fuer das zweite Postfach (gleiche Klasse, eigener Zugang), Verbindungspruefung ohne Mails zu laden;
  danach dieselben Zahlen wie N0. Gate: CEO hat die Zugangsdaten eingetragen, Pruefung ok.

### N1 Eingang speichern (mittel, Risiko mittel -- neuer Zugriff)
- **Gebaut 2026-12-09:** `HsvInsideMail.mails_von` (auch fuer nils@, ohne Gesendet), `core/ofc_nachrichten.py` (Speicher, Zerlegen mit dem Mailtext-Helfer der Buchhaltung, Zuordnung ueber E-Mail und PayPal-Adresse, Familie = mehrere Personen, Anhaenge nach E-N5 ohne Pfad-Ausbruch, nie doppelt ueber beide Postfaecher), Lauf im 15-Minuten-Takt (100 je Postfach und Lauf), Endpunkte `stand` (nur Zahlen) und `abholen`; Backup um `fanclub/nachrichten/` erweitert. Tests `test_ofc_nachrichten.py` (9 Gegenproben rot).
- `HsvInsideMail`: neue Lesefunktion nach dem nils@-Muster (Kopf zuerst, Inhalt nur bei bekannter Adresse), CISO-Auflagen als
  Tests mit Gegenproben. Speicher `fanclub/nachrichten/` (NAS, Backup): je Mail Datum, Richtung, Adresse, Betreff, Text (aus
  HTML bereinigt), Anhaenge laut E-N5, Zuordnung zum Mitglied; Ereignis im Fanclub-Speicher; nie doppelt (Message-ID).
- Laufend im 15-Minuten-Lauf von `luna-os`; einmaliger Rueckblick laut E-N4.
- Gate: Tests, Doku (`docs/datenfluesse.md`, `governance/zugriffs-policy.md`), Probe mit echten Daten nur als Zahlen.

### N2 Ausgang aus „Gesendet“ (klein, Risiko niedrig)
- **Gebaut 2026-12-09:** `HsvInsideMail.mails_an` (nur Gesendet-Ordner, Kopf zuerst, Inhalt nur bei eigenem Absender und Empfaenger aus dem Verzeichnis, readonly, 100 je Lauf), Lauf speichert Richtung „raus“ (Zuordnung ueber die Empfaenger). Tests in `test_ofc_nachrichten.py` (Gegenproben rot).
- Ordner „Gesendet“ lesen (nur Mails an Adressen aus dem Verzeichnis), gleiche Ablage mit Richtung „raus“.
- Gate: Tests; Zahlen-Probe.

### N3 Anzeige am Mitglied (mittel, Risiko niedrig -- Oberflaeche)
- **Gebaut 2026-12-09 (Beispiele mit erfundenem Mitglied abgenommen):** Abschnitt „✉️ Nachrichten“ im Mitglieds-Dialog, ganzseitiger Verlauf
  wie ein Chat (Mitglied links, ihr rechts, Tagestrenner, Suche, lange Texte aufklappbar, Anhaenge), Badge „✉️ n neu“ und Filter
  „neue Mails“ in der Mitgliederliste, Glocke „n neue Mails von Mitgliedern“ (ohne Namen). „Neu“ = Mail eines Mitglieds der letzten
  30 Tage, seit dem letzten Oeffnen (`fanclub/nachrichten/gesehen.jsonl`). Endpunkte `GET /api/ofc/nachrichten/person/<id>`,
  `POST .../gesehen`, `GET /api/ofc/nachrichten/anhang/<id>/<datei>` (nur CEO, kein Pfad-Ausbruch, Office nur als Download,
  `Content-Security-Policy: sandbox`). Tests in `test_ofc_nachrichten.py` (Gegenproben rot).
- Im Mitglied (👥 Mitglieder -> Mitglied oeffnen) Reiter „✉️ Nachrichten“: Verlauf chronologisch wie ein Chat (rein links,
  raus rechts), Betreff, Datum, Anhaenge zum Oeffnen, Suche; Zaehler neuer Mails in der Glocke (E-N7).
- Gate: Beispielbilder (iPhone, iPad, Rechner) vor dem Einbau, CEO-OK.

### N4 Loeschen und Aufraeumen (klein, Risiko mittel -- Loeschen = CEO-Tor)
- MP10 erweitert: Nachrichten und Anhaenge der Person werden mit geloescht (nur nach CEO-Bestaetigung wie bisher).
- Gate: Tests mit Gegenprobe.
- Umsetzung 2026-12-14 (Branch `ai/ofc-nachrichten-n4`): `ofc_nachrichten.vorschau_person`/`loeschen_person`, aufgerufen in
  `ofc_loeschung.vorschau`/`loeschen` (nur nach CEO-Bestaetigung wie MP10, auch „auf Wunsch“). Eigene Mails + Anhaenge weg,
  geteilte Mails (Familie/gemeinsame PayPal-Adresse) nur entkoppelt, „gesehen“ der Person weg, Kennung in `geloescht.jsonl`
  (Pruefsumme, im Backup) -> nie wieder eingelesen. Bestaetigungsdialog nennt die Zahl der Mails/Anhaenge. Tests
  `test_ofc_nachrichten_n4.py` (5, Gegenproben A-E rot).

Reihenfolge: N0 -> N1 -> N2 -> N3 -> N4.

### Nachtrag 2026-12-09: Chat-Layout im Geschaeftsbereich

Auf CEO-Wunsch nutzt der Geschaeftsbereich denselben Chat-Baustein: Firmenseite Reiter „Mails“ und Verlauf am
Ansprechpartner (`core/geschaeft_verlauf.py`, `GET /api/crm/kunden/{nummer}/mails/verlauf`). Quelle ist nur die Firmenakte;
Richtung ueber eigene Adressen/Domain (Freemail zaehlt nicht), weitergeleitete Mails ab dem Original. Sichtabnahme CEO am Ende.

## Scope / Nicht-Scope

- Scope: Postfach moin@hsvinside.de, Mails mit Adressen aus dem LUNA-Verzeichnis, Anzeige nur fuer den CEO.
- Nicht-Scope: andere Postfaecher, Antworten aus LUNA-OS (spaeter), KI-Auswertung der Inhalte, Weitergabe per Telegram,
  Verschieben/Loeschen von Mails im Postfach, WhatsApp-Nachrichten.

## Risiko und Umkehrbarkeit

Neuer Lesezugriff auf persoenliche Korrespondenz -> CISO-Auflagen, Schalter zum Abschalten, nur CEO sieht die Daten.
Gespeicherte Nachrichten sind loeschbar (N4); im Postfach selbst wird nichts veraendert.

## Gate je Etappe

Tests mit Gegenprobe, volle Suite gruen, Doku-Check gruen, Deploy mit Readback; Oberflaeche zuerst als Beispielbilder.

## Dokumentationspflicht

`projekt_changelog.md`, `docs/datenfluesse.md` (neuer Lesezugriff), `governance/zugriffs-policy.md` (Auflagen),
`docs/entscheidungs-register.md` (E-N1 bis E-N7), `UI.md`, `OFC_PORTAL_ROADMAP.md` (Verweis MP10).

## Definition of Done

Am Mitglied ist der vollstaendige Mailverlauf (rein und raus, mit Anhaengen) sichtbar, neue Mails erscheinen binnen 15 Minuten,
Loeschung mit MP10 funktioniert, CEO-Abnahme.
