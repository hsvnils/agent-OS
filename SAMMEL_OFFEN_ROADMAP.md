# Roadmap: Sammelliste offener Punkte (Stand 2026-12-08)

- Status: geplant
- Stand: 2026-12-08
- Arbeitsbranch: `ai/sammel-offen` (Anlage); Umsetzung je Punkt auf eigenem Branch bzw. in der Quell-Roadmap
- Basiscommit: `93ec556`
- Naechster Schritt: **zurueckgestellt** (CEO 2026-12-07: erst ein dringendes Thema beheben). Bei Wiederaufnahme
  oben in der Tabelle beginnen; zuerst die CEO-Schritte S01/S02 (Pushes) abfragen, dann S11/S12 (WSL, Cloud Sync).
- Hinweis: Diese Roadmap buendelt nur offene Punkte aus anderen Roadmaps und Fehlern. Sie ist ein Plan, kein Auftrag;
  jeder Punkt wird nur mit CEO-Go umgesetzt. Die Inhalte bleiben in den Quell-Roadmaps, hier steht nur der Ueberblick.

## Anlass (CEO 2026-12-07)

„Bitte merke dir die Aufgaben ... in einer eigenen Roadmap und stelle sie nach hinten. Sobald wir hier bestimmte Punkte
abschliessen, musst du dann auch die Roadmaps, aus denen die Punkte gekommen waren, mit abschliessen.“
Grundlage: Fragerunde vom 2026-12-07 (Buchhaltung ausgenommen) und `strategie/offene-punkte-ceo.md` Abschnitt F.

## Regel: Punkt erledigt -> Quell-Roadmap mitziehen

1. Punkt in der Tabelle auf ✅ setzen (Spalte „Stand“, mit Datum).
2. In der Quell-Roadmap dieselbe Etappe abhaken und `Stand`/`Naechster Schritt` fortschreiben.
3. Steht in Spalte „Abschluss“ **schliesst**, ist der Punkt der letzte offene der Quell-Roadmap: Quell-Roadmap auf
   `Status: abgeschlossen` setzen, Zeile im Roadmap-Verzeichnis von `ROADMAP.md` anpassen, Changelog.
   Bei **Teil** bleibt die Quell-Roadmap offen (dort gibt es weitere Etappen).
4. Erledigte Punkte auch in `strategie/offene-punkte-ceo.md` durchstreichen.
5. Sind alle Punkte ✅, wird diese Sammel-Roadmap selbst abgeschlossen.

`scripts/doku_check.py` prueft das (`pruefe_sammel`):
- Jede genannte Quell-Roadmap muss existieren.
- Ein Punkt ✅ mit „schliesst“, dessen Quell-Roadmap noch offen ist, laesst den Doku-Check rot werden.

## Punkte

Wer: **CEO** = Schritt bei dir, **Claude** = Schritt bei mir, **beide** = erst du, dann ich.

| Nr | Punkt | Wer | Quelle | Abschluss | Stand |
|---|---|---|---|---|---|
| S01 | Glas als Standard: Branch `ai/glas-standard` pushen, dann Merge + Deploy `luna-os`, Pruefung auf der NAS, Roadmap-Abnahme | beide | `LUNA_OS_UI_ROADMAP.md` | schliesst | ✅ 07.12. deployt, CEO-Sichtabnahme ok, Quell-Roadmap abgeschlossen |
| S02 | BF-116 (OFC-Test zwischen 0 und 1 Uhr rot): Branch `ai/bf116-neu` pushen, Merge + Deploy `luna-os` | beide | BF-116 | - | ✅ 14.12. gemergt, deployt und geprueft |
| S03 | Gemini-Schluessel aus der NAS-`.env` entfernen (A20), danach pruefen und Roadmap abschliessen | beide | `CLAUDE_AKTIV_ROADMAP.md` | schliesst | ⏳ Befehl liegt vor |
| S04 | Netzwerk-Wache: Lesekonten in Fritz!Box und DSM anlegen, `.env` eintragen, Neustart; danach ersten Lauf pruefen | beide | `NETZWERK_WACHE_ROADMAP.md` | schliesst | ⏳ Anleitung liegt vor |
| S05 | Resolve-Probe C6: FCPXML in Resolve Free importieren und berichten (C9) | beide | `CUTTER_AUSBAU_ROADMAP.md` | Teil | ⏳ Anleitung liegt vor |
| S06 | Vertragsvorlagen in LUNA-OS je Vorlage auf „geprueft“ setzen (ohne Anwalt freigegeben 07.12.), dann Abschluss | beide | `VERTRAGSWERK_ROADMAP.md` | Teil | ✅ 14.12. vier v2-Vorlagen „geprueft“ und in Kraft; Roadmap bleibt offen: V4 live 15.12., V3 live 15.12.; Abnahme am ersten echten Vertrag (A-41e60f24) |
| S07 | NAS-Haertung A26: Standardseite der Web Station leeren (`web/index.html` umbenennen) | CEO | `OFC_PORTAL_ROADMAP.md` | Teil | ✅ 14.12. geprueft: seit 02.12. Weiterleitung auf hsvinside.de (`index.html`, Original `index.html.synology-original`), Port 80 liefert sie aus |
| S08 | OFC: W3 Impressum/Datenschutz, MP6 Teil A, MP10 Loeschfristen (A25: KAS erledigt, Go erteilt) -- zuerst Stand in den Roadmaps und `strategie/ofc-portal/05-anleitung-mp6.md` lesen | Claude | `OFC_PORTAL_ROADMAP.md`, `HSVINSIDE_WEBSITE_ROADMAP.md` | Teil | ⏳ |
| S09 | Kontakte A18/A19: bestehende Roadmap fortfuehren (K6 nils@-Abgleich mergen/deployen; Absender waehlbar, Standard nils@), K1/K2-Abnahme | beide | `KONTAKTE_ROADMAP.md` | schliesst | ⏳ |
| S10 | A14: Exporte TikTok Studio / YouTube Studio (und Facebook) schicken, dann Import kalibrieren (Gate M3) | beide | `MONETARISIERUNG_ROADMAP.md` | Teil | ⏳ wartet auf Exporte |
| S11 | BF-98: `.wslconfig` um `[wsl2]` / `memory=24GB` ergaenzen, `wsl --shutdown`; danach Dienste und 24 GB pruefen | beide | `FRONTDESK_BACKOFFICE_ROADMAP.md` | Teil | ⏳ Anleitung liegt vor |
| S12 | Doppelte Rohvideos: Cloud-Sync-Richtung von `Dropbox-Medien` in DSM nachsehen, dann robusten Loesch-Mechanismus bauen (nur exakt gleiche SHA-256, je Paar eine Datei behalten, Trockenlauf zuerst; 33 Paare, 1,64 GB) | beide | F4 (`strategie/clip-doppel-2026-12-07.json`) | - | ⏳ wartet auf Cloud-Sync-Richtung |
| S13 | Nachtlauf 08.12. pruefen (Toneffekte, Tabelle, Kontaktbogen), Wochenauswertung N4 am 15.12. (To-do A-2bfde83c) | Claude | `NACHTLAUF_MACO_ROADMAP.md` | schliesst | ✅ 2026-12-15 (abgeschlossen) |
| S14 | Hoerabnahme Toneffekte am naechsten echten Reel, danach Gesamtabnahme | CEO | `CUTTER_ARBEITSWEISE_ROADMAP.md` | schliesst | ⏳ |
| S15 | BF-117 Teil 2: Ursache des HTTP 500 beim ersten Instagram-Rueckblick (Container-Log noetig) | beide | BF-117 | - | ⏳ |
| S16 | MZ6 am naechsten Kunden-Posting (To-do A-71c80e6b, 21.12.); Meta-Datenzugang erneuern 26.02.2027 (A-5f674957) | Claude | `META_ZAHLEN_ROADMAP.md` (abgeschlossen) | - | ⏳ Beobachtung |
| S17 | Social-Zahlen: eine Woche ohne Luecke pruefen und Roadmap abnehmen (To-do A-2f7b3ebe, 15.12.) | beide | `SOCIAL_ZAHLEN_NETZ_ROADMAP.md` | schliesst | ⏳ Beobachtung |
| S18 | TikTok anbinden: Kontotyp in der App nachsehen (Profil -> ☰ -> Einstellungen und Datenschutz -> Konto), dann Weg A/B waehlen, App-Anmeldung, Bau (N6a/N6d/N6e) | beide | `SOCIAL_ZAHLEN_NETZ_ROADMAP.md` | Teil | ⏳ 14.12. Weg A, N6e gebaut (`ai/social-netz-n6e`); wartet auf TikTok-App des CEO (N6d, Sandbox oder Pruefung) | ✅ 15.12. live (Sandbox, erster Lauf ok); Gate 22.12. (`A-33dc4f49`) 
| S19 | Twitch: Bestandsaufnahme wie bei Meta (welche Zahlen, welcher Zugang, Kosten), dann Plan (neu, CEO 2026-12-08) | Claude | `SOCIAL_ZAHLEN_NETZ_ROADMAP.md` | - | ⏳ 14.12. live (erster Lauf ok, 28 Follower); Gate 21.12. (To-do A-d1deb5ed) |
| S20 | Mitglieder des Instagram-Broadcast-Kanals: keine Schnittstelle -- Eintragsfeld + woechentliches To-do bauen? (Entscheidung) | CEO | `POSTINGS_ROADMAP.md` (abgeschlossen) | - | ⏳ wartet auf Entscheidung |
| S21 | Postings: naechtliches Nachholen alter Beitraege und Speicherbedarf pruefen (To-do A-19ea469a, 12.12.) | Claude | `POSTINGS_ROADMAP.md` (abgeschlossen) | - | ⏳ Beobachtung |
| S22 | Saeulen: Soll/Ist je Saeule (Ziele aus „Plan & Meilensteine“ in der Saeulen-Tabelle), Erklaerung wie der Bereich funktioniert und was die naechsten Ziele sind (neu, CEO 2026-12-09: „aktuell fuer mich noch nicht klar“) | Claude | `MONETARISIERUNG_ROADMAP.md` | - | ✅ 2026-12-09 (gebaut, CEO-OK der Beispiele; S22-a Gate waehlbar, Vorgabe Geldziele; S22-b Ist letzter Monat + Ø 3) |

## Nicht-Scope

- Buchhaltung (CEO: wird separat angesehen).
- Zurueckgestellt bis Hardware-Upgrade: Haru, `RECHNER_STEUERUNG_ROADMAP.md`.
- Alles mit Loeschen, Geld, Recht oder Oeffentlichkeit nur mit CEO-Go (`AGENTS.md` 4, 5.4).

## Dokumentationspflicht

Bei jedem erledigten Punkt: diese Tabelle, die Quell-Roadmap, `ROADMAP.md` (bei „schliesst“), `projekt_changelog.md`,
ggf. `docs/bekannte-fehler.md` und `strategie/offene-punkte-ceo.md`.
