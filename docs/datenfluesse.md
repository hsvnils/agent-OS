# Datenfluesse

- Status: lebend
- Stand: 2026-09-25 (Code-Stand `f3c093f`)
- Hinweis: Beschreibt, welche Daten wohin fliessen: externe Dienste, Supabase-Tabellen, lokale Speicher,
  Eingaenge, Zeitplaene und Wege zwischen den Geraeten. `AGENTS.md` bleibt uebergeordnet. Jede neue oder
  geaenderte Verbindung wird **im selben Commit** hier nachgetragen (`AGENTS.md` 6).

## Wie diese Datei aktuell bleibt

`scripts/doku_check.py` liest die Codebloecke ```` ```doku-check:...``` ```` unten und vergleicht sie mit dem
Code. Er laeuft mit der Testsuite (`orchestrator/tests/test_doku_check.py`) und schlaegt fehl, wenn

- im Code ein externer Host, eine Supabase-Tabelle oder ein lokaler Speicher auftaucht, der hier fehlt,
- hier etwas steht, das im Code nicht mehr vorkommt, oder
- ein Speicher nicht vom Deploy ausgenommen ist oder weder gesichert wird noch unter `ohne-backup` steht.

Nachtragen: `python3 scripts/doku_check.py --liste` zeigt die Ist-Mengen mit Fundstellen.

**Grenzen des Checks** (von Hand pflegen): Dienste, die nur ueber ein SDK ohne URL im Code angesprochen werden
(Anthropic, OpenAI, Cartesia, Google-Client-Bibliothek), dynamische Hosts aus der `.env` (`SUPABASE_URL`,
`LUNA_OS_URL`, `IG_ANALYSE_BASE_URL`, Meta-Upload-Host), Zeitplaene und alles ausserhalb des Repos (DSM-Aufgaben,
systemd-Units auf dem MACO470, Windows-Aufgaben).

## Ueberblick

```
                       Internet-Dienste (Abschnitt 1)
   Telegram · Meta/Facebook · Google · Anthropic/Gemini/OpenAI · Brave · GitHub · Boersen-APIs · Supabase
                ▲                                   ▲                                 ▲
                │                                   │                                 │
  ┌─────────────┴─────────────── NAS (Synology DS923+) ───────────────────────────────┴──┐
  │  luna-telegram (Bot, EINZIGER Telegram-Poller, alle Zeitplaene)                      │
  │  luna-os (Web :8765, extern https://os.hanserautisch.synology.me, Webhook Meta)      │
  │  beide teilen /volume1/docker/ki-unternehmen als /app  ->  lokale Stores (Abschn. 3) │
  │  DSM-Aufgabe 03:30: Nightly-Reel (docker exec luna-os ...)                           │
  └───────▲──────────────────────────▲──────────────────────────────▲────────────────────┘
          │ CIFS read-only            │ HTTPS: Queue/Report/Reel      │ ssh + tar
          │ (Clip-Archiv)             │ (luna_bridge)                 │ (Backup 03:20, Deploy)
  ┌───────┴──────────────────────────┴──────────────────────────────┴────────────────────┐
  │  MACO470 (Windows 11 + WSL2-Ubuntu, Benutzer luna) — Werkbank seit 2026-09-25        │
  │  cutter-worker (systemd) · luna-backup.timer · Repo + .env · Push per Deploy-Key     │
  └──────────────────────────────────────────────────────────────────────────────────────┘
   MacBook: nur noch Zweit-Backup (launchd 03:00) und Sprachkanal/Orb (Phase 17 -> Windows)
```

## 1. Externe Dienste

**Senden nach aussen** (= Oeffentlichkeit/Geld) passiert nur nach CEO-Freigabe: Facebook-Reel, Mail,
Kalendereinladung, Alpaca-Order (Paper), Git-Push eines Antrags-Branches.

| Dienst / Host | Aufrufer | Was geht raus / kommt zurueck | Env-Key | Art |
|---|---|---|---|---|
| `api.telegram.org` | `channels/telegram/bot.py`, `cutter/melden.py`, `deploy/backup-from-nas.sh`, `deploy/luna_waechter.py` (Waechter-Meldungen direkt vom MACO470, BETRIEB Etappe 3) | Chat, Push-Meldungen, Reels (bis 50 MB) / Updates, Sprachdateien | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_CHAT_ID` | senden, nur an den CEO-Chat |
| `graph.facebook.com` (+ Meta-Upload-Host) | `governance/instagram.py`, `instagram_token.py`, `core/social_kit.py`, `governance/facebook_reels.py` | DMs, Insights, Token-Tausch / **Reel-Video + Caption** | `INSTAGRAM_*` | lesen; **veroeffentlicht** nur nach `/api/reel/{id}/freigeben` |
| `www.googleapis.com`, `oauth2.googleapis.com` (**Konto: luna.hanserautisch@gmail.com** seit 2026-09-28, vorher hanserautisch@gmail.com) | `governance/google_workspace.py`, `core/crm_mail.py`; seit Etappe 3 auch die Web-App (`/api/crm/angebote/*`: Angebot **senden** aus LUNAs Konto nach CEO-Klick mit Vorschau (`POST /api/crm/angebote/<nr>/senden`, nur Modul finanzen), Kalender-Erinnerungen Nachfassen/Ablauf, beim Festschreiben einer Rechnung „💶 Payment-Check“-Termin am Faelligkeitstag (Etappe 18, auch Vorkasse-Rechnungen); erledigte Erinnerungen -- Angebot angenommen/abgelehnt, Rechnung bezahlt/storniert -- loescht die Web-App sofort und der Bot im 15-min-Poll nachholend, nur eigene protokollierte kommende Termine, `core/erinnerungen.py`, Ereignis `kalender_erinnerung_entfernt`); Bot prueft im 15-min-Poll die Mailverlaeufe gesendeter Angebote auf Kundenantworten (`core/angebote.antworten_pruefen`, Meldung an den CEO); Betriebs-Waechter (BETRIEB_ROADMAP Etappe 3): der Bot schreibt alle 15 min `orchestrator/state/bot_herzschlag.json` (NAS, nicht gesynct, nicht gesichert -- fluechtig); `GET /api/betrieb/status` liefert Herzschlag-Alter + haengende Meldungen aus `notifications/log.jsonl`; `deploy/luna_waechter.py` auf dem MACO470 (Timer `luna-waechter.timer`, alle 15 min) ruft das per HTTP-Basic ab, liest `systemctl show luna-backup.service` und meldet per Telegram-`sendMessage` (kein Polling); Zustand in `~/.local/state/luna-waechter.json` (MACO470); Abos (Etappe 15, keine externe Verbindung): Ereignisse `abo_angelegt/_geaendert/_beendet/_faelligkeit` in der Hash-Kette, `GET/POST /api/finanzen/abos*`, taeglicher Lauf im Bot (05:00) bucht nur angehakte Abos als Eigenbeleg und meldet per Telegram-Outbox; TKP (Etappe 16): Katalog-Felder `kontakte/tkp_min_cent/tkp_max_cent/produktion_cent/omr` in `buchhaltung/katalog.json` (Etappe 23: dazu `provision_art/provision_wert`; Positionen in Angebot/Auftrag/Rechnung mit `provision`; Etappe 21: `kosten`, `physisch/mindestbestand/lager_start`, `mindestmarge_prozent`; Ereignis `lager_bewegung`, `GET /api/finanzen/lager`, `POST /api/finanzen/lager/<id>/bewegung`), Angebots-Positionen mit `tkp_cent`, `GET /api/crm/katalog` liefert die OMR-Werte; Stammdaten (Etappe 14, keine externe Verbindung): Ereignisse `firma_nummer_ergaenzt`, `eingang_firma_verknuepft`, `eigenbeleg_firma_verknuepft` in der Hash-Kette; `POST /api/finanzen/stammdaten/zuordnen`, `GET /api/finanzen/journal?firma=`, `/api/crm/kunden/<nr>` mit Buchungen; Beleg-Mail-Abruf (15-min-Poll, `core/eingangsbelege.mail_eingang_pruefen`): Suche `from:/to:/deliveredto:` der eigenen Adressen inkl. Spam, ohne Gesendet; Mails ohne PDF -> Rechnung im Mailtext wird Beleg (PDF-Ansicht + unveraenderte `.eml` in `buchhaltung/belege/<jahr>/`), Quittungen als Zahlungsnachweis (`eingang_datei`), automatische Weiterleitungen nur mit DKIM/DMARC + eigener Adresse; Etappe 25: Zeiterfassung (nur intern) -- Ereignisse `zeit_start/_stopp/_eintrag/_fahrt/_storniert/_zugeordnet/_einstellung` in der Hash-Kette (Stundensatz nur als Satz, Monatsbrutto nur in `buchhaltung/zeiterfassung.json` auf der NAS), Endpunkte `/api/finanzen/zeit*` (Modul finanzen), Telegram „Bin auf dem Weg zu …“/„Bin wieder zuhause“/„42 km“ + Knoepfe `zst:`/`zkm:`, Fahrten nur kalkulatorisch (Ereignis `zeit_fahrt`, kein Beleg); PROJEKTZEITEN Z1: Ereignisse `zeit_details`/`zeit_korrigiert`, Endpunkte `/api/finanzen/zeit/<id>/details` und `/korrigieren`, Telegram-Knoepfe `ztt:`; PROJEKTZEITEN Z2: `GET/POST /api/finanzen/rechnungen/<entwurf>/projektzeiten`, Entwurf/Rechnung mit Feld `projektzeiten` (eingefrorene Auswahl), `auftrag_geaendert` mit `verkauf_satz_cent/verkauf_km_cent`; Z3: `GET /api/finanzen/zeit/auswertung?von=&bis=[&format=csv]`, `zeit_details` mit `position`, Stundenzettel-Anlage im Rechnungs-PDF (`core/projektabrechnung.py`); PROJEKTBERICHT P1: Postings je Auftragsposition (aus der festgeschriebenen Kopie im Auftrag, nie aus dem Katalog), Ereignisse `posting_veroeffentlicht/_kennzahlen/_bild/_erinnert`, Endpunkte `GET /api/crm/auftraege/<nr>/postings`, `POST /api/crm/postings/<id>/veroeffentlicht|kennzahlen`, `GET /api/crm/postings/<id>/bild/<i>`; PROJEKTBERICHT P2: Bot nimmt Fotos an (`getFile`, nur CEO-Chat), Knoepfe `pkz:/pkj:/pkk:`, Erinnerung 7 Tage nach Veroeffentlichung im 15-min-Poll (09-21 Uhr, Ereignis `posting_erinnert`), `POST /api/crm/postings/<id>/bild` (Upload + Auslesen); PROJEKTBERICHT P3: Ereignisse `auftrag_bericht`/`auftrag_bericht_versendet`/`auftrag_bericht_entfaellt`, Endpunkte `/api/crm/auftraege/<nr>/bericht` (+ `/pdf`, `/versandvorschau`, `/senden`, `/entfaellt`), Bericht **senden** aus LUNAs Konto nur nach CEO-Klick mit Vorschau (Gmail, PDF-Anhang), gesendetes PDF als Firmenakte-Dokument (Art `bericht`, Bezug = Auftrag); P4: `GET /api/crm/katalog` mit `ist_kontakte`, `/api/crm/kunden/<nr>/akte` mit `kampagnen`, Ereignisse `posting_kennzahlen` mit `messpunkt: 30`, `auftrag_folge_erledigt`, `auftrag_kundenstimme_entwurf`, `POST /api/crm/auftraege/<nr>/folge-erledigt`, `POST /api/crm/auftraege/<nr>/kundenstimme-entwurf` (Gmail-**Entwurf** in LUNAs Konto, kein Versand); KONZEPT-MAPPE: Ereignisse `konzept_briefing/_idee/_skript/_szene/_szene_erledigt/_szene_entfernt/_dreh/_bild/_freigabe`, Endpunkte `/api/crm/konzept/<beleg>` (+ `/<vorgang>/<teil>`), `/api/crm/konzept-bild/…`, `/api/crm/konzept-pdf/…`, `/api/crm/konzept-versand/…` (Konzept-PDF per Gmail nur nach CEO-Klick, Ablage Firmenakte Art `konzept`); GESPRAECHSLEITFADEN (KUNDEN_CHECKLISTE C2, keine externe Verbindung): Ereignisse `leitfaden_angelegt/_kopf/_antwort/_abgeschlossen/_uebernommen`, Endpunkte `/api/crm/leitfaden/*` und `/api/crm/kunden/<nr>/leitfaeden`, Abschluss-PDF in der Firmenakte (Art `leitfaden`), Uebernahme schreibt `konzept_briefing`, leere Checkliste `/api/crm/leitfaden/vorlage.pdf|docx`; VERTRAGSWERK: Ereignisse `vertrag_vorlage_version/_status`, Endpunkte `/api/crm/vertraege*` (aendern/pruefen nur Modul finanzen); DIGITALER BELEG: Detail-Endpunkte von Angebot/Auftrag/Rechnung liefern zusaetzlich `blatt` (Inhalte wie im PDF, aus `firmendaten.json` Absender/Steuernummer/Bank), neu `GET /api/finanzen/mahnungen/<nr>`; ZAHLUNGSERINNERUNG Z2: Bot schlaegt im 15-min-Poll (08-20 Uhr) einmal je Rechnung die Zahlungserinnerung vor, sobald sie 3 Tage ueberfaellig ist und nichts verschickt wurde (Telegram ✅/❌, Merker `mahnfrage:<re>:0` in der Agenda, Schalter `ZAHLUNGSERINNERUNG_VORSCHLAG=0` schaltet ab), ✅ sendet ueber den Folgemahnungs-Weg, ❌ = `mahnung_ausgesetzt` Stufe 0; ZAHLUNGSERINNERUNG Z1: `mahnung_erstellt` mit `stufe: 0` und Nummer `ZE-JJJJ-NNNN` (ohne Zinsen/Kosten), `GET /api/finanzen/rechnungen/<nr>/mahnung-vorschau?erinnerung=true`, `POST …/mahnung` mit `erinnerung`, Versand ueber die Mahnungs-Endpunkte mit Rechnung als zweitem Anhang, Textbaustein `zahlungserinnerung`; BELEGVERFOLGUNG: `GET /api/crm/belege/<nummer>/verfolgung` (liest nur, Rechnungsteile nur mit Modul finanzen), Feld `korrektur_zu` an Korrektur-Entwurf/-Rechnung; Etappe 31: `POST /api/crm/auftraege` legt einen Auftrag ohne Angebot an (Ereignis `auftrag_angelegt` mit leerem `angebot`); Etappe 29/30: `GET /api/finanzen/zeit` liefert `start_ms`; Ereignisse `lieferung_angelegt/_datei/_entfernt`, `auftrag_status` mit `datum` (Geliefert) bzw. `beauftragt` (wieder geoeffnet), Endpunkte `/api/crm/auftraege/<nr>/lieferungen`, `/api/crm/lieferungen/*`; Etappe 28: Ereignis `rechnung_mahnverfahren` (gerichtliches Mahnverfahren an der Rechnung), `POST /api/finanzen/rechnungen/<nr>/mahnverfahren`; Beleg-Mail-Abruf und Firmenakte pruefen Mail + Anhangtext auf eigene Forderung (`firmenakte.eigene_forderung`) -> Akte statt Beleg; MONETARISIERUNG M8 (keine externe Verbindung): `GET /api/finanzen/kneipen` leitet Kneipen-Listungen aus den festgeschriebenen Rechnungen der Hash-Kette ab (kein eigener Speicher), beim Festschreiben einer Rechnung mit Kneipen-Position zwei To-dos in `todos/log.jsonl` (Quelle `Kneipe:<RE>:app|verlaengern`); die Fan-App selbst wird nie beschrieben; MONETARISIERUNG M6 (keine externe Verbindung): To-dos in `todos/log.jsonl` mit `wiederholung`/`serie`/`tag`/`naechste` (Erledigen legt den Nachfolger an, Kalendertermin wie jedes To-do), `GET/POST /api/aufgaben/vorlagen` (Modul administration), Tageslauf 05:00 im Bot liest den Plan aus der Hash-Kette und legt einmal je Brueckenjob-Gate ein To-do „Teilzeit-Antrag“ an (Quelle `Plan:<Gate>:teilzeit`, Meldung ueber die Outbox), Chat-Werkzeug `todo_anlegen` mit `wiederholung`; TEILRECHNUNG T1 (keine externe Verbindung): Positionen mit `spaeter_am`, Rechnung mit `teil`/`folge_zu`, Ereignis `rechnung_teil_aufgabe` (Verweis auf das To-do in `todos/log.jsonl`, angelegt beim Festschreiben einer Teilrechnung, abgehakt mit der Folgerechnung), `POST /api/finanzen/rechnungen/<nr>/folgerechnung`, `/api/finanzen/uebersicht` liefert `pipeline.reste`; MONETARISIERUNG M2 (keine externe Verbindung): Ereignis `plan_gespeichert` {plan, notiz} in der Hash-Kette (Plan mit Personen-Werten, Annahmen, Gates; letzte Fassung gilt), `GET/POST /api/finanzen/plan`, `POST /api/finanzen/plan/kriterium` (Modul finanzen); MONETARISIERUNG M1 (keine externe Verbindung): Ereignisse `saeule_zugeordnet` {bezug, saeule} und `saeule_stunden` {jahr, monat, person, saeule, minuten} in der Hash-Kette, `GET /api/finanzen/saeulen`, `POST /api/finanzen/saeulen/zuordnen` und `/stunden` (Modul finanzen), aendert keine Buchung und nicht die EUeR; Etappe 27: Plattform-Auszahlungen -- Posten mit Erzielt-Zeitraum aus dem gespeicherten Meta-PDF-Text oder von Hand (Ereignis `eingang_posten`, aendert keine Buchung), `GET /api/finanzen/plattform`, `POST /api/finanzen/belege/<nr>/posten`; Etappe 26: `/api/finanzen/uebersicht` liefert den Zusatz `kalkulatorisch`, `/api/finanzen/journal?format=csv&kalkulatorisch=1` haengt einen getrennten Block an, `/api/finanzen/abschluss/export?kalkulatorisch=1` legt `zusatz/kalkulatorisch.csv` ins ZIP (nie in EUeR/`index.xml`), Browser-Schalter `luna-fin-kalk` (localStorage); Firmenakte ordnet Mails mit Belegnummer im Betreff (AN/AB/RE/RG) der Firma des Belegs zu; Etappe 24: Bot legt im 15-min-Poll Mails mit LUNA in CC/BCC oder vom CEO weitergeleitete Nicht-Beleg-Mails in der Firmenakte ab (`core/firmenakte.mails_pruefen`, Ereignisse `akte_dokument`/`akte_mail_offen`/`akte_mail_zugeordnet`, Dateien als Geschaeftsbrief), Uploads ueber `/api/crm/kunden/<nr>/akte`; Bot legt im 15-min-Poll erledigte Beleg-Mails (Anhang sicher im Kassenbuch) nach `LUNA/Rechnungen|Gutschriften|Doppelt/<Jahr>` ab, entfernt Posteingang/Spam/ungelesen (`messages.modify`, Ordner per `labels.create`, nie loeschen; `core/eingangsbelege.mails_ablegen`, Ereignis `eingang_mail_abgelegt`, Recht `gmail.modify`); Bot kopiert im 15-min-Poll jeden Beleg nach LUNAs Drive `LUNA-Buchhaltung/Belege/<jahr>/` und taeglich ab 03:00 Kette/Katalog/Firmendaten nach `LUNA-Buchhaltung/Stand/<datum>/` (`core/beleg_sicherung.py`, Pruefsummen-Abgleich, nie loeschen) | Gmail, Kalender, Drive, Sheets; Angebots-PDF + Kundenname/-Mail im Entwurf | `GOOGLE_OAUTH_*`, `GOOGLE_CALENDAR_*` | lesen frei; senden/aendern nur mit `bestaetigt=True`; Angebote nur als Entwurf (Senden = CEO in Gmail) |
| All-Inkl-Mailserver (`ALLINKL_SMTP_HOST`/`ALLINKL_IMAP_HOST`, Postfach luna@hanserautisch.de; MAILVERSAND_ALLINKL M1) | `governance/allinkl_mail.py` ueber `channels/web/app.py` (`_versand_google`: alle Kunden-Versandwege, `GET /api/finanzen/kundenversand`, `POST /api/finanzen/kundenversand/testmail`) und `channels/telegram/bot.py` (Folgemahnung) | raus: Kundenmail mit PDF-Anhang (SMTP), dieselbe Mail per IMAP-APPEND in „Gesendet“; zurueck: Status/Ordnerliste und (M2, `core/mail_antworten.py`, 15-min-Poll im Bot) Mails des Posteingangs der letzten 30 Tage nur lesend -- zugeordnete Kundenantworten werden als .eml archiviert (Angebot: `angebot_antwort`/`angebot_mail_archiviert`; sonst Firmenakte `akte_dokument` mit Bezug), Ereignis `mail_antwort`, Telegram-Meldung; KONTAKTE K3: Antworten auf freie Mails an Ansprechpartner (Ereignis `kontakt_mail_gesendet` mit Firma, Ansprechpartner und Kennung) nur ueber `In-Reply-To`/`References` -> Firmenakte mit Feld `ansprechpartner`, Meldung „Antwort von <Name> (<Firma>)“; Dry-Run `GET /api/crm/antworten/trocken` liest nur und schreibt nichts. KONTAKTE K4: freie Mail an Ansprechpartner/Firma aus LUNA-OS (`core/kontakt_mail.py`; `GET /api/crm/kontakt/mail/vorschau`, `POST /api/crm/kontakt/mail/senden`, `GET /api/crm/kontakt/verlauf`) nur ueber All-Inkl (luna@), optional mit Anhaengen aus der Akte derselben Firma; danach .eml + PDF-Ansicht in die Firmenakte (Feld `ansprechpartner`) und Ereignis `kontakt_mail_gesendet`; Schalter `KONTAKT_MAIL=0` sperrt Knopf und Versand. KONTAKTE K5: Absender nils@ ueber `NilsMail` (gleicher Server, eigener Zugang `NILS_MAIL_USER`/`NILS_MAIL_PASSWORT`, optional `NILS_MAIL_ABSENDER`, `NILS_MAIL_NAME`, `NILS_GESENDET_ORDNER`): Senden + Kopie in „Gesendet“ von nils@; Bot-Poll liest im Postfach nils@ nur Mails mit LUNA-Kennung in `In-Reply-To`/`References` (`antworten_pruefen(nur_kontakt=True)`); Verbindungspruefung ohne Versand `GET /api/crm/kontakt/nils/pruefen`; Dry-Run zeigt beide Postfaecher. Die .eml gesendeter Mails landet wie bisher in der Firmenakte | `KUNDENVERSAND`, `ALLINKL_SMTP_HOST`, `ALLINKL_SMTP_PORT`, `ALLINKL_IMAP_HOST`, `ALLINKL_IMAP_PORT`, `ALLINKL_MAIL_USER`, `ALLINKL_MAIL_PASSWORT`, `ALLINKL_ABSENDER`, `ALLINKL_GESENDET_ORDNER`, `KONTAKT_MAIL`, `NILS_MAIL_USER`, `NILS_MAIL_PASSWORT`, `NILS_MAIL_ABSENDER`, `NILS_MAIL_NAME`, `NILS_GESENDET_ORDNER` | senden nur nach CEO-Klick/✅; nur aktiv mit `KUNDENVERSAND=allinkl` |
| All-Inkl-Postfach moin@hsvinside.de (Fanclub, OFC_ROADMAP O0; `HSVINSIDE_IMAP_HOST`) | `governance/allinkl_mail.py` `HsvInsideMail` ueber `channels/web/app.py` (`GET /api/ofc/postfach/pruefen`, `GET /api/ofc/analyse/postfach`) | rein: nur Mails von PayPal/Eventim/HSV (Server-Suche + Absender-Pruefung), nur lesend; Analyse nach Typ mit maskierten Musterzeilen, nichts gespeichert; Fanclub-Ordner `/fanclub_nas` (Mount, nur lesend) -> `core/ofc.py` `ordner_analyse` (`GET /api/ofc/analyse/ordner`, Zahlen ohne Namen); O1: Import (`core/ofc_store.py`, `GET /api/ofc/import/vorschau`, `POST /api/ofc/import`) liest Rechnungen/Tickets des Saison-Ordners in den Speicher `fanclub/log.jsonl` (NAS, nicht im Git, im Backup; Ereignisse `ofc_spiel`, `ofc_ticket`, `ofc_import`), Anzeige `GET /api/ofc/uebersicht`, `GET /api/ofc/spiel/<id>`, Dateien nur zugeordnete `GET /api/ofc/spiel/<id>/datei`; O2: Name je Ticket (`GET /api/ofc/ticket/<nr>/name/vorschau`, `POST /api/ofc/ticket/<nr>/name` mit Bestaetigung, auch Rueckgaengig) -> raus: Ticket-Datei im Fanclub-Ordner umbenennen (nie loeschen), Ereignis `ofc_name` in `fanclub/log.jsonl`; Namensvorschlaege `GET /api/ofc/namen` (Mitgliederliste OM + vergebene Namen); O3: `core/ofc_post.py` liest nur HSV-Mails (`posteingang(nur=hsv.de)`, 60 Tage) mit PDF-Anhaengen (Rechnung/Tickets), legt neue Spielordner (E3) und fehlende Ticket-/Rechnungs-Dateien im Fanclub-Ordner an (nur neu, nie ueberschreiben/loeschen), danach Import; automatisch alle 15 Minuten im Container `luna-os` (Thread, erster Lauf 10 Minuten nach Start, abschaltbar `OFC_AUTO_POST=0`) und per `GET /api/ofc/post/vorschau`, `POST /api/ofc/post`, Status `GET /api/ofc/post/status`, Verwerfen `POST /api/ofc/spiel/<id>/verwerfen` (Ereignisse `ofc_post`, `ofc_spiel` verworfen); O4: `core/ofc_zahlung.py` liest nur PayPal-Mails (`posteingang(nur=paypal.de/.com)`, 120 Tage): eigene Zahlungen an Eventim/HSV (gesendet, Spaeter bezahlen, Abbuchung, Erstattung) -> Ereignis `ofc_zahlung` (Betrag, Datum, Haendler, Bestellnr, Transaktionscode, Spiel; kein Mailtext), automatisch im selben 15-Minuten-Takt, `GET /api/ofc/zahlungen`, `GET /api/ofc/zahlungen/vorschau`, `POST /api/ofc/zahlungen/abholen`, `POST /api/ofc/zahlung/<id>/zuordnen`; Mitgliederzahlungen und andere Haendler werden ignoriert; E1/E2 (2026-11-30): eigene Zahlung von Hand (`POST /api/ofc/spiel/<id>/eigene_zahlung`, Aendern/Zuruecknehmen `POST /api/ofc/zahlung/<id>/hand`, Ereignis `ofc_zahlung` mit `hand`, Weg, Pflichttext und Verlauf), Auslagen `GET /api/ofc/auslagen`, Erstattung einer Kassenbuchung zuordnen `GET/POST /api/ofc/zahlung/<id>/erstattung` (setzt die Kategorie der Buchung auf Tickets, Ereignis `ofc_kasse_kat`), offene Auslagen auch in `GET /api/ofc/kasse` und im Kassenbericht -- nur interner Speicher `fanclub/log.jsonl`, keine neue Verbindung; O5: `core/ofc_eingang.py` liest aus denselben PayPal-Mails die Zahlungseingaenge der Mitglieder (Name, Betrag, Mitteilung, Transaktionscode, Datum; Rueckzahlungen negativ) -> Ereignis `ofc_eingang` (mit Ticket-Zuordnung) und `ofc_alias` (gelernter Zahlername -> Ticketname), automatisch im 15-Minuten-Takt, `GET /api/ofc/eingaenge`, `GET /api/ofc/eingaenge/vorschau`, `POST /api/ofc/eingaenge/abholen`, `POST /api/ofc/eingang/<id>/zuordnen`; keine KI, nichts geht an Mitglieder; O6: `core/ofc_saison.py` -- Abschliessen/Wieder oeffnen verschiebt den Spielordner im Fanclub-Ordner nach/aus `Abgeschlossen/` (nie loeschen/ueberschreiben, Ereignis `ofc_spiel`), `GET/POST /api/ofc/spiel/<id>/abschluss[/vorschau]`; Saison, offene Posten (Text nur zum Kopieren), Statistik `GET /api/ofc/saison`; OFC_MITGLIEDER MV3: Quelle der Mitgliederliste fuer Beitraege, Eingangs-Erkennung, Zahlungsbitten, Ticketversand und Namenssuche ist das LUNA-Verzeichnis (`ofc_verzeichnis.als_mitgliederliste`, Weiche `OFC_MITGLIEDER_QUELLE`, Rueckweg `google`); die Google-Tabelle wird nur noch fuer Import-Vorschau und Abgleich gelesen; OFC_MITGLIEDER MV2: Bearbeiten im LUNA-Verzeichnis (`GET /api/ofc/verzeichnis`, `GET /api/ofc/verzeichnis/<id>` mit Verlauf, `POST /api/ofc/verzeichnis` anlegen/aendern, `POST /api/ofc/verzeichnis/<id>/aufnehmen|kuendigen|wieder`, raus: `GET /api/ofc/verzeichnis/export.csv` als Download), Ereignisse `ofc_verzeichnis`; Gekuendigte gesperrt fuer Zahlungsbitte/Ticketversand und Personensuche; OFC_MITGLIEDER MV0/MV1: Google-Tabelle (nur lesend) -> einmaliger Import ins eigene Verzeichnis (`core/ofc_verzeichnis.py`, Ereignis `ofc_verzeichnis` in `fanclub/log.jsonl`: Name, Anrede, E-Mail, Handy, Adresse, Geburtstag, HSV-Angaben, Mitgliedschaft, Beitrag, Kommentar), `GET /api/ofc/mitglieder/import/vorschau`, `POST /api/ofc/mitglieder/import` (Bestaetigung), Abgleich `GET /api/ofc/mitglieder/abgleich`; bis MV3 lesen alle OFC-Funktionen weiter die Tabelle; TV4: PayPal-Eingang mit Verwendungszweck `<Spieltag>-<Nr>` und genauem Betrag -> Karten automatisch bezahlt (`ofc_eingang.zweck_treffer`); raus: Ticketmail aus moin@ mit PDF-Tickets aus dem Fanclub-Ordner als Anhang und Wallet-Links (`core/ofc_versand.py`, `GET /api/ofc/spiel/<id>/ticketversand`, `POST /api/ofc/spiel/<id>/tickets_senden`), automatisch im 15-Minuten-Lauf von `luna-os` nur mit `OFC_AUTO_TICKETVERSAND=1` (TV8 2026-11-30: auch nach Zuordnung von Hand, Feld `zugeordnet_am` im Ereignis `ofc_eingang`, und nach „bezahlt“ von Hand), Protokoll `ofc_mail` (art tickets); TV3c: Karten von Hand als bezahlt (`POST /api/ofc/tickets/bezahlt`, Ereignis `ofc_bezahlt`, keine Kassenbuchung); OFC_PORTAL MP1a: Begleitkarte je Ticket (Ereignis `ofc_inhaber` mit `begleit`/`inhaber` ueber `POST /api/ofc/ticket/<nr>/name`, Vorschlag `bestellt_ueber` in `GET /api/ofc/namen`; Zahlungsbitte/Ticketmail weiter je Besteller); TV3b: externe Personen (Vorname, Nachname, E-Mail, Nummer `G<n>`) als Ereignis `ofc_person` in `fanclub/log.jsonl` (ueber `POST /api/ofc/ticket/<nr>/name` mit `extern`, Liste in `GET /api/ofc/namen`); TV3 (`OFC_TICKETVERSAND_ROADMAP.md`): raus: Zahlungsbitte je Mitglied/Person und Spiel per SMTP aus moin@hsvinside.de an die Adresse aus der Mitgliederliste (`core/ofc_versand.py`, `GET /api/ofc/spiel/<id>/zahlungsbitten`, `POST /api/ofc/spiel/<id>/zahlungsbitte` nur nach Bestaetigung; Text: Spiel, Karten, Betrag, Verwendungszweck `<Spieltag>-<Nr>`, PayPal moin@), Kopie per IMAP in „Gesendet“, Protokoll `ofc_mail` in `fanclub/log.jsonl`; Schalter `OFC_MAILVERSAND`, optional `HSVINSIDE_SMTP_HOST`/`HSVINSIDE_SMTP_PORT`/`HSVINSIDE_GESENDET_ORDNER`; Mail-Ablage (2026-11-30, `core/ofc_ablage.py`, Schalter `OFC_MAIL_ABLAGE`): im 15-Minuten-Lauf zuletzt -- liest nur INBOX (`posteingang(nur_ordner=INBOX)`), raus: erledigte Mails per `HsvInsideMail.ablegen` als gelesen markieren und per IMAP `UID MOVE` nach `LUNA/<PayPal|HSV-Tickets>/<Jahr>` (nie loeschen), Ereignis `ofc_mail_abgelegt` (Message-ID, Art, Ordner) in `fanclub/log.jsonl`, Zaehlung `GET /api/ofc/mail_ablage/vorschau`; Seit 2026-11-26 liest `HsvInsideMail.posteingang` **alle Ordner** des Fanclub-Postfachs (IMAP LIST, ohne Papierkorb/Spam/Gesendet/Entwuerfe, Dubletten per Message-ID), weiter nur lesend und nur erlaubte Absender; TV1/TV2 (`OFC_TICKETVERSAND_ROADMAP.md`): im selben 15-Minuten-Lauf (`ofc_post.lauf`, dieselben HSV-Mails) liest `core/ofc_wallet.py` Wallet-Links aus dem Mailtext und ordnet sie nur ueber die Ticketnummer im Link zu -> Ereignis `ofc_wallet` in `fanclub/log.jsonl` (Link nur fuer den CEO sichtbar, nie im Log), Nachholen `POST /api/ofc/wallet/abholen` (bis 365 Tage), Handeintrag `POST /api/ofc/ticket/<nr>/wallet`; Mitgliedsnummer je Ticket (`ofc_mitglied`, ueber `POST /api/ofc/ticket/<nr>/name` mit `mitglied`), Tickets je Mitglied `GET /api/ofc/mitglied/<nr>/tickets`, Spieltag je Spiel aus `core/ofc_spielplan.py` (feste Datei, keine Verbindung) oder von Hand `POST /api/ofc/spiel/<id>/spieltag`; TV0 (`OFC_TICKETVERSAND_ROADMAP.md`): `core/ofc_wallet.py` `analyse` liest dieselben HSV-Mails (nur lesend, bis 365 Tage) zusaetzlich auf Links im Mailtext und `.pkpass`-Anhaenge und zaehlt sie je Ticket (`GET /api/ofc/analyse/wallet`, nur CEO, nichts gespeichert, Bericht ohne Links/Namen/Mailtext; Adress-Abdeckung aus der Mitgliederliste nur als Zahlen); raus: Export `GET /api/ofc/export.csv` und `GET /api/ofc/export.pdf` (Download im Browser des CEO); OFC-Kasse KA0-KA5 (`OFC_KASSE_ROADMAP.md`): `core/ofc_beitraege.py` -- Soll je Mitglied aus der Mitgliederliste (nur lesend, `GET /api/ofc/beitraege`), Beitragserkennung im 15-Minuten-Lauf der Eingaenge (Mitgliederliste geht nur lesend mit), Art je Eingang `POST /api/ofc/eingang/<id>/art` (Ereignisse `ofc_eingang` art/beitrag, `ofc_beitrag_alias`), Status per Klick `POST /api/ofc/beitrag` (`ofc_beitrag`), Hinweis `GET /api/ofc/beitraege/hinweis`, raus: `GET /api/ofc/beitraege/export.csv|.pdf`; `core/ofc_kasse.py` -- Kassenbuch `GET /api/ofc/kasse`, Handbuchung mit Beleg `POST /api/ofc/kasse/buchung` -> `fanclub/belege/` (nur neu), Storno/Kategorie/Anfangsbestand (`ofc_kasse`, `ofc_kasse_kat`, `ofc_kasse_start`), Beleg `GET /api/ofc/kasse/beleg/<id>`; `core/ofc_kasse_import.py` -- rein: PayPal-Kontoauszug als CSV vom CEO hochgeladen (`POST /api/ofc/kasse/import/vorschau` ohne Speichern, `POST /api/ofc/kasse/import` -> Original unveraendert nach `fanclub/importe/`, Buchungen `ofc_kasse` mit import_id, `ofc_kasse_import`), Liste/Storno `GET /api/ofc/kasse/importe`, `POST /api/ofc/kasse/import/<id>/storno`; Kassenbericht `GET /api/ofc/kasse/bericht`, raus: `GET /api/ofc/kasse/bericht.pdf|.csv`; Einstellung `OFC_BEITRAG_AB` (erstes erfasstes Beitragsjahr); OFC_PORTAL MP1: Ticket uebertragen (`core/ofc_uebertragen.py`, `GET /api/ofc/ticket/<nr>/uebertragen/vorschau`, `POST /api/ofc/ticket/<nr>/uebertragen`, Ereignis `ofc_uebertragung`, Datei-Umbenennung wie O2); MP0a: Satzung (`core/ofc_satzung.py`, `GET /api/ofc/satzung`, `GET /api/ofc/satzung/<id>/pdf`, `GET /api/ofc/satzung/logo.png`, `POST /api/ofc/satzung/import|logo|entwurf`, `POST /api/ofc/satzung/<id>/paragraph|freigeben`, Ereignisse `ofc_satzung`/`ofc_satzung_freigabe`, Logo `fanclub/satzung/logo.png`); MP3 Mitgliedsantrag (`core/ofc_antrag.py`, Schalter `OFC_PORTAL_AN`, Link-Adresse `OFC_PORTAL_URL`): rein: Auftraege des Formular-Containers aus `ofc_portal_daten/queue/eingang/` (alle 3 s, Thread in `luna-os`), offene Antraege in `ofc_portal_daten/offen/` (Token nur gehasht), raus: Auszug `ofc_portal_daten/auszug/` (gueltige Satzung als JSON/PDF, Logo), Ergebnis der Bestaetigung nach `ofc_portal_daten/queue/ergebnis/`, Mails aus moin@ an die Antragsadresse: M1 Bestaetigungslink und M2 Eingang mit Satzung als PDF automatisch (hoechstens 2 je Adresse/Tag, 30 je Stunde), M3 Willkommen (anteiliger Beitrag, Verwendungszweck `Jahr-Nummer`) und M4 Absage nur nach CEO-Klick (`GET /api/ofc/verzeichnis/<id>/willkommen`, `POST /api/ofc/verzeichnis/<id>/aufnehmen|ablehnen` mit `mail`), Ereignisse `ofc_verzeichnis` (Status `anfrage`/`abgelehnt`, Quelle `formular`), `ofc_antrag`, `ofc_mitglied_mail` (ohne Mailtext); Glocke `GET /api/handlungsbedarf` zaehlt neue Formular-Antraege (ohne Namen); Beitragseingang mit Verwendungszweck `<Jahr>-<Nr>` wird automatisch zugeordnet (`ofc_beitraege.zweck_beitrag`); MP2 Mitgliederbereich (`core/ofc_bereich.py`, gleiche Warteschlange): rein: Auftraege `login` (E-Mail), `login_einloesen` (Link-Token + Hash der Sitzung), `abmelden`; Anmelde-Links nur gehasht in `ofc_portal_daten/login/links.json` (nur LUNA, 15 min, einmalig, 3 je Adresse/Stunde), raus: M5 Anmelde-Link aus moin@ nur an hinterlegte Adressen aktiver Mitglieder, Auszug je Mitglied `ofc_portal_daten/auszug/m/<nr>.json` (eigene Stammdaten, nur bezahlte Tickets, eigene Ticketzahlungen und Beitraege, WhatsApp-Links), PDF-Kopien bezahlter Tickets kommender Spiele `auszug/t/` (Originale bleiben im Fanclub-Ordner), Sitzungen nur als Hash `auszug/sitzungen.json`; Status `GET /api/ofc/bereich`, WhatsApp-Links `POST /api/ofc/bereich/whatsapp` (Ereignis `ofc_einstellung`, nur NAS); MP4/MP5: Auftraege `daten` (Handy, Adresse, HSV-Angaben, anderer Fanclub -> `ofc_verzeichnis` mit `von` `portal:<nr>`), `mail_aendern`/`mail_bestaetigen` (Links gehasht in `ofc_portal_daten/login/mailwechsel.json`, 24 h; raus: M6 an die neue, M7 an die alte Adresse), `kuendigung` (Vermerk `kuendigung_angefragt`, raus: M8); LUNA-OS `GET /api/ofc/bereich/kuendigung/<id>` (Vorschau M9), `POST /api/ofc/bereich/kuendigung/<id>/bestaetigen|ablehnen` (Archiv, unbezahlte Karten kommender Spiele `ofc_mitglied` leer, raus: M9), `POST /api/ofc/bereich/mailwechsel/<kennung>/sperren`; Glocke zaehlt Kuendigungsanfragen; MP9 HSV-OFC-Seite und Bewerbungsstand (`core/ofc_hsv.py`, Schalter `OFC_HSV_AN`): rein: einmal taeglich ab 07:00 im 15-Minuten-Lauf (und per `POST /api/ofc/hsv/pruefen`) die feste Seite `https://www.hsv.de/fans/fankultur-und-fanclubs/offizielle-fanclubs/ofc-ticketbestellungen` **ueber den Netz-Agenten** (Auftragsart `seiten`, Rohinhalt, regelbasiert ausgewertet, kein Modell) -> Ereignis `ofc_hsv_angebot` (Spieltag, Heim/Auswaerts, Gegner, Zeitraum, Status, Frist, Formular-Link nur von umfrage.hsv.de/hsv.de); HSV-Mails ohne Ticket-PDF aus moin@ (`posteingang(nur=hsv.de/service.hsv.de)`, 60 Tage, rueckwirkend bis 365) -> Ereignis `ofc_hsv_mail` (Art, Spieltag, Anzahl, Bestellfenster; kein Mailtext), Hand-Stand `POST /api/ofc/hsv/stand/<kennung>` (`ofc_hsv_stand`), Laeufe `ofc_hsv_lauf`; raus: To-do fuer den CEO bei neuem Bewerbungsformular (`todos/log.jsonl`, Quelle OFC), Glocke zaehlt offene Bewerbungen; Anzeige `GET /api/ofc/hsv`, Vorschau `GET /api/ofc/hsv/mails/vorschau` (Betreff + erkannte Felder) | `HSVINSIDE_IMAP_HOST`, `HSVINSIDE_IMAP_PORT`, `HSVINSIDE_MAIL_USER`, `HSVINSIDE_MAIL_PASSWORT`, `HSVINSIDE_ABSENDER`, `OFC_NAS_ORDNER`, `OFC_SAISON`, `OFC_AUTO_POST`, `OFC_BEITRAG_AB`, `OFC_PORTAL_AN`, `OFC_PORTAL_URL` | nur lesen; nur CEO; getrennt von der Buchhaltung |
| Google-Tabelle „Mitgliedschaftsanfrage“ (Fanclub-Mitgliederliste, OFC_ROADMAP OM; mit LUNAs Google-Konto nur lesend geteilt) | `core/ofc_mitglieder.py` `lesen` ueber `channels/web/app.py` (`GET /api/ofc/mitglieder`) mit dem vorhandenen Google-Zugang (`governance/google_workspace.py` `GoogleAuth`) | rein: Blatt „Formularantworten 1“ (alle Spalten) per Sheets `values.get`, Tabelle per Drive `files.list` gefunden; nur Lese-Aufrufe; nichts auf Platte (5 Minuten im Prozess-Speicher); keine KI | `OFC_MITGLIEDER_TABELLE`, `OFC_MITGLIEDER_BLATT` (beide optional) | nur lesen; nur CEO; getrennt von der Buchhaltung |
| Anthropic (SDK) | `core/hoa_conversation.py`, `core/backends.py`, `core/execution_live.py`, `governance/web_research.py`, `core/ig_analyse.py` | Prompts, Kontext, DM-Inhalte / Antworten | `ANTHROPIC_API_KEY` | lesen; Execution schreibt Code in `.worktrees/` |
| `accounts.google.com` | `deploy/google_oauth_neu.py` (nur von Hand auf dem MACO470, BF-33) | Google-Anmeldelink fuer die CEO-Zustimmung; neuer Refresh-Token landet nur in `orchestrator/.env` (MACO470 + NAS) | `GOOGLE_OAUTH_CLIENT_ID`/`_SECRET` | Zustimmung durch den CEO im Browser |
| `generativelanguage.googleapis.com` | `core/model_router.py` (Fallback), `cutter/gemini_video.py`, `cutter/reel_tag.py`, `core/ig_analyse.py`, `core/kennzahlen_lesen.py` (Insights-Screenshots, P2), `core/clo_pruefung.py` (CLO-Pruef-Lauf der Vertragsvorlagen, nur Vertragstexte, einmalig per Skript 2026-10-05, Modell `gemini-pro-latest`), `scripts/routing_probelauf.py` (Routing-Probelauf: nur Testfragen, System-Prompt, Werkzeug-Beschreibungen; manuell), `core/videograf.py` (Videograf-Vorschlaege aus der Konzept-Mappe: Briefing ohne Freigabe-Personen/Notizen, Idee/Skript, Szenen, Drehort/-zeit -- ohne Kontaktdaten), `core/ideen_vorschlag.py` (KUNDEN_CHECKLISTE C3, `POST /api/crm/konzept-ideen/<vorgang>`: Briefing ohne Freigabe-Personen/Notizen, Kampagnentitel, Leistungen, Titel vorhandener Ideen; seit CLAUDE_AKTIV ueber Claude Sonnet 5.5, Kosten im Kostenlog Quelle `konzept_ideen`), `core/contentplan.vorschlag` (`POST /api/contentplan/vorschlag`, CONTENT_PLAN C3: Zeitraum, eigene Plan-Titel, Feiertage/Anlaesse; Kunden-Postings und Drehs nur als „Kunden-Posting“/„Kundendreh“ ohne Namen) | Prompts, Screenshots, **Videoclips** (nur mit `CUTTER_VIDEO_KI=1`) | `GEMINI_API_KEY` (LUNA liest ihn nur ueber `claude_api.gemini_key`; `GEMINI_AUS=1` schaltet alle LUNA-Wege ab, CLAUDE_AKTIV C4) | lesen; Upload zu Google |
| `www.gesetze-im-internet.de` | `core/rechtsquellen.py` (CLO_AUSBAU C3: Bot-Nachtlauf 04:30, seit AGENTEN_AUSBAU A2 ueber alle `skills/*/*/quellen.md` (CLO, CFO, CISO, CHRO), ~33 Seitenabrufe; Erstabruf am 2026-10-05) | keine (nur Abruf oeffentlicher Gesetzestexte) | -- | nur lesen; meldet Aenderungen, aendert keine Skills |
| OpenAI (SDK) | Fallback in `core/model_router.py`, `core/ig_analyse.py` | Prompts | `OPENAI_API_KEY`, `IG_ANALYSE_*` | lesen |
| `api.deepgram.com` | `bot.py` (Sprachnachrichten und Audio-Dateien in Telegram -> Text, JARVIS_ALLTAG J1: erkannter Text geht wie getippt an LUNA (kein Echo mehr), Fehler nie als Text an LUNA), `cutter/transkription.py` (3. Fallback), Voice | Audio / Transkript | `DEEPGRAM_API_KEY` | lesen |
| `api.elevenlabs.io`, Cartesia (SDK) | `core/alltag.py` (`elevenlabs_tts`, genutzt von `channels/web/app.py` `/api/tts`; das Morgen-Briefing als Sprachnachricht laeuft seit J2b lokal ueber den Sprach-Arbeiter, Abschnitt 5), `channels/voice/pipeline.py` | LUNAs Antworttext / Audio | `ELEVENLABS_API_KEY`, `CARTESIA_API_KEY` | lesen |
| `api.search.brave.com` | `governance/web_research.py`; seit Etappe 22 auch `core/firmendaten.py` (Web-App auf Knopfdruck, Bot sonntags bis 8 Firmen) | Suchanfragen („<Firmenname> Impressum“) | `BRAVE_API_KEY` | lesen |
| Modell-Radar-Quellen (MODELL_RADAR R1, oeffentlich, einmal taeglich, eigener User-Agent, robots.txt beachtet): `www.anthropic.com`, `platform.claude.com`, `openai.com`, `developers.openai.com`, `deepmind.google`, `blog.google` (KI-Blog und seit 2026-11-15 Entwickler-Feed `technology/developers/rss/` statt `ai.google.dev`, BF-97), `ai.meta.com`, `mistral.ai`, `github.com` (Release-Feeds DeepSeek/Ollama), `qwenlm.github.io`, `developer.nvidia.com`, `blogs.nvidia.com`, `azure.microsoft.com`; xAI ueber die Brave-Suche | `core/modell_radar.py` (Bot `_start_radar_loop`) | keine (nur Abrufe) | – | lesen |
| `artificialanalysis.ai` (Gratis-API `/api/v2/language/models/free`, seit 2026-11-15 statt der am 04.11. abgeschalteten `/api/v2/data/llms/models` (BF-97); seitenweise, ca. 4 Abrufe/Tag bei 100/Tag erlaubt, Quellenangabe Pflicht) | `core/modell_radar.py` (Bot, MODELL_RADAR R2) | keine | `ARTIFICIALANALYSIS_API_KEY` (nur NAS-.env) | lesen |
| `ollama.com/library` (oeffentliche Modell-Bibliothek: Name, Kurzbeschreibung, Faehigkeiten, Groessen, Aktualitaet; robots.txt erlaubt `/library`) | `core/modell_radar.py` (Bot, MODELL_RADAR R4, einmal taeglich) | keine | – | lesen |
| Fritz!Box im Heimnetz (`FRITZBOX_URL`, Standard `http://192.168.178.1:49000`, TR-064/SOAP, FRITZ!Box 7530 AX) | `core/netzwerk.py` (Bot, NETZWERK_WACHE N1) -- **nur feste Lese-Allowlist** (`FRITZ_LESEN`: Geraeteliste, Portfreigaben, Internet-Status/IP, Update, Fernzugang, UPnP, WLAN) | keine (nur Abfragen) | `FRITZBOX_USER`, `FRITZBOX_PASSWORD` (nur NAS-.env) | lesen |
| NAS-DSM im Heimnetz (`DSM_URL`, Standard `http://192.168.178.129:5000`, DSM-Web-API) | `core/netzwerk.py` (Bot taeglich 06:00, NETZWERK_WACHE N2) -- Lese-Allowlist `DSM_LESEN` (System, Speicher/Platten, Update, Sicherheitsberater, Auto-Block, Verbindungsprotokoll) | Anmeldedaten (Passwort im POST-Body) | `DSM_USER`, `DSM_PASSWORD` (nur NAS-.env) | lesen |
| Eigene Adresse `os.hanserautisch.synology.me` (TLS-Zertifikat ueber `NETZWERK_ZERT_ADRESSE` = NAS, DNS-Aufloesung) | `core/netzwerk.py` (Bot taeglich 06:00, N3) | keine | – | lesen |
| Websites der Geschaeftspartner (Impressum) | `core/firmendaten.py` (KUNDEN_FINANZEN Etappe 22; IMPRESSUM_SUCHE I1: `POST /api/crm/impressum-suche` mit vom CEO eingegebenem Link, nur Vorschlag ohne Speichern) | GET der Impressums-Seite (nur Firmen, nie Privatpersonen, nur dieselbe Website, max. 800 KB; seit I1 **nur oeffentliche http(s)-Adressen** -- keine privaten/lokalen IPs, nur Port 80/443, Umleitungen ebenso geprueft) / oeffentliche Pflichtangaben als Vorschlag (Ereignis `firma_recherche`; I1 ohne Ereignis) | – | lesen |
| `nominatim.openstreetmap.org` | `core/routen.py` (KUNDEN_FINANZEN Etappe 25; Web-App/Bot beim Buchen einer Fahrt; JARVIS_ALLTAG J3: Ort eines heutigen Kalendertermins fuer die Abfahrts-Erinnerung) | Adresse des Drehs bzw. der Firma und die eigene Firmenadresse (Start) / Koordinaten, zwischengespeichert in `buchhaltung/geocache.json`; max. 1 Anfrage/s, eigener User-Agent | – (oeffentlich) | lesen |
| `router.project-osrm.org` | `core/routen.py` (Etappe 25; JARVIS_ALLTAG J3: Bot-Abfahrts-Erinnerung, `fahrzeit_min`, nur Termine von heute mit Ort, hoechstens 6 Std. vorher) | nur Koordinaten Start/Ziel / Strassenstrecke in Metern bzw. Fahrzeit (Auto, ohne Live-Verkehr) | – (oeffentlich) | lesen |
| `data-api.ecb.europa.eu` | `core/wechselkurse.py` (KUNDEN_FINANZEN Etappe 20; Web-App nach Beleg-Upload, Bot im 15-min-Poll) | Waehrung + Zeitraum (keine Belegdaten) / EZB-Referenzkurse (CSV), zwischengespeichert in `buchhaltung/wechselkurse.json` | – (oeffentlich) | lesen |
| `api.github.com` | `governance/github_watch.py` (Watch-Loop) | Topic-Suche / Repos | `GITHUB_TOKEN` (optional) | lesen |
| github.com (git) | `core/execution_live.py`, `core/hoa_tools.py` (`antrag_pushen`); Werkbank per Deploy-Key | Branches | `GITHUB_TOKEN` / `~/.ssh/github` | **schreiben** (Push) |
| `api.osv.dev` | `core/security_agent.py` (nur Tool `sicherheits_audit`, nicht im 04:00-Lauf) | Paket + Version / Schwachstellen | – | lesen |
| `paper-api.alpaca.markets` | `investment/broker.py` | **Orders (Paper)** / Konto, Positionen | `ALPACA_API_KEY`, `ALPACA_API_SECRET` | schreiben (Paper) |
| `finnhub.io`, `www.alphavantage.co`, `financialmodelingprep.com`, `api.coingecko.com`, `data.sec.gov` | `investment/providers.py` | Symbole / Kurse, News, Insider, Filings | `FINNHUB_API_KEY`, `ALPHAVANTAGE_API_KEY`, `FMP_API_KEY`, `SEC_EDGAR_USER_AGENT` | lesen |
| Supabase (`SUPABASE_URL`, PostgREST) | `governance/supabase.py` — **nur auf der NAS** | Zeilen (Abschnitt 2) | `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | lesen + schreiben |
| LUNA-OS (`LUNA_OS_URL`) | `cutter/luna_bridge.py` (MACO470 -> NAS) | Queue, Status, Reels (Abschnitt 5) | `LUNA_OS_URL`, `LUNA_OS_USER`, `LUNA_OS_PASSWORD` | lesen + schreiben |
| `esm.sh` | `channels/voice/static/app.js` (Browser) | – / JS-Module | – | lesen (Client) |
| **Ollama (lokal)** `http://192.168.178.184:11434/v1` (MACO470, nur LAN) | `core/lokal_llm.py` ueber `core/model_router.py` (Chat) und `core/backends.py` (Fachagenten/Jobs); seit JARVIS J8 auch `/api/embed` mit dem Suchmodell `qwen3-embedding:0.6b` (`core/lokal_llm.einbetten` ueber `core/gedaechtnis.py`, aufgerufen von `brain_suchen` und dem Bot-Takt `gedaechtnis-loop`) | Prompts, Kontext, Werkzeugliste / Antworten; J8: Kurztexte der Vorgaenge (Firmen, Akte, Angebote, Auftraege, Rechnungen, Belege, To-dos, Wissen, Research, Antraege) und Suchfragen / Vektoren — **bleibt im Haus** | `LOCAL_LLM_BASE_URL`, `LOCAL_LLM_MODEL`, `LOCAL_LLM_CHAT`, `LOCAL_LLM_FACHAGENTEN`, `LOCAL_LLM_TIMEOUT`, `LOCAL_LLM_MAX_TOKENS` | lesen; je Bereich `zuerst`/`zuletzt`/`aus` |

Live-Zahlen (AK5/AK6): derselbe Abruf mit `art=live` im Takt (Standard 15 Minuten, 5-60, Einstellung `app_kennzahlen/live_einstellung.json` aus `luna-os`) im Thread `app_kennzahlen` von `luna-telegram` -> `app_kennzahlen/live.json` (letzter Stand, ersetzt) und `app_kennzahlen/live_verlauf/<tag>.jsonl` (Summen je Kennzahl, nach 7 Tagen geloescht), getrennt von den Tageswerten; Anzeige `GET /api/app-kennzahlen/live`, Status `GET /api/app-kennzahlen/live/status`, `POST /api/app-kennzahlen/live/einstellung`, Abgleich `POST /api/app-kennzahlen/live/abgleich`; Schalter `APP_KENNZAHLEN_LIVE`. Hanserautisch-App (`APP_KENNZAHLEN_ROADMAP.md`, AK1-AK3): `orchestrator/core/app_kennzahlen.py` ruft nur per HTTPS-GET die
Function `luna-kennzahlen` im Supabase-Projekt der App ab (Host `yygrgcvepxrfbiaxvrmb.supabase.co`, eigenes Lese-Token
`HANSERAUTISCH_LUNA_API_TOKEN` nur aus der Umgebung, kein Datenbank-Zugang). Rein: nur Tagessummen (keine Konten, Namen,
Inhalte) -> Archiv `app_kennzahlen/log.jsonl` (Upsert nach `stand`, Abruf-Protokoll nur mit Zaehlungen, Meldungs-Vermerke).
Taeglich ab 06:30 Berlin im Container `luna-telegram` (Thread `app_kennzahlen`, bei leerem Archiv sofort; Wiederholung nach
5/15/45 Minuten; aus mit `APP_KENNZAHLEN_AN=0`), von Hand `POST /api/app-kennzahlen/abrufen` in `luna-os`. Raus: Kachel
„Hanserautisch-App“ (`GET /api/app-kennzahlen`, `GET /api/app-kennzahlen/status`, Abgleich `POST /api/app-kennzahlen/abgleich`,
nur CEO), Telegram-Meldungen (Outbox, `quelle=app_kennzahlen`, nicht ins Morgen-Briefing, nicht in den Chat-Verlauf, von den
Chat-Werkzeugen `benachrichtigungen_zeigen`/`meldung_details` ausgeblendet) und Stoerungshinweis in der Glocke. Die Zahlen gehen
an kein KI-Modell.

Nicht angebunden, obwohl erwaehnt: AgentOps (nur Key-Check/Dienste-Register). Ollama steht nicht im Doku-Check-Block, weil
der Code es nur ueber die `.env`-Adresse (IP) anspricht.

```doku-check:hosts
www.hsv.de                     # OFC_PORTAL MP9: feste HSV-OFC-Seite, nur ueber den Netz-Agenten (Auftragsart seiten)
ollama.com                     # Modell-Radar R4: oeffentliche Modell-Bibliothek (Liste, einmal taeglich)
ai.meta.com                    # Modell-Radar (MODELL_RADAR R1/R2)
artificialanalysis.ai          # Modell-Radar (MODELL_RADAR R1/R2)
azure.microsoft.com            # Modell-Radar (MODELL_RADAR R1/R2)
blog.google                    # Modell-Radar (MODELL_RADAR R1/R2)
blogs.nvidia.com               # Modell-Radar (MODELL_RADAR R1/R2)
deepmind.google                # Modell-Radar (MODELL_RADAR R1/R2)
developer.nvidia.com           # Modell-Radar (MODELL_RADAR R1/R2)
developers.openai.com          # Modell-Radar (MODELL_RADAR R1/R2)
mistral.ai                     # Modell-Radar (MODELL_RADAR R1/R2)
openai.com                     # Modell-Radar (MODELL_RADAR R1/R2)
platform.claude.com            # Modell-Radar (MODELL_RADAR R1/R2)
qwenlm.github.io               # Modell-Radar (MODELL_RADAR R1/R2)
www.anthropic.com              # Modell-Radar (MODELL_RADAR R1/R2)
api.telegram.org
graph.facebook.com
yygrgcvepxrfbiaxvrmb.supabase.co   # APP_KENNZAHLEN: Function luna-kennzahlen der App (nur GET, Lese-Token)
www.googleapis.com
oauth2.googleapis.com
accounts.google.com
generativelanguage.googleapis.com
api.deepgram.com
api.elevenlabs.io
data-api.ecb.europa.eu
nominatim.openstreetmap.org
router.project-osrm.org
api.github.com
api.osv.dev
paper-api.alpaca.markets
finnhub.io
www.alphavantage.co
financialmodelingprep.com
api.coingecko.com
data.sec.gov
os.hanserautisch.synology.me   # Standardwert/Doku fuer LUNA_OS_URL
esm.sh
```

Hosts, die im Code nur als Link, Schema, Mock oder Test vorkommen (kein Datenfluss):

```doku-check:hosts-ignoriert
schemas.xmlsoap.org            # SOAP-Namensraum im Fritz!Box-Aufruf (NETZWERK_WACHE), nie abgerufen
www.google.com                 # Google-Maps-Routenlink in der Abfahrts-Erinnerung (core/alltag.py, J3), nur angezeigt, nie abgerufen
chat.whatsapp.com              # WhatsApp-Einladungslinks des Fanclubs (OFC_PORTAL E17, core/ofc_bereich.py), nur in Mails/Portal angezeigt, nie abgerufen
schemas.openxmlformats.org     # Word-Namensraum in scripts/kunden_checkliste_dokument.py (.docx), nie abgerufen
purl.org                       # Dublin-Core-Namensraum in scripts/kunden_checkliste_dokument.py (.docx), nie abgerufen
aistudio.google.com            # Konto-Link in der Anbieter-Liste (dienste_register.py), nur angezeigt, nie abgerufen
api-dashboard.search.brave.com # Konto-Link in der Anbieter-Liste (dienste_register.py), nur angezeigt, nie abgerufen
app.agentops.ai                # Konto-Link in der Anbieter-Liste (dienste_register.py), nur angezeigt, nie abgerufen
app.alpaca.markets             # Konto-Link in der Anbieter-Liste (dienste_register.py), nur angezeigt, nie abgerufen
console.anthropic.com          # Konto-Link in der Anbieter-Liste (dienste_register.py), nur angezeigt, nie abgerufen
console.cloud.google.com       # Konto-Link in der Anbieter-Liste (dienste_register.py), nur angezeigt, nie abgerufen
console.deepgram.com           # Konto-Link in der Anbieter-Liste (dienste_register.py), nur angezeigt, nie abgerufen
developers.facebook.com        # Konto-Link in der Anbieter-Liste (dienste_register.py), nur angezeigt, nie abgerufen
elevenlabs.io                  # Konto-Link in der Anbieter-Liste (dienste_register.py), nur angezeigt, nie abgerufen
kas.all-inkl.com               # Konto-Link in der Anbieter-Liste (dienste_register.py), nur angezeigt, nie abgerufen
platform.openai.com            # Konto-Link in der Anbieter-Liste (dienste_register.py), nur angezeigt, nie abgerufen
play.cartesia.ai               # Konto-Link in der Anbieter-Liste (dienste_register.py), nur angezeigt, nie abgerufen
supabase.com                   # Konto-Link in der Anbieter-Liste (dienste_register.py), nur angezeigt, nie abgerufen
github.com                     # Anzeige-Links in github_watch
instagram.com                  # nur Beispiel im Signatur-Hinweis (Links schreibt der CEO selbst; kein Abruf)
www.sec.gov                    # Anzeige-Links
www.tradingview.com            # Anzeige-Links
www.coingecko.com              # Registrierungs-Link
site.financialmodelingprep.com # Registrierungs-Link
json.schemastore.org           # SARIF-Schema
omr.com                        # Quellen-Link im Angebots-/Preislisten-PDF (Etappe 16), keine Verbindung
canva.link                     # Canva-Praesentation als Link in Angebots-PDF/Mail (ANGEBOT_PRAESENTATION), keine Verbindung
sarifweb.azurewebsites.net     # SARIF-Schema
www.w3.org                     # SVG-Namespace
www.apple.com                  # plist-DTD
mock.*                         # Mock-Clients
*.test                         # Test-/Mock-Hosts
*.example
```

## 2. Supabase-Tabellen

Nur die NAS-Container haben den Supabase-Key; der MACO470 bewusst nicht (er geht ueber die LUNA-OS-API).

| Tabelle | Schreibt | Liest | Schema |
|---|---|---|---|
| `luna_os_users` | `core/team_auth.py` | Login (`team_auth.py`) | `docs/hcc_k4_luna_os_users.sql` |
| `luna_os_prefs` | `channels/web/app.py` (`/api/prefs`) | web | `docs/hcc_luna_os_prefs.sql` |
| `luna_cutter_jobs` | web (`/api/cutter/*`) | web; Bot nur ueber lokalen Cache | `docs/hcc_k5_cutter_jobs.sql` |
| `crm_companies`, `crm_messages`, `crm_todos` | `core/crm_projection.py` (Write-through aus CrmStore) | `core/crm_sync.py` (15-min-Takt) | `docs/crm_supabase_schema.sql` |
| `inv_features`, `inv_forecasts`, `inv_actuals`, `inv_deviations`, `inv_model_runs` | `investment/loop_store.py` (best effort) | lokal zuerst | `docs/hcc_inv_loop.sql` |
| `trend_signals`, `ideas`, `content_drafts` | Content-Feed 07:00 (`core/hoa_tools.py`), web | web | **keine SQL-Datei** (Bestand aus HCC) |
| `sources`, `ai_intel_items` | web (Status-Aenderungen) | web | **keine SQL-Datei** (Bestand aus HCC) |

Vorsicht Namensfalle: `investment/store.py` fuehrt ebenfalls `TABELLEN` — das sind Event-Typen im
JSONL-Log, keine Supabase-Tabellen.

```doku-check:tabellen
luna_os_users
luna_os_prefs
luna_cutter_jobs
crm_companies
crm_messages
crm_todos
inv_features
inv_forecasts
inv_actuals
inv_deviations
inv_model_runs
trend_signals
ideas
content_drafts
sources
ai_intel_items
```

## 3. Lokale Speicher (Live-Daten auf der NAS)

Pfade relativ zum Repo-Root; auf der NAS `/volume1/docker/ki-unternehmen`, in **beiden** Containern als
`/app` gemountet. „Deploy-Schutz" = von `deploy/sync-to-nas.sh` ausgenommen; „Backup" = in der Liste von
`deploy/backup-from-nas.sh`. Seit 2026-09-25 (BF-03/BF-04) ist jede Luecke ein Fehler im Doku-Check; bewusst
ungesicherte Speicher stehen im Block `ohne-backup` unten.

| Speicher | Schreibt | Liest | Deploy-Schutz | Backup |
|---|---|---|---|---|
| `antraege/log.jsonl` | Bot, Web, Voice | alle | ja | ja |
| `lieferungen/<Auftrag>/` (Videos, Bilder, PDF, ZIP) | Web (`PUT /api/crm/lieferungen/upload/<id>/<teil>`, `POST .../fertig`; Etappe 30) | Web (`/api/crm/lieferungen/<id>/datei/<i>`, Auftrag, Firmenakte) | ja (`./lieferungen` ausgenommen) | nein (CEO 2026-10-01; Liste in der Hash-Kette) |
| Visitenkarte per Telegram (KONTAKTE K1): Foto -> `core/visitenkarte.py` -> Claude Haiku (`claude_api.cloud_client`, Kosten `quelle=visitenkarte`) bzw. lokal `tesseract`; Vorschau nur im Speicher des Bots (`_VK_WARTET`, max. 20); nach Knopf Firma/Ansprechpartner in `buchhaltung/log.jsonl` und Foto als Akten-Dokument | Bot (Telegram-Foto, Knopf `vkn:`) | Stammdaten + Firmenakte (LUNA-OS) |
| Mail-Entwurf am Ansprechpartner (KONTAKTE K4): Stichworte des CEO -> `core/kontakt_mail.entwurf` -> Claude Haiku (`claude_api.cloud_client`, Kosten `quelle=kontakt-mail`), ohne Anthropic-Schluessel Gemini; nur die Stichworte, keine Namen/Adressen aus den Stammdaten -- Anrede und Signatur setzt LUNA lokal | LUNA-OS (`POST /api/crm/kontakt/mail/entwurf`, Knopf im Dialog) | Text im Dialog (nichts gespeichert, gesendet nur per Klick) |
| `lieferungen/<Auftrag>/kennzahlen/` (Insights-Screenshots je Posting) | Telegram-Foto / Web (PROJEKTBERICHT P2, `core/postings.bild_ablegen`) | Web (`/api/crm/postings/<id>/bild/<i>`), Bericht | ja (`./lieferungen` ausgenommen) | nein (wie Lieferungen; Pruefsumme in der Hash-Kette, Zahlen selbst als Ereignis `posting_kennzahlen`) |
| `lieferungen/<Vorgang>/konzept/` (Moodboard-Bilder der Konzept-Mappe) | Web (`POST /api/crm/konzept-bild/<vorgang>`, KONZEPT_MAPPE K1) | Web (`/api/crm/konzept-bild/<vorgang>/<i>`) | ja (`./lieferungen` ausgenommen) | nein (wie Lieferungen; Pruefsumme in der Hash-Kette) |
| `kundenordner/<Firma>/<Ordner>/` (Videos, Bilder, Audio, PDF, ZIP, Office, Text) | Web (`POST /api/crm/kunden/<nr>/ordner`, `PUT /api/crm/kundenordner/upload/<id>/<teil>`, `POST .../<id>/fertig`, `POST .../<id>/lieferung` kopiert/verlinkt Lieferungs-Dateien; Chat-Werkzeug `kundenordner_anlegen`; KUNDENORDNER F1) | Web (`/api/crm/kundenordner/<id>/datei/<i>`, Firmenakte) | ja (`./kundenordner` ausgenommen) | ja, als fortlaufender Spiegel `~/LUNA-Backups/kundenordner/` (nur neue Dateien, tar ueber SSH; Liste in der Hash-Kette: `kundenordner_angelegt/_datei/_datei_entfernt`) |
| `reichweite/log.jsonl` (MONETARISIERUNG M3: Follower und Wochenwerte je Plattform -- Instagram, Facebook, TikTok, YouTube; Ereignisse `werte` mit Quelle hand/csv/api und `entfernt`; M4: `soll` je Plattform/Format) | Web-App (`/api/reichweite*`, Modul content_ops: Eingabe von Hand, CSV-Import mit Vorschau, „Instagram jetzt abrufen“, Soll setzen), Bot (Tageslauf 05:00: montags Follower, taeglich die Medienliste `/{ig-user}/media` (nur Zeitpunkt und Format) fuer den Posting-Rhythmus -- Meta-Schnittstelle, eigenes Konto, vorhandener Zugang `INSTAGRAM_IG_USER_ID` + Token; Morgen-Briefing liest Soll/Ist und die geposteten Reels aus `reel_freigabe/log.jsonl`) -- `core/reichweite.py`, `core/posting_rhythmus.py` | LUNA-OS Content & Collabs -> Reichweiten; keine Weitergabe an Sprachmodelle | ja (`./reichweite` ausgenommen) | ja (append-only) |
| `todos/log.jsonl` (eigene To-dos des CEO: Titel, Notiz, Faelligkeit, Erinnerung, Kalender-Termin-ID, Firma `kunde` und seit KONTAKTE K2 Ansprechpartner `ansprechpartner` (AP-Nummer), Quelle u. a. „Visitenkarte“; Ereignisse angelegt/geaendert/erledigt/geoeffnet/geloescht/termin/erinnert) | Web-App (`/api/aufgaben*`, Modul administration), LUNA-Werkzeuge `todo_anlegen/todos_zeigen/todo_erledigen` (Telegram/Chat), Bot (Erinnerungs-Thread jede Minute, Knoepfe `auf:`) -- `core/aufgaben.py` | LUNA-OS Bereich „✅ To-dos“, Kachel „Zu erledigen“, Bot-Erinnerung per Telegram; Kalender: LUNAs eigener Termin (CEO als Gast) per `termin_anlegen/_aendern/_loeschen` ohne Rueckfrage, Schalter `AUFGABEN_ERINNERUNG=0` | ja (`./todos` ausgenommen) | ja (append-only) |
| `app_kennzahlen/log.jsonl` (Tagessummen der Hanserautisch-App je `datum`/`kennzahl`/`dim1`/`dim2` mit `wert`, `stand`, `abgerufen_am`; Abruf-Protokoll nur Zaehlungen; Meldungs-Vermerke; APP_KENNZAHLEN) | `core/app_kennzahlen.py` (Thread in `luna-telegram`, `POST /api/app-kennzahlen/abrufen` in `luna-os`) | LUNA-OS Bereich „📱 App“ (nur CEO), Meldungen, Glocke; kein KI-Modell | ja (`./app_kennzahlen` ausgenommen) | ja (append-only) |
| `regeln/log.jsonl` (JARVIS J7: feste Regeln des CEO fuer LUNA -- Regeltext, Anlass; Ereignisse vorgeschlagen/bestaetigt/abgelehnt/geloescht) | LUNA-Werkzeug `regel_vorschlagen` (Chat, nur Vorschlag), Bot (Knoepfe `rgl:<id>:ja|nein`), Web-App (`GET /api/regeln`, `POST /api/regeln/<id>` mit `aktion` bestaetigen/ablehnen/loeschen, Modul administration) -- `core/regeln.py` | Chat (`core/hoa_conversation.py`): bestaetigte Regeln stehen im System-Prompt jedes Gespraechs (geht damit an das Chat-Modell wie jede Nachricht); LUNA-OS Einstellungen -> „Feste Regeln fuer LUNA“ | ja (`./regeln` ausgenommen) | ja (append-only) |
| `gedaechtnis/vektoren.json` (JARVIS J8: Suchverzeichnis der Bedeutungssuche -- je Vorgang Text-Hash + Vektor des Suchmodells; abgeleitet, jederzeit neu berechenbar) | Bot-Takt `gedaechtnis-loop` (stuendlich), LUNA-Werkzeug `brain_suchen` (bis 32 neue je Suche) -- `core/gedaechtnis.py` | `brain_suchen` (Chat, Telegram + LUNA-OS); Schalter `GEDAECHTNIS=aus`, Adresse `GEDAECHTNIS_EMBED_URL` (sonst aus `LOCAL_LLM_BASE_URL`), Modell `GEDAECHTNIS_MODELL` | ja (`./gedaechtnis` ausgenommen) | nein (abgeleitet) |
| `wochenplan/log.jsonl` (JARVIS J9: Wochenplanung -- Vorschlag mit Zeitbloecken je To-do, Entscheidung, IDs der eingetragenen Termine; Ereignisse vorgeschlagen/eingetragen/abgelehnt) | Bot (`_start_alltag_loop`: montags nach dem Morgen-Briefing, Knoepfe `wpl:<id>:ja|nein`), LUNA-Werkzeug `wochenplan_vorschlagen` -- `core/wochenplan.py` | Bot; Kalender: liest LUNAs Kalender + Lese-Kalender (`kalender_agenda`), traegt erst nach ✅ des CEO Termine „🧱 …“ in LUNAs eigenen Kalender ein (`termin_anlegen`, vorher frische Kollisionspruefung); freitags 16 Uhr Wochenrueckblick (To-dos, Rechnungen aus der Kette, Kalender) per Telegram; Schalter `wochenplanung`/`wochenrueckblick` in den Einstellungen | ja (`./wochenplan` ausgenommen) | ja (append-only) |
| Gmail-Ordner `LUNA/Akte/<Jahr>` im Konto von LUNA (CEO 2026-11-19): erledigte Akten-Mails (bei einer Firma abgelegt oder „keine Firma“) werden gelesen markiert und aus dem Posteingang dorthin verschoben; Ereignis `eingang_mail_abgelegt` mit `akte` | Bot (15-min-Poll, `core/firmenakte.py` `akte_mails_wegsortieren`) | Gmail-API `messages.modify` (nichts geloescht; wartende Mails bleiben im Posteingang) |
| `mail_auftraege/log.jsonl` (Auftrag per weitergeleiteter Mail -- je Gmail-ID ein Ereignis start/alt/notiz/auftrag mit Auftragstext des CEO, Betreff, Original-Absender; kein Mailinhalt) | Bot (Hauptschleife alle 2 min: `core/mail_auftraege.neue_auftraege` liest LUNAs Gmail -- nur eigene Absender aus `BELEG_ABSENDER` mit DKIM/DMARC-Pruefung und Weiterleitungsmarke) | Bot: nur der Text des CEO ueber der Weiterleitung geht als Nachricht an LUNAs Chat-Modell (wie Telegram), die Mail selbst nur ueber `mail_lesen` (Fremdtext-Schutz); Antwort per Telegram mit Knoepfen; LUNA-Werkzeug `firma_anlegen` schreibt nach CEO-Ja `firma_angelegt`/`ansprechpartner_angelegt` (und `akte_mail_zugeordnet` per `mail_id`) in die Hash-Kette der Buchhaltung | ja (`./mail_auftraege` ausgenommen) | ja (append-only) |
| `sicherheit/netz_agent.jsonl` (Netz-Agent: Zaehler je Auftrag -- Zeit, Art, ok, Formular gueltig/verworfen/ohne, Verdacht, verworfene Teile, **nie Inhalte**) | Bot + Web-App ueber `netz_auftraege._erfassen` (eingeschaltet nur im Betrieb: `bot.main`, `channels/web/__main__.py`; NETZ_AGENT Q5) | CISO-Bericht 04:00 (`security_agent._check_netz_agent`) | ja (`./sicherheit` ausgenommen) | ja (append-only) |
| `sicherheit/injection.jsonl` (Prompt-Injection: Verdacht, Sperren, entfernte Links -- Zeit, Quelle, Muster, Pruefsumme, **nie Inhalte**) | Bot + Web-App ueber `input_guard.protokolliere` (eingeschaltet nur im Betrieb: `bot.main`, `channels/web/__main__.py`; PROMPT_INJECTION_SCHUTZ I4) | CISO-Bericht 04:00 (`security_agent._check_injection`), Leistungsbericht (`/api/performance`, montags Telegram), Telegram-Hinweis im 15-min-Poll bei Mails/Belegen (`bot.injection_hinweis`, Stand `sicherheit/hinweis_stand.json`) | ja (`./sicherheit` ausgenommen) | ja (append-only) |
| `orchestrator/state/rechtsquellen.json` (letzter Abgleich der Rechtsquellen aller Agenten, bekannte Abweichungen) | Bot (`core/rechtsquellen.lauf`, 04:30) | Bot | nein (`orchestrator/state` ausgenommen) | nein (fluechtig) |
| `skills/clo/*/SKILL.md`, `quellen.md` (CLO-Skills + Normen im Wortlaut mit Stand) | Repo (Claude Code) | CLO-Agent (System-Prompt), Nachtlauf | ja (Code-Sync) | Git |
| `skills/{cfo,cco,cro,cdo,ciso,cto,res,chro,cko,cpo,cxo,cao}/*/SKILL.md`, `skills/{cfo,ciso,chro}/*/quellen.md` (AGENTEN_AUSBAU A2/A3/A5: Skills; Normen UStG/UStDV/EStG/AO, TDDDG/BDSG, SGB IV mit Stand) | Repo (Claude Code) | Fachagent (System-Prompt), Nachtlauf (Quellen), Agenten-Profil (`/api/agenten/{key}/profil`) | ja (Code-Sync) | Git |
| `docs/recht/clo-pruefung-vertragsentwuerfe.json` (CLO-Pruefbericht + Version-2-Texte) | Repo (Pruef-Lauf C4) | Web (`/api/crm/vertraege-pruefung*`, Version 2 per CEO-Klick) | ja (Code-Sync) | Git |
| `orchestrator/state/luna_os_sitzungen.json` | Web (Login, Passkey-Login, Abmelden) | Web (jede Anfrage mit Cookie) | ja (`orchestrator/state` ausgenommen) | nein (fluechtig) |
| `orchestrator/state/luna_os_passkeys.json` | Web (Passkey einrichten/entfernen, Zaehler bei Anmeldung) | Web (Passkey-Login) | ja | ja |
| `research/log.jsonl` | Bot, Web | dito | ja | ja |
| `notifications/log.jsonl` (Outbox) | Bot, Web | Bot stellt zu | ja | ja |
| `agenda/log.jsonl` (auch Merker „Briefing gesendet") | Bot, Web | dito | ja | ja |
| `aktivitaet/log.jsonl` (auch Chat-Fehler, Kategorie `fehler`, und Werkzeug-Nutzung, Kategorie `werkzeug`) | Bot, Web | dito | ja | ja |
| `watch/log.jsonl` (Notbremse, `last_run`) | Bot | Bot, Web | ja | ja |
| `brain/log.jsonl` | Bot, Web | dito | ja | ja |
| `finance/kosten-log.jsonl` | Bot (Kostenlauf 03:00) | Bot, Web | ja | ja |
| `einwilligungen/log.jsonl` + `einwilligungen/pdf/<jahr>/EW-….pdf` (Einwilligungen in Bild-/Videoaufnahmen je Auftrag: Personendaten, Zwecke, Vorlagenversion, SHA-256; Unterschrift nur in der PDF; EINWILLIGUNG_AUFNAHMEN E2/E3) | Web (`POST /api/crm/auftraege/<nr>/einwilligungen`, `/api/crm/einwilligungen/<id>/widerruf`, Modul crm) | Web (Liste/PDF am Auftrag; Kopie per Mail an die Person per Klick oder Haken beim Speichern `kopie_senden`, Modul finanzen, `…/senden`; Vorschlag fuer das Formular aus der letzten nicht widerrufenen Einwilligung `GET /api/crm/einwilligungen/person`; auf Wunsch Ansprechpartner im Kundenstamm anlegen/ergaenzen -- nur Name, Mail, Telefon, Rolle, nie Geburtsdatum/Anschrift) | ja (Ordner vom Deploy ausgenommen) | ja (Log + PDFs; **nicht** in der Buchhaltungs-Kette und **nicht** in LUNAs Google Drive -- CEO 2026-10-08) |
| `investment/log.jsonl` (seit 2026-10-06 auch Einstellung `vorschlaege_pausiert` und Tabelle `unterdrueckt` = waehrend der Vorschlagspause nur protokollierte Vorschlaege; `GET /api/investment/pause`) | Bot, Web | dito | ja | ja |
| `investment/features.jsonl` | Bot | Web | ja | ja |
| `approvals/log.jsonl` | Bot | Bot; Web liest offene Entscheidungen fuer `GET /api/handlungsbedarf` (UI-Roadmap Etappe 3, nur lesend) | ja | ja |
| `trajektorien/log.jsonl`, `social/log.jsonl` | Bot | Bot | ja | ja |
| `entwicklung/roadmap.jsonl` | Bot, Web, Voice | Web | ja | ja |
| `ig_inbox/log.jsonl` | Bot (Radar), Web (Webhook) | dito | ja | ja |
| `reel_freigabe/log.jsonl` + `<id>.mp4` | Web (`/api/reel/einreichen`, `/api/reel/uebersprungen`), Bot-Tageslauf 05:00 (Verfall nach 30 Tagen, MP4 abgelehnter/verfallener Reels nach 14 Tagen geloescht, gepostete bleiben; REELS_ROADMAP) | Web (`/api/reel`, `/api/reel/bremse`), Betriebs-Wacht (`zuletzt_aktiv`), Nachtlauf `cutter/reel_daily.py` (Bremse ab 10 wartenden) | ja | Log ja, Videos bewusst nein (CEO) |
| `cutter_ops/jobs_cache.jsonl` | Web | Bot | ja | nein (Cache von Supabase) |
| `cutter_ops/worker_herzschlag.json` | Web bei jedem `GET /api/cutter/queue` | Betriebs-Wacht | ja | nein (fluechtig) |
| `crm/log.jsonl` | Bot, Web | dito | ja | ja |
| `content_ops/*_cache.jsonl` (5 Dateien) | Web, Content-Feed | dito | ja | nein (Cache von Supabase) |
| `nutzung/log.jsonl` | Web (`/api/nutzung`) | Leistungsbericht | ja | ja |
| `agenten_nutzung/log.jsonl` (Fachagenten-Anfragen: Zeit, Agent, Dauer, Erfolg, Zahl der Skills, Quelle `delegate`/`werkzeug` -- **keine Inhalte**; AGENTEN_AUSBAU A1, FACHAGENTEN_ROUTING R3) | Bot/Web-Chat (Werkzeug `delegate` und jedes Werkzeug mit Fachbereich, `core/zustaendigkeit.py`) | Web (`/api/agenten/{key}/profil`, `/api/agenten-uebersicht`), Leistungsbericht (Web + Bot montags) | ja | ja |
| `backoffice/log.jsonl` (Auftraege, append-only); daneben `backoffice/worker_status.json` (letzter Wartegrund des Workers, BF-98, wird ueberschrieben) | Web (`/api/backoffice/*`, Worker-Ergebnisse; `GET /api/backoffice?wartet=<grund>` vom Worker bei RAM-Waechter) | Web, Bot (Werkzeug `auftrag_details`, Morgen-Briefing) | ja | ja |
| `sprache/log.jsonl` (Sprachauftraege, append-only: Sprach-Ergaenzung zum Morgen-Briefing (J2c: Termine, To-do-Titel, Firmennamen, Anzahlen), Status, Dauer) + `sprache/SP-*.mp3` (nach 30 Tagen entfernt; JARVIS J2b) | Bot (Auftrag anlegen, `gesendet`), Web (`/api/sprache/*`, Ergebnis des Sprach-Arbeiters) | Web (`GET /api/sprache/naechster`), Bot (MP3 per Telegram `sendAudio`) | ja | nein (aus dem Briefing neu erzeugbar) |
| `buchhaltung/log.jsonl` (Hash-Kette: Nummern, Kunden, Angebote, Auftraege, Rechnungen, Eingangsbelege, Zahlungen, Eigenbelege; BELEG_BEARBEITBAR: `auftrag_geaendert` mit allen Formularfeldern bis zum Versand, `auftrag_entsperrt`/`angebot_entsperrt` mit Grund, Endpunkte `POST /api/crm/auftraege/<nr>/entsperren` und `POST /api/crm/angebote/<nr>/entsperren`; Belege: `eingang_reaktiviert` = Verwerfen zurueckgenommen, `POST /api/finanzen/belege/<nr>/reaktivieren`; Abos: Feld `rechnung_von` = abweichender Rechnungssteller, z. B. Apple App Store) + `buchhaltung/belege/<jahr>/` (Angebots-PDFs, Original-Mails `.eml` zu Angeboten) | Web (Kunden- und Angebots-App), Bot (Mail-Archiv/Antworten im 15-min-Poll) | Bot (Integritaetspruefung 05:00), Web | ja | ja (Log + Beleg-Ordner, Schrumpf-Check) + ausser Haus in LUNAs Drive |
| `buchhaltung/firmendaten.json` (eigene Firma: Briefkopf, Steuernummer, Bankverbindung; **nur NAS, nie im Git**) | CEO (Angabe), von Hand angelegt | Web: Angebots-/Rechnungs-/Mahnungs-PDF (Briefkopf, Fusszeile mit Bank); Bot: Folgemahnung nach ✅ per Telegram | ja | ja |
| Content-Plan in der Hash-Kette (`buchhaltung/log.jsonl`, CONTENT_PLAN C1-C3): Ereignisse `plan_eintrag`/`plan_entfernt`/`plan_anlass`/`plan_anlass_entfernt` und `posting_geplant`, Serien `plan_serie`/`plan_serie_termin`/`plan_serie_ende` (S1) | Web (`POST /api/contentplan`, `/api/contentplan/<id>`, `/api/contentplan/anlass`, `/api/crm/postings/<id>/geplant`; Modul content_ops bzw. crm) | Web: `GET /api/contentplan?von=&bis=` (fuehrt Plan-Eintraege, Kunden-Postings, Drehtermine der Konzept-Mappe, Feiertage Hamburg -- lokal berechnet, kein Dienst -- und Anlaesse zusammen) | ja | ja (wie Buchhaltung) |
| Empfaenger beim Kundenversand (EMPFAENGER_MEHRERE M1/M2): alle Versand-Ereignisse speichern `an` als Text „a, b · CC: c · BCC: d“ (`core/empfaenger.py`); BCC steht nur dort und im SMTP-Umschlag, nie im Mailkopf | Web (alle Senden-Endpunkte ueber `_an()`; Vorschauen liefern `adressen` = Ansprechpartner + Rechnungs-Mail der Firma) | Web (Verlauf, Belegblatt); Versandweg All-Inkl/Gmail/Mail-Programm zerlegt den Text (`kopf`) | ja | ja |
| Vorstellungs-Mails in der Hash-Kette (SERIEN_UND_VORSTELLUNG V1/V2): Ereignisse `vorstellung_gesendet` (Firma, Kennung der Mail, Empfaenger, Betreff, Anlass) und `vorstellung_erledigt`; neue Firma `firma_angelegt` Typ `interessent`; Mail als `akte_dokument` (Firmenakte) | Web (`POST /api/crm/vorstellung/senden`, nur Modul finanzen, Versand ueber den Kundenversand = All-Inkl; `POST /api/crm/vorstellungen/<firma>/erledigt`) | Web: `GET /api/crm/vorstellung/vorschau`, `GET /api/crm/vorstellungen`, Handlungsbedarf (Nachfassen nach 7 Tagen); Bot: Antworten ueber `core/mail_antworten.py` | ja | ja (wie Buchhaltung) |
| Zeiterfassung in der Hash-Kette mit Grund (ZEITERFASSUNG_GRUND Z1/Z2): Feld `arbeit` (dreh/post/konzept/sonstiges) an `zeit_eintrag`, `zeit_stopp`, `zeit_details`, `zeit_korrigiert`; nachgetragene Zeiten `quelle` manuell bzw. Telegram | Web (`POST /api/finanzen/zeit/eintrag` -- Grund Pflicht, `…/stopp`, `…/details`, `…/korrigieren`); Bot (Knoepfe nach „Bin wieder zuhause“, Saetze wie „Gestern 3 Stunden Schnitt fuer …“ -> erst nach ✅ gespeichert) | Web (Stundenzettel, Auswertung „Je Grund“, CSV); Rechnungs-Anlage Stundenzettel zeigt den Grund | ja | ja |
| `akquise/ideen.json` (Akquise-Ideen: Firma, Art Kunde/Partner, Branche, Ort, Website, Mail, Ansprechpartner, Notiz, Status, Verlauf; PARTNERLISTE P1-P3) -- **nicht** in der Kette, loeschbar | Web (`POST /api/crm/ideen`, `/api/crm/ideen/<id>`, `…/loeschen`); Bot (`Partner-Idee: …`, `Kunden-Idee: …`, `Merk dir … als moeglichen Partner`; ↩️ Rueckgaengig); LUNA-Werkzeug `akquise_idee_merken` (Chat); `POST /api/crm/vorstellung/senden` mit `idee` setzt „angeschrieben“ + Firma | Web (`GET /api/crm/ideen`, Reiter Kunden -> 💡 Ideen; Stand aus Vorstellung/Kundenstamm abgeleitet); „🔎 Daten suchen“ (`POST /api/crm/ideen/<id>/suchen`, Bot `akq:…:such`) fragt Brave + Impressum der Firma ab -- nur Vorschlag, uebernommen per Klick | ja (Ordner vom Deploy ausgenommen) | ja |
| `netzwerk/geraete.json` (Geraete im Heimnetz: MAC, IP, Name, bekannt/unbekannt, erst/zuletzt gesehen) + `netzwerk/zustand.json` (Befunde je Bereich, Rohwerte, Internet-Ausfall) -- **nicht** in der Kette, loeschbar | Bot (Netzwerk-Wache, alle 15 min / 06:00), Web (`POST /api/netzwerk/geraete/<mac>` umbenennen/bekannt, `…/loeschen`, nur administration), Bot-Knoepfe `nwg:` | Web (`GET /api/netzwerk`, LUNA & System -> 🛡 Netzwerk); CISO-Audit 04:00 (`_check_netzwerk`) | ja (Ordner vom Deploy ausgenommen) | ja |
| `radar/news.json` (Hersteller-Beitraege: Titel, Link, Datum, Anriss, Stufe, betroffene Modelle), `radar/stand.json` (Quellenstand, Fehler, Wochenbericht), `radar/aa.json` (Artificial-Analysis-Modellliste), `radar/vorschlaege.json` (schon gemachte Vorschlaege), `radar/ollama.json` (Ollama-Bibliothek), `radar/lokal_tests.json` (Probelaeufe altes gegen neues lokales Modell, R4) -- nicht in der Kette | Bot (Modell-Radar taeglich ab 07:00) | Web (`GET /api/modell-radar`, nur administration, LUNA & System -> 🧭 Modell-Radar); Bot: 🔴 sofort, Wochenbericht Mo ab 09:00, Vorschlaege als Antrag (`antraege/log.jsonl`, Kategorie `modell`); R4-Probelauf per `POST /api/modell-radar/lokal-test` -> Backoffice-Auftraege mit Feld `lokal_modell` (Worker auf dem MACO470 laedt das Modell einmalig per Ollama `/api/pull`) | ja (Ordner vom Deploy ausgenommen) | ja |
| `skills_werkstatt/werkstatt.json` (Werkstatt-Eintraege: Idee, Entwurf, Pruffaelle, Ergebnis, Verlauf), `skills_werkstatt/radar.json` (Skill-Radar: nur Name, Link, Sterne, 140-Zeichen-Anriss, Zuordnung), `skills_werkstatt/rueckmeldungen.json` (👍/👎 + Korrektur je Skill); `skills_eigen/<abteilung>/<name>/` (aktive eigene Skills, `pruffaelle.json`, `versionen/`) -- nicht in der Kette, nicht im Git | Bot (Skill-Werkstatt alle 10 min, Luecken taeglich ab 08:00, Radar monatlich), Web (`POST /api/skills/werkstatt`, `…/<id>/bauen|aktivieren|verwerfen`, `/api/skills/rueckmeldung`, `/api/skills/zurueck`, nur administration), LUNA-Werkzeug `skill_rueckmeldung` | Web (`GET /api/skills`, LUNA & System -> 🛠 Skill-Werkstatt); `core/dept_skills.py` laedt `skills_eigen/` in die Fachagenten; Entwuerfe/Probelaeufe/Urteile als Backoffice-Auftraege (`backoffice/log.jsonl`, `art=roh`, `zweck=skill:…`, lokales Modell auf dem MACO470) | ja (beide Ordner vom Deploy ausgenommen) | ja |
| Globale Suche (GLOBALE_SUCHE G1): liest die Hash-Kette `buchhaltung/log.jsonl` (Firmen, Ansprechpartner, Angebote, Auftraege, Rechnungen, Mahnungen, Eingangs-/Eigenbelege, Content-Plan, Konzepte, Firmenakte) -- **nur lesend**, kein Index, nichts gespeichert | – | Web: `GET /api/suche?q=` (Kategorien nach App-Rechten des Nutzers) | – | – |
| Bestellbestaetigung -> Eigenbeleg (CEO 2026-10-06): liest die gespeicherte .eml einer Akte-Mail (auch offen/„keiner Firma“) und schlaegt Betrag, Datum, Haendler, Bestellnummer, Zweck vor; Eigenbeleg mit `nachweis.akte_id`; Ereignis `bestellung_keine_ausgabe` | Web (`POST /api/finanzen/eigenbelege` mit `nachweis`, `POST /api/finanzen/bestellung/<id>/keine-ausgabe`; Modul finanzen) | Web: `GET /api/finanzen/bestellung/<id>/vorschlag`, Handlungsbedarf „Bestellung als Ausgabe buchen“ | ja | ja (wie Buchhaltung) |
| `buchhaltung/textbausteine.json` (Mail-Vorlagen je Belegart + Signatur mit Telefonnummer; **nur NAS**, TEXTBAUSTEINE T1) | Web (`POST /api/crm/textbausteine`, nur Modul finanzen; Aenderung als `textbausteine_geaendert` in der Kette, ohne Texte) | Web: alle Versandvorschauen (`…/versandvorschau?vorlage=`), Bot: Folgemahnung per Telegram; Mail-Entwurf `POST /api/crm/mailentwurf/<art>/<nr>/eml` und PDF `GET /api/crm/mailentwurf/<art>/<nr>/pdf` fuer das eigene Mail-Programm (Download aufs Geraet, kein externer Dienst); „Als versendet markieren“ = `…/senden` mit `kanal: mail-programm` (kein Gmail) | ja | ja (NAS-Backup + Drive-Kopie `LUNA-Buchhaltung/Stand/`) |
| `buchhaltung/katalog.json` (Leistungskatalog: Formate, Pakete, Zuschlaege, Textbausteine; **nur NAS**) + `buchhaltung/logo.jpg` | Web (`POST /api/crm/katalog`, nur Modul finanzen; Aenderung zusaetzlich als `katalog_geaendert` in der Kette) | Web: Angebots-Editor, Angebots-PDF, Preisliste (`/api/crm/katalog/preisliste.pdf`); Chat-Werkzeug `geschaeftsregeln` (nur Formate/Preise/Zuschlaege/Saetze, FACHAGENTEN_ROUTING R2); Canva-Praesentationslinks DE/EN (`texte.praesentation_*`) -> Angebot (eingefroren), PDF/Beleg/Mail | ja | ja |
| `orchestrator/memory/log.jsonl` | Bot, Voice | dito | ja | ja |
| `orchestrator/state/instagram_token.json` (**Secret**) | `governance/instagram_token.py` | dito | ja | bewusst nein (CEO) |
| `projekt_changelog.md`, `finance/budget.md` | Bot, Web, Agenten | alle | ja | Git |

```doku-check:speicher
reichweite/log.jsonl
sicherheit/injection.jsonl
mail_auftraege/log.jsonl
wochenplan/log.jsonl
sicherheit/netz_agent.jsonl
todos/log.jsonl
regeln/log.jsonl
sprache/log.jsonl
sicherheit/hinweis_stand.json
einwilligungen/log.jsonl
antraege/log.jsonl
research/log.jsonl
notifications/log.jsonl
agenda/log.jsonl
aktivitaet/log.jsonl
watch/log.jsonl
brain/log.jsonl
finance/kosten-log.jsonl
investment/log.jsonl
investment/features.jsonl
approvals/log.jsonl
trajektorien/log.jsonl
social/log.jsonl
entwicklung/roadmap.jsonl
ig_inbox/log.jsonl
reel_freigabe/log.jsonl
cutter_ops/jobs_cache.jsonl
cutter_ops/worker_herzschlag.json
crm/log.jsonl
content_ops/aiinbox_cache.jsonl
content_ops/drafts_cache.jsonl
content_ops/ideas_cache.jsonl
content_ops/sources_cache.jsonl
content_ops/trends_cache.jsonl
nutzung/log.jsonl
agenten_nutzung/log.jsonl
backoffice/log.jsonl
buchhaltung/log.jsonl
buchhaltung/firmendaten.json
```

Bewusst ohne Backup (Caches, die aus Supabase neu entstehen, und fluechtige Zustaende):

```doku-check:ohne-backup
content_ops/aiinbox_cache.jsonl
content_ops/drafts_cache.jsonl
content_ops/ideas_cache.jsonl
content_ops/sources_cache.jsonl
content_ops/trends_cache.jsonl
cutter_ops/jobs_cache.jsonl         # Cache von luna_cutter_jobs
cutter_ops/worker_herzschlag.json   # wird bei jedem Worker-Poll neu geschrieben
orchestrator/state/luna_os_sitzungen.json  # Login-Sitzungen (nur Token-Hashes); Verlust = einmal neu anmelden
sicherheit/hinweis_stand.json       # I4: bis wann Injection-Hinweise gemeldet sind; Verlust = keine Altfaelle melden
sprache/log.jsonl                   # J2b: Sprachauftraege; Sprechfassung jederzeit aus dem Briefing neu erzeugbar
```

**MACO470** (WSL, Benutzer `luna`): `~/CutterInbox`, `~/CutterOutbox`, `~/ReelOutbox/<datum>/`,
`~/ReelState/` (`clip_index.json`, `used*.jsonl`, `source_allowlist.txt`), `~/whisper-models`,
`~/LUNA-Backups/<stamp>/`, `~/env-backups/`, Clip-Archiv read-only unter `/mnt/nas-clips`, `~/luna-sprache/` (J2b:
eigene Python-Umgebung `.venv` + Stimmordner `stimme_c/` mit `referenz.wav`/`referenz.txt` = festgehaltene LUNA-Stimme C,
nicht im Git), Qwen3-TTS-Modelle in `~/.cache/huggingface/`.
**MacBook:** `~/LUNA-Backups/` (Zweit-Backup), `~/.luna_orb/` (Orb-IPC).

## 4. Eingaenge und Zeitplaene

**Eingaenge**

- **Telegram:** Long-Poll `getUpdates` im Container `luna-telegram` — genau ein Poller, nie zusaetzlich starten.
- **LUNA-OS** (Container `luna-os`, Port 8765, extern `https://os.hanserautisch.synology.me`): HTTP-Basic-Auth
  (CEO aus `.env` oder Team-Nutzer aus `luna_os_users`); ausgenommen nur `/api/webhook/*` (Meta, per
  Verify-Token/HMAC geprueft) und `/teilen/*` (KUNDENORDNER F2: Freigabe-Links fuer Kunden aus dem Internet; jede Route
  prueft selbst Schluessel (nur SHA-256 in der Kette), Ablauf, Widerruf, optional Passwort (PBKDF2, Cookie `luna_teilen`
  nur fuer `/teilen/`), Bremse je IP + Login-Fehlversuch-Sperre; liefert nur Dateien genau dieses Ordners;
  Ereignisse `ordner_freigabe_angelegt/_widerrufen/_abruf` (IP gekuerzt), Links zum erneuten Anzeigen in
  `orchestrator/state/freigabe_links.json`; interne Verwaltung `/api/crm/kundenordner/<id>/freigaben`,
  `/api/crm/freigaben/<fid>/widerrufen`; F3: `GET /api/crm/freigaben/<fid>/versandvorschau`, `POST .../senden` -- Mail mit
  dem Link ueber den Kundenversand (All-Inkl bzw. Gmail) nur nach CEO-Klick, Link immer mit der oeffentlichen Adresse
  (`LUNA_OS_OEFFENTLICH`, Standard `https://os.hanserautisch.synology.me`), Passwort nie im Text, Mail in die
  Firmenakte, Ereignis `ordner_freigabe_versendet`; Chat-Werkzeug `kundenordner_link` (Vorschau, Senden nur mit
  `bestaetigt=true`)). Routen-Gruppen: Kern (`/api/state`, `/api/me`, `/api/events`, `/api/prefs`,
  `/api/settings`, …), Chat/Voice (`/api/chat`, `/api/tts`, `/api/sehen`, `/api/brain`), Antraege und
  Entwicklungs-Roadmap, Cutter (`/api/cutter/*`, Maschine-zu-Maschine), Backoffice (`/api/backoffice/*`, Modul
  administration, Maschine-zu-Maschine), Sprachauftraege (`/api/sprache/*`, Modul administration, Maschine-zu-Maschine), LUNA-Desktop (`/api/desktop/werkzeuge`, `/api/desktop/werkzeug`, Modul desktop, nur Maschinenkonto `maco470-desktop`, Paket D L2), Kunden-Stammdaten (`/api/crm/kunden*`, `/api/crm/ansprechpartner/*`,
  Modul crm, schreibt in die Buchhaltungs-Kette), Angebote (`/api/crm/angebote*`, Modul crm: PDF, Gmail-Entwurf,
  Kalender), Katalog/Preisliste (`/api/crm/katalog*`, Speichern nur Modul finanzen), Auftraege (`/api/crm/auftraege*`, `POST /api/crm/angebote/<nr>/auftrag`; Senden nur Modul finanzen), Rechnungen (`/api/finanzen/rechnungen*`, Modul finanzen: Entwurf, Festschreiben, Senden, Zahlung, Storno; Etappe 19: `POST /api/finanzen/rechnungen/alt` (Altrechnung mit Originalnummer + PDF, Ereignis `rechnung_festgeschrieben` mit `alt: true`) und `/<nr>/altmahnung` (Ereignisse `mahnung_erstellt` mit `alt: true` + `mahnung_versendet`); Etappe 18: `POST /api/finanzen/rechnungen/aus-auftrag/<AB>` mit `{"vorkasse": true}` = Vorkasse-Rechnung, Felder `zahlung`/`art`/`abzuege`/`vorkasse_faellig` in den Rechnungs-Ereignissen, `zahlung` in `angebot_angelegt`/`_geaendert`, `vorkasse_cent`/`vorkasse_faellig` in `auftrag_angelegt`; `GET /api/crm/auftraege/<AB>` liefert Rechnungen + Zahlungstext), Belege (`/api/finanzen/belege*`, Modul finanzen: Upload als Base64-JSON (seit 2026-09-30 auch gespeicherte Mails `.eml` und Postfaecher `.mbox` -> `eingangsbelege.datei_importieren`, gleiche Erkennung wie Mails an LUNA, `mail_id` = `eml:<Message-ID>`), Zweck/Begruendung (`POST /api/finanzen/belege/<nr>/zweck`, Ereignis `eingang_zweck`; aus dem CEO-Text ueber weitergeleiteten Mails `zweck_aus_mail`, Feld `zweck` in `eingang_angelegt`, Export-Spalte `Zweck` in `eingangsbelege.csv`), Auslesen lokal inkl. Positionen, Buchen (optional `aufteilung` je Position, auch „privat“), Zahlung/Teilzahlung, Zahlungs-Storno), To-dos der Hauptseite (`GET /api/todos`, je Modul gefiltert, leitet aus Hash-Kette, CRM-To-dos und Reels ab; `POST /api/crm/angebote/<nr>/nachgefasst` -> Ereignis `angebot_nachgefasst` + Nachfass-Termin loeschen, `POST /api/finanzen/hinweis-quittieren` -> Ereignis `finanz_hinweis_quittiert`, `core/todos.py`; Bot 05:00 CFO-Finanzcheck -> Notification-Outbox; Telegram-Nachricht mit Euro-Betrag -> Vorschau-Knoepfe `eur:<ER>:<cent>:<datum>:y|n` -> `euro_buchen` (Ereignisse `eingang_gebucht` + `eingang_bezahlt`) + Kalender-Erinnerung loeschen), Barter (`POST /api/finanzen/rechnungen/<nr>/ware-erhalten` mit Nachweis-Dateien als Base64 -> Belegablage, `/ware-stornieren`; Ereignisse `rechnung_ware_erhalten`/`_storniert`), Mahnungen (`/api/finanzen/rechnungen/<nr>/mahnung-vorschau` + `/mahnung`, `/api/finanzen/mahnungen/<ma>/pdf|versandvorschau|senden`; Ereignisse `mahnung_erstellt`/`_versendet`/`_ausgesetzt`, Versand aus LUNAs Gmail nach Klick; Bot fragt Folgemahnungen 08-20 Uhr per Telegram `mah:<RE>:<stufe>:y|n`, `core/mahnungen.py`), Verlustvortrag (`POST /api/finanzen/verlustvortrag`, Ereignis `verlustvortrag_erfasst`), Jahresabschluss (`/api/finanzen/abschluss`, `/abschluss/export` = ZIP-Download mit CSV/`index.xml`, Kassenbuch, Belegen, PDF; `/abschluss/euer.pdf`; nur Lesen, `core/jahresabschluss.py`), Finanzen (`/api/finanzen/uebersicht?zeitraum=`, `/posten` (Drill-down), `/ki-kosten` (liest `finance/kosten-log.jsonl` + `finance/budget.md`, nur Anzeige), `/journal` (auch CSV), `/euer`, `/anlagen`, `/eigenbelege*`, Modul finanzen: nur Lesen/Falten der Hash-Kette, `core/finanzen.py`; Eigenbelege `EB-JJJJ-NNNN` schreiben `eigenbeleg_angelegt`/`_storniert`, `core/eigenbelege.py`); Bot uebernimmt Anhaenge weitergeleiteter Mails (nur Absender aus `BELEG_ABSENDER`, Standard CEO-Adressen inkl. moin@hanserautisch.de; Suche inkl. Spam, nur mit bestandener DKIM/DMARC-Pruefung, danach Gmail-`modify` SPAM -> INBOX) aus LUNAs Postfach als Beleg (Ausgabe oder Gutschrift/Einnahme); bei Fremdwaehrung legt Bot/Web-App einen Termin „Euro-Betrag eintragen“ in LUNAs Kalender an (Ereignis `eingang_erinnerung`, geloescht nach Buchung) und fordert ueber `backoffice/log.jsonl` (Auftrag `roh`, zweck `beleg:<ER>`) einen KI-Vorschlag an, Reels (`/api/reel/*`,
  **`/freigeben` postet auf Facebook**), CRM/Instagram, Content, Investment (inkl. `…/paper-order`).
- **Netz-Agent** (Container `luna-netz`, NETZ_AGENT Q1): sieht nur `netz_agent/` (lesend) und `netz_queue/`, eigene
  `netz_agent/.env` nur mit `BRAVE_API_KEY`, kein Port nach aussen, nur lesendes Dateisystem. Liest Auftraege aus
  `netz_queue/auftraege/`, fragt `api.search.brave.com`, oeffnet **nur Seiten aus den Suchtreffern** (beliebige oeffentliche
  Hosts, nur http/https Port 80/443, private/lokale Adressen und Weiterleitungen dorthin gesperrt, 1 MB/15 s je Seite,
  hoechstens 5 Seiten) und schreibt nach `netz_queue/ergebnisse/`. **Q2:** fasst die Seiten mit `api.anthropic.com`
  (`claude-haiku-5-5`, Workspace „luna-netz“, eigener Schluessel in `netz_agent/.env`, ohne Werkzeuge, festes JSON-Schema)
  zu einem Formular zusammen; Quellen nur als Treffer-Nummern. LUNA-Seite `core/netz_auftraege.py` stellt nur die reine
  Frage ein (interne Daten abgelehnt) und gibt nur das gepruefte, markierte Formular weiter. **Q3 (2026-10-26): alle
  freien Netzwege laufen ueber den Netz-Agenten** -- Researcher/Watcher/Content-Feed/Innovations-Scouting (`WebResearch`
  mit `NetzProvider`, Formular), Firmen-/Impressum-Suche und Partner-Ideen (Auftrag `suche` ohne Formular, nur Treffer),
  Firmen-Webseiten, Herstellerseiten/Feeds und Ollama-Bibliothek des Modell-Radars, Gesetzestexte der Rechtsquellen
  (Auftrag `seiten`, Rohinhalt bis 4 MB, Zeichensatz aus Kopf oder `<meta charset>`; LUNA wertet ihn nur regelbasiert aus,
  nie mit einem Modell). Brave ruft nur noch der Netz-Agent auf (`BRAVE_API_KEY` nur in `netz_agent/.env`). Direkt aus
  LUNA nur noch feste Schnittstellen; Wachtest `orchestrator/tests/test_netz_wache.py`. **Q4:** eigenes Docker-Netz
  `luna-netz-isoliert` (172.30.99.0/24, nicht im Netz von `luna-os`/`luna-telegram`); `deploy/netz_sperre.sh` (root, beim
  Hochfahren) sperrt im Netz-Namensraum des Containers alle privaten Adressen (Fritz!Box, NAS, MACO470, andere Container). Der Agent prueft
  das alle 5 min und arbeitet ohne Sperre nicht (`netz_agent/sperrprobe.py`) und schreibt `netz_queue/zustand.json`; LUNAs Systemcheck liest daraus nur
  `heimnetz_gesperrt` und den Zeitpunkt. **Q5:** Seitentext ohne fuer Menschen unsichtbare Teile (`hidden`,
  `aria-hidden`, `display:none` u. a.); LUNA ersetzt im Formular jeden Link, der kein Suchtreffer ist; Zaehler je Auftrag
  (Art, ok, Formular gueltig/verworfen, Verdacht, verworfene Teile -- keine Inhalte) in `sicherheit/netz_agent.jsonl`
  (nur NAS, nicht im Git), gelesen vom CISO-Bericht (`security_agent._check_netz_agent`).
- **Mitglieder-Formular** (Container `ofc-portal`, OFC_PORTAL MP3, Sicherheitskonzept `strategie/ofc-portal/04-sicherheitskonzept.md`):
  sieht nur `ofc_portal/` (lesend), `ofc_portal_daten/auszug/` (lesend) und `ofc_portal_daten/queue/`; keine `.env`, keine
  Schluessel, kein Mailversand, nur Standardbibliothek, eigenes Docker-Netz `ofc-portal`, lesendes Dateisystem, keine Rechte.
  Ab MP2 auch Mitgliederbereich (`/anmelden`, `/login`, `/mein…`): liest nur `auszug/sitzungen.json` und die Dateien der
  Nummern der eigenen Sitzung (`auszug/m/`, `auszug/t/`); Cookie `hsvi` (HttpOnly, SameSite=Strict, Secure hinter HTTPS).
  Port 8770 an der NAS, **in MP3 nur im Heimnetz** (keine Portfreigabe; nach aussen erst MP6 ueber den Reverse-Proxy
  `mitglieder.hsvinside.de`). Seiten: Formular `GET /`, `POST /antrag` -> Auftrag `queue/eingang/<id>.json`;
  `GET /bestaetigen?t=` zeigt nur einen Knopf, `POST /bestaetigen` -> Auftrag + wartet bis 10 s auf `queue/ergebnis/<id>.json`;
  `GET /satzung.pdf`, `/logo.png`, `/style.css` aus dem Auszug. Keine Cookies, kein JavaScript, keine Fremdinhalte.
- **Voice-Server** (localhost:7860, WebRTC) und **Mac-Orb** (ruft `127.0.0.1:8765`) — nur am MacBook.

**Zeitplaene im Bot** (Europe/Berlin, Pruefung alle 5 min, Merker in `agenda`)

| Zeit | Job | Schalter |
|---|---|---|
| alle 6 h | Watch: GitHub + eine Abteilung (Brave) + IT-Selbstcheck | `WATCH_INTERVAL_HOURS` |
| 02:00 | Nacht-Krypto (Paper) | `INV_AUTO_TRADE` |
| 03:00 | CFO-Kostenlauf (ueber das Backoffice, Meldung ins Morgen-Briefing) | – |
| 04:00 | Security-Audit | `SECURITY_AUDIT_ENABLED` |
| alle 15 min / 06:00 | Netzwerk-Wache: Fritz!Box (15 min), NAS + Zertifikat/DDNS (taeglich 06:00) | `NETZWERK_WACHE` |
| ab 07:00 taeglich / Mo ab 09:00 | Modell-Radar: Hersteller-News + Artificial Analysis / Wochenbericht | `MODELL_RADAR` (Standard an) |
| alle 10 min / ab 08:00 taeglich / monatlich ab 08:00 | Skill-Werkstatt: Schritte (Entwurf->Probelauf->Urteil) / Luecken / Skill-Radar (GitHub-Themen) | `SKILL_WERKSTATT` (Standard an) |
| 02:00 | Content-Feed (ueber das Backoffice, Meldungen ins Morgen-Briefing; bis 2026-09-27: 07:00) | `CONTENT_FEED_ENABLED` |
| 07:00 | Merkmals-Snapshot | `INV_FEATURE_LOOP` |
| 08:00 / 20:00 | Briefings | Einstellungen |
| 04:00 | Self-Dev (nur Vorschlaege; ueber das Backoffice, Meldung ins Morgen-Briefing; bis 2026-09-27: 09:00) | `SELF_DEV_ENABLED` |
| Mo 09:00 | Leistungsbericht, Prognosen | – |
| werktags 15:00 / 16:00 | Auto-Paper-Trade / Markt-Screen | `INV_AUTO_TRADE` / `INVESTMENT_AUTO_SCREEN` |
| ~10 min | Depot-/Exit-Monitor | `INV_MONITOR` |
| 15 min | Betriebs-Wacht; Poll: Mail/Kalender, CRM-Sync, CRM-Mail, IG-DMs, IG-Radar (1x taeglich) | `BETRIEBSWACHT_ENABLED`, `INSTAGRAM_DM_POLL`, `IG_RADAR_AUTO` |

**Zeitplaene ausserhalb des Repos** (nicht vom Doku-Check erfasst — bei Aenderung hier pflegen)

| Wo | Zeit | Was |
|---|---|---|
| NAS, DSM-Aufgabenplaner (root) | 03:30 | `docker exec luna-os python -m cutter.reel_daily --einreichen --schnell-index` |
| MACO470, systemd `cutter-worker` | Dauerlauf, Poll 20 s | Cutter-Queue ueber LUNA-OS |
| MACO470, systemd `luna-backup.timer` | 03:20 (`Persistent=true`) | `deploy/backup-from-nas.sh` |
| MACO470, systemd `backoffice-worker` (`deploy/backoffice-worker.service`) | Poll alle 60 s | Backoffice-Auftraege mit lokalem LLM; laedt das Modell nur bei genug RAM (Tag 13 GB, 01-06 Uhr 11 GB), entlaedt nach dem Stapel |
| MACO470, systemd `sprachdienst` (`deploy/sprachdienst.service`) | Poll alle 30 s | Sprachauftraege mit der lokalen LUNA-Stimme (Qwen3-TTS 0.6B, nur Prozessor, offline aus dem Zwischenspeicher); laedt das Modell nur fuer Auftraege, gibt es nach 10 min Leerlauf frei |
| MACO470, Windows-Aufgabe `LUNA-WSL-Keepalive` | Anmeldung + alle 5 min | haelt WSL am Leben (BF-07) |
| MacBook, launchd `com.hanserautisch.investment-backup` | 03:00 | Zweit-Backup |

## 5. Wege zwischen den Geraeten

| Weg | Wie | Beleg |
|---|---|---|
| Clip-Archiv NAS -> MACO470 | SMB `//192.168.178.129/SocialMediaTeam` per **CIFS** read-only unter `/mnt/nas-clips` (Konto `maco470`, DSM nur-lesen) | `findmnt /mnt/nas-clips`; `docs/maco470-roadmap.md` E6 |
| Cutter-Queue MACO470 <-> NAS | `cutter/luna_bridge.py`: `GET /api/cutter/queue` (zugleich Herzschlag), `POST /api/cutter/report`, `POST /api/reel/einreichen` (Reel als base64-JSON) | `cutter/luna_bridge.py` |
| Backoffice MACO470 <-> NAS | `backoffice/worker.py` ueber `cutter/luna_bridge.py`: `GET /api/backoffice/naechster` (Auftrag wird `in_arbeit`), `POST /api/backoffice/ergebnis`; Modell ueber die **native** Ollama-API (`/api/chat`, `num_ctx` 8192, ohne Werkzeuge) auf `192.168.178.184:11434`; RAM-Messung per `powershell.exe` (Windows); Gegenlesen von Bewertungen/Analysen ueber Gemini | `backoffice/worker.py` |
| Sprachauftraege MACO470 <-> NAS (JARVIS J2b) | `sprachdienst/worker.py` ueber `cutter/luna_bridge.py` (HTTP-Basic, HTTPS): `GET /api/sprache/naechster` (Text der Sprechfassung, Auftrag wird `in_arbeit`), `POST /api/sprache/ergebnis` (MP3 als base64-JSON); Stimme und Modell lokal, **kein Cloud-Dienst** (ersetzt fuers Briefing ElevenLabs); CISO-Pruefung 2026-10-28: nur der bestehende Weg MACO470 -> LUNA-OS, kein neuer offener Port, Endpunkte nur Modul administration, Text bleibt im Haus | `sprachdienst/worker.py` |
| LUNA-Desktop MACO470 <-> NAS (Paket D L2) | `desktop/luna_desktop.py` (Windows) per HTTPS + HTTP-Basic, Maschinenkonto `maco470-desktop` (Rolle `maschine`, Modul `desktop`, erreicht nur `/api/desktop/*`): `GET /api/desktop/werkzeuge`, `POST /api/desktop/werkzeug` (feste Liste `core/desktop_werkzeuge.ERLAUBT`, Ergebnis gekuerzt an das lokale Modell). Gespraech, Spracherkennung und Stimme laufen lokal am MACO470 (Ollama `localhost:11434`), **kein Cloud-Dienst**; Zugangsdaten in `C:\Users\Nils\luna-desktop\zugang.env` (nicht im Git); kein Ton gespeichert, Protokoll nur Zeiten/Text/Werkzeugnamen | `core/desktop_werkzeuge.py`, `desktop/luna_desktop.py` |
| Reel -> Facebook | Reel liegt in `reel_freigabe/` auf der NAS -> CEO gibt in LUNA-OS frei -> `governance/facebook_reels.py` | `channels/web/app.py` |
| Backup NAS -> MACO470 | `ssh luna-nas "tar czf - <Liste>" \| tar xzf -` nach `~/LUNA-Backups/<stamp>`, 30 Staende; bei leerem Lauf Exit 1 + Telegram | `deploy/backup-from-nas.sh` |
| Browser/WebApp -> LUNA-OS | Login-Seite `/login` (Formular, Schluesselbund) oder Passkey (`/api/passkey/*`, WebAuthn, nur HTTPS) -> Cookie `luna_sitzung` (HttpOnly, Secure, SameSite=Lax, 30 Tage gleitend); aendernde Anfragen per Cookie nur mit eigener Origin; Maschinen (Waechter, Cutter-Bruecke) weiter HTTP-Basic | `channels/web/app.py` `auth()`, `core/sitzungen.py`, `core/passkeys.py` |
| Deploy MACO470 -> NAS | `deploy/sync-to-nas.sh` (tar ueber ssh, Schutzliste), Neustart per `sudo` durch den CEO | `deploy/sync-to-nas.sh` |
| Code MACO470 -> GitHub | `git push` per Deploy-Key (nur dieses Repo); Fetch anonym per HTTPS; **Repo ist oeffentlich** | `git remote -v` |
| LUNA -> GitHub | Tool `antrag_pushen` pusht Branch `antrag/<id>` | `core/hoa_tools.py` |
| LUNA (NAS) -> lokales LLM (MACO470) | HTTP im LAN auf Port 11434 (Windows-Firewall: nur NAS + WSL, `LOKALES_LLM_ROADMAP.md` Etappe 0); Kontextfenster am Server >= 16384 (BF-17) | `core/lokal_llm.py` |
