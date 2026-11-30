# Roadmap: OFC Mitgliederbereich -- mitglieder.hsvinside.de (Anfrage, Mein Bereich, Ticket uebertragen, Kuendigung)

- Status: in Umsetzung
- Stand: 2026-11-30
- Arbeitsbranch: `ai/ofc-portal-roadmap`
- Basiscommit: `f6e7961`
- Naechster Schritt: MP1 umgesetzt und gemergt 2026-11-30 (Deploy durch den CEO, Sichtabnahme offen). MP1a live seit 2026-11-30 (Sichtabnahme offen). MP0a live 2026-11-30 (Satzung importiert, Freigabe F2 durch den CEO offen, To-do A-79c82f10); MP0: Mailtexte frei und Sicherheitskonzept bestaetigt 2026-11-30, Impressum/Datenschutz warten auf Anschrift und Fachperson; MP3 umgesetzt und gemergt 2026-11-30 (Deploy und Start `ofc-portal` durch den CEO, danach Sichtabnahme); E9-E11, E16 entschieden; offen E12, E13, E15.
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur
  aktuellen Arbeit. Sie aktiviert keine Umsetzung automatisch. Go pro Etappe (`governance/roadmap-workflow.md`).

## Auftrag (CEO 2026-11-30)

1. **Bereich fuer Mitgliedschaftsanfragen** (oeffentlich).
2. **Bereich fuer aktive Mitglieder:** Ticketverlauf, Zahlungsverlauf usw., eigene Daten bearbeiten. Aenderungen der
   Mail-Adresse muessen per Mail-Link bestaetigt werden.
3. **Selbststaendig kuendigen** -- als Anfrage, die der CEO bestaetigt.
4. Ergaenzt im selben Auftrag: Spiele und Tickets im Mitgliederbereich sichtbar und herunterladbar, **erst wenn das
   Ticket bezahlt ist**; die Ticketmails bleiben trotzdem. Dazu **„Ticket uebertragen“**: Kann ein Mitglied nicht, geht
   das Ticket an eine andere Person; hat die erste Person schon an den OFC bezahlt, zahlt die neue Person **direkt an die
   erste** (nicht ueber den OFC). Das Ticket verschwindet danach aus dem Bereich der ersten Person.
5. Ergaenzt (CEO 2026-11-30): Ein Mitglied bestellt oft **mehrere Karten ueber eine Mail-Adresse** (z. B. auch fuer die
   Partnerin). Das soll sich eintragen lassen, und es soll trotzdem **nur eine** Zahlungsbitte, eine Ticketmail usw.
   rausgehen.

## Getroffene Entscheidungen (CEO 2026-11-30)

| Nr | Frage | Entscheidung |
|---|---|---|
| E1 | Adresse | **`mitglieder.hsvinside.de`** |
| E2 | Tickets im Mitgliederbereich | Spiele und Tickets **sichtbar und herunterladbar (PDF + Wallet)**, aber **erst nach der Zahlung**; Ticketmails laufen weiter wie bisher |
| E3 | Anmeldung | **ohne Passwort**: Anmelde-Link an die hinterlegte Mail-Adresse (Vorschlag angenommen) |
| E4 | Datenaenderungen | **direkt uebernehmen** mit Verlauf; Mail-Adresse erst nach Klick auf den Bestaetigungslink an die neue Adresse, Hinweis an die alte (Vorschlag angenommen) |
| E5 | Kuendigung | **Anfrage**, der CEO bestaetigt in LUNA-OS, danach Bestaetigungsmail |
| E6 | Ticket uebertragen | in LUNA-OS durch den CEO; war das Ticket bezahlt, bleibt es fuer den OFC bezahlt (neue Person zahlt privat an die alte); das Ticket verschwindet aus dem Bereich der alten Person |
| E7 (CEO 2026-11-30: wie empfohlen) | Ticket uebertragen, wenn die erste Person noch nicht bezahlt hat | Ticket wird fuer die **neue** Person offen (Zahlungsbitte mit ihrer Nummer); eine offene Zahlungsbitte der alten Person gilt nicht mehr. Bei **Teilzahlung** fragt LUNA nach (kein Automatismus); der bezahlte Teil bleibt am Ticket, die neue Person zahlt den Rest. |
| E8 (CEO 2026-11-30) | Umschreiben bei Eventim/HSV? | **Nein** -- umgeschrieben wird **nur in unserem System** (Name, Ticket-Datei, Zahlungsbitte, Ticketversand). Kein Pflicht-Haken; die neue Person bekommt die Tickets wie jede andere (per Knopf, bei bezahlten Karten automatisch nach TV8). |
| E9 (CEO 2026-11-30) | Wer darf anfragen, welche Felder? | **Oeffentliches Formular** (Link fuer alle). Jede natuerliche Person (Satzung § 4). Pflicht: Anrede, Vorname, Nachname, E-Mail, Handy (§ 9), Adresse, Geburtstag, gewuenschte Mitgliedschaft (Standard / Gold 40 € / Foerder ab 40,01 €), HSV-Mitglied **Ja/Nein** (+ HSV-Nummer); freiwillig: anderer Fanclub, Kommentar. Pflicht-Haken: **Satzung gelesen und anerkannt** (§ 4 Abs. 3; Satzung im Formular lesbar und als PDF herunterladbar) und Datenschutz inkl. jaehrlicher Weitergabe an den HSV e.V. (§ 21). Gespeichert wird, welche Satzungsfassung bestaetigt wurde. |
| E9a (CEO 2026-11-30) | Minderjaehrige | Unter 18 (aus dem Geburtsdatum): Name und E-Mail eines Erziehungsberechtigten werden Pflicht, dazu Haken „Zustimmung der Erziehungsberechtigten liegt vor“ (§ 4 Abs. 1). |
| E9b (CEO 2026-11-30) | Aufnahme | Anfrage-Reiter in LUNA-OS; **Bestaetigung durch den CEO reicht** (§ 4 Abs. 2). Beim Bestaetigen: naechste freie Mitgliedsnummer, Uebernahme in die Mitgliederliste, **Bestaetigungsmail** (Nummer, Mitgliedschaft; bei Gold/Foerder erster Beitrag, PayPal, Verwendungszweck „Vor- und Nachname + Nummer“, Frist 14 Tage nach § 5 d). |
| E9c (CEO 2026-11-30) | Erster Beitrag Gold/Foerder | **Anteilig pro angefangenem Monat** bis zum 31.12. (§ 11), z. B. Beitritt im November = 2/12 des Jahresbeitrags. Gilt auch fuer **Foerder** (CEO: ja); Foerder-Mitglieder muessen im Formular einen **Eurobetrag** angeben (mindestens 40,01 €). |
| E9d (CEO 2026-11-30) | HSV-Mitglied im System | Feld „HSV-Mitglied“ auch im LUNA-Verzeichnis als **Auswahl Ja/Nein** (Bestand NAS: 94 ja, 36 nein, 3 leer -- keine Umrechnung noetig). |
| E9e (CEO 2026-11-30) | Verwendungszweck Beitrag | **„<Jahr, fuer das der Beitrag gilt>-<Mitgliedsnummer>“**, z. B. `2027-0001`. Mitglieder nutzen bei Zahlungen an den Fanclub **immer genau den Verwendungszweck aus der jeweiligen Zahlungsaufforderung** (kein „Name + Nummer“, kein Dauerauftrag -- PayPal kennt keinen). Beitragszuordnung per Zweck wird in MP3 gebaut (heute ordnet die Kasse Beitraege per Name/Betrag zu). |
| E9f (CEO 2026-11-30) | Beitritt im Dezember | Ab 01.01. gilt trotzdem der volle Jahresbeitrag (faellig 01.01. + 14 Tage). |
| E10a (CEO 2026-11-30) | Kuendigung mit bestellten, unbezahlten Karten | Karten gehen an den Fanclub zurueck und werden frei (MP5); bezahlte Karten fuer kommende Spiele bleiben gueltig. |
| E10 (Satzung § 6) | Kuendigungsfrist und Form | **Keine Frist**: Kuendigung schriftlich/per Mail, gueltig sofort mit Bestaetigung durch den Vorstand per Mail. MP5: Anfrage -> CEO bestaetigt -> Mail (mit Hinweis § 6 Abs. 3: geleistete Beitraege werden nicht erstattet). |
| E11 (CEO 2026-11-30) | Datenschutzerklaerung und Impressum | Angaben **wie in der Satzung** (Sitz Tangstedt, Vorstand als Verantwortlicher, Kontakt moin@hsvinside.de). Entwurf durch LUNA (CLO); Veroeffentlichung erst nach Pruefung durch eine Fachperson und CEO-Freigabe (`AGENTS.md` 4). |
| E16 (CEO 2026-11-30) | Satzung in LUNA | Satzung als Text in LUNA (Fassungen mit Verlauf, auf der NAS, nicht im Git); naechste Fassung mit den Korrekturen „Google-Formular“ -> Online-Formular des Fanclubs (§ 4) und einheitlichem Ausgabestand (§ 22); **PDF im HSVInside-Layout** zum Herunterladen. Gueltig wird eine Fassung erst mit CEO-Freigabe (Vorstandsbeschluss § 20). |

## Offene Entscheidungen (CEO)

| Nr | Frage | Empfehlung |
|---|---|---|
| E12 | Was sieht ein Mitglied unter „Zahlungen“? | Eigene Ticketzahlungen (Spiel, Betrag, bezahlt am, Zahlart) und eigene Beitraege (Jahr, Soll, bezahlt); **keine** Kassen- oder Fremddaten. |
| E14 (CEO 2026-11-30: wie empfohlen) | Begleitkarten: Was ist, wenn die Begleitperson **selbst Mitglied** ist (eigene Nummer, aber Bestellung ueber den Partner)? | Am Ticket trotzdem den Partner als **Besteller** waehlen und die Begleitperson als **Inhaberin** (aus der Liste); im Verzeichnis optional „bestellt meist ueber Nr. …“, damit LUNA das beim naechsten Mal vorschlaegt. |
| E15 | Wer sieht eine Begleitkarte im Mitgliederbereich? | **Nur der Besteller** (er hat bezahlt und bekommt die Mail); ist die Inhaberin selbst Mitglied, sieht sie die Karte zusaetzlich nur zur Info, **ohne** Download. |
| E13 | Gekuendigte und Archiv | Anmeldung bis zum Ende der Mitgliedschaft, danach gesperrt; Daten bleiben im LUNA-Verzeichnis (nie loeschen ohne CEO-Tor). |

## Bestand (read-only geprueft, 2026-11-30)

- LUNA-Verzeichnis (`core/ofc_verzeichnis.py`): Status `anfrage`, `mitglied`, `archiv`; Felder u. a. Name, E-Mail,
  Handy, Adresse, Geburtstag, Mitgliedschaft, Beitrag, `anfrage_am`; Aufnehmen/Kuendigen/Wieder aufnehmen mit Verlauf
  gibt es schon (MV2). **NAS-Zaehlung:** 122 Mitglieder (alle mit Mail-Adresse), 11 offene Anfragen.
- Tickets: **genau eine** Person je Ticket (`ofc_mitglied`); waehlt man ein Mitglied, wird dessen Name zwingend der
  Ticketname (Dialog „✏️ Person“, Felder schreibgeschuetzt). Eine Karte fuer die Partnerin ueber die Adresse des
  Mitglieds geht heute nur als eigene externe Person (G-Nummer) -- dann gehen **zwei** Mails an dieselbe Adresse. Die
  Buendelung von Zahlungsbitte und Ticketmail laeuft heute schon je Person/Nummer (`ofc_versand.plan`, `tickets_plan`).
  PDF im Fanclub-Ordner, Wallet-Link, Bezahlt-Stand aus PayPal-Zuordnung
  oder von Hand (`bezahlt_stand`), Ticketversand je Person (TV4/TV7/TV8).
- Postfach moin@: Senden nur aus `core/ofc_versand.py` unter Auflagen; Mail-Ablage seit 2026-11-30.
- LUNA-OS ist nur fuer den CEO; es gibt **keinen** Zugang fuer Mitglieder. Netz: Synology-Reverse-Proxy auf 443 mit
  Let's Encrypt (`os.hanserautisch.synology.me`); die Domain `hsvinside.de` liegt bei All-Inkl.
- Vorbild fuer die Trennung: Netz-Agent (`netz_agent/`, eigener Container ohne Schluessel, Auftraege ueber eine
  Warteschlange).

## Architektur (Vorschlag)

```
Internet ── mitglieder.hsvinside.de ── Synology-Reverse-Proxy (443, Let's Encrypt)
                                              │
                                   Container `ofc-portal` (neu, nur Standardbibliothek + Web-Framework)
                                   - KEINE Schluessel ausser dem eigenen Sitzungs-Schluessel
                                   - liest NUR den Portal-Auszug (nur lesend eingehaengt)
                                   - schreibt NUR Anfragen in die Portal-Warteschlange
                                              │                         ▲
                     portal_queue/ (Anfragen) ▼                         │ portal_auszug/ (je Mitglied)
                                   Container `luna-os` (bestehend)
                                   - holt Anfragen ab (alle 30 s): Login-Link senden, Datenaenderung, Mail-Aenderung,
                                     Kuendigungsanfrage, Mitgliedschaftsanfrage
                                   - schreibt den Auszug neu: nur die Daten des jeweiligen Mitglieds, nur bezahlte Tickets
                                     (PDF-Kopie + Wallet), eigene Zahlungen/Beitraege
                                   - sendet alle Mails aus moin@ (Zugangsdaten bleiben nur hier)
```

- **Trennung:** Der Mitgliederbereich kann nicht auf LUNA-OS, das Postfach, die `.env` oder den vollen Fanclub-Speicher
  zugreifen. Ein Fehler im Mitgliederbereich legt hoechstens den Auszug offen, nicht alles.
- **Anmelde-Link:** einmalig, 15 Minuten gueltig, gebunden an die hinterlegte Adresse; Sitzung 30 Tage auf dem Geraet,
  jederzeit abmeldbar. Gleiche Antwort, ob die Adresse bekannt ist oder nicht (kein Ausforschen).
- **Schutz:** Begrenzung der Anfragen je Adresse und je IP, Spamschutz ohne fremde Dienste (verstecktes Feld,
  Mindest-Ausfuellzeit), sichere Cookies, strenge Sicherheits-Header, keine fremden Skripte/Schriften.
- **Auszug-Dateien** sind Kopien und werden bei jedem Lauf neu geschrieben; Originale im Fanclub-Ordner werden nie
  geloescht oder ueberschrieben. Nach einer Uebertragung faellt die Kopie bei der alten Person weg.
- **Keine KI** fuer Mitgliedsdaten (unveraendert).
- **Kosten:** voraussichtlich 0 € (NAS, Domain, Zertifikat vorhanden). Kostenpflichtiges -> CEO-Tor.

## Scope

- Besteller und Ticketinhaber trennen, Begleitkarten (MP1a).
- Ticket uebertragen in LUNA-OS (MP1).
- Mitgliederbereich mit Anmeldung, Spiele/Tickets (nach Zahlung, Download), Zahlungen/Beitraege, eigene Daten,
  Mail-Aenderung mit Bestaetigung, Kuendigungsanfrage (MP2-MP5).
- Oeffentliches Anfrageformular mit Mail-Bestaetigung (MP3).
- Freischalten nach aussen mit Sicherheitspruefung (MP6).

## Nicht-Scope

- Zahlungen ueber den Mitgliederbereich (kein PayPal-Knopf mit Geld-Fluss durch LUNA; Hinweis mit Verwendungszweck reicht).
- Ticketboerse zwischen Mitgliedern (Uebertragung macht nur der CEO).
- Aenderungen bei Eventim/HSV (E8: umgeschrieben wird nur in unserem System).
- Loeschen von Mitgliedsdaten (CEO-Tor), Telegram, KI-Auswertung von Mitgliedsdaten.
- `.env`, DNS, Reverse-Proxy, Fritz!Box: richtet der CEO ein (Anleitung in MP6), keine Aenderung durch Claude Code.

## Etappen

### Etappe MP0a: Satzung in LUNA und HSV-Mitglied Ja/Nein (E16, E9d)

- Status: umgesetzt 2026-11-30 (CEO-Go „Go fuer MP0a“, Logo IMG_7801 vom CEO). Umsetzung: `core/ofc_satzung.py` (Import aus dem PDF-Text ohne Inhaltsverzeichnis/Seitenzeilen, Korrekturen E16, Fassungen/Entwurf/Freigabe, PDF im HSVInside-Layout mit Logo und Logofarben, Logo-Ablage ohne Loeschen); Ereignisse `ofc_satzung`, `ofc_satzung_freigabe`; Logo unter `fanclub/satzung/logo.png` (NAS). Endpunkte `GET /api/ofc/satzung`, `GET /api/ofc/satzung/<id>/pdf`, `GET /api/ofc/satzung/logo.png`, `POST /api/ofc/satzung/import|logo|entwurf`, `POST /api/ofc/satzung/<id>/paragraph|freigeben` (nur CEO, mit Bestaetigung). Oberflaeche: Mitglieder -> „📜 Satzung“ (gueltige Fassung + PDF, Entwurf mit markierten Aenderungen, ✏️ je Paragraf, ✅ Freigeben mit Datum, Logo hochladen). HSV-Mitglied im Verzeichnis als Auswahl Ja/Nein (Server nimmt nur ja/nein/leer). Tests `test_ofc_satzung.py` (7, Gegenproben rot geprueft). Nach dem Deploy: Erst-Import der bisherigen Satzung und des Logos durch Claude Code (Text lokal aus der PDF, nur an LUNA-OS).

- Ziel: Satzung als gegliederter Text (Paragrafen) in LUNA-OS (OFC -> Mitglieder -> „📜 Satzung“): lesen, Fassungen
  mit Verlauf (alte Fassungen bleiben), Entwurf der naechsten Fassung mit den Korrekturen aus E16, CEO-Freigabe einer
  Fassung (ab dann gilt sie, Datum = Ausgabestand). **PDF im HSVInside-Layout** (A4 hochkant) zum Herunterladen.
  Ablage `fanclub/satzung/` auf der NAS (nicht im Git, Backup). Keine KI am Text, keine Veroeffentlichung (das Formular
  zeigt sie erst ab MP3/MP6).
- Dazu: Feld „HSV-Mitglied“ im Verzeichnis als Auswahl Ja/Nein (Anzeige, Bearbeiten, Export unveraendert „ja/nein“).
- Gate: Tests (Fassungen nie ueberschrieben, nur eine gueltige Fassung, PDF erzeugt, Ja/Nein-Feld nimmt nur ja/nein/leer);
  Sichtabnahme Rechner/iPad/iPhone; CEO prueft den Satzungstext gegen das Original und gibt die Fassung frei.
- Offen: HSVInside-Logo/Farben fuer das Layout (Datei vom CEO).
- Risiko: gering. Aufwand: klein bis mittel.

### Etappe MP0: Recht und Konzept (nur Entwuerfe)

- Status: Entwuerfe erstellt 2026-11-30 (CEO-Go „Go fuer MP0“), Gate offen. Ablage `strategie/ofc-portal/` (nicht im Git): `01-impressum-entwurf.txt`, `02-datenschutz-entwurf.txt` (je mit Fragen an die Fachperson), `03-mailtexte-entwurf.txt` (M1-M9: Mail bestaetigen, Eingang, Willkommen mit anteiligem Beitrag nach E9c, Ablehnung, Anmelde-Link, Mail-Aenderung neu/alt, Kuendigung Eingang/Bestaetigung), `04-sicherheitskonzept.md` (CISO: Grundsatz eigener Container ohne Schluessel, Lese-Auszug + Warteschlange; Bedrohungen B1-B17; Pruefliste MP6). CEO 2026-11-30: **Mailtexte M1-M9 freigegeben** (mit Aenderungen in M3: Verwendungszweck `Jahr-Nummer`, kein Dauerauftrag, immer Zweck aus der Zahlungsaufforderung; M9: unbezahlte Karten zurueck an den Fanclub), **Sicherheitskonzept bestaetigt**, Rueckfragen E9f/E10a wie vorgeschlagen. Wartet noch auf: Anschrift fuer Impressum, Wahl der Fachperson (Impressum/Datenschutz), AVV All-Inkl und Loeschfristen (B8). Offene Punkte A21/B8 in `strategie/offene-punkte-ceo.md`.

- Ziel: Datenschutzerklaerung und Impressum fuer den Mitgliederbereich (Entwurf), Text der Mails (Anmelde-Link,
  Bestaetigungen), Kuendigungsregeln aus der Satzung, Sicherheitskonzept (CISO) mit Bedrohungsliste.
- Gate: Entwuerfe liegen vor; CEO gibt sie an die Fachperson (E11); CISO-Konzept vom CEO bestaetigt.
- Verifikation: Dateien unter `strategie/` (nicht im Git) bzw. Konzept in dieser Roadmap; keine Veroeffentlichung.
- Risiko: keins (nur Texte). Aufwand: klein.

### Etappe MP1a: Besteller und Ticketinhaber (Begleitkarten)

- Status: umgesetzt 2026-11-30 (CEO-Go „wie empfohlen“). Umsetzung: Ereignis `ofc_inhaber` (`begleit`, `inhaber`) und `inhaber_setzen`/`bestellt_ueber` in `core/ofc_store.py`; `POST /api/ofc/ticket/<nr>/name` mit `inhaber: {begleit, ref}` (ohne Besteller oder Namen abgelehnt; normale Zuordnung hebt die Begleitkarte auf); `GET /api/ofc/namen` liefert `bestellt_ueber`; Dialog „✏️ Person“ mit Haken „Begleitkarte“, optionaler Begleitperson aus der Liste und Vorschlaegen (bestellt meist ueber …, gleiche Mail wie Nr. …); Ganzseite: „＋🎟“ je Person (freie Karte + Name), Karten zeigen „Begleitkarte · ueber …“, Personen „n Begleitkarte(n)“. Zahlungsbitte und Ticketmail unveraendert je Besteller (eine Mail, alle Karten mit Inhabername). Tests `test_ofc_begleitkarten.py` mit Gegenproben.
- Ziel: Jedes Ticket hat zwei Rollen:
  - **Besteller** (zahlt, bekommt Zahlungsbitte und Ticketmail, Verwendungszweck mit seiner Nummer) = bisheriges Feld
    `mitglied`, keine Aenderung an Zahlung/Versand/Kasse.
  - **Inhaber** (Name auf dem Ticket, wer ins Stadion geht): neu; standardmaessig = Besteller. Frei eingetragener Name
    oder Person aus der Liste (Mitglied oder extern).
- Dialog „✏️ Person“: erst Besteller waehlen, dann „Karte ist fuer jemand anderen“ -> Name der Begleitperson; die
  Ticket-Datei auf der NAS traegt den Inhabernamen (Umbenennen wie O2, nie loeschen).
- Wirkung: **eine** Zahlungsbitte und **eine** Ticketmail je Besteller und Spiel, mit allen seinen Karten; die Mail
  nennt je Karte den Inhaber („Karte 2 – Anna Beispiel“). Ganzseite: Personen-Tabelle nach Besteller, Karten-Tabelle
  zeigt Inhaber und darunter klein „bestellt von …“.
- Schnellweg: In der Personen-Tabelle „＋ Begleitkarte“ -> freie Karte des Spiels waehlen, Name eintragen.
- Bestand: bisherige Tickets bleiben gueltig (Inhaber = bisheriger Ticketname); externe Personen, die nur als
  Partnerin angelegt wurden, lassen sich per Knopf auf „Begleitkarte von Nr. …“ umstellen.
- Gate: Tests mit Gegenproben (zwei Karten, ein Besteller -> genau eine Zahlungsbitte mit Summe und eine Ticketmail mit
  beiden PDFs; Inhabername in Mail und Datei; Besteller-Wechsel verschiebt die Karte in die andere Gruppe; ohne
  Begleitperson unveraendert wie heute); Sichtabnahme Rechner/iPad/iPhone.
- Verifikation: Testspiel, Besteller 1004 mit Karte fuer sich und Begleitkarte „Anna Beispiel“ -> `ofc_versand.plan`
  liefert eine Gruppe 1004 mit 2 Karten, Vorschau der Ticketmail nennt beide Inhaber.
- Risiko: gering (additives Feld). Aufwand: klein bis mittel.
- Bezug: MP1 (Uebertragen) aendert Besteller und/oder Inhaber; MP2 zeigt Begleitkarten beim Besteller (E15).

### Etappe MP1: Ticket uebertragen (LUNA-OS, ohne Mitgliederbereich)

- Status: umgesetzt 2026-11-30 (CEO-Go „Go fuer MP1“, E7/E8). Umsetzung: `core/ofc_uebertragen.py` (`plan`, `uebertragen`, `verlauf`), Ereignis `ofc_uebertragung` (von/an, Grund, bezahlt, Teilzahlung) im Fanclub-Protokoll; erst Datei umbenennen (O2), dann Verlauf, Person (`ofc_mitglied`) und ggf. Begleitkarte aufheben. `GET /api/ofc/ticket/<nr>/uebertragen/vorschau`, `POST /api/ofc/ticket/<nr>/uebertragen` (Bestaetigung, Pflicht-Grund, `teil_ok`, auch neue externe Person). Ticketmails vor der Uebertragung zaehlen nicht mehr (Reihenfolge im Protokoll); Automatik (TV8) sendet nach Uebertragung einer bezahlten Karte an die neue Person. Name-„Rueckgaengig“ nach einer Uebertragung gesperrt -> „Zurueck an …“. Oberflaeche: Dialog „✏️ Person“ -> „🔁 Uebertragen“ / „↩︎ Zurueck an …“, Vorschau mit Folge (bezahlt/offen/Teilzahlung), Verlauf „🔁 Uebertragen“ in Ganzseite und Seitenfenster, Karte zeigt „🔁 von …“. Tests `test_ofc_uebertragen.py` (10) mit Gegenproben.

- Ziel: Am Ticket (Ganzseite und Seitenfenster) „🔁 Uebertragen“: neue Person waehlen (Mitglied oder externe Person),
  Pflicht-Grund, Datum; Vorschau, was passiert.
- Regeln:
  - **bezahlt:** bleibt bezahlt; Hinweis „Zahlung privat von <neu> an <alt>“; Kasse und PayPal-Zuordnung unveraendert.
  - **nicht bezahlt:** nach E7 (offen fuer die neue Person).
  - Ticket-Datei wird wie bei O2 umbenannt (nie loeschen); Verlauf je Ticket („uebertragen von … an …“).
  - Ticketversand an die neue Person per Knopf (bzw. Automatik nach TV8 bei bezahlt); kein Haken (E8: nur unser System).
  - Kennzahlen, Zahlungsbitten und die Mitgliederansicht zeigen das Ticket nur noch bei der neuen Person.
- Gate: Tests mit Gegenproben (bezahlt bleibt bezahlt, Kasse unveraendert, alte Person sieht das Ticket nicht mehr,
  ohne Grund abgelehnt, Zurueck-Uebertragen moeglich); Sichtabnahme Rechner/iPad/iPhone.
- Verifikation: Testspiel -> Karte uebertragen -> `spiel_detail` zeigt neue Person, `bezahlt_stand` unveraendert,
  `tickets_je_mitglied(alt)` ohne die Karte.
- Risiko: falsche Person -> Zurueck-Uebertragen mit Grund. Aufwand: klein bis mittel.

### Etappe MP2: Mitgliederbereich -- Grundgeruest, Anmeldung, nur lesen (nur im Heimnetz)

- Ziel: Container `ofc-portal`, Portal-Auszug und -Warteschlange, Anmelde-Link per Mail, Seiten „Meine Spiele und
  Tickets“ (nur bezahlte Tickets mit PDF/Wallet), „Meine Zahlungen“, „Meine Daten“ (nur Anzeige).
- Gate: Tests mit Gegenproben (fremde Daten nie sichtbar, unbezahlte Tickets nie downloadbar, abgelaufener/benutzter
  Link abgelehnt, Gekuendigte nach Ende gesperrt); Sichtabnahme Rechner/iPad/iPhone mit erfundenen Daten; nur im
  Heimnetz erreichbar.
- Verifikation: Login mit Test-Mitglied, Download nur nach Zahlung; Portal-Container ohne `.env`-Zugriff (Pruefung
  der Mounts).
- Risiko: Datenleck -> Auszug enthaelt nur eigene Daten, Container ohne Schluessel; Rueckweg Container stoppen.
  Aufwand: mittel bis gross.

### Etappe MP3: Mitgliedschaftsanfrage (oeffentliches Formular)

- Status: umgesetzt 2026-11-30 (CEO-Go „Go fuer MP3“), Branch `ai/ofc-mp3-anfrage`. Umsetzung: Container `ofc-portal` (`ofc_portal/server.py`, nur Standardbibliothek, ohne Schluessel; Formular mit allen Feldern nach E9/E9a/E9c, Satzung lesbar + PDF, Pflicht-Haken Satzung/Datenschutz, Fallenfeld, Mindestzeit, Grenzen je IP, Bestaetigung nur per Knopf); LUNA-Seite `core/ofc_antrag.py` (Pruefung, offene Antraege in `ofc_portal_daten/offen/` mit gehashtem Token, M1/M2 automatisch mit Grenzen, Anfrage im Verzeichnis mit Quelle `formular` und bestaetigter Satzungsfassung, Hinweis „gleiche E-Mail wie Nr. …“, Glocke); Anfrage-Reiter: „Als Mitglied aufnehmen“ mit Nummer, Willkommensmail M3 (Vorschau, anteiliger Beitrag, Verwendungszweck `Jahr-Nummer`) und „Ablehnen“ (Status `abgelehnt`, bleibt erhalten, M4 optional); Beitragseingang per Verwendungszweck `Jahr-Nummer` automatisch (`ofc_beitraege.zweck_beitrag`). Schalter `OFC_PORTAL_AN`, Link-Adresse `OFC_PORTAL_URL`. Nur im Heimnetz (Port 8770). Tests `test_ofc_antrag.py` (14) und `ofc_portal/tests` (9), Gegenproben rot geprueft. Loeschfrist (CEO 2026-11-30): nicht bestaetigte Antraege und Transportkopien der Warteschlange werden nach **30 Tagen** geloescht (`ofc_antrag.aufraeumen`, stuendlich), bestaetigte Antraege und das Fanclub-Protokoll bleiben. Satzung F2 freigegeben 2026-11-30 (Ausgabestand 30.11.2026).

- Dazu (E9e): Beitragseingaenge per Verwendungszweck `Jahr-Nummer` automatisch zuordnen (wie bei Tickets `Spieltag-Nummer`).
- Ziel: Formular mit Feldern nach E9/E9a, Satzung im Formular lesbar und als PDF herunterladbar, Pflicht-Haken
  (Satzung, Datenschutz); Bestaetigung der Mail-Adresse per Link, danach Anfrage im LUNA-Verzeichnis (Status `anfrage`,
  mit bestaetigter Satzungsfassung); Hinweis an den CEO in LUNA-OS (kein Telegram). Anfrage-Reiter: Bestaetigen nach
  E9b (Nummer, Mitgliederliste, Bestaetigungsmail mit anteiligem Beitrag nach E9c) oder Ablehnen (ohne Begruendung
  nach § 4 Abs. 2, Mail optional).
- Gate: Tests (ohne Bestaetigung keine Anfrage, Spamschutz greift, Doppel-Anfragen erkannt); Sichtabnahme.
- Risiko: Spam -> Begrenzung + Bestaetigung. Aufwand: klein bis mittel.

### Etappe MP4: Eigene Daten aendern, Mail-Adresse mit Bestaetigung

- Ziel: Adresse, Handy usw. direkt aendern (Verlauf, E4); neue Mail-Adresse erst nach Link an die neue Adresse,
  Hinweis-Mail an die alte.
- Gate: Tests (Mail-Adresse ohne Bestaetigung unveraendert, Link nur einmal, Verlauf vollstaendig); Sichtabnahme.
- Risiko: Uebernahme eines Kontos -> Hinweis an die alte Adresse, Bestaetigung an die neue. Aufwand: klein bis mittel.

### Etappe MP5: Kuendigungsanfrage

- Ziel: Mitglied stellt Kuendigung (Frist/Enddatum nach E10) -> Anfrage in LUNA-OS -> CEO bestaetigt (bestehendes
  „Kuendigen“ aus MV2) -> Bestaetigungsmail; Ablehnen mit Grund moeglich.
- Gate: Tests (ohne CEO-Bestaetigung kein Statuswechsel, Mail erst nach Bestaetigung); Sichtabnahme.
- Risiko: gering. Aufwand: klein.

### Etappe MP6: Freischalten nach aussen, Sicherheitspruefung, Abnahme

- Ziel: Anleitung fuer den CEO: DNS-Eintrag `mitglieder.hsvinside.de` bei All-Inkl (CNAME auf die NAS-Adresse),
  Reverse-Proxy-Regel und Zertifikat in DSM. Danach gezielte Pruefung von aussen (Header, Begrenzung, fremde Daten,
  Pfade), Freigabe der Texte aus MP0 durch die Fachperson, Testlauf mit 2-3 echten Mitgliedern, dann alle.
- Gate: Pruefliste CISO bestanden; Datenschutz/Impressum freigegeben; Testmitglieder bestaetigen Anmeldung und Download.
- Rueckweg: Reverse-Proxy-Regel deaktivieren (Bereich sofort offline), Container stoppen.
- Aufwand: mittel (vor allem Pruefung und Abstimmung).

## Reihenfolge, Aufwand, Deploy

MP0a (Satzung in LUNA) kommt vor MP3, weil das Formular die freigegebene Satzungsfassung zeigt. MP0, MP1a und MP1 sind unabhaengig vom Mitgliederbereich (MP1a und MP1 koennen sofort nach Go gebaut werden;
Empfehlung: MP1a vor MP1, weil die Uebertragung beide Rollen kennen muss). MP2 -> MP3/MP4/MP5 (in beliebiger Reihenfolge) ->
MP6. Gesamt grob 5-7 Arbeitstage. Deploys: MP1 nur `luna-os`; ab MP2 zusaetzlich neuer Container `ofc-portal`
(Compose-Aenderung, CEO startet); Freischaltung nach aussen erst in MP6.

## Dokumentationspflichten

`projekt_changelog.md`, Etappen-Status hier, `ROADMAP.md`, `docs/entscheidungs-register.md` (revidiert „OFC nur fuer den
CEO sichtbar“ fuer die eigenen Daten der Mitglieder), `governance/zugriffs-policy.md` (neuer Zugang `ofc_portal`,
`hsvinside_mail` neue Mailarten), `docs/datenfluesse.md`, `docs/datenschutz-ki-nutzung.md`, `docs/bekannte-fehler.md`,
`AGENTS.md` Abschnitt 7 (neue Ordner `portal_auszug/`, `portal_queue/`, ggf. `ofc_portal/`), `OFC_ROADMAP.md` (Verweis).

## Definition of Done

MP6 bestanden, Texte freigegeben, Testmitglieder und CEO haben abgenommen; Status „abgeschlossen“ traegt Claude Code ein.
