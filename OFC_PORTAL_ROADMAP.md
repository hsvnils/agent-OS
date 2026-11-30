# Roadmap: OFC Mitgliederbereich -- mitglieder.hsvinside.de (Anfrage, Mein Bereich, Ticket uebertragen, Kuendigung)

- Status: in Umsetzung
- Stand: 2026-11-30
- Arbeitsbranch: `ai/ofc-portal-roadmap`
- Basiscommit: `f6e7961`
- Naechster Schritt: MP1 umgesetzt 2026-11-30 (Branch `ai/ofc-mp1-uebertragen`, wartet auf Push/Merge/Deploy und Sichtabnahme). MP1a live seit 2026-11-30 (Sichtabnahme offen). Danach MP0 (E9-E11) bzw. MP2; offene Entscheidungen E9-E13, E15.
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

## Offene Entscheidungen (CEO)

| Nr | Frage | Empfehlung |
|---|---|---|
| E9 | Wer darf eine Mitgliedschaft anfragen? | Jede Person mit Mail-Adresse, Pflichtfelder wie im alten Google-Formular; Mindestalter nach Satzung (Angabe Geburtstag). |
| E10 | Kuendigungsfrist und Form | **Nach Satzung** (Text bitte bereitstellen); die Anfrage zeigt Frist und fruehestes Enddatum. |
| E11 | Datenschutzerklaerung und Impressum | Entwurf durch LUNA (CLO), **Pruefung und Freigabe durch eine Fachperson** (Anwalt/Datenschutz), Veroeffentlichung erst danach (`AGENTS.md` 4). |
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

### Etappe MP0: Recht und Konzept (nur Entwuerfe)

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

- Ziel: Formular mit Feldern nach E9, Bestaetigung der Mail-Adresse per Link, danach Anfrage im LUNA-Verzeichnis
  (Status `anfrage`, erscheint wie die bisherigen 11); Hinweis an den CEO in LUNA-OS (kein Telegram).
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

MP0, MP1a und MP1 sind unabhaengig vom Mitgliederbereich (MP1a und MP1 koennen sofort nach Go gebaut werden;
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
