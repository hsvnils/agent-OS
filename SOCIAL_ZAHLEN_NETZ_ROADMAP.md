# Roadmap: Dichtes Netz fuer Social-Media-Zahlen -- jede Zahl jeden Tag sichern

- Status: in Umsetzung
- Stand: 2026-12-08
- Arbeitsbranch: `ai/plan-social-netz` (Plan); Umsetzung je Etappe auf eigenem Branch `ai/social-netz-n<n>`
- Basiscommit: `229d4e2`
- Naechster Schritt: **zurueckgestellt** (CEO 2026-12-08: erst Mitgliedsbeitraege). N1-N5 und N6c (YouTube) live; offen:
  Wochenpruefung ohne Luecke und CEO-Abnahme (To-do `A-2f7b3ebe`, 15.12.), TikTok N6a/N6d/N6e (Kontotyp vom CEO,
  Sammel S18), Twitch N7 live seit 2026-12-14 (Abschnitt N7), Gate am 21.12. (Sammel S19). Bei Wiederaufnahme mit dem To-do vom 15.12. beginnen.
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur aktuellen Arbeit.
  Sie aktiviert keine Umsetzung automatisch.

## Anlass (CEO, 2026-12-07)

„Wir muessen jede moegliche Zahl, die wir haben, JEDEN TAG sichern. Das soll ein dichtes Netz sein, damit uns keine Zahlen durch
die Lappen gehen.“ Ausloeser: Frage, ob die Engagement-Rate in 8 Monaten als lueckenlose Kurve vorliegt.

## Bestandsaufnahme (read-only, 2026-12-07)

Belege: Code (`orchestrator/core/meta_zahlen.py` = MZ, `orchestrator/channels/telegram/bot.py` = BOT, `core/reichweite.py`) und
die Live-Daten auf der NAS (`meta_zahlen/log.jsonl`, `meta_zahlen/beitraege/`, `reichweite/log.jsonl`), nur gelesen.

### Was heute gesichert wird

| Plattform | Zahlen | Takt | jeder Tag ein Eintrag? | Rueckblick je Lauf |
|---|---|---|---|---|
| Facebook-Seite | Follower (page_follows), neue/entfolgt, Aufrufe, Zuschauer, Interaktionen, Video-Aufrufe, Follower/Nicht-Follower | nachts 5-Uhr-Stunde | nur neue/geaenderte Werte | 16 Tage |
| Facebook | Einnahmen (Meta-Schaetzung, USD, je Quelle) | nachts | nur neu/geaendert | 16 Tage |
| Facebook | Beitraege und Reels (Lifetime-Werte) | nachts + stuendlich nach Pruefplan | nur bei Aenderung | Pruefplan bis 30 Tage |
| Instagram-Konto | Reichweite, Aufrufe, Interaktionen, Likes, Kommentare, Saves, Shares, Profilaufrufe, Link-Taps, follows/unfollows, Aufteilung Follower/Format | nachts | nur neu/geaendert | **nur 3 Tage** |
| Instagram | Profil-Stand: Follower, folgt, Anzahl Medien | nachts | **nur bei Aenderung** | keiner |
| Instagram | Zielgruppe (Alter, Geschlecht, Stadt, Land; Monatsstand) | nachts | **nur bei Aenderung** | keiner |
| Instagram | Metas 7-Tage-Wert „gestern“ (fenster7) | nachts | nur geaendert | nur gestern |
| Instagram | Beitraege und Reels | nachts + stuendlich | nur bei Aenderung | Pruefplan |
| Instagram | Stories | stuendlich | nur bei Aenderung | nur gerade sichtbare Stories |
| alle | Engagement-Rate (gesamt, IG, FB) | nachts | nur geaendert | keiner |
| Wochenwerte | FB/IG je Woche (reichweite/log.jsonl), IG-Follower montags | nachts / montags | je Woche | 2-3 Wochen |
| TikTok, YouTube | nur Wochenwerte per CSV-Export oder von Hand | woechentliches To-do | nein | -- |

Live-Daten: Tageswerte FB und IG lueckenlos seit Dezember 2024 (Rueckblick-Import), Einnahmen ebenso; Profil-Stand, Zielgruppe,
fenster7 und Engagement-Rate erst seit 05./06.12.2026 (MZ live seit dann).

### Wo heute Zahlen verloren gehen koennen

1. **Ein Taktgeber, kein Nachholen:** Der Social-Nachtlauf haengt an der Buchhaltungs-Schleife (BOT:1575, nur in der Stunde 5 Uhr).
   Ist der Bot zwischen 5:00 und 5:59 aus oder fehlt die Buchhaltungsdatei, faellt der ganze Tag aus -- spaeter am Tag wird nichts
   nachgeholt. Bei einem Meta-Fehler wird der Tag trotzdem als erledigt markiert (BOT:1647/1677), kein zweiter Versuch.
2. **„Nur bei Aenderung“:** Tage ohne Aenderung haben keinen Eintrag -- spaeter nicht zu unterscheiden von „nicht gelaufen“.
3. **Nicht nachholbar:** Instagram-Profil-Stand (Follower je Tag), Zielgruppe nach Monatswechsel, fenster7, Engagement-Rate des Tages,
   Story-Zwischenstaende bei Ausfall > 24 h, Instagram-Tageswerte aelter als 30 Tage (Meta liefert dann 0).
4. **Kurzer Rueckblick bei Instagram:** nur 3 Tage je Lauf; ein Ausfall von 4+ Tagen fehlt, bis jemand den Rueckblick-Knopf drueckt.
5. **Geholt, aber weggeworfen:** Facebook-28-Tage-Werte je Tag (nur der Sonntag kommt in die Woche); aus der Wochen-Abfrage
   Profilaufrufe 28 Tage, Anzahl Medien, Likes/Kommentare der letzten Posts.
6. **Keine Frische-Warnung:** Laeuft der Bot nicht, meldet niemand etwas (anders als bei den App-Kennzahlen, die nach 30 h warnen);
   der Waechter meldet erst nach zwei gleichen Fehlern in Folge.
7. **Stories (korrigiert 2026-12-07):** Der erste Befund „seit 05.12. kein Story-Eintrag“ war falsch -- geprueft war nur
   `log.jsonl`. Seit MZ11 (06.12.) liegen Story-Staende in `meta_zahlen/beitraege/JJJJ-MM.jsonl`: 369 Staende am 06.12., 89 am
   07.12. (letzter 23:22), passend zu den Stories, die der CEO an beiden Tagen gepostet hat. Der Story-Lauf greift.
8. **TikTok und YouTube:** gar keine Tageswerte, nur Wochenwerte von Hand/CSV (A14 wartet auf Exporte).

## Ziel

Fuer jede Zahl, die wir von Meta (und spaeter TikTok/YouTube) bekommen koennen, liegt **fuer jeden Tag genau ein Eintrag** vor --
auch wenn sich nichts geaendert hat. Faellt ein Lauf aus, wird er **am selben Tag nachgeholt**; was spaeter noch abrufbar ist, wird
**automatisch nachgetragen**; was endgueltig fehlt, meldet LUNA **sofort per Telegram**. LUNA-OS zeigt die Abdeckung je Zahl.

## Etappen

### N1 Eigener Taktgeber mit Nachholen und Nachversuch (mittel, Risiko niedrig)
- Social-Lauf vom Buchhaltungs-Takt loesen: eigener Tagesstatus „Social-Lauf heute erledigt?“.
- Lauf ab 5:00; war der Bot aus oder ist ein Teil fehlgeschlagen, neuer Versuch zur naechsten vollen Stunde (bis 23 Uhr), je Teil
  (FB-Tage, FB-Einnahmen, IG-Tage, IG-Stand, Zielgruppe, Engagement) einzeln -- erledigt ist nur, was wirklich geschrieben wurde.
- Gate: Test „Bot um 5 Uhr aus -> Lauf um 6 Uhr“, „Meta-Fehler -> Nachversuch“, „Buchhaltungsdatei fehlt -> Social laeuft trotzdem“.
- **Stand 2026-12-07: gebaut.** `orchestrator/core/social_tageslauf.py` (Tagesstatus `meta_zahlen/tageslauf.json`, Teile
  Reichweite/Facebook/Instagram/Engagement, ab 5 Uhr, Nachversuch nach 55 min bis 23 Uhr, hoechstens 8 Versuche, Aufgegebenes
  einmal per Telegram); Bot-Thread `social-loop` (alle 5 min), Social-Teil aus `_start_buchhaltung_loop` entfernt. Erledigt
  heisst: Facebook/Instagram haben den Vortag wirklich gesichert, Engagement erst wenn beide fertig sind. Tests
  `orchestrator/tests/test_social_netz.py` (TestN1Taktgeber 1-8), Gegenproben rot.

### N2 Jeden Tag ein Eintrag fuer jede Zahl (mittel, Risiko niedrig)
- Tagesschnappschuss fuer alle Reihen schreiben, auch unveraendert: FB/IG-Tageswerte, IG-Profil-Stand, Zielgruppe, fenster7,
  Einnahmen, Engagement-Rate (gesamt + je Plattform).
- Alles speichern, was ohnehin geholt wird: FB-28-Tage-Werte je Tag, Profilaufrufe 28 Tage, Anzahl Medien.
- Beitraege und Reels: zusaetzlich ein Tagesstand je Beitrag fuer die ersten 30 Tage (Lifetime-Werte des Tages), damit Verlaeufe
  je Beitrag taeglich vorliegen.
- Speicherbedarf: grob 1-2 MB je Monat (Schaetzung, wird in N2 gemessen) -- im Backup enthalten.
- Gate: nach 3 Naechten je Reihe 3 Eintraege; Readback-Test.
- **Stand 2026-12-07: gebaut.** Instagram `stand` und `demografie` jeden Tag (auch unveraendert, nie doppelt am Tag);
  Beitraege/Reels bis 30 Tage taeglich ein Stand (Pruefabstand 7-30 Tage von 72 h auf 24 h); Facebook-Tageseintrag zusaetzlich
  mit den 28-Tage-Werten als Felder `*_28t`. FB/IG-Tageswerte, fenster7, Einnahmen und Engagement waren schon je Tag.
  Tests TestN2JedenTag 1-3 + angepasste `test_meta_zahlen.py`. Offen: Gate (3 Naechte, Speicherbedarf messen) nach Deploy.
- **Deploy 2026-12-08:** Der erste Lauf (09:08, nachgeholt nach dem Neustart) schrieb die 28-Tage-Werte (7 Felder `*_28t`) auch
  rueckwirkend an die Facebook-Tage 22.11.-07.12., einen neuen Instagram-Stand und die Engagement-Rate; Zielgruppe stand schon
  vom 5-Uhr-Lauf. `meta_zahlen/log.jsonl` +8 KB.

### N3 Luecken-Waechter und automatischer Nachtrag (mittel, Risiko niedrig)
- Jede Nacht Pruefung aller Reihen der letzten 30 Tage: fehlt ein Tag, wird nachgeholt, was Meta noch liefert (FB 16 -> 90 Tage,
  IG-Rueckblick 3 -> 30 Tage), und die Engagement-Rate aus den gesicherten Rohdaten nachgerechnet (markiert „nachgetragen“).
- Was nicht mehr holbar ist (z. B. IG-Follower-Stand eines Tages): Eintrag „fehlt“ mit Grund + Telegram-Hinweis.
- Frische-Warnung: kein Social-Lauf seit 26 h -> Telegram (ueber den Waechter auf dem MACO470, damit es auch meldet, wenn der Bot
  selbst steht).
- Gate: Test mit kuenstlich geloeschtem Tag -> nachgetragen; Test mit „Bot 2 Tage aus“ -> Warnung + Nachtrag.
- **Stand 2026-12-08: gebaut.** `orchestrator/core/social_luecken.py` als fuenfter Teil `luecken` des Social-Laufs (laeuft
  zuletzt, erst wenn Facebook und Instagram fertig sind). Reihen und Startdatum der taeglichen Fuehrung in `REIHEN`
  (Facebook-Tag/Einnahmen und Instagram-Tag ganzes Fenster, 7-Tage-Fenster ab 05.12., Engagement ab 06.12., Profil-Stand und
  Zielgruppe ab 08.12. -- davor nur bei Aenderung, also keine Luecke). Nachholbar: Facebook bis 90 Tage, Instagram-Tage und
  7-Tage-Fenster je fehlendem Tag, Engagement aus Beitrags- und Follower-Staenden (`meta_zahlen.engagement_am`, markiert
  `nachgetragen`). Nicht holbar (Profil-Stand, Zielgruppe, Engagement ohne Rohdaten, Instagram-Tag am letzten moeglichen Tag):
  Ereignis `fehlt` mit Grund + einmal Telegram. Frische: `GET /api/betrieb/status` liefert `social_alter_h`, der Waechter auf
  dem MACO470 meldet „seit ueber 26 Stunden nicht gesichert“ (wie die anderen Befunde: zwei Laeufe in Folge, Erinnerung je
  24 h, Entwarnung). Probe an einer Kopie der echten Daten: keine Luecken; nachgerechnete Engagement-Rate = gespeicherte
  (08.12. und 06.12. gleich, 07.12. 2,80 statt 2,79 % -- ein Beitrags-Stand kam spaeter am Tag). Tests `TestN3Luecken` 1-6,
  7 Gegenproben rot.
- **Deploy 2026-12-08:** Code auf der NAS md5-gleich mit main; `GET /api/betrieb/status` liefert `social_alter_h` (0,8 h);
  der Waechter auf dem MACO470 (`--probe`) sieht keine Befunde; erster Luecken-Lauf 09:56 ok -- keine Luecken, nichts
  nachgetragen, kein `fehlt`.

### N4 Stories pruefen und absichern (klein, Risiko niedrig)
- Ursachenklaerung entfaellt: Stories werden gesichert (Befund 7, korrigiert). Uebrig bleibt die Absicherung.
- Story-Lauf mit Lebenszeichen: jede Stunde ein Vermerk „geprueft, n Stories sichtbar“, Warnung bei 3 Stunden ohne Lauf.
- **Stand 2026-12-08: gebaut.** `meta_zahlen.stories_vermerk` schreibt nach jedem Story-Lauf (auch ohne Zugang, dann mit
  Grund) `meta_zahlen/stories_lauf.json`: Zeit, sichtbare Stories, neu gesicherte Staende, Fehler, ok (Story-Liste abrufbar),
  Verlauf einer Woche. Der Vermerk steht vor der langen Beitrags-Nachfuehrung -- haengt diese, faellt auch das auf.
  `GET /api/betrieb/status` liefert `stories_alter_h`, der Waechter auf dem MACO470 meldet ab 3 h ohne Lebenszeichen (zwei
  Pruefungen in Folge, Erinnerung je 24 h, Entwarnung). Nebenbei behoben: ohne Instagram-Zugang brach der Story-Thread jede
  Stunde mit einem NameError ab (BF-123). Tests `TestN4Stories` 1-3, 5 Gegenproben rot.
- **Deploy 2026-12-08:** Code md5-gleich mit main; erster Vermerk 10:16 (2 Stories sichtbar, 2 neu gesichert, ok);
  `/api/betrieb/status` liefert `stories_alter_h` 0,0; Waechter auf dem MACO470 im Probelauf ohne Befund.

### N5 Abdeckung sichtbar machen (klein, Risiko niedrig)
- LUNA-OS (Social-Media -> Reichweiten): Abdeckungsuebersicht Reihe x letzte 30 Tage (✓ gesichert, ↺ nachgetragen, ✗ fehlt).
- Verlaufsgrafiken zeigen echte Luecken als Luecke statt sie zu verbinden.
- Beispiele zuerst zeigen (iPhone, iPad, Rechner), dann finaler Einbau.
- **Stand 2026-12-08: gebaut.** Beispiele (Vorher / Nachher mit echten Daten / Beispiel mit kuenstlichen Luecken, drei
  Groessen) vom CEO abgenommen. `social_luecken.abdeckung` (Zustand je Reihe und Tag: gesichert, nachgetragen, fehlt, offen,
  kommt morgen, vor Beginn) und `stories_status` haengen an `GET /api/reichweite/meta`; Kachel „🧩 Abdeckung · letzte 30 Tage“
  unter Social-Media -> Reichweiten (Details in `UI.md`). „Nachgetragen“ nur mit ausdruecklichem Vermerk: der Luecken-Waechter
  schreibt je nachgeholtem Tag ein Ereignis `nachtrag` -- die erste Idee („spaeter als am Folgetag gespeichert“) haette den
  per Rueckblick gespeicherten Monat faelschlich als nachgetragen gezeigt (verworfen). Tageskurven zeigen Luecken als
  Unterbrechung. Tests `TestN5Abdeckung` 1-6, 5 Gegenproben rot.
- **Deploy 2026-12-08:** Code md5-gleich mit main, ausgelieferte JS/CSS gleich (app v253, style v147); `/api/reichweite/meta`
  liefert die Abdeckung (alle sieben Reihen vollstaendig, z. B. Facebook-Tageswerte 29/29) und den Story-Status (3 Laeufe seit
  10:16, letzter 11:48, ok).
- **Sichtabnahme CEO 2026-12-08:** „Sichtabnahme passt“. Offen bleibt nur die Woche ohne Luecke (To-do `A-2f7b3ebe`, 15.12.).
- **Korrektur 2026-12-17 (BF-136):** Die Story-Laeufe seit 12.12. waren zwar alle durchgelaufen, einzelne Stories darin aber ohne Werte.
  Fuer die Abnahme zaehlt ab jetzt auch `fehler` = 0 je Story-Lauf, nicht nur `ok`; volle Woche ab 18.12., Pruefung 25.12. moeglich.
- **Wochenpruefung 2026-12-15 (nur gelesen): Zahlen bestanden, Stories noch nicht.** Alle Reihen der Abdeckung 08.-15.12. vollstaendig, Waechter ohne offene Meldung. Story-Laeufe: Luecke 10.12. 05 Uhr bis 11.12. 09 Uhr (BF-130, behoben), seither lueckenlos bis auf eine Stunde am 11.12.; volle Tage 12.-14.12. je 24/24. Nachpruefung am 19.12. (`A-2f7b3ebe`), dann CEO-Abnahme.
- **Follower-Vergleich 2026-12-15 (CEO, Teil der Gates N6e und N7): bestanden.** TikTok App 5.829 = LUNA 5.829, Twitch App 28 = LUNA 28. Offen bleibt je die Woche ohne Luecke (21.12. Twitch, 22.12. TikTok).

### N6 TikTok und YouTube taeglich (Planung, CEO-Tor)
- Taegliche Zahlen gibt es nur ueber die offiziellen Schnittstellen (YouTube Analytics API, TikTok-API fuer Creator). Das braucht
  neue Zugaenge (OAuth, App-Anmeldung) -> CEO-Tor nach `AGENTS.md` 5.4/5.7 (CISO-Freigabe, Kosten pruefen); erst nach Go eine eigene
  Bewertung im Entscheidungsregister. Bis dahin bleiben die Wochenwerte per CSV (A14).
- **Planung 2026-12-08 (CEO-Go fuer N6 = Bewertung und Plan, keine Zugaenge).** Bewertung im Entscheidungs-Register
  (2026-12-08, TikTok/YouTube taeglich). Ist-Stand: im Reichweiten-Speicher liegen fuer TikTok und YouTube **keine** Werte (auch
  keine CSV-Wochen).

  **YouTube -- empfohlen, zuerst.** YouTube Analytics API (`reports.query`, `dimensions=day`): je Tag Aufrufe, Wiedergabezeit,
  durchschnittliche Wiedergabedauer, Abonnenten gewonnen/verloren, Likes, Kommentare, Shares; dieselben Werte je Video und Tag;
  Zuschauer nach Alter/Geschlecht/Land, Traffic-Quellen, Geraete. Vorteil gegenueber Meta: **rueckwirkend fuer die ganze Kanal-Historie
  abrufbar** -- eine Luecke ist immer nachholbar (passt zu N3), Werte stehen mit 2-3 Tagen Verzug fest. Kosten 0 EUR (kein
  Bezahl-Kontingent; Abfragen kosten nur Kontingent-Einheiten des Google-Projekts). Zugang: nur Lesen
  (`yt-analytics.readonly`, fuer die Videoliste `youtube.readonly`); **zustimmen muss das Konto, dem der Kanal gehoert** (laut
  Google muss bei `channel==MINE` der Inhaber zustimmen; Verwalter-Rechte ueber YouTube Studio reichen nach Berichten Dritter
  nicht, Brand-Account-Verwalter teils schon). Offen: Gehoert der Kanal `hanserautisch@gmail.com` direkt oder einem
  Brand-Account? Entscheidung 2026-09-28 (LUNA hat ein eigenes Google-Konto, das Hauptkonto bleibt abgeschottet) bleibt
  gewahrt: ein eigener, nur-lesender Zugang nur fuer YouTube-Zahlen, getrennt vom Gmail-/Kalender-Zugang von LUNA.

  **TikTok -- zwei Wege, Entscheidung haengt am Kontotyp.**
  - *Weg A, Display API (Login Kit) -- fuer Privat-/Creator-Konto:* je Video Lebenszeit-Werte (Aufrufe, Likes, Kommentare,
    Shares) und Profil (Follower, Likes, Videoanzahl). Keine Tageswerte -- LUNA sichert taeglich einen Stand (wie bei
    Instagram), die Differenz ergibt den Tag. Verpasste Tage sind **nicht** nachholbar (dann ✗ in der Abdeckung).
    Braucht eine App bei TikTok for Developers mit Pruefung durch TikTok (Demo-Video, jede beantragte Berechtigung muss im
    Demo sichtbar genutzt werden).
  - *Weg B, TikTok API for Business -- nur fuer Business-Konto:* zusaetzlich echte Tageswerte des Kontos (neue Follower je Tag,
    Aufrufe, Profilaufrufe) und Werte je Beitrag, mit 24-48 h Verzug; Tagesverlauf laut Drittanbietern rund 60 Tage
    rueckwirkend. Voraussetzung: TikTok-Business-Konto und Analytics in der App eingeschaltet. **Achtung:** Business-Konten
    duerfen nur die kommerzielle Musikbibliothek nutzen -- ein Wechsel aendert die Arbeit mit Sounds (Entscheidung des CEO).
  - *Weg C:* bei CSV bleiben (heute ungenutzt).

  **Sicherheit (CISO, `AGENTS.md` 5.7):** zwei neue feste Schnittstellen (`youtubeanalytics.googleapis.com` /
  `youtube.googleapis.com`; `open.tiktokapis.com` bzw. `business-api.tiktok.com`) -> CISO-Freigabe und Eintrag in die
  Wachliste `orchestrator/tests/test_netz_wache.py`. Nur Lese-Rechte, Schluessel nur in der NAS-`.env`, Zahlen gehen an kein
  KI-Modell (wie Meta-Zahlen), Speicherung append-only mit Backup.

  **Kostenvoranschlag (CFO):** einmalig 0 EUR, laufend 0 EUR (beide Schnittstellen kostenlos; keine Drittanbieter). Aufwand:
  YouTube ca. 1 Arbeitstag, TikTok Weg A ca. 1 Tag plus Wartezeit der App-Pruefung (Tage bis Wochen), Weg B ca. 1-2 Tage.

  **Etappen (je eigenes CEO-Go):**
  - *N6a (CEO, Angaben):* Wem gehoert der YouTube-Kanal (Hauptkonto oder Brand-Account)? Welcher TikTok-Kontotyp (Privat,
    Creator, Business)? Weg fuer TikTok waehlen (A/B/C).
  - *N6b (CEO-Tor + CISO):* Freigabe der neuen Zugaenge und Schnittstellen.
  - *N6c YouTube bauen:* Google-Projekt um YouTube Analytics erweitern (CEO klickt die Zustimmung mit dem Kanal-Konto), eigener
    Token, Tageslauf als weiterer Teil des Social-Laufs (N1), Rueckblick der ganzen Kanal-Historie, Reihen in Luecken-Waechter
    (N3) und Abdeckung (N5).
  - *N6d TikTok anmelden (CEO):* App bei TikTok for Developers bzw. TikTok for Business anlegen, Pruefung einreichen (Demo
    erstelle ich), Zustimmung mit dem TikTok-Konto.
  - *N6e TikTok bauen:* taeglicher Stand bzw. Tageswerte, Waechter und Abdeckung wie oben.
  - Gate je Etappe wie bei N1-N5 (Tests mit Gegenprobe, Readback auf der NAS, eine Woche ohne Luecke).
- **CEO 2026-12-14 (N6a, TikTok):** Kontotyp laut App **privat** („personal account“, Hinweis auf Business-Verifizierung).
  Damit Weg A ohne Wechsel moeglich; Weg B nur nach Wechsel auf Business (Musikbibliothek!).
- **CEO 2026-12-14: Go fuer Weg A** (privat bleiben, Trend-Sounds behalten; Empfehlung Claude).
- **N6e LIVE 2026-12-15 12:06** (Sandbox-App „LUNA-OS“, Hanserautisch als Target User; Merge `6ec5374`): erster Lauf ok --
  5.829 Follower, 98.830 Likes, 153 Videos (149 als Beitrag gesichert), 1,78 Mio. Aufrufe gesamt. Gate: eine Woche ohne
  Luecke + Follower-Abgleich mit der App, To-do `A-33dc4f49` (22.12.). Production-Freigabe (Review) erst noetig, falls die
  Sandbox endet: dann DNS-Bestaetigung hanserautisch.de, Erklaertext, Demo-Video, Satz zu TikTok in der Datenschutzerklaerung.
- **N6e gebaut 2026-12-14** (Branch `ai/social-netz-n6e`): `orchestrator/core/tiktok_zahlen.py`, Teil `tiktok` im Social-Lauf
  (ohne Zugang „erledigt, nicht eingerichtet“, laeuft sofort nach Einrichtung erneut): `stand` je Tag (Follower, folgt, Likes,
  Videoanzahl + Summen Aufrufe/Likes/Kommentare/Shares aller oeffentlichen Videos -- Summen nur bei vollstaendiger Liste),
  `tag` = Differenz zweier aufeinanderfolgender Staende (neue Follower netto, neue Likes, Aufrufe, Kommentare, Shares),
  `beitrag` je Video (Tagesstand bis 30 Tage), Texte/Vorschaubilder. „Erledigt“ = Konto erreichbar, Follower und vollstaendige
  Videoliste gesichert. Token: TikTok tauscht den Refresh-Token bei jeder Erneuerung aus (alter sofort ungueltig) -> aktueller
  Stand in `tiktok/zugang.json` (NAS, 600, nicht im Backup); TikTok liefert auch bei Erfolg `error.code = "ok"` (wird entfernt).
  Zustimmung per `deploy/tiktok_oauth.py` (Desktop-App, PKCE mit hex-SHA-256 wie von TikTok verlangt, `localhost:8798/callback/`).
  Luecken-Waechter: Reihe `tiktok/stand` ab dem ersten Tag (nicht nachholbar). Tests `test_tiktok_zahlen.py` (11), 9 Gegenproben rot.
- **N6d (CEO, offen):** App „LUNA-OS“ bei developers.tiktok.com anlegen (Plattform Desktop, Login Kit + Display API, drei
  Scopes, Redirect-URI `http://localhost:8798/callback/`); zuerst **Sandbox** mit dem eigenen Konto als Target User versuchen
  (dann keine Pruefung noetig), sonst zur Pruefung einreichen (laut TikTok einige Tage bis zwei Wochen). Danach
  `.venv/bin/python deploy/tiktok_oauth.py` und `force-recreate` von luna-telegram.
- **CEO 2026-12-08 (N6a, Teil 1):** YouTube „klingt gut“ -- Anleitung fuer die Vorarbeiten erhalten (Kanal-Inhaber pruefen,
  zwei YouTube-Schnittstellen im Google-Projekt „LUNA“ aktivieren, zwei Lese-Rechte im Zustimmungsbildschirm eintragen). TikTok
  ist nach Einschaetzung des CEO bereits ein Business-Konto -- Pruefung durch den CEO in der App steht aus. Bau (N6c) erst nach
  Rueckmeldung und Go.
- **CEO 2026-12-08 (N6a, Teil 2):** Kanal-Inhaber geprueft (YouTube Studio -> Berechtigungen): Inhaber ist das **Hauptkonto
  des CEO direkt, kein Brand-Account**, keine weiteren Berechtigten. Folge: die Zustimmung fuer YouTube muss mit dem Hauptkonto
  erfolgen -- bewusste, eng begrenzte Ausnahme von der Abschottung (2026-09-28): eigener Token nur mit
  `yt-analytics.readonly` + `youtube.readonly`, getrennt von LUNAs Google-Zugang; Freigabe dafuer ist Teil von N6b.
- **CEO 2026-12-08 (Vorarbeiten erledigt):** Im Google-Projekt „LUNA“ YouTube Analytics API und YouTube Data API v3 aktiv;
  im Zustimmungsbildschirm drei Lese-Rechte gespeichert: `yt-analytics.readonly`, `yt-analytics-monetary.readonly` (CEO
  wuenscht auch die geschaetzten YouTube-Einnahmen je Tag) und `youtube.readonly`, mit Begruendung; **keine** Pruefung bei
  Google eingereicht (eigener Kanal, Hinweis „App nicht ueberprueft“ wird bei der Zustimmung weggeklickt). Offen: Freigabe
  N6b, TikTok-Kontotyp.
- **CEO 2026-12-08: Freigabe N6b erteilt** (YouTube nur lesend inkl. Einnahmen ueber das Kanal-Inhaberkonto).
- **N6c gebaut 2026-12-08** (Branch `ai/social-netz-n6c`): `orchestrator/core/youtube_zahlen.py` -- Teil `youtube` im
  Social-Lauf (N1) zwischen Instagram und Engagement; erster Lauf holt die ganze Kanal-Historie ab Kanalstart (Abfragen je
  365 Tage), danach je Lauf die letzten 7 Tage (YouTube schreibt sie fort): `tag` (12 Werte je Tag), `einnahmen` in EUR
  (ohne Monetarisierung: Fehler wird vermerkt, kein Alarm, kein Abbruch), `stand` und `demografie` einmal je Tag, `beitrag` je
  Video (Lebenszeit-Werte, Tagesstand bis 30 Tage, Interaktionen = Likes + Kommentare), volle Wochen in die Reichweiten.
  „Erledigt“ = Kanal erreichbar und Tageswerte bis hoechstens 3 Tage vor gestern. Ohne Zugang gilt der Teil als erledigt mit
  Hinweis „nicht eingerichtet“ und laeuft sofort erneut, sobald der Zugang da ist (`social_tageslauf.neu_einrichten`).
  Luecken-Waechter (N3): YouTube-Reihen ab dem ersten Tag, 3 Tage Verzug zaehlen nicht als Luecke, Tageswerte nie „verloren“
  (ganze Historie abrufbar), nur der Abonnenten-Stand ist nicht nachholbar. Abdeckung (N5) zeigt die Reihen automatisch.
  Zustimmung per `deploy/youtube_oauth.py` (prueft Kanal-ID und alle drei Rechte, Analytics-Probe, dann Token in MACO470- und
  NAS-`.env`, nichts angezeigt). Abruf ueber google-api-python-client (statische Beschreibung, Parameter in den Tests offline
  geprueft). Tests `orchestrator/tests/test_youtube_zahlen.py` (13), 10 Gegenproben rot.
  **Deploy 2026-12-08 13:28:** Code md5-gleich mit main, LUNA-OS liefert app v254; Teil `youtube` lief 13:29 ohne Zugang
  sauber durch (erledigt mit Hinweis „nicht eingerichtet“).
  **Live 2026-12-08:** Zustimmung des CEO 13:30 (`deploy/youtube_oauth.py`: Kanal „Hanserautisch“ bestaetigt, Analytics-Probe
  ok, Token in MACO470- und NAS-`.env`), `force-recreate`, erster Lauf 13:34 ok. Readback: 980 Tage Tageswerte
  2024-03-31 bis 2026-12-05 **ohne Luecke** (YouTube-Verzug 3 Tage bestaetigt), 980 Einnahmen-Tage (alle 0,00 EUR -- Kanal
  nicht monetarisiert), Abonnenten-Stand 448, Zielgruppe, 26 Videos mit Stand, 139 Wochen in den Reichweiten; Abdeckung
  YouTube 27/27 Tage. Beobachtung: Summe der Tagesaufrufe (24.030) > Aufrufe gesamt laut Kanal (20.425) und 26 Videos statt
  20 -- YouTube zaehlt im Kanal-Stand nur oeffentliche Videos bzw. andere Zaehlweise; Werte werden so gespeichert, wie
  YouTube sie liefert.
- **Abdeckung nachgebessert (CEO 2026-12-08, Beispiele abgenommen):** heute links, nach rechts in die Vergangenheit;
  Legende mit eigenen, gleich grossen Feldern fuer alle Zustaende (vorher verrutscht, weil sie die allgemeine Legenden-Klasse
  mit runden Punkten nutzte). Tests `TestAbdeckungRichtungLegende`, 3 Gegenproben rot. Sichtabnahme CEO 2026-12-08 ok.
- **YouTube in der Social-Media-Uebersicht (CEO 2026-12-08, Beispiele abgenommen):** `meta_zahlen.dashboard` rechnet YouTube
  mit (eigenes 7-Tage-Fenster wegen Verzug, Interaktionen = Likes + Kommentare + Shares, Abonnenten als Follower),
  `dashboard_ausbau` liefert den Abonnenten-Verlauf (`youtube_follower_verlauf`, vom Stand mit den Tageswerten
  zurueckgerechnet) und YouTube-Wochenbalken. Engagement-Rate unveraendert (nur Meta) -- eigene Kachel folgt (CEO-Wunsch).
  Tests `TestUebersichtMitYouTube`, 4 Gegenproben rot.

Reihenfolge: N1 -> N2 -> N3 -> N4 -> N5; N6 unabhaengig, nur nach CEO-Go.

### N7 Twitch (Bestandsaufnahme 2026-12-14, Sammel S19 -- Plan, CEO-Tor)

Stand im Projekt: Twitch ist im Katalog als „Twitch Stream-Integration, Kanal im Aufbau“ (250 EUR) und im Content-Plan als
Kanal gefuehrt; es werden **keine** Twitch-Zahlen gesichert, kein Zugang, kein Kanalname im Repo.

Was Twitch hergibt (Quelle: offizielle Doku dev.twitch.tv, Entwicklerforum; vor dem Bau gegen die aktuelle Referenz pruefen):

| Zahl | Weg | Zugang | Verlauf? |
|---|---|---|---|
| Follower gesamt | Schnittstelle `GET /helix/channels/followers` | ohne Rechte nur die Gesamtzahl; Liste mit `moderator:read:followers` (Kanalinhaber) | nein -> taeglich selbst sichern |
| Abonnenten + Punkte (Stufe 1/2/3) | `GET /helix/subscriptions` | `channel:read:subscriptions` (Kanalinhaber) | nein -> taeglich sichern |
| Live: Zuschauer jetzt, Titel, Kategorie | `GET /helix/streams` | App-Zugang genuegt | nur waehrend des Streams -> alle 5 min mitschreiben (Spitze/Durchschnitt selbst rechnen) |
| VODs/Clips mit Aufrufen | `GET /helix/videos`, `GET /helix/clips` | App-Zugang genuegt | Aufrufe gesamt je Video, taeglich sichern ergibt Verlauf |
| Ziele (Follower-/Abo-Ziel) | `GET /helix/goals` | `channel:read:goals` | nein |
| Kanal-Auswertung (Durchschnittszuschauer, Minuten geschaut, Herkunft, Einnahmen) | **keine Schnittstelle** -- nur Creator-Dashboard -> Analysen -> „Daten exportieren“ (CSV) | Kanalinhaber, von Hand | nur ueber regelmaessige Exporte |

Kosten: Schnittstelle kostenlos (Entwickler-App in der Twitch-Konsole, Zwei-Faktor-Anmeldung noetig), keine Pruefung durch
Twitch fuer diese Rechte. Einnahmen gibt es nur per Export.

CEO 2026-12-14: Go fuer N7, Kanal „hanserautisch“, **ohne jede Handarbeit** (kein Aufschreiben, keine Importe) -> N7d
(CSV-Export) verworfen.
- **N7a (CEO, einmalig, ca. 10 min):** Entwickler-App in der Twitch-Konsole (Name „LUNA Hanserautisch“, Weiterleitung
  `http://localhost:8799`, Kategorie Analytics Tool, vertraulich), dann `.venv/bin/python deploy/twitch_oauth.py` auf dem
  MACO470: fragt Client-ID/Geheimnis verdeckt ab, Link oeffnen, mit „hanserautisch“ zustimmen; Skript prueft Konto, alle drei
  Rechte und eine Follower-Abfrage, sichert die .env und schreibt die drei Schluessel in MACO470- und NAS-`.env`. Danach
  `force-recreate` von luna-telegram.
- **N7b gebaut 2026-12-14** (Branch `ai/social-netz-n7`): `orchestrator/core/twitch_zahlen.py`, Teil `twitch` im Social-Lauf
  (vor Engagement/Luecken; ohne Zugang „erledigt, nicht eingerichtet“, laeuft sofort nach Einrichtung erneut): `stand`
  (Follower, Abonnenten, Abo-Punkte, VODs, Clips -- taeglich auch unveraendert), `tag` der letzten 7 Tage (Bits aus der
  Bestenliste je Tag, Streams, Stream-Minuten, Stunden geschaut, Zuschauer-Spitze; jeder Lauf heilt Ausfaelle bis 7 Tage),
  `beitrag` je VOD/Clip (Aufrufe, Dauer, Tagesstand bis 30 Tage), Texte/Vorschaubilder (POSTINGS P1/P2). Ohne Affiliate-Status
  liefern Abos/Bits Fehler -> vermerkt, kein Alarm, kein Abbruch. „Erledigt“ = Kanal erreichbar und Follower gesichert.
  Token: Refresh-Token rotiert, aktueller Stand in `twitch/zugang.json` (NAS, 600, nicht im Backup), bei 401 einmal erneuern.
- **N7c gebaut 2026-12-14:** Bot-Thread `twitch-live` alle 5 Minuten: laufender Stream -> Messung in `twitch/live.jsonl`;
  beendete Streams -> Ereignis `stream` (Spitze, Durchschnitt, Dauer, Stunden geschaut = Durchschnitt x Dauer, Titel,
  Kategorie, Datum in deutscher Zeit). Der Tageslauf traegt vergessene Abschluesse nach (Bot war beim Stream-Ende aus).
- Luecken-Waechter: Reihen `twitch/stand` und `twitch/tag` ab dem ersten Tag (nicht nachholbar ausser durch den 7-Tage-Lauf);
  Abdeckung zeigt sie automatisch. Anzeige in der Social-Media-Uebersicht folgt auf Wunsch (UI: erst Beispiele).
- Tests `orchestrator/tests/test_twitch_zahlen.py` (13), 9 Gegenproben rot.
- **Live 2026-12-14:** N7a durch den CEO (App „LUNA-OS“, Zustimmung per Skript, Schluessel auf MACO470 + NAS), Deploy +
  `force-recreate` luna-telegram; erster Lauf 14:47 ok: Stand 28 Follower, 0 Abos, 0 VODs/Clips, 7 Tageswerte (Bits 0,
  keine Streams), Token-Datei `twitch/zugang.json` mit Rechten 600 angelegt. Gate (eine Woche ohne Luecke, Follower mit der
  App verglichen): To-do `A-d1deb5ed` am 21.12.
- Gate: eine Woche ohne Luecke, Zahlen gegen das Creator-Dashboard abgeglichen.

## Scope / Nicht-Scope

- Scope: Meta-Abrufe (FB-Seite, IG-Konto) und ihre Speicherung, Taktgeber im Bot, Waechter, Anzeige in LUNA-OS.
- Nicht-Scope: neue Zugaenge/Token (CEO), Aenderungen an Rechten bei Meta, Posten/Antworten (Meta-Postfach bleibt verworfen),
  TikTok/YouTube-Zugaenge (N6 nur Planung), Buchhaltung. Kein Datenversand an KI-Modelle (wie bisher).

## Risiko und Umkehrbarkeit

- Mehr Abrufe -> Meta-Abfragegrenzen: bestehende Bremse (Auslastung > 50 %) bleibt, Nachtraege verteilt ueber den Tag.
- Mehr Daten: Eintraege bleiben JSONL, nur anhaengen; Rueckbau = alte Schreibregel, Daten bleiben.
- Jede Etappe eigener Commit; Bot-Neustart noetig (luna-telegram) -> CEO.

## Gate je Etappe

Tests mit Gegenprobe, volle Suite gruen, Doku-Check gruen; nach dem Deploy Readback auf der NAS (Eintraege je Reihe und Tag,
gefiltert auf die Tage seit dem Deploy) und eine Woche Beobachtung ohne Luecke.

## Dokumentationspflicht

`projekt_changelog.md`, diese Roadmap und `ROADMAP.md`, `docs/datenfluesse.md` (neue Felder/Reihen, Waechter), `docs/bekannte-fehler.md`
(Funde aus N4), `docs/entscheidungs-register.md` (N6), `META_ZAHLEN_ROADMAP.md` (Verweis).

## Definition of Done

N1-N5 umgesetzt, eine Woche ohne Luecke in allen Reihen nachgewiesen, Abdeckung in LUNA-OS sichtbar, CEO-Abnahme.
