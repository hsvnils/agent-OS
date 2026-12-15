# Roadmap: OFC-Kasse -- Mitgliedsbeitraege und Fanclub-Kasse HSVInside

- Status: in Umsetzung
- Stand: 2026-11-24
- Arbeitsbranch: `ai/ofc-kasse-bau`
- Basiscommit: `fda2486`
- Naechster Schritt: Wieder aufgenommen 2026-11-26 (nach APP_KENNZAHLEN AK0-AK3); Folge-Roadmap `OFC_TICKETVERSAND_ROADMAP.md` (Wallet + PDF, Zahlungsbitte, Ticketversand) geplant. KA0-KA5, KA4b und KA4c live (2026-11-26). Der echte PayPal-Export wurde am 2026-11-26 vom CEO importiert und auf der NAS nachgeprueft: Der Kassenstand stimmt mit dem PayPal-Guthaben ueberein bis auf eine Trikot-Zahlung, die im Export fehlt (CEO klaert). Offen beim CEO: Trikot-Zahlung klaeren, nicht zugeordnete Eingaenge zuordnen, zurueckgegebene Lastschriften in PayPal pruefen, Gesamtabnahme (Rechner/iPad/iPhone). Danach Status „abgeschlossen“.
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur
  aktuellen Arbeit. Sie aktiviert keine Umsetzung automatisch.

> Folge-Roadmap fuer den Beitragslauf 2027 (Aufforderung, Abhaken, Erinnerung, Kuendigung): `OFC_BEITRAGSLAUF_ROADMAP.md`.

## Anlass (CEO 2026-11-24)

Folgethema aus `OFC_ROADMAP.md`: Die Mitgliedsbeitraege und die Kasse des Fanclubs laufen ueber PayPal. Der CEO
gleicht heute von Hand ab, wer seinen Beitrag bezahlt hat und wie viel Geld in der Kasse ist. Ziel: LUNA erkennt
Beitragszahlungen selbst, zeigt offene Beitraege je Mitglied und fuehrt ein Kassenbuch des Fanclubs mit Kassenstand
und Kassenbericht -- getrennt von der Buchhaltung von Hanserautisch.

## Analyse (read-only, mit Belegen, 2026-11-24)

- **Mitgliederliste (OM, `core/ofc_mitglieder.py`, Blatt „Formularantworten 1“, nur gezaehlt):** 119 Mitglieder,
  11 Anfragen. Spalten u. a. `Mitglied seit:`, `Beitrag`, `Nächste Zahlung`, `Welche Mitgliedschaft möchtest du anfragen?`.
  - Mitgliedschaft: Standard (kostenfrei) 52, Gold (jaehrliche Zahlung) 65 (zwei Schreibweisen „jaehrliche/Jaehrliche“),
    Foerdermitgliedschaft (Betrag frei, im Kommentarfeld) 1, Vorstand 1.
  - Spalte `Beitrag`: 67 x „40,00 €“, 10 x „0,00 €“, 42 leer. Erwarteter Jahresbeitrag Gold also ca. 65 x 40 € = 2.600 €.
  - Spalte `Nächste Zahlung`: 42 gefuellt (38 „2027…“, 4 „01.01.2…“), 77 leer -> Faelligkeit wird heute nur teilweise
    gepflegt.
- **PayPal-Eingaenge (O5, letzte 120 Tage):** 42 Eingaenge, Summe 2.511,50 €; keine Mitteilung nennt „Beitrag“ oder
  „Mitglied“ -- Beitraege kommen also eher ohne Text, zum Jahreswechsel, oder sind im Zeitraum nicht dabei.
  Einzelfaelle ohne Ticket: „Trikot“ (Merch), Ueberweisung an „Hamburger Sparkasse AG ••…“ (PayPal -> Bankkonto),
  Eingang ohne Mitteilung mit rundem Betrag (moeglicherweise Beitrag/Spende).
- **Eigene Ausgaben (O4):** PayPal-Zahlungen an Eventim/HSV fuer Tickets (`ofc_zahlung`), dazu Ruecklastschriften
  und Erstattungen. Andere Ausgaben (Gebuehren, Auslagen, Merch-Einkauf) sind bisher nicht erfasst.
- **Speicher:** `fanclub/log.jsonl` (Ereignisse `ofc_*`), nur CEO sichtbar, nicht in der Buchhaltung.
- **Register:** PayPal-CSV-Import am 2026-11-24 zurueckgestellt (`docs/entscheidungs-register.md`, OFC O5) -- wird hier
  fuer den Kassenabgleich wieder aufgegriffen. Kein Zugang zu PayPal-API oder Online-Banking vorhanden.
- **Geklaert (CEO 2026-11-24):** Der Fanclub nutzt ausschliesslich PayPal (E-K5). **Noch offen:** welcher Zeitraum das
  Geschaeftsjahr ist (E-K6), wie neue Mitglieder im laufenden Jahr zahlen (E-K3).

## Grundsaetze (wie OFC)

- **Getrennt von der Buchhaltung** (`fanclub/`, eigene Ereignisse; nichts in EUeR, Kostenstatistik, Firmenakte).
- **Keine KI fuer Mitgliederdaten:** Erkennung regelbasiert (Name, Betrag, Mitteilung, Datum); was nicht eindeutig
  ist, landet in „Zuordnen“ -- der CEO klickt.
- **Nur CEO sieht OFC.** LUNA **schreibt Mitgliedern nichts** (Erinnerungen nur als Text zum Kopieren) und schickt
  keine Telegram-Nachrichten (E8).
- **Google-Tabelle bleibt nur lesend:** LUNA traegt nichts in die Mitgliederliste ein (ein Schreibzugang waere ein
  neuer Zugang -> CISO + eigenes Go).
- **Kein Geld bewegen:** LUNA erfasst und zeigt nur; Zahlungen, Erstattungen und Ueberweisungen macht der CEO.
- **Nichts loeschen:** Korrekturen als neues Ereignis (Storno/Umbuchung), alles nachvollziehbar.

## Entscheidungen fuer den CEO (vor KA0)

| Nr | Frage | Empfehlung |
|---|---|---|
| E-K1 | Beitragsjahr und Faelligkeit | **Entschieden (CEO 2026-11-24): Kalenderjahr, faellig 01.01.** |
| E-K2 | Woher kommt der Soll-Beitrag? | **Entschieden (CEO 2026-11-24): Goldmitgliedschaft 40 € pro Jahr.** Empfehlung zur Quelle: aus der Google-Tabelle (Spalten `Beitrag` + Mitgliedschaft), nur lesend; fehlt `Beitrag` bei Gold: 40 €. Bezahlt-Status lebt nur in LUNA. |
| E-K3 | Neue Mitglieder im laufenden Jahr | **Entschieden (CEO 2026-11-24): anteilig ab dem Beitrittsmonat** (Monat mitgezaehlt, faellig am Beitrittstag). Zurzeit werden keine neuen Goldmitglieder aufgenommen. |
| E-K4 | Wann gilt ein Eingang automatisch als Beitrag? | **Entschieden (CEO 2026-11-24): wie empfohlen.** Name = Mitglied (oder gelernter Alias) **und** Betrag = Beitrag oder Vielfaches (mehrere Jahre/Mitglieder), **und** kein Ticket passt -- oder die Mitteilung nennt Beitrag/Mitgliedschaft/Gold. Sonst Vorschlag. |
| E-K5 | Was gehoert zur Kasse? | **Entschieden (CEO 2026-11-24): ausschliesslich PayPal.** Kasse = ein Konto (PayPal), kein Bargeld, kein Bankkonto. Anfangsbestand traegt der CEO zu einem Stichtag ein; Auszahlungen von PayPal auf ein Bankkonto zaehlen als Abgang (Kategorie „Auszahlung“). |
| E-K6 | Geschaeftsjahr fuer den Kassenbericht | **Entschieden (CEO 2026-11-24): wie empfohlen.** Kalenderjahr (passt zum Beitragsjahr); alternativ Saison Juli-Juni. |
| E-K7 | Abgleich mit PayPal | **Entschieden (CEO 2026-11-24): wie empfohlen.** CEO laedt den PayPal-Kontoauszug (CSV-Export) im Reiter hoch; kein API-Zugang (waere neuer Zugang, CISO). |
| E-K8 | Abgleich mit der Bank | **Entfaellt** (E-K5: nur PayPal). |
| E-K9 | Kategorien im Kassenbuch | **Entschieden (CEO 2026-11-24): wie empfohlen.** Tickets, Beitraege, Merch/Trikot, Spenden, Gebuehren, Auslagen, Auszahlung, Sonstiges -- im Reiter erweiterbar. |

## Etappen

### Etappe KA0: Beitragsdaten lesen und pruefen

- Status: umgesetzt (2026-11-24; `core/ofc_beitraege.py`: Mitgliedschaft vereinheitlicht (Gold/kostenfrei/Foerder/Vorstand/unklar), Soll je Kalenderjahr faellig 01.01., Gold 40 € (fehlt der Betrag: 40 € + Hinweis; abweichender Betrag gilt + Hinweis), Eintritt im Jahr anteilig ab Beitrittsmonat, spaeterer Eintritt = 0 €; Hinweise zur Datenqualitaet; `GET /api/ofc/beitraege?jahr=` nur CEO, nur lesend; Ansicht „🎫 Beitraege“ (Soll, Arten, Filter beitragspflichtig/mit Hinweis/alle, Jahr wechseln); `test_ofc_beitraege.py`; Probe auf echten Daten: 119 Mitglieder, 66 beitragspflichtig, Soll 2.640 €, 9 mit Hinweis (Dubletten + 1 x kostenfrei mit 40 €); Sichtpruefung headless Rechner/iPad/iPhone ok)
- Ziel / Scope / Nicht-Scope: Aus der Mitgliederliste je Mitglied Soll-Beitrag, Mitgliedschaftsart (Schreibweisen
  vereinheitlicht) und Faelligkeit ableiten (E-K1 bis E-K3); Datenqualitaets-Hinweise im Reiter (Gold ohne Beitrag,
  Gold ohne `Nächste Zahlung`, Foerdermitglied ohne Betrag, Betrag bei kostenfrei). Nicht-Scope: Zahlungen, Schreiben
  in die Tabelle.
- Gate: Tests (Schreibweisen, leere/fehlerhafte Felder, Foerderbetrag aus dem Kommentar nur als Hinweis); Gegenprobe:
  Summe Soll = Anzahl Gold x 40 € + Foerderbetraege.
- Verifikation: `GET /api/ofc/beitraege?jahr=2027` liefert 119 Mitglieder, Soll-Summe passt zur Zaehlung oben
  (ca. 2.600 € + Foerderbetrag), Hinweisliste nennt die 42 Faelle ohne Faelligkeit.
- Dry-Run: nur lesend, schreibt nichts.
- Risiko / Rueckweg: falsche Ableitung -> Regel anpassen; nichts gespeichert.
- Abhaengig von / Aufwand / Risiko: OM / klein / gering.

### Etappe KA1: Beitragszahlungen erkennen

- Status: umgesetzt (2026-11-25; `core/ofc_beitraege.py` + `core/ofc_eingang.py` VERSION 4: Eingaenge bekommen eine Art (Ticket, Beitrag, Merch, Spende, Sonstiges); Beitrag automatisch nach E-K4 (Name = Mitglied oder gelernter Alias, Betrag = offene Beitraege, auch mehrere Jahre oder Familie; Ticket geht vor, ausser die Mitteilung nennt den Beitrag; doppelte Namen nie automatisch); erstes erfasstes Beitragsjahr 2027 (`OFC_BEITRAG_AB` / Einstellung), Zahlungen ab November zaehlen fuers Folgejahr, aeltestes offenes Jahr zuerst; „Beitrag / andere Art …“ per Klick mit Mitgliedersuche, Alias wird gelernt; Mitteilung „Beitrag“ wird nie „kein Ticket“; Mitgliederliste geht nur lesend in den 15-Minuten-Lauf; `POST /api/ofc/eingang/{eid}/art`; Tests in `test_ofc_beitraege.py`)
- Ziel / Scope / Nicht-Scope: PayPal-Eingaenge (O5) bekommen neben „Ticket“ die Art **„Beitrag“** (Jahr + Mitglied);
  Regel E-K4 automatisch, sonst Vorschlag „Beitrag von X fuer 2027“; Mehrjahres- und Familienzahlung (ein Zahler fuer
  mehrere Mitglieder, Alias wie in O5); „Kein Ticket“ aus O5 wird zu waehlbarer Art (Beitrag, Merch, Spende,
  Sonstiges). Nicht-Scope: Mahnungen, Versand.
- Gate: Tests (Beitrag exakt, 80 € = 2 Jahre, Familie, Betrag passt auch zu einem Ticket -> Ticket/Mitteilung
  entscheidet, Name unbekannt, Rueckzahlung); bestehende O5-Tests bleiben gruen.
- Verifikation: echter Beitragseingang -> Mitglied „bezahlt 2027“ in der Beitragsliste; kein Ticket faelschlich als
  bezahlt.
- Dry-Run: Vorschau „Aus Postfach holen“ zeigt Beitrag/Ticket je Eingang, speichert nichts.
- Risiko / Rueckweg: falsche Art per Klick aendern; Klicks werden nie automatisch ueberschrieben.
- Abhaengig von / Aufwand / Risiko: KA0, O5 / mittel / mittel (Beitraege ohne Mitteilung).

### Etappe KA2: Beitragsuebersicht und offene Beitraege

- Status: umgesetzt (2026-11-25; `core/ofc_beitraege.py` `jahr_stand`: je Mitglied und Jahr Soll / bezahlt / offen mit Status bezahlt, teilweise, offen, erlassen, kostenfrei, nicht erfasst (Jahre vor 2027 liefen vor LUNA), Zahlungen mit Zahler, „seit ueber 4 Wochen offen“, Erinnerungstext zum Kopieren; per Klick „bezahlt“ (z. B. vor der Erfassung), „Erlassen“, „zuruecksetzen“ mit Rueckfrage (Ereignis `ofc_beitrag`); Ansicht „🎫 Beitraege“ mit Kennzahlen Soll/Bezahlt/Offen/Quote, Filter offen/bezahlt/beitragspflichtig/mit Hinweis/alle, Jahr wechseln; Hinweis auf der OFC-Startseite bei ueberfaelligen Beitraegen (E8, keine Nachricht); Export CSV und PDF A4 hochkant (`core/ofc_pdf.py`, gemeinsamer Baustein fuer KA5); Endpunkte `/api/ofc/beitraege` (+ `/hinweis`, `/export.csv`, `/export.pdf`), `POST /api/ofc/beitrag` nur CEO; Tests in `test_ofc_beitraege.py`)
- Ziel / Scope / Nicht-Scope: Ansicht „🎫 Beitraege“ je Jahr: Soll / bezahlt / offen je Mitglied, Filter (offen,
  Gold, neu), Summen; offene Beitraege mit **Text zum Kopieren** (wie O6); Hinweis im Reiter ab 4 Wochen nach
  Faelligkeit; Export CSV + PDF (A4 hochkant). Per Klick: „bezahlt (bar/Ueberweisung)“ fuer Zahlungen ausserhalb von
  PayPal, „erlassen“. Nicht-Scope: Versand an Mitglieder, Kuendigungen.
- Gate: Tests (Jahreswechsel, erlassen, bar bezahlt, Export hochkant); Sichtpruefung Rechner/iPad/iPhone.
- Verifikation: Liste 2027 zeigt alle Gold-Mitglieder; Summe offen = Soll - bezahlt.
- Dry-Run: Vorschau je Klick-Aktion.
- Risiko / Rueckweg: Klick-Aktionen loesbar (neues Ereignis).
- Abhaengig von / Aufwand / Risiko: KA1 / klein / gering.

### Etappe KA3: Kassenbuch

- Status: umgesetzt (2026-11-25; `core/ofc_kasse.py`: Kassenbuch nur PayPal (E-K5) aus PayPal-Eingaengen (Kategorie nach Art; Rueckzahlung und Auszahlung aufs Bankkonto als Abgang; noch nicht zugeordnete zaehlen als „noch nicht zugeordnet“), eigenen Zahlungen (Abgang Tickets, Erstattung Zugang, „Spaeter bezahlen“ erst ab Faelligkeit und nur ohne fehlgeschlagene Abbuchung, sonst „vorgemerkt“) und Handbuchungen mit optionalem Beleg (`fanclub/belege/`, nur neu anlegen, PDF/Bild bis 10 MB); Anfangsbestand mit Historie (`ofc_kasse_start`), Kassenstand ab Stichtag; Kategorie je Buchung per Klick (`ofc_kasse_kat`); Storno statt Loeschen; Ansicht „💰 Kasse“ mit Kassenstand, Einnahmen/Ausgaben, Vorgemerkt, je Kategorie, Buchungsliste mit Filter; Endpunkte `/api/ofc/kasse` (+ `/buchung`, `/storno`, `/kategorie`, `/anfangsbestand`, `/beleg/<id>`) nur CEO; `test_ofc_kasse.py`)
- Ziel / Scope / Nicht-Scope: Kassenbuch des Fanclubs aus allen vorhandenen Quellen: Einnahmen (Tickets O5, Beitraege
  KA1, Merch/Spenden), Ausgaben (eigene Ticketzahlungen O4, Erstattungen, Gebuehren, Auszahlungen auf ein Bankkonto);
  ein Konto PayPal (E-K5) mit Anfangsbestand; Kategorien E-K9; Buchung per Hand fuer Auslagen und Korrekturen (mit
  optionalem Beleg-Foto in `fanclub/`); Kassenstand. Nicht-Scope: Buchhaltung, Steuer.
- Gate: Tests (Auszahlung als Abgang, Storno statt Loeschen, Doppelte ueber Transaktionscode, Kassenstand =
  Anfangsbestand + Summe); Sichtpruefung.
- Verifikation: Kassenstand PayPal in LUNA = Guthaben laut PayPal-Konto des CEO (Stichtag, vom CEO abgelesen).
- Dry-Run: Vorschau jeder Handbuchung.
- Risiko / Rueckweg: Storno-Buchung; Anfangsbestand aenderbar mit Historie.
- Abhaengig von / Aufwand / Risiko: KA1, O4, O5 / mittel / mittel.

### Etappe KA4: Abgleich mit dem PayPal-Kontoauszug

- Status: umgesetzt (2026-11-25; `core/ofc_kasse_import.py`: PayPal-CSV-Upload im Reiter „💰 Kasse“ (Aktivitaeten-Export deutsch/englisch, Spalten am Namen erkannt, Trenner/Zeichensatz automatisch; „Balance Reconciliation Report“ RH/RD/RF -- ohne Buchungszeilen kommt der Hinweis auf den Aktivitaeten-Export); Abgleich je Zeile: Transaktionscode bekannt / gleicher Betrag +-3 Tage / neu mit Kategorie-Vorschlag (Auszahlung, Einzahlung vom Bankkonto, Gebuehren, Tickets, Beitraege, Spenden, Merch, Sonstiges); PayPal-Gebuehren als eigene Buchung; Nicht-EUR/ausstehend/Memo zaehlen nicht; Guthaben laut PayPal gegen Kassenstand in LUNA, ohne Anfangsbestand Uebernahme aus der ersten Zeile; Vorschau schreibt nichts, Uebernehmen nur mit Bestaetigung, Originaldatei nur neu in `fanclub/importe/`, zweiter Import bucht nichts doppelt, Import als Ganzes stornierbar; neue Kategorie „Einzahlung (Bank)“; Endpunkte `/api/ofc/kasse/import/vorschau`, `/api/ofc/kasse/import`, `/api/ofc/kasse/importe`, `/api/ofc/kasse/import/<id>/storno` nur CEO; Tests in `test_ofc_kasse.py`. Gegenprobe mit der gelieferten leeren Datei: erkannt, Hinweis korrekt. Echte Abnahme braucht den Aktivitaeten-Export)
- Ziel / Scope / Nicht-Scope: CSV-Upload im Reiter (PayPal-Aktivitaeten, E-K7; Bank entfaellt nach E-K5): Zeilen mit
  vorhandenen Buchungen abgleichen (Transaktionscode, Betrag, Datum), fehlende als Vorschlag uebernehmen (alte Zahlungen
  vor dem Postfach-Zeitraum, Gebuehren), Abweichungen anzeigen. Nicht-Scope: API-Zugaenge, automatischer Abruf.
- Gate: Tests (PayPal-CSV deutsch, Dubletten, Gebuehrenzeilen, Auszahlung auf ein Bankkonto); Gegenprobe mit
  erfundenen Dateien.
- Verifikation: echter PayPal-Export eines Monats -> 0 unerklaerte Abweichungen oder klare Liste.
- Dry-Run: Upload zeigt erst die Vorschau, uebernimmt nur nach Klick.
- Risiko / Rueckweg: Import-Lauf als Ganzes stornierbar; hochgeladene Datei bleibt nur in `fanclub/`.
- Abhaengig von / Aufwand / Risiko: KA3 / mittel / mittel (CSV-Formate).

### Etappe KA4b: Echter Aktivitaeten-Export (Nachschaerfung)

- Status: umgesetzt (2026-11-26; Anlass: Vorschau mit dem echten Export des CEO (162 Zeilen, 07.05.-24.11.) haette rund 60 PayPal-interne Zeilen und die „Spaeter bezahlen“-Finanzierung falsch gebucht. `core/ofc_kasse_import.py`: es zaehlt, was das Guthaben bewegt (Spalte „Auswirkung auf Guthaben“ Soll/Haben, auch „Ausstehend“/„Wird bearbeitet“); Verbindlichkeiten/Forderungen und Einbehaltungen, die sich am selben Tag aufheben -> „PayPal-intern“, nicht gebucht; Kauf mit „Spaeter bezahlen“ (Zahlung + Kaeuferkredit-Gutschrift) -> nicht gebucht, die Ausgabe zaehlt bei der Abbuchung; Bankgutschrift/ACH -> „Einzahlung (Bank)“, zurueckgegebene Lastschrift -> Einzahlung negativ, „Rueckbuchung“ erbt die Kategorie der zurueckgebuchten Zahlung; Abbuchung „Spaeter bezahlen“ (Allgemeine Zahlung an PayPal) -> Tickets; Abbuchungen aufs Bankkonto -> Auszahlung; Geld von Personen ohne Hinweis -> „noch nicht zugeordnet“ (vorher Sonstiges; der Import verwarf solche Zeilen sogar still -> jetzt erlaubt + Meldung, falls eine Zeile nicht gebucht wird); Abgleich „passt“ nur bei passender Kategorie (Abbuchung passte sonst auf eine Ticketzahlung); Hinweis auf zurueckgegebene Lastschriften in der Vorschau. Gegenprobe echte Datei: Anfangsbestand 871,54 € + alle zaehlenden Zeilen = 11,48 € = Guthaben laut PayPal. Test `test_7b_echter_export_ka4b` mit erfundenen Namen)
- Nachtrag KA4c (2026-11-26, nach dem Deploy; Vorschau auf der NAS haette 1.000,94 € statt 11,48 € ergeben): passt eine Zeile zu einer nur „vorgemerkten“ Spaeter-bezahlen-Zahlung (Abbuchung war fehlgeschlagen), hat PayPal sie abgebucht -> Ergebnis „jetzt abgebucht“, Buchung aus der CSV mit dem LUNA-Text, der vorgemerkte Eintrag wird ersetzt (Storno des Imports holt ihn zurueck); eine Abbuchung am Faelligkeitstag einer Spaeter-bezahlen-Zahlung darf wieder „passen“. Test `test_7c_vorgemerkt_wird_bestaetigt`.
- Entscheidungen CEO 2026-11-26: Ueber das PayPal-Konto laeuft **nur der Fanclub** (auch Abos und Zahlungen an Personen gehoeren in die Kasse); Abbuchungen aufs Bankkonto gehen aufs **Privatkonto des CEO** -> Auszahlung (Abgang).

### Etappe KA5: Kassenbericht

- Status: umgesetzt (2026-11-25; `core/ofc_kasse.py` `kassenbericht`: je Geschaeftsjahr (Kalenderjahr) Anfangsbestand (aus Anfangsbestand + Bewegungen bis 31.12. Vorjahr; liegt der Stichtag im Jahr, beginnt der Bericht dort), Einnahmen/Ausgaben je Kategorie mit Anzahl, Endbestand, offene Tickets, offene Beitraege und Beitragsquote, „Spaeter bezahlen“ noch nicht abgebucht, noch nicht zugeordnete Eingaenge; Dialog „📄 Kassenbericht“ in der Kasse mit Jahr wechseln; PDF A4 hochkant (Hinweis: kein Steuer-/Rechtsdokument, Pruefung durch die Kassenpruefer) und CSV (Kassenbuch des Jahres); `GET /api/ofc/kasse/bericht` (+ `.pdf`, `.csv`) nur CEO, schreibt nichts; Tests in `test_ofc_kasse.py`. Sichtpruefung KA1-KA5 headless Rechner/iPad/iPhone ok, dabei Mitgliederfilter im Art-Dialog repariert)
- Ziel / Scope / Nicht-Scope: Kassenbericht je Geschaeftsjahr (E-K6): Anfangsbestand, Einnahmen und Ausgaben nach
  Kategorie, Endbestand, Beitragsquote, offene Posten (Tickets + Beitraege); PDF A4 hochkant + CSV, z. B. fuer
  Kassenpruefung oder Mitgliederversammlung. Nicht-Scope: Veroeffentlichung (CEO-Tor), steuerliche Bewertung.
- Gate: Tests (Summen gehen auf, Jahresgrenze, leere Kategorien); Sichtpruefung PDF.
- Verifikation: Bericht fuer ein abgeschlossenes Testjahr stimmt mit dem Kassenbuch ueberein.
- Dry-Run: Vorschau im Reiter vor dem Export.
- Risiko / Rueckweg: reine Auswertung, schreibt nichts.
- Abhaengig von / Aufwand / Risiko: KA3 (KA4 empfohlen) / klein / gering.

### Etappe KA6: Auslagen per Verwendungszweck ausgleichen (CEO 2026-12-15)

- Status: gebaut (2026-12-15, `ai/ofc-auslage-zweck`), wartet auf CEO-OK der Beispielbilder, Merge und Deploy.
- Ziel / Scope: Kennung je Auslage (`ofc_ausgleich.code`, aus der ID, z. B. „AD3FE“) = Verwendungszweck (CEO: so kurz wie
  moeglich) in Kassenbuch und Spiel (Kopier-Knopf); zaehlt nur, wenn genau eine Kennung zu einer offenen Auslage gehoert.
  PayPal-Mail „Du hast eine Zahlung gesendet“ (an eine Person, nicht Eventim/HSV, keine Rueckzahlung) mit Code -> Abgang in
  der Kasse (`mail: true`, Transaktionscode) + Erstattung verbunden, wenn der Betrag genau passt. Laeuft im 15-Minuten-Takt
  des Fanclub-Postfachs; die Mail wird erst danach abgelegt.
- Dazu (CEO 2026-12-15, Gladbach): Handbuchung kann einen vorgemerkten Kauf ersetzen (`ofc_kasse.vormerkung_ersetzen`,
  `POST /api/ofc/kasse/buchung` mit `ersetzt` + optional `transaktionscode`) -- fuer „Später bezahlen“, das nach
  fehlgeschlagener Abbuchung anders (ueber das Bankkonto) beglichen wurde; wie KA4c beim CSV-Import.
- Nicht-Scope: Teilbetraege (mehrere Ueberweisungen je Auslage), Ueberweisungen ohne Code, Auszahlungen aufs Bankkonto.
- Gate: Tests mit Gegenproben (7/7 rot ohne die jeweilige Regel); erste echte Ueberweisung mit Code pruefen, ob PayPal die
  Mitteilung in der Mail mitschickt.
- Risiko / Rueckweg: Buchung stornierbar, Erstattung loesbar (wie bisher von Hand).

### Etappe KA7: Weitere PayPal-Bewegungen automatisch buchen, Rueckfrage per Telegram (CEO 2026-12-15)

- Status: gebaut (2026-12-15, `ai/ofc-bewegungen`), wartet auf CEO-OK, Merge, Deploy (luna-os + luna-telegram).
- Anlass: CEO will keine PayPal-Exporte mehr hochladen. Bisher fehlten Auszahlungen aufs Bankkonto, Zahlungen an andere
  Haendler (z. B. Lightspeed) und Ueberweisungen ohne Auslage-Kennung im Kassenbuch.
- Scope: `core/ofc_bewegung.py` liest diese PayPal-Mails in moin@ (ab Stichtag `AB` = 2026-12-16), legt je Transaktionscode
  eine Bewegung an (`ofc_bewegung` in `fanclub/log.jsonl`); der Bot fragt per Knopf (Auslage X / Tickets / Gebuehren / Merch /
  Auszahlung / Sonstiges / Schon gebucht) und bucht mit Transaktionscode (Herkunft „PayPal-Mail“). Haendler-Kategorie wird
  gelernt (`ofc_bewegung_regel`) -> naechstes Mal automatisch, nur Meldung. Mail-Ablage erst nach der Entscheidung.
- Nicht-Scope: geplatzte Einzuege (aendern das Guthaben nicht), Bankgutschriften aufs PayPal-Konto, Gebuehren in Haendler-Mails.
- Gate: Tests mit Gegenproben (8/8 rot); erste echte Rueckfrage im Betrieb.
- Risiko / Rueckweg: Buchung stornierbar; Regel durch andere Antwort beim naechsten Mal nicht aenderbar -> Kategorie im
  Kassenbuch umstellen (Regel neu lernen folgt bei Bedarf).

## Reihenfolge

KA0 -> KA1 -> KA2 (Beitraege fertig, eigenstaendig nutzbar) -> KA3 -> KA4 -> KA5. Jede Etappe einzeln mit Go; nach
KA2 kann eine Pause sinnvoll sein (Beitraege laufen meist zum Jahreswechsel ein).

## Dokumentation bei der Umsetzung

`projekt_changelog.md`, Etappen-Status hier, `ROADMAP.md`, `docs/entscheidungs-register.md` (E-K1 bis E-K9),
`docs/datenfluesse.md` (CSV-Upload, Speicher `fanclub/`), `governance/zugriffs-policy.md` (falls neue Zugaenge),
`docs/datenschutz-ki-nutzung.md` (keine KI fuer Mitglieder- und Kassendaten), `docs/bekannte-fehler.md`
(Test-Baseline).
