# Recherche- & Entscheidungs-Register

> **Zweck:** Ein dauerhaftes Gedaechtnis fuer **gepruefte externe Ideen, Tools, Repos, Modelle und Ansaetze**
> **und fuer eigene Entscheidungen** (Architektur, Betrieb, Geraete, Zugaenge, Prozesse) -- jeweils mit
> **Datum, Entscheidung und Begruendung**, ausdruecklich auch fuer **abgelehnte** und **revidierte**
> Entscheidungen. Wenn der CEO spaeter erneut nach etwas fragt, wird hier zuerst geprueft: *Haben wir das
> schon bewertet? Was haben wir entschieden -- und warum?* (Pflicht laut `AGENTS.md` 6.)
>
> **So wird es gepflegt:**
> - Jede substanzielle Bewertung (uebernehmen / teilweise / verworfen / spaeter) kommt als Eintrag hierher.
> - Zuerst die **Index-Tabelle** aktualisieren, dann den **Detail-Eintrag** ergaenzen (neueste oben).
> - Entscheidungs-Werte: **UEBERNEHMEN** · **TEILWEISE** (nur Teile/Muster) · **VERWORFEN** · **VALIDIERT**
>   (bestaetigt unseren Ist-Stand) · **SPAETER/OPTIONAL** · **REFERENZ** (nur als Vorbild) ·
>   **ZURUECKGESTELLT** · fuer eigene Entscheidungen **BESCHLOSSEN** · **REVIDIERT** (alte Entscheidung
>   aufgehoben -- der alte Eintrag bleibt stehen und bekommt einen Verweis auf den neuen).
> - ASCII-Konvention wie im ganzen Repo (ae/oe/ue/ss). Keine Secrets, kein Chat-Mitschnitt -- nur Sachstand.
> - Umsetzung bleibt IMMER eigener GATE/CEO-Tor; dieses Register ist Entscheidungs-Doku, keine Freigabe.

---

## Index (schnelles Nachschlagen)

| Quelle / Idee | Geprueft | Entscheidung | Ergebnis / wohin |
|---|---|---|---|
| **Google-Formular „Mitgliedschaftsanfrage“ geschlossen, Freigabe der Tabelle fuer LUNA zurueckgenommen** (MV4): Mitglieder nur noch in LUNA-OS; Tabelle bleibt beim CEO als Archiv | 2026-11-26 | **ERLEDIGT** (CEO) | `OFC_MITGLIEDER_ROADMAP.md` |
| **App-Kennzahlen Live (AK5/AK6):** Live-Abruf `art=live` alle 15 Minuten (einstellbar 5-60 in LUNA-OS, nie parallel), eigene Ablage `live.json` getrennt von den Tageswerten, Tagesverlauf nach 7 Tagen geloescht (CEO L3), 401 haelt an bis „Live wieder starten“, ab 4 Fehlschlaegen eine Meldung (Telegram + Glocke), Meilensteine mit denselben Schluesseln (auch bei sinkendem `registrierte_stand` nur einmal), Live-Abgleich durch Einfuegen in LUNA-OS | 2026-11-26 | **BESCHLOSSEN** (CEO: „wie empfohlen, Go fuer AK5 und AK6“; App-Sitzung bestaetigt) | `core/app_kennzahlen.py` |
| **OFC-Mitglieder MV3 Umschalten:** LUNA-Verzeichnis ist Quelle aller OFC-Funktionen, sobald es existiert (ohne Parallelbetrieb, weil der CEO die Tabelle nicht mehr pflegt); Rueckweg per Schalter `OFC_MITGLIEDER_QUELLE=google`; Gekuendigte bleiben fuer Beitraege bis zum Kuendigungsjahr sichtbar, danach kein Soll | 2026-11-26 | **BESCHLOSSEN** (CEO: „Go fuer MV3“) | `core/ofc_verzeichnis.py`, `channels/web/app.py` |
| **OFC-Mitglieder MV2:** Google-Tabelle wird nicht mehr gepflegt (CEO: „auf Google passiert eh nix“); bis MV3 lesen Beitraege/Zahlungsbitten/Ticketversand zwar noch die Tabelle, aber die Nachrichtensperre fuer Gekuendigte wirkt sofort aus dem LUNA-Verzeichnis; Aenderungen speichern nur geaenderte Felder (Verlauf); neue Nummer = naechste freie | 2026-11-26 | **BESCHLOSSEN** (CEO: „Go fuer MV2“) | `core/ofc_verzeichnis.py`, `core/ofc_versand.py` |
| **OFC-Mitglieder nur noch in LUNA-OS (Variante a):** eigenes Verzeichnis in LUNA (einmaliger Import aus der Google-Tabelle, alle Felder, Gold einheitlich, Vorstand als Haken, doppelte Nummern loest der CEO, naechste freie Nummer vierstellig), Anfragen traegt der CEO selbst ein (keine oeffentliche Anmeldeseite), „Kündigen“ = Archiv ohne Nachrichten und ohne Loeschen, Umschalten erst nach Abgleich 0, danach Google-Formular schliessen | 2026-11-26 | **BESCHLOSSEN** (CEO: Roadmap „wie empfohlen“, Zusatz Kuendigen, Go MV0+MV1) | `OFC_MITGLIEDER_ROADMAP.md`, `core/ofc_verzeichnis.py` |
| **OFC E1/E2 Eigene Zahlung von Hand:** eigene Zahlung an Eventim/HSV im Spiel von Hand vermerken (Weg privat/bar ausgelegt oder vom Fanclub-Konto, Pflichttext; Aendern/Zuruecknehmen nur mit Grund, Verlauf bleibt); ausgelegt = kein Abgang in der Fanclub-Kasse, offene Auslage bis zur Zuordnung einer Kassenbuchung als Erstattung (je Buchung hoechstens eine Auslage, keine Eventim-Zahlung); vom Fanclub-Konto = Abgang wie PayPal; Kassenbuch zeigt offene Auslagen als Schuld des OFC und den Kassenstand nach Auslagen, Kassenstand bleibt = PayPal-Guthaben, Ausgabe zaehlt einmal mit der Erstattung (Kategorie Tickets) | 2026-11-30 | **BESCHLOSSEN** (CEO: „Go fuer E1 und E2“) | `core/ofc_zahlung.py`, `core/ofc_kasse.py`, `core/ofc_saison.py`, `OFC_ROADMAP.md` |
| **OFC Mitgliedsantrag (MP3), Architektur:** Formular in eigenem Container `ofc-portal` ohne Schluessel (nur Standardbibliothek, Auszug lesend, Auftraege per Warteschlange), LUNA-OS prueft verbindlich und sendet; Double-Opt-in mit gehashtem Token (24 h), Bestaetigung nur per Knopf (gegen Mail-Scanner); unbestaetigte Antraege nicht im Fanclub-Protokoll, sondern als Datei in `ofc_portal_daten/offen/`, **nach 30 Tagen geloescht** (CEO-Freigabe 2026-11-30, gilt auch fuer Transportkopien der Warteschlange; bestaetigte bleiben); M1/M2 automatisch mit Grenzen, M3/M4 nur per Klick; Ablehnung als Status `abgelehnt` (nichts geloescht); MP3 nur im Heimnetz, nach aussen erst MP6 | 2026-11-30 | **BESCHLOSSEN** (CEO: „Go fuer MP3“, Sicherheitskonzept bestaetigt) | `ofc_portal/`, `core/ofc_antrag.py` |
| **OFC Beitragszahlung und Kuendigung (E9e/E9f/E10a), MP0-Freigaben:** Verwendungszweck fuer Beitraege `Jahr-Mitgliedsnummer` (z. B. 2027-0001); Mitglieder nutzen immer genau den Zweck aus der Zahlungsaufforderung (kein Dauerauftrag, PayPal kann das nicht); ab 01.01. voller Beitrag auch bei Beitritt im Dezember; bei Kuendigung gehen bestellte, unbezahlte Karten an den Fanclub zurueck; Mailtexte M1-M9 freigegeben, Sicherheitskonzept Mitgliederbereich bestaetigt | 2026-11-30 | **BESCHLOSSEN** (CEO: „Mailtexte frei, Konzept bestätigt, 3 und 4 wie vorgeschlagen“) | `OFC_PORTAL_ROADMAP.md`, `strategie/ofc-portal/` |
| **OFC Mitgliedsanfrage und Satzung (E9-E11, E16):** oeffentliches Anfrageformular mit allen Feldern, die das Verzeichnis braucht (HSV-Mitglied als Ja/Nein, auch im System); Satzung im Formular lesbar, herunterladbar, Pflicht-Haken; Minderjaehrige mit Erziehungsberechtigtem; CEO-Bestaetigung reicht fuer die Aufnahme (Nummer, Liste, Bestaetigungsmail); erster Gold- und Foerder-Beitrag anteilig pro angefangenem Monat (Foerder mit Pflicht-Eurobetrag); Kuendigung ohne Frist nach § 6; Impressum/Datenschutz wie Satzung, Veroeffentlichung erst nach Fachpruefung; Satzung als Fassungen in LUNA mit PDF im HSVInside-Layout, Korrekturen Formular-Wortlaut und Ausgabestand | 2026-11-30 | **BESCHLOSSEN** (CEO), MP0a umgesetzt 2026-11-30 | `OFC_PORTAL_ROADMAP.md`, `core/ofc_satzung.py` |
| **OFC Ticket uebertragen (MP1, E6-E8):** nur der CEO in LUNA-OS, Pflicht-Grund, Vorschau, Verlauf je Ticket; bezahlt bleibt bezahlt (neue Person zahlt privat an die alte, Kasse/PayPal unveraendert); unbezahlt wird fuer die neue Person offen; Teilzahlung nur nach Rueckfrage (Rest zahlt die neue Person); umgeschrieben wird **nur in unserem System**, nicht bei Eventim/HSV (CEO-Korrektur zu E8, kein Pflicht-Haken); fruehere Ticketmails zaehlen fuer die neue Person nicht, Automatik sendet bezahlte Karten an sie; Zurueck = neue Uebertragung mit Grund | 2026-11-30 | **BESCHLOSSEN** (CEO: „E7 und E8 wie empfohlen … Go fuer MP1“) | `core/ofc_uebertragen.py`, `OFC_PORTAL_ROADMAP.md` |
| **OFC Begleitkarten (MP1a, E14):** Ticket hat Besteller (zahlt, bekommt Zahlungsbitte und Ticketmail, Verwendungszweck) und Inhaber (Name auf Ticket/Datei/Mail); mehrere Karten ueber eine Mail-Adresse = eine Zahlungsbitte, eine Ticketmail; ist die Begleitperson selbst Mitglied, wird sie als Inhaberin aus der Liste gewaehlt, LUNA schlaegt beim naechsten Mal „bestellt meist ueber Nr. …“ vor (aus den Begleitkarten abgeleitet, kein Eintrag im Verzeichnis) | 2026-11-30 | **BESCHLOSSEN** (CEO: „Go fuer MP1a wie empfohlen“) | `core/ofc_store.py`, `static/app-v2.js` |
| **OFC Mitgliederbereich (Plan, `OFC_PORTAL_ROADMAP.md`):** Adresse `mitglieder.hsvinside.de`; Spiele/Tickets sichtbar und herunterladbar erst nach Zahlung (Ticketmails bleiben); Anmeldung ohne Passwort per Link; eigene Daten direkt aendern mit Verlauf, Mail-Adresse nur nach Bestaetigungslink; Kuendigung als Anfrage, CEO bestaetigt; Ticket uebertragen durch den CEO (bezahlt bleibt bezahlt, neue Person zahlt privat an die alte, Ticket verschwindet bei der alten Person). Umsetzung erst nach Go je Etappe; revidiert spaeter „OFC nur fuer den CEO sichtbar“ fuer die eigenen Daten der Mitglieder | 2026-11-30 | **BESCHLOSSEN (Plan)** (CEO: „Deine Vorschlaege sind gut“, Roadmap erstellen) | `OFC_PORTAL_ROADMAP.md` |
| **OFC Mail-Ablage (revidiert E1 „Postfach moin@ nur lesend“ teilweise):** vollstaendig verarbeitete Mails im Posteingang werden als gelesen markiert und nach `LUNA/PayPal/<Jahr>` bzw. `LUNA/HSV-Tickets/<Jahr>` verschoben; erledigt = HSV: Rechnung/Ticket-PDFs/Wallet-Links gespeichert, PayPal: Eingang/Zahlung zugeordnet, ignoriert oder Info; offene und unbekannte bleiben ungelesen im Posteingang; nie loeschen; alte erledigte Mails (120 Tage) werden einmalig mit aufgeraeumt, vorher Zaehlung auf der NAS; Schalter `OFC_MAIL_ABLAGE` | 2026-11-30 | **BESCHLOSSEN** (CEO: „Go wie empfohlen“: Ordner je Art und Jahr, markieren + verschieben, alte mit aufraeumen) | `core/ofc_ablage.py`, `governance/allinkl_mail.py` |
| **OFC Spiel als Ganzseite am Rechner:** ab 1100 px Breite oeffnet das Spiel als ganze Seite (Kopf, vier Kennzahlen, Personen-Tabelle mit Zahlungsbitte + Ticketversand zusammen und Filter Alle/Offen/Bereit, Karten-Tabelle; rechts Rechnung, eigene Zahlung, Hand-Verlauf, Mail-Protokoll ohne Adressen); gleich hohe Zeilen, einzeilige Abzeichen, Knoepfe in festen Plaetzen; iPad/iPhone behalten das Seitenfenster; kein Sammel-Download aller PDFs | 2026-11-30 | **BESCHLOSSEN** (CEO: Entwurf 2 „sehr gut“, „Go fuer den Einbau“) | `static/app-v2.js`, `core/ofc_store.py` |
| **OFC TV8 Automatik erweitert (revidiert E5/TV4 teilweise):** Ticketversand automatisch auch nach einer Zuordnung von Hand und nach „bezahlt“ von Hand (Ausloeser = Zeitpunkt der Hand-Aktion, 14 Tage); alle uebrigen Bedingungen bleiben (alle Karten der Person bezahlt, Adresse, PDF + Wallet, nie doppelt, nie bei „nicht bezahlt“/vor Zahlung, 30/h); Automatik schon vor der TV5-Abnahme an | 2026-11-30 | **BESCHLOSSEN** (CEO: „schalte die Automatik schon mal an …“) | `core/ofc_versand.py`, `core/ofc_eingang.py` |
| **OFC TV6/TV7 Handsteuerung:** (E7) jede Hand-Aenderung am Bezahlt-Stand nur mit Grund (mind. 3 Zeichen, auch beim Anhaken „bezahlt“ und beim Zuruecknehmen); (E8) „nicht bezahlt“ ueberstimmt auch eine zugeordnete PayPal-Zahlung -- Zuordnung und Kasse bleiben, Karte wieder offen, Automatik sendet nie; (E9) Ticketmail vor Zahlung ohne Dank, mit offenem Betrag, Verwendungszweck und PayPal-Adresse; (E10) Zahlungsbitte und Ticketmail je Person im Spiel und in der Mitgliederansicht; Ticketversand vor Zahlung nur von Hand mit Pflicht-Kommentar (im Protokoll) | 2026-11-28 | **BESCHLOSSEN** (CEO: „wie empfohlen, Go fuer TV6 und TV7“) | `core/ofc_store.py`, `core/ofc_eingang.py`, `core/ofc_versand.py` |
| **OFC TV4 Zuordnung + Ticketversand:** Verwendungszweck schlaegt alle anderen Regeln, aber nur bei genau passendem Betrag (sonst bisherige Regeln); Ticketmail mit PDF-Anhang + Wallet-Links; **Automatik nur** fuer Zahlungen per Verwendungszweck der letzten 14 Tage, mit Adresse, PDF und Wallet fuer alle Karten, nie doppelt; von Hand bezahlte oder ueber den Namen zugeordnete Karten nur per Knopf; Schalter `OFC_AUTO_TICKETVERSAND` erst nach Abnahme an | 2026-11-26 | **BESCHLOSSEN** (CEO: E5, „Go fuer TV4“) | `core/ofc_eingang.py`, `core/ofc_versand.py` |
| **OFC TV3c Karten von Hand bezahlt:** Markierung je Karte oder je Person (Zahlart Bar/Ueberweisung/PayPal/Sonstiges, Datum, Notiz), zuruecknehmbar, Ereignis `ofc_bezahlt`; zaehlt ueberall als bezahlt, bucht aber **nichts in der Kasse** (Kasse = PayPal-Konto, sonst stimmt der Abgleich mit PayPal nicht) | 2026-11-26 | **BESCHLOSSEN** (CEO: „Go fuer TV3c“) | `core/ofc_store.py` `bezahlt_markieren`, `core/ofc_eingang.py` `bezahlt_stand` |
| **OFC TV3b Person am Ticket:** statt Mitglied auch externe Person (Vorname, Nachname, E-Mail) mit eigener Nummer `G<n>` (gleiche E-Mail = gleiche Person, gespeichert im Fanclub-Speicher auf der NAS); Suche fuellt die Felder aus Mitgliederliste oder bekannten Personen; Verwendungszweck `<Spieltag>-G<n>`; Mailtext „über deinen Fanclub HSVInside“ | 2026-11-26 | **BESCHLOSSEN** (CEO-Idee, Go TV3b) | `core/ofc_store.py` `person_speichern`, `core/ofc_versand.py` |
| **OFC TV3 Zahlungsbitte:** Senden aus moin@ nur aus der OFC-Ansicht (CISO-Auflagen: Bestaetigung, ein Empfaenger, nie doppelt ohne „erneut“, 30/Stunde, Testmail an moin@, Protokoll ohne Text); kein PayPal.me, Zahlweg PayPal an moin@hsvinside.de (CEO); „Mitglied am Ticket“ = wer zahlt (auch fuer Gaeste); Adresse aus der Mitgliederliste ueber die Nummer, damit entfaellt die eigene Adress-Bestaetigung (E4 vereinfacht) | 2026-11-26 | **BESCHLOSSEN** (CEO: „Go fuer TV3, keinen PayPal.me-Link“) | `core/ofc_versand.py`, `governance/allinkl_mail.py` |
| **Fanclub-Postfach: alle Ordner lesen** (CEO sortiert Ticket-Mails in eigene Ordner): IMAP LIST, ohne Papierkorb/Spam/Gesendet/Entwuerfe (Flags und Namen), Dubletten per Message-ID, ohne LIST nur INBOX; Schutzregeln unveraendert (nur lesend, nur PayPal/Eventim/HSV, Kopf vor Inhalt) | 2026-11-26 | **BESCHLOSSEN** (CEO: „Go, alle Ordner durchsuchen“) | `governance/allinkl_mail.py` `HsvInsideMail`, `governance/zugriffs-policy.md` |
| **OFC Ticketversand TV1/TV2:** Wallet-Link nur ueber die Ticketnummer im Link zuordnen (aus allen HSV-Mails, laengste Nummer gewinnt, nur https, Handeintrag hat Vorrang); Mitgliedsnummer am Ticket per Auswahl „Name (Nr. …)“ (keine automatische Zuordnung, Tickets tragen keinen Namen); **HSV-Spielplan 2026/27 einmalig als feste Datei** (OpenLigaDB, von Claude Code geholt, keine laufende Verbindung; die Ablehnung „Content-Plan C4 Spielplan“ vom 2026-10-05 betraf den Content-Plan und bleibt), Spieltag per Datum +-1 Tag, sonst von Hand | 2026-11-26 | **BESCHLOSSEN** (CEO: „Spielplan einmal ziehen“, Go TV1/TV2) | `core/ofc_wallet.py`, `core/ofc_spielplan.py` |
| **OFC Ticketversand (OFC_TICKETVERSAND):** LUNA darf Mitgliedern Mails senden -- **revidiert** „Keine Mails/Nachrichten an Mitglieder“ (`OFC_ROADMAP.md`, 2026-11-24); Absender moin@hsvinside.de (SMTP braucht CISO-Freigabe in TV3); Verwendungszweck **`<Spieltag>-<Mitgliedsnummer>`** (z. B. „12-1004“; Pokal `P<Runde>`, sonst `S<Nr>`, Gaeste unter der Nummer des Mitglieds oder `G<Nr>`); Adresse aus der Mitgliederliste nur nach Bestaetigung durch den CEO; Ticketversand nach Zahlung automatisch nur bei eindeutiger Zuordnung (Code + Betrag + bestaetigte Adresse + PDF + Wallet + noch nicht gesendet), sonst Knopf; je Person und Spiel eine Zahlungsbitte; Kopie in „Gesendet“ + Protokoll; weiter kein Telegram (E8), keine KI | 2026-11-26 | **BESCHLOSSEN** (CEO: Auftrag, „wie empfohlen“, E2 geaendert) | `OFC_TICKETVERSAND_ROADMAP.md` |
| **App-Kennzahlen (APP_KENNZAHLEN):** LUNA holt die Tagessummen der Hanserautisch-App nur ueber die Function `luna-kennzahlen` mit eigenem Lese-Token (kein Datenbank-Zugang; **ersetzt den `luna_reader`-Weg aus MONETARISIERUNG M5**); Token nur dort, wo der Abruf laeuft (NAS), MACO470-Kopie entfernt; E1 Bereich „📱 App“ **nur fuer den CEO**; E2 Saison = 01.07.-30.06.; E3 Archiv als **NAS-Datei** `app_kennzahlen/log.jsonl` (nicht Supabase); E4 Meilensteine nur Telegram, Stoerungen zusaetzlich in der Glocke; App-Meldungen nie in Chat-Verlauf/Chat-Werkzeuge (keine Zahlen an ein KI-Modell) | 2026-11-26 | **BESCHLOSSEN** (CEO: Auftrag + „wie empfohlen“, Go AK0-AK3) | `APP_KENNZAHLEN_ROADMAP.md`, `orchestrator/core/app_kennzahlen.py` |
| **OFC-Kasse KA4b (echter PayPal-Export):** ueber das PayPal-Konto laeuft **nur der Fanclub** (Abos, Zahlungen an Personen gehoeren in die Kasse); Abbuchungen aufs Bankkonto gehen aufs **Privatkonto des CEO** -> Auszahlung (Abgang). Import zaehlt, was das Guthaben bewegt (auch „Ausstehend“); PayPal-interne Verrechnungen und Kaeufe mit „Spaeter bezahlen“ werden nicht gebucht (Ausgabe zaehlt bei Abbuchung); Lastschriften vom Bankkonto = Einzahlung, zurueckgegebene = Einzahlung negativ. | 2026-11-26 | **BESCHLOSSEN** (CEO: Konto, Bankkonto; Rest Umsetzung) | `OFC_KASSE_ROADMAP.md` |
| **OFC-Kasse KA1-KA5 (Umsetzungsregeln, CEO-Go 2026-11-25 „moeglichst viel nacheinander“):** erstes erfasstes Beitragsjahr **2027** (aeltere liefen vor LUNA, per `OFC_BEITRAG_AB` aenderbar); Zahlungen ab November zaehlen fuers Folgejahr; eine Zahlung deckt zuerst das aelteste offene Jahr; Ticket geht vor Beitrag, ausser die Mitteilung nennt den Beitrag; doppelte Mitgliedsnamen nie automatisch; Familie ueber gelernten Alias (Zahler -> Mitgliedsnummern). Kasse: „Spaeter bezahlen“ zaehlt erst ab Faelligkeit und nur ohne fehlgeschlagene Abbuchung (sonst „vorgemerkt“); noch nicht zugeordnete Eingaenge zaehlen im Kassenstand mit; Anfangsbestand = Stand zu Beginn des Stichtags, Historie bleibt; liegt er mitten im Jahr, beginnt der Kassenbericht am Stichtag. Neue Kategorie **„Einzahlung (Bank)“** als Gegenstueck zur Auszahlung (PayPal-Aufladung vom Bankkonto). CSV-Abgleich ueber Transaktionscode, sonst gleicher Betrag +-3 Tage; Gebuehren als eigene Buchung; Import als Ganzes stornierbar. Erinnerungen an Mitglieder nur als Text zum Kopieren. | 2026-11-25 | **BESCHLOSSEN** (Umsetzung, Abnahme CEO am Ende) | `OFC_KASSE_ROADMAP.md` |
| **OFC-Kasse E-K3/E-K4/E-K6/E-K7/E-K9 + KA0:** neue Mitglieder zahlen anteilig ab dem Beitrittsmonat (zurzeit keine neuen Goldmitglieder); Beitrag automatisch, wenn Name + Betrag passen und kein Ticket bzw. die Mitteilung den Beitrag nennt (E-K4); Geschaeftsjahr = Kalenderjahr (E-K6); Abgleich ueber hochgeladenen PayPal-CSV-Export, kein API-Zugang (E-K7); Kategorien wie empfohlen (E-K9). KA0: Soll kommt aus der Tabelle, fehlt der Betrag bei Gold gelten 40 €, abweichender Betrag gilt mit Hinweis. Der gelieferte PayPal-„Balance Reconciliation Report“ ist ein Haendler-Abgleich ohne Eintraege -> fuer KA4 Aktivitaeten-Export noetig. | 2026-11-24 | **BESCHLOSSEN** (CEO) | `OFC_KASSE_ROADMAP.md` |
| **OFC-Kasse E-K1/E-K2/E-K5:** Beitragsjahr = Kalenderjahr, Beitrag faellig zum 01.01.; Goldmitgliedschaft kostet 40 € pro Jahr; der Fanclub nutzt **ausschliesslich PayPal** (kein Bargeld, kein Bankkonto -> Bank-Abgleich E-K8 entfaellt, Auszahlungen auf ein Bankkonto = Abgang). Offen: E-K3 (neue Mitglieder), E-K4/E-K6/E-K7/E-K9. | 2026-11-24 | **BESCHLOSSEN** (CEO) | `OFC_KASSE_ROADMAP.md` |
| **OFC O5 Zuordnung Fassung 3 (CEO 2026-11-24: Eingaenge muessen ohne Handabgleich zugeordnet werden):** Ticketnamen werden robust gelesen (zusammengeschrieben „TimSternemann“, Blockkuerzel „28B-“, Ziffern „Johannes1“, Akzente „René“); nennt die Mitteilung ein Spiel (Gegner, Kuerzel aus dem Ordner, Spitznamen wie Gladbach/Stuttgart/Bayern/Bremen, „Nord-Sued-Derby“, Pokal, Heim/Auswaerts ueber „in“/„HSV - X“/„X vs HSV“), zaehlen nur dessen Tickets; dort automatisch auch auf freie Karten (ohne Namen/„Frei“) und bei **aufgerundeten Betraegen bis 5 €** (Rest = Guthaben); passt der Betrag nur mit Karten anderer Namen -> „Tickets waehlen“ mit vorgewaehltem Spiel; Teilzahlungen desselben Zahlers binnen 3 Tagen werden zusammengezaehlt; Preis unbekannt (keine Rechnung) -> automatisch nur, wenn die Mitteilung das Spiel nennt; Ueberweisung aufs Bankkonto und Mitteilung „Trikot/Beitrag …“ ohne Ticket -> „kein Ticket“ (info, wieder aufnehmbar); offene Eingaenge werden bei jedem Lauf neu bewertet (gelernte Aliase wirken nachtraeglich), Klicks des CEO nie. Probe auf den echten Daten: 24 statt 10 automatisch, 2 kein Ticket, 16 offen (8 mit vorgewaehltem Spiel). | 2026-11-24 | **BESCHLOSSEN** (Nachbesserung O5, Abnahme CEO am Ende) | `OFC_ROADMAP.md` O5, `core/ofc_eingang.py` |
| **OFC O6 + Nachbesserung O4/O5 (Probelauf mit echten Mails):** Abschliessen nur wenn „abschliessbar“ (Spieltag vorbei + alle Karten bezahlt); per zweiter Rueckfrage „trotzdem“ moeglich, weil alte Spiele ohne erfasste Mitgliederzahlungen sonst nie abschliessbar waeren. Offene Posten mit Text nur zum Kopieren (kein Versand). Statistik zaehlt Kartennamen (meist Vornamen). „Spaeter bezahlen“: Erinnerung = Betreff „Sie bezahlen in N Tagen“ (Datum = Einzug), Kaufmail = „... nach 30 Tagen“ (vorher verkehrt herum angenommen). Eingaenge: abgeschlossene Spiele zaehlen mit; nennt die Mitteilung ein anderes Spiel als der Namens-/Betragstreffer, keine Automatik (Probelauf: 10 statt 0 automatisch, 2 Fehlzuordnungen verhindert). | 2026-11-24 | **BESCHLOSSEN** (Umsetzung O6, Abnahme CEO am Ende) | `OFC_ROADMAP.md` O4-O6 |
| **OFC O5 Zahlungseingaenge:** Saldo je Zahler zaehlt nur zugeordnete Eingaenge; per Klick zugeordnete fremde Ticketnamen werden als Alias des Zahlers gelernt (naechste Zahlung automatisch); Rueckzahlung an ein Mitglied mindert das Bezahlte. **Zurueckgestellt:** Import alter Zahlungen per PayPal-CSV (optional laut Roadmap) -- erst bei Bedarf. **O4-Nachbesserung:** nur Haendler Eventim/HSV (Dropbox mit Bestellnummer rutschte durch); „Spaeter bezahlen“ Kauf- und Erinnerungsmail = ein Kauf (Einzugsdatum -> Kaufdatum -30 Tage); eine bereits bezahlte Rechnung zaehlt nicht erneut ueber den Betrag; automatisch erzeugte Eintraege alter Erkennung werden neu bewertet, Klick-Zuordnungen bleiben. | 2026-11-24 | **BESCHLOSSEN** (Umsetzung O5, Abnahme CEO am Ende) | `OFC_ROADMAP.md` O4/O5 |
| **OFC OM Mitgliederliste (E5b):** Quelle = Tabelle „Mitgliedschaftsanfrage“, **nur Blatt „Formularantworten 1“** (Mitglied = HSVInside-Nummer gefuellt, sonst Anfrage); Blatt „Mitglieder“ (62 Zeilen mit Beitrag/Gezahlt/Offen, nur 47 Personen in beiden Blaettern) wird **nicht** gelesen. **Alle Spalten** anzeigen (statt nur noetiger Felder). Nur lesend, nichts gespeichert, keine KI. | 2026-11-24 | **BESCHLOSSEN** (CEO) | `OFC_ROADMAP.md` OM |
| **OFC (Fanclub HSVInside) E1-E8:** E1 Postfach moin@ nur lesend, nur PayPal/Eventim/HSV (CISO); E2 Fanclub-Ordner in `luna-os` einhaengen (O0 lesend, ab O2 schreibend); E3 neue Spielordner `HSV vs <Gegner>` (Heim) / `<Gegner> vs HSV` (Auswaerts), Saison einstellbar; E4 Bestand 26-27 uebernehmen; E5 Mitgliederliste direkt aus Google Forms (Anbindung E5b offen); E6 eindeutige Zahlungen automatisch, sonst Klick; E7 Abschliessen per Klick; **E8 keine Telegram-Nachrichten** (nur Hinweise im Reiter) | 2026-11-24 | **BESCHLOSSEN** (CEO) | `OFC_ROADMAP.md` |
| **Absender nils@ (KONTAKTE K5):** eigener Zugang zum Postfach nils@; LUNA liest dort nur Antworten auf von LUNA gesendete Mails (Server-Suche nach Kennung + Kopf-Pruefung, readonly), sonst nichts; Senden nur per Klick; nils@ im Dialog nur waehlbar, wenn die Zugangsdaten eingetragen sind | 2026-11-19 | **BESCHLOSSEN** (CEO Go K5, CISO-Pruefung mit Auflagen) | `governance/zugriffs-policy.md` `nils_mail`, `KONTAKTE_ROADMAP.md` K5 |
| **Antwort-Pruefung luna@ alle 5 statt 15 Minuten** (nur IMAP, keine Tokens; Schalter `ANTWORTEN_MINUTEN` vorgeschlagen) | 2026-11-19 | **VERWORFEN** (CEO: alles bleibt bei 15 Minuten) | Bot-Poll `channels/telegram/bot.py` unveraendert |
| **Antworten von eigenen Adressen des CEO werden nie als Kundenantwort zugeordnet** (auch nicht ueber die Mail-Kennung) -- Probe der Antwort-Erkennung K3/K4 mit einer fremden Adresse | 2026-11-19 | **BESTAND** (CEO waehlt Variante a; Variante b „eigene Adresse mit Kennungs-Treffer zuordnen“ verworfen) | `core/mail_antworten.py` (`eigene`), Eintrag unten |
| **Kontakte K1-K5 (Visitenkarte, Mail aus LUNA-OS), E1-E4 „wie empfohlen“:** E1 Visitenkarte liest Claude Haiku (Bild an Anthropic wie die Kennzahlen-Screenshots), Rueckfall lokal `tesseract` + Regeln; E2 wartet ein Posting auf einen Screenshot, bleibt alles wie bisher, sonst erkennt das Modell Visitenkarte/anderes; E3 Foto in die Firmenakte; E4 Absender nils@ in eigener Etappe K5 mit CISO-Freigabe, Lesezugang nur fuer Antworten auf LUNA-Mails | 2026-11-19 | **BESCHLOSSEN** (CEO) | `KONTAKTE_ROADMAP.md` |
| **Weitergeleitete Mails an LUNAs Gmail statt luna@hanserautisch.de** -- Auftraege/Ablage lesen nur das Gmail-Konto von LUNA; luna@ (All-Inkl) dient dem Kundenversand und Kundenantworten | 2026-11-19 | **BESTAND** (bestaetigt auf CEO-Frage); Umleitung luna@ -> Gmail moeglich, braucht Test der Echtheitspruefung | Antwort an CEO 2026-11-19 |
| **CEO-Entscheidungen 2026-11-15 (Liste 1-25, „wie empfohlen“):** Saeulen Hands of God = S4 Affiliate, CR Container = S1 Kooperation; Gate G4 „groesste Saeule hoechstens 60 %“ und Abo-Basis 250 EUR (G3) stehen schon so im Plan; Fixkosten 400 EUR fuer alle Gates (Quartals-Check passt an); alle vier Daten-Vorlagen aktiv; Posting-Startwerte bleiben (nach 4 Wochen anpassen); Kneipen Monat 10 EUR, **Saisonpaket 99 EUR** bis 30.06. (CEO statt vorgeschlagener 69 EUR); App-Spieltags-/Tippspiel-Sponsor und Saison-Paket „ab Saison 2027/28 buchbar“; offene Abnahmen als datierte To-dos (F4 jetzt Standard) | 2026-11-15 | **BESCHLOSSEN** (CEO) | Live in LUNA-OS (Saeulen, Vorlagen, Katalog, 20 To-dos); `MONETARISIERUNG_ROADMAP.md`, `governance/roadmap-workflow.md` F4 |
| **Cutter: Lautheit reiner B-Roll-Reels bleibt -24 LUFS** (Sprache/normaler Ton -14 LUFS), damit die in der App gewaehlte Musik Platz hat; Gegenvorschlag -14 LUFS fuer alles verworfen | 2026-11-15 | **BESCHLOSSEN** (CEO) | `CUTTER_AUSBAU_ROADMAP.md` C2, `cutter/ffmpeg_ops.py` |
| **Offene Antraege 2026-11-15:** 10 abgelehnt (Sonnet-5-Wechsel ueberholt, Gemini-Rueckfall entfaellt mit C4, lokale 27B-Modelle zu gross fuer den MACO470, keine neuen Anbieter fuer die Instagram-Analyse, zwei vage Ideen); Annahmen-Register + Empfehlungs-Tracker gebuendelt zurueckgestellt bis nach M5 (Wiedervorlage-To-do 01.02.2027) | 2026-11-15 | **VERWORFEN** / **ZURUECKGESTELLT** (CEO) | LUNA-OS Freigaben, `MODELL_RADAR_ROADMAP.md` |
| **Plan-Werte Celine:** 2.500 EUR netto (CEO); daraus L = 800 EUR (ca. 32 % wie bei Nils, Brueckenjob 40 -> 25 Std.) und E = 4.600 EUR (anteilig zu 5.500 EUR bei 3.000 EUR netto) -- abgeleitet von Claude, im Plan aenderbar | 2026-11-15 | **BESCHLOSSEN** (CEO-Wert, Ableitung Claude) | LUNA-OS Finanzen -> Plan (G5 7.100 EUR, G6 10.100 EUR) |
| **Facebook-Seite automatisch abrufen** (`read_insights`, `pages_read_engagement`, neue feste Schnittstelle) | 2026-11-15 | **ZURUECKGESTELLT** (CEO) -- erst den woechentlichen CSV-Export probieren (Vorlage „Reichweiten der Woche“ aktiv); neu entscheiden, wenn der Export laestig wird (dann CISO-Freigabe) | `MONETARISIERUNG_ROADMAP.md` M3 |
| **Naechtlichen Reel-Lauf auf den MACO470 umziehen** | 2026-11-15 | **ZURUECKGESTELLT** (CEO) -- erst BF-98 (Backoffice wartet nachts auf Speicher) klaeren | `CUTTER_AUSBAU_ROADMAP.md` |
| **Rechner-Steuerung (Jarvis Paket D)** Live-Test L2 | 2026-11-15 | **ZURUECKGESTELLT** (CEO) -- seit 30.10. ungenutzt, Monetarisierung hat Vorrang | `RECHNER_STEUERUNG_ROADMAP.md` |
| **Anwaltspruefung Vertragsvorlagen** | 2026-11-15 | **BESCHLOSSEN** (CEO): vor dem ersten Kooperationsvertrag, gebuendelt mit den TKP-Klauseln (E9) in einem Auftrag; Kosten = eigene CEO-Freigabe | `VERTRAGSWERK_ROADMAP.md`, To-do ohne Datum |
| **Serien im Content-Plan** | 2026-11-15 | **SPAETER/OPTIONAL** -- einmal mit einer Spieltags-Serie probieren (To-do 28.11.); hilft es nicht, wird die Funktion verworfen | `SERIEN_UND_VORSTELLUNG_ROADMAP.md` |
| **Gemini abschalten (CLAUDE_AKTIV C4)** | 2026-11-15 | **BESCHLOSSEN** (CEO-Go) -- vorher geprueft: seit 26.10. nur 2 Notfall-Aufrufe; umgesetzt mit Schalter `GEMINI_AUS=1` (2026-11-15); Ausweich danach OpenAI gpt-4o-mini (Schluessel gesetzt), lokal nur mit `LOCAL_LLM_CHAT`; Schluessel entfernt der CEO nach 3 Tagen (To-do 19.11.) | `CLAUDE_AKTIV_ROADMAP.md` C4 |
| **Reichweiten (M3):** eigener Speicher `reichweite/log.jsonl` statt Social-Store; Wochenwerte, Follower als Stand; Tagesreichweiten werden nicht zu Wochen addiert; CSV erst Vorschau, dann speichern; Facebook-Seite per Schnittstelle zurueckgestellt bis CISO-Freigabe (neuer Zugang), bis dahin CSV | 2026-11-14 | BESCHLOSSEN | `orchestrator/core/reichweite.py`, `MONETARISIERUNG_ROADMAP.md` M3 |
| **Wiederkehrende To-dos (M6):** Nachfolger erst beim Erledigen (genau einer je Serie), nicht im Voraus; Vorlagen fuer Datenlieferungen nur auf CEO-Auswahl; Teilzeit-Antrag automatisch einmal je Brueckenjob-Gate ab halber Kontinuitaet. Hebt den Nicht-Scope „Wiederholung“ aus `TODOS_ROADMAP.md` auf (CEO-Go M6) | 2026-11-14 | BESCHLOSSEN | `orchestrator/core/aufgaben.py`, `orchestrator/core/daten_rhythmus.py` |
| **Teilrechnung statt Rechnung splitten:** Position mit „spaeter abrechnen am“, Teilrechnung jetzt, Folgerechnung genau einmal zur Teilrechnung; verworfen: Position loeschen + neuer Auftrag (Bezug geht verloren), Vorkasse-Modell (rechnet Abschlaege, nicht Positionen) | 2026-11-14 | BESCHLOSSEN (CEO) | `TEILRECHNUNG_ROADMAP.md`, `orchestrator/core/rechnungen.py` |
| **Plan und Gates in LUNA-OS (M2):** Plan als Ereignis in der Kette mit Verlauf; Zahlen nur in LUNA-OS (nicht im oeffentlichen Code); Kontinuitaetsregeln in_folge/schnitt/x_von_y nur ueber abgeschlossene Monate; Schwellen als Formel aus E/L/N je Person; Anteils-Kriterien vorerst zum Abhaken | 2026-11-14 | BESCHLOSSEN | `orchestrator/core/plan.py`, `MONETARISIERUNG_ROADMAP.md` M2 |
| **Erloes-Saeulen in LUNA-OS (M1):** Saeule je Beleg als eigenes Ereignis in der Hash-Kette (additiv, EUeR unveraendert), Regel-Vorschlag nur mit Bestaetigung durch Menschen, mehrdeutig = kein Vorschlag, Supabase-Kosten ohne Vorschlag (App oder LUNA), Stunden ohne Auftrag als Monats-Schaetzung je Person | 2026-11-14 | BESCHLOSSEN | `orchestrator/core/saeulen.py`, `MONETARISIERUNG_ROADMAP.md` M1 |
| **Marketing Manager (CMO) als Agent 18:** eigener Agent statt Aufteilung auf CRO/CBO/CCO; CMO liefert Zielgruppe, Kanaele, Partner-Zielprofil, Media-Kit, Launches, CRO bleibt fuer Preise und Angebote | 2026-11-14 | BESCHLOSSEN (CEO) | `agents/18_cmo.md`, `skills/cmo/` |
| **Partner-Regel:** keine Sportwetten-Partner; Alkohol nur nach Markenpruefung im Einzelfall | 2026-11-14 | BESCHLOSSEN (CEO) | `skills/cmo/partner-zielprofil`, Monetarisierungsplan |
| **Monetarisierungsplan vertraulich:** Plaene mit echten Zahlen liegen in `strategie/` (nicht im oeffentlichen Git), Organigramm als XMind wird per `scripts/xmind_bauen.py` aus Charten und Skills erzeugt | 2026-11-14 | BESCHLOSSEN | `.gitignore`, `governance/organigramm.xmind` |
| **Cutter-Ausbau ohne Resolve-Automatik:** MACO470 hat Resolve Free (CEO 2026-11-09), Skriptsteuerung und MCP sind Studio-only; Techniken daher in ffmpeg umsetzen, zum Nacharbeiten FCPXML-Probe; keine In-App-Bruecken gegen die Skript-Sperre; Studio-Kauf erst, wenn die FCPXML-Probe scheitert | 2026-11-09 | **VORSCHLAG**, wartet auf CEO-Go | `CUTTER_AUSBAU_ROADMAP.md` |
| **Cutter-Stil v2 hinter Schalter:** v1 bleibt Standard, Ueberblenden bleibt Standard (CEO 2026-06-27), bis der CEO die drei Varianten am iPhone verglichen hat. B-Roll-Ziel -24 LUFS ist ein Startwert | 2026-11-09 | **UMGESETZT, Abnahme offen** | `CUTTER_AUSBAU_ROADMAP.md` C2 |
| **GitHub-Sichtung Cutting-Skills und Resolve-Anbindungen** (Suche 2026-11-09, nur READMEs und Dateilisten gelesen, nichts ausgefuehrt): Ideen aus `appariciojunior/video-editor-skills` (Resolve-API-Fallen, Lizenz unklar), `vidmoat/skills` (Gotchas, Evals), `kajisho5/ffmpeg-skill` und `mrpaidsocial/mrpaidsocial-video-editor-agent` (Pruefung am gerenderten File), `UditAkhourii/cdaf` (Text-Beschreibung neben dem Clip); Anbindung `wassermanproductions/unofficial-davinci-mcp` (FCPXML-Weg fuer Free), `samuelgursky/davinci-resolve-mcp`, `legionsound/open-fusion-mcp` (Fusion-Keyframes). Remotion-/Generativ-Pakete, `OpenMontage` (AGPL) und Skills mit Cloud-Vision passen nicht | 2026-11-09 | **NUR IDEEN, KEIN IMPORT** (CEO-Regel 2026-10-16); Anbindungen zurueckgestellt bis Lizenz-Antwort, dann CISO und CEO-Tor | offen: CEO-Entscheidung |
| **Skill `davinci-resolve-schnitt` (CCO)**: Entscheidungswissen zu Keyframes, Uebergaengen, Effekten, Ton und Export aus dem lokalen Resolve-21.1.2-Handbuch (4351 Seiten) und Webrecherche; kompakte `SKILL.md` im Git, ausfuehrliches Nachschlagewerk `referenz/` (532 KB) bewusst NICHT im oeffentlichen Repo, sondern per Sync auf der NAS; Zahlen im Skill sind Startwerte aus der Praxis | 2026-11-09 | **UMGESETZT** auf `ai/davinci-skill` (CEO-Auftrag), Merge offen | `skills/cco/davinci-resolve-schnitt/` |
| **Resolve per Skript oder MCP-Server steuern** (Cutter heute nur ffmpeg): Skript-API und MCP sind nur in Studio; Keyframes auf Edit-Clips per API nicht setzbar, nur Umwege (Fusion-Comp, Template, FCPXML), ungetestet; MCP-Zugriff ist Sache des CISO (AGENTS.md 5.7); Studio-Lizenz auf dem MACO470 unklar | 2026-11-09 | **ZURUECKGESTELLT** bis CEO-Antwort zur Lizenz; dann Roadmap-Vorschlag | `skills/cco/davinci-resolve-schnitt/referenz/06_scripting_automatisierung.md` (nur NAS/Werkbank) |
| **LUNA bucht Lastschrift-Belege am Abbuchungstag selbst** (Beleg + Zahlung), wenn auf dem Beleg eine Lastschrift mit Datum angekuendigt ist, der Euro-Betrag erkannt ist und die Kategorie sicher ist (lokale KI/E-Rechnung oder eindeutige Stichworte); sonst Meldung, CEO bucht. Hat der CEO vorher gebucht, erfasst LUNA nur die Zahlung. Meldung im Briefing („gebucht von LUNA“), Korrektur jederzeit in LUNA-OS | 2026-11-06 | **BESCHLOSSEN** (CEO: „muss luna sich auf den Tag legen und dann selbst buchen“) | `core/eingangsbelege.py` `lastschriften_buchen`, taeglich 05:00 mit dem Abo-Lauf; `KUNDEN_FINANZEN_ROADMAP.md` Etappe 32 |
| **Soofi S** (https://www.soofi.info/): deutsches Open-Source-Grundmodell, Konsortium unter KI Bundesverband, gefoerdert vom BMWE, seit 09/2025; Stand 2026-10-31 nur geschlossene Beta, keine Bewerbung moeglich, Groesse/Lizenz/Gewichte/GGUF/Ollama nicht angegeben, oeffentliche Freigabe "dieses Jahr" angekuendigt | 2026-10-31 | **SPAETER/OPTIONAL** (beobachten) | Erst bei oeffentlicher Freigabe pruefen wie Kolibri: gibt es GGUF/Ollama und passt es in den MACO470 (Massstab: qwen3:30b-a3b, Werkzeug-Faehigkeit); dann Kandidat fuer den Modell-Radar-Probelauf (R4) |
| **LM Studio Bionic** (ifun.de 17.07.2026): Desktop-Agent (Mac/Windows) mit lokalen Modellen fuer Recherche, Code, Dokumente; Dateizugriff je Projektordner, Checkpoints, optionale Websuche, LM Link (Modell auf anderem Rechner), optionale Cloud-Modelle gegen Nutzung, lokales Diktat (Mac) | 2026-10-31 | **VERWORFEN** (fuer uns) / **REFERENZ** | Eigenstaendige App ohne Anbindung an LUNA: kennt weder LUNA-Werkzeuge noch NAS/CRM/Buchhaltung, keine Freigabe-Tore. Doppelt zu Vorhandenem: Entwicklung = Claude Code, Rechner-Assistent = LUNA-Desktop (Paket D, Ollama auf MACO470, eigene Sicherungen), Diktat = whisper. Cloud-Modelle und Websuche wuerden AGENTS.md 5.7 (Netz-Agent) und CEO-Tor (Kosten) umgehen. Muster "Checkpoints je Aenderung" und "Zugriff nur auf freigegebene Ordner" als Vorbild fuer L4 (Programme bedienen) merken |
| **LUNA-Desktop L2: Gespraech mit dem lokalen Modell am MACO470, Werkzeuge ueber `/api/desktop/*` auf der NAS** (statt LUNAs Cloud-Chat): Daten bleiben im Haus; feste Werkzeugliste ohne Senden/Loeschen/Kosten; eigenes Maschinenkonto nur fuer diese Endpunkte; Sicherungen gegen erfundene Antworten im Code statt Vertrauen ins Modell (BF-86) | 2026-10-30 | **BESCHLOSSEN** (CEO-Go L2, CEO-Vorgaben „lokal, Cloud nur auf Nachfrage“) | `RECHNER_STEUERUNG_ROADMAP.md` L2, `core/desktop_werkzeuge.py` |
| **LUNA-Live-Stimme: Pocket TTS (Kyutai, MIT), eingebaute Stimme `german/anna`** (junge Frauenstimme, lokal auf dem MACO470, erster Ton ca. 0,12 s, 4-fach Echtzeit). Verworfen nach Hoerprobe: Piper (alle), MLS-Frauen, uebrige Pocket-Stimmen; Entwuerfe 12_A/B/C nicht gewaehlt, Klonen per Hugging Face damit nicht noetig | 2026-10-29 | **ANGENOMMEN** (CEO) -- Standard der Probe L1 (`--stimme pocket:german/anna`); die Briefing-Stimme (Qwen3-TTS Variante C) bleibt unberuehrt | `RECHNER_STEUERUNG_ROADMAP.md` L1, `desktop/probe_l1.py` |
| **Firma anlegen aus dem Chat** (`firma_anlegen`, auch Ansprechpartner + Akte per `mail_id`): erst Vorschau mit Dubletten-Pruefung, angelegt nur mit `bestaetigt=true` nach CEO-Ja; Werkzeug nur in der Gruppe „stammdaten“ und nach Fremdtext-Verdacht gesperrt | 2026-10-29 | **ANGENOMMEN** (CEO-Go) | `core/hoa_tools.py` |
| **Auftrag per weitergeleiteter Mail:** nur der eigene Text des CEO ueber der Weiterleitung zaehlt als Auftrag (DKIM/DMARC + Weiterleitungsmarke), die Mail selbst nur als Fremdtext ueber `mail_lesen`; Erkennung Auftrag vs. Notiz regelbasiert; Bestand beim ersten Lauf nur gemerkt; direkte Mails an LUNA (ohne Weiterleitung) bewusst noch nicht | 2026-10-29 | **ANGENOMMEN** (CEO-Go) | `core/mail_auftraege.py` |
| **OpenJarvis fuer Paket D** (`open-jarvis/openjarvis`, Apache 2.0): lokal-zuerst Agenten-Rahmen ohne Echtzeit-Gespraech, Unterbrechen, Bildschirm- oder Rechnersteuerung (README 2026-10-29) | 2026-10-29 | **NICHT GEEIGNET** fuer Paket D -- bleibt Ideenquelle | `RECHNER_STEUERUNG_ROADMAP.md` |
| **Live-Modell fuer Paket D:** Gemini Live API / OpenAI Realtime (Bild + Ton dauerhaft an den Anbieter, laufende Kosten) | 2026-10-29 | **VERWORFEN** (CEO: lokale, kostenlose Loesung) -- stattdessen **Mischform**: Ohr, Mund, Augen, Haende lokal auf dem MACO470, Cloud (Claude) nur auf ausdrueckliche Ansage fuer einzelne schwere Schritte; Text der Auftraege an LUNA wie Telegram (offen) | `RECHNER_STEUERUNG_ROADMAP.md` |
| **Microsoft UFO²** (`microsoft/UFO`, MIT): Windows-Agent mit Bedienschnittstelle (UIA) + Bilderkennung | 2026-10-29 | **ZU PRUEFEN** in L3/L4 als Vorlage/Baustein fuer praezise Handgriffe | `RECHNER_STEUERUNG_ROADMAP.md` |
| **Wochenplanung (J9)** regelbasiert statt per Modell: 1-Stunden-Bloecke fuer To-dos ohne Uhrzeit in freie Luecken Mo-Fr 9-18 (Mittag frei, 15 min Puffer, ganztaegige Termine sperren den Tag), hoechstens 6; Eintrag nur nach CEO-Knopf mit frischer Kollisionspruefung; Freitag 16 Uhr Rueckblick. Feste Dauer/Zeiten zunaechst ohne Einstellung (spaeter bei Bedarf) | 2026-10-29 | **ANGENOMMEN** (CEO-Go) | `core/wochenplan.py`, `JARVIS_ALLTAG_ROADMAP.md` J9 |
| **Bedeutungssuche im Gedaechtnis (J8)** mit lokalem Suchmodell `qwen3-embedding:0.6b` (Apache 2.0, ca. 640 MB, Ollama auf dem MACO470) zusaetzlich zur Wortsuche (BM25), gemischt per Reciprocal Rank Fusion; Alternative `bge-m3` (MIT, 1,2 GB) ohne erkennbaren Vorteil. **Revidiert** die Phase-26-Entscheidung „bewusst keine Embeddings“ (2026-07): der Bedarf ist jetzt da, und das Modell laeuft lokal ohne Kosten und ohne Ausleitung. Gate 9/10 (vorher 0/10) | 2026-10-29 | **ANGENOMMEN** (CEO-Go) | `core/gedaechtnis.py`, `JARVIS_ALLTAG_ROADMAP.md` J8 |
| **LUNA lernt aus Korrekturen (J7)** als Liste fester Regeln im System-Prompt, jede erst nach CEO-Knopf gueltig, in LUNA-OS loeschbar; kein Modell-Training, keine automatische Uebernahme; Werkzeug nur in der Gruppe „lernen“ (Kern-Set haette das Token-Gate der Werkzeugauswahl gerissen) | 2026-10-29 | **ANGENOMMEN** (CEO-Go) | `core/regeln.py`, `JARVIS_ALLTAG_ROADMAP.md` J7 |
| **Jarvis-Reihenfolge:** Paket B (J5 Post abfotografieren, J6 Gespraechsnotizen) hinter Paket C und D | 2026-10-29 | **ZURUECKGESTELLT** (CEO) -- neue Reihenfolge A -> C -> D -> B | `JARVIS_ALLTAG_ROADMAP.md` |
| **Briefing als Sprachnachricht = kurze Sprach-Ergaenzung (J2c)** statt das ganze Briefing vorzulesen: vier Bloecke (Begruessung, der Tag, wichtig heute hoechstens 3, nur Zahlen), regelbasiert; freie Formulierung durch das lokale Modell zurueckgestellt (langsamer, kann sich vertun) | 2026-10-29 | **ANGENOMMEN** (CEO-Go) | `core/alltag.py` `sprach_ergaenzung`, `JARVIS_ALLTAG_ROADMAP.md` J2c |
| **LUNA-Stimme: Qwen3-TTS 1.7B Stimmdesign, Variante C** („souveraen“: tiefe, samtige Frauenstimme Mitte 30, sachlich-freundlich; per Beschreibung erzeugt, keine echte Person, Apache 2.0). Verworfen nach Hoerprobe: Kokoro-Victoria, Piper Ramona/Kerstin, Qwen3-Serena (nur „okay“), Stimmdesign 2b/A/B/D (2b zu quietschig/euphorisch) | 2026-10-28 | **ANGENOMMEN** (CEO) -- Stimme fuer vorbereitete Sprache (Briefing); nicht live tauglich (CPU zu langsam), Live-Stimme offen bis Paket D. Festgehalten per Klon mit dem **Basismodell 0.6B** (CEO: „klingt gut“); **1.7B vorgemerkt** (CEO: „merke dir 1,7B auch mal“, ca. 40 % langsamer, umschaltbar ueber `SPRACHE_MODELL`). Umstellung CEO-Go 2026-10-28 | `JARVIS_ALLTAG_ROADMAP.md` J2b |
| **Lokale Sprachausgabe -- deutsch, natuerlich, weiblich (CEO-Kriterien 2026-10-28)**, Hardware MACO470 (Ryzen AI 9 HX 470, nur AMD-iGPU, kein CUDA): (1) **Kokoro-82M deutsch** (Community kikiri-tts, Stimme „Victoria“ weiblich, Apache 2.0, Basis CC0; laeuft auf CPU) -- **Favorit**; (2) **Qwen3-TTS 0.6B/1.7B** (Alibaba, Jan. 2026, Apache 2.0, Deutsch, Stimmenklonen ab 3 s, fuer GPU gebaut -- CPU-Tempo offen) -- Plan B fuer hoehere Natuerlichkeit (nicht live); (3) **Chatterbox Multilingual** (Resemble, MIT, Deutsch, Klonen, braucht praktisch GPU); (4) Piper (Kerstin/Ramona, klein, robotisch) nur Vergleich. **Ausgeschlossen:** KugelAudio/Kartoffel/Voxtral (NVIDIA-GPU noetig), KaniTTS-de (nur maennliche Stimmen), XTTS-v2, Fish/OpenAudio, F5-TTS (nur nicht-kommerziell). Stimmenklonen nur mit schriftlicher Einwilligung der Sprecherin (CEO-Tor Recht) | 2026-10-28 | **VORSCHLAG** -- Hoerprobe J2b mit Kokoro-Victoria, Qwen3-TTS, Piper und ElevenLabs als Referenz; Entscheidung CEO nach dem Hoeren | `JARVIS_ALLTAG_ROADMAP.md` J2b |
| **Lokale deutsche Sprachausgabe statt ElevenLabs** (CEO-Hinweis 2026-10-28, gemeint vermutlich **KugelAudio**: deutsches Start-up, `github.com/Kugelaudio/kugelaudio-open`, MIT, 7 Mrd. Parameter, 24-26 europaeische Sprachen, eigene Tests: 78 % Siege gegen ElevenLabs -- **nicht unabhaengig geprueft**; braucht ca. 19 GB Grafikspeicher bzw. 8 GB mit 4-Bit, **nur CUDA/NVIDIA**). Alternativen: Thorsten-Voice/Piper (deutsch, sehr klein, laeuft auf CPU, hoerbar schlechter), KaniTTS-400M-de, Kartoffel-Orpheus-3B (deutsch, braucht Grafikkarte), Mistral Voxtral TTS (Frankreich, 4 Mrd., Apache 2.0) | 2026-10-28 | **ZURUECKGESTELLT** bis CEO-Entscheidung -- MACO470 hat nur die AMD-iGPU Radeon 890M (kein CUDA, Speicher geteilt): KugelAudio dort nicht lauffaehig; realistisch lokal nur Thorsten-Voice/Piper; Vorschlag: Hoerprobe mehrerer Stimmen als Etappe J2b | `JARVIS_ALLTAG_ROADMAP.md` (J2) |
| **Aleph Alpha Kolibri** (https://aleph-alpha.com/kolibri/, Hugging Face `Aleph-Alpha/Kolibri-1`): deutsches Sprachmodell, Apache 2.0, offene Gewichte, 78 Mrd. Parameter (Mixture-of-Experts, 3 Mrd. aktiv), Herstellerangabe mind. 2x A100 80 GB bzw. ca. 78 GB in FP8; Ollama/llama.cpp nicht genannt | 2026-10-28 | **VORGEMERKT ZUM TEST** (CEO) -- vor dem Test Machbarkeit klaeren: gibt es eine quantisierte Fassung (GGUF) und passt sie in den Speicher des MACO470 (2026-09: schon 30B zu gross, `LOKALES_LLM_ROADMAP.md`)? Sonst Test nur ueber einen Anbieter (Kosten = CEO-Tor) | Test als eigene Etappe nach CEO-Go |
| **emilkowalski/skills** (15 Design-/Animations-Skills, MIT, Commit `2d22863`): nur Markdown-Anleitungen, keine Skripte; vorab auf Befehle/Injection geprueft | 2026-10-28 | **UEBERNEHMEN fuer Claude Code** (CEO-Auftrag) -- installiert unter `~/.claude/skills/` (Entwicklungswerkzeug fuer LUNA-OS-UI, v. a. `mobile-native`, `break-ui`, `emil-design-eng`); **nicht** in LUNA (Regel „keine fremden Skills“ fuer Agenten bleibt) | `~/.claude/skills/QUELLE_emilkowalski.txt` |
| **Jarvis-Recherche 2026-10:** OpenJarvis (Morgen-Briefing als Audio, Langzeit-Monitoring), Hermes Agent (Lernschleife: Skills aus Erfahrung, Nutzermodell), OpenClaw (Messenger-Gateway, Heartbeat), Meetily (lokale Gespraechsnotizen) | 2026-10-28 | **IDEENQUELLE** -- kein Import; Vorschlaege an den CEO, Umsetzung nur per Roadmap/Go | Antwort an CEO 2026-10-28 |
| **TKP-Abrechnung T4 -- Messzeitraum + kein Standard-Deckel:** Messzeitraum je Angebot 7/10/14/30 Tage (Standard 10), Erinnerung an diesem Tag; Hoechstbetrag nur noch auf Wunsch -- geht ein Posting viral, zahlt der Kunde es (CEO); Mindestbetrag nicht noetig, Produktion ist fest. **Revidiert E6** (Deckel +25 % als Standard) aus dem Eintrag darunter | 2026-10-27 | **BESCHLOSSEN** (CEO) -- gebaut | `TKP_ABRECHNUNG_ROADMAP.md` T4 |
| **TKP-Abrechnung nach Reichweite (TKP_ABRECHNUNG E1-E9):** Abrechnungsart je Angebot (Festpreis / nach Reichweite / Festpreis mit Ausgleich), eingefroren im Auftrag; Kontakt = Aufrufe (Reel/Story) bzw. Impressionen (Bild-Post), Stand 7 Tage, Nachweis Projektbericht; Ausgleich ueber die Kampagnensumme mit Bagatellgrenze ±10 % (darueber die **ganze** Abweichung), Ausgleichs-TKP = vereinbarter TKP (aenderbar); Deckel +25 % (nach Reichweite: Kontakte je Position gedeckelt; Ausgleich: Aufschlag hoechstens 25 % des geplanten Media-Werts), Minderleistung als Abzug auf der Rechnung (einzige negative Position), Vorkasse bei Reichweite nur auf Produktion; Klauseltexte als Entwurf Claude Code, vor erstem Einsatz anwaltlich pruefen. Abweichung: Klauseltext im Angebot wird aus den Werten erzeugt (kein Textbaustein), Kleinunternehmer-Waechter prueft wie bisher erst die Rechnung | 2026-10-27 | **BESCHLOSSEN** (CEO, Empfehlungen) -- T1-T3 gebaut | `TKP_ABRECHNUNG_ROADMAP.md`, `orchestrator/core/tkp_abrechnung.py` |
| **Eigene To-dos (TODOS_ROADMAP):** eigener Speicher `todos/log.jsonl`; per Telegram **ohne Rueckfrage** anlegen (CEO-Nachricht = Auftrag, Knopf „↶ Rueckgaengig“); Erinnerung als LUNA-Kalendertermin (CEO als Gast) **und** Telegram mit Erledigt/+1 Std./morgen, ohne Uhrzeit 09:00; To-do-Termine sind LUNAs eigene Termine (anlegen/verschieben/loeschen ohne Rueckfrage, wie Beleg-Erinnerungen 2026-09-28); fuenfter Navigationspunkt „✅ To-dos“ und Eintraege in „Zu erledigen“ | 2026-10-27 | **BESCHLOSSEN** (CEO, Empfehlungen) -- T1-T3 gebaut | `TODOS_ROADMAP.md` |
| **Zahlungserinnerung vor der 1. Mahnung:** eigener Beleg `ZE-JJJJ-NNNN` (Stufe 0 im Mahnwesen), ohne Zinsen/Pauschale/Kosten, Frist 7 Tage (aenderbar), einmal je Rechnung und nur vor der 1. Mahnung, Rechnung als zweiter Anhang, Wortlaut nach CEO-Vorgabe (Du/„euch“), Textbaustein aenderbar; Telegram-Vorschlag ab 3 Tagen Ueberfaelligkeit (Z2); Versand nie autonom | 2026-10-26 | **BESCHLOSSEN** (CEO, Empfehlungen) -- Z1 gebaut | `ZAHLUNGSERINNERUNG_ROADMAP.md` |
| **Kunden-Checkliste:** Fragenkatalog A-J als Dokument (PDF hochkant + Word, nur Kopf) und abhakbar in der Konzept-Mappe mit Uebernahme ins Briefing; Pflichtbloecke B, C, D, I, J; Ideen-/Skript-Vorschlaege aus dem Briefing optional (C3); Online-Formular fuer Kunden erst spaeter mit CISO-Pruefung | 2026-10-26 | **BESCHLOSSEN** (CEO, Empfehlungen) | `KUNDEN_CHECKLISTE_ROADMAP.md` |
| **Netz-Agent Q5 -- Regel verbindlich:** `AGENTS.md` 5.7 „Freies Internet nur ueber den Netz-Agenten“ (reine Frage hin, gepruefte Formulare zurueck, Rohtexte nie an ein Modell, neue feste Schnittstellen nur mit CISO-Freigabe); Charta Researcher: Auftraggeber des Netz-Agenten, keine eigenen Netzabrufe, Netz-Agent als technischer Arbeiter ohne Charta; Modell-Zeile auf `claude-sonnet-5-5` aktualisiert | 2026-10-26 | **BESCHLOSSEN** (CEO, Diff bestaetigt) | `AGENTS.md` 5.7, `agents/15_researcher.md`, `governance/zugriffs-policy.md` |
| **Netz-Agent Q4 -- Heimnetz-Sperre:** eigenes Docker-Netz `luna-netz-isoliert` (fest 172.30.99.0/24) statt des gemeinsamen Compose-Netzes (dort erreichte der Netz-Agent `luna-os:8765` direkt); Sperre per iptables-Kette `LUNA-NETZ` **im Netz-Namensraum des Containers** (Kette `OUTPUT`; Regeln auf NAS-Ebene -- `DOCKER-USER`, `INPUT`/`FORWARD`, `mangle` -- wirft DSM beim Neuaufbau seiner Ketten hinaus, BF-79 bis BF-81), Netz-Agent arbeitet ohne Sperre nicht (fail closed), Ziel alle privaten Bereiche, DROP (Synology-Kernel ohne REJECT, BF-75); Skript `deploy/netz_sperre.sh` ueber den DSM-Aufgabenplaner beim Hochfahren und regelmaessig (Container-Neustart = leerer Namensraum); stuendliche Sperrprobe aus dem Container meldet Luecken an den Systemcheck. Verworfen: DSM-Firewall (gilt nicht fuer Container-Weiterleitung), `internal: true` (schneidet auch das Internet ab). DNS bleibt ueber den Docker-Resolver im Container | 2026-10-26 | **UMGESETZT** (Q4, live geprueft) | `NETZ_AGENT_ROADMAP.md`, `deploy/netz_sperre.sh` |
| **Netz-Agent Q3 -- Abgrenzung:** frei = Websuche (Brave) und Seitenabrufe beliebiger oder fester Webseiten (Firmen-Webseiten, Herstellerseiten/Feeds, Ollama-Bibliothek, Gesetzestexte) -> nur ueber den Netz-Agenten; Rohinhalte gehen an LUNA nur fuer regelbasierte Auswertung (Impressum, Feeds, Pruefsummen), nie an ein Modell; Modelle bekommen nur das gepruefte Formular. **Feste Schnittstellen bleiben direkt** (Telegram, Google, Meta, Supabase, GitHub-API, Artificial-Analysis-API, Boersen/Krypto, EZB, OSV, Karten, Fritz!Box/DSM, ElevenLabs, lokales LLM) -- abweichend von der Roadmap auch GitHub-/Skill-Radar (strukturierte API, Texte ohnehin per I1 markiert). Brave-Klasse in LUNA stillgelegt; Wachtest erzwingt die Liste | 2026-10-26 | **UMGESETZT** (Q3) | `NETZ_AGENT_ROADMAP.md`, `orchestrator/tests/test_netz_wache.py` |
| **Cutter-Video-KI bleibt bei Gemini (Option A):** Claude liest keine Videodateien; Gemini wird nur noch fuer die Video-KI des Cutters auf dem MACO470 (`CUTTER_VIDEO_KI=1`) genutzt, ueberall sonst (NAS, Chat-Ausweich, Gegenlesen-Rueckfall) in C4 entfernt. Verworfen: B (Standbilder an Claude -- Umbau, Qualitaet unsicher, teurer je Clip), C (Video-KI aus) | 2026-10-26 | **BESCHLOSSEN** (CEO) | `CLAUDE_AKTIV_ROADMAP.md` C4 |
| **Claude wieder aktiv, Gemini abloesen:** Chat und Fachagenten `claude-sonnet-5-5`, Routing und Netz-Agent `claude-haiku-5-5`; zwei workspace-gebundene Schluessel mit Monatslimit (Budget-Trennung, nicht wegen Prompt Injection); Anthropic-Websuche-Eskalation aus (freie Websuche nur ueber den Netz-Agenten); Gemini erst Notfall-Ersatz, nach einer stabilen Woche abgeschaltet; revidiert „Gemini-Gratis-Tier als Standard fuer den Chat“ | 2026-10-23 | **BESCHLOSSEN** (CEO, Empfehlungen angenommen) -- Umsetzung nach Go je Etappe | `CLAUDE_AKTIV_ROADMAP.md` |
| **Netz-Agent in Quarantaene** (Dual-LLM-Muster): nur ein eigener Container `luna-netz` ohne LUNA-Dateien und -Secrets geht frei ins Netz und liefert Ergebnisse ueber eine Warteschlange; Netz-Agent = technischer Arbeiter des Researchers (Charta-Aenderung `15_researcher.md` in Q5 ueber den HoA); Regel „nur der Netz-Agent ruft freie Webseiten/Websuchen ab“ kommt nach der Umstellung (Q3) in `AGENTS.md`; Modell fuer Q2: **Claude-API statt Gemini** (CEO), Abrechnung noch zu klaeren (Max-Abo ist kein API-Guthaben, alter API-Schluessel ungueltig, BF-18); Q1 ohne Modell | 2026-10-23 | **BESCHLOSSEN** (CEO, Empfehlungen angenommen; Modell abweichend Claude) -- Q1 gebaut | `NETZ_AGENT_ROADMAP.md` |
| **Nur eigene Skills, „trainieren“ = Anleitung + Pruffaelle + Rueckmeldungen** (kein Modell-Feintuning, kein Import fremder Skills); Skill-Werkstatt baut Entwuerfe ueber das Backoffice (lokal, kostenlos), Probelauf mit/ohne Skill, aktiv nur nach CEO-Freigabe, Verbesserung ab 3 Rueckmeldungen; Ideen von aussen nur als Name/Zweck (Skill-Radar, GitHub-Themen) | 2026-10-16 | **BESCHLOSSEN** (CEO, Go S1-S4, Empfehlungen) | `SKILL_WERKSTATT_ROADMAP.md` |
| **Kundenordner-Freigabe ueber eigenen LUNA-OS-Link (Weg A)** statt Synology-Freigabe (kein DSM nach aussen, LUNA sieht jeden Abruf); Gueltigkeit 30 Tage, Passwort optional; Prompt-Injection-Schutz vor dem oeffentlichen Pfad; Reihenfolge D1 -> I1-I3 -> F1-F3 -> I4 | 2026-10-19 | **BESCHLOSSEN** (CEO, Go alle acht Etappen) | `DRIVE_ORDNER_SCHUTZ_ROADMAP.md` |
| **Injection-Sperre je Gespraechszug** (I3): nach Fremdtext mit Verdacht sind Werkzeuge mit Aussenwirkung (`input_guard.AKTIONS_WERKZEUGE`) bis zur naechsten CEO-Nachricht gesperrt, LUNA fragt nach; eine CEO-Bestaetigung im naechsten Zug gibt sie wieder frei. Links zu fremden Adressen mit Daten aus dem Gespraech werden immer entfernt (nicht nur nach Verdacht). Erkennung bleibt regelbasiert (kein LLM-Klassifizierer, kostenlos, testbar) | 2026-10-19 | **UMGESETZT** (I1-I3 gebaut) | `PROMPT_INJECTION_SCHUTZ_ROADMAP.md` |
| **Freigabe-Link-Details** (F2): Schluessel nur als SHA-256 in der Kette, Link zum erneuten Anzeigen nur in `orchestrator/state/` (NAS, nicht gesichert -- geht er verloren, gilt der Link weiter, wird aber nicht mehr angezeigt); Gueltigkeit nur 7/30/90 Tage; Passwort-Cookie nur fuer `/teilen/`, 12 h, im Speicher (Neustart = Passwort neu eingeben); ZIP gestreamt ohne Kompression (Videos); Seitenaufrufe hoechstens alle 30 min je Adresse protokolliert; Kundenseite folgt dem Hell/Dunkel-Modus des Geraets | 2026-10-19 | **UMGESETZT** (F2 gebaut) | `KUNDENORDNER_FREIGABE_ROADMAP.md` |
| **Lokale Modelle: Kandidaten aus der Ollama-Bibliothek, Probelauf auf dem MACO470** (nur offene Modelle mit Werkzeug-Faehigkeit bis zur heutigen Groesse; Klick „Probelauf“ = Freigabe des Downloads; Vergleich an festen Pruffaellen, Bewertung verdeckt; Umstellen nur durch den CEO) | 2026-10-16 | **BESCHLOSSEN** (CEO, Go R4) | `MODELL_RADAR_ROADMAP.md` R4 |
| **Lokales Modell nicht im Cloud-Preisvergleich des Modell-Radars** (kostet nichts, Daten bleiben im Haus); Vergleich lokaler Modelle als eigene Etappe R4 geplant | 2026-10-16 | **BESCHLOSSEN** (Korrektur Claude Code, Frage CEO) | `MODELL_RADAR_ROADMAP.md` |
| **Modell-Radar ueber offizielle Feeds/Seiten und die Gratis-API von Artificial Analysis** (statt die Webseite abzugreifen; Quellenangabe Pflicht); 17 Quellen inkl. NVIDIA und Microsoft, xAI ueber Brave (Seite blockt Abrufe); regelbasiert ohne LLM; Vorschlaege nur als Antrag mit Kostenvoranschlag, **nie automatischer Modellwechsel** | 2026-10-13 | **BESCHLOSSEN** (CEO, Go R1-R3) | `MODELL_RADAR_ROADMAP.md` |
| **Mehrere Empfaenger, CC und BCC beim Kundenversand** als ein Text im bestehenden Feld `an` (statt neuer Felder in jedem Beleg-Ereignis) -- alle Ablaeufe bleiben unveraendert, der Versandweg zerlegt; BCC nie im Mailkopf (All-Inkl: nur Umschlag); hoechstens 10 Empfaenger | 2026-10-13 | **BESCHLOSSEN** (CEO, Go M1/M2 + BCC) | `EMPFAENGER_MEHRERE_ROADMAP.md` |
| **Netzwerk-Wache nur lesend** (Fritz!Box TR-064 mit fester Lese-Allowlist, weil die Fritz!Box kein reines Lese-Konto kennt; DSM ohne Admin-Konto, fehlende Rechte werden angezeigt; Zertifikat/DDNS); erster Lauf uebernimmt alle Geraete als Bestand, danach jedes neue Geraet sofort melden (CEO: Empfehlung); kein Mitlesen des Datenverkehrs, keine Aenderungen, kein Port-Scan ueber fremde Dienste | 2026-10-10 | **BESCHLOSSEN** (CEO, Go N1-N3) | `NETZWERK_WACHE_ROADMAP.md` |
| **Grund der Arbeitszeit als feste Liste** (Dreharbeiten, Postproduktion & Schnitt, Konzept & Abstimmung, Sonstiges mit Text) statt Freitext; Pflicht beim Nachtragen; Feld `arbeit` (nicht `grund`, das ist die Korrektur-Begruendung); alte Freitexte werden zugeordnet | 2026-10-09 | **BESCHLOSSEN** (CEO, Go Z1/Z2) | `ZEITERFASSUNG_GRUND_ROADMAP.md` |
| **Zeiten per Telegram nachtragen** nur regelbasiert (Tag + Zeitspanne/Dauer + Grund/Ziel) und immer erst nach ✅ gespeichert | 2026-10-09 | **BESCHLOSSEN** (CEO, Go Z2) | `core/zeiterfassung.py` `nachtrag` |
| **Akquise-Ideen getrennt vom Kundenstamm** (`akquise/ideen.json`, nicht in der Kette, wirklich loeschbar); Firma entsteht erst beim Anschreiben (Vorstellungs-Mail, Interessent); Collab-CRM/Meta-Postfach bleibt verworfen; Telegram-Ausloeser nur eindeutig („Partner-Idee:“, „Kunden-Idee:“, „Akquise:“, „Merk dir … als Partner/Kunden“), freie Saetze ueber LUNA-Werkzeug | 2026-10-09 | **BESCHLOSSEN** (CEO, Go P1-P3) | `PARTNERLISTE_ROADMAP.md` |
| **Person aus der Einwilligung als Kontakt beim Kunden** -- Variante A: am Kontakt nur Name, Mail, Telefon, Rolle; Geburtsdatum und Privatanschrift nur bei der Einwilligung (Kundenstamm liegt in der unveraenderbaren Kette, Widerruf muss loeschbar bleiben); Wiederverwendung ueber Vorschlag aus der letzten Einwilligung. Verworfen: Variante B (alles am Kontakt) | 2026-10-08 | **BESCHLOSSEN** (CEO) | `EINWILLIGUNG_AUFNAHMEN_ROADMAP.md` (F3) |
| **Ein Hanserautisch-Kopf fuer alle Kunden-PDFs** (Logo + blau/roter Balken, inkl. Mahnungen und Standard-Layout); interne Auswertungen ohne | 2026-10-08 | **BESCHLOSSEN** (CEO) | `orchestrator/core/beleg_pdf.py` `hanserautisch_kopf` |
| **Einwilligung in Bild-/Videoaufnahmen am iPad** (Unterschrift mit Apple Pencil als einfache elektronische Signatur = Nachweis nach Art. 7 Abs. 1 DSGVO, keine E-Signatur-Plattform); Ablage nur NAS (nicht Kette, nicht Drive, keine KI); Vorlage Entwurf -> anwaltliche Pruefung vor dem ersten Einsatz | 2026-10-08 | **BESCHLOSSEN** (CEO, Go E1-E3, Empfehlungen angenommen) | `EINWILLIGUNG_AUFNAHMEN_ROADMAP.md` |
| **Meta Verified (App Store, 16,99 €/Monat) gehoert in die Buchhaltung** -- revidiert die Entscheidung vom 30.09.2026 („Apple nur AppleCare+ und iCloud+“); Abo rueckwirkend ab 01.01.2026, verworfener Beleg ER-2026-0043 wird zurueckgenommen | 2026-10-07 | **REVIDIERT** (CEO) | Abo ABO-00018 |
| **Investment-Vorschlaege pausieren + Anbieter-Liste**: ein Schalter systemweit (Telegram + LUNA-OS), Tracking laeuft weiter; Auto-Trader pausiert mit, Paper-Stop-Loss schuetzt weiter (ohne Telegram); Anbieter-Liste kanonisch in `governance/dienste_register.py` (bestehendes Register erweitert statt zweiter Liste), Doku-Check gegen Veralten; Kosten je Anbieter (P3) optional | 2026-10-06 | **BESCHLOSSEN** (CEO, Go P1+P2, Empfehlungen angenommen) | `VORSCHLAGSPAUSE_ANBIETER_ROADMAP.md` |
| **Belege bis zum Versand bearbeitbar** (CEO: „erst wenn er verschickt wird, festgeschrieben; danach nur mit Bearbeiten und Begruendung“): Angebot/Auftrag danach als neue Fassung mit Grund; Rechnung schreibt beim Senden fest, „Bearbeiten“ = Storno + Korrektur-Entwurf (ausgestellte Rechnung wird nie veraendert, § 14 UStG/GoBD); Auftrag fest, sobald festgeschriebene Rechnung oder Postings daran haengen; Leistungszeitraum/Notiz bleiben frei | 2026-10-06 | **BESCHLOSSEN** (CEO, Go B1-B3; Variante Empfehlung, „Ohne Mail festschreiben“ als Zusatz) | `BELEG_BEARBEITBAR_ROADMAP.md` |
| **Konzept-Mappe**: eine Mappe je Vorgang (ab Angebot bzw. direkt angelegtem Auftrag, in allen Folgebelegen derselbe Stand, keine Kopie je Beleg); Bereiche Briefing, Ideen + Skript je Posting, Shotlist + Drehplan, Kunden-Freigabe; PDF-Export | 2026-10-05 | **BESCHLOSSEN** (CEO) | `KONZEPT_MAPPE_ROADMAP.md` |
| **Content-Plan**: Kalender mit eigenen Postings, Kunden-Postings automatisch, Drehterminen, Spieltagen/Anlaessen; Monat/Woche/Liste. Umsetzung C1-C3: Daten in der Buchhaltungs-Kette (nicht Supabase), Feiertage lokal berechnet (kein Dienst), CCO-Wochenplan nur als Entwurf und ohne Kundennamen an Gemini | 2026-10-05 | **BESCHLOSSEN** (CEO, Plan + Go C1-C3) | `CONTENT_PLAN_ROADMAP.md` |
| **Klickbare Links in Signatur/Mails**: Schreibweise `[Wort](https://…)`; Mails bekommen nur dann zusaetzlich einen HTML-Teil, wenn Links vorkommen (Textteil zeigt „Wort (https://…)“); nur http(s), Text wird immer maskiert | 2026-10-06 | **BESCHLOSSEN** (CEO-Wunsch) | `core/textbausteine.py` (`mail_inhalt`) fuer All-Inkl, Gmail und Mail-Programm-Entwurf |
| **Bestellbestaetigung als Eigenbeleg buchen** (statt jedes Mal die Rechnung nachzureichen): Vorschlag aus der Mail, Buchung nur per Klick, Mail als Nachweis, Erinnerung bis gebucht/„keine Firmenausgabe“; Hinweis: Kleinunternehmer ohne Vorsteuerabzug, Steuerberatung entscheidet im Zweifel | 2026-10-06 | **BESCHLOSSEN** (CEO) | `core/bestellung.py`; einzige offene Bestellbestaetigung im Bestand: PUMA (30.09., 34,99 €) |
| **Globale Suche** ueber alle Geschaeftsdaten nach Kategorien: direkt auf der Kette ohne Suchindex/Dienst (Datenbestand klein), Rechte je App; Inhalte von PDFs/Mails (G2) nur bei Bedarf | 2026-10-06 | **BESCHLOSSEN** (CEO-Go G1) | `GLOBALE_SUCHE_ROADMAP.md` |
| **Kundendaten aus dem Impressum beim Anlegen** (Link eintragen, „Kundendaten suchen“): regelbasiert statt lokaler KI (I2 nur bei Bedarf), nur Vorschlag; Abruf nur oeffentlicher Adressen | 2026-10-06 | **BESCHLOSSEN** (CEO-Go I1) | `IMPRESSUM_SUCHE_ROADMAP.md`; Regeln lasen 3 echte Impressen korrekt |
| **Vorstellungs-Mails an Unternehmen** (Firma beim Senden als Interessent; Textbausteine; Versand ueber luna@) -- Einwilligung nach § 7 Abs. 2 UWG nur als Hinweis, kein Pflichtfeld | 2026-10-06 | **BESCHLOSSEN** (CEO, Plan; Rechtsrisiko vom CEO bewusst getragen, Anwaeltin klaert verbindlich) | `SERIEN_UND_VORSTELLUNG_ROADMAP.md`; kein Massenversand, Senden nur per Klick |
| **Beleg in einer Ebene**: Bearbeiten-Formular steht im Beleg an der Stelle des Blatts (Entwurf aenderbar, gesperrt nur lesen), Belegblatt per Umschalter „Vorschau“; Angebot, Auftrag, Rechnung | 2026-10-05 | **BESCHLOSSEN** (CEO; **REVIDIERT** DIGITALER_BELEG „Bearbeiten bleibt im Editor“) | `BELEG_EINE_EBENE_ROADMAP.md`; vorhandener Editor eingebettet, kein neuer; Server-Sperre unveraendert |
| **Geraete-Abnahme „Im Mail-Programm oeffnen“** (T4: Apple Mail iPhone/Mac, Outlook MACO470) | 2026-10-05 | **VERWORFEN** (CEO: „Aus dem LUNA-OS versenden reicht“) | Standardweg = Versand aus LUNA-OS ueber luna@hanserautisch.de; Mail-Programm-Knopf bleibt ungeprueft als Ausweichweg; `TEXTBAUSTEINE_MAILVERSAND_ROADMAP.md` abgeschlossen |
| **Content-Plan C4 Spielplan** (HSV-Spielplan automatisch aus externer Quelle) | 2026-10-05 | **VERWORFEN** (CEO: „Spielplan kannst du streichen“) | kein externer Dienst; Spieltage bei Bedarf als Anlass von Hand; `CONTENT_PLAN_ROADMAP.md` abgeschlossen |
| **Kundenmails ueber All-Inkl** (luna@hanserautisch.de) statt Gmail; Gmail bleibt fuer Kalender/Drive/Beleg-Eingang. M1 (2026-10-05): Python-Standard `smtplib`/`imaplib` (keine neue Bibliothek), Schalter `KUNDENVERSAND`, **kein automatischer Rueckfall** auf Gmail (ein Absender je Kunde) | 2026-10-05 | **BESCHLOSSEN** (CEO, Plan; Zugang = CEO-Tor) | `MAILVERSAND_ALLINKL_ROADMAP.md` |
| **Rechnungspreis von Hand ueberschreiben nur mit Grund**: vorheriger Preis + Grund an der Position (Kette), Preis direkt im Preisfeld aenderbar, solange die Rechnung Entwurf ist -- auch bei TKP-Positionen (**kein** eigener Knopf; „✎ Preis ueberschreiben“ am 2026-10-05 auf CEO-Hinweis zurueckgebaut), Grund nicht auf dem PDF; Server lehnt geaenderte Preise ohne Grund ab | 2026-10-05 | **UEBERNEHMEN** (CEO, korrigiert) | `core/angebote._positionen`, Rechnungs-Editor |
| **Textbausteine + eigenes Mail-Programm**: Vorlagen fuer 6 Belegarten auch im Gmail-Versand; Signatur in LUNA-OS (nur NAS); Mail-Programm per Teilen-Menue (iPhone/Mac, Apple Mail) bzw. .eml-Entwurf (MACO470, Outlook) statt Microsoft-/Apple-Anbindung | 2026-10-05 | **BESCHLOSSEN** (CEO, Plan) | `TEXTBAUSTEINE_MAILVERSAND_ROADMAP.md` |
| **Abschluss ohne Praxis-Abnahme**: Canva-Praesentation, Videograf (V1-V4) und Fachagenten-Routing abgeschlossen; R5-Beobachtung als Etappe verworfen -- Fehler meldet der CEO aus dem Betrieb | 2026-10-05 | **BESCHLOSSEN** (CEO) | `ANGEBOT_PRAESENTATION_ROADMAP.md`, `VIDEOGRAF_ROADMAP.md`, `FACHAGENTEN_ROUTING_ROADMAP.md` |
| **Videograf-Vorschlaege**: nur Vorschlag (nichts gespeichert), Uebernahme je Szene per Klick mit Quelle; Modell gemini-2.5-flash (Probe 18,6 s, unter dem 60-s-Limit des Reverse-Proxys); Kontext ohne Kontaktdaten | 2026-10-05 | **UEBERNEHMEN** (CEO-Go V2-V4) | `VIDEOGRAF_ROADMAP.md` V3 |
| **Charta Videograf-Berater (17_videograf.md, Kuerzel VID)** vom CEO bestaetigt und angelegt; Status aktiv, befragbar, Skills folgen in V2 | 2026-10-05 | **BESCHLOSSEN** (CEO, Diff bestaetigt) | `VIDEOGRAF_ROADMAP.md` V1, `agents/17_videograf.md` |
| **Canva-Praesentation im Angebot**: Link in PDF + Mailtext, Sprache je Angebot waehlbar (Standard Deutsch) | 2026-10-05 | **BESCHLOSSEN** (CEO, Plan) | `ANGEBOT_PRAESENTATION_ROADMAP.md` |
| **Videograf-Berater als eigener Agent 17** (nicht Unter-Agent des CCO, nicht nur Skills); Vorschlaege per Knopf in der Konzept-Mappe und im Chat | 2026-10-05 | **BESCHLOSSEN** (CEO, Plan) | `VIDEOGRAF_ROADMAP.md` |
| **LUNA routet Sachfragen selbst**: Zustaendigkeitskarte in `delegate` + Routing-Regel im Prompt; Nur-Lese-Werkzeug `geschaeftsregeln` (ohne Kunden-/Rechnungsdaten); Werkzeug-Antworten zaehlen beim Bereich; Token-Gate der Werkzeugauswahl 5.000 -> 5.200 (Mehrverbrauch ~320 Token je Nachricht) | 2026-10-05 | **UEBERNEHMEN** (CEO-Go R1-R4) | `FACHAGENTEN_ROUTING_ROADMAP.md` |
| **Charten auf Ist-Stand (A6)**: alle 18 Diffs uebernommen; Modell-Zeilen als Modellklasse + Ist-Stand statt veralteter Modellnamen; CAO/CISO/CPO/CXO/CHRO/CLO/CKO aktiv; **CIO bleibt Entwurf** (keine echte Anbindung, Testmodus) | 2026-10-05 | **BESCHLOSSEN** (CEO) | `AGENTEN_AUSBAU_ROADMAP.md` A6, `agents/` |
| **Skills fuer Betriebs- und Rand-Agenten** (CISO, CTO, Researcher, CHRO, CKO, CPO, CXO, CAO; 19 Skills) ohne Charta-Aenderung; DSGVO nur als Verweis (EUR-Lex nicht abrufbar), TDDDG ueber den amtlichen Pfad `ttdsg/`; Charten-Status erst in A6 | 2026-10-05 | **UEBERNEHMEN** (Paket 2, CEO-Go) | `AGENTEN_AUSBAU_ROADMAP.md` A3/A5 |
| **Fachagenten-Nutzung messen ohne Inhalte** (nur Zeit, Agent, Dauer, Erfolg, Zahl der Skills; Aufgabentext wird nicht gespeichert); Sprach-Delegation am Mac und Systemlaeufe bewusst nicht gezaehlt; **Quellen-Nachtlauf fuer alle Agenten** statt nur CLO; **Watcher-Themen auf das Geschaeft** (CTO-GitHub bleibt technisch) | 2026-10-05 | **UEBERNEHMEN** (Paket 1, CEO-Go) | `AGENTEN_AUSBAU_ROADMAP.md` A1/A2/A4 |
| **Rand-Agenten aktivieren**: CHRO (freie Mitarbeitende), CKO (Gedaechtnis/Clip-Second-Brain), CPO (LUNA-OS als Produkt) und CXO (Erlebnis, Mobil/Kundendokumente) getrennt, CAO (Verwaltung: Fristen, Dienstleister, Versicherungen) -- je mit Skills; Charten ueber HoA mit Diff (A6) | 2026-10-05 | **BESCHLOSSEN** (CEO) | `AGENTEN_AUSBAU_ROADMAP.md` |
| **Herkunft Vertragsentwuerfe korrigiert**: die ersten Texte (V2) stammen von Claude Code, nicht vom CLO-Agenten -- Beschriftung „Entwurf Claude Code (ungeprueft)“; CLO wird mit Skills/Quellen ausgebaut und prueft danach (CLO-Ausbau C1-C5, Charta-Aenderung nur ueber HoA mit Diff) | 2026-10-05 | **BESCHLOSSEN** (CEO) | `CLO_AUSBAU_ROADMAP.md` |
| **Vertragswerk**: Vorlagen-Bibliothek + Vertrag je Auftrag + AGB am Angebot; keine vorhandenen Texte -- CLO entwirft, anwaltliche Pruefung vor dem ersten Einsatz (CEO-Tor Recht/Geld); keine E-Signatur-Plattform | 2026-10-05 | **BESCHLOSSEN** (CEO) | `VERTRAGSWERK_ROADMAP.md` |
| **Digitaler Beleg**: Belege in LUNA-OS als Belegblatt (Inhalte wie PDF), Variante A -- Rechner Blatt links + Seitenleiste, iPhone Blatt volle Breite + Aktionsleiste unten, Auftrag mit Reitern; Variante B (Reiter Beleg/Ablauf/Intern) verworfen | 2026-10-03 | **BESCHLOSSEN** (CEO) | `DIGITALER_BELEG_ROADMAP.md`, `docs/skizzen/digitaler-beleg.html` |
| **Belegverfolgung**: nur Kundenbelege (AN/AB/RE/RG/MA, nicht Eingang/Eigenbeleg); Belege + Ereignisse (Zahlung, Lieferung, Bericht, Mahnverfahren, Akte-Dokumente); Zeitstrahl am Rechner waagerecht, mobil senkrecht | 2026-10-03 | **BESCHLOSSEN** (CEO) | `BELEGVERFOLGUNG_ROADMAP.md` |
| **Projektzeiten und km optional fuer Kunden sichtbar/abrechenbar** (je Rechnung/Bericht per Haken, Standard aus; Verkaufs-Stundensatz und -km-Satz als Katalog-Artikel; Rechnung Standard zusammengefasst + Stundenzettel) -- revidiert „Stunden nur intern“ (2026-09-30) zur Opt-in-Regel | 2026-10-02 | **BESCHLOSSEN** (CEO) | `PROJEKTZEITEN_ROADMAP.md`, `PROJEKTBERICHT_ROADMAP.md` |
| **Insights-Screenshots liest Gemini aus** (neuer Datenfluss zu Google; CEO bestaetigt die Werte); Auftrag „abgeschlossen“ erst nach versendetem Projektbericht **und** bezahlter Rechnung | 2026-10-02 | **BESCHLOSSEN** (CEO) | `PROJEKTBERICHT_ROADMAP.md`; Datenschutz-Doku bei Etappe P2 |
| **Reels: Verfall nach 30 Tagen ohne Entscheidung, Videos abgelehnter/verfallener Reels nach 14 Tagen loeschen, gepostete behalten, Nachschub-Bremse ab 10 wartenden** | 2026-10-01 | **BESCHLOSSEN** (CEO) | 25 wartende Reels (18 aelter als 30 Tage) verstopfen Liste und Handlungsbedarf; Speicher (1,5 GB) unkritisch, aber unbegrenzt; Original-Clips bleiben. `REELS_ROADMAP.md` |
| **LUNA-OS-Navigation in 4 Bereichen** (Geschaeft, Content & Collabs, Investment, LUNA & System) statt 19 Symbolen; Startseite + Bereichs-Startseiten; iPhone mit Seitenmenue; **Glocke** fuer systemweiten Handlungsbedarf (inkl. Freigaben) | 2026-09-30 | **BESCHLOSSEN** (CEO, Skizze abgenommen) | Nutzung 30 Tage: Geschaeftsteil 74 von 110 Oeffnungen; `LUNA_OS_UI_ROADMAP.md` Etappen 1, 3, 4 |
| **WebApp-Login: Login-Formular + Sitzungs-Cookie (30 Tage, gleitend, nur Token-Hash gespeichert) statt HTTP-Basic fuer Menschen**, Basic bleibt fuer Maschinen-Zugaenge; **Passkey/Face ID** mit `webauthn==3.0.1` (py_webauthn, OSV ohne Funde) | 2026-09-30 | **BESCHLOSSEN** (CEO-Go inkl. Passkey) | iOS-WebApp behaelt Basic nicht, Schluesselbund fuellt nur Formulare; `LUNA_OS_UI_ROADMAP.md` Etappen 2, 6 |
| NVIDIA **SkillSpector** (Security-Scanner fuer Agent-Skills) | 2026-07-03 | **UEBERNEHMEN** (Muster/Regeln) | Phase 22 |
| NVIDIA **Skills** -- *Format* (SKILL.md/skill-card/Benchmark) | 2026-07-03 | **TEILWEISE** | Phase 24 |
| NVIDIA **Skills** -- *Inhalt* (CUDA/Jetson/Robotik) | 2026-07-03 | **VERWORFEN** | -- (irrelevant fuer uns) |
| NVIDIA **OpenShell** (sichere Agenten-Sandbox, Rust) | 2026-07-03 | **TEILWEISE** (Blaupause) | Phase 25 |
| NVIDIA **NemoClaw** (24/7-Agenten-Referenzstack) | 2026-07-03 | **REFERENZ** | Phase 25 |
| **MemPalace** (Langzeit-Gedaechtnis, Method-of-Loci) | 2026-07-03 | **VALIDIERT** / optional | Phase 26 |
| **ruflo** (`ruvnet/ruflo`) -- *als Framework* | 2026-07-03 | **VERWORFEN** | -- (Overkill/TS) |
| **ruflo** -- *Einzelideen* (AIDefence, Trajektorien-Lernen) | 2026-07-03 | **TEILWEISE** (2 Ideen) | Phase 23 / Phase 26 |
| **agency-agents #525** („The Agency") | 2026-07-03 | **MINIMAL** (nur Metrik-Idee) | Phase 24 |
| **VoltAgent/awesome-agent-skills** (1000+ Skills) | 2026-07-03, revidiert 2026-10-16 | **VERWORFEN als Import** (CEO: keine fremden Skills) -- hoechstens Ideenquelle im Skill-Radar (nur Name/Zweck) | Phase 24, `SKILL_WERKSTATT_ROADMAP.md` |
| **Gemini „Omni"** (Video-Verstaendnis fuer den Cutter) | 2026-07-03 | **OPT-IN-PILOT GEBAUT** (Aktivieren = CEO-Tor) | Cutter Phase 15 (`--video-ki`) |
| **Gemini 3.5 Flash — Free-Tier fuer DM-Gespraechsanalyse** (Collab-Radar Phase 2) | 2026-07-06 | **FREE-TIER REAL** (1.500 Anfragen/Tag = 0 EUR) **ABER Datenschutz-Haken:** Free-Tier nutzt Inhalte zum **Google-Training** -> fuer private Partner-DMs kritisch. Empfehlung: Bezahl-Tier ($1,50/$9, keine Datennutzung) oder Anthropic Haiku. **Analyse modell-agnostisch gebaut** (`IG_ANALYSE_MODELL`, Schalter Gemini/OpenAI/Claude). **Modellwahl = CEO-Tor (Datenschutz)** | `core/ig_analyse.py` |
| **Gemini-Video-Modell fuer Reel-Content-Tagging** | 2026-07-07 | **gemini-2.5-flash gewaehlt** (CEO). Genauigkeits-Sweetspot fuer die Tor/Jubel/Choreo-Klassifikation; flash-lite ($0,10/1M) zu grob, pro/3.5-flash Overkill fuer 8-Wort-Vokabular. Umschaltbar per `CUTTER_TAG_MODEL` (keine Code-Aenderung). Native Video-Ingestion -> Gemini statt Claude/GPT (kein Frame-Sampling). Kosten ~0,3-0,9 Cent/Clip, ganze Bibliothek (~1854) einmalig grob **~6-18 EUR**, gecacht. Spaeter: lokales Vision-Modell (0 EUR). | Reel-Pipeline `cutter/reel_tag.py` |
| **NVIDIA Nemotron 3 Ultra** (550B-MoE, offene Gewichte) | 2026-07-03 | **SPAETER/OPTIONAL** (technisch machbar; kein Bedarf jetzt) | Multi-Provider-Fallback-Kandidat -- CEO-Tor |
| **CFO Token-Erfassung je Agent** (aus Repo-Report) | 2026-07-03 | **UEBERNEHMEN** (Idee, home-grown) | Finance Stufe 2.5 -- `model_router` usage -> KostenStore |
| **langfuse** (LLM-Observability, self-hosted) | 2026-07-03 | **SPAETER/OPTIONAL** (schwer f. NAS) | nur falls Trace-UI gewuenscht |
| **PySceneDetect** (Szenen-/Highlight-Erkennung) | 2026-07-03 | **UMGESETZT via ffmpeg** (Lib selbst VERWORFEN: OpenCV-Dep) | Cutter szenenbewusster B-Roll-Ausschnitt |
| **mem0** (+Supabase pgvector, Memory-Layer) | 2026-07-03 | **SPAETER** (Konflikt Phase 26: BM25 bewusst gewaehlt) | erst bei echtem Vektor-Recall-Bedarf |
| **Instagram Private-API** (instagrapi/trypeggy) | 2026-07-03 | **VERWORFEN** (ToS-/Sperr-Risiko) | offizielle Graph-API bleibt |
| **moviepy / captacity** (Video) | 2026-07-03 | **VERWORFEN** (unterbesetzt/ungewartet) | wir nutzen ffmpeg direkt |
| **awesome-mcp-servers / best-of-mcp-servers** | 2026-07-03 | **REFERENZ** (Tool-Discovery) | Import nur via Security-Gate + CEO-Tor |
| **Creator-Monetarisierung/Pricing-Benchmarks 2026** (CRO) | 2026-07-04 | **UEBERNEHMEN** (in CRO-Skills) | `skills/cro/` pricing-struktur + umsatz-diversifizierung |
| **Brand-Voice-Framework (4 Dimensionen) + Konsistenz** (CBO) | 2026-07-04 | **UEBERNEHMEN** (in CBO-Skills) | `skills/cbo/` markenstimme + markenkonformitaet-pruefen |
| **6 Datenqualitaets-Dimensionen + North-Star/Vanity** (CDO) | 2026-07-04 | **UEBERNEHMEN** (in CDO-Skills) | `skills/cdo/` datenqualitaet-pruefen + kennzahlen-definieren |
| **MBB-Beratungsframeworks** (MECE/Issue-Tree/Hypothesen/Pyramid/Porter/BCG/Ansoff/BMC) (UB) | 2026-07-04 | **TEILWEISE UEBERNEHMEN** (Prinzipien, nicht Ballast) | `skills/berater/` (3 Skills) |
| **safishamsi/graphify** (Code/Docs -> Knowledge-Graph fuer Coding-Assistenten) | 2026-07-04 | **REFERENZ / OPTIONAL** (kein Laufzeit-Bedarf; ggf. Ad-hoc-CLI) | Dev-Codebasis-Uebersicht, nicht in LUNA |
| **3D-Avatar: GLB (Ready Player Me) + TalkingHead-Ansatz** (selbst gehostet) | 2026-07-05 | **VERWORFEN (revidiert)** -- zunaechst umgesetzt, dann verworfen: RPM/Selfie-GLBs treffen das stilisierte KI-Kunstbild des CEO nicht; kein Sprachmodell (auch Fable 5 nicht) macht aus einem Bild einen gerigten 3D-Kopf | ersetzt durch 2D-Living-Portrait (Zeile unten); Three.js/GLB entfernt |
| **2D-Living-Portrait** (Kunstbild direkt + Canvas-Glow/Scanline/Augen/Mund-Bloom, kein 3D/WebGL) | 2026-07-05 | **UMGESETZT** -- bildtreu (nutzt DAS Kunstbild), gratis, kein externes Tool, kein CDN | `static/luna-avatar.js`; Bild unter `static/luna-portrait.png`; gleiche `setState/setEnergy`-API |
| **3D-Avatar: HeyGen LiveAvatar** (fotorealistischer Cloud-Streaming-Avatar) | 2026-07-05 | **VERWORFEN** | Cloud + ~$0,10/Min laufend (CEO-Tor); Optik = realer Mensch, nicht Hologramm |
| **Foto->3D-Avatar-Dienste: Avaturn / Ready Player Me** (Selfie -> GLB mit ARKit-Blendshapes/Visemes) | 2026-07-05 | **VERWORFEN** | erzeugen realistische Menschen aus einem echten Gesicht -> treffen das stilisierte KI-Kunstbild nicht; CEO will genau sein Bild |
| **DeepMotion (SayMotion / Animate 3D)** | 2026-07-05 | **VERWORFEN (falscher Zweck)** | liefert Koerper-Animation/Motion-Capture, keinen Gesichts-Avatar mit Visemes -- passt nicht zum Lip-Sync-Bedarf |
| **Bild->3D-Mesh (Meshy / Tripo) + Talking-Portrait (LivePortrait, lokal)** | 2026-07-05 | **NICHT GEWAEHLT** (Alternativen) | Meshy/Tripo: statisches Mesh ohne Gesichts-Rig (Lip-Sync fehlt); LivePortrait: gratis/bildtreu, aber Vorab-Render statt Live + Einrichtungsaufwand -- CEO waehlte 2D-Living-Portrait |
| **Echtes Trading: Broker-/Exchange-Anbindung** (IBKR / Alpaca-Live / Kraken / Bitpanda; TR/Scalable ohne API) | 2026-07-09 | **ZURUECKGESTELLT** -- CEO waehlt „LUNA beraet, ich handle selbst" (manuelles Ledger); keine API-Anbindung vorerst | Optionen bewertet als Rueckfall fuer spaetere API-Ausfuehrung; Anbindung = CEO-Tor |
| **Cutter-Umbau (eigener Worker) + Manueller Cutter** (Reels nach Thema/Spiel/Laenge; Ablehnen->neu; Min 15s) | 2026-07-09 | **ZURUECKGESTELLT bis MACO470** -- erster Wurf gebaut + revertiert (nicht deployt); finaler Bau als Queue-Worker auf dem MACO470 | Plan: `docs/cutter-worker-plan.md`; Referenz-Commits 5001c61/57b4065 |
| **Video-Second-Brain** (durchsuchbares Clip-Gedaechtnis: Technik/Qualitaet/Transkript/KI-Beschreibung) | 2026-07-09 | **STUFE 1 UMGESETZT** (gratis, kein LLM: `cutter/clip_brain.py`); Stufen 2-5 geplant, Bau auf dem MACO470; Stufe 3 = CEO-Tor (Gemini-Kosten) | Plan: `docs/video-brain-plan.md`. Erkenntnis: Gemini-Proxy behaelt Ton -> Pyro/Fangesang machbar, Blocker war nur das 8-Wort-Tag-Vokabular |
| **MACO470-Integration** (AOOSTAR-Mini-PC: Ubuntu, Cutter-Worker, Video-Brain-Schwerarbeit, spaeter lokales LLM) | 2026-07-14 | **ROADMAP BESCHLOSSEN** (CEO): Camp-Sprint in 4 Tagen (Trainingslager!), SMB statt Dropbox, Nightly-Automatik bleibt NAS (E1), eigene Least-Privilege-Zugaenge (E3) | `docs/maco470-roadmap.md` (lebendes Dokument, uebersteuert Teile von cutter-worker-plan.md) -- **teils REVIDIERT:** Windows 11 + WSL2 statt Ubuntu (2026-07-14), E3 fuer den MACO470 (2026-09-25), E6 CIFS (2026-08-12) -> Nachtrag 2026-09-25 |
| **Palmier Pro** (Video-Editor) | 2026-06-27 | **VERWORFEN** | macOS-GUI-Editor, interaktiv, generiert nur neue Videos, keine Batch-Automatik |
| **Root-Bypass `IS_SANDBOX=1`** fuer Execution | 2026-06-26 | **VERWORFEN** | schaltet autonome Code-Ausfuehrung als root frei -> stattdessen Non-root-Container |
| **Gemini-Gratis-Tier als Chat-Fallback** | 2026-06-25 | **UEBERNEHMEN** | Anthropic gesperrt, OpenAI ohne Guthaben; Grenze siehe `docs/bekannte-fehler.md` BF-05 |
| **Cutter-Stil:** Untertitel standardmaessig aus, randlos, weiches Ueberblenden | 2026-06-27 | **BESCHLOSSEN** (CEO) | `--mit-untertitel` bleibt Opt-in |
| **Loop Engineering** (cobusgreyling) | 2026-06-28 | **TEILWEISE** (Konzepte, kein CLI-Import) | `governance/autonomie-stufen.md` |
| **Modellwahl: LUNA/Fachagenten/Execution auf Sonnet 5**, Routing Haiku | 2026-06-30 | **BESCHLOSSEN** (CEO) | `orchestrator/config.toml` |
| **CRM als File-Store (JSONL)**, kanalagnostisch | 2026-07-01 | **BESCHLOSSEN** | spaeter Write-through nach Supabase (`core/crm_projection.py`) |
| **Konsolidierung: EIN System = LUNA-OS**, HCC stilllegen, Supabase primaer + NAS-Fallback | 2026-07-02 | **BESCHLOSSEN** (CEO) | `HCC_INTEGRATION_ROADMAP.md` (K0-K6 fertig) |
| **Cutter-Bruecke ueber LUNA-OS-API** statt Supabase-Key auf Client-Geraeten | 2026-07-02 | **BESCHLOSSEN** | `cutter/luna_bridge.py` |
| **Instagram/Meta-App-Review (GATE B)** | 2026-07-03/04 | **ZURUECKGESTELLT -> abgehakt** (CEO) | nicht proaktiv wieder vorschlagen |
| **Investment:** Paper zuerst (Alpaca), Nacht-Handel nur Krypto, Autonomie erst nach Track-Record; Supabase erst wenn noetig | 2026-07-03/04 | **BESCHLOSSEN** / **ZURUECKGESTELLT** | `INVESTMENT_ROADMAP.md` |
| **Reel-Pipeline:** 1-Tap-Freigabe, ein Spiel pro Reel, Originalton, Auto-Posten = CEO-Tor | 2026-07-07 | **BESCHLOSSEN** (CEO) | `docs/reel-pipeline-plan.md` |
| **Entwicklungs-Roadmap nur nach CEO-Freigabe**, LUNA ohne Schreib-Tool | 2026-07-08 | **BESCHLOSSEN** | `core/entwicklungs_roadmap.py`; am 2026-07-09 geleert (8 veraltete Backfill-Eintraege) |
| **Modell-Guthaben/Provider-Robustheit** | 2026-07-08 | **ZURUECKGESTELLT** -> lokales LLM (M6) | `ROADMAP.md` Backlog |
| **Szenenanalyse im Clip-Brain** standardmaessig aus; `-skip_frame nokey` | 2026-07-10 | **VERWORFEN** | Szenen bei Fan-Aufnahmen fast immer 0, teuerster Schritt |
| **Lokales LLM auf dem MACO470:** 7-30B ja, 120B-Klasse nein | 2026-07-14 | **BESCHLOSSEN** | 32 GB verloetet, kein NPU; `docs/maco470-roadmap.md` |
| **MACO470: Windows 11 bleibt, Worker in WSL2** statt Ubuntu-Neuinstallation | 2026-07-14 | **REVIDIERT** (Ubuntu-Plan) | `docs/maco470-roadmap.md` |
| **MACO470: kein Docker** | 2026-08-10 | **BESCHLOSSEN** | WSL2 isoliert bereits, spart RAM fuer das LLM |
| **E6: SMB nativ per CIFS** statt drvfs | 2026-08-12 | **REVIDIERT** (drvfs-Plan) | `cmdkey` scheitert ueber SSH |
| **Trainingslager-Sprint** | 2026-08-12 | **VERWORFEN** (erledigt) | Camp-Modus bleibt als Funktion |
| **Geraete-Grundsatz:** MacBook nur Entwicklung, NAS + MACO470 tragen den Betrieb | 2026-08-17 | **BESCHLOSSEN** (CEO) | am 2026-09-25 weiter verschaerft (MACO470 = Werkbank) |
| **Betriebs-Wacht + Lawinenschutz** (Meldungen > 3 h verwerfen) | 2026-08-17 | **UEBERNEHMEN** | regelbasiert, kein LLM |
| **Zugaenge MACO470:** GitHub per Deploy-Key (nur dieses Repo), NAS-Key mit `from=`-Bindung | 2026-09-24 | **BESCHLOSSEN** (CEO) | `governance/zugriffs-policy.md` |
| **MACO470 = Werkbank**, MacBook nicht mehr fuer LUNA; Backup auf dem MACO470, Mac-Backup bleibt Zweitkopie | 2026-09-25 | **BESCHLOSSEN** (CEO) | Nachtrag 2026-09-25 |
| **E3 fuer den MACO470:** volle `.env`, Worker pollt als `ceo` | 2026-09-25 | **REVIDIERT** (CEO) | `governance/zugriffs-policy.md` |
| **Phase 17 als Windows-Umbau (W1-W7)** statt einstellen | 2026-09-25 | **BESCHLOSSEN** (CEO) | `ROADMAP.md` Phase 17 |
| **Ziel lokales LLM:** API-Token Richtung Claude/ChatGPT minimieren, lange Denkzeiten (v. a. nachts) akzeptiert -> lokal **zuerst**, Cloud als Fallback | 2026-09-25 | **BESCHLOSSEN** (CEO) | `LOKALES_LLM_ROADMAP.md`, `core/lokal_llm.py` |
| **Ollama `qwen3:30b-a3b` auf dem MACO470** (Benchmark mit LUNAs 97 Werkzeugen) | 2026-09-25 | **TEILWEISE** | Tool-Wahl 3/3 richtig, aber 25-55 s je Aufruf (Denkschritte nicht abschaltbar) -> Hintergrund-Jobs + Chat-Fallback ja, Chat-Hauptmodell nein; nicht-denkende Variante als Option (CEO-Tor). `LOKALES_LLM_ROADMAP.md` |
| **`qwen3:30b-a3b` auf dem MACO470 fuer Chat/Jobs** (Messung unter Last) | 2026-09-25 | **VERWORFEN** (fuer diese Hardware) | Mit Grafik ~32 GB Bedarf bei 29,6 GB RAM (~12,7 GB Grundlast) -> Dauer-Auslagerung; nur CPU 34,6 GB, 17 Tok/s Prompt. Revidiert die Einschaetzung „20-30B machbar" vom 2026-07-14 fuer den Parallelbetrieb mit Windows-Desktop. Naechster Kandidat: ~14B |
| **`qwen3:14b` auf dem MACO470** (Test mit LUNAs Werkzeugliste) | 2026-09-26 | **ZURUECKGESTELLT** | Passt in den Grafikspeicher (11,9 GB), aber 5/10 Antworten Zeichensalat/Wiederholungen (BF-23) in der aktuellen Server-Konfiguration; Ursache offen |
| **Gemini-Gratis-Tier als Standard fuer den Chat** (Anthropic-Schluessel ungueltig, OpenAI ohne Guthaben, lokales LLM auf dem MACO470 derzeit nicht tragfaehig) | 2026-09-26 | **BESCHLOSSEN** (CEO) | 0 EUR; Schwaeche Rate-Limits (BF-05). Lokales LLM erst wieder nach `WERKZEUGAUSWAHL_ROADMAP.md` (kleiner Prompt) |
| **Werkzeugauswahl per Stichwort** (Kern-Set + 11 Themengruppen, Wortanfang, ohne LLM-Aufruf) statt LLM-Vorauswahl | 2026-09-26 | **BESCHLOSSEN** | 0 zusaetzliche Aufrufe, deterministisch, testbar; Katalog 64/64, 4.412 statt ~13.600 Token. LLM-Vorauswahl nur, falls das Nutzungsprotokoll Luecken zeigt. `WERKZEUGAUSWAHL_ROADMAP.md` |
| **Gate Werkzeugauswahl Etappe 2:** „nicht schlechter als ohne Auswahl" statt „>= 95 % erwartetes Werkzeug" | 2026-09-26 | **REVIDIERT** (CEO) | Einzelnachrichten ohne Verlauf fuehren zu berechtigten Rueckfragen; Vergleichslauf ohne Auswahl lag selbst bei 59,7 % |
| **Idee Frontdesk/Backoffice** (CEO): Gemini spricht im Chat mit dem CEO (schnell, gratis), groessere Aufgaben laufen als Auftraege im Hintergrund beim lokalen LLM auf dem MACO470 (langsam ok, nachts ok) und melden sich per Telegram | 2026-09-26 | **SPAETER/OPTIONAL** -> eigene Roadmap geplant | passt zu BF-22 (Modell nur bei Bedarf laden, Auftraege nacheinander), BF-25 (Frontdesk verspricht nur angelegte Auftraege); Bausteine vorhanden: Research-Tickets, Antraege, Outbox, `LOCAL_LLM_FACHAGENTEN`, Cutter-Warteschlange |
| **Frontdesk/Backoffice-Grundsaetze:** Auftraege auf Wunsch + grosse; Modell sofort bei freiem RAM, sonst 01-06 Uhr, danach entladen; Meldung tagsueber einzeln, nachts gebuendelt im Morgen-Briefing | 2026-09-26 | **BESCHLOSSEN** (CEO) | `FRONTDESK_BACKOFFICE_ROADMAP.md` |
| **Backoffice-Modell `qwen3:14b`** (Text-Auftraege, native API, 8k) mit besseren Anweisungen + Gemini als Gegenleser | 2026-09-27 | **BESCHLOSSEN** (CEO) | 9/9 ohne Zeichensalat, RAM ok; Qualitaet fuer Entwuerfe brauchbar, fuer Urteile schwach -> Gegenlesen |
| **Claude-API als Gegenpruefung/Vertiefung** | 2026-09-27 | **ZURUECKGESTELLT** (CEO) -> spaeter eigenes CEO-Tor | braucht neuen Schluessel (BF-18) + Guthaben + Budgetgrenze |
| **Firewall-Sperre ausgehender Verbindungen fuer Ollama** | 2026-09-27 | **ZURUECKGESTELLT** (CEO: „erstmal nicht") | Messung zeigte nur lokale Verbindungen waehrend der Inferenz |
| **Workflow F3:** gemergte Arbeitsbranches darf der Agent ohne Rueckfrage lokal loeschen (vorher `merge-base --is-ancestor`) | 2026-09-27 | **REVIDIERT** (CEO) | vorher: Loeschen nur auf Auftrag; dreimal versehentlich ohne Rueckfrage geloescht, jeweils gemergt |
| **Zeiterfassung: Stundensatz = Brutto-Arbeitgeberlohn (kalkulatorisch), Fahrtkosten 0,30 EUR/km per OpenStreetMap** | 2026-09-30 | **BESCHLOSSEN** (CEO), Kilometer-Teil **REVIDIERT** am selben Tag: auch km nur kalkulatorisch (Firmenwagen des Arbeitgebers, keine echten Kosten) -- kein Eigenbeleg | Brutto statt Netto, weil der Gewinn selbst noch versteuert wird; Arbeitszeit nur intern (keine EUeR-Kosten, nie beim Kunden); Kilometer Hin + Rueck ab Firmenadresse ueber OpenStreetMap (kostenlos) -- Google Maps waere kostenpflichtig (CEO-Tor) und ist nicht angebunden. Etappe 25 |
| **USD-Belege mit dem EZB-Referenzkurs des Rechnungstags umrechnen** (Wochenende/Feiertag: letzter Kurs davor), statt Euro-Betrag vom Kontoauszug | 2026-09-30 | **BESCHLOSSEN** (CEO) | CEO: „bei den USD Belegen immer den Dollar-Euro Kurs des Tages“. Quelle `data-api.ecb.europa.eu` (EXR D.USD.EUR), Kurs und Datum stehen in der Notiz jeder Buchung. Erstmals angewandt auf 10 Belege (Anthropic, Supabase) |
| **Belege 2026 aus einem Jahresordner (.eml/.pdf) statt rueckwirkender Eigenbelege** | 2026-09-30 | **BESCHLOSSEN** (CEO) | Echte Belege statt Eigenbelegen (steuerlich sauberer). Nur 2026; Vorjahre abgeschlossen. Apple nur AppleCare+ und iCloud+ (kein Meta Verified); Grover/Microsoft/Dropbox ueber PayPal-Belege; Klarmobil nur die Hanserautisch-Nummer (0173 7428375 privat); Canva: Januar-Rechnung, sonst gleichlautend; ab 2026-09-30 Rechnungsadresse rechnung@hanserautisch.de (Weiterleitung an LUNA) bei Canva und Klarmobil. Upload-Import `.eml`/`.mbox`, BF-43 |
| **Zahlungsbedingungen/Vorkasse (KUNDEN_FINANZEN Etappe 18):** Vorkasse als eigene Vorkasse-Rechnung `RE-`, Schlussrechnung zieht ab; Standard-Frist 7 Tage nach Auftragsbestaetigung; Payment-Check-Termin auch fuer normale Rechnungen, bei Zahlung geloescht; Vorkasse **pro Angebot**, keine Standard-Vorkasse je Kunde | 2026-09-30 | **BESCHLOSSEN** (CEO) | Eigene Rechnung = Rechnungsnummer, Zahlungseingang, Ueberfaellig-Meldung und Mahnwesen wie bei jeder Rechnung; Alternative (nur Satz in der Auftragsbestaetigung) verworfen, weil ohne Beleg/Mahnung. `KUNDEN_FINANZEN_ROADMAP.md` |
| **WhatsApp-Versand durch LUNA** (CEO-Frage) | 2026-09-29 | **BEWERTET, OFFEN** (CEO entscheidet Zweck) | Offiziell nur ueber die WhatsApp Business Platform/Cloud API (Meta): eigene Nummer, Meta-Business-Konto, von Meta genehmigte Vorlagen fuer selbst angestossene Nachrichten; seit 01.07.2025 Abrechnung je zugestellter Vorlagen-Nachricht, Antworten im 24-h-Fenster kostenlos (developers.facebook.com/docs/whatsapp/pricing). **WhatsApp-Kanaele** haben keine offizielle API; Drittanbieter (Whapi, WAHA u. a.) steuern WhatsApp Web nach -> Sperr-Risiko, nicht empfohlen. Fuer Meldungen an den CEO selbst: Telegram vorhanden. **Nachtrag (Zweck: Team-Erinnerungen in der bestehenden WhatsApp-Gruppe, Nummer mit dem CEO teilen):** offiziell nicht machbar -- Groups API nur mit Official Business Account, nur per API angelegte Gruppen (max. 8 Mitglieder), nicht fuer Business-App-Nummern, Vorlagen je Mitglied bezahlt; bei geteilter Nummer (Coexistence) werden Gruppen ueber die API nicht unterstuetzt (Meta-Doku Groups API, Anbieter-Doku 360dialog u. a.). Inoffizielle Anbindung per WhatsApp Web = Sperr-Risiko fuer die CEO-Nummer. Alternativen: Telegram-Gruppe fuers Team oder Kalender-Einladungen |
| **Collab-Radar (naechtlicher Instagram-DM-Abgleich + KI-Analyse) und DM-Poll abgeschaltet** (`IG_RADAR_AUTO=0`, `INSTAGRAM_DM_POLL=0` in der NAS-`.env`); Code, Webhook und bisherige Daten bleiben brach liegen (kein Ausbau) | 2026-09-29 | **BESCHLOSSEN** (CEO: „Radar abschalten“) | Pruefung ergab: Radar lief noch jede Nacht (1.015 DMs, 39 Analysen, letzter Lauf 29.09. 00:04) trotz verworfener Postfach-Anbindung; Rueckweg: Schalter wieder auf 1 + Neustart |
| **Anbindung an das Meta-/Instagram-Postfach (DMs, App-Review/Webhook)** | 2026-09-29 | **VERWORFEN** (CEO: „Das Anschliessen an das Meta-Postfach habe ich verworfen“) | ersetzt den offenen Stand „App-Review 2026-07-06 eingereicht, Ergebnis offen“; nicht wieder vorschlagen. Meta-Insights-Exporte fuer Kennzahlen (KUNDEN_FINANZEN Etappe 3c) sind davon nicht betroffen |
| **Collab-Anfrage -> Angebotsentwurf per Knopf (KUNDEN_FINANZEN Etappe 17)** | 2026-09-29 | **VERWORFEN** (CEO: „brauchen wir so nicht, ich lege das manuell an“) | Firmen schreiben nicht an LUNAs Adresse (nur Angebotsversand); Angebote legt der CEO selbst in LUNA-OS an |
| **Datenschutz KI-Nutzung -- CEO-Entscheidung:** Gemini-Gratis bleibt fuer Chat und DM-Analyse (Restrisiko offene Auftragsverarbeitung bewusst akzeptiert); keine Datenschutzerklaerung ueber LUNA (internes Werkzeug, Website-Datenschutz anderswo); keine Maskierung | 2026-09-29 | **BESCHLOSSEN** (CEO: „1 = A, 2 = ignorieren“) | im EWR kein Training mit den Eingaben; neu bewerten, falls LUNA Dritten selbst antwortet (AI Act Art. 50) |
| **Gemini-Gratis-Stufe und Datennutzung (Korrektur zum Eintrag 2026-07-06):** fuer Nutzer im EWR/CH/UK gelten laut Gemini-API-Bedingungen (Stand 28.04.2026) die Datenregeln der Bezahl-Stufe auch gratis -> **kein Training mit unseren Eingaben**; offen bleibt die Auftragsverarbeitung (Data Processing Addendum) fuer die Gratis-Stufe | 2026-09-29 | **REVIDIERT** (Claude Code, Datenschutz-Check BETRIEB Etappe 4) | Quelle ai.google.dev/gemini-api/terms; Einordnung und Empfehlungen in `docs/datenschutz-ki-nutzung.md` (Entwurf, CEO entscheidet) |
| **Datenschutz-Check KI-Nutzung als Entwurf** (BETRIEB Etappe 4): Belege/Buchhaltung bleiben lokal, Chat/DM-Analyse/Gegenlesen/Bildschirm ueber Gemini; EU AI Act Art. 50 (ab 02.08.2026) fuer heutiges LUNA kaum relevant (keine automatischen KI-Antworten an Dritte, keine Deepfakes, Posts mit menschlicher Freigabe) | 2026-09-29 | **ENTSCHIEDEN** (CEO, siehe Eintrag „CEO-Entscheidung“) | `docs/datenschutz-ki-nutzung.md` |
| **Betriebs-Waechter von aussen** (BETRIEB_ROADMAP Etappe 3): MACO470 prueft alle 15 min LUNA-OS, Bot-Herzschlag, Telegram-Zustellung und Backup und meldet direkt per Telegram (zweiter Weg ohne NAS); Alarm erst nach 2 Laeufen, Erinnerung je 24 h, Entwarnung; kein externer Monitoring-Dienst | 2026-09-29 | **BESCHLOSSEN** (CEO-Go Etappe 3) | Telegram-Zustellung war im Sommer 5 Wochen tot, Cutter/Reel-Ausfaelle blieben tagelang stumm; 0 EUR; Mail-Weg verworfen (Senden ist gated) |
| **Changelog-Disziplin automatisch pruefen** (BETRIEB_ROADMAP Etappe 2): im Doku-Check (Format, Felder, keine Zukunftszeiten, Reihenfolge ab 2026-09-29); alte Eintraege mit geschaetzten Zeiten werden nicht umgeschrieben; kein Pre-Commit-Hook | 2026-09-29 | **BESCHLOSSEN** (CEO-Go Etappe 2) | Doku-Check laeuft mit jeder Testsuite; Historie bleibt unveraendert (GoBD-Denke: nicht nachtraeglich aendern) |
| **Ideen-Laeufe: Dubletten-Filter + woechentlicher Takt** (BETRIEB_ROADMAP Etappe 1): regelbasierter Titelvergleich gegen alle bisherigen Antraege (auch abgelehnte), bei Treffer kein Antrag; Selbst-Entwicklung nur noch montags 04:00 (`SELF_DEV_WOCHENTAG`) statt taeglich | 2026-09-29 | **BESCHLOSSEN** (CEO-Go Etappe 1) | 97 offene Antraege mit vielen Wiederholungen; LLM-Vergleich verworfen (kostet, unnoetig -- Regeln treffen die echten Dubletten) |
| **Antrags-Durchsicht (97 offene Innovations-/Selbst-Entwicklungs-Antraege):** 8 Fehler-Antraege geloescht, 41 als bereits umgesetzt und 39 als nicht (mehr) noetig abgelehnt, 9 in Roadmaps ueberfuehrt (`BETRIEB_ROADMAP.md` Etappen 2–4, `KUNDEN_FINANZEN_ROADMAP.md` 3c + 17); jede Absage mit Begruendung im Antrag; bewusst **nicht** ueber „Freigeben“ (das traegt automatisch in die Entwicklungs-Roadmap ein) | 2026-09-29 | **BESCHLOSSEN** (CEO: „Passt, lass uns starten“) | Ursache der Flut: Ideen-Pipeline ohne Dubletten-Abgleich, taeglicher Takt -> `BETRIEB_ROADMAP.md` Etappe 1 |
| **Geheimnis-Dateien auf dem NAS nur fuer den Besitzer (600):** `orchestrator/.env`, `state/instagram_token.json`, `buchhaltung/firmendaten.json`; Sicherheits-Audit prueft das taeglich (BF-26); alte `.env`-Sicherungen auf der NAS geloescht | 2026-09-29 | **BESCHLOSSEN** (CEO: „Kuemmere dich um BF-26“, Sicherungen loeschen) | Container laeuft als uid 1026 = Besitzer, `env_file` liest root -> kein Funktionsverlust |
| **UI-V1 (Command Center) entfernt, V2 einziges Design:** `index.html`, `app.js`, `style.css`, WinBox und die Versionsweiche (`_ui_version`, `?ui=`, Pill „Zurueck zu UI V1“) geloescht; `/` liefert immer V2; Dateinamen `-v2` bleiben vorerst | 2026-09-29 | **BESCHLOSSEN** (CEO: „NUR DAS DESIGN“, Meta-Review spielt keine Rolle mehr) | Vorab geprueft: V1 nutzte keinen `/api/...`-Endpunkt, den V2 nicht nutzt (volle Funktions-Paritaet); Backend/Daten unveraendert; Rueckweg ueber Git |
| **Abos (Etappe 15):** wiederkehrende Zahlungen als Vorlage `ABO-`; Buchen per Klick, **automatisch nur mit Haken** am Abo, nie bei „Beleg kommt per Mail“; passender gebuchter Beleg derselben Nummer (±25 %) erfuellt die Faelligkeit statt Doppelbuchung; Kuendigungs-Erinnerung als To-do (14 Tage vorher) | 2026-09-29 | **BESCHLOSSEN** (CEO: Auto-Buchen als Option per Haken) | Kassenbuch bleibt ohne ungeprueften Automatismus, ausser der CEO will es je Abo |
| **TKP-Kalkulation (Etappe 16):** Reichweiten-Formate = Kontakte x TKP / 1.000 + Produktion (auf 10 EUR); Spannen Post/Story 20–30 EUR, Reel 30–40 EUR (Integration 25–35 EUR); OMR „Influencer-Preisliste 2026“ (08.05.2026) als Vergleich im System und optional mit Link im Angebot; Rechnung im Angebot an-/abwaehlbar; Story-Preis steigt 600 -> 780 EUR | 2026-09-29 | **BESCHLOSSEN** (CEO: „erstmal deine Rechnung“, OMR mit Link, Rechnung abwaehlbar) | Story lag mit ca. 15 EUR TKP unter der OMR-Spanne (20–50 EUR); Produktionspauschalen so gewaehlt, dass die uebrigen Preise beim Minimum gleich bleiben |
| **Reverse Charge (§ 13b UStG) bei Auslandsleistungen ohne deutsche USt (z. B. Supabase):** kein Hinweis/keine USt-Meldung in LUNA -- der CEO muss laut eigener Auskunft keine Umsatzsteuer melden | 2026-09-29 | **BESCHLOSSEN** (CEO) | CEO-Antwort auf den Hinweis von Claude Code; bei einer spaeteren Aenderung (Finanzamt/Steuerberater) hier revidieren |
| **Nummernkreise je Rolle (Etappe 14):** Kunden `K-`, Lieferanten/Dienstleister `L-`, Partner `P-`; bestehende K-Lieferanten behalten den K-Schluessel und bekommen zusaetzlich eine L-Nummer (beide gueltig, angezeigt wird die Rollennummer); Einnahme-Aussteller (Meta) = Partner | 2026-09-29 | **BESCHLOSSEN** (CEO) | Hash-Kette bleibt unveraendert (additiv); Belege laufen unter der Rollennummer |
| **Jeder Beleg haengt an einer Stammdaten-Nummer:** Buchen ohne Nummer gibt es nicht mehr -- gewaehlt, gefunden (Rechnungs-Absender > Name > erstes Namenswort) oder neu angelegt; Zahlungsdienste (PayPal, Stripe, Klarna ...) werden nie als Rechnungs-Absender einer Firma gelernt; Stammdaten werden nur aus Belegen befuellt, Luecken sichtbar statt erfunden | 2026-09-29 | **BESCHLOSSEN** (Claude Code nach CEO-Auftrag) | PayPal-Belege kommen fuer viele Haendler vom selben Absender -> sonst falsche Zuordnung |
| **Rechnung im Mailtext = Beleg (Etappe 13):** Original ist die unveraenderte `.eml` (GoBD: bei Mail-Rechnungen ist die Mail das Original), dazu eine lesbare PDF-Ansicht; nur weitergeleitete Mails (Weiterleitungsmarke) mit Beleg-Wort + Betrag; Quittung/Receipt neben der Rechnung = Zahlungsnachweis am selben Beleg; Dublette per Rechnungsnummer + Betrag | 2026-09-29 | **BESCHLOSSEN** (Claude Code nach CEO-Auftrag) | 11 von 13 Abo-Mails hatten kein PDF; Receipt als eigener Beleg haette die Ausgabe verdoppelt (ER-0033/0034) |
| **Automatische Weiterleitungen zulassen**, wenn der Original-Absender per DKIM/DMARC echt ist (Google-Pruefung) **und** die Mail an bzw. ueber eine eigene Adresse lief (To/Delivered-To/X-Forwarded-*, Gmail-`+caf_`); fremde Mails ohne Beleg-Wort im Betreff werden nicht geladen | 2026-09-29 | **BESCHLOSSEN** (Claude Code) | Weiterleitungsregeln behalten oft den Original-Absender; Restrisiko (gefaelschte Kopfzeilen mit eigener DKIM-Domain) akzeptiert, weil daraus nur ein Vorschlag wird -- gebucht und bezahlt wird nur vom CEO. Erste echte Auto-Weiterleitung wird geprueft |
| **Erledigte Beleg-Mails ablegen:** nach sicherer Aufnahme ins Kassenbuch verschiebt LUNA die Mail aus Posteingang/Spam nach `LUNA/Rechnungen/<Jahr>`, `LUNA/Gutschriften/<Jahr>` bzw. `LUNA/Doppelt/<Jahr>` (Jahr = Rechnungsdatum, sonst Eingang) und markiert sie gelesen; alles andere bleibt im Posteingang; verworfene Belege bleiben; nichts wird geloescht; dafuer neues Google-Recht `gmail.modify` | 2026-09-29 | **BESCHLOSSEN** (CEO: Unterordner je Jahr, gelesen markieren, sonst nichts verschieben) | Posteingang zeigt nur, was noch Arbeit ist; Mail <-> Beleg protokolliert (`eingang_mail_abgelegt`); Token-Erneuerung ohne Scope-Liste, damit das neue Recht den Altzugang bis zur Neu-Anmeldung nicht bricht |
| **Gutschriften als Belegart „Einnahme“** (z. B. Facebook-Monetarisierung / Meta-Zahlungsavis): gleicher Weg wie Eingangsrechnungen (Mail/Upload, Original archiviert), beim Buchen Art „Einnahme“, Kategorie Umsatz; offene Gutschriften erscheinen unter „bekommen wir“; zaehlen konservativ zur Kleinunternehmer-Grenze | 2026-09-28 | **BESCHLOSSEN** (CEO-Frage „Rechnungen, die wie Gutschriften sind“ + „Verguetung aus der Facebook-Monetarisierung“) | Ob Leistungen an Meta Ireland (B2B, Leistungsort Irland) zum § 19-Gesamtumsatz zaehlen, ist eine Steuerberater-Frage; bis dahin zaehlen wir sie mit (warnt eher zu frueh als zu spaet) |
| **Fremdwaehrung (USD):** kein automatischer Kurs -- der CEO traegt den Euro-Betrag vom Kontoauszug ein (Zufluss in EUR), Fremdbetrag steht in der Notiz | 2026-09-28 | **BESCHLOSSEN** (Claude Code) | EUeR zaehlt den tatsaechlich zugeflossenen Euro-Betrag; ein geschaetzter Kurs waere falsch |
| **Kalender-Erinnerung „Euro-Betrag eintragen“** fuer Belege in Fremdwaehrung: Rechnungsdatum + 7 Tage, 09:00 (liegt das zurueck: morgen); LUNA loescht sie selbst, sobald gebucht/verworfen | 2026-09-28 | **BESCHLOSSEN** (CEO) | bis dahin ist der umgerechnete Betrag auf dem Konto; `eingangsbelege.fremdwaehrung_erinnern`, Aufraeumen in `core/erinnerungen.py` |
| **Offene To-dos direkt auf der Hauptseite** (Kachel „Zu erledigen“ ganz oben, je Bereich zusammengefasst: Belege, Rechnungen, Angebote, Auftraege, CRM, Reels), **Antraege/Freigaben bewusst separat**; To-dos werden aus den Daten abgeleitet und verschwinden mit der erledigten Arbeit; „✓ Nachgefasst“/„✓ Erledigt“ direkt; zugehoerige Kalendertermine loescht LUNA | 2026-09-28 | **BESCHLOSSEN** (CEO; statt der zuerst vorgeschlagenen Glocke) | Freigaben gehoeren zur Weiterentwicklung, nicht zum Tagesbetrieb |
| **CFO-Finanzcheck (Vollstaendigkeit):** taeglich 05:00 regelbasiert (kein LLM) -- Monatsabgleich mit dem Kontoauszug ab dem 3. (bis „✓ Abgeglichen“, hoechstens 3 Monate zurueck), fehlende wiederkehrende Posten ab dem 10. (in beiden Vormonaten da), Offen-Gebliebenes (Zahlung 30 Tage, Gutschrift 14 Tage, Auftrag ohne Rechnung 7 Tage, Entwurf 7 Tage, Beleg ungeprueft 3 Tage), faellige/ueberfaellige Posten, KU-Grenze ab 80 %; Hauptseite + gebuendelte Telegram-Meldung nur bei Faelligem; ersetzt die bisherige Einzelmeldung „Rechnungen ueberfaellig“; nur melden, nie buchen | 2026-09-28 | **BESCHLOSSEN** (CEO: „Die Finanzagents muessen immer im Blick haben, dass alles eingetragen ist und laeuft“); **Charta-Erweiterung CFO** vom CEO freigegeben und angewendet (2026-09-28, AGENTS.md 3.3) | ohne Bankanbindung ist der Monatsabgleich die einzige Stelle, an der ganz Fehlendes auffaellt |
| **Euro-Betrag per Telegram:** Nachricht wie „Facebook 241,80“ / „ER-2026-0002 241,80 € am 26.09.“ wird regelbasiert einem offenen Fremdwaehrungs-Beleg zugeordnet (Belegnummer > Name/Alias Meta-Facebook-Instagram > einziger offener Beleg bei Euro-Hinweis); LUNA zeigt eine Vorschau mit ✅/❌ und bucht **erst nach dem Klick des CEO** (Beleg + Geldeingang), danach Kalender-Erinnerung und To-do weg; Fragen (mit „?“) und Zahlen ohne Nachkommastellen/€ loesen nie etwas aus, mehrdeutig -> normaler Chat | 2026-09-28 | **BESCHLOSSEN** (CEO-Wunsch) | Buchung = CEO-Handlung per Klick (kein autonomes Buchen); kein Sprachmodell entscheidet ueber Betraege |
| **Barter-Deals (Etappe 12):** Warenwert = Preisangabe der Marke **und** eigener Nachweis (Shop-Screenshot/Lieferschein); Standard-Verwendung der Ware = betrieblich fuer Content; auch reiner Barter bekommt eine Rechnung | 2026-09-28 | **BESCHLOSSEN** (CEO) | Warenwert ist Einnahme und zaehlt zur Kleinunternehmer-Grenze [steuerliche Einordnung wird vor dem Bau belegt] |
| **Verlustvortrag** wird im Finanzbereich angezeigt (Uebersicht + Jahresabschluss: Verlust Vorjahr, verrechnet, noch verrechenbar), aber **nie als Ausgabe** gebucht; Eingabe vom CEO (letzte Angabe gilt, protokolliert) | 2026-09-28 | **BESCHLOSSEN** (CEO: „sollte fuer den Finanzbereich trotzdem wichtig sein“) | § 10d EStG: Verrechnung durch das Finanzamt, kein Teil der Anlage EUeR; Verlust 2025 = 2.622,59 EUR |
| **Kategorienamen fuer Content Creator:** GWG = „Technik & Equipment bis 800 € (Kamera, Licht, Ton, Streaming)“, Anlage = „Technik & Geraete ueber 800 € (Abschreibung)“, Buero = „Arbeitsmittel & Zubehoer (Kabel, Speicherkarten, Buero, Versand, Requisiten)“; Rechenlogik und EUeR-Zeilen unveraendert | 2026-09-28 | **BESCHLOSSEN** (CEO) | Ordnung im Alltag; EUeR-Zeilen 37/34/52 bleiben |
| **CFO-Hinweis „wiederkehrender Posten fehlt“ nur bei aehnlichen Monatsbetraegen (±25 %)** | 2026-09-28 | **BESCHLOSSEN** (Claude Code, Uebertrag) | unregelmaessige Einkaeufe (Amazon) haetten jeden Monat einen Fehlalarm ausgeloest |
| **Barter-Umsetzung:** verbuchter Warenwert = eigener Nachweis (Shop-Preis), sonst Preisangabe der Marke (beide gespeichert); Content-Ware = Einnahme + gleich hohe Anschaffung (GWG bis 800 EUR, sonst Anlage mit Nutzungsdauer); privat = nur Einnahme; Leihgabe = keine Buchung; spaetere Privatnutzung/Verkauf = eigener Vorgang (EUeR Zeile 19, nicht § 19-Umsatz); USt-Wert (Aufwand der Marke) nicht getrennt gefuehrt | 2026-09-28 | **BESCHLOSSEN** (Claude Code auf Basis der Recherche; kein Steuerberater vorhanden, Zweifelsfaelle in LUNA-OS als Hinweis) | Leitfaeden Hessen/Bayern/BW/NRW, § 8 Abs. 2, § 6 Abs. 1 Nr. 4 EStG, § 3 Abs. 12, § 10 Abs. 2, § 19 UStG |
| **Gemischte Rechnungen aufteilen** (Positionen je Kategorie, „privat – nicht absetzbar“), Zahlung anteilig je Position; eine Position = normale Buchung; alles privat = kein Betriebsbeleg (verwerfen); Gutschriften nie aufteilen; KI schlaegt Positionen samt Kategorie vor, gebucht wird nur nach Pruefung | 2026-09-28 | **BESCHLOSSEN** (CEO-Wunsch, Umsetzung Claude Code) | nur der betriebliche Teil ist Betriebsausgabe (§ 12 EStG); Original bleibt unveraendert, Aufteilung steht nachvollziehbar in der Kette |
| **Mahnwesen:** Folgemahnungen (2./3.) **nicht autonom**, sondern Telegram-Vorschau mit ✅/❌ | 2026-09-28 | **BESCHLOSSEN** (CEO, statt „LUNA versendet selbst“) | AGENTS.md 4: Geld/Recht nie autonom; ein Tipp genuegt |
| **Mahngebuehren:** 40 EUR Verzugspauschale (§ 288 Abs. 5 BGB) einmal je Rechnung bei Firmen, 2,50 EUR je Mahnung bei Privatkunden | 2026-09-28 | **BESCHLOSSEN** (CEO); **VERWORFEN:** 15 EUR pauschal je Mahnung (15/30/45) | Pauschalen ueber den tatsaechlichen Kosten sind vor Gericht meist nicht durchsetzbar; die 40 EUR sind gesetzlich |
| **Verzugszinsen ab Faelligkeit** (statt ab 1. Mahnung), Basiszinssatz (Bundesbank, je Halbjahr) + 9/5 Prozentpunkte, taggenau act/act; fehlt ein Basiszinssatz, rechnet LUNA nicht (CFO-Hinweis) | 2026-09-28 | **BESCHLOSSEN** (CEO; Hinweis gegeben: rechtlich nur sicher bei vereinbartem Zahltermin oder 30 Tage nach Zugang, § 286 BGB) | Basiszinssaetze von bundesbank.de, Stand 28.09.2026 |
| **Gezahlte Zinsen/Mahnkosten** in der EUeR: Zeile 12 (alle Einnahmen des Kleinunternehmers) + nachrichtlich Zeile 13 (Kz 119), nicht zum § 19-Umsatz | 2026-09-28 | **BESCHLOSSEN** (Claude Code; Anleitung Anlage EUeR 2025/2026 zu Zeile 12/13 + UStAE 1.3 Abs. 6) | 40-EUR-Pauschale: Einordnung als nicht steuerbar amtlich nicht ausdruecklich belegt -> Steuerberater-Frage |
| **EUeR-Zeilen je Formularjahr mit ELSTER-Kennzahl** (`core/euer_zeilen.py`): nur belegte Werte aus den BMF-Vordrucken (2025: BMF 29.08.2025; 2026: BMF 01.09.2026, ab Zeile 27 um eine bzw. zwei Zeilen verschoben; 2024 = 2025); fuer spaetere Jahre das juengste Formular mit Hinweis „abgleichen“; Summen/Gewinn ohne Zeilennummer (ELSTER rechnet, Gewinnzeile nicht eindeutig belegt); Kategorie „Buero“ = amtlich „Arbeitsmittel“ | 2026-09-28 | **BESCHLOSSEN** (Claude Code, Etappe 9; Recherche + eigene Stichprobe an Formular und Anleitung) | Zeilennummern aendern sich jaehrlich, Kennzahlen sind stabiler |
| **Export nach dem Beschreibungsstandard (GDPdU/GoBD)** mit `index.xml` + DTD `gdpdu-01-09-2004.dtd` (Kopie aus `mozilla-it/intacct-to-gobd`, Element-Deklarationen identisch mit dem CaseWare/Audicon-Dokument v1.6 von 2019; offizielle BMF/BZSt-Quelle nicht auffindbar), CSV in UTF-8 mit `<UTF8/>` | 2026-09-28 | **BESCHLOSSEN** (Claude Code, Etappe 9) | Datenzugriff § 147 Abs. 6 AO; die DTD laesst sich mit libxml2 nicht streng validieren (nicht-deterministisches Inhaltsmodell von `Media`) -> Test prueft Struktur und Spalten gegen die CSV-Koepfe |
| **Finanz-Cockpit (Etappe 8):** Abschreibung monatsgenau (Summe Monate = Jahr; im laufenden Jahr nur bis zum aktuellen Monat), KI-Verbrauch nur als Anzeige gegen das Budget und **nicht in der EUeR** (sonst doppelt neben der Anbieter-Rechnung), Hochrechnung = Umsatz bisher linear aufs Jahr | 2026-09-28 | **BESCHLOSSEN** (Claude Code im Rahmen der Etappe) | jede Zahl muss per Klick aus ihren Buchungen nachvollziehbar sein (Gate „Zahlen gegen Rohdaten“) |
| **Beleg-Mail-Eingang durchsucht auch den Spam**, nimmt aber nur Mails mit bestandener DKIM/DMARC-Pruefung der eigenen Absenderdomain | 2026-09-28 | **BESCHLOSSEN** (Claude Code, BF-37) | Gmail sortierte eine echte Weiterleitung in den Spam; die kryptografische Pruefung ersetzt das reine Vertrauen in den From-Kopf |
| **EUeR schlank (Etappe 7):** Journal nach Zahlungsdatum aus Rechnungs-/Belegzahlungen + Eigenbelegen `EB-JJJJ-NNNN` (Zahlungen ohne eigene Rechnung, z. B. Plattform-Auszahlungen; zaehlen zum § 19-Umsatz); Teilzahlungen; falsche Zahlung nur per Storno mit Grund; 10-Tage-Regel als vom CEO gesetztes Zuordnungsjahr (nur 22.12.-10.01., Nachbarjahr); GWG bis 800 € brutto, darueber Anlagegut mit linearer AfA monatsgenau, Nutzungsdauer 1 Jahr = voll im Anschaffungsjahr (BMF 22.02.2022, Computer/Software); Bewirtung 70 %; **kein** Sammelposten, keine Privatanteile, keine amtlichen Zeilennummern (erst Etappe 9) | 2026-09-28 | **BESCHLOSSEN** (Claude Code im Rahmen der CEO-Entscheidung 5 „schlank“) | `core/finanzen.py`, `core/eigenbelege.py`; Probejahr von Hand nachgerechnet (`test_finanzen.py`) |
| **Finanzbereich als Uebersicht ueber alles** (Kennzahlen mit Vorjahr, Monatsverlauf, KU-Grenze, Pipeline Angebot -> Geld, offene Posten beider Richtungen, To-dos, Kategorien, Top-Kunden) schon in Etappe 7; Etappe 8 vertieft (Quartale, Drill-downs, KI-Kosten) | 2026-09-28 | **BESCHLOSSEN** (CEO-Wunsch „Finanzbereich mit guter Uebersicht ueber alles“) | LUNA-OS V2 „💶 Finanzen“ |
| **LUNA loescht erledigte Kalender-Erinnerungen selbststaendig** (Angebot angenommen/abgelehnt -> Nachfassen/Ablauf; Rechnung bezahlt/storniert -> Faelligkeit); nur eigene, im Kassenbuch mit ID protokollierte, **kommende** Termine; jede Loeschung protokolliert (`kalender_erinnerung_entfernt`) | 2026-09-28 | **BESCHLOSSEN** (CEO) | Ausnahme vom Muster „Kalender aendern nur nach Bestaetigung“: CEO-Auftrag, betrifft nur LUNAs eigene Merker in ihrem Kalender, keine Aussenwirkung; fremde Termine bleiben gated. `core/erinnerungen.py` |
| **Nacht-Jobs ueber das Backoffice:** Content-Feed 02:00, CFO 03:00, Self-Dev 04:00; nachts erzeugte Job-Meldungen ins Morgen-Briefing | 2026-09-27 | **BESCHLOSSEN** (CEO) | `FRONTDESK_BACKOFFICE_ROADMAP.md` Etappe 4 |
| **Innovation ohne echte Idee:** kein Antrag mehr (vorher Antrag mit Fehlertext als Titel) | 2026-09-27 | **REVIDIERT** | Fehlertext landete als Antragstitel beim CEO |
| **Backoffice-Modell entladen:** per Ollama-`keep_alive` (2 min Leerlauf) statt ausdruecklich nach dem Stapel | 2026-09-27 | **BESCHLOSSEN** (Umsetzung der CEO-Vorgabe „nach dem Stapel entladen") | ausdrueckliches Entladen brach eine laufende Anfrage ab |
| **Belege lokal auslesen:** `pypdf` 6.19.0 (PDF-Text, ZUGFeRD-XML), `tesseract-ocr` + `-deu` und `poppler-utils` (OCR fuer Fotos/Scans) im NAS-Image, Feinerkennung ueber das lokale Backoffice-Modell (MACO470); **keine Cloud/Gemini** fuer Belege | 2026-09-28 | **BESCHLOSSEN** (Claude Code, Etappe 6; Roadmap-Vorgabe „lokal bevorzugt“) | Belege sind Geschaeftsdaten; Gemini-Gratisstufe darf Inhalte zur Verbesserung nutzen; alle Werkzeuge frei/Open Source; pypdf 5.4 hatte 2 CVEs -> 6.19.0 (pip-audit sauber) |
| **Vollstaendige Trennung LUNA <-> hanserautisch@gmail.com:** keine Mail-Weiterleitung, keine Kalender-Freigabe (auch nicht lesend); alles in LUNAs eigenem Konto | 2026-09-28 | **BESCHLOSSEN** (CEO; revidiert „komplette Weiterleitung“ vom selben Tag) | „ALLES was mit Luna zu tun hat, soll in ihrem Konto passieren“ -- LUNA sieht nur, was an sie selbst geht |
| **Google-Cloud-Projekt „LUNA“ bleibt beim Konto des CEO** (nicht ins LUNA-Konto umziehen) | 2026-09-28 | **BESCHLOSSEN** (CEO) | Projekt = Anmeldeschleuse, unabhaengig vom anmeldenden Konto; CEO behaelt als Mensch die Kontrolle (Zugang abschaltbar); Umzug haette neue Schluessel ohne Sicherheitsgewinn bedeutet |
| **LUNA bekommt ein eigenes Google-Konto** (statt Zugriff auf hanserautisch@gmail.com, das auch YouTube/Meta-Logins traegt); kostenloses Gmail-Konto, kein Google Workspace | 2026-09-28 | **BESCHLOSSEN** (CEO) | Hauptkonto abschotten (Lesezugriff aufs Postfach = Risiko fuer Passwort-Resets), weniger stille Widerrufe (BF-33); Preis: Mail-Eingang nur ueber Weiterleitung. `LUNA_GOOGLE_KONTO_ROADMAP.md` |
| **Preislisten-Generator (Claude-Chat-Artefakt) in LUNA-OS uebernehmen** statt als eigenes Werkzeug weiterzufuehren: Katalog nur auf der NAS, Hanserautisch-Look, Zuschlaege auf alle Formate, Tangstedt/14 Tage | 2026-09-27 | **BESCHLOSSEN** (CEO) | Ein Ort fuer Angebote mit Nummer, Ablage und Kundenbezug; Preise nicht im oeffentlichen Repo; `KUNDEN_FINANZEN_ROADMAP.md` Etappe 3b |
| **PDF-Schrift DejaVu Sans** (Paket `fonts-dejavu-core` im Docker-Image) statt eingebauter Helvetica | 2026-09-27 | **BESCHLOSSEN** (Claude Code, Etappe 3) | Helvetica kann weder € noch Gedankenstriche/Anfuehrungszeichen; DejaVu ist frei und im Debian-Paket; ohne Schrift faellt `core/beleg_pdf.py` auf Helvetica mit „EUR" zurueck |
| **Kunden/Angebote/Rechnungen/Finanzen als Eigenbau in LUNA-OS** (Kleinunternehmer § 19, EUeR, keine Fremdsoftware, kein Steuerberater, Zahlungen von Hand, PDF per `fpdf2`) | 2026-09-27 | **BESCHLOSSEN** (CEO) | `KUNDEN_FINANZEN_ROADMAP.md` |
| **Backup-Umfang:** Reel-Videos (1,3 GB) und Instagram-Token (Secret) nicht ins NAS-Backup | 2026-09-25 | **VERWORFEN** (CEO) | Reels liegen bei Facebook, Rohmaterial im NAS-Clip-Archiv; Token erneuert sich selbst / aus `.env` neu seedbar, kein weiteres Secret auf dem Sicherungsziel (`BETRIEBSLUECKEN_ROADMAP.md`) |
| **Doku-Standards:** Roadmap-Workflow, bekannte Fehler, Datenfluesse + Doku-Check, Register auch fuer eigene Entscheidungen | 2026-09-25 | **BESCHLOSSEN** (CEO) | `governance/roadmap-workflow.md`, `AGENTS.md` 6 |

---

## Eintraege (neueste oben)

### 2026-11-19 — Antworten von eigenen Adressen bleiben ignoriert (KONTAKTE K3/K4)

**Was:** Mails von Adressen des CEO (z. B. iCloud, Gmail, nils@) zaehlen nie als Antwort einer Firma -- auch dann nicht, wenn
sie per `In-Reply-To`/`References` auf eine von LUNA gesendete Mail verweisen. Die Probe der Antwort-Erkennung laeuft deshalb mit
einem Ansprechpartner mit fremder Adresse. **Warum so:** Sonst landen eigene Antworten des CEO in einem Verlauf als
„Kundenantwort“ in der Akte und loesen Telegram-Meldungen ueber sich selbst aus. **Verworfen:** Ausnahme bei Kennungs-Treffer
(Variante b), CEO-Entscheidung 2026-11-19.

### 2026-11-15 — Kneipen als Kunden (MONETARISIERUNG M8)

**Was:** Bezahlte Kneipen-Listung „Spieltags-Partner“ wird ueber Angebot -> Auftrag -> Rechnung verkauft; LUNA zeigt aktive und
auslaufende Listungen und erinnert an App-Eintrag und Verlaengerung. **Warum so:** Die Listung wird aus der Rechnung abgeleitet
statt doppelt gespeichert -- eine Quelle, Storno wirkt sofort, nichts kann auseinanderlaufen. LUNA schreibt nicht in die App
(Nicht-Scope, eigenes Projekt), deshalb ein To-do fuer den Betreiber statt einer Schnittstelle. Kneipen-Formate stehen im
gemeinsamen Katalog, sind in der Marken-Preisliste aber nicht vorausgewaehlt. **Offen (CEO):** Preise im Live-Katalog
(Monat laut Plan 10 EUR, Saisonpaket offen) -- Preise sind CEO-Entscheidung, LUNA legt sie nicht selbst an.

### 2026-11-15 — Posting-Rhythmus Soll/Ist (MONETARISIERUNG M4)

**Was:** Soll je Plattform und Format als Spanne je Woche, Ist automatisch (Instagram, LUNA-Reels auf Facebook) oder von Hand,
Hinweis im Morgen-Briefing. **Warum so:** Startwerte aus dem Skill `kanal-wachstum`, aber jederzeit aenderbar; eine Aenderung gilt
ab der laufenden Woche, damit alte Wochen nicht nachtraeglich rot oder gruen werden. Instagram-Beitraege werden in Berliner Zeit
gezaehlt (Meta liefert UTC -- ein Post am Sonntag 23:30 gehoert sonst in die falsche Woche) und nur fuer Wochen, die die
Medienliste vollstaendig abdeckt. Facebook zaehlt ohne eingetragenen Wert nur die Reels der Pipeline und zeigt sie als
„mindestens“, weil von Hand gepostete Beitraege unbekannt sind. Briefing-Hinweise nur, wo das Ist sicher bekannt ist: Tempo-Hinweis
nur fuer automatisch gezaehlte Formate, Rueckblick dienstags (nach dem Eintragen am Montag). Kein Raten bei fehlenden Werten.
**Verworfen:** Stories zaehlen (Meta liefert nur die letzten 24 Stunden), neuer Facebook-Zugang (siehe M3, CISO).

### 2026-11-14 — Reichweiten je Plattform (MONETARISIERUNG M3)

**Was:** Follower und Wochenwerte je Plattform mit Verlauf; Instagram automatisch, Facebook/TikTok/YouTube per CSV-Export oder
von Hand. **Warum so:** Der vorhandene Social-Store fuehrt nur Instagram-Monatswerte; fuer den Plan braucht es alle
Plattformen woechentlich, deshalb ein eigener, gesicherter Speicher. Reichweite ist eine Anzahl verschiedener Personen und
laesst sich aus Tageswerten nicht addieren -- falsche Wochenzahlen waeren schlimmer als eine Luecke. Exporte unterscheiden sich
je Plattform und aendern sich; daher Vorschau mit sichtbarer, aenderbarer Spaltenzuordnung statt fester Parser.
**Zurueckgestellt:** Facebook-Seiten-Insights ueber die Meta-Schnittstelle -- braucht einen neuen Seiten-Zugang
(`read_insights`, `pages_read_engagement`) und damit eine CISO-Freigabe (AGENTS.md 5.7); Screenshot-Auslesen (Bilder gingen an ein
Sprachmodell).

### 2026-11-14 — Wiederkehrende To-dos und Datenlieferungen (MONETARISIERUNG M6)

**Was:** To-dos koennen sich woechentlich, monatlich, quartalsweise oder jaehrlich wiederholen; beim Erledigen entsteht genau
ein Nachfolger. **Warum so:** Ein Nachfolger erst beim Erledigen haelt die Liste kurz (keine zwoelf Monats-To-dos im Voraus),
verpasste Termine werden uebersprungen statt nachgeholt, und die Serie bleibt ueber `serie` nachvollziehbar. Vorlagen werden
nicht automatisch angelegt, weil der CEO entscheidet, welche Lieferungen er wirklich leisten will. Der Teilzeit-Antrag kommt
automatisch, weil die 3-Monats-Frist sonst leicht verpasst wird. **Revidiert:** Nicht-Scope „Wiederholung“ aus
`TODOS_ROADMAP.md` (2026-10-27) -- jetzt umgesetzt.

### 2026-11-14 — Teilrechnung mit spaeter abgerechneter Position (CEO)

**Was:** Eine Rechnungsposition kann „spaeter abrechnen am“ bekommen; die Rechnung heisst dann Teilrechnung, die Position
steht ohne Betrag mit dem Hinweis „Wird am … gesondert abgerechnet (…).“ auf dem PDF (Wortlaut CEO). Den Rest rechnet genau
eine Folgerechnung zur Teilrechnung ab. **Warum so:** Jede Rechnung bleibt vollstaendig und eigenstaendig, der Kunde kann den
festen Teil sofort zahlen, der Bezug Angebot -> Auftrag -> Teilrechnung -> Folgerechnung bleibt lueckenlos, und die beiden
Belege koennen verschiedenen Saeulen zugeordnet werden (z. B. S1 Kooperation und S4 Affiliate). **Verworfen:** Position aus
der Rechnung loeschen und spaeter neu anlegen (keine Verbindung, keine Erinnerung); Vorkasse-Modell (Abschlag auf die
Gesamtsumme, nicht je Position).

### 2026-11-14 — Plan, Gates und Ampel in LUNA-OS (MONETARISIERUNG M2)

**Was:** Der Plan (Netto-Bedarf, Ersatzbedarf E, Netto-Luecke L je Person; Annahmen; Gates mit Saeulenzielen, Regeln und
Kriterien) liegt als Ereignis `plan_gespeichert` in der Kette, jede Fassung bleibt als Verlauf. **Warum so:** Das Repo ist
oeffentlich, deshalb stehen keine Planzahlen im Code; die Vorlage aus Entwurf 0.4 liegt vertraulich in `strategie/` und wird
nur nach CEO-Go eingespielt. Regeln zaehlen nur abgeschlossene Monate (ein halber Monat wuerde Gates verfaelschen); der
Schnitt wird ungerundet verglichen. Schwellen duerfen Formeln wie `2*L_nils` sein, damit eine geaenderte Netto-Luecke alle
Gates mitzieht. **Zurueckgestellt:** automatische Pruefung der Anteils-Kriterien (groesste Saeule, Plattform-Anteil,
wiederkehrend) und Fixkosten je Gate -- vorerst Kriterien zum Abhaken bzw. ein Fixkosten-Wert.

### 2026-11-14 — Erloes-Saeulen in LUNA-OS (MONETARISIERUNG M1)

**Was:** Jede Einnahme, Ausgabe und Projektzeit kann einer Saeule zugeordnet werden (S1 Kooperationen, S2a-d Plattformen,
S3a/b Fan-App, S4 Affiliates, S5 Merch, S6 Auftragsproduktion). **Warum so:** Ein eigenes Ereignis statt eines Felds in
Rechnung/Beleg laesst festgeschriebene Belege unberuehrt und ist jederzeit umkehrbar. Vorschlaege per Regel sparen Klicks,
zaehlen aber erst nach Bestaetigung; bei Mehrdeutigkeit (z. B. „Reel-Produktion“ und „Story“ in einer Rechnung) gibt es
bewusst keinen Vorschlag. Plattform-Regeln greifen bei eigenen Rechnungen nur ueber die Gegenpartei („Facebook-Reel“ fuer
einen Kunden ist keine Facebook-Auszahlung). Die Zeiterfassung verlangt einen Auftrag; Arbeit fuer eigene Kanaele wird
deshalb als Monats-Schaetzung je Person erfasst. **Verworfen:** Saeule als Pflichtfeld beim Festschreiben (aendert den
Rechnungsablauf, eigene Etappe falls gewuenscht).

### 2026-09-25 — Nachtrag: Entscheidungen 2026-06-25 bis 2026-09-25

**Was:** Das Register fuehrte bisher nur externe Tools/Ideen; eigene Entscheidungen standen verstreut in
Changelog, Roadmaps und Uebergaben. Ab jetzt gehoeren beide hierher (`AGENTS.md` 6). Die Index-Zeilen oben mit
Datum 2026-06-25 bis 2026-09-25 wurden aus den Quellen nachgetragen; die Begruendungen stehen dort wie folgt:

- **Palmier Pro (VERWORFEN, 2026-06-27):** macOS-GUI-Editor, interaktiv, generiert nur neue Videos, keine
  Batch-Automatik — passt nicht zur Cutter-Pipeline. (`projekt_changelog.md`, `ROADMAP.md` Phase 15)
- **Root-Bypass (VERWORFEN, 2026-06-26):** `IS_SANDBOX=1` haette autonome Code-Ausfuehrung als root
  freigeschaltet; stattdessen Non-root-Container. (Changelog)
- **Sonnet 5 (BESCHLOSSEN, 2026-06-30):** „nahezu Opus-Qualitaet, guenstiger als Opus 4.8"; Routing bleibt
  Haiku (kostenbewusst). (Changelog, `ca56937`)
- **EIN System = LUNA-OS (BESCHLOSSEN, 2026-07-02):** eine Codebasis, LUNA als Gehirn und Gesicht; HCC
  stillgelegt, Supabase primaer mit NAS-Fallback. (`HCC_INTEGRATION_ROADMAP.md`, `docs/HCC_K6_STILLLEGUNG.md`)
- **Instagram/Meta (ZURUECKGESTELLT -> abgehakt, 2026-07-03/04):** CEO: „zu kompliziert"; nicht proaktiv
  wieder vorschlagen. Das App-Review wurde am 2026-07-06 dennoch eingereicht; Ergebnis offen.
- **Modell-Guthaben (ZURUECKGESTELLT, 2026-07-08):** „kein Blocker"; ein lokales LLM ohne Cloud-Guthaben und
  Rate-Limit soll es spaeter loesen (M6).
- **MACO470 Windows + WSL2 (REVIDIERT, 2026-07-14):** CEO behaelt einen Windows-Rechner, kein USB-Stick
  noetig; WSL2 statt Hyper-V wegen dynamischem RAM (32 GB verloetet). (`docs/maco470-roadmap.md`)
- **E6 CIFS (REVIDIERT, 2026-08-12):** Windows-Anmeldespeicher + drvfs funktioniert ueber SSH nicht.
- **Geraete-Grundsatz (BESCHLOSSEN, 2026-08-17):** MacBook = Entwicklung; NAS + MACO470 = 24/7-Betrieb.
- **Zugaenge MACO470 (BESCHLOSSEN, 2026-09-24):** Deploy-Key statt Token — „nur dieses eine Repo, kein
  Geheimnis geht durch fremde Hand"; NAS-Key per `from="192.168.178.184"` gebunden (Least Privilege).
- **MACO470 = Werkbank (BESCHLOSSEN, 2026-09-25):** CEO: „Ich will Luna nicht mehr am MacBook
  weiterentwickeln." Backup laeuft dort (systemd 03:20), weil es nicht davon abhaengen darf, ob der Mac laeuft;
  Mac-Backup bleibt als unabhaengige Zweitkopie (Abschalten = CEO-Wahl); Mac-Watcher abgeschaltet.
- **E3 fuer den MACO470 (REVIDIERT, 2026-09-25):** CEO: „der darf auf dem MACO ruhig CEO-Konto sein" — volle
  `.env`, Worker pollt als `ceo`, Konto `maco470-worker` ruht. Der urspruengliche E3-Eintrag (eigene
  Least-Privilege-Konten) bleibt als Historie stehen.
- **Phase 17 als Windows-Umbau (BESCHLOSSEN, 2026-09-25):** LUNA wird nicht mehr am MacBook entwickelt; der
  macOS-MVP laeuft auf dem MACO470 nicht (dort 4 Tests uebersprungen). CEO: „umbauen" statt „einstellen".
  Offen/zurueckgestellt: Sprachkanal auf dem MACO470, Tray-Oberflaeche. (`ROADMAP.md` Phase 17)
- **Doku-Standards (BESCHLOSSEN, 2026-09-25):** Pruefung ergab: Changelog vorhanden, Register nur fuer externe
  Ideen und seit 2026-07-14 ohne Nachtrag, kein Roadmap-Playbook, keine Fehler-Doku, keine Datenfluss-Doku.
  CEO-Auftrag: alles umsetzen; Roadmap-Workflow nach CEO-Vorlage, an dieses Repo angepasst.

**Offen zur Klaerung:** Welches Modell die DM-Analyse (Collab-Radar) nutzt — der Index fuehrt die Wahl als
CEO-Tor, das Gedaechtnis nennt Haiku (`IG_ANALYSE_MODELL`). Beim naechsten Anfassen verifizieren und eintragen.

**Quelle:** `projekt_changelog.md`, `ROADMAP.md`, `docs/maco470-roadmap.md`, Uebergaben 2026-07-03 bis 2026-09-24.

### 2026-07-09 — Echtes Trading: welchen Broker anbinden? (CEO-Frage)

**Was:** Bewertung, welches echte Konto fuer Trading (Aktien/ETF/Krypto) anzubinden waere. Entscheidender Faktor
= **offene Handels-API**.

**Optionen durch unsere Brille:**
- **Trade Republic / Scalable / comdirect / ING / DKB:** keine offizielle Retail-Handels-API -> fuer
  programmatische Ausfuehrung ungeeignet (aber: dt. Broker machen Abgeltungssteuer automatisch).
- **Interactive Brokers (IBKR):** einziger ernsthafter, fuer DE-Privatanleger offener API-Broker fuer
  Aktien/ETF (EU-reguliert, IBIE Irland). Nachteil: komplexer, **Steuer selbst** (kein Abzug -> Steuerberater).
  Dt. Reseller CapTrader/LYNX = gleiche API + dt. Support.
- **Alpaca (Live):** technisch fast Null-Aufwand (identische API zu unserem Paper), aber Live-Konto fuer
  DE-Privatpersonen vermutlich nicht oeffenbar -- muesste verifiziert werden.
- **Krypto:** Kraken / Bitpanda / Coinbase (EU-reguliert, gute APIs). Bitpanda am DE-retail-freundlichsten
  (inkl. Steuerreport). Binance regulatorisch in EU heikel.

**Entscheidung (CEO 2026-07-09):** **ZURUECKGESTELLT** -- Modell „**LUNA beraet, ich handle selbst**".
Kein Broker-API-Anschluss vorerst; der CEO handelt in seinem eigenen Broker, LUNA trackt + beraet ueber das
**manuelle Transaktions-Ledger** (echtes Depot). Passt zum Prinzip „Vertrauen vor Geld". Eine spaetere
API-Ausfuehrung bleibt moeglich (Adapter-Architektur `investment/broker.py`, GATE D) und ist **CEO-Tor**
(Geld/Zugang/Steuer; CFO-Kostenvoranschlag + CISO-Policy + Steuerberater).

**Quelle:** interne Bewertung (Broker-API-Landschaft DE/EU, Stand 2026-07; ggf. vor Anbindung frisch verifizieren).

### 2026-07-04 — safishamsi/graphify (CEO-Frage: hilft uns das?)

**Was:** Python/MIT-Dev-Tool (CLI + MCP-Server + IDE-Skill), das Codebasis/Docs/Medien in einen abfragbaren
**Knowledge-Graph** verwandelt, damit **KI-Coding-Assistenten** ein Projekt semantisch verstehen (Tree-sitter-
AST + LLM-Backends + Community-Detection/Leiden; optional Neo4j/Postgres). Aktiv (v0.9.5, Juli 2026).

**Bewertung durch unsere Brille:** Zielt auf **Code-Verstaendnis fuer Coding-Assistenten** -- **nicht** auf
unser Geschaeft (Content/Reels/CRM/Social/Abteilungen). Einzige plausible Nische: unsere wachsende LUNA-
Codebasis als Architektur-Graph (Dev-Hilfe / besserer Kontext fuer Execution/Self-Dev). Aber: Claude Code
navigiert die Codebasis bereits via grep/read; das Tool ist **schwer** (Tree-sitter/uv/optional Neo4j) und
**token-kostend** (LLM-Analyse) -> gegen „dependency-arm/token-frugal/local-first"; MCP/Import waere zudem
Security-Gate + CEO-Tor.

**Entscheidung:** **REFERENZ / OPTIONAL** -- **kein Laufzeit-Einbau in LUNA**. Falls je noetig: **gelegentlich
als CLI** (`graphify extract`) fuer eine einmalige Codebasis-/Architektur-Uebersicht. Aktuell **kein Bedarf**.

**Re-Check 2026-07-09 (CEO-Nachfrage, dasselbe Tool bestaetigt):** Bewertung gilt **unveraendert**. Kein neuer
Bedarf entstanden -- LUNA-Codebasis ist mit ~210 Python-Dateien / ~27k Zeilen (fast alles `orchestrator/`)
mittelgross und per grep/read gut navigierbar; die plausiblen Abnehmer (Execution, Self-Dev, LUNA-Gehirn)
sind gerade inaktiv/blockiert. Fuer eine einmalige Architektur-/Abhaengigkeitsuebersicht ist das leichte
Bordmittel `core/visualisierung.py` (SVG-Graph) vorzuziehen. **Bleibt REFERENZ / OPTIONAL, kein Einbau.**

**Quelle:** github.com/safishamsi/graphify (README).

### 2026-07-04 — UB-Recherche: MBB-Beratungsframeworks (CEO-Auftrag „richtig wertvoll machen")

**Kontext:** Unternehmensberater (Agent 01) soll deutlich wertvoller werden. Ist-Stand: konsultierbar (starker
Pfad Sonnet 5/high), Innovations-Pipeline (`innovation_scouting`), Self-Dev-Ideengeber, Routing -- aber ohne
feste Methodik.

**Befund (Top-Frameworks McKinsey/BCG/Bain):**
- **Problemloesen:** MECE, Issue Trees, hypothesengetrieben, 7-Schritte-Prozess. **Kommunikation:** Pyramid
  Principle (Antwort zuerst). **Strategie:** SWOT, Porter's Five Forces, BCG-Matrix, Ansoff, Business Model
  Canvas, Wertkette.

**Entscheidung:** **TEILWEISE UEBERNEHMEN -- Prinzipien, nicht Ballast** (keine Interview-Framework-Sammlung
1:1). 3 Skills gebaut: `strukturiertes-problemloesen` (MECE/Issue-Tree/Hypothesen/7-Schritte + Pyramid-Output),
`strategie-framework-toolkit` (das *richtige* Framework waehlen, 1-2 statt alle), `effizienz-prozess-review`
(Engpass-/Prozessanalyse des Agenten-Unternehmens mit Impact/Aufwand). Lokal, kein CEO-Tor; Entscheidung
bleibt CEO.

**Quellen:** StrategyU / High Bridge / Slideworks / Hacking-the-Case (MBB-Frameworks + 7-Schritte-Prozess).

### 2026-07-04 — CDO-Recherche: Datenqualitaets-Dimensionen + North-Star/Vanity (CEO-Auftrag)

**Kontext:** CDO-Ausbau -- online nach nuetzlichen Daten-/KPI-Frameworks gesucht.

**Befund:**
- **6 Datenqualitaets-Dimensionen** (Wang/Strong 1996): Genauigkeit, Vollstaendigkeit, Konsistenz,
  Aktualitaet, Gueltigkeit, Eindeutigkeit -- Standard-Raster zur Pruefung, bevor Zahlen weitergegeben werden.
- **North-Star-Metrik + actionable vs. vanity:** eine Leitmetrik (beantwortet „So what?"), wenige actionable
  KPIs (Engagement-Rate, Conversion, CAC/CLV, Umsatz/wiederkehrend), Vanity (Follower/Likes/Views) nur als
  Kontext. **Vanity-Test:** „steigt die Zahl auch, wenn's schlechter wird?" -> dann Vanity.

**Entscheidung:** **UEBERNEHMEN in CDO-Skills** (lokal): `skills/cdo/datenqualitaet-pruefen` (6-Dim-Raster
-> Ampel) und `skills/cdo/kennzahlen-definieren` (North Star + actionable, Vanity kennzeichnen). North-Star-
Wahl = CEO-Bestaetigung; CDO liefert Grundlage, keinen Beschluss; PII -> CISO/DSGVO.

**Quellen:** iceDQ / IBM / Collibra / dbt (Datenqualitaets-Dimensionen); Neal Schaffer / Amplitude / Mixpanel
(North-Star-/Vanity-Metriken).

### 2026-07-04 — CBO-Recherche: Brand-Voice-Framework + Markenkonsistenz (CEO-Auftrag)

**Kontext:** CBO-Ausbau -- online nach nuetzlichen Marken-Frameworks gesucht.

**Befund:**
- **Tonalitaet -- 4 Dimensionen** (Nielsen Norman): Humorvoll↔Ernst, Locker↔Foermlich, Respektvoll↔Frech,
  Enthusiastisch↔Sachlich -- als **Prozente** verorten (nimmt das Raten raus, konsistent ueber Kanaele).
- **Markenkonsistenz** zahlt messbar (Vertrauen; Umsatz-Uplift bis ~33% in Studien); haeufiger Fehler: alles
  gleichzeitig aendern statt schrittweise. Brand-Voice-Chart ist 2026 auch **Prompt-Grundlage** (Agenten).

**Entscheidung:** **UEBERNEHMEN in CBO-Skills** (lokal): `skills/cbo/markenstimme` (4-Dim-Verortung +
Do/Don't + Anwendung als Prompt) und `skills/cbo/markenkonformitaet-pruefen` (Review-Raster -> Ampel +
Nachbesserung). Konkrete Marken-Verortung = CEO/CBO-Bestaetigung; Veroeffentlichung = CEO-Tor.

**Quellen:** Nielsen Norman Group (Tone-Dimensionen), InfluenceFlow / Bigeye / Inkbot (Brand-Voice-Guides 2026).

### 2026-07-04 — CRO-Recherche: Creator-Monetarisierung + Pricing-Benchmarks (CEO-Auftrag)

**Kontext:** Beim CRO-Ausbau nach online Nuetzlichem fuer die Abteilung gesucht.

**Befund (Benchmarks 2026):**
- **Sponsored-Post-Preise je Tier:** Nano (<10k) ~100-500 USD; **Micro (10k-100k) ~500-5.000 USD**; Mid
  (100k-1M) ~5.000-25.000 USD je Feed-Post. Faustregel-Startwert ~10 USD/1.000 Follower, dann anpassen.
- **Preis-Treiber:** Engagement (>5% -> +40-60%), Format (Reel 1,5-3x Feed, Story guenstiger), Publikum
  (DACH/westlich +20-40%).
- **Umsatz-Mix/Trend:** Brand-Deals dominant (~69-82%), aber Verschiebung zu **owned + wiederkehrend**
  (digitale Produkte ~67% der monetarisierenden Creator, Abos/Memberships, Affiliate, UGC-Lizenzierung).
  Diversifizierung senkt Volatilitaet.

**Entscheidung:** **UEBERNEHMEN in CRO-Skills** (lokal, kein externes Tool/Kosten): Benchmarks als *Referenz*
in `skills/cro/pricing-struktur` (verbindlicher Preis bleibt CEO-Entscheidung); neuer Skill
`skills/cro/umsatz-diversifizierung` fuer den Einnahmen-Mix. Keine Fixpreise erfunden -- alles Entwurf/
Referenz, Geld/Recht = CEO-Tor.

**Quellen:** Influencer Marketing Hub, Later, Shopify, Hootsuite (Influencer-Rates 2026); Circle / Influencer
Marketing Factory (Creator-Economy-Statistiken 2026).

### 2026-07-03 — Repo-Recherche „GitHub-Bausteine fuer LUNA-OS" (CEO-Report)

**Kontext:** CEO lieferte einen Recherche-Report (24 Repos, 9 Kategorien) und fragte, was/wie/warum wir
davon uebernehmen. Bewertung durch unsere Brille: **das meiste haben wir bereits selbst gebaut** (Report ist
greenfield gedacht). Nur wenige Teile sind echt additiv.

**Bereits vorhanden -> VALIDIERT (nichts zu tun):** Orchestrierung/Supervisor (Claude Agent SDK + governance/
orchestrierung.md), Second Brain + Trajektorien (Phase 26, BM25), Voice (Pipecat), Telegram-Bot, Cutter
(ffmpeg + whisper.cpp/faster-whisper + Gemini), CIO-Advisory + Risk-Checker, Instagram via offizielle
Graph-API. LangGraph-Frameworks (langgraph-supervisor) wuerden unseren SDK-Kern neu schreiben -> **VERWORFEN**.

**Echt additiv (2 Kandidaten, prinzipien-konform):**
1. **CFO Token-/Kosten-Erfassung je Agent** (Idee, nicht das Tool). Fuellt unsere bekannte Luecke „Finance
   Stufe 2.5" (Subagenten liefern keine Tokenzahl). Umsetzung **home-grown**: `usage`-Feld der Anthropic/
   OpenAI-Antworten im `model_router` je Agent in den `KostenStore` schreiben -- dependency-frei, local.
   **langfuse** = maechtige Alternative (self-hosted Trace-UI, Kosten je Session), aber **schwer** (TS/
   ClickHouse-Docker-Stack auf der schwachen NAS) -> nur wenn wir echte Trace-UI wollen. `ccusage` misst die
   Claude-*Code*-Kosten des CEO, nicht LUNAs Laufzeit -> marginal. `agentops` = SaaS-Ausleitung -> gegen
   unser Prinzip. **Entscheidung: Idee UEBERNEHMEN (home-grown), langfuse = SPAETER/OPTIONAL.**
2. **Cutter lokal intelligenter** (Backlog „Cutter intelligenter machen"). **PySceneDetect** (BSD, Python,
   CPU) = Szenen-/Highlight-Erkennung fuer bessere Ausschnitt-/Segmentwahl; Stille-Trimmen via unser
   vorhandenes **ffmpeg silencedetect** (statt Dependency **auto-editor**). Alles lokal/gratis, passt zum
   Stil-Profil-Backlog. **Entscheidung/Umsetzung (2026-07-03): UMGESETZT via ffmpeg** (`select='gt(scene,..)'`,
   `ffmpeg_ops.szenen_zeiten`) statt der PySceneDetect-Lib -- „technisch besser fuer uns": kein OpenCV, gleiche
   Umgebung, ausreichend fuer B-Roll-Ausschnittwahl (Lib selbst VERWORFEN wegen OpenCV-Dep). Szenenbewusster
   B-Roll-Start live, Default AN, abschaltbar (`CUTTER_SZENEN=0` / `--ohne-szenen`); lokal auf Mac verifiziert.

**Bewusst ABGELEHNT / schon entschieden:**
- **mem0 (+Supabase pgvector)** — Report-Top-Pick, aber **Konflikt mit Phase 26**: wir haben Vektor-Recall
  bewusst zugunsten dependency-freiem BM25 zurueckgestellt (token-frugal, keine Ausleitung, Zero-LLM-Writes;
  MemPalace VALIDIERT unseren Ansatz). mem0 macht LLM-Writes (Token-Kosten) + Vektor-DB-/Embedding-Abhaengigkeit.
  **SPAETER** -- erst wenn Volumen waechst und semantischer Recall wirklich noetig wird (= die geparkte
  Phase-26-Vektor-Option).
- **Instagram Private-API** (instagrapi, trypeggy/instagram_dm_mcp) — **VERWORFEN** (ToS-/Sperr-Risiko; wir
  nutzen korrekt die offizielle Graph-API, wie der Report selbst empfiehlt).
- **moviepy** (unterbesetzt), **captacity** (ungewartet) — **VERWORFEN** (wir nutzen ffmpeg direkt).
- **father-bot/livekit/langgraph** etc. — **VERWORFEN** (wuerden vorhandene, integrierte Bausteine ersetzen).

**Referenz/Watchlist (kein Import):** `punkpeye/awesome-mcp-servers` + `best-of-mcp-servers` als Tool-
Discovery-Quelle; `ai-hedge-fund`/`TradingAgents` als Investment-Muster (LangGraph -> nur Ideen); `sec-edgar-mcp`
(Form-4-Insider) als moegliches spaeteres Daten-Tool fuer den Insider/CIO -- **jeder** MCP-/Fremd-Import
zuerst durch das Security-Gate (Phase 22/24) + CEO-Tor.

**Quelle:** CEO-Report `compass_artifact_...md` (Downloads), Juli 2026.

### 2026-07-03 — NVIDIA Nemotron 3 Ultra als Modell fuer LUNA (CEO-Frage)

**Kontext:** CEO fragte, ob wir NVIDIA Nemotron 3 Ultra nutzen koennen.

**Befund:**
- **Was:** 550B-Mixture-of-Experts (55B aktiv), Hybrid Mamba-2/Transformer, **1M-Kontext**, **offene Gewichte**
  (NVIDIA Open Model License, kommerzielle Nutzung erlaubt). Auf „Long-running Agents" ausgerichtet, ~300 Tok/s.
- **Verfuegbar** ueber HuggingFace, **OpenRouter**, ModelScope, **NVIDIA NIM / build.nvidia.com**, Perplexity.
  OpenRouter-Preis **$0.50 Input / $2.20 Output pro 1M**; zusaetzlich eine **kostenlose** OpenRouter-Variante.
- **Integration:** **Trivial** -- unser `model_router.py` unterstuetzt beliebige **OpenAI-kompatible** Fallbacks
  (`{name,key,base_url,model}`). build.nvidia.com und OpenRouter sind OpenAI-kompatibel -> als zusaetzlicher
  Fallback in Minuten einbindbar, KEIN Umbau. **Self-Hosting der 550B-Gewichte scheidet auf unserer Hardware
  aus** (NAS ohne GPU, Mac zu klein) -> nur der API-Weg ist realistisch.
- **Bedarf:** Wir haben bereits einen funktionierenden Multi-Provider-Fallback (Anthropic primaer + Gemini +
  OpenAI). Nemotron waere ein **zusaetzlicher** Fallback / Kosten-Experiment, **kein** Lueckenfueller.
- **Risiken:** Qualitaet fuer UNSERE Agenten unbewiesen (laut Analysten Top-US-Open-Model, aber hinter den
  geschlossenen Frontier-Modellen); **Datenschutz** der Free-Endpoints pruefen (Free-Tiers loggen/trainieren
  oft); ein weiterer Key/Provider zu verwalten.

**Entscheidung:** **SPAETER/OPTIONAL.** Technisch problemlos nutzbar (OpenAI-kompatibler Fallback via
build.nvidia.com/OpenRouter), aber **kein akuter Bedarf**. Sinnvollster Einsatz: **zusaetzlicher, guenstiger
Fallback-Provider** (nicht als Primaer-Ersatz fuer Claude). Einbindung = **CEO-Tor** (neuer Provider/Modell)
+ kurzer CFO-Blick; noch **kein** Code geaendert.

**Quellen:** developer.nvidia.com/blog (Nemotron 3 Ultra), artificialanalysis.ai (Launch), openrouter.ai/nvidia/
nemotron-3-ultra-550b-a55b (Preise + :free-Variante), vllm.ai (Day-0-Support).

### 2026-07-03 — Gemini „Omni" (Video-Verstaendnis) fuer den Cutter (CEO-Wunsch, Prio zeitnah)

**Kontext:** CEO fragte, ob Googles multimodales „Omni"-Modell den Cutter (Phase 15) verbessert (Szenen-/
Highlight-Verstaendnis, bessere Reihenfolge, „bester Ausschnitt", Untertitel).

**Befund:**
- **Kein Produkt namens „Gemini Omni".** Gemeint sind die **multimodalen Gemini-Modelle mit Video-Input**
  (Files-API: Clip hochladen, Modell verarbeitet Frames @1 fps + Audio).
- **Ist-Zustand Cutter:** nutzt `gemini-2.5-flash` **nur mit Text** (Transkript + Dateiname) fuer die
  Reihenfolge -- es **sieht die Clips nicht**. Transkription laeuft lokal (whisper.cpp). Video verlaesst den
  Mac heute NICHT (nur kurze Transkript-Schnipsel gehen an Google, Free-Tier).
- **Kosten (CFO-Voranschlag):** Video = **258 Token/s** (+ Audio ~32/s). Typischer Lauf ~3-5 Min Rohmaterial
  ~= 60-90k Input-Token. Mit **Gemini 2.5 Flash-Lite** ($0.10/1M) ~**<1 Cent/Lauf**, mit 2.5 Flash ($0.30/1M)
  ~2-3 Cent/Lauf. 30 Laeufe/Monat < 1 USD. **Kein Kostenblocker.**
- **Datenschutz (Kernpunkt):** **Free-Tier -> Daten werden fuers Training genutzt.** **Paid-Tier -> NICHT.**
  Fuer echtes Video-Verstaendnis muessten die Rohclips zu Google -> nur auf **Paid-Tier** (Billing an)
  datenschutz-vertretbar. Heute ist die Pipeline fast vollstaendig lokal.
- **Mehrwert:** echtes visuelles Highlight-/Best-Cut-/Hook-Verstaendnis (heute „blind" auf Basis des
  Transkripts). Nutzen v. a. bei **visuellem** Material (B-Roll/Action/Szenerie); bei reinem Talking-Head
  gering. Nachteil: harte Google-/Netz-Abhaengigkeit, Upload-Latenz, Datenschutz-Verschiebung.

**Entscheidung:** **OPT-IN-PILOT GEBAUT** (CEO-freigegeben 2026-07-03). `cutter/gemini_video.py` +
`--video-ki`/`CUTTER_VIDEO_KI=1` (Default AUS, Paid-Tier `gemini-2.5-flash-lite`, Fallback Text->Dateiname,
Bericht-Feld `reihenfolge`). **Aktivieren bleibt CEO-Tor** (Clips zu Google, Billing an) -- der Code ist
inert, bis der CEO das Flag setzt + einen Paid-Key hinterlegt. A/B-Vergleich gegen die Text-Reihenfolge moeglich.

**Quellen:** ai.google.dev/gemini-api/docs/pricing (258 Token/s Video; Flash-Lite $0.10 / Flash $0.30 pro 1M;
Free-Tier „used to improve products" = ja, Paid = nein).

### 2026-07-03 — Recherche „Agent-Oekosystem" (CEO-Auftrag)

**Kontext:** CEO bat um Pruefung, ob wir aus mehreren extern kursierenden Agenten-Projekten etwas 1:1 lernen
oder uebernehmen koennen. Ergebnis floss in `ROADMAP.md` (Phasen 22-26). Quellen unten.

- **NVIDIA SkillSpector — UEBERNEHMEN (Muster/Regeln).**
  *Was:* Python+LangGraph Security-Scanner fuer Agent-Skills; 68 Muster in 17 Kategorien (Prompt-Injection,
  Anti-Refusal, Data-Exfiltration, Privilege-Escalation, Supply-Chain via OSV.dev, Excessive-Agency,
  Memory-Poisoning, Rogue-Agent, AST-Checks `exec/eval/subprocess/os.system`, Taint-Tracking, YARA,
  MCP-Least-Privilege); Risiko-Score 0-100, SARIF/JSON, Exit-Code-Gate; fuehrt Skills nie aus.
  *Begruendung:* Gleicher Stack wie unser `security_agent.py` (Python, regelbasiert) -> Regeln direkt nachbaubar;
  fuellt genau die Luecken von Phase 21 (heute nur Secret-Hygiene/Hardening/pip-audit). Klarster Volltreffer.
  *Ergebnis:* **Phase 22** (HOCH). Vorbehalt: Lizenz vor Code-Copy pruefen (Regel-Nachbau unproblematisch).

- **NVIDIA Skills — TEILWEISE (Format ja, Inhalt nein).**
  *Was:* Katalog signierter Skills; Format `SKILL.md` + `skill-card` (Metadaten) + Signatur + Eval-Set +
  `BENCHMARK.md`; offener „Agent Skills"-Standard.
  *Begruendung:* Inhalte sind NVIDIA-Produkt-spezifisch (CUDA/Jetson/Robotik) -> fuer unser Business nutzlos
  (**VERWORFEN**). Das **Format/Standard** ist aber wertvoll, um unsere ad-hoc-Charten (`agents/*.md`) zu
  modularisieren, versionieren und portabel/importierbar zu machen.
  *Ergebnis:* Format -> **Phase 24**.

- **NVIDIA OpenShell + NemoClaw — TEILWEISE / REFERENZ.**
  *Was:* OpenShell = Rust-Runtime, sichere Agenten-Sandbox mit deklarativer YAML-Policy (Dateisystem/Netzwerk/
  Prozess/Inference), Credentials nur als Env; „agents propose, humans approve". NemoClaw = Referenzstack fuer
  always-on-Agenten darin.
  *Begruendung:* Wir machen die Philosophie schon (Docker non-root, Env-Secrets, Antrag->Freigabe->Build). Was
  fehlt, ist eine **formale, deklarative Policy-Schicht**. Rust + schwergewichtig -> nicht als Drop-in, nur als
  **Blaupause** fuer die Execution/Computer-Use-Sicherheit.
  *Ergebnis:* **Phase 25** (an Phase 17 gekoppelt). Voll-Adoption **VERWORFEN**.

- **MemPalace — VALIDIERT / optional.**
  *Was:* Langzeit-Gedaechtnis nach Method-of-Loci; „Closets" (komprimierte Summaries) + „Drawers" (verbatim
  Logs); ~170-Token-Wake-up; Schreiben ohne LLM (deterministisch, offline); ChromaDB+SQLite; LangGraph.
  *Begruendung:* Bestaetigt unseren Ansatz stark: `MEMORY.md`-Index ~ „Closets", Fakt-Dateien/JSONL-Stores ~
  „Drawers", Zero-LLM-Writes machen wir auch. Kein akuter Handlungsbedarf. Optionaler Zugewinn nur bei starkem
  Wachstum: **semantischer (Vektor-)Recall**.
  *Ergebnis:* **Phase 26** (NIEDRIG/optional). Vorbehalt: Provenienz/Hype -> Substanz+Lizenz pruefen, eher
  Konzepte als Tool.

- **ruflo (`ruvnet/ruflo`) — VERWORFEN als Framework, TEILWEISE einzelne Ideen.**
  *Was:* TS-Meta-Harness; 100+ Agenten, Swarm-Topologien mit Raft/Byzantine-Consensus, Foederation ueber
  Maschinen/Orgs (mTLS/ed25519), Vektor-Memory, Selbstlernen aus Trajektorien (SONA), AIDefence
  (Injection-Block+PII), GOAP-Planer.
  *Begruendung:* Foederation/Byzantine-Consensus = massiver Overkill fuer ein Ein-CEO-Unternehmen; TS-Stack
  passt nicht. Zwei uebernehmbare Konzepte: **(1) Input-Filter fuer externe Inhalte** (Injection/PII) ->
  Phase 23; **(2) Trajektorien-Lernen** -> Phase 26.
  *Ergebnis:* Framework **VERWORFEN**; zwei Ideen -> Phase 23 / Phase 26.

- **agency-agents #525 („The Agency") — MINIMAL.**
  *Was:* Sammlung persona-/rollenbasierter Spezialisten-Agenten, „deliverable-focused", mit Erfolgsmetriken.
  Kein konkreter Code im Issue.
  *Begruendung:* Wir haben schon 14 Charten. Einziger uebernehmenswerter Gedanke: **staerkerer Deliverable-/
  Ergebnis-Fokus + Erfolgsmetriken je Charta**.
  *Ergebnis:* Metrik-Idee -> **Phase 24**. Sonst nichts.

- **VoltAgent/awesome-agent-skills — SPAETER.**
  *Was:* Kuratierte Sammlung 1000+ Claude-Code-kompatibler Skills.
  *Begruendung:* Potenziell nuetzliche Generik-Skills, aber Import = Supply-Chain-Risiko (Skills mit Skripten
  2,12x haeufiger verwundbar). Erst sinnvoll, wenn das **Security-Gate (Phase 22)** + Import-Pipeline
  (Phase 24) stehen.
  *Ergebnis:* **SPAETER**, gated -> Phase 24.

**Quellen:** github.com/nvidia/skillspector · github.com/nvidia/skills · github.com/nvidia/openshell ·
github.com/NVIDIA/NemoClaw · github.com/ruvnet/ruflo · github.com/msitarzewski/agency-agents/issues/525 ·
github.com/VoltAgent/awesome-agent-skills · MemPalace (analyticsvidhya.com/blog/2026/05/mempalace-explained,
recca0120.github.io/en/2026/04/08/mempalace-ai-memory-system).
