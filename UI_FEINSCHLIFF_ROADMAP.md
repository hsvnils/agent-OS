# Roadmap: LUNA-OS Feinschliff -- leere Flaechen und Asymmetrien (Rechner und iPhone)

- Status: abgeschlossen
- Stand: 2026-12-07
- Arbeitsbranch: `ai/plan-ui-feinschliff` (Plan); Umsetzung je Etappe auf eigenem Branch `ai/ui-feinschliff-f<n>`
- Basiscommit: `df497f0`
- Naechster Schritt: keiner -- abgeschlossen 2026-12-07 nach CEO-Sichtabnahme („Sichtabnahme passt“): F0-F7 live. Optionale Nacharbeit
  (nur auf Wunsch): die vier groessten ungleichen Reihen (Saeulen, EUeR, Investment-Watchlist, Reichweiten-Stories).
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur aktuellen Arbeit.
  Sie aktiviert keine Umsetzung automatisch.

## Anlass (CEO, 2026-12-07)

„Ich will, dass du dir alle Seiten im iPhone 17 Pro WebApp und auch im normalen Browser am Rechner anschaust und guckst, wo es
leere grosse weisse Bereiche gibt oder Asymmetrien. Dann dokumentiere diese und mache dir Gedanken, ob und wie man diese besser
darstellen kann.“

## Vorgehen (read-only, Belege)

- **80 Ansichten** je zweimal geprueft = 160 Pruefungen: 34 Seiten, 8 Bereichs-Uebersichten, 30 Reiter, 8 OFC-Unteransichten.
  Groessen: iPhone 17 Pro (402 px breit, Web-App im Glas-Stil) und Rechner (1440 px).
- **Echte Daten:** Alle 80 Datenquellen der Seiten nur lesend von der NAS geholt (blieben im Zwischenordner, nicht im Git);
  keine JS-Fehler in den 160 Pruefungen, die Seiten sind also so aufgebaut wie im Betrieb.
- **Messung je Seite** (Skript im Browser): Kachelreihen mit Luecke rechts, leere Hoehe in Kacheln (Inhalt endet weit vor dem
  Kachelende, weil der Nachbar hoeher ist), Inhalt deutlich schmaler als die Kachel, seitlicher Ueberlauf.
- **Sichtpruefung:** Bild jeder Ansicht in voller Laenge, beide Groessen, einzeln durchgesehen.
- Messergebnis Rechner: **29 Reihen mit Luecke** (25 Ansichten) und **35 Kacheln mit > 110 px leerer Hoehe** (16 Ansichten).
  iPhone: die Messung findet nichts (alles einspaltig) -- dort zeigen die Bilder die Probleme (siehe 2, 7, 8, 9).
- Kein seitlicher Ueberlauf mehr (BF-119 wirkt). Ausnahme siehe Befund 9 (Text laeuft in der Karte aus dem Bild).

## Befunde und Vorschlaege

Reihenfolge nach Wirkung. „Seiten“ nennt die gemessenen bzw. gesehenen Stellen.

### 1. Kennzahl-Reihen nur halb gefuellt (Rechner) -- haeufigstes Muster

- Kennzahl-Kacheln haben eine feste Breite von einem Viertel. Bei 2 oder 3 Kennzahlen bleibt rechts eine Luecke von 25-51 %,
  bei 5 steht die fuenfte allein in einer neuen Reihe.
- Seiten: Kunden (alle 7 Reiter, 51 % frei), Angebote (+ Alle, 25 %), Auftraege (51 %), Rechnungen (+ Alle, Entwuerfe: 3 oben,
  „Bezahlt 2026“ allein darunter, 76 % frei), Belege (+ Reiter, 25 %), Kneipen (51 %), Collab-CRM (51 %), Modell-Radar (25 %),
  Finanzen/Abos (25 %), Saeulen (25 %), OFC Saison („Von dir ausgelegt“ allein, 76 %), Hanserautisch-App („Offene Moderation“
  allein, 76 %), Finanzen („KI-Kosten“ allein, 67 %).
- **Vorschlag:** ein gemeinsamer Baustein „Kennzahl-Reihe“: die Kacheln teilen sich die volle Breite (2 -> je Haelfte,
  3 -> je Drittel, 4 -> je Viertel, 5 -> 3 + 2 bzw. 5 nebeneinander ab 1600 px). Eine Stelle im Code, alle Seiten profitieren.

### 2. iPhone: jede Kennzahl als eigene, fast leere Vollbreit-Kachel

- Auf dem iPhone steht jede Kennzahl untereinander (Zahl + eine Zeile, Rest der Breite leer); 3-4 Kennzahlen fuellen schon den
  ganzen ersten Bildschirm. Uneinheitlich: OFC und Hanserautisch-App zeigen bereits 2 Spalten, alle anderen 1.
- Seiten: Collab-CRM, Kneipen, Rechnungen, Belege, Radar, Angebote, Auftraege, Finanzen, Saeulen, Abos, Kunden, Investment,
  alle Bereichs-Uebersichten.
- **Vorschlag:** derselbe Baustein wie 1 zeigt auf dem iPhone **2 Spalten**; eine ungerade letzte Kennzahl geht ueber die volle
  Breite (statt halb allein links -- heute so bei OFC Saison und OFC HSV-Bewerbungen).

### 3. Seitenkacheln mit grosser Leerflaeche neben einem langen Nachbarn (Rechner)

- Kacheln einer Reihe werden auf die Hoehe der hoechsten gestreckt; kurze Kacheln haben dann unten viel Leere.
- Gemessen: Start -> „⏱ Zeit“ 533 von 675 px leer (neben Handlungsbedarf); Investment -> „Watchlist verwalten“ 492 px,
  „Vorschlaege“ und „Insider-Signale“ je 766 px (neben der Shortlist); Saeulen -> „Stunden ohne Auftrag“ 518 px; Einstellungen ->
  „Echtes Depot“ 509 px und „Paper-Depot“ 449 px (neben Benachrichtigungen); Finanzen/EUeR -> „So entsteht die Zahl“ 532 px;
  Preisliste -> „Preisliste erstellen“ 552 px; Anbieter -> „Recherche“ 316 px; Reichweiten -> „Stories & Einnahmen“ 356 px;
  Hanserautisch-App -> 5 Kacheln mit 135-302 px; Plan & Meilensteine -> „Ampel je Saeule“ 160 px; Lagebild -> 291 px;
  Jahresabschluss -> „Export“ 293 px; Start -> Monatsbudget/Trefferquote/Provider je 195 px (neben Compliance-Puls).
- **Vorschlag** (je Seite das Passende):
  - kurze Kacheln nicht strecken, sondern oben ausrichten und **in einer Seitenspalte stapeln** (z. B. Einstellungen: Echtes
    Depot + Paper-Depot untereinander neben Benachrichtigungen; Investment: Vorschlaege + Insider untereinander neben Shortlist);
  - **Start:** Zeit als schmale Leiste ueber dem Handlungsbedarf (eine Zeile mit Knopf), Handlungsbedarf volle Breite;
  - erklaerende Kacheln („So entsteht die Zahl“) als aufklappbaren Hinweis unter die Tabelle statt als halbe Spalte.

### 4. „Direkt zu“-Karten kleben links oder lassen Waisen (Bereichs-Uebersichten)

- Rechner: 1-3 Karten stehen links, der Rest der Reihe ist leer (Selbststaendigkeit, App, Investment, OFC, To-dos); bei 7 bzw.
  11 Karten bleibt eine bzw. fuenf in der letzten Reihe (Geschaeft 6+1, Social-Media 6+1, LUNA & System 6+5).
- iPhone: jede Karte volle Breite, bei LUNA & System 11 hohe Karten untereinander.
- **Vorschlag:** Karten auf die volle Breite verteilen und Reihen ausgleichen (7 -> 4 + 3, 11 -> 4 + 4 + 3); iPhone 2 Spalten,
  kompakter (Symbol + Name, Beschreibung kleiner).

### 5. Bereichs-Uebersichten mit fremden oder leeren Kennzahlen

- App, OFC und To-dos zeigen „Freigaben offen 6“ und „Telegram-Bot laeuft“ -- das sind Werte von LUNA & System, nicht des
  Bereichs (Rueckfall im Code fuer Bereiche ohne eigene Kennzahlen). Danach nur eine einzige „Direkt zu“-Karte.
- Gewichtung: Alle Knoepfe (Kopfzeile, Seitenmenue, Leiste unten, Startseiten-Karten) fuehren bei Bereichen mit nur einer Seite
  schon direkt auf diese Seite (`bereichZiel`); die leeren Uebersichten sind nur ueber eine direkte Adresse erreichbar.
  Betroffen im Alltag ist damit nur die Selbststaendigkeit-Uebersicht (3 Karten links, siehe 4).
- **Vorschlag:** Uebersichten fuer Ein-Seiten-Bereiche auf die Seite umleiten (falls doch aufgerufen); den Rueckfall auf die
  LUNA-Systemwerte nur noch fuer LUNA & System verwenden. Niedrige Prioritaet.

### 6. Lange Listen auf breitem Bildschirm (Rechner)

- Zeilen mit Name links und Knopf/Status ganz rechts, dazwischen 60-70 % leer: OFC Beitraege, Mitglieder, Zahlungseingaenge,
  Kasse; Kunden-Tabellen (Spalte „Ansprechpartner“ ganz rechts); Vertragswerk nutzt nur ~55 % der Breite;
  Team zeigt 2 Kacheln zu je einem Viertel (Seite zur Haelfte leer); Preisliste 2 schmale Spalten (Haelfte leer).
- **Vorschlag:** Listen ab ~1200 px **zweispaltig als Kartenraster** (Mitglieder, Beitraege, Eingaenge) bzw. Angaben aus der
  Unterzeile in eigene Spalten ziehen; Team, Preisliste und Vertragswerk auf volle Breite (Team: Formular 1/3, Liste 2/3).

### 7. iPhone: Tabellen brechen oder schneiden ab

- Kunden (Firmenname ein Wort je Zeile, Ort abgeschnitten), Angebote, Auftraege, Rechnungen (Betrag und Status nicht sichtbar),
  Belege, Journal, Abos, EUeR-Tabelle fuer ELSTER, Modell-Radar (Preis abgeschnitten), Lieferanten (Hinweis-Pillen in 4 Zeilen).
- **Vorschlag:** unter 620 px jede Tabellenzeile als kleine Karte: oben Nummer + Status, darunter Firma, rechts der Betrag;
  ohne neue Daten, per CSS mit Spaltennamen je Zelle.

### 8. iPhone: feste Datums- und Statusspalten fressen die Breite

- OFC Eigene Zahlungen, Zahlungseingaenge, HSV-Bewerbungen, Kunden „Collab ohne Nummer“ („3 Legged Thing“ ein Wort je Zeile),
  Aktivitaet: linke Datumsspalte und rechte Statusspalte lassen dem Text ein Drittel der Breite.
- **Vorschlag:** auf dem iPhone Datum und Status als kleine Zeile ueber den Text, Text volle Breite.

### 9. Fehler nebenbei: AI-Inbox zeigt Zeichensalat (BF-120)

- Texte erscheinen mit rohen HTML-Codes (`&#x2014;`, `&#039;`, `&#x1f4d3;`); auf dem iPhone laeuft der Text rechts aus der Karte.
  Beleg: die Schnittstelle `/api/ai-inbox` liefert die Codes bereits so (276 Stellen); die Oberflaeche maskiert sie dann noch
  einmal. Ausserdem sind die Karten sehr ungleich hoch (fast leere Karte in voller Reihenhoehe).
- **Vorschlag:** Codes beim Einlesen in echte Zeichen umwandeln (einmalig auch fuer den Bestand), lange Woerter umbrechen,
  Text auf 6 Zeilen kuerzen mit „mehr“.

### 10. Kartenraster mit sehr unterschiedlich hohen Karten

- Content (Trends, Ideen-Labor, Drafts), AI-Inbox, Freigaben: die Reihe ist so hoch wie die laengste Karte, kurze Karten haben
  grosse Leerflaechen.
- **Vorschlag:** Mauerwerk-Anordnung (Karten fliessen spaltenweise, keine Reihenhoehe) oder Karten oben ausrichten und lange Texte
  kuerzen (aufklappbar).

### 11. Leere Seiten und leere Zustaende

- Entwicklungs-Roadmap, System/Meldungen, Anlagen, System/Finanzen: ein kurzer Satz oben links, Rest der Seite leer.
- **Vorschlag:** einheitliche Hinweiskarte fuer leere Zustaende (Symbol, ein Satz, falls sinnvoll ein Knopf zur naechsten Aktion).
  Niedrige Prioritaet.

### 12. Kleinigkeiten

- iPhone: Organigramm (Agenten) und Gate-Leiter (Plan & Meilensteine) sind rechts abgeschnitten und nur seitlich wischbar --
  Vorschlag: auf dem iPhone senkrecht darstellen.
- Rechner: Finanzen/Journal bricht die Belegnummer um („ER-2026-“ / „0042“), Spalte „Wofuer“ sehr breit -- Spaltenbreiten anpassen.

### 13. iPad (820 px hochkant) -- nachgeholt 2026-12-07 nach F2

- Pruefung aller 80 Ansichten am iPad mit dem Stand nach F2 (Messung + Bild jeder Seite). Messung: nur 2 ungleiche Reihen
  (Preisliste 491 px -> F5; Start „Provider verbunden“ neben „Compliance-Puls“ 194 px, Dashboard), keine leeren Kachelflaechen,
  kein Ueberlauf, keine JS-Fehler. Kennzahlen stehen in 2 (bzw. 3) Spalten, Kacheln sonst einspaltig.
- Sichtpruefung: grosse leere Flaechen gibt es keine; Platz verschenkt wird bei **langen Kartenlisten in einer Spalte** (Content
  Trends/Ideen/Drafts/AI-Inbox, Reels, Freigaben, Skill-Werkstatt) -- auf 820 px passen 2 Karten nebeneinander. Ausserdem die
  „Direkt zu“-Karten (eine kleine Karte links, siehe 4) und das Organigramm (rechts abgeschnitten, siehe 12).
- **Vorschlag:** Kartenlisten am iPad zweispaltig (in F6 mit dem Mauerwerk fuer Kartenraster), sonst wie iPhone kompakt.

## Etappen (je CEO-Go)

| Etappe | Inhalt | Befunde | Aufwand | Risiko |
|---|---|---|---|---|
| F0 | Pruefwerkzeug ins Repo (Messskript + Ablauf, ohne Daten), damit jede Etappe dieselbe Messung als Gate hat | -- | klein | niedrig |
| F1 | Baustein Kennzahl-Reihe (Rechner volle Breite, iPhone 2 Spalten), auf alle Seiten mit Kennzahlen | 1, 2 | mittel | niedrig |
| F2 | Seitenkacheln: oben ausrichten, stapeln; Start mit Zeit-Leiste | 3 | mittel | niedrig |
| F3 | Bereichs-Uebersichten: Direkt-zu verteilt und ausgeglichen, Ein-Seiten-Uebersichten umleiten | 4, 5 | mittel | niedrig |
| F4 | iPhone: Tabellen als Karten, Datums-/Statuszeile oben | 7, 8 | mittel | mittel (viele Tabellen) |
| F5 | Rechner: breite Listen zweispaltig, Team/Preisliste/Vertragswerk volle Breite | 6 | mittel | niedrig |
| F6 | AI-Inbox-Fehler (BF-120), Mauerwerk fuer Kartenraster, Kartenlisten am iPad zweispaltig | 9, 10, 13 | klein-mittel | niedrig |
| F7 | Leere Zustaende, Organigramm/Gate-Leiter iPhone, Journal-Spalten | 11, 12 | klein | niedrig |

Reihenfolge: F0 -> F1 -> F2 -> F3, danach F4-F7 in beliebiger Folge. Alles nur Oberflaeche (HTML/CSS/JS), ausser F6
(Einlesen der AI-Inbox). Kein neuer Dienst, keine Kosten.

## Stand der Etappen

- **F0 gebaut 2026-12-07:** Pruefwerkzeug `scripts/ui_pruefung/` (Testserver, Messskript, Lauf, Auswertung mit Vorher-Nachher-
  Vergleich; Daten ausserhalb des Repos). Erster Lauf = exakt die Werte der Seitenpruefung (29 Luecken, 35 leere Kacheln). Tests
  `test_ui_feinschliff.py::TestF0Werkzeug`.
- **F1 gebaut 2026-12-07:** Kennzahl-Reihe (`kennzahlReihen` in `app-v2.js`, `.v2-kz-reihe`): reine Kennzahl-Kacheln, die eine
  ganze Reihe bilden, teilen sich die volle Breite (7+ ausgeglichen, z. B. 9 -> 5+4); iPad 2 Spalten (3 bleiben 3); iPhone
  2 Spalten, ungerade letzte volle Breite. Gemischte Reihen und das frei anordenbare Dashboard bleiben unveraendert. Messung:
  23 von 29 Luecken behoben, 0 neue Befunde, 0 JS-Fehler; die 6 uebrigen gehoeren zu F2/F5. Beispiele (Rechnungen, Kunden,
  OFC Saison, App; iPhone Rechnungen, Belege, App) vom CEO abgenommen („Passt“). Tests `TestF1KennzahlReihe`, Gegenproben rot.

- **F2 gebaut 2026-12-07:** Kachel, die in ihrer Reihe > 110 px leer waere, endet mit ihrem Inhalt (`kurzeKacheln`, `.v2-kurz`);
  Start: Zeit als schmale Leiste ueber dem Handlungsbedarf (iPhone: Zeit oben); Einstellungen: Echtes Depot + Paper-Depot
  nebeneinander, Benachrichtigungen volle Breite zweispaltig; Investment: Shortlist zweispaltig, Vorschlaege + Insider gestapelt
  (`stapel()`). Messung: alle 35 leeren Kachelflaechen weg, 0 JS-Fehler, iPad geprueft; danach 25 Reihen mit ungleich hohen
  Kacheln (Hintergrund statt Weiss, meist 120-300 px), groesste offen: Preisliste 551 px (F5), Investment Watchlist 484 px,
  Reichweiten Stories 354 px. Beispiele vom CEO abgenommen („Passt“). Tests `TestF2KurzeKacheln`, Gegenproben rot.

- **F3 gebaut 2026-12-07:** „Direkt zu“-Karten fuellen die Breite, Reihen ausgeglichen (3 -> 3, 7 -> 4+3, 11 -> 4+4+3); iPad und
  iPhone 2 Spalten (iPhone kompakter), ungerade letzte volle Breite; Uebersicht eines Ein-Seiten-Bereichs (App, Investment, OFC,
  To-dos) leitet auf die Seite weiter (keine fremden Kennzahlen mehr). Messung 9 Seiten x 3 Groessen: 0 JS-Fehler, keine neuen
  Befunde. Beispiele vom CEO abgenommen („Passt“). Tests `TestF3DirektZu`, Gegenproben rot.

- **F4 gebaut 2026-12-07:** iPhone: Tabellen mit anklickbaren Zeilen als Karten (`kartenTabellen`, `.v2-karten-tab`: Nummer +
  Status oben, je Feld „Bezeichnung – Wert“), Rechentabellen bleiben wischbar; gequetschte Zeilen (Text < 60 % der Breite) mit
  Datum/Betrag/Status oben und Text in voller Breite (`gestapelteZeilen`, `.v2-zeile-stapel`). Rechner und iPad unveraendert.
  Messung: alle 80 Ansichten iPhone + 6 Seiten Rechner/iPad, 0 JS-Fehler, kein Ueberlauf, keine neuen Befunde. Beispiele vom CEO
  abgenommen („Passt“). Tests `TestF4Iphone`, Gegenproben rot.

- **F5 gebaut 2026-12-07:** Rechner: fehlende Breitenklassen `w5`/`w7` ergaenzt (Team, Preisliste waren nur ein Viertel breit);
  Preisliste-Formate zweispaltig; Vertragswerk-Liste ohne 900-px-Grenze, zweispaltig; OFC-Listen ab 1200 px zweispaltig
  (`zweispaltigeListen`, `.v2-liste-zwei`); Anbieter: Hinweis volle Breite, ungerade letzte Gruppe volle Breite zweispaltig; CRM:
  Kennzahlen als Reihe, Pipeline + To-dos nebeneinander; Finanzen: Verlustvortrag + KI-Kosten gestapelt neben den Quartalen; F2-Regel
  zaehlt Stapel als Nachbarn. Messung: alle 6 restlichen Reihen-Luecken weg, „Seite schmal“ (Team) weg, 0 JS-Fehler; iPad/iPhone
  unveraendert einspaltig. Beispiele vom CEO abgenommen („Passt“). Tests `TestF5Rechner`, Gegenproben rot.

- **F6 gebaut 2026-12-07:** BF-120 behoben (`/api/ai-inbox` wandelt HTML-Codes beim Ausliefern um, Daten unveraendert); AI-Inbox:
  Text auf 6 Zeilen mit „mehr“, Titel auf 4 Zeilen, lange Woerter brechen um; Kartenraster (`.v2-cards`: Freigaben, Content, Reels) als
  Mauerwerk ab 621 px (`mauerwerk`), iPad 2 Spalten, Kartenkopf bricht um statt den Titel zu zerreissen; iPhone eine Spalte. Messung
  24 Pruefungen (8 Seiten x 3 Groessen): 0 JS-Fehler, kein Ueberlauf. Beispiele vom CEO abgenommen („Passt“). Tests `TestF6Karten`.

- **F7 gebaut 2026-12-07:** leere Zustaende als zentrierte Hinweiskarte mit Symbol (Kartenraster ueber die volle Breite); iPhone:
  Organigramm eingepasst mit „Vergroessern“, Gate-Leiter zweispaltig; Journal: Datum und Belegnummer ohne Umbruch. Messung 8 Seiten x
  3 Groessen ohne Befund. Beispiele vom CEO abgenommen („Passt“). Tests `TestF7Kleinigkeiten`, Gegenproben rot.
- **Gesamtmessung nach F7 (2026-12-07, 80 Ansichten x 3 Groessen = 240 Pruefungen):** 0 Reihen-Luecken (vorher 29), 0 leere
  Kachelflaechen (vorher 35), 0 schmale Seiten (vorher 1), 0 Ueberlauf, 0 JS-Fehler. Verbleibend 32 Reihen mit ungleich hohen Kacheln
  (31 Rechner, 1 iPad; Hintergrund statt Weiss). Groesste, falls gewuenscht als Nacharbeit: Saeulen „Stunden ohne Auftrag“ 516 px,
  EUeR „So entsteht die Zahl“ 510 px, Investment „Watchlist verwalten“ 484 px, Reichweiten „Stories & Einnahmen“ 354 px.

- **Nacharbeit 2026-12-07 (CEO-Go nach Abschluss):** die vier groessten ungleichen Reihen -- Saeulen (Stunden-Formular als Leiste,
  Zuordnung volle Breite zweispaltig), EUeR (Summen + Erklaerung als Stapel neben der Tabelle), Investment (Echtes Depot + Watchlist
  gestapelt, Datenquellen volle Breite zweispaltig), Reichweiten (Zielgruppe zweispaltig). Messung 3 Groessen: Saeulen, EUeR,
  Reichweiten ohne Befund, Investment 484 -> 154 px, 0 JS-Fehler. Beispiele vom CEO abgenommen. Tests `TestNacharbeitVierReihen`.

## Gate je Etappe (Verifikation vorab)

- Messskript ueber dieselben 80 Ansichten in **allen drei Groessen** (iPhone 402 px, iPad 820 px, Rechner 1440 px; Nachtrag
  2026-12-07: F1/F2 waren am iPad nur teilweise geprueft): die in der Etappe genannten Befunde verschwinden (z. B. F1: 0 Reihen
  mit Luecke bei Kennzahlen; F2: keine der unter 3 genannten Kacheln > 110 px leer), keine neuen Befunde, kein Ueberlauf, keine
  JS-Fehler.
- Vorher-Nachher-Bilder der betroffenen Seiten (iPhone 402 px, iPad 820 px, Rechner 1440 px, hell und dunkel, Glas und Jarvis).
- Tests mit Gegenprobe, volle Testsuite gruen, Doku-Check gruen.
- Sichtabnahme durch den CEO gesammelt am Ende.

## Scope / Nicht-Scope

- Scope: Anordnung, Breiten, Spalten, leere Zustaende in LUNA-OS (V2, Glas und Jarvis); F6 zusaetzlich das Einlesen der AI-Inbox.
- Nicht-Scope: neue Inhalte oder Kennzahlen, Farben/Glas-Stil (abgeschlossen in `LUNA_OS_UI_ROADMAP.md`), Daten,
  Dienste, `.env`; Buchhaltungslogik.

## Risiko und Umkehrbarkeit

- Rein darstellend; jede Etappe ein eigener Commit, Ruecknahme per Revert. Risiko: eine Seite sieht nach dem Umbau an einer
  ungetesteten Breite schlechter aus -> deshalb Messung an 402/820/1440 px als Gate.

## Dokumentationspflicht

`projekt_changelog.md`, diese Roadmap und `ROADMAP.md`, `UI.md` (Bausteine Kennzahl-Reihe, Tabellen-Karten, leere Zustaende),
`docs/bekannte-fehler.md` (BF-120), `docs/entscheidungs-register.md` (Entscheidungen je Etappe).

## Definition of Done

Alle freigegebenen Etappen umgesetzt, Messskript ohne die genannten Befunde, CEO-Sichtabnahme auf iPhone und Rechner.
