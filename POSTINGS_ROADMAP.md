# Roadmap: Postings -- jeder Beitrag mit Herkunft und allen Zahlen

- Status: abgeschlossen
- Stand: 2026-12-08
- Arbeitsbranch: `ai/plan-postings` (Plan); Umsetzung je Etappe auf eigenem Branch `ai/postings-p<n>`
- Basiscommit: `1e767e6`
- Naechster Schritt: keiner -- abgeschlossen 2026-12-08 (CEO-Sichtabnahme „passt“ fuer die Seite Postings und die
  Kopfreihe). Beobachtung erledigt 2026-12-14: `meta_zahlen/` 38 MB (vorher 9,8 MB), 1.153 Vorschaubilder, 1.466 Texte -- unkritisch (To-do `A-19ea469a`);
  Broadcast-Eintragsfeld offen (`SAMMEL_OFFEN_ROADMAP.md` S20).
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur aktuellen Arbeit.
  Sie aktiviert keine Umsetzung automatisch.

## Anlass (CEO, 2026-12-08)

„Baue einen neuen Unterpunkt bei Social Media, wo man die einzelnen Postings, woher sie kommen und die dazugehoerigen Zahlen
sehen kann. Erst danach machen wir die anderen Socials. Mach dich nochmal schlau, was die Schnittstelle alles liefert, und hole
dir ALLE Zahlen, die du bekommen kannst.“ Vorher: Frage, welcher Post wie viele Follower gebracht hat.

## Bestandsaufnahme (read-only, 2026-12-08)

Nachweis: jede Kennzahl einzeln live an eigenen, aktuellen Beitraegen abgefragt (Graph API v25, vorhandene Zugaenge, nur
lesend); Protokoll der Abfrage in der Sitzung, Ergebnis hier. ✓ = liefert Werte, ✗ = von Meta fuer diese Beitragsart nicht
unterstuetzt.

### Instagram

| Kennzahl | Beitrag/Karussell | Reel | Story | heute gesichert |
|---|---|---|---|---|
| views, reach, total_interactions, shares | ✓ | ✓ | ✓ | ja |
| likes, comments, saved | ✓ | ✓ | ✗ | ja |
| ig_reels_avg_watch_time, ig_reels_video_view_total_time | ✗ | ✓ | ✗ | ja (Reels) |
| **follows** (neue Follower durch den Beitrag) | ✓ | ✗ | ✓ | **nein** (nur Stories) |
| **profile_visits** | ✓ | ✗ | ✓ | **nein** (nur Stories) |
| **profile_activity** (Klicks auf Link, Mail, Anruf, Route) | ✓ | ✗ | ✓ | **nein** |
| **facebook_views** (Aufrufe des mitgeteilten Beitrags auf Facebook) | ✓ | ✗ (Meta-Fehler „Fatal“) | ✓ | **nein** |
| **reels_skip_rate** (Anteil, der sofort weiterwischt) | ✗ | ✓ | ✗ | **nein** |
| replies, navigation (mit Aufteilung) | ✗ | ✗ | ✓ | ja |
| impressions, plays, clips_replays_count, video_views | ✗ (seit v22 abgeschaltet) | ✗ | ✗ | -- |

Felder je Beitrag (kein Kontingent): `caption` (Text), `permalink`, `timestamp`, `media_type`/`media_product_type`,
`like_count`, `comments_count`, `media_url`/`thumbnail_url` (Vorschaubild, Adresse laeuft ab), `shortcode`,
`is_shared_to_feed`. Heute gesichert: Link, Zeit, Format -- **kein Text, kein Bild**.

### Facebook

| Kennzahl | Foto | Text/Link | Video | Reel | heute gesichert |
|---|---|---|---|---|---|
| post_media_view, post_total_media_view_unique, post_clicks, post_reactions_by_type_total, post_activity_by_action_type | ✓ | ✓ | ✓ | ✓ | ja |
| **post_clicks_by_type** (Link-/Foto-/sonstige Klicks) | ✓ | ✓ | ✓ | ✓ | **nein** |
| **post_activity_by_action_type_unique** (Personen statt Aktionen) | ✓ | ✓ | ✓ | ✓ | **nein** |
| **post_video_views, post_video_avg_time_watched, post_video_view_time, post_video_complete_views_organic** | -- | -- | ✓ | ✓ | **nein** (Video), teils (Reel) |
| Reel (video_insights): blue_reels_play_count, fb_reels_total_plays, fb_reels_replay_count, post_video_followers (**neue Follower je Reel**), post_video_retention_graph, post_video_social_actions, post_video_likes_by_reaction_type, post_video_view_time | -- | -- | -- | ✓ | ja (alle Standardwerte) |
| post_impressions*, post_engaged_users, post_negative_feedback* | ✗ (von Meta abgeschaltet) | ✗ | ✗ | ✗ | -- |

Felder: am einzelnen Beitrag braucht `message`/`full_picture` ein zusaetzliches Recht (`pages_read_user_content`) -- **ueber
die Beitragsliste kommen sie aber mit**: `/posts` liefert `message`, `full_picture`; `/video_reels` und `/videos` liefern
`description`, `picture`, `length`. Heute gesichert: Link, Zeit, Art -- **kein Text, kein Bild**. Neue Follower je Beitrag gibt
es bei Facebook **nur fuer Reels/Videos** (`post_video_followers`), nicht fuer Fotos und Textbeitraege.

### YouTube (seit N6c)

Heute je Video nur Lebenszeit-Werte aus der Data API (Aufrufe, Likes, Kommentare). **Zusaetzlich moeglich** ueber YouTube
Analytics je Video (`dimensions=video`, gleicher Zugang, keine neue Freigabe): Wiedergabezeit, durchschnittliche
Wiedergabedauer und -anteil, **Abonnenten gewonnen/verloren je Video**, Shares, Playlist-Zugaenge; Text und Vorschaubild aus
der Data API (`snippet.title`, `snippet.description`, `snippet.thumbnails`).

## Ziel

1. Jede Kennzahl, die die Schnittstellen je Beitrag liefern, wird gesichert (append-only, wie bisher je Stand).
2. Unter Social-Media ein neuer Unterpunkt **„Postings“**: alle Beitraege aller Kanaele in einer Liste -- Herkunft (Kanal,
   Format), Datum, Text-Anfang, Vorschaubild, die wichtigsten Zahlen, **neue Follower** wo vorhanden; filtern und nach jeder
   Zahl sortieren; Klick oeffnet den bestehenden Verlauf je Beitrag (`mzBeitragDetail`) mit allen Zahlen.

## Etappen

### P1 Alle Zahlen und Texte holen (mittel, Risiko niedrig)
- Instagram: Beitraege zusaetzlich `follows`, `profile_visits`, `profile_activity` (mit Aufteilung), `facebook_views`; Reels
  zusaetzlich `reels_skip_rate`; Stories zusaetzlich `profile_activity`, `facebook_views`. Jede Kennzahl einzeln abgesichert:
  eine von Meta abgeschaltete Kennzahl darf den Rest nicht verhindern (bekannte Stolperfalle: ein ungueltiger Name laesst
  die ganze Sammelabfrage scheitern) -> Sammelabfrage je Format, bei Fehler einzeln nachholen (wie `_ig_sammel`).
- Facebook: `post_clicks_by_type`, `post_activity_by_action_type_unique`, Videowerte fuer Videos; Text (`message` bzw.
  `description`) und Laenge aus den Listen.
- YouTube: je Video aus Analytics Wiedergabezeit, Dauer, Abonnenten +/-, Shares; Titel und Beschreibung.
- Text je Beitrag wird einmal gespeichert (Feld `text`, gekuerzt auf 500 Zeichen) und bei Aenderung neu.
- Rueckblick: alle bekannten Beitraege einmal mit den neuen Kennzahlen nachholen (Auslastungsbremse wie MZ11).
- Gate: Tests mit Gegenprobe; Readback auf der NAS (je Format mindestens ein Beitrag mit den neuen Feldern).
- **Stand 2026-12-08: gebaut.** Kennzahl-Listen `IG_MEDIEN`/`IG_REELS`/`IG_STORY`, `FB_POST` + `FB_VIDEO` erweitert; robuster
  Abruf `_ig_werte`/`_fb_insights` (bei Code 100 einzeln, BF-124); Profil-Aktivitaet nach Art; Text und Bildadresse aus den
  Listen (`FB_POST_FELDER`, `FB_REEL_FELDER`, Instagram `caption`/`thumbnail_url`/`media_url`); Texte in
  `meta_zahlen/texte.jsonl`; YouTube je Video aus Analytics (`VIDEO_METRIKEN`) + Titel/Beschreibung; Rueckblick
  `meta_zahlen.anreichern` im naechtlichen Luecken-Teil (120 je Plattform und Nacht, neueste zuerst, Engagement je Follower
  alter Beitraege bleibt beim alten Wert, geloeschte gelten als erledigt). Echtprobe auf der NAS mit dem neuen Code (nur lesend,
  Wegwerf-Ordner): alle neuen Kennzahlen kommen, keine Fehler. Tests `orchestrator/tests/test_postings_zahlen.py` (12), 11
  Gegenproben rot.

### P2 Vorschaubilder (klein, Risiko niedrig)
- Metas Bildadressen laufen nach kurzer Zeit ab -> beim ersten Sichten ein kleines Vorschaubild (z. B. 320 px, JPEG) nach
  `meta_zahlen/bilder/` speichern (eigene Inhalte, kein Modell); Backup wie `beitraege/`.
- Speicherbedarf schaetzen und messen (Ziel: unter 50 KB je Beitrag).
- Gate: Test; Readback (Bild je neuem Beitrag vorhanden).
- **Stand 2026-12-08: gebaut.** `inhalte_sichern` laedt einmal je Inhalt (`_bild_laden`, nur `BILD_HOSTS`, nur https,
  hoechstens 8 MB) und verkleinert mit Pillow auf 320 px JPEG (Test: < 50 KB); Ordner `meta_zahlen/bilder/` im Backup
  (`deploy/backup-from-nas.sh`), Netz-Waechter-Eintrag. Echtprobe: Bild von Instagram geladen (206 KB roh).
- **Deploy 2026-12-08 (P1 + P2):** Code und Oberflaeche md5-gleich mit main; erster stuendlicher Lauf 15:30: neue Staende
  mit den neuen Kennzahlen (Instagram-Beitrag und -Story follows/profile_visits/profile_activity/facebook_views; Facebook-Reel
  post_video_followers/laenge_sek/Klicks nach Art; Facebook-Foto Klicks nach Art, Personen je Aktion), 4 Texte, 6
  Vorschaubilder (groesstes 15 KB).

### P3 Unterpunkt „Postings“ in LUNA-OS (mittel, Risiko niedrig)
- Neue Seite unter Social-Media: Liste aller Beitraege, neueste oben; Spalten je nach Breite: Vorschaubild, Kanal + Format,
  Datum, Text-Anfang, Aufrufe, Reichweite, Interaktionen, Engagement, **+Follower**; Filter Kanal/Format/Zeitraum, Sortierung
  nach jeder Zahl; „–“ heisst „liefert dieser Kanal nicht“ (Hinweis per Tooltip).
- Klick -> bestehender Verlauf je Beitrag mit allen gesicherten Zahlen.
- Endpunkt nur lesend (`GET /api/reichweite/postings` mit Filtern, seitenweise).
- **Erst Beispielbilder (iPhone, iPad, Rechner), dann finaler Einbau** (CEO-Regel).
- Gate: Tests mit Gegenprobe, Sichtabnahme CEO.
- **Stand 2026-12-08: gebaut.** Beispiele (iPhone, iPad, Rechner, echte Zahlen der letzten 30 Tage) vom CEO abgenommen
  („passt, bau P3 final ein“). `orchestrator/core/social_postings.py` (`kennzahlen` je Kanal, `liste` mit Filtern, Sortierung,
  Summen, Seiten), Endpunkte `/api/reichweite/postings` und `/api/reichweite/bild/...`, Seite `renderPostings` (Details in
  `UI.md`). Beim Bauen: Story-Formate (IMAGE/VIDEO) immer als „Story“, iPad-Bildspalte fest 64 px, iPhone kurze Beschriftungen.
  Tests `orchestrator/tests/test_postings_seite.py` (7), 8 Gegenproben rot.
- **Deploy 2026-12-08 (P4 + P3):** sieben Dateien md5-gleich mit main, LUNA-OS liefert style v150 / app v257;
  `/api/reichweite/postings` liefert 133 Beitraege der letzten 30 Tage (3.085.779 Aufrufe, 115.792 Interaktionen, +100 Follower)
  mit ersten Texten und Bildern; erster stuendlicher Lauf 16:02: Story-Staende mit den neuen Werten `reposts`, `link_clicks`.
  Seiten- und Kontowerte aus P4 kommen mit dem Social-Lauf am 2026-12-09 ab 05:00.
- **Nachbesserung 2026-12-08 (CEO: „ohne die ganzen Freiflaechen“, Beispiele abgenommen):** kompakte Filterleiste, Beitraege als
  Karten im Raster (Details `UI.md`); zusammen damit die Social-Media-Kopfreihe symmetrisch mit eigener Engagement-Kachel
  (YouTube in der Engagement-Rate). Tests `test_postings_seite.py` (9), 5 Gegenproben rot.

### P4 Alle Konto- und Seitenzahlen jeden Tag (CEO-Anweisung 2026-12-08)
- CEO: „Ich will alle Zahlen, die du von Meta bekommen kannst, jeden Tag speichern, um sehr detaillierte Darstellungen zu
  erreichen. Hol dir Hilfe im Netz … oder ziehe, was du ziehen kannst.“
- Vorgehen: offizielle Meta-Referenzen ausgelesen (IG User Insights, IG Media Insights, Page Insights, Deprecation-Blog
  2025-08-15) und **jede genannte Kennzahl einzeln live an den eigenen Konten abgefragt** (nur lesend): 93 Kennzahlen und
  Aufteilungen liefern Daten, 38 sind von Meta abgeschaltet (u. a. `page_fans*`, `page_impressions*`, `impressions`,
  `page_engaged_users`, `page_consumptions`, `page_negative_feedback`, Tab-/CTA-Klicks, Zeitraeume `last_30_days`/`last_90_days`
  fuer Zielgruppen) oder nur mit Monetarisierungsrecht (`*ad_break*`).
- **Neu gesichert jeden Tag:** Facebook-Seite `SEITE_TAG` (Reaktionen nach Art, Aktionen, aktive Follower, neue Follower
  gesamt/bezahlt/unbezahlt, alle Videoaufrufe nach Art inkl. 30-s-Komplettaufrufe, Wiedergabezeit, neue Unterhaltungen),
  Aufrufe aus Werbung/organisch, Follower nach Land und Stadt (`demografie`, Plattform `facebook`); Instagram-Konto Reposts,
  Website-Klicks, Reichweite/Likes/Kommentare/Saves/Shares je Format, Profil-Klicks nach Art, neue Follower laut Meta,
  Zielgruppe der Interagierenden und der Erreichten (Monat, Woche; Alter, Geschlecht, Stadt, Land); je Inhalt Instagram
  Reposts und Story-Link-Klicks; je Facebook-Beitrag Aufrufe von Followern/Nicht-Followern und aus Werbung, je Video/Reel alle
  Videowerte (Ton an, 15 s, 60 s, Autoplay/Klick, Wiedergabezeit nach Alter/Geschlecht, Region, Land, Verbreitung, beide
  Zuschauerkurven).
- Nicht verfuegbar trotz Versuch: `online_followers` (liefert leer), `crossposted_views` (Meta-Fehler), Werbeunterbrechungen.
- **Stand 2026-12-08: gebaut.** Echtprobe auf der NAS mit dem neuen Code (nur lesend): keine Fehler; Facebook-Seite 40 Werte je
  Tag, Follower nach 45 Laendern/45 Staedten, Instagram-Tag mit allen Format-Aufteilungen, 20 Zielgruppen-Aufstellungen,
  Facebook-Reel rund 130 Werte. Tests `TestP4Alles` (6), 13 Gegenproben rot. Speicherbedarf nach einer Woche messen.

Reihenfolge: P1 -> P2 -> P4 -> P3. Danach die weiteren Kanaele (TikTok, Twitch) -- CEO 2026-12-08.

## Scope / Nicht-Scope

- Scope: eigene Beitraege von Instagram, Facebook, YouTube; nur lesend; vorhandene Zugaenge.
- Nicht-Scope: neue Meta-Rechte (z. B. `pages_read_user_content`, App-Pruefung) -- nicht noetig, die Listen liefern Text und
  Bild; Mitgliederzahl des Broadcast-Kanals (keine offizielle Schnittstelle, 2026-12-08 geprueft); Kommentar-Texte fremder
  Personen; TikTok/Twitch (eigene Planung danach).

## Risiko und Umkehrbarkeit

Nur zusaetzliche Lese-Abfragen und zusaetzliche Felder in append-only-Staenden; alte Auswertungen bleiben unveraendert.
Mehr Abfragen je Nacht -> Metas Auslastungsbremse (MZ11) greift wie bisher. Vorschaubilder sind eigene Inhalte. Rueckbau:
Felder werden einfach nicht mehr geschrieben.

## Gate je Etappe

Tests mit Gegenprobe, volle Suite gruen, Doku-Check gruen; nach dem Deploy Readback auf der NAS; bei P3 Sichtabnahme.

## Dokumentationspflicht

`projekt_changelog.md`, diese Roadmap und `ROADMAP.md`, `docs/datenfluesse.md` (neue Felder, Vorschaubilder, Endpunkt), `UI.md`
(P3), `docs/bekannte-fehler.md` (Funde), `META_ZAHLEN_ROADMAP.md` (Verweis).

## Abschluss (2026-12-08)

P1-P4 live und auf der NAS geprueft, Seite „Postings“ (Karten) und die symmetrische Kopfreihe vom CEO abgenommen („Sichtabnahme
passt“). Zurueckgestellt (CEO: „den Rest sauber zurueckstellen, damit wir uns um die Mitgliedsbeitraege kuemmern koennen“):
Beobachtung des naechtlichen Nachholens und des Speicherbedarfs (To-do `A-19ea469a`, 12.12.), Eintragsfeld fuer die Mitglieder
des Broadcast-Kanals (Entscheidung CEO, Sammel S20).

## Definition of Done

P1-P3 umgesetzt, alle verfuegbaren Kennzahlen je Beitragsart werden gesichert, die Seite „Postings“ ist in drei Groessen
abgenommen, CEO-Abnahme.
