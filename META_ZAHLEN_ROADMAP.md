# Roadmap: Meta-Zahlen automatisch (Facebook-Seite, Instagram, Reels, Monetarisierung)

- Status: abgeschlossen
- Stand: 2026-12-07
- Arbeitsbranch: `ai/plan-meta-zahlen`
- Basiscommit: `20c0f50`
- Naechster Schritt: keiner -- abgeschlossen 2026-12-07 (CEO-Gesamtabnahme). Beobachtungen: MZ6 To-do `A-71c80e6b`
  (21.12.), Datenzugang ca. 2027-03-05 erneuern und dabei alte Rechte abwaehlen (To-do `A-5f674957`, 26.02.2027); Folgethemen unten.
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur
  aktuellen Arbeit. Sie aktiviert keine Umsetzung automatisch.

## Ziel

LUNA liest die Zahlen der Meta Business Suite fuer die **eigene** Facebook-Seite und das **eigene** Instagram-Konto
automatisch: Follower, Aufrufe/Zuschauer, Interaktionen, Beitraege und Reels, Zielgruppe, Stories und die geschaetzten
Facebook-Einnahmen. Damit entfaellt der woechentliche CSV-Export fuer Facebook, und die Saeulen-Planung
(MONETARISIERUNG) bekommt echte Werte statt Handeintraegen.

CEO-Auftrag 2026-12-05: „Leg die Meta-Roadmap an, erstmal nur Meta“ (nach der Recherche „was geht und was nicht“).
TikTok, YouTube und Twitch sind ausdruecklich **nicht** Teil dieser Roadmap (Folgethemen).

## Analyse (read-only, mit Belegen)

**Vorhandener Zugang** (Beleg: `debug_token`-Abfrage am 2026-12-04, nur Gueltigkeit und Rechte-Namen gelesen, kein Wert
ausgegeben): eigene Meta-App, Nutzer-Token gueltig, laeuft nicht ab (`governance/instagram_token.py`, Graph v25.0).
Rechte: business_management, email, instagram_basic, instagram_manage_comments, instagram_manage_engagement,
instagram_manage_insights, instagram_manage_messages, pages_manage_metadata, pages_manage_posts, pages_messaging,
pages_read_engagement, pages_show_list, public_profile. **Es fehlen `read_insights` (Seiten-Statistik) und `ads_read`.**

**Was heute schon laeuft:**
- `core/social_kit.py` `MetaInsights`: Instagram-Konto mit Followern, Reichweite und `profile_views` (Zeile 25). Meta hat
  `profile_views` als Konto-Metrik ersetzt; der Abruf ist „best-effort“ und ignoriert Fehler still.
- `core/reichweite.py` (MONETARISIERUNG M3): Speicher `reichweite/log.jsonl`, Wochenwerte je Plattform, Quelle
  hand/csv/api; Instagram automatisch (Bot-Tageslauf 05:00, montags), Facebook nur per CSV oder von Hand.
- `core/posting_rhythmus.py` (M4): Instagram-Medienliste taeglich (nur Zeitpunkt und Format).
- `governance/facebook_reels.py`: Facebook-Reels posten mit Seiten-Token (`pages_manage_posts`).
- KUNDEN_FINANZEN Etappe 27: Plattform-Auszahlungen aus Meta-PDFs (echte Auszahlungen, Buchhaltung).
- PROJEKTBERICHT P1-P4: Kennzahlen der Kunden-Postings per Telegram-Screenshot nach 7 Tagen.

**Was Meta per Schnittstelle liefert (Recherche 2026-12-04, Quellen unten):**
- Eigene Seiten und Konten brauchen nur den Standardzugang; **kein App-Review, keine Unternehmensverifizierung**, solange
  der CEO eine Rolle in der App hat. Keine Kosten.
- Facebook-Seite (mit `read_insights`): Follower, Views und Viewers (Nachfolger von Impressionen/Reichweite),
  Interaktionen je Tag/Woche/28 Tage; Beitraege und Reels einzeln (Video-Insights: Wiedergaben, Wiedergabezeit).
- Monetarisierung: `monetization_approximate_earnings` (Seite und Beitrag, aufgeteilt nach Einnahmequelle, ohne Boni).
- Instagram (vorhandener Zugang): views, reach, accounts_engaged, total_interactions, likes, comments, saves, shares,
  follows_and_unfollows, profile_links_taps, follower_demographics (ab 100 Followern); Medien einzeln; Stories nur
  24 Stunden.

**Was nicht geht:**
- Kein 1:1-Export der Business Suite; Boni, manche Studio-Ansichten und historische Zielgruppen fehlen.
- Stories nur 24 Stunden abrufbar -> nur taeglich sichern oder gar nicht.
- Alte Metriken abgeschafft (Impressionen, Plays; Seiten-Reichweite ab 27.10.2026 durch Viewers ersetzt) -> Bruchmarke,
  `META_BRUCH` in `core/reichweite.py` gibt es schon.
- Werbeanzeigen nur mit `ads_read` (Marketing-Schnittstelle) -> Nicht-Scope.
- Meta aendert Metriken etwa zweimal im Jahr -> Metrik-Fehler muessen sichtbar werden statt still 0.

**Register und bekannte Fehler geprueft:** `docs/entscheidungs-register.md` -- „Facebook-Seite automatisch abrufen“
ZURUECKGESTELLT 2026-11-15 (erst CSV probieren, neu entscheiden mit CISO-Freigabe); Meta-Postfach/DMs VERWORFEN
2026-09-29 (bleibt verworfen, betrifft Kennzahlen nicht); Stories zaehlen im Posting-Rhythmus verworfen (24 h). Diese
Roadmap ist die Neuentscheidung zum 2026-11-15-Punkt. Bekannter Stolperstein (Memory/Uebergabe Reel-Pipeline): der
Token-Store kann einen alten Nutzer-Token ueber den neuen `.env`-Wert stellen -- nach der Neuanmeldung pruefen.

**Umfang:** 1 Facebook-Seite, 1 Instagram-Konto, 1 vorhandener Token; neue Verbindungen nur zu `graph.facebook.com`
(schon in `docs/datenfluesse.md`), neue Abruf-Arten (Seiten-, Video-, Monetarisierungs-Insights).

## Grundsatz: naechtlich alles sichern (CEO 2026-12-05)

CEO: „Ich möchte, dass du alle unsere Social-Media Zahlen die du über die Schnittstelle bekommen kannst, immer fortlaufend
sicherst. Jede Nacht, falls das unbedenklich möglich ist, holst du dir die neuen Zahlen.“ Daraus fuer alle Etappen:
- Jede Etappe holt ihre Zahlen **jede Nacht** (Bot-Tageslauf 05:00) und haengt sie **append-only** an einen Speicher auf
  der NAS mit Backup -- nichts wird ueberschrieben, Korrekturen von Meta kommen als neuer Eintrag dazu.
- Unbedenklich, weil: nur lesend, nur eigene Seite/eigenes Konto, vorhandener Zugang, keine Kosten, kein Sprachmodell,
  wenige Abrufe je Nacht (MZ1: 24) weit unter Metas Grenzen.
- Was Meta nur kurz vorhaelt (Stories 24 h, Tageswerte begrenzt rueckwirkend), wird so dauerhaft gesichert.
- Faellt ein Abruf aus, holt der naechste Lauf die fehlenden Tage nach (Rueckblick 16 Tage).

## Scope

- Zugang um `read_insights` erweitern; ungenutzte Postfach-Rechte bei der Gelegenheit abwaehlen (CEO-Entscheidung).
- Taeglicher, regelbasierter Abruf (kein Sprachmodell) fuer Facebook-Seite, Reels/Beitraege, Instagram, Stories,
  Monetarisierung in eigene Speicher auf der NAS; Wochenwerte in `reichweite/log.jsonl` mit Quelle `api`.
- Anzeige in LUNA-OS (Social-Media -> Reichweiten) und Abgleich mit der Saeulen-Planung.
- Waechter: Meldung, wenn eine Metrik ausfaellt oder Meta sie abschafft.

## Nicht-Scope

- TikTok, YouTube, Twitch (Folgethemen, eigene Roadmap).
- Werbeanzeigen/Boosts (`ads_read`, Marketing-Schnittstelle) -- nur auf eigene CEO-Entscheidung.
- Meta-Postfach, DMs, Kommentare beantworten, App-Review (verworfen).
- Posten oder Aendern auf Facebook/Instagram (Oeffentlichkeit, CEO-Tor; das Posten der Reels bleibt wie es ist).
- Daten von Kunden-/Partner-Konten (nur eigene Seite und eigenes Konto).
- Schutzbereiche nach `governance/roadmap-workflow.md` B4: `.env`/Token-Store (nur der CEO meldet neu an), Telegram-Bot
  (kein Start, Neustart nur durch den CEO), Live-Daten, Zeitplaene, Charten.
- Zahlen an ein Sprachmodell geben (nur Summen in LUNA-OS; Morgen-Briefing wie heute regelbasiert).

## Entscheidungen des CEO (2026-12-05, alle drei wie empfohlen)

1. **Ja, abwaehlen.** Postfach-Rechte (`instagram_manage_messages`, `pages_messaging`) bei der Neuanmeldung abwaehlen? Empfehlung: ja,
   werden nicht mehr genutzt (Postfach verworfen). `instagram_manage_comments`/`_engagement` behalten oder ebenfalls
   abwaehlen? Empfehlung: abwaehlen, falls kein Werkzeug sie braucht (wird in MZ0 per Code-Suche belegt).
2. **Ja.** Stories taeglich sichern (MZ3)? Empfehlung: ja, sonst sind die Zahlen nach 24 h weg.
3. **Ja, MZ6 als Vorschlag.** Kunden-Postings auf der **eigenen** Seite/dem eigenen Konto: Ist-Kontakte fuer den Projektbericht automatisch
   vorschlagen (MZ6, optional)? Empfehlung: ja, als Vorschlag, der Screenshot-Weg bleibt.

## Etappen

### Etappe MZ0: Zugang erweitern (CEO + CISO, kein Code)

- Status: verifiziert 2026-12-05 (alte Rechte bleiben vorerst, CEO 2026-12-07; Abwahl bei Erneuerung ca. 2027-03-05)
- Ergebnis: Neuanmeldung App AGENT-OS durch den CEO; Seed per verdecktem Skript ersetzt (Sicherung `.env.vor-mz0`), alter Store als
  `instagram_token.json.vor-mz0` beiseitegelegt, beide Container neu gestartet. Readback: Nutzer-Token gueltig, `expires_at=0`, Store neu
  (60 Tage, Rechte 600), `read_insights` vorhanden, Seiten-Token gueltig und ohne Ablauf; Probe `/{page}/insights` period=day HTTP 200
  fuer page_follows, page_daily_follows_unique, page_views_total, page_post_engagements, page_media_view,
  page_total_media_view_unique, page_video_views, monetization_approximate_earnings. Noch erteilt (frueher vergeben):
  `instagram_manage_messages`, `pages_messaging`, `pages_manage_metadata` -> CEO waehlt sie in Facebook ab.
  Beobachtung: `data_access_expires_at` = 90 Tage (bis ca. 2027-03-05) -- vor Ablauf pruefen, ob der Abruf weiterlaeuft
  (MZ5-Waechter meldet einen Ausfall).
- Ziel / Scope / Nicht-Scope: CISO-Freigabe fuer den Seiten-Statistik-Zugang (`read_insights`) dokumentieren; CEO meldet
  die vorhandene Meta-App einmal neu an und setzt dabei `read_insights` (plus ggf. Abwahl laut Entscheidung 1). Claude liefert
  die Schritt-fuer-Schritt-Anleitung und prueft danach nur die Rechte-Namen. Kein Code, keine Werte im Chat.
- Gate: `debug_token` zeigt `read_insights` und weiterhin `pages_manage_posts` (Reels-Posten), Token laeuft nicht ab;
  ein Probe-Abruf `/{page-id}/insights?metric=page_follows&period=day` liefert Daten statt Fehler #10/#200.
- Verifikation: Python auf der NAS liest den Token im Container-Kontext, gibt nur `scopes`, `is_valid`, `expires_at`
  und HTTP-Status des Probe-Abrufs aus -> erwartet: `read_insights` in `scopes`, `is_valid=True`, `expires_at=0`,
  Probe 200.
- Dry-Run: vor der Neuanmeldung den Ist-Stand der Rechte festhalten (liegt vor, siehe Analyse).
- Risiko / Rueckweg: Neuanmeldung erzeugt neuen Token; der Store koennte den alten behalten (bekannte Stolperfalle) ->
  Readback zeigt es; Reels-Posten danach mit dem naechsten freigegebenen Reel pruefen. Rueckweg: Recht in den
  Facebook-Einstellungen wieder entziehen.
- Abhaengig von / Aufwand / Risiko: Entscheidung 1 / klein (CEO ca. 10 min) / mittel (Zugang).

### Etappe MZ1: Facebook-Seite taeglich (Follower, Views, Viewers, Interaktionen)

- Status: deployt 2026-12-05 (Readback: Knopf schrieb 16 Tage + Wochen 16.11./23.11. mit Quelle api)
- Ergebnis: `core/meta_zahlen.py` (8 Seiten-Metriken day/week/days_28, Datum aus `end_time` minus 1 Tag, heutiger Tag
  ausgelassen, Stuecke zu 90 Tagen, Fehler je Metrik), Speicher `meta_zahlen/log.jsonl` (nur Neues/Geaendertes),
  volle Wochen als `werte` Quelle `api` in `reichweite/log.jsonl` (Follower, Netto-Follower, Reichweite = Zuschauer der
  Woche, Aufrufe, Interaktionen, Profilbesuche = Seitenaufrufe, Reichweite 28 Tage); Bot-Tageslauf 05:00 (Schalter
  `META_ZAHLEN=0`), `POST /api/reichweite/facebook` (`probe`, `tage`), Knopf „Facebook jetzt abrufen“. Tests
  `test_meta_zahlen.py` (10, alle 9 Gegenproben rot), headless Rechner/iPad/iPhone ohne Fehler. Trockenlauf auf der NAS mit
  echten Daten (schreibt nichts): 16 Tage bis 04.12., 2 volle Wochen, keine Metrik-Fehler; Rueckblick 120 Tage = 17
  Wochen ab 03.08.2026.
- Ziel / Scope / Nicht-Scope: neues Modul `core/meta_zahlen.py` (nur urllib, injizierbares `http` wie `social_kit`).
  Taeglicher Abruf im vorhandenen Bot-Tageslauf 05:00 mit Seiten-Token; Tageswerte in `meta_zahlen/log.jsonl` (NAS,
  append-only, Backup), Wochenwerte (Montag) nach `reichweite/log.jsonl` mit Quelle `api` fuer `facebook`. Metrik-Liste
  konfigurierbar, weil Meta umbenennt. Reichweite (Viewers) nur mit `period=week`/`days_28`, nie aus Tageswerten addiert
  (Regel aus M3). Knopf „Facebook jetzt abrufen“ in LUNA-OS wie bei Instagram.
- Gate: Test-Gate gruen (neue Tests mit festen Meta-Antworten inkl. Fehler #100 „metric not available“, Gegenprobe),
  Doku-Check gruen; Readback der ersten Woche stimmt mit der Business Suite ueberein (CEO vergleicht 3 Zahlen).
- Verifikation: `meta_zahlen/log.jsonl` hat fuer das Datum des ersten Laufs je Metrik genau einen Eintrag mit Quelle
  `api`; `reichweite/log.jsonl` am folgenden Montag ein Ereignis `werte` fuer `facebook` mit `quelle: api`.
- Dry-Run: Abruf mit `--dry-run` zeigt die Werte und was geschrieben wuerde, ohne zu schreiben; Ergebnis dem CEO zeigen.
- Risiko / Rueckweg: falsche Metrik-Namen -> Waechter (MZ5) und Dry-Run zeigen es; Schalter `META_ZAHLEN=0` schaltet ab;
  Wochenwerte per vorhandenem `entfernt` zuruecknehmen. CSV-Weg bleibt bestehen.
- Abhaengig von / Aufwand / Risiko: MZ0 / mittel / niedrig.

### Etappe MZ2: Beitraege und Reels der Facebook-Seite einzeln

- Status: verifiziert 2026-12-06 (Nachtlauf 05:03: Facebook-Beitragsstaende `von: LUNA` in `beitraege/2026-12.jsonl`)
- Ergebnis: `fb_beitraege()` im naechtlichen Facebook-Lauf: Reels (`/video_reels`, Lebenszeit-Werte aus `/video_insights`:
  Wiedergaben, Wiederholungen, Ø Wiedergabezeit, gesamte Wiedergabezeit, Likes, neue Follower, Zuschauer-Kurve je Sekunde
  `retention`; dazu Shares/Kommentare/Aufrufe/Klicks vom Beitrag des Reels) und Beitraege (`/posts`, `/insights` Lebenszeit:
  Aufrufe, Zuschauer, Klicks, Reaktionen nach Art, Shares/Likes/Kommentare). Jedes Reel steht auf der Seite zusaetzlich als
  Video-Beitrag mit eigener Nummer -> ueber `post_id` nur einmal gezaehlt. Wie Instagram: taeglich bis 8 Tage alt, einmal mit
  28-30 Tagen, nur bei Aenderung (Ereignis `beitrag`, Plattform facebook). Kommentartexte bewusst nicht
  (`pages_read_user_content` nicht angefragt). Trockenlauf echte Seite: 61 Abrufe/40 s, 11 Reels + 14 Bildbeitraege, keine
  Fehler. Verknuepfung mit `reel_freigabe` ueber die Reel-ID (= `fb_video_id`) folgt in der Anzeige (MZ5). Tests 3 neu
  (18), 9 Gegenproben rot.
- Ziel / Scope / Nicht-Scope: je Beitrag/Reel der letzten 28 Tage taeglich Views, Viewers, Interaktionen,
  Wiedergaben und durchschnittliche Wiedergabezeit (Video-Insights); Verknuepfung mit `reel_freigabe/log.jsonl` ueber
  `fb_video_id`, damit LUNA sieht, wie die naechtlichen Reels laufen. Stand 7 und 28 Tage je Beitrag festhalten.
- Gate: Tests mit festen Antworten, Doku-Check; fuer ein gepostetes Reel stimmen Wiedergaben mit der Business Suite.
- Verifikation: fuer jede `fb_video_id` aus `reel_freigabe/log.jsonl` der letzten 28 Tage existiert ein Eintrag mit
  Wiedergaben in `meta_zahlen/beitraege.jsonl` -> erwartet: Anzahl gleich.
- Dry-Run: wie MZ1.
- Risiko / Rueckweg: viele Abrufe -> Begrenzung auf 28 Tage und einmal taeglich (Meta-Limits); abschaltbar.
- Abhaengig von / Aufwand / Risiko: MZ1 / mittel / niedrig.

### Etappe MZ3: Instagram auf aktuelle Metriken, Zielgruppe, Stories

- Status: verifiziert 2026-12-06 (Nachtlauf 05:03: Instagram `tag` 03.-05.12., `stand`, `demografie`, Beitraege; Stories stuendlich weiter, 72 Staende bis 07:28)
- Ergebnis: `core/meta_zahlen.py` Instagram-Teil -- naechtlich (Bot 05:00): Kontowerte je ganzem Tag (letzte 3 Tage, Metas
  Tagesgrenze Mitternacht Pazifik ohne zoneinfo) fuer reach, views, accounts_engaged, total_interactions, likes, comments,
  saves, shares, replies, profile_links_taps, follows/unfollows; volle Wochen als Metas eigener Wochenwert (Personen einmal
  gezaehlt) -> `reichweite/log.jsonl` Quelle `api` (Netto-Follower, Reichweite, Aufrufe, Interaktionen, Shares, Saves,
  Link-Klicks; Follower-Stand weiter montags); Profil-Stand, Zielgruppe (Alter, Geschlecht, Staedte, Laender) und je
  Beitrag/Reel die Lebenszeit-Werte (taeglich bis 8 Tage alt, einmal mit 28-30 Tagen; Reels mit Wiedergabezeit) -- nur bei
  Aenderung, append-only. **Stories stuendlich** (eigener Bot-Loop, Ansicht/Reichweite/Antworten/Shares/Interaktionen/
  Follows/Profilbesuche/Navigation), weil Meta sie nur 24 h vorhaelt. Abfragegrenze (Codes 4/17/32/613) bricht den Lauf ab.
  Knopf „Instagram jetzt abrufen“ sichert zusaetzlich alles. Trockenlauf echtes Konto: 90 Abrufe/44 s, keine Fehler,
  28 Beitraege, 23 Stories (47 Abrufe), Meta-Auslastung danach 1 %. Tests 6 neu (16 gesamt), 10 Gegenproben rot.
  Nicht geaendert: Media-Kit in `core/social_kit.py` fragt weiter `profile_views` (liefert 0) -> in MZ5 auf die neuen Werte
  umstellen.
- Ziel / Scope / Nicht-Scope: `social_kit`/Reichweiten-Abruf von `profile_views` auf views, reach, accounts_engaged,
  total_interactions, saves, shares, follows_and_unfollows, profile_links_taps umstellen; Zielgruppe (Alter, Geschlecht,
  Staedte) einmal je Woche als Stand; Medien einzeln wie MZ2; Stories taeglich vor Ablauf sichern.
  Vorhandener Zugang, keine neue Schnittstelle.
- Gate: Tests, Doku-Check; die bisherige Instagram-Wochenzahl bleibt vergleichbar (gleiche Metrik fuer Reichweite).
- Verifikation: `reichweite/log.jsonl` erhaelt montags fuer `instagram` die neuen Metriken ohne leere Felder;
  Zielgruppe in `meta_zahlen/zielgruppe.jsonl` mit Datum.
- Dry-Run: wie MZ1.
- Risiko / Rueckweg: Kennzahlen-Wechsel bricht Vergleich -> Bruchmarke; alter Abruf bleibt per Schalter erhalten.
- Abhaengig von / Aufwand / Risiko: keiner (geht auch ohne MZ0) / mittel / niedrig.

### Etappe MZ4: Facebook-Einnahmen (geschaetzt) und Abgleich

- Status: verifiziert 2026-12-06 (Nachtlauf: 16 Tageswerte `einnahmen` 20.11.-05.12.)
- Ergebnis: `einnahmen_abrufen()` im naechtlichen Facebook-Lauf: `monetization_approximate_earnings` je Tag mit Aufteilung
  `monetization_tool` (content_monetization, stars) in **USD**, Ereignis `einnahmen` (Plattform facebook, nur Neues/
  Geaendertes; je Tag und Quelle genau ein Wert, damit Stueck-Grenzen nichts doppelt zaehlen). `einnahmen_monate()`
  rechnet je Tag zum EZB-Kurs in Euro (fehlt ein Kurs, bleibt der Monat in Euro leer statt falsch); `abgleich()` stellt
  je Monat die Auszahlung laut Meta-Abrechnung (Etappe 27, USD) neben die Schaetzung. `GET /api/finanzen/plattform`
  liefert `geschaetzt` + `abgleich`, `GET /api/finanzen/saeulen` `geschaetzt.S2a` (nur Hinweis, Summen und
  `stimmig` unveraendert, keine Buchung). Anzeige: Finanzen -> Plattform-Einnahmen „Meta-Schaetzung je Monat“, Saeulen-
  Kachel mit Hinweiszeile. Trockenlauf echte Seite: 365 Tage verfuegbar (ab 05.12.2025), z. B. Okt 2026 165,96 USD,
  Nov 85,33 USD, Stars praktisch 0. Tests 2 neu (20), Gegenproben rot (eine Gegenprobe fand das Aufaddieren an
  Stueck-Grenzen -> behoben). Headless Rechner/iPad/iPhone ohne Fehler.
- Ziel / Scope / Nicht-Scope: `monetization_approximate_earnings` taeglich je Einnahmequelle in `meta_zahlen`; Anzeige
  in der Saeule „Facebook-Monetarisierung“ als **geschaetzt** (nicht gebucht); Monatsabgleich gegen die echten
  Auszahlungen aus Etappe 27 (Plattform-Auszahlungen). Keine Buchung, keine EUeR-Aenderung.
- Gate: Tests, Doku-Check; Monatssumme liegt im Rahmen der Business-Suite-Anzeige (CEO prueft einen Monat).
- Verifikation: `GET /api/finanzen/saeulen` liefert fuer die Saeule einen Wert `geschaetzt_cent` je Monat neben dem
  gebuchten Wert; die Buchhaltungs-Hash-Kette bleibt unveraendert (Zahl der Eintraege vorher = nachher).
- Dry-Run: wie MZ1.
- Risiko / Rueckweg: Schaetzung wird mit Einnahme verwechselt -> klare Kennzeichnung; abschaltbar.
- Abhaengig von / Aufwand / Risiko: MZ0 / klein bis mittel / niedrig.

### Etappe MZ5: Anzeige in LUNA-OS und Metrik-Waechter

- Status: verifiziert 2026-12-05 (CEO-Sichtabnahme bestanden; Knoepfe auf dem iPhone nachgebessert)
- Ergebnis: `uebersicht()` + `GET /api/reichweite/meta`; Reichweiten-Seite mit Kacheln Facebook/Instagram letzte 28 Tage
  (Tageskurve, Summen, Follower netto), Top-Beitraege 30 Tage, Instagram-Zielgruppe, Stories & Einnahmen. `Waechter`
  (`meta_zahlen/waechter.json`): Fehler einer Art zweimal hintereinander -> genau eine Meldung (CDO, Outbox), Entwarnung
  wenn wieder da, einzelne Beitraege/Stories/Reels als eine Art; eingehaengt in Nachtlauf (facebook, instagram, auch
  fehlender Zugang) und Story-Lauf. Media-Kit/`social_kit` repariert (**BF-115**: kombinierte Abfrage reach+profile_views
  von Meta abgelehnt -> Reichweite 28 Tage nie gespeichert, Media-Kit 0); Instagram-Wochen zusaetzlich mit Profilbesuchen
  und Follower-Stand aus dem naechtlichen Profil-Stand. Bereich „Content & Collabs“ heisst jetzt „Social-Media“ (CEO).
  Tests 7 neu (25 + 8 social_kit), Gegenproben rot; headless Rechner/iPad/iPhone ohne Fehler (Kurve auf volle Breite
  korrigiert). app-v2.js v=226, style-v2.css v=117.
- Ziel / Scope / Nicht-Scope: Reichweiten-Ansicht um Facebook-Tageskurve, Top-Reels/Beitraege, Zielgruppe und
  geschaetzte Einnahmen erweitern (Desktop, iPad 820, iPhone 402). Waechter: liefert eine Metrik zweimal hintereinander
  einen Fehler oder faellt der Zugang aus, eine Meldung per Outbox (einmal je Metrik, kein Dauerfeuer).
- Gate: headless geprueft auf drei Breiten; Sichtabnahme CEO; Gegenprobe Waechter (kuenstlicher Fehler -> genau eine
  Meldung).
- Verifikation: `notifications/log.jsonl` enthaelt nach dem Gegenprobe-Lauf genau einen Eintrag fuer die Test-Metrik.
- Dry-Run: Anzeige erst lokal mit Testdaten.
- Risiko / Rueckweg: reine Anzeige; Waechter per Schalter aus.
- Abhaengig von / Aufwand / Risiko: MZ1-MZ4 / mittel / niedrig.

### Etappe MZ6 (optional): Ist-Kontakte fuer Kunden-Postings

- Status: gemergt 2026-12-05, Deploy durch CEO; Readback: erste Erinnerung mit Meta-Vorschlag oder Formular
- Ergebnis: Beitraege/Reels/Stories werden mit Link gesichert (Instagram `permalink`, Facebook `permalink_url`, Reels
  `https://www.facebook.com/reel/<id>/`; fehlende Links traegt der naechste Lauf nach). `link_schluessel()` ordnet den am
  Kunden-Posting eingetragenen Link eindeutig zu (Instagram-Kurzcode, Story-Nummer, Facebook-Video/Reel, Facebook-Beitrag;
  Reel auch ueber seinen Beitrag). `posting_vorschlag()`: Messpunkt 7 = letzter Stand bis Tag 7 (sonst erster danach),
  30 = Endstand mit 28-30 Tagen, Story = letzter Stand; `posting_werte()` uebertraegt auf die Felder je Format (Reel/Story:
  Aufrufe, Bild-Post: Impressionen = Metas Views). `GET /api/crm/postings/{pid}/meta-vorschlag`; Formular „Kennzahlen
  eintragen“ fuellt vor (gespeichert erst mit „Kennzahlen speichern“, Quelle `meta`); Telegram-Erinnerung nach 7 Tagen zeigt
  die Zahlen mit „✅ Meta-Zahlen uebernehmen“ (`pkm:`) oder „📷 Lieber Screenshot“. Screenshot-Weg unveraendert; Postings auf
  fremden Konten bekommen keinen Vorschlag. Trockenlauf echte Daten: 28/28 Instagram- und 25/25 Facebook-Beitraege mit
  Link, Zuordnung Reel/Reel/Bildbeitrag korrekt. Tests 7 neu (31 + Postings), Gegenproben rot; headless Rechner/iPhone.
- Ziel / Scope / Nicht-Scope: liegt ein Kunden-Posting (PROJEKTBERICHT) auf der eigenen Seite/dem eigenen Konto, schlaegt
  LUNA nach 7 bzw. 30 Tagen die Kennzahlen aus MZ2/MZ3 vor (Bestaetigen per Knopf); Screenshot-Weg bleibt.
  TKP-Abrechnung nutzt weiterhin nur bestaetigte Werte.
- Gate: Tests; ein echtes Posting zeigt den Vorschlag mit denselben Zahlen wie die Business Suite.
- Verifikation: Ereignis `posting_kennzahlen` erst nach Bestaetigung, mit Quelle `api`.
- Risiko / Rueckweg: falsche Zuordnung Posting <-> Beitrag -> nur Vorschlag, nie automatisch.
- Abhaengig von / Aufwand / Risiko: MZ2, MZ3 / mittel / mittel.

### Etappe MZ7: Social-Media-Dashboard auf der Uebersichtsseite (CEO 2026-12-05, nachtraeglich aufgenommen)

- Status: abgenommen 2026-12-07 (Sichtabnahme CEO)
- Ziel / Scope: CEO „Baue mir bitte gleich noch ein Dashboard der Social-Media Zahlen auf der Uebersichtsseite von Social
  Media ... aufnehmen und dann bauen, wenns rein passt“. Passt in diese Roadmap (nur Anzeige der gesicherten Meta-Zahlen).
- Ergebnis: `dashboard()` (letzte 7 ganze Tage gegen die 7 davor, Aufrufe je Tag 28 Tage je Plattform, Follower-Stand,
  bester Beitrag der Woche, Einnahmen-Schaetzung laufender Monat und Vormonat) in `GET /api/reichweite/meta`; Einnahmen
  dort und in MZ5 nur fuer Nutzer mit Recht „finanzen“ (serverseitig entfernt). Startseite Social-Media: vier Kennzahlen
  (Follower gesamt inkl. TikTok/YouTube aus den Reichweiten, Aufrufe 7 Tage, Interaktionen 7 Tage, neue Follower netto,
  je mit Vorwoche), Kurve Aufrufe je Tag Facebook/Instagram (zwei Reihen, gemeinsame Skala, Legende, Hover je Tag),
  „Diese Woche“ (bester Beitrag mit Link, Einnahmen), Knopf „Alle Zahlen“. Tests 3 neu (34), Gegenproben rot (auch
  Rechte); headless Rechner/iPad/iPhone ohne Fehler (Vergleichs-Hinweis gekuerzt, ragte ueber den Rand).
- Nachtrag 2026-12-05 (CEO: „zeig auch die Engagement Rate ... neben der Gesamtfollowerzahl“): Kachel „Follower &
  Engagement“ -- Engagement-Rate = Interaktionen je Beitrag / Follower, Mittel ueber die Beitraege der letzten 30 Tage
  (ohne Stories, ohne Beitraege von heute/gestern), je Plattform und gesamt (gewichtet nach Beitraegen). Interaktionen:
  Instagram `total_interactions`, Facebook Likes + Kommentare + Shares. Echte Werte am 05.12.: Instagram 3,16 %
  (23 Beitraege), Facebook 1,04 % (19), gesamt 2,6 %. Branch `ai/meta-engagement`.

### Etappe MZ8: Engagement-Rate taeglich und je Inhalt (CEO 2026-12-05, nachtraeglich aufgenommen)

- Status: verifiziert 2026-12-06 (erster Tageswert `engagement` Plattform `alle` im Nachtlauf 05:03)
- Ziel: CEO „Tracke die Engagement-Rate bitte jeden Tag und speichere sie in der Historie. Wenn du kannst, dann gern auch am
  Content, also an jedem Video, Reel, Beitrag, Story usw.“
- Ergebnis: `engagement_sichern()` schreibt je Tag den Wert der Startseite (gesamt, Instagram, Facebook, Anzahl Beitraege)
  als Ereignis `engagement` (Plattform `alle`) in `meta_zahlen/log.jsonl` -- im Nachtlauf nach Facebook und Instagram und
  nach den Abruf-Knoepfen, je Tag nur bei geaendertem Wert. Jede Sicherung eines Beitrags/Reels/Videos/einer Story traegt
  `interaktionen`, `er_follower` (Interaktionen / Follower zum Zeitpunkt der Sicherung) und `er_reichweite`
  (Interaktionen / erreichte Konten bzw. Zuschauer). Anzeige: Kachel „Engagement-Rate · Verlauf“ (90 Tage, gesamt/
  Instagram/Facebook), Raten an den Top-Beitraegen, Story-Engagement, auf der Startseite der Vortag. Historie beginnt mit
  dem ersten Lauf (rueckwirkend nicht belastbar: Follower-Stand frueherer Tage fehlt). Tests 3 neu (37), Gegenproben rot;
  headless Rechner/iPad/iPhone (Legende umbricht, gleiche Farbe Gesamt/Facebook behoben).
- Der Vorschlag „Dashboard-Ausbau“ (Bausteine 1-8 aus der Recherche) wird damit zu **MZ9** und wartet auf die Auswahl des CEO.

### Etappe MZ10: Zahlen nachfuehren, bis Meta nichts Neues mehr liefert, mit Historie je Beitrag (CEO 2026-12-05)

- Status: verifiziert 2026-12-06 (Pruefplan nach Nachtlauf und Stundenlaeufen: 179 Beitraege, 0 Fehler, Waechter leer)
- Ziel: CEO „grundsaetzlich alle Zahlen ... solange updaten, bis du von der Schnittstelle keine neuen Zahlen mehr zum
  jeweiligen Post bekommst“ und „die Zahlen nicht ueberschreiben, sondern jeden neuen Stand festhalten ... Historie“.
- Ergebnis: `Pruefplan` (`meta_zahlen/pruefplan.json`): jeder Beitrag/Reel/Video bis Tag 8 taeglich, bis Tag 30 alle
  3 Tage, bis Tag 90 woechentlich, danach monatlich; **fertig**, wenn ein Beitrag aelter als 30 Tage dreimal hintereinander
  unveraendert ist oder Meta dreimal keine Daten mehr liefert. Aeltere, noch nicht fertige Beitraege werden auch ohne
  Medienliste weiter abgefragt (IDs aus dem eigenen Speicher). Hoechstens 200 Abrufe je Plattform und Nacht, Rest folgt.
  Stories weiter stuendlich bis zum Ablauf. **Historie:** jeder neue Stand ist ein eigener Eintrag mit `stand_am`
  (append-only, nie ueberschrieben; unveraenderte Staende nicht doppelt) -- `beitrag_verlauf()` und
  `GET /api/reichweite/beitrag/{plattform}/{id}` liefern alle Staende fuer Diagramme je Posting. Raten (MZ8) je Stand.
  Anzeige: Hinweis „Nachfuehrung: … laufend, … fertig“ unter den Top-Beitraegen. Abruf-Knoepfe bleiben beim alten Fenster
  (schnell); nachgefuehrt wird nachts. Tests 6 neu (43), Gegenproben rot.
  Trockenlauf echte Daten (erster Lauf mit leerem Pruefplan): Facebook 79 Beitraege / 155 Abrufe / 77 s, Instagram 100 / 167 /
  80 s, keine Fehler, Obergrenze nicht erreicht.

### Etappe MZ11: engere Abstaende ueber den Tag, Speicher aufteilen, Story-Fix (CEO 2026-12-06)

- Status: deployt 2026-12-06, verifiziert: erster Stundenlauf 00:17 -- Pruefplan 132 Beitraege (Facebook 79, Instagram 53), `beitraege/2026-12.jsonl` 153 Staende (alle mit `zeit` und Raten), Index 156 Inhalte, Waechter leer, `log.jsonl` ohne neue Beitragsstaende
- Ziel: CEO-Idee „engerer Intervall ... ueber den Tag verteilt“, Go „stuendlich in den ersten 24 Stunden“.
- Ergebnis: Pruefplan rechnet mit Uhrzeit (Veroeffentlichung `zeit` + Pruefzeitpunkt): erste 24 h stuendlich, bis 48 h
  alle 2 h, bis 7 Tage alle 6 h, bis 30 Tage alle 3 Tage, bis 90 woechentlich, danach monatlich (Viertelstunde Spiel).
  `nachfuehren()` laeuft stuendlich im Story-Takt des Bots (ausser 5 Uhr = Nachtlauf), nur Beitraege (keine
  Kontozahlen), erste Seite der Medienlisten plus bekannte aeltere. Bremse: Metas Auslastungsanzeige (Antwortkopf
  `X-Business-Use-Case-Usage`) -- ab 50 % keine weiteren Beitraege in diesem Lauf; harte Obergrenze 500 je Plattform und
  Lauf (vorher 200). **Speicher:** Staende von Beitraegen/Stories in `meta_zahlen/beitraege/JJJJ-MM.jsonl` (append-only,
  Backup als Ordner), Index `meta_zahlen/beitraege_letzte.json` (neuester Stand je Inhalt, bei Verlust neu aufgebaut);
  Anzeigen lesen nur Log + Index, die Historie nur bei Bedarf; Altbestand aus `log.jsonl` wird mitgelesen (keine
  Umschreibung von Live-Daten). Jeder Stand traegt `zeit` (Veroeffentlichung) und `ts` (Sicherung) -> Anlaufkurve je
  Posting. „Not enough viewers“ (frische Inhalte) ist kein Fehler mehr (Waechter schwieg sonst nicht). Trockenlauf echte
  Daten (Kopie): Index 76 Inhalte < 0,1 s; Stundenlauf mit leerem Pruefplan 185 Abrufe / 85 s, keine Fehler, Meta-
  Auslastung 1 %. Tests 4 neu (47), Gegenproben rot.

### Etappe MZ9: Dashboard-Ausbau (Bausteine 1, 2, 3, 5, 6) und Detail je Posting (CEO 2026-12-06)

- Status: abgenommen 2026-12-06 (deployt, NAS verifiziert, CEO-Sichtabnahme bestanden)
- Ziel: CEO „Go für MZ9 mit 1, 2, 3, 5 und 6, Diagramme und Details aber erst nach Anklicken des jeweiligen Postings“.
- Neue Abrufe: Instagram je Tag und im Fenster Aufrufe/Reichweite nach Follower/Nicht-Follower und Aufrufe/Interaktionen
  nach Format (Reel, Bildbeitrag, Karussell, Story); jede Nacht zusaetzlich **Metas eigener 7-Tage-Wert** (Ereignis
  `fenster7`, jede Person einmal gezaehlt -- Tagessummen unterschaetzten den Nicht-Follower-Anteil: 56 % statt 79 %);
  Facebook Aufrufe je Tag nach Follower/Nicht-Follower (`is_from_followers`; Reichweite gibt es so nicht).
- `dashboard_ausbau()` in `GET /api/reichweite/meta` (`ausbau`): 1 Neue Leute (Anteil Nicht-Follower, 8 Wochen),
  2 Format-Mix (Instagram 7 Tage aus Kontowerten, Facebook aus den Beitraegen der letzten 28 Tage), 3 Qualitaet je 1.000
  Erreichte (Instagram aus dem 7-Tage-Wert, Facebook je 1.000 Zuschauer; gegen den Schnitt der 4 Wochen davor),
  5 Geld je 1.000 Aufrufe (Facebook, 6 Monate; nur mit Finanzrecht), 6 Wachstum (Follower je Tag 90 Tage, netto je Woche).
  Startseite Social-Media: Kacheln „Neue Leute erreicht“, „Format-Mix“, „Qualitaet je 1.000 Erreichte“, „Geld je 1.000
  Aufrufe“, „Follower-Wachstum“. **Detail je Posting** erst per Klick (Top-Beitraege, „bester Beitrag“): ganzseitig mit
  letztem Stand, Kurven Aufrufe/Interaktionen ueber Stunden seit Veroeffentlichung, Zuschauer-Kurve (Facebook-Reels),
  Tabelle aller Staende. Staende tragen jetzt `ts_utc` (Alter je Stand eindeutig).
- Echte Daten (Kopie): Instagram 79,1 % der Erreichten Nicht-Follower, Facebook 80,5 % der Aufrufe; Format-Mix und
  Qualitaet ohne Fehler; Vergleichswerte fuellen sich mit den Naechten bzw. dem Nachtragen. Tests 4 neu (51),
  Gegenproben rot; headless Rechner/iPad/iPhone ohne Ueberlauf (Tabelle gekuerzt, Kennzahlen kompakt, Legenden).

### Etappe Rueckblick: aeltere Werte nachtragen (CEO 2026-12-06)

- Status: verifiziert 2026-12-06 (deployt, Probe ueber LUNA-OS = Trockenlauf, geschrieben 10:4x; Readback: Facebook 120 Tage 08.08.-05.12., Einnahmen 365 Tage ab 06.12.2025, Instagram 30 Tage 06.11.-05.12., Reichweiten 17 Facebook-Wochen 03.08.-23.11. mit Quelle api)
- Ziel: CEO-Go „Erweiterung und Schreiben“: Facebook 120 Tage, Instagram 30 Tage, Einnahmen 1 Jahr einmalig nachtragen.
- Umsetzung: `facebook_lauf(..., einnahmen_tage=)` und Route `POST /api/reichweite/facebook` mit `einnahmen_tage`;
  neue Route `POST /api/reichweite/instagram/rueckblick` (`tage` 1-30, `probe`), nur der Meta-Lauf ohne die uebrigen
  Schritte des Abruf-Knopfs. Geschrieben wird ueber LUNA-OS (gleicher Code, gleiche Dateirechte), erst Probe, dann echt.
- Erwartet laut Trockenlauf: Facebook 120 Tage (08.08.-05.12.) und 15 neue Wochen 03.08.-09.11. (bisher leer),
  Einnahmen 365 Tage (350 neu), Instagram 30 Tage (06.11.-05.12.). Instagram-7-Tage-Wert gibt es nur fuer heute.
- Tests: `TestApi.test_5_rueckblick` (5 Gegenproben rot).

### Etappe Rueckblick 2: zwei Jahre, schneller, alle alten Beitraege (CEO 2026-12-06)

- Status: umgesetzt 2026-12-06 (Branch `ai/meta-rueckblick2`); Trockenlauf auf NAS-Kopie: Facebook 712 neue/geaenderte
  Tage ab 06.12.2024, 365 neue Einnahmen-Tage, 87 neue Wochen; Instagram 701 Tage, 96 neue Wochen; 2015 alte Beitraege
  (2020-2026), 356 sehr alte ohne Zahlen; keine Handwerte ueberdeckt; ca. 6200 Abrufe in 13 Minuten, Auslastung 1 %.
  Metas Aussetzer („retry later“, `is_transient`) werden jetzt bis zu zweimal wiederholt (`_http`, `TestAussetzer`).
- Ziel: CEO „Go fuer alle drei, erst Trockenlauf ... die Zahlen schneller reinbekommen, dringend“.
- Grenzen bei Meta (Test 2026-12-06): Facebook ca. 2 Jahre, Instagram Reichweite 2 Jahre, Aufrufe/Interaktionen
  mind. 1 Jahr, Konten mit Interaktion ca. 90 Tage, Follows nur fortlaufend; 2471 Instagram-Beitraege seit 2016.
- Umsetzung: `MAX_TAGE` und `IG_MAX_TAGE` = 730. Tempo: Instagram-Kontowerte als Sammelabruf (4 statt 16 Abrufe je
  Zeitraum, bei Fehler einzeln nachgeholt, Fehler-Schluessel wie bisher; gilt auch fuer den Nachtlauf) und im
  Rueckblick 6 Abrufe gleichzeitig (`_zeitraeume`, Grenze/Auslastungsbremse stoppt alle). Fuer Tage aelter als 30 Tage
  gilt 0 als „nicht geliefert“ (Meta gibt fuer zu alte Tage 0 statt nichts). Neue Funktion `ig_alle_beitraege` (Liste
  komplett, nur noch nicht gesicherte, 6 gleichzeitig, sehr alte ohne Zahlen = kein Fehler) und Route
  `POST /api/reichweite/instagram/alle-beitraege`; alte Beitraege ohne `er_follower` (heutige Followerzahl waere
  falsch). Instagram-Rueckblick-Route: bis 730 Tage, alle vollen Wochen des Zeitraums.
- Tests: `TestRueckblick2` (5), `TestApi.test_6_alle_beitraege_route`; 12 Gegenproben rot.
- Geschrieben 2026-12-06 (verifiziert per Readback auf der NAS): Facebook 730 Tage ab 06.12.2024, 365 Einnahmen-Tage,
  87 Wochen; Instagram 701 Tage, 2015 alte Beitraege; Instagram-Wochen nach BF-117-Fix vollstaendig (104 Wochen
  09.12.2024-30.11.2026). Beim Wiederholungslauf am Abend lehnte Meta den aeltesten Tagesabschnitt ab („nur die letzten
  2 Jahre“ -- Meta rechnet ab der Uhrzeit); diese Tage waren vom Vormittag schon gesichert.

### Etappe Rueckblick 3: alle alten Facebook-Beitraege (CEO 2026-12-06)

- Status: umgesetzt 2026-12-06 (Branch `ai/meta-fb-alt`); Trockenlauf auf NAS-Kopie: 2022 Reels/Beitraege (520 Reels
  seit 2022, Beitraege seit 2014), 1943 neu, keine ohne Zahlen, 252 s, Auslastung 1 %.
- Grenze bei Meta (Test 2026-12-06): Reels mit vollen Endwerten bis 2022; Beitraege liefern Werte, „Aufrufe“
  (`post_media_view`) zaehlt Meta aber erst ab ca. Ende 2024 (aeltere 0-13) -> Werte 0 fallen weg.
- Umsetzung: `_fb_reel`/`_fb_post` aus `fb_beitraege` herausgeloest (Verhalten gleich), `_parallel_holen`,
  `fb_alle_beitraege` (beide Listen komplett, Reels nur einmal, nur noch nicht gesicherte, 6 gleichzeitig) und Route
  `POST /api/reichweite/facebook/alle-beitraege` (ohne Engagement je Follower).
- Tests: `TestFbAlle` (3), `TestApi.test_7_fb_alle_beitraege_route`; 11 Gegenproben rot.
- Geschrieben 2026-12-06 (verifiziert per Readback auf der NAS): 1943 alte Facebook-Beitraege (520 Reels, 1359 Fotos,
  41 Videos, 23 Status; 2014-2026), keine Fehler, 271 s.

## Reihenfolge

MZ0 -> MZ1 -> MZ2 -> MZ4 -> MZ5; MZ3 unabhaengig (kann auch vor MZ0); MZ6 zuletzt und optional.

## Dokumentationspflichten

`projekt_changelog.md` (immer), Etappen-Status hier, `ROADMAP.md` (Verzeichnis), `docs/entscheidungs-register.md`
(CISO-Freigabe MZ0, Rechte-Abwahl, Stories), `docs/datenfluesse.md` (neue Abruf-Arten an `graph.facebook.com`, neue
Speicher `meta_zahlen/*`), `docs/bekannte-fehler.md` (Metrik-Brueche), `AGENTS.md` Abschnitt 7 (Ordner `meta_zahlen/`),
`UI.md` (Reichweiten-Ansicht), Backup-Liste (`meta_zahlen/`).

## Gesamtabnahme (abgeschlossen 2026-12-07)

Vorpruefung durch Claude Code am 2026-12-07 (read-only auf der NAS, Belege):
- Nachtlauf 07.12. 05:03: Facebook 16 Tage + Einnahmen, Instagram Tage 04.-06.12., Stand, Zielgruppe, 7-Tage-Wert,
  Engagement; 145 Beitragsstaende (Facebook 66, Instagram 79), 0 Fehler; Waechter leer; Pruefplan 4140 Inhalte.
- BF-115 verifiziert: Montag 07.12. Instagram-Follower fuer die Woche ab 30.11. gespeichert.
- LUNA-OS: `/api/reichweite/meta` 0,7 s (21 KB) trotz zwei Jahren Daten.
- Bestand: Facebook und Instagram je ca. 2 Jahre Tageswerte, 104 Instagram-Wochen, 2015 alte Instagram- und 1943 alte
  Facebook-Beitraege. Nicht lieferbar laut Meta: Stories vor 05.12., Follows rueckwirkend, Konten mit Interaktion
  aelter 90 Tage, Facebook-„Aufrufe“ je Beitrag vor ca. Ende 2024.

Pruefliste CEO:
1. Stichprobe Business Suite gegen LUNA-OS (Woche 30.11.-06.12.) -- **passt** (CEO 2026-12-07).
2. Sichtabnahme MZ7 -- **abgenommen** (CEO 2026-12-07).
3. Facebook-CSV-Export wird nicht mehr gebraucht -- **bestaetigt** (CEO 2026-12-07).
4. MZ0-Rest: alte Rechte -- **bleiben vorerst** (CEO 2026-12-07, stoeren den Betrieb nicht); bei der Erneuerung des
   Datenzugangs (ca. 2027-03-05) abwaehlen.
5. MZ6-Gate -- **Beobachtung** beim naechsten Kunden-Posting (CEO 2026-12-07); To-do `A-71c80e6b` faellig 21.12. 10:00.

## Definition of Done

Facebook-Seite, Reels/Beitraege, Instagram und geschaetzte Einnahmen kommen taeglich automatisch in LUNA-OS an, der
CSV-Export fuer Facebook wird nicht mehr gebraucht, der Waechter ist gegengeprueft, und der CEO hat abgenommen. Der CEO
nimmt ab, Claude Code traegt „abgeschlossen“ ein.

## Folgethemen

- **Dichtes Netz (2026-12-07/08):** taegliche Sicherung jeder Reihe, Nachholen, Luecken-Waechter, Story-Lebenszeichen und
  Abdeckungs-Kachel laufen in `SOCIAL_ZAHLEN_NETZ_ROADMAP.md`.
- **Postings (2026-12-08):** alle Kennzahlen je Beitrag, Text, Vorschaubild und die Seite „Postings“ laufen in
  `POSTINGS_ROADMAP.md`.

- YouTube (Analytics-Schnittstelle inkl. geschaetzter Einnahmen; Zugang ueber Kanal-Konto klaeren), TikTok (Business-
  Schnittstelle, Entwickler-App mit Pruefung), Twitch (nur Live-Werte per Schnittstelle, Verlauf per CSV) -- eigene
  Roadmap nach dieser.
- Werbeanzeigen (`ads_read`), falls Anzeigen geschaltet werden.

## Quellen

- Meta Page-Insights-Aenderungen: https://developers.facebook.com/blog/post/2025/08/15/page-insights-api-updates/
- Graph API v25: https://developers.facebook.com/blog/post/2026/02/18/introducing-graph-api-v25-and-marketing-api-v25
- Graph API v23 (Monetarisierung): https://developers.facebook.com/blog/post/2025/05/29/introducing-graph-api-v23-and-marketing-api-v23/
- v26-Aenderungen: https://social9.com/news/meta-graph-api-v26-changes-all-versions-october-27-2026
- Rechte: https://developers.facebook.com/docs/permissions
- Page Insights: https://developers.facebook.com/docs/graph-api/reference/insights/
- Video Insights: https://developers.facebook.com/docs/graph-api/reference/video/video_insights/
- Instagram-Metriken 2025: https://docs.emplifi.io/platform/latest/home/instagram-insights-metrics-deprecation-april-2025
