# Roadmap: OFC Mitgliederbereich -- mitglieder.hsvinside.de (Anfrage, Mein Bereich, Ticket uebertragen, Kuendigung)

- Status: in Umsetzung
- Stand: 2026-12-01
- Arbeitsbranch: `ai/ofc-portal-roadmap`
- Basiscommit: `f6e7961`
- Naechster Schritt: **Start erfolgt 2026-12-02** -- Mitgliederbereich unter `https://mitglieder.hsvinside.de` von aussen erreichbar (Pruefskript 31/31 ok, Live-Test CEO ok, `OFC_PORTAL_URL` umgestellt); offen: Info-Mail E18 (128 Adressen: 119 Mitglieder, 9 offene Anfragen) -- Texte freigeben und Versand starten in LUNA-OS; danach Altes Google-Formular schliessen, Gesamtabnahme.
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
| E12 (CEO 2026-12-01: wie empfohlen) | Was sieht ein Mitglied unter „Zahlungen“? | Eigene Ticketzahlungen (Spiel, Betrag, bezahlt am, Zahlart) und eigene Beitraege (Jahr, Soll, bezahlt); **keine** Kassen- oder Fremddaten. |
| E13 (CEO 2026-12-01: wie empfohlen) | Gekuendigte und Archiv | Anmeldung bis zum Ende der Mitgliedschaft, danach gesperrt; Daten bleiben im LUNA-Verzeichnis (nie loeschen ohne CEO-Tor). |
| E15 (CEO 2026-12-01: wie empfohlen) | Wer sieht eine Begleitkarte im Mitgliederbereich? | **Nur der Besteller** (er hat bezahlt und bekommt die Mail); ist die Inhaberin selbst Mitglied, sieht sie die Karte zusaetzlich nur zur Info, **ohne** Download. |
| E17 (CEO 2026-12-01) | WhatsApp-Gruppen | **Alle** Mitglieder bekommen den Einladungslink der Fanclub-Gruppe, **Gold und Foerder** zusaetzlich den Link der Ticketinfo-Gruppe -- in der Willkommensmail (M3) und im Mitgliederbereich. Links stehen nur auf der NAS (Einstellung in LUNA-OS, nicht im oeffentlichen Git). |
| E17a (CEO 2026-12-01) | Erwartung Gold-Mitgliedschaft | Hinweis im Formular (Gold/Foerder), in M3 und im Mitgliederbereich: Kartenkontingent des HSV sehr begrenzt, Auswaertsspiele kaum moeglich, keine Stehplaetze. |
| E18 (CEO 2026-12-01: wie empfohlen) | Bekommen die **bisherigen** Mitglieder die WhatsApp-Links (E17) einmalig per Mail? | **Ja, eine Mail je Adresse nach CEO-Klick** (Vorschau, Text zur Freigabe; Gold/Foerder mit beiden Links, Standard mit dem Gruppenlink; zugleich Hinweis auf den Mitgliederbereich, sobald er nach aussen frei ist -- also erst mit MP6). |
| E19 (CEO 2026-12-01: wie empfohlen) | Wer darf sich auf Karten bewerben? | **Gold und Foerder** mit **bezahltem Beitrag** des laufenden Jahres (altes Formular: „Bei nicht gezahltem Mitgliedsbeitrag werden keine Tickets bestellt“), mit eingetragener **HSV-Mitgliedsnummer** (HSV: 1 Karte je Person und HSV-Nummer). Fehlt etwas, zeigt der Bereich, was fehlt. |
| E20 (CEO 2026-12-01: wie empfohlen) | Bewerbungsfrist im Mitgliederbereich | **HSV-Frist minus 2 Tage** (Vorschlag aus MP9, vom CEO je Spiel aenderbar); danach geschlossen, der CEO sieht die fertige Liste fuer das HSV-Formular. |
| E21 (CEO 2026-12-01: wie empfohlen) | Was, wenn der HSV weniger Karten gibt, als Bewerbungen da sind? | **Der CEO entscheidet in LUNA-OS** (kein Automatismus); als Hilfe je Bewerbung: Datum, Karten dieser Saison bisher, Heim/Auswaerts, verbunden mit. Danach Zu-/Absage im Bereich (und per Mail, Text zur Freigabe). |
| E22 (CEO 2026-12-01: wie empfohlen) | Mitglieder verbinden (MP8): Grenzen | **Beide aktiv und bewerbungsberechtigt (E19)**; eine Person kann nur **einem** Besteller zugeordnet sein; ein Besteller hoechstens **3** Verbundene; loesen kann jede Seite jederzeit (Hinweis-Mail an die andere). Die verbundene Person bleibt Inhaberin, der Besteller zahlt und bekommt die Mail (wie MP1a/E14/E15). |
| E23 (CEO 2026-12-01: wie empfohlen) | Info an Gold/Foerder, wenn ein neues Spiel zur Bewerbung offen ist | **Keine Massenmail.** LUNA zeigt im Bereich „Neu“ und liefert dir einen Text zum Kopieren fuer die WhatsApp-Ticketgruppe (Veroeffentlichen bleibt bei dir). |
| E24 (CEO 2026-12-01: wie empfohlen) | Zahlungsfrist und PayPal-Adresse | Wie im alten Formular: **7 Tage** nach Zahlungsbitte; Feld „PayPal-Adresse“ im Mitgliederbereich (darf von der Mail-Adresse abweichen), damit eingehende Zahlungen zugeordnet werden. Zahlweg unveraendert PayPal an moin@ mit Verwendungszweck `<Spieltag>-<Nr>` (statt „Freunde & Familie“-Hinweis: Text zur Freigabe). |
| E25 (CEO 2026-12-01: wie empfohlen) | Zahlung und Ticketmail bei verbundenen Mitgliedern (CEO 2026-12-01: **eine** Zahlung je Spiel fuer alle Karten des Bestellers, beide Karten bezahlt, beide Tickets in **einer** Mail an den Besteller, darin je Person getrennt mit Hinweis, welches Ticket fuer wen ist) | **Verwendungszweck bleibt `<Spieltag>-<Nr. Besteller>`** (z. B. `13-0001`): Die verbundene Person ist Inhaberin einer Begleitkarte des Bestellers, Zahlungsbitte und Zuordnung laufen schon heute je Besteller ueber alle seine Karten (100 € fuer 2 x 50 € -> beide bezahlt, TV4). Kuerzer und weniger Tippfehler als `13-0001-0002`; die Zahlungsbitte nennt beide Karten mit Namen. **Neu in MP8:** Zahlungsbitte und Ticketmail je Person gegliedert (erst Besteller, dann jede verbundene Person mit ihrem Platz, PDF-Dateiname und Wallet-Link). |
| E26 (CEO 2026-12-01: wie empfohlen) | Bekommt ein **gekuendigtes** Mitglied seine **bezahlten** Karten kommender Spiele noch per Ticketmail? Heute sperrt OFC_MITGLIEDER E4 jede Nachricht an Gekuendigte; M9 sagt „bezahlte Karten bleiben gueltig“. | **Ja, nur bezahlte Karten** (Ticketmail wie bisher, automatisch nach TV8); Zahlungsbitten bleiben gesperrt, unbezahlte Karten gehen bei der Kuendigung an den Fanclub zurueck (E10a). Bis zur Entscheidung: Versand von Hand (Sperre unveraendert). |
| E27 (CEO 2026-12-01: wie empfohlen) | Zertifikat fuer `mitglieder.hsvinside.de` braucht Port 80 | **Port 80 dauerhaft auf die NAS** (DSM leitet auf HTTPS um, beantwortet nur die Let's-Encrypt-Pruefung); Netzwerk-Wache erlaubt dann 80. |
| E28 (CEO 2026-12-01: wie empfohlen) | Abgelehnte Antraege: wie lange aufbewahren? | **3 Monate** nach der Entscheidung, dann loeschen (heute bleiben sie unbegrenzt -> Loeschfunktion noetig, siehe MP10). |
| E29 (CEO 2026-12-01: wie empfohlen) | Ehemalige Mitglieder: wie lange aufbewahren? | **Bis Ende des folgenden Kalenderjahres** (Rueckfragen zu Beitraegen/Karten), dann loeschen -- LUNA zeigt faellige Loeschungen, du bestaetigst (MP10). |
| E30 (CEO 2026-12-01: wie empfohlen) | Welche Daten gehen jaehrlich an den HSV e. V. (Satzung § 21)? | **Name, Anschrift, Geburtsdatum, ggf. HSV-Mitgliedsnummer**. |
| E31 (CEO 2026-12-01: wie empfohlen) | Impressum ohne Telefonnummer? | **Ja, nur E-Mail** (dein Wunsch, nichts Weiteres online); kleines Restrisiko, weil ein zweiter schneller Kontaktweg teils verlangt wird. |
| E11b (CEO 2026-12-01) | Wer gibt Impressum und Datenschutz frei? | **Der CEO selbst** (keine Fachperson) -- Endfassung `strategie/website/recht.json` nach E28-E31. |
| E11a (CEO 2026-12-01) | Anschrift fuer Impressum/Datenschutz | **Der CEO als Vorstand** mit seiner Anschrift in Tangstedt (= Sitz des Fanclubs); in den Entwuerfen 01/02 eingetragen (nicht im Git). Fachperson weiter offen. |
| E16 (CEO 2026-11-30) | Satzung in LUNA | Satzung als Text in LUNA (Fassungen mit Verlauf, auf der NAS, nicht im Git); naechste Fassung mit den Korrekturen „Google-Formular“ -> Online-Formular des Fanclubs (§ 4) und einheitlichem Ausgabestand (§ 22); **PDF im HSVInside-Layout** zum Herunterladen. Gueltig wird eine Fassung erst mit CEO-Freigabe (Vorstandsbeschluss § 20). |

## Offene Entscheidungen (CEO)

Keine (Stand 2026-12-01). Auftragsverarbeitungsvertrag mit All-Inkl besteht (CEO 2026-12-01); Logfiles im KAS stellt der
CEO auf „IP-Adressen vollstaendig anonymisieren“ und Loeschfrist 7 Tage (so steht es in der Datenschutzerklaerung).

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
- Kartenbewerbung im Mitgliederbereich, Mitglieder verbinden, HSV-OFC-Seite und Bewerbungsstand (MP7-MP9, Plan CEO 2026-12-01).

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

- Status: umgesetzt 2026-12-01 (CEO-Go „Go fuer MP2“, E12/E13/E15 wie empfohlen), Branch `ai/ofc-mp2-mitgliederbereich`.
  Umsetzung: Portal (`ofc_portal/server.py`) mit `/anmelden` (Antwort immer gleich), `/login` (Link per Knopf einloesen),
  `/mein` (Uebersicht, naechste Spiele, offene Beitraege, WhatsApp-Links), `/mein/tickets` (nur bezahlte Karten; PDF und
  Wallet nur beim Besteller und nur fuer kommende Spiele; Begleitkarte bei der Inhaberin nur zur Info; Ticketverlauf),
  `/mein/zahlungen` (E12), `/mein/daten` (nur Anzeige), Abmelden mit CSRF-Token; mehrere Mitglieder unter einer Adresse
  sind in einer Sitzung umschaltbar. LUNA-Seite `core/ofc_bereich.py` in derselben Warteschlange: Anmelde-Link M5
  (gehasht, 15 min, einmalig, 3 je Adresse/Stunde, 60 je Stunde), Sitzung nur als Hash (30 Tage), Auszug je Mitglied
  `auszug/m/<nr>.json` + PDF-Kopien `auszug/t/` alle 30 s (veraltete Kopien entfernt, Originale unberuehrt), Gekuendigte
  nach Ende ohne Auszug und Sitzung (E13). LUNA-OS: OFC -> Mitglieder -> „🌐 Mitgliederbereich“ (Zaehlungen,
  WhatsApp-Links E17). M3 mit WhatsApp-Links und Gold-Hinweis (E17a). Tests `test_ofc_bereich.py` (8) und
  `ofc_portal/tests` (+4), Gegenproben rot geprueft. Keine Compose-Aenderung (gleiche Mounts); Neustart `luna-os` und
  `ofc-portal`.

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

- Status: umgesetzt 2026-12-01 (CEO-Go „Go fuer MP4 und MP5“), Branch `ai/ofc-mp4-mp5`. „Meine Daten“: feste Angaben
  (Nummer, Name, Geburtstag, Mitgliedschaft, Mitglied seit) mit Hinweis „an moin@ schreiben“; Formular Handy, Strasse,
  PLZ, Ort, HSV-Mitglied Ja/Nein, HSV-Nummer, anderer Fanclub -> Auftrag `daten`, LUNA prueft Sitzung und Nummer erneut,
  uebernimmt direkt mit Verlauf (`von` = `portal:<nr>`, hoechstens 20 Aenderungen je Tag). E-Mail: Auftrag
  `mail_aendern` -> M6 mit Link (24 h, gehasht in `ofc_portal_daten/login/mailwechsel.json`) an die neue, M7 an die alte
  Adresse (neue nur maskiert); uebernommen erst nach Klick (per Knopf); hoechstens 3 je Tag; ein neuer Wunsch ersetzt den
  alten; Sperren durch den CEO in LUNA-OS („🌐 Mitgliederbereich“). Dazu Nachbesserungen MP2 (CEO 2026-12-01):
  Stildatei mit Versionsnummer (BF-103), Zahlungen mit „bezahlt“ und Verwendungszweck, Vorstand mit beiden WhatsApp-Links.

- Ziel: Adresse, Handy usw. direkt aendern (Verlauf, E4); neue Mail-Adresse erst nach Link an die neue Adresse,
  Hinweis-Mail an die alte.
- Gate: Tests (Mail-Adresse ohne Bestaetigung unveraendert, Link nur einmal, Verlauf vollstaendig); Sichtabnahme.
- Risiko: Uebernahme eines Kontos -> Hinweis an die alte Adresse, Bestaetigung an die neue. Aufwand: klein bis mittel.

### Etappe MP5: Kuendigungsanfrage

- Status: umgesetzt 2026-12-01, Branch `ai/ofc-mp4-mp5`. Seite „Mitgliedschaft kuendigen“ (Erklaerung § 6, E10a, Haken,
  freiwillige Nachricht) -> Auftrag `kuendigung` -> Vermerk `kuendigung_angefragt` im Verzeichnis (Status bleibt
  Mitglied), M8 automatisch, Glocke. LUNA-OS: Bestaetigen mit Vorschau M9 (Saetze zu bezahlten/unbezahlten Karten je nach
  Lage) -> unbezahlte Karten kommender Spiele gehen an den Fanclub zurueck (Besteller leer, Begleitkarte aufgehoben),
  Archiv mit heutigem Datum (MV2), M9 optional; Ablehnen nur mit Grund, ohne Mail. Offen: E26 (Ticketmail fuer bezahlte
  Karten nach Kuendigung).

- Ziel: Mitglied stellt Kuendigung (Frist/Enddatum nach E10) -> Anfrage in LUNA-OS -> CEO bestaetigt (bestehendes
  „Kuendigen“ aus MV2) -> Bestaetigungsmail; Ablehnen mit Grund moeglich.
- Gate: Tests (ohne CEO-Bestaetigung kein Statuswechsel, Mail erst nach Bestaetigung); Sichtabnahme.
- Risiko: gering. Aufwand: klein.

### Etappe MP6: Freischalten nach aussen, Sicherheitspruefung, Abnahme

- Vorbereitet 2026-12-01 (CEO: „Bereite die Anleitung fuer MP6 schon mal vor“): Anleitung
  `strategie/ofc-portal/05-anleitung-mp6.md` (nicht im Git) -- Teil A Code nach Go (Portal nur ueber den Proxy an
  127.0.0.1, Cookie immer Secure + HSTS, echte Absender-IP fuer die Grenzen ueber `X-Forwarded-For` nur vom Proxy,
  Impressum/Datenschutz-Seiten, Pruefskript, E18-Mail), Teil B CEO (DNS-CNAME bei All-Inkl, ggf. Port 80, Zertifikat,
  Reverse-Proxy-Regel, `OFC_PORTAL_URL`, SPF/DKIM/DMARC), Teil C CISO-Pruefliste, Teil D Start mit Testmitgliedern,
  Rueckweg. Anschrift (E11a) und E27 entschieden 2026-12-01; Impressum/Datenschutz vom CEO freigegeben (E11b).
- Start 2026-12-02 (CEO: „Leg los!“): Schalter B0 in `deploy/docker-compose.yml` (Port nur `127.0.0.1:8770`,
  `PORTAL_HINTER_PROXY=1`, `PORTAL_NUR_HTTPS=1`); Info-Mail E18 erweitert (CEO): offene Anfragen ohne Nummer bekommen M15
  mit ihren gespeicherten Angaben und drei Wegen (neu beantragen, korrigieren, loeschen lassen), Mitglieder-Mail M14 mit
  Hinweis fuer faelschlich Angeschriebene (z. B. schon Gekuendigte); Weiterleitungsseite fuer Web Station
  (`deploy/web_station/index.html`, ersetzt die Synology-Begruessung auf 80/443, A26 -- auf der NAS eingespielt, geprueft 2026-12-14); Pruefskript: Port 80 des
  Mitgliederbereichs ohne Portal/Cookie.
- Teil A umgesetzt 2026-12-01 (CEO-Go „Go fuer W3, MP6 Teil A und MP10“), Branch `ai/ofc-start-w3-mp6a-mp10`: Portal mit
  Schaltern `PORTAL_HINTER_PROXY` (echte Absender-IP aus X-Real-IP/X-Forwarded-For nur, wenn die Verbindung vom Proxy
  kommt) und `PORTAL_NUR_HTTPS` (Cookie Secure, HSTS) -- wirksam erst am Starttag (B0); Impressum/Datenschutz-Links in
  jeder Fusszeile und im Formular (`PORTAL_RECHT_URL`, Standard hsvinside.de); Pruefskript `scripts/ofc_aussenpruefung.py`;
  E18 Info-Mail M14 an alle (Freigabe + Start in LUNA-OS, 20 je Stunde -- seit 2026-12-02 auf CEO-Wunsch 30 je Stunde, je Adresse einmal). Tests (+2 Proxy, +2 Skript,
  E18), Gegenproben rot geprueft.

- Ziel: Anleitung fuer den CEO: DNS-Eintrag `mitglieder.hsvinside.de` bei All-Inkl (CNAME auf die NAS-Adresse),
  Reverse-Proxy-Regel und Zertifikat in DSM. Danach gezielte Pruefung von aussen (Header, Begrenzung, fremde Daten,
  Pfade), Freigabe der Texte aus MP0 durch die Fachperson, Testlauf mit 2-3 echten Mitgliedern, dann alle.
- Gate: Pruefliste CISO bestanden; Datenschutz/Impressum freigegeben; Testmitglieder bestaetigen Anmeldung und Download.
- Rueckweg: Reverse-Proxy-Regel deaktivieren (Bereich sofort offline), Container stoppen.
- Aufwand: mittel (vor allem Pruefung und Abstimmung).

### Etappe MP7: Kartenbewerbung im Mitgliederbereich (ersetzt das Google-Formular)

- Status: umgesetzt 2026-12-01, Branch `ai/ofc-mp8-mp7`. Spieltage kommen aus der HSV-OFC-Seite (MP9, ueber den
  Netz-Agenten) -- ein eigener Spielplan-Abruf ist damit nicht noetig; offen fuer Mitglieder bis HSV-Frist minus 2 Tage
  (E20), der CEO kann je Spieltag oeffnen/schliessen, Frist und Hinweis setzen (`ofc_bewerbung_spiel`). Portal „Karten“:
  offene Spiele, Bewerben fuer sich und verbundene Mitglieder (Pruefung E19: Gold/Foerder/Vorstand, HSV-Nummer, kein
  offener Beitrag des laufenden Jahres, 1 Karte je Person), Zurueckziehen bis zur Frist, Stand der eigenen Bewerbungen,
  Hinweistexte aus dem alten Formular, PayPal-Adresse unter „Meine Daten“ (E24). LUNA-OS „🏟 HSV-Bewerbungen“ ->
  „👥 Bewerbungen“: Liste (Name, HSV-Nr., ueber wen, Karten der Saison), CSV fuer das HSV-Formular, Vergabe
  zugeteilt/abgesagt (E21), Ergebnis-Mail M13 je Besteller nur nach Freigabe der Texte. Ereignis `ofc_bewerbung`.
  Tests `test_ofc_bewerbung.py` (9), `ofc_portal/tests` (+1), Gegenproben rot geprueft. Zuteilung -> Tickets bleibt
  Handarbeit im Dialog „✏️ Person“ (Vorschlag ueber Verbindungen).

- Auftrag (CEO 2026-12-01): Spiele der Saison nicht mehr von Hand in ein Google-Formular eintragen, sondern in LUNA;
  Gold- und Foerdermitglieder bewerben sich im Mitgliederbereich. Grundsatz: **1 Karte je Mitglied** (HSV: 1 Karte je
  Person und HSV-Mitgliedsnummer); ueber MP8 auch fuer verbundene Mitglieder.
- Ziel: Spielplan der Saison holt LUNA ueber den **Netz-Agenten** (Auftragsart `seiten`, feste Adresse, regelbasiert
  ausgewertet, kein Modell; ersetzt die feste Datei `core/ofc_spielplan.py`, Terminverlegungen werden erkannt). Je Spiel
  in LUNA-OS: Bewerbung offen/zu, Frist (E20), Hinweistext. Im Mitgliederbereich: Liste offener Spiele, „Bewerben“
  (je Spiel fuer sich und verbundene Mitglieder), Stand je Bewerbung (offen, beim HSV angefragt, zugeteilt, abgesagt),
  Zurueckziehen bis zur Frist. In LUNA-OS: Bewerbungen je Spiel, Liste fuer das HSV-Formular (Name, HSV-Nr.,
  HSVInside-Nr.), Zuteilung (E21) -> uebernimmt die Personen spaeter in die Tickets des Spiels (Besteller/Inhaber).
- Hinweistexte aus dem alten Formular (CEO 2026-12-01) werden im Bereich gezeigt: 1 Ticket je Person und HSV-Nummer;
  keine Stehplaetze bei Heimspielen; Kontingent haengt vom HSV bzw. der Stadiongroesse ab; wir bestellen so, dass
  moeglichst alle zusammen sitzen (Nordtribuene 28B/28C); Bewerbung ist keine Garantie, auswaerts oft nur wenige
  Karten; ohne bezahlten Beitrag keine Karten (E19); Zahlung innerhalb von 7 Tagen nach Zahlungsbitte (E24).
- Gate: Tests (nur Berechtigte, 1 Karte je Person, Frist greift, fremde Bewerbungen nie sichtbar); Sichtabnahme.
- Abhaengig von: MP2 (Anmeldung); nach aussen erst mit MP6. Aufwand: mittel bis gross.

### Etappe MP8: Mitglieder verbinden („fuer ein anderes Mitglied mitbestellen“)

- Status: umgesetzt 2026-12-01 (CEO-Go „Go fuer MP8 und MP7“), Branch `ai/ofc-mp8-mp7`. `core/ofc_bewerbung.py`:
  Anfrage per Nummer (Antwort immer gleich, hoechstens 5 je Tag), Annahme nur durch die angefragte Person, Grenzen nach
  E22 (beide Gold/Foerder oder Vorstand, je Person ein Besteller, hoechstens 3, Verbundene sind selbst keine Besteller),
  Loesen durch beide Seiten oder den CEO; Ereignis `ofc_verbindung`. Portal „Karten“ -> „Mitbestellen“; LUNA-OS
  „🌐 Mitgliederbereich“ zeigt Verbindungen (Loesen). Begleitkarten-Vorschlag (E14) nutzt aktive Verbindungen. E25:
  Zahlungsbitte und Ticketmail je Person gegliedert (Besteller zuerst), Verwendungszweck bleibt `<Spieltag>-<Nr. Besteller>`.
  Hinweis-Mails M10 (Anfrage) und M11 (geloest) erst nach Freigabe der Texte (Entwurf in `strategie/ofc-portal/03`).
- Nachtrag 2026-12-02 (CEO: „Ich trage die Namen der Leute an den Spielen ein … daran muesstest du erkennen, ob
  jemand Karten bekommen hat“): Das Fenster „👥 Bewerbungen“ belegt offene Bewerbungen **laut Spiel** vor (Ticket am Spiel
  ueber die gemerkte Mitgliedsnummer bzw. den Inhaber einer Begleitkarte -> zugeteilt, sonst abgesagt). Ohne eingetragene
  Tickets kein Vorschlag. Nur Vorschlag: gespeichert erst mit „Vergabe speichern“, Mail nur mit Haken. Hinweise: Ticket
  ohne Bewerbung, gespeicherter Stand weicht vom Spiel ab. `ofc_bewerbung.laut_spiel`, Tests `TestLautSpiel`.

- Auftrag (CEO 2026-12-01): Beispiel Besteller mit Partnerin -- statt sich bei ihr einzuloggen, traegt er im eigenen
  Bereich ihre **HSVInside-Mitgliedsnummer** ein; in ihrem Bereich erscheint eine Anfrage „annehmen/ablehnen“; nach dem
  Annehmen kann er fuer beide bewerben (2 Karten).
- Ziel: Erklaerung im Bereich; Anfrage mit Nummer (keine Namenssuche -> kein Ausforschen fremder Mitglieder; Antwort
  gleich, ob die Nummer existiert); Annahme nur durch die angefragte Person in ihrem Bereich; Loesen jederzeit von beiden
  Seiten (Hinweis-Mail); in LUNA-OS sichtbar, der CEO kann loesen; Vorschlag fuer Begleitkarten (E14) kommt automatisch
  daraus. Grenzen nach E22.
- Ideen von LUNA: gemeinsame Adresse (wie heute oft) -> Verbindung entfaellt, beide stehen schon in einer Sitzung; die
  verbundene Person sieht im eigenen Bereich, fuer welche Spiele sie mitbeworben wurde, und kann eine einzelne
  Bewerbung fuer sich zurueckziehen; Begrenzung der Anfragen (z. B. 5 je Tag), damit niemand Nummern durchprobiert.
- Gate: Tests (ohne Annahme keine Verbindung, nur eigene Nummern, Loesen wirkt sofort); Sichtabnahme. Aufwand: mittel.

### Etappe MP9: HSV-OFC-Seite und Bewerbungsstand (nur LUNA-OS)

- Status: umgesetzt 2026-12-01 (CEO-Go „Go fuer MP9“), Branch `ai/ofc-mp9-hsv`. `core/ofc_hsv.py`: Seite taeglich ab 07:00
  im 15-Minuten-Lauf ueber den Netz-Agenten (`seiten`, regelbasiert; an der echten Seite geprueft: Spieltage 12-26, 4
  offene Formulare), Formular-Links nur von hsv.de-Hosts; Aenderungen als `ofc_hsv_angebot`; neues Formular -> To-do
  (Frist minus 1 Tag, 18:00) und Glocke -- **nur wenn fuer den Spieltag noch keine Anfrage bekannt ist** (Mails werden
  vorher gelesen). HSV-Mails ohne Ticket-PDF: Bewerbung/Zusage/Absage regelbasiert (`ofc_hsv_mail`, ohne Mailtext),
  rueckwirkend per Knopf (1 Jahr), Vorschau „Mail-Erkennung“ mit Betreff und erkannten Feldern zum Nachschaerfen; Stand
  von Hand je Spieltag (`ofc_hsv_stand`). LUNA-OS: OFC -> „🏟 HSV-Bewerbungen“ (offen/angefragt/zugesagt, Frist,
  HSV-Formular, Bestellfenster, bestellte Karten, naechster Schritt). Tests `test_ofc_hsv.py` (5), Gegenproben rot
  geprueft. **Offen fuer den Live-Test:** die echten Mail-Muster (Erkennung per Vorschau pruefen, Regeln ggf. nachschaerfen).
  Dazu E26 umgesetzt: bezahlte Karten gehen auch an Gekuendigte (Zahlungsbitten bleiben gesperrt).
  Live 2026-12-01: Seite ok (15 Spieltage); Mail-Erkennung nach den echten Betreffzeilen nachgeschaerft (BF-104,
  live 2026-12-01): „Eure OFC-Ticketanfrage | Paarung“ = Anfrage, Spieltag ueber die Paarung, Vorsaison raus; Uebersicht danach plausibel.

- Auftrag (CEO 2026-12-01): Der HSV veroeffentlicht fuer Fanclub-Vorstaende die Seite
  `https://www.hsv.de/fans/fankultur-und-fanclubs/offizielle-fanclubs/ofc-ticketbestellungen` mit je Spieltag Status
  („Keine OFC-Bewerbungen moeglich“, „Bewerbungsfrist abgelaufen“ oder Link zum Bewerbungsformular mit Frist).
  LUNA soll sie **taeglich** auf neue Links pruefen. Nach dem Eintragen im HSV-Formular kommt eine Mail mit der
  angefragten Kartenzahl, spaeter eine Mail mit der Zusage und dem Bestellzeitraum.
- Ziel: taeglicher Abruf ueber den **Netz-Agenten** (`seiten`, feste Adresse; Auswertung regelbasiert im Netz-Agenten
  oder in LUNA ohne Modell -- ggf. neue feste Schnittstelle mit CISO-Freigabe), Ergebnis je Spieltag: Heim/Auswaerts,
  Zeitraum, Status, Link, Frist. Neuer Link -> Glocke in LUNA-OS + To-do mit Frist. Aus dem Postfach moin@ (nur
  hsv.de/service.hsv.de, regelbasiert, auch **rueckwirkend**): Bewerbungsbestaetigung (Spiel, angefragte Karten) und
  Zusage (Karten, Bestellzeitraum). Uebersicht je Spiel: offen beim HSV (Link da, noch nicht angefragt), angefragt
  (Anzahl), zugesagt (Anzahl, Bestellfenster), bestellt (aus den Rechnungsmails, wie heute). Verbindet MP7 (Bewerbungen
  der Mitglieder) mit dem HSV-Stand.
- Bestand (gezaehlt 2026-12-01, nur Typen): 99 Mails von hsv.de/service.hsv.de/news.hsv.de im Postfach (365 Tage),
  Betreffmuster deuten auf Bewerbungs- und Zusagemails; genaue Muster werden in der Etappe (Vorschau ohne Speichern)
  geprueft.
- Gate: Vorschau mit Zaehlungen vor dem Einschalten; Tests mit erfundenen Mails/Seiten; Sichtabnahme.
- Abhaengig von: nichts (kann vor MP7 gebaut werden); MP7 nutzt das Ergebnis. Aufwand: mittel.

### Etappe MP10: Loeschfristen umsetzen (E28, E29)

- Ergaenzt 2026-12-02 (CEO): **Loeschen auf Wunsch** der Person fuer Anfragen, abgelehnte Antraege und Gekuendigte
  (nie fuer aktive Mitglieder), Trockenlauf + CEO-Bestaetigung, Anfrage wird dabei erledigt (`abgelehnt`); LUNA-OS
  Personenansicht „🗑 Auf Wunsch loeschen“.

- Status: umgesetzt 2026-12-01, Branch `ai/ofc-start-w3-mp6a-mp10`. `core/ofc_loeschung.py`: faellig (abgelehnt +3 Monate,
  ehemalige ab 01.01. des zweiten Jahres), Trockenlauf, Loeschen nur nach CEO-Bestaetigung -- persoenliche Felder in allen
  Verzeichnis-Eintraegen unkenntlich, Protokoll atomar neu geschrieben (unter der Store-Sperre), Nummer/Status/Beitraege
  bleiben, Antragskopien weg; bestaetigte Antragskopien 30 Tage nach Bestaetigung (`aufraeumen`). LUNA-OS
  „🧹 Loeschfristen“ + Glocke. Nicht erfasst (Belege der Kasse): Name auf Tickets/Ticket-Dateien, Zahlernamen aus PayPal.
  Tests `test_ofc_loeschung.py`, Gegenproben rot geprueft.

- Ziel: Was die Datenschutzerklaerung verspricht, wird technisch eingehalten: abgelehnte Antraege nach 3 Monaten,
  ehemalige Mitglieder nach Ende des Folgejahres. LUNA-OS zeigt faellige Loeschungen, der CEO bestaetigt (Loeschen =
  CEO-Tor). Weil das Fanclub-Protokoll nur anhaengt (`fanclub/log.jsonl`), wird geloescht, indem die Eintraege der Person
  im Protokoll unkenntlich gemacht werden (Name, Kontakt, Anschrift, Geburtstag), Buchungen bleiben als Zahlen ohne
  Person; dazu Pruefung der Backup-Aufbewahrung.
- Gate: Tests (nach Loeschung keine personenbezogenen Felder mehr im Protokoll und im Auszug, Kasse und Statistik
  stimmen weiter, ohne Bestaetigung nichts geloescht); Trockenlauf mit Zaehlung. Spaetestens bis zur ersten Frist
  (abgelehnte Antraege: ab Maerz 2027).
- Risiko: falsche Person geloescht -> Trockenlauf, Bestaetigung je Person, Backup. Aufwand: mittel.

- Nachtrag 2026-12-02 (CEO: „Loeschen oder Archivieren-Button an den Mitgliedern“, vor der Info-Mail): in der
  Mitgliederliste je Zeile „🗄 Archivieren“ (Mitglieder, mit Austrittsdatum; danach keine Nachrichten, auch keine
  Info-Mail) und „🗑 Loeschen“ (Archiv/abgelehnt, mit Trockenlauf und Bestaetigung; Grund bei Ehemaligen „vorzeitig
  geloescht“, Nummer und Beitraege bleiben). Branch `ai/ofc-archiv-knoepfe`.

## Reihenfolge, Aufwand, Deploy

MP0a (Satzung in LUNA) kommt vor MP3, weil das Formular die freigegebene Satzungsfassung zeigt. MP0, MP1a und MP1 sind unabhaengig vom Mitgliederbereich (MP1a und MP1 koennen sofort nach Go gebaut werden;
Empfehlung: MP1a vor MP1, weil die Uebertragung beide Rollen kennen muss). MP2 -> MP3/MP4/MP5 (in beliebiger Reihenfolge) ->
MP6. Neu (CEO 2026-12-01): MP9 (unabhaengig, Empfehlung als Naechstes nach MP4/MP5) -> MP8 -> MP7; alles, was Mitglieder
von aussen nutzen, braucht MP6 (Freischalten ueber `mitglieder.hsvinside.de`). Gesamt grob 5-7 Arbeitstage + MP7-MP9. Deploys: MP1 nur `luna-os`; ab MP2 zusaetzlich neuer Container `ofc-portal`
(Compose-Aenderung, CEO startet); Freischaltung nach aussen erst in MP6.

## Dokumentationspflichten

`projekt_changelog.md`, Etappen-Status hier, `ROADMAP.md`, `docs/entscheidungs-register.md` (revidiert „OFC nur fuer den
CEO sichtbar“ fuer die eigenen Daten der Mitglieder), `governance/zugriffs-policy.md` (neuer Zugang `ofc_portal`,
`hsvinside_mail` neue Mailarten), `docs/datenfluesse.md`, `docs/datenschutz-ki-nutzung.md`, `docs/bekannte-fehler.md`,
`AGENTS.md` Abschnitt 7 (neue Ordner `portal_auszug/`, `portal_queue/`, ggf. `ofc_portal/`), `OFC_ROADMAP.md` (Verweis).

## Definition of Done

MP6 bestanden, Texte freigegeben, Testmitglieder und CEO haben abgenommen; Status „abgeschlossen“ traegt Claude Code ein.
