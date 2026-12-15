# ROADMAP.md — Vom aktuellen Stand zum selbst-entwickelnden Agenten-Unternehmen

> **Status: GROSSTEILS UMGESETZT & LIVE (Stand 2026-06-26).** Diese Datei ist die **lebende** Roadmap und wird
> bei jeder Phasenaenderung aktualisiert. Ziel: ein 24/7 erreichbarer persoenlicher Assistent (Head of Agents,
> „LUNA") mit Fachabteilungen, die Aufgaben eigenstaendig umsetzen, sich selbst weiterentwickeln und den CEO
> ueber den HoA auf dem Laufenden halten. `AGENTS.md` bleibt kanonisch und uebergeordnet; jede Phase ist ihr
> untergeordnet.
>
> **Live-Stand:** LUNA laeuft 24/7 als Telegram-Bot (Docker, Synology-NAS, Non-root). **Phasen 5–15 umgesetzt.**
> **Aktueller Fokus (HOCH):** Phase 16 — eine taeglich nutzbare **Live-Arbeitsoberflaeche im Browser**.
> Zurueckgestellt: Phase 10b (Telefonie), Cutter „intelligenter machen" (Backlog). **Funktionaler Blocker:**
> Execution braucht Anthropic-Modellzugang (Guthaben/ab 2026-07-01) ODER ein lokales LLM (siehe Abschnitt 9).

## Status-Uebersicht (Single Source of Truth)

| Phase | Thema | Status |
|------:|-------|--------|
| 5  | Live-Kontext & Organigramm | ✅ umgesetzt |
| 6  | Antrags-/Freigabe-Workflow | ✅ umgesetzt |
| 7  | Execution-Engine (Branch+Tests) | ✅ gebaut (wartet auf Modellzugang) |
| 8 / 8.5 | Web-Research + Researcher | ✅ umgesetzt (Brave live) |
| 9  | Innovations-Pipeline | ✅ umgesetzt |
| 10 / 10A | Telegram (Text+Voice) | ✅ live |
| 10b | Telefon-Anruf (Twilio) | 🔲 zurueckgestellt |
| 11 | Gmail + Kalender | ✅ live |
| 12 | Durable Queue + 24/7-Watcher | ✅ umgesetzt |
| 13 | Self-Development-Loop (Apex) | ✅ umgesetzt |
| 14 | Freie Visualisierung (MindMap/Graph/Chart) | ✅ umgesetzt 2026-06-26 |
| 15 | Cutter Agent (Video-Schnitt, lokal auf dem Mac) | ✅ V1+V2 live 2026-06-27 — funktioniert. **Video-KI Opt-in-Pilot 2026-07-03** (`cutter/gemini_video.py`, `--video-ki`/`CUTTER_VIDEO_KI=1`, Default AUS): Gemini sieht die Clips an (statt nur Transkript) fuer die Reihenfolge — Aktivieren = CEO-Tor (Clips zu Google, Paid-Tier). **Szenenbewusster B-Roll-Schnitt 2026-07-03** (`ffmpeg_ops.szenen_zeiten`, Default AN, lokal/gratis via ffmpeg -- kein OpenCV; `--ohne-szenen`/`CUTTER_SZENEN=0`): B-Roll-Ausschnitt auf die laengste Szene statt blind „ab 20 %". Weiteres „intelligenter machen" = Backlog |
| 16 | **LUNA-OS (Browser-Arbeitsoberflaeche)** | ✅ **VOLL LIVE 2026-06-27** -- LAN + **HTTPS extern** (`https://os.hanserautisch.synology.me`, ein Lesezeichen ueberall), Login, Mond-Orb/Chat, agentisches Mehr-Info, Detailansicht, Mobil, echte Umlaute, futuristisches Design, Sprach-Kontextbefehle |
| 17 | **LUNA bedient den Rechner / Live-Co-Working** (Computer-Use; paralleles Arbeiten im Gespraech -- ich sehe, sie setzt um, justiert per Sprache, schlaegt vor; z. B. XMind/Mail) | 🔄 **Umbau auf Windows (MACO470) aufgenommen 2026-09-25** — macOS-MVP (M1–M4, M5/M6 teilweise) bleibt Referenz; Plan W1–W7 im Abschnitt |
| 18 | **HCC -> LUNA-OS Konsolidierung** (EIN System = LUNA-OS; nilshubv2/Worker stillgelegt; Supabase = DB; content_ops/CRM/Team/Cutter als LUNA-OS-Apps; Team-Auth/Rollen) | ✅ **K0-K6 KOMPLETT 2026-07-02** -- nur noch 10 LUNA-Tabellen, Vercel/Worker weg; `HCC_INTEGRATION_ROADMAP.md` |
| 19 | **CRM-Akte: Mail-Tracking** (Gmail-Mails je Unternehmen in die CRM-Akte) | ✅ **gebaut 2026-07-03** (`core/crm_mail.py`, quelle='mail', L1-Loop im Bot-Poll; luna-telegram-Neustart fuer den Tick) |
| 20 | **Kanaluebergreifende Nachrichten-Timeline** (Instagram/Mail/Telegram chronologisch) | ✅ **gebaut 2026-07-03** (`CrmStore.timeline`, `/api/crm/timeline`, LUNA-OS-App „Timeline" mit Kanal-Badges) |
| 21 | **Cybersecurity-Agent** (CISO-Ausbau: Zugriffe verhindern · Luecken finden · Luecken schliessen) | ✅ **gebaut 2026-07-03** (`core/security_agent.py`, Checks Secret-Hygiene/Hardening/Dependencies; L1 melden + L2 Antrag; Tool `sicherheits_audit`; gated Loop `SECURITY_AUDIT_ENABLED`; kein Auto-Change = CEO-Tor) |
| 22 | **CISO-Agent ausbauen** (Static-Security-Scan nach SkillSpector-Muster) | ✅ **Kern fertig 2026-07-03** (AST-Code-Scan + Risiko-Score 0-100; OSV.dev-Check der Dockerfile-Pins; unser Code + Pins = 0 Funde). **Inkr.4+5 fertig 2026-07-03:** erweiterte Injection-Muster (`input_guard.py`: jailbreak-persona, neue-anweisung, chat-template-token, kodierte-nutzlast) + **SARIF-2.1.0-Export** (`nach_sarif`/`SecurityAgent.sarif`; Tool-Flag `sicherheits_audit(sarif=true)`). **Inkr.3 fertig 2026-07-03:** Taint-Tracking (`analysiere_taint`/`_check_taint`) -- meldet Fluesse extern/Parameter -> Code-Sink (eval/exec/os.system/shell), praeziser als der grobe AST-Scan; unser Code = 0 Funde. **Phase 22 = vollstaendig.** |
| 23 | **Haertung externer Eingaben** (Prompt-Injection-/PII-Filter fuer Mail/DM/Web) | ✅ **fertig 2026-07-03** (`core/input_guard.py` verankert in **Mail** (`crm_mail`) + **Web-Recherche** (`web_research._finish`) + **Instagram-DMs** (`crm.verarbeite_eingang`); Injection-Marker + Untrusted-Boundary + **CISO-Meldung bei Verdacht** = Bruecke zu Phase 21) |
| 24 | **Skill-/Charta-Standard + gepruefter Skill-Import** (Agent-Skills-Format + Erfolgsmetriken je Charta; Import via Phase-22-Gate) | ✅ **fertig 2026-07-03** — (c) Skill-Security-Gate `core/skill_gate.py` (AST/Injection/Shell-Scan, Verdikt bestanden\|pruefen\|abgelehnt + Score, SARIF, Tool `skill_pruefen`, fuehrt nie aus); (a) Format-Standard `governance/skill-standard.md` + Validator `core/skill_format.py` (skill-card-Frontmatter, dependency-frei); (b) **Erfolgsmetriken & Deliverables** in `_TEMPLATE.md` + allen 18 Charten (CEO-freigegeben mit Diff, AGENTS.md 3.3) |
| 25 | **Execution-Sandbox-Policy** (deklarativ; Blaupause fuer Phase 17, aus OpenShell/NemoClaw) | 🟡 **Blaupause fertig 2026-07-03** — Policy-Engine `core/sandbox_policy.py` (Datei/Netz = default-deny allow-list, Prozess = deny-list, Traversal-Schutz, creds_env_only), Default `governance/sandbox-policy.json`, Doku `governance/sandbox-policy.md`, Tool `sandbox_check`. **Live-Enforcement** greift erst mit Phase 17 (daran gekoppelt) |
| 26 | **Gedaechtnis: Vektor-Recall + Trajektorien-Lernen** (optional, aus MemPalace/ruflo) | ✅ **umgesetzt 2026-07-03** (dependency-frei, local-first): (a) **BM25-Ranking** `core/ranking.py` -> `Brain.suchen` aufgewertet (Term-Frequenz + IDF + Doc-Laenge statt Set-Overlap); (b) **Trajektorien-Store** `core/trajektorien.py` ("was hat funktioniert", BM25-Recall) + Tools `erfahrung_merken`/`erfahrung_abrufen`. **Bewusst KEINE** neuronalen Embeddings (Widerspruch zu token-frugal + keine Ausleitung) |

**Quer dazu live:** Notifier, Briefings (08:00/20:00), Self-Maintenance/Healing, CFO-Kostenerfassung,
Multi-Provider-Fallback (Gemini/OpenAI), Non-root-Container, zentrales Aktivitaetsprotokoll (adc5).

**Entwicklungs-Roadmap (2026-07-08):** Jeder vom CEO **freigegebene** Antrag landet automatisch auf einer
eigenen Entwicklungs-Roadmap (`core/entwicklungs_roadmap.py` -> `entwicklung/roadmap.jsonl` + gerendertes
`entwicklung/roadmap.md`, Live-Daten auf der NAS). Einziger Schreibpfad ist der Hook in `Antraege.freigeben()`
-> nur nach CEO-Freigabe, **nie autonom**. Zwei Abruf-Wege: **Claude Code** per SSH (`ssh luna-nas cat
…/entwicklung/roadmap.md`) und **Web** in LUNA-OS (App-Kachel „Roadmap", `GET /api/entwicklungs-roadmap`,
read-only). Claude Code arbeitet Punkte ab und markiert sie via CLI als umgesetzt. LUNA setzt nichts mehr
selbst im Hintergrund um. (Alle Vorschlaege + Entscheidungen bleiben ohnehin vollstaendig im `antraege`-Store.)

**Design-Prinzip fuer ALLE autonomen Schleifen -- Loop Engineering:** Neue Loops (Watcher, Briefings,
Self-Dev, Investment-Screen, kuenftig content_ops-Fuetterung) werden nicht als Einzel-Prompts, sondern als
**Loop** entworfen: Ziel (messbar) · Trigger · Lauf · Verifikation/Eval (Maker/Checker) · Stop-Bedingung --
plus Autonomie-Treppe **L1→L2→L3** und Kostenrahmen je Loop. Verbindlich in `governance/autonomie-stufen.md`
(Grundidee: „den Loop entwerfen, der den Agenten ansteuert", statt jeden Prompt von Hand; Osmani u. a., 2026).

## Roadmap-Verzeichnis

Diese Datei ist die **Master-Roadmap**. Neue Roadmaps entstehen nach `governance/roadmap-workflow.md`
(`<THEMA>_ROADMAP.md` im Root, Pflicht-Header, Go pro Etappe) und werden **hier eingetragen**;
`scripts/doku_check.py` prueft, dass jede `*_ROADMAP.md` hier steht.

| Roadmap | Thema | Art |
|---|---|---|
| `SOCIAL_ZAHLEN_NETZ_ROADMAP.md` | Dichtes Netz fuer Social-Media-Zahlen: jede Zahl jeden Tag sichern, Nachholen/Nachversuch, Luecken-Waechter mit Nachtrag, Abdeckung in LUNA-OS, TikTok/YouTube (Planung) | zurueckgestellt (2026-12-08; N1-N5 + YouTube live, Wochenpruefung 15.12., TikTok/Twitch in Sammel S18/S19) |
| `POSTINGS_ROADMAP.md` | Postings: jeder Beitrag (Instagram, Facebook, YouTube) mit Herkunft und allen Zahlen, die die Schnittstellen liefern (inkl. neue Follower je Beitrag, Text, Vorschaubild); neuer Unterpunkt „Postings“ unter Social-Media | abgeschlossen (2026-12-08; Beobachtung To-do A-19ea469a, 12.12.) |
| `UI_FEINSCHLIFF_ROADMAP.md` | LUNA-OS Feinschliff: leere Flaechen und Asymmetrien auf allen Seiten (80 Ansichten, iPhone + Rechner gemessen), 12 Befunde, Etappen F0-F7 | abgeschlossen (2026-12-07, CEO-Sichtabnahme: F0-F7) |
| `SAMMEL_OFFEN_ROADMAP.md` | Sammelliste offener Punkte vom 2026-12-07 (16 Punkte, je mit Quell-Roadmap); erledigter Punkt zieht die Quell-Roadmap mit (Doku-Check `pruefe_sammel`) | geplant -- zurueckgestellt (CEO 2026-12-07: Dringendes zuerst) |
| `META_ZAHLEN_ROADMAP.md` | Meta-Zahlen automatisch: Facebook-Seite, Reels/Beitraege, Instagram (aktuelle Metriken, Zielgruppe, Stories), geschaetzte Facebook-Einnahmen, Metrik-Waechter | abgeschlossen (2026-12-07, CEO-Gesamtabnahme) |
| `LUNA_GOOGLE_KONTO_ROADMAP.md` | Eigenes Google-Konto fuer LUNA (Gmail, Kalender, Drive, Sheets), hanserautisch@gmail.com entkoppeln | abgeschlossen (2026-09-28) |
| `BETRIEB_ROADMAP.md` | Betrieb und Qualitaet aus der Antrags-Durchsicht: Ideen-Laeufe entruempeln, Changelog-Check, Betriebs-Monitoring Ende-zu-Ende, Datenschutz-Check KI | abgeschlossen (2026-11-15, CEO-Sammelabnahme) |
| `PROJEKTZEITEN_ROADMAP.md` | Projektzeiten als Stundenzettel (Tag, Ein/Aus, Taetigkeit, Summen, Korrektur) und optional in der Rechnung | abgeschlossen (2026-12-07, CEO-Sammelabnahme) |
| `PROJEKTBERICHT_ROADMAP.md` | Postings je Position, Kennzahlen-Erinnerung nach 7 Tagen per Telegram-Screenshot, Projektbericht und Status „abgeschlossen“ | abgeschlossen (2026-12-07, CEO-Sammelabnahme) |
| `BELEGVERFOLGUNG_ROADMAP.md` | Belegverfolgung: verbundene Belege je Belegart als Zeitstrahl (vorher/nachher), zum Oeffnen | abgeschlossen (2026-11-15, CEO-Sammelabnahme) |
| `DIGITALER_BELEG_ROADMAP.md` | Digitaler Beleg: jeder Beleg in LUNA-OS als Belegblatt (Anschrift, Positionen, Summen, Stempel), Variante A | abgeschlossen (2026-11-15, CEO-Sammelabnahme) |
| `KONZEPT_MAPPE_ROADMAP.md` | Konzept-Mappe je Vorgang: Briefing, Ideen, Skript je Posting, Shotlist + Drehplan, Kunden-Freigabe, PDF | abgeschlossen (2026-12-07, CEO-Sammelabnahme) |
| `VERTRAGSWERK_ROADMAP.md` | Vertragswerk: Vorlagen-Bibliothek (AGB, Kooperation, Nutzungsrechte, NDA), Vertrag je Auftrag, AGB am Angebot | in Umsetzung (V1+V2 fertig, Vorlagen v2 seit 2026-12-14 „geprueft“ ohne Anwalt; V4 live 2026-12-15; V3 live 2026-12-15, Abnahme am ersten echten Vertrag offen) |
| `CLO_AUSBAU_ROADMAP.md` | CLO-Ausbau: Skills (Werbekennzeichnung, AGB, Nutzungsrechte, Musik, § 19 UStG, KI-Kennzeichnung, Club-/Markenrechte), Rechtsquellen mit Stand, Beobachtung, Pruef-Lauf der Vertragsentwuerfe | abgeschlossen (2026-11-15, CEO-Sammelabnahme) |
| `AGENTEN_AUSBAU_ROADMAP.md` | Agenten-Ausbau: Bestandsaufnahme aller Agenten, Nutzung messen, Skills/Quellen fuer Geschaefts- und Betriebsagenten, Watcher, Rand-Agenten, Charten | abgeschlossen (A1-A6 live 2026-10-05) |
| `FACHAGENTEN_ROUTING_ROADMAP.md` | Fachagenten-Routing: LUNA bestimmt die zustaendige Abteilung selbst, Zustaendigkeitskarte, Geschaeftsregeln lesbar, Zaehlung inkl. Werkzeuge, Routing-Test | abgeschlossen (2026-10-05) |
| `ANGEBOT_PRAESENTATION_ROADMAP.md` | Canva-Praesentation (DE/EN, je Angebot waehlbar) in Angebots-PDF, digitalem Beleg und Mailtext | abgeschlossen (2026-10-05) |
| `VIDEOGRAF_ROADMAP.md` | Videograf-Berater als Agent 17: Charta (CEO-Tor), 5 Skills, Vorschlaege per Knopf in der Konzept-Mappe und im Chat | abgeschlossen (2026-10-05) |
| `TEXTBAUSTEINE_MAILVERSAND_ROADMAP.md` | Textbausteine mit Signatur fuer 6 Belegarten (auch Gmail-Versand) und Knopf „Im Mail-Programm oeffnen“ (Apple Mail iPhone/Mac, Outlook MACO470) | abgeschlossen (T1-T3, T5 live; T4 Geraete-Abnahme gestrichen 2026-10-05) |
| `CONTENT_PLAN_ROADMAP.md` | Content-Plan als Kalender (eigene + Kunden-Postings, Drehtermine, Anlaesse; Monat/Woche/Liste) | abgeschlossen (C1-C3 live 2026-10-05, C4 Spielplan gestrichen) |
| `MAILVERSAND_ALLINKL_ROADMAP.md` | Kundenmails ueber All-Inkl (luna@hanserautisch.de) statt Gmail, inkl. Antworten per IMAP | abgeschlossen (2026-11-15, CEO-Sammelabnahme) |
| `BELEG_EINE_EBENE_ROADMAP.md` | Beleg in einer Ebene: Formular an der Stelle des Blatts (gesperrt nur lesen) + Umschalter Vorschau; Angebot, Auftrag, Rechnung | abgeschlossen (2026-10-07, vorerst abgenommen) |
| `BELEG_BEARBEITBAR_ROADMAP.md` | Belege bis zum Versand bearbeitbar, mit dem Versand festgeschrieben, danach nur „Bearbeiten“ mit Begruendung (Auftrag, Angebot, Rechnung) | abgeschlossen (2026-10-07, vorerst abgenommen) |
| `VORSCHLAGSPAUSE_ANBIETER_ROADMAP.md` | Investment-Vorschlaege systemweit pausieren (Tracking laeuft weiter) und Liste aller Anbieter/Datenquellen mit Kostenhinweis | abgeschlossen (P1+P2 live 2026-10-06, P3 live 2026-10-07) |
| `KOPFZEILE_SUCHE_MENUE_ROADMAP.md` | Kopfzeile: Suchleiste mit Vorschlaegen, Aufklapp-Menues bei Maus-Over, Hell/Dunkel + Orb/Hologramm in die Einstellungen, LUNAs Portrait als Logo | abgeschlossen (2026-11-15, CEO-Sammelabnahme) |
| `EINWILLIGUNG_AUFNAHMEN_ROADMAP.md` | Einwilligung in Video-/Bildaufnahmen: Vorlage im Vertragswerk, Unterschrift mit dem Apple Pencil am iPad, PDF je Person am Auftrag, Kopie und Widerruf | abgeschlossen (2026-10-09, CEO-Abnahme am iPad) |
| `ZEITERFASSUNG_GRUND_ROADMAP.md` | Grund der Arbeitszeit (Dreharbeiten, Postproduktion & Schnitt …) und Zeiten nachtragen im OS und per Telegram | abgeschlossen (2026-12-07, CEO-Sammelabnahme) |
| `PARTNERLISTE_ROADMAP.md` | Liste potenzieller Partner und Kunden (Ideen), Erfassung per Telegram, Anschreiben ueber die Vorstellungs-Mail | abgeschlossen (2026-12-07, CEO-Sammelabnahme) |
| `NETZWERK_WACHE_ROADMAP.md` | Netzwerk-Wache: Fritz!Box (neue Geraete, Portfreigaben, Firmware), NAS (Anmeldungen, Updates, Platten), Zertifikat/DDNS -- nur lesen und melden | in Umsetzung (N1-N3 gebaut 2026-10-10, wartet auf Konten) |
| `EMPFAENGER_MEHRERE_ROADMAP.md` | Mehrere Empfaenger beim Versand (Adressen der Firma anhaken, weitere von Hand, CC, BCC) in allen Versanddialogen | abgeschlossen (2026-12-07, CEO-Sammelabnahme) |
| `MODELL_RADAR_ROADMAP.md` | Modell-Radar: Hersteller-News (Feeds/Seiten), Artificial-Analysis-Vergleich, Vorschlaege fuer Modellwechsel (nie automatisch) | abgeschlossen (2026-12-07, CEO-Sammelabnahme) |
| `SKILL_WERKSTATT_ROADMAP.md` | Skill-Werkstatt: Skill-Radar (nur Ideen), Luecken aus eigener Arbeit, eigene Skills mit Pruffaellen bauen und aus Rueckmeldungen verbessern -- kein Import fremder Skills | abgeschlossen (2026-12-07, CEO-Sammelabnahme) |
| `DRIVE_ORDNER_SCHUTZ_ROADMAP.md` | Sammel-Roadmap: Drive-Fix (BF-72), Kundenordner mit Freigabe-Link, Prompt-Injection-Schutz -- Reihenfolge und Stand | abgeschlossen (2026-10-19, alle acht Etappen live und abgenommen) |
| `KUNDENORDNER_FREIGABE_ROADMAP.md` | Kundenordner auf der NAS, sicherer Freigabe-Link mit Ablauf, Link per Mail | abgeschlossen (F1-F3 live, CEO-Abnahme 2026-10-19) |
| `PROMPT_INJECTION_SCHUTZ_ROADMAP.md` | Prompt-Injection-Schutz: jeder Fremdtext markiert, feinere Erkennung, Handlungs-Sperre nach Verdacht, Angriffstests | abgeschlossen (I1-I4 live 2026-10-19) |
| `JARVIS_ALLTAG_ROADMAP.md` | Gesamtroadmap „LUNA als Jarvis im Alltag“ in 4 Paketen: A Sprachnachrichten/Briefing-Audio/Abfahrt/Kundenpflege, B Post-Foto/Gespraechsnotizen, C Lernen aus Korrekturen/Gedaechtnis-Suche/Wochenplanung, D = Phase 17 | abgeschlossen (2026-12-07, CEO-Sammelabnahme) |
| `RECHNER_STEUERUNG_ROADMAP.md` | LUNA live am Rechner (Jarvis Paket D = Phase 17, MACO470), Mischform: Ohr/Mund/Augen/Haende lokal, Cloud nur auf Ansage; Beauftragen + Bedienen per Sprache | geplant -- zurueckgestellt (CEO 2026-11-15: Monetarisierung hat Vorrang; L2 gebaut 30.10., Live-Test bei Wiederaufnahme) |
| `TKP_ABRECHNUNG_ROADMAP.md` | TKP-Abrechnung nach erzielter Reichweite und Ausgleich von Mehr-/Minderleistung in Angebot, Auftrag und Rechnung | in Umsetzung (T1-T4 live seit 2026-10-27, CEO-Abnahme offen) |
| `TODOS_ROADMAP.md` | Eigene To-dos in LUNA-OS (Bereich + Kachel), per Telegram-Nachricht anlegen, Erinnerung im Kalender und per Telegram | abgeschlossen (2026-10-27, Abnahme im Betrieb) |
| `ZAHLUNGSERINNERUNG_ROADMAP.md` | Zahlungserinnerung als freundlicher Beleg vor der 1. Mahnung (ohne Zinsen/Gebuehren), Vorschlag per Telegram | abgeschlossen (2026-10-27, Abnahme im Betrieb) |
| `KUNDEN_CHECKLISTE_ROADMAP.md` | Kunden-Checkliste (Fragenkatalog) fuer Content-Konzept und Skripte: Dokument + abhakbar in der Konzept-Mappe | abgeschlossen (2026-10-27, Abnahme im Betrieb) |
| `NETZ_AGENT_ROADMAP.md` | Netz-Agent in Quarantaene: nur ein eigener Container ohne LUNA-Dateien geht ins Internet, liefert gepruefte Formulare; alle anderen Agenten ohne freie Websuche | abgeschlossen (2026-11-15, CEO-Sammelabnahme) |
| `CLAUDE_AKTIV_ROADMAP.md` | Claude wieder aktiv (Chat/Fachagenten Sonnet 5.5, Routing/Netz-Agent Haiku 5.5, zwei begrenzte Schluessel), Gemini abloesen | in Umsetzung (C1-C3 live 2026-10-26, C4 ab 02.11.) |
| `KONTAKTE_ROADMAP.md` | Kontakte: Visitenkarte per Telegram (Firma, Ansprechpartner, To-do verknuepft) und Mail aus LUNA-OS am Ansprechpartner (Absender luna@ oder nils@, Antworten in die Akte) | in Umsetzung (K1-K4 live, K3+K4 verifiziert, K5 deployt 2026-11-19, K6 nils@-Abgleich gebaut 2026-12-02) |
| `OFC_ROADMAP.md` | Fanclub HSVInside: Spiele, Tickets (Namen, Dateien umbenennen), HSV-/Eventim-Bestellungen und PayPal-Zahlungen aus moin@hsvinside.de zuordnen, getrennt von der Buchhaltung | in Umsetzung (O0-O6 umgesetzt 2026-11-24, Gesamtabnahme CEO offen; Erweiterung E1/E2 eigene Zahlung von Hand gebaut 2026-11-30) |
| `OFC_KASSE_ROADMAP.md` | Fanclub HSVInside: Mitgliedsbeitraege (Soll aus der Mitgliederliste, Beitragszahlungen aus PayPal erkennen, offene Beitraege) und Fanclub-Kasse nur PayPal (Kassenbuch, Abgleich mit PayPal-CSV, Kassenbericht), getrennt von der Buchhaltung | in Umsetzung (KA0-KA5, KA4b, KA4c live; CSV importiert; offen nur CEO-Schritte und Gesamtabnahme; Folge-Roadmap `OFC_TICKETVERSAND_ROADMAP.md`) |
| `OFC_BEITRAGSLAUF_ROADMAP.md` | Fanclub HSVInside: Beitragslauf 2027 -- Zahlungsaufforderung per Button (Verwendungszweck 2027-NNNN), automatisches Abhaken der PayPal-Eingaenge, Erinnerung am 08.01., Vormerken und Kuendigung nur per CEO-Klick mit Archivierung (Satzung §§ 5, 7, 11 beachten) | in Umsetzung (B1-B5 live, B6 gebaut 2026-12-09; Abnahmen 08.01./15.01.2027) |
| `OFC_NACHRICHTEN_ROADMAP.md` | Fanclub HSVInside: Nachrichtenverlauf je Mitglied -- Mails von und an Mitglieder aus moin@ (Eingang nach dem nils@-Muster, Ausgang aus „Gesendet“) am Mitglied in LUNA-OS, mit Anhaengen und Loeschung nach MP10 | in Umsetzung (2026-12-09: E-N1 bis E-N8 entschieden, N0 gebaut) |
| `UMBENENNUNG_LUNA_OS_ROADMAP.md` | Umbenennung „ki-unternehmen“ -> „LUNA-OS“: GitHub-Repo, Pfade im Repo, Ordner auf MACO470 und NAS mit Uebergangs-Verknuepfung, Claude-Gedaechtnis mitnehmen | in Umsetzung (2026-12-09: U1 zurueckgestellt, U2 gebaut) |
| `APP_KENNZAHLEN_ROADMAP.md` | Kennzahlen der Hanserautisch-App: taeglicher Abruf ueber die Function `luna-kennzahlen` (nur Summen, eigenes Token), Archiv auf der NAS, Kachel „Hanserautisch-App“, Telegram-Meldungen; ersetzt den `luna_reader`-Weg aus Monetarisierung M5 | in Umsetzung: AK0-AK6 live (Live-Zahlen seit 2026-11-26), AK4 bestanden 2026-11-28; offen AK7 Abnahme Live |
| `OFC_TICKETVERSAND_ROADMAP.md` | Fanclub HSVInside: Wallet-Links + PDF je Ticket, Zahlungsbitte per Mail (moin@) mit Verwendungszweck, Zuordnung der PayPal-Zahlung, Ticketversand nach Zahlung (auch automatisch) | in Umsetzung: TV0-TV4 live 2026-11-26 (Automatik aus); Handsteuerung TV6/TV7 live und abgenommen 2026-11-28; TV8 Automatik auch nach Hand-Zuordnung/Hand-bezahlt 2026-11-30, Automatik wird eingeschaltet; TV5 Testdurchlauf mit dem Spiel gegen Augsburg |
| `OFC_PORTAL_ROADMAP.md` | Fanclub HSVInside: Mitgliederbereich `mitglieder.hsvinside.de` (Mitgliedschaftsanfrage, Mein Bereich mit Tickets nach Zahlung/Zahlungen/Daten, Mail-Aenderung mit Bestaetigung, Kuendigungsanfrage) und Ticket uebertragen in LUNA-OS | in Umsetzung (MP1a und MP1 live 2026-11-30; E9-E11, E16 entschieden; MP0a Satzung in LUNA live 2026-11-30; MP0 Entwuerfe Recht/Konzept erstellt 2026-11-30; MP3 Mitgliedsantrag live 2026-12-01; MP2 Mitgliederbereich live 2026-12-01 (nur Heimnetz); MP4 Daten aendern und MP5 Kuendigung umgesetzt 2026-12-01; MP9 HSV-OFC-Seite/Bewerbungsstand umgesetzt 2026-12-01; E18-E26 entschieden; MP8 Verbinden und MP7 Kartenbewerbung umgesetzt 2026-12-01; MP6 Teil A und MP10 Loeschfristen umgesetzt 2026-12-01; Start 2026-12-02: Mitgliederbereich von aussen erreichbar, Info-Mail E18 offen) |
| `HSVINSIDE_WEBSITE_ROADMAP.md` | Fanclub HSVInside: oeffentliche Website `hsvinside.de` (statische Seiten bei All-Inkl, Start/Ueber uns/Mitgliedschaft/Karten/Satzung/Kontakt/Impressum/Datenschutz, verlinkt den Mitgliederbereich) | online seit 2026-12-02 (W0-W4; Abschluss nach Gesamtabnahme) |
| `OFC_MITGLIEDER_ROADMAP.md` | Fanclub HSVInside: Mitglieder nur noch in LUNA-OS (eigenes Verzeichnis, einmaliger Import aus der Google-Tabelle, Bearbeiten, Mitgliedschaft/Status, Umstellen aller OFC-Funktionen, Google-Formular abschalten; Anfragen traegt der CEO ein) | abgeschlossen 2026-11-28 (MV0-MV4, Sichtabnahme ok) |
| `SERIEN_UND_VORSTELLUNG_ROADMAP.md` | Wiederkehrender Content im Content-Plan; Vorstellungs-Mails an Unternehmen aus LUNA-OS (Firma beim Senden als Interessent) | abgeschlossen (2026-12-07, CEO-Sammelabnahme) |
| `IMPRESSUM_SUCHE_ROADMAP.md` | Kundendaten beim Anlegen einer Firma aus dem Impressum vorfuellen (regelbasiert, optional lokale KI) | abgeschlossen (2026-12-07, CEO-Sammelabnahme) |
| `GLOBALE_SUCHE_ROADMAP.md` | Globale Suche ueber alle Geschaeftsdaten, Ergebnisse nach Kategorien (Kunden, Angebote, Auftraege, Rechnungen, Ausgaben …) | abgeschlossen (2026-11-15, CEO-Sammelabnahme) |
| `REELS_ROADMAP.md` | Reels aufraeumen: Verfall nach 30 Tagen, Videos abgelehnter/verfallener Reels loeschen, Nachschub-Bremse bei 10 | abgeschlossen (2026-11-15, CEO-Sammelabnahme) |
| `CUTTER_AUSBAU_ROADMAP.md` | Cutter-Ausbau: Schnittwissen ins echte Video (Kontrolle, Bewegung, Ton, FCPXML fuer Resolve Free) | in Umsetzung (C1-C5 live, Abnahmen D/E/F/H 2026-12-04; Folge-Hinweis G4 im Nachtlauf seit 2026-12-04; offen: C6-Import in Resolve; weitere Etappen je CEO-Go) |
| `CUTTER_ARBEITSWEISE_ROADMAP.md` | Werbevideo-Arbeitsweise im Cutter: Produktionsablauf in Phasen, Ereignistabelle mit Clip-Tausch, Kontaktbogen, Toneffekte auf Bildereignisse | in Umsetzung (W1/W2 gebaut 2026-12-07) |
| `NACHTLAUF_MACO_ROADMAP.md` | Nachtlauf-Reel auf den MACO470, NAS nur als Ersatz; gemeinsame 10-Tage-Sperre ueber LUNA-OS | in Umsetzung (N1/N2 gebaut 2026-12-07) |
| `UNTERLAGEN_ROADMAP.md` | Unterlagen je Firma: jede Datei einzeln, erhalten/gesendet, nach Art sortiert (Angebot, Info, Entwurf, Zertifikat, Vertrag ...), korrigierbar, Altbestand nachholen; Suche findet Unterlagen, Projekte auf der Firmenseite | abgeschlossen (U1-U6 live, CEO-Abnahme 2026-12-04) |
| `FIRMENSEITE_ROADMAP.md` | Firmenseite neu gestalten: Kopf mit Kennzahlen, Reiter (Uebersicht, Projekte, Dokumente, Mails, Kontakt & Stammdaten), Verlauf als Zeitachse (Entwurf A + C) | abgeschlossen (F1-F5 live, CEO-Abnahme 2026-12-04) |
| `TEILRECHNUNG_ROADMAP.md` | Teilrechnung: Position spaeter gesondert abrechnen, Folgerechnung genau einmal | in Umsetzung: T1 verifiziert an RE-2026-0003, Folgerechnung am 31.12.2026 |
| `MONETARISIERUNG_ROADMAP.md` | LUNA-OS als Steuerzentrale fuer Monetarisierung: Saeulen, Meilensteine, Reichweiten, App-Kennzahlen, Erinnerungen | in Umsetzung: M1+M2+M3+M4+M6 live, M8 umgesetzt (Sichtabnahme am Ende), M5, M7 geplant |
| `LUNA_OS_UI_ROADMAP.md` | LUNA-OS: Navigation in 4 Bereichen, Handlungsbedarf systemweit, Bereichs-Startseiten, iPhone-Seitenmenue, WebApp-Login mit Schluesselbund und Passkey | abgeschlossen (2026-12-07, CEO-Sichtabnahme: Etappen 1-6, GLAS G1-G6, Glas Standard, MENUE M1-M3) |
| `KUNDEN_FINANZEN_ROADMAP.md` | Kunden (CRM-Stammdaten), Angebote, Beauftragung, Rechnungen, Belege, Finanzen/EUeR in LUNA-OS | in Umsetzung (Etappen 1-8 abgenommen, 9-12 live, 13 Abo-Mails live, 14 Lieferanten-Stammdaten live, 15 Abos + 16 TKP live, 18 Vorkasse umgesetzt, 19 Altrechnungen live, 20 EZB-Kurs live, 23 Provision live, 21 Kalkulation/Lager + 22 Firmendaten umgesetzt, 3c geplant, 17 verworfen) |
| `FRONTDESK_BACKOFFICE_ROADMAP.md` | Gemini spricht im Chat, lokales LLM arbeitet Auftraege im Hintergrund ab | in Umsetzung (Etappen 1-3 verifiziert) |
| `WERKZEUGAUSWAHL_ROADMAP.md` | Nur passende Werkzeuge je Nachricht (Prompt ~13.600 -> <= 5.000 Token) | abgeschlossen (2026-11-15, CEO-Sammelabnahme) |
| `LOKALES_LLM_ROADMAP.md` | Lokales LLM (M6): Ollama auf dem MACO470 fuer Jobs + Chat-Fallback | abgeschlossen (2026-09-26) — Rest in Frontdesk/Backoffice |
| `BETRIEBSLUECKEN_ROADMAP.md` | Betriebsluecken schliessen (BF-01/03/04/08) | abgeschlossen (2026-09-26) |
| `INVESTMENT_ROADMAP.md` | Investment-Abteilung (CIO) | Bestand (vor Workflow) |
| `HCC_INTEGRATION_ROADMAP.md` | HCC -> LUNA-OS Konsolidierung (K0-K6) | Bestand (vor Workflow) |
| `docs/maco470-roadmap.md` | Integration MACO470 (M1-M6) | Bestand (vor Workflow) |

Aeltere Phasen-Plaene (`PHASE*_PLAN.md`, `CRM_PLAN.md`, `MEMORY_PLAN.md`, `ORCHESTRATOR_PLAN.md`,
`docs/*-plan.md`) sind Umsetzungsplaene einzelner Phasen und bleiben als Bestand, wo sie sind.

---

## 1. Ziel & Leitprinzipien

**Ziel:** Ein System, das sich **selbst aufbaut, selbst verbessert und selbst weiterentwickelt** — und dabei
den CEO ueber den Head of Agents (HoA) informiert und an den richtigen Stellen um Freigabe bittet.

**Invarianten (gelten in JEDER Phase):**
1. **Mensch-Freigabe-Tor bleibt hart:** Jede Aenderung mit Wirkung (Code, Dateien, Geld, Recht,
   Oeffentlichkeit, externe Aktionen) wird **erst nach CEO-Freigabe** ausgefuehrt. Abteilungen gehen zum HoA,
   der HoA geht zum CEO. Keine autonome Ausfuehrung ueber das Tor hinweg (AGENTS.md 4/5).
2. **Aenderungen immer auf Branch + Tests + Rollback:** Ausfuehrende Agenten arbeiten auf Git-Branches, fuehren
   Self-Checks aus, und mergen **nie** ohne CEO. Git ist das Sicherheitsnetz.
3. **Selbst-Modifikation nur ueber den Antrags-/Freigabe-Workflow** (Phase 6). Das System darf seinen eigenen
   Code/Charten nur via freigegebenem Antrag aendern.
4. **Kosten sind governt:** 24/7-Betrieb verursacht laufende Token-/Dienst-Kosten. Der CFO/das Budget
   (`finance/`) wird load-bearing; jede Phase nennt Kostenwirkung; Limits/Stopps sind Pflicht.
5. **Sicherheit/Secrets:** Externe Zugaenge (E-Mail, Kalender, Telegram, Web) laufen ueber das
   Capability-Muster + CISO-Freigabe; kein Key im Klartext (Leck-Schutz).

---

## 2. Aktueller Stand (Fundament steht)

- **Orchestrator-Kern (HoA):** kanal-agnostisch; im Voice-Kanal als streamendes LLM mit Function-Calling.
- **Agenten:** alle 14 Charten als **konsultierbare** Spezialisten (Antwort aus Charta/Domaene); CTO + Berater
  zusaetzlich ueber den schweren Pfad (Opus).
- **Governance:** CEO-Tor-Erkennung, Changelog-Pflicht, Leck-Schutz, Capability-/Zugriffs-Policy, Budget.
- **Gedaechtnis:** dateibasiert (JSONL), isoliert vom persoenlichen Claude-Code-Memory.
- **Voice-Kanal:** Pipecat/WebRTC lokal, Deutsch (ElevenLabs+Deepgram), Barge-in, Panels (show_panel),
  `frage_finance`, `delegate` (alle Agenten), `set_budget` (CFO schreibt finance/budget.md).
- **Was fehlt fuer das Ziel:** echtes **Ausfuehren** von Aenderungen, ein **Antrags-/Freigabe-Lebenszyklus**,
  **Web-Research**, **24/7-Queue/Resume**, **Telegram**, **E-Mail/Kalender**, proaktive Abteilungen,
  Live-Kontext/Organigramm im Gespraech.

---

## 3. Architektur-Bausteine (was neu gebaut wird)

| Baustein | Zweck |
|----------|-------|
| **Antrags-/Freigabe-Workflow** | Persistenter „Antrag" (Proposal) mit Status: eingereicht → CEO-gepruerft (frei/abgelehnt) → in Umsetzung → erledigt/fehlgeschlagen. Einzige Bruecke fuer Aenderungen. |
| **Execution-Engine (handelnde Agenten)** | Coding-/Aktions-Agent (Claude Agent SDK mit Datei-/Bash-/Web-Tools), der NUR freigegebene Antraege auf einem Git-Branch umsetzt, testet und berichtet. |
| **Durable Task-Queue + Scheduler** | Persistente Auftragswarteschlange + Hintergrund-Worker; bei Token-/Limit-Erschoepfung pausieren und automatisch fortsetzen; Retries/Backoff; 24/7. |
| **Kanal: Telegram** | Mobiler Text-/Sprachkanal (Auftraege unterwegs, Freigaben, Statusmeldungen/Push). |
| **Integrationen** | E-Mail (lesen/senden), Kalender (lesen/schreiben, Kollisionen), je via Capability + CISO; proaktiver Watcher/Notifier. |
| **Web-Research** | Internet-Zugriff (Such-/Fetch-Tools) fuer Berater (Innovations-Scouting) und IT (Self-Education). |
| **Live-Kontext & Organigramm** | Im Gespraech anzeigen, mit welchem Agenten der HoA gerade spricht; Organigramm-Panel; Kontext-Panel auf Anfrage. |
| **Innovations-Pipeline (Berater)** | Beobachten → Ideen → Bewertung (IT-Machbarkeit + Finance-Kostenvoranschlag + relevante Abteilungen) → Zusammenfassung → Vorstellung beim HoA (als Antrag). |

---

## 4. Phasen mit GATES

> Reihenfolge nach Abhaengigkeit + Wert. Jede Phase ist eigenstaendig testbar (Offline-Self-Checks zuerst),
> hat einen klaren GATE und einen Nutzen. „GATE" = CEO-Freigabe-Punkt vor billbaren/externen/riskanten Schritten.

### Phase 5 — Live-Kontext & Organigramm im Gespraech  (Quick Win, risikoarm) — UMGESETZT 2026-06-24
- **Ziel:** Wenn der HoA einen Agenten konsultiert, zeigt die Oberflaeche live „HoA spricht mit Finance (CFO)";
  Organigramm-Panel; relevanter Kontext auf Anfrage einblendbar.
- **Bausteine:** Delegations-/Kommunikations-Events ueber RTVI an die Browser-Seite; Organigramm-Panel aus
  `agents/REGISTRY.md`.
- **GATE:** keiner (offline + bestehender Voice-Betrieb). **Kosten:** keine zusaetzlichen.

### Phase 6 — Antrags-/Freigabe-Workflow  (Rueckgrat der Mensch-im-Spiel-Steuerung)
- **Ziel:** Abteilungen und HoA koennen **Antraege** stellen (Aenderung/Beschaffung/Idee). Lebenszyklus mit
  Status; HoA legt sie dem CEO vor (Voice/Telegram); **erst nach Freigabe** Ausfuehrung. Persistenz +
  Changelog + Gedaechtnis.
- **Bausteine:** `antraege/`-Store (JSONL/Dateien), Zustandsmaschine, HoA-Tools `antrag_stellen`,
  `antraege_zeigen`, `antrag_freigeben` (nur CEO-bestaetigt).
- **GATE:** Design-Freigabe (governance-kritisch). **Kosten:** minimal.

### Phase 7 — Execution-Engine: handelnde Agenten  (Abteilungen setzen wirklich um) — UMGESETZT (wartet auf Modellzugang)
- **Ziel:** „Wie wenn ich es selbst in Codex/Claude Code mache": ein Ausfuehrungs-Agent (Claude Agent SDK mit
  Datei-/Bash-/Test-Tools) setzt **freigegebene** Antraege auf einem **Git-Branch** um, laesst Self-Checks
  laufen, und meldet Ergebnis + was zu testen ist. **Kein Merge ohne CEO.**
- **Bausteine:** Execution-Runner (Branch anlegen, Tools im Sandbox-Mandat, Tests, Diff/Report), Rollback ueber
  Git; Verdrahtung an Phase 6 (nur freigegebene Antraege).
- **GATE:** stark — handelnde Tools + Selbst-Aenderung; Branch-only, Test-Pflicht, CEO-Merge. **Kosten:** Opus.

### Phase 8 — Web-Research / Self-Education  (Augen nach aussen)
- **Ziel:** Internet-Zugriff fuer Berater (Innovations-Scouting „was ist neu im KI-Agenten-Bereich") und IT
  (Self-Education/Maintenance).
- **Bausteine:** Web-Such-/Fetch-Capability (API-Web-Tools oder Such-API), leck-/quellen-sauber.
- **GATE:** externer Dienst/Kosten = CEO-Tor (klein) + CISO. **Kosten:** gering.

### Phase 9 — Innovations-Pipeline (Unternehmensberater)  (Selbst-Verbesserungs-Ideen)
- **Ziel:** Berater beobachtet Entwicklungen (Phase 8), generiert Weiterentwicklungs-Ideen fuers
  KI-Unternehmen, **bewertet** sie: technische Machbarkeit (IT/CTO), **Kostenvoranschlag (CFO)**, Input
  relevanter Abteilungen; **fasst zusammen** und stellt sie als **Antrag** (Phase 6) beim HoA vor.
- **Bausteine:** Mehr-Agenten-Workflow + Research; Output = entscheidungsreifer Antrag.
- **GATE:** nutzt freigegebene Research; Ergebnis ist Antrag (keine Ausfuehrung ohne Freigabe). **Kosten:** Opus.

### Phase 10 — Kanal: Telegram (mobil, 24/7)  (von unterwegs)
- **Ziel:** Text- UND Sprachnachrichten ueber Telegram: Auftraege/Ideen/Notizen unterwegs geben, Freigaben
  erteilen, Statusmeldungen/Push empfangen.
- **Bausteine:** Telegram-Kanal-Adapter am bestehenden kanal-agnostischen Kern; Voice-Notiz → STT → HoA;
  Push-Benachrichtigungen.
- **Hinweis:** Ein echter Telegram-**Anruf** an einen Bot ist nicht moeglich (Bots nehmen keine Anrufe an).
  Telegram liefert **Sprachnachrichten** (Push-to-talk) + Push -- ideal fuer unterwegs.
- **GATE:** Bot-Token (extern) = CEO-Tor + Capability + CISO. **Kosten:** gering.

### Phase 10b — Telefon-Anruf (Telefonie, „Jarvis anrufen")  (optional, parallel zu 10)
- **Ziel:** Eine **Telefonnummer**, die man anruft und **live** mit dem HoA spricht (Streaming, Barge-in) --
  das echte „Anruf"-Gefuehl. **Status: ZURUECKGESTELLT** (bewusst spaeter; Twilio = laufende Kosten).
- **Bausteine:** Telefonie-Transport (z. B. Twilio) an die bestehende Pipecat-Pipeline (Pipecat hat fertige
  Telefonie-Transports); derselbe HoA-Kern.
- **GATE:** Telefonnummer + Minuten (extern, kostenpflichtig) = CEO-Tor + Capability + CISO. **Kosten:** real.

### Hosting / Online-Betrieb (querschnittlich, vor 10/10b/12 noetig)
- Der Voice-/Agent-Server ist **dauerhaft laufend** (WebRTC/Pipecat + Claude-CLI + Orchestrator) -> braucht
  einen **persistenten Host** (VPS/Container: Fly.io, Railway, Render, Hetzner, oder ein Always-on-Mac/mini),
  **nicht Vercel** (serverless, ungeeignet fuer Langlauf/WebRTC). Mobil im Browser: Host mit **HTTPS**
  (Mikrofon-Zugriff). Eigene Phase/Entscheidung sobald 24/7 mobil gewuenscht ist.

### Phase 11 — Integrationen: E-Mail + Kalender  (ausfuehren + proaktiv melden)
- **Ziel:** HoA kann E-Mails lesen/senden und Kalender lesen/schreiben; meldet **proaktiv** (Antwort auf
  E-Mail eingegangen, Termin-Kollision). Ad-hoc „verschick eine Mail / trag einen Termin ein".
- **Bausteine:** Gmail-/Kalender-Capability (Capability-Muster + CISO + Secrets), Watcher/Notifier
  (Hintergrund-Polling) → Push ueber Telegram (Phase 10).
- **GATE:** externe, berechtigte Dienste = CEO-Tor + CISO + Capability. **Kosten:** ggf. gering/mittel.

### Phase 12 — Durable Task-Queue + Scheduler (24/7, fortsetzbar)  (Dauerbetrieb)
- **Ziel:** Persistente Auftragswarteschlange + Hintergrund-Worker, der Abteilungen „am Arbeiten haelt"
  (Wissensmanagement, Safe-Maintenance, Self-Education). **Bei Token-/Guthaben-Limit: pausieren und
  automatisch fortsetzen**, sobald wieder verfuegbar; Retries/Backoff. Abschluss-Meldung (was/welche
  Abteilung/Status/zu testen) ueber den HoA (Telegram).
- **Bausteine:** Queue + Scheduler (Dateien jetzt; **Supabase** als Backend spaeter, Pro-Plan vorhanden);
  Rate-Limit-/Credit-Erkennung + Resume; proaktive Ablaeufe.
- **GATE:** Design + Dauerbetriebs-Kosten (CEO-Tor: laufende Token-Nutzung) + ggf. Supabase. **Kosten:** real, laufend.

### Phase 13 — Self-Development-Loop (Ziel/Apex)  (selbst-entwickelndes System)
- **Ziel:** Das System schlaegt Verbesserungen an sich selbst vor (Phase 9), der CEO gibt ueber den HoA frei
  (Phase 6), die Execution-Engine setzt sie um (Phase 7, Branch+Tests), der Scheduler haelt es 24/7 am Laufen
  (Phase 12), Berichte/Freigaben laufen mobil (Phase 10/11). Der Kreis schliesst sich.
- **GATE:** der staerkste — Selbst-Modifikation **ausschliesslich** ueber freigegebene Antraege, Branch +
  Tests + CEO-Merge; harte Kosten-/Stopp-Limits.

### Phase 14 — Oberflaechen-Erweiterung / generische Visualisierung — UMGESETZT 2026-06-26
- **Ziel:** Der HoA kann Inhalte **frei und visuell** darstellen, nicht nur feste Panel-Typen. Insbesondere:
  **Organigramm/Strukturen als MindMap**, dynamische Diagramme/Charts, frei konfigurierbare Ansichten — auf
  Sprach-/Textanfrage („zeig mir das als MindMap").
- **Umsetzung:** Generische Visualisierungs-Schicht `core/visualisierung.py` — LUNA emittiert eine
  **Spezifikation** (mindmap/organigramm/graph/balken), aus der ein **reines SVG** erzeugt wird (keine
  Fremd-Bibliothek, kein externer Render-Dienst). LUNA-Tool **`visualisiere(art, titel, inhalt)`**; im
  **Telegram**-Kanal wird das SVG als Bild-Datei gesendet (neuer `sendDocument`-Pfad), im **Browser** als
  generisches `visualisierung`-Panel gerendert. Bestehende Panels bleiben Spezialfaelle. Suite +7 Tests.
- **GATE:** keiner (lokal/UI, keine externen Kosten).

---

### Phase 15 — Cutter Agent: automatischer Video-Schnitt — V1 UMGESETZT 2026-06-27
- **Ziel:** Ordner mit Clips -> fertiges **9:16-Instagram-Reel**, vollautomatisch, **lokal auf dem Mac**,
  ohne externe Dienste/Kosten. Pro Clip Sprach-Erkennung (lokales Whisper), Sprech-Clips mit Untertiteln,
  B-Roll mit praegnantem Ausschnitt; Gemini ordnet die Reihenfolge; 9:16 mit Blur-Hintergrund, Ton normalisiert.
- **Umsetzung (V1):** Paket `cutter/` (ffmpeg_ops, transkription [whisper.cpp/faster-whisper/Deepgram],
  pipeline, watch, CLI). Einmal-Lauf `python -m cutter <ordner>`; unbeaufsichtigt `python -m cutter.watch`
  (Inbox/Outbox). Untertitel werden als `.srt` abgelegt (Einbrennen braucht ffmpeg mit libass -- aktuelles
  Build hat das nicht). Tests 6/6. **palmier-pro geprueft und verworfen** (macOS-GUI-Editor, interaktiv, keine
  Batch-Automatik).
- **Governance:** Instagram-**Posten bleibt CEO-Tor** (Oeffentlichkeit) -- der Cutter erzeugt nur die Datei.
- **V2 (umgesetzt 2026-06-27):** **Autostart** via launchd (`com.hanserautisch.cutter.watch.plist` -> startet
  den Watcher bei jedem Login, KeepAlive); **Telegram-Meldung** -- fertiges Reel geht als Video an den
  LUNA-Chat (`cutter/melden.py`, gleiches Bot-Token). Live verifiziert.
- **Offen (Tuning, kleiner):** Untertitel einbrennen (libass-ffmpeg statt .srt), besseres Whisper-Modell
  (`small` DE), Musik/Beat-Sync, subjekt-bewusster Crop; Schnitt per Chat anstossen (NAS->Mac-Trigger).
- **„Intelligenter machen" (Backlog, CEO: noch nicht intelligent genug -> nach hinten):** der ffmpeg-Ansatz
  ist regelbasiert. Fuer echten Profi-Schnitt spaeter einen **echten Editor headless steuern**.
  **Kandidat: OpenCut** (github.com/opencut-app/opencut, MIT) -- die Neufassung bringt **Headless-Modus,
  Editor-API und MCP-Server fuer KI-Agenten**; damit koennte LUNA einen vollwertigen Editor programmatisch
  bedienen (Effekte, Timeline, Plugins) statt nur ffmpeg-Filter. Heute noch im Umbau -> beobachten, spaeter
  evaluieren.

### Phase 16 — LUNA Live-Arbeitsoberflaeche (Browser-Dashboard) — GEPLANT, HOHE PRIORITAET (jetzt)
- **Ziel:** Eine **taeglich nutzbare, echte Arbeitsoberflaeche im Browser**, mit der der CEO arbeitet und auf
  der **LUNA mitarbeitet**. Sie zeigt **live und proaktiv die wichtigsten zu erledigenden Dinge** und man
  bearbeitet **Antraege direkt per Buttons**: Freigeben, Ablehnen, Loeschen, „Mehr Infos durch Agenten holen".
  Keine reine Anzeige -- ein Arbeits-Werkzeug, das sich gut bedienen laesst.
- **Kern-Ansicht „Was muss ich erledigen":** priorisierte **Inbox** offener Antraege + Aufgaben (offene
  Freigaben zuerst). Jeder Eintrag ist eine **Karte mit Evidenz** -- Begruendung, CTO-Machbarkeit,
  CFO-Kostenvoranschlag -- damit eine Entscheidung in Sekunden faellt (evidenzbasiert; LUNA erklaert wie ein
  Teammate, nicht als Debug-Log).
- **Aktionen je Antrag (Buttons):** Freigeben · Ablehnen (mit Grund) · Loeschen · **„Recherche/Bewertung
  beauftragen"** (ein Agent holt mehr Infos: funde_bewerten / recherche_beauftragen / delegate). Alles laeuft
  ueber die **bestehenden LUNA-Tools + Antrags-/Freigabe-Logik (Phase 6)** -> Changelog + CEO-Tor bleiben
  hart; die UI ist nur der bequeme Weg fuer dieselben kontrollierten Aktionen (kein Auto-Merge).
- **Live:** Echtzeit-Updates (WebSocket/SSE, Event-Stream-Muster vgl. **AG-UI**-Protokoll) -> neue Antraege,
  Meldungen, Aktivitaeten erscheinen **sofort ohne Reload**.
- **Weitere Panels:** LUNA-**Chat** (direkt schreiben, wie Telegram), proaktive **Meldungen**,
  **Aktivitaetsprotokoll** (adc5), **Finance-Dashboard**, **Research-Tickets**, Mail-/Kalender-Kurzansicht,
  freie **Visualisierungen** (Phase 14).
- **Bausteine:** Backend-API ueber dem Orchestrator (z. B. FastAPI) -- exponiert Stores
  (antraege/notifications/aktivitaet/research/agenda) + Tools als Endpunkte + einen Event-Stream;
  eigenstaendiges Web-Frontend (echtes Dashboard, nicht das Voice-Panel); **Auth (nur CEO)**; persistenter
  **HTTPS-Host** (der NAS-Container kann die Web-UI mitliefern, sonst kleiner Web-Service).
- **Design-Prinzipien (aus Marktrecherche 2026):** priorisierte/aktionsfaehige Signale, evidenzbasierte
  Approval-Karten, Echtzeit-State-Streaming, sichtbare Governance/Rollback. Referenzmuster: AG-UI
  (Agent<->Frontend-Event-Protokoll), „Agent-Inbox"/Approval-Queue-Dashboards.
- **Abgrenzung:** erweitert/ersetzt das bisherige Voice-Panel (das nur fuer den Voice-Kanal war) durch eine
  eigenstaendige, mobil- und desktop-taugliche **Arbeits-Oberflaeche**.
- **GATE:** Hosting/HTTPS + Auth (nur CEO). **Kosten:** gering (eigener Host/Container).
- **Umsetzung (MVP, 2026-06-27):** „LUNA-OS" als **Desktop-aehnliches Browser-OS** -- `orchestrator/channels/web`
  (FastAPI + statisches Frontend mit **WinBox.js**: Desktop, Top-Bar, Dock, draggbare/resizbare Fenster).
  Apps: **Auftraege** (Live-Inbox offener Antraege als Evidenz-Karten mit Buttons **Freigeben/Ablehnen/Loeschen/
  Mehr-Info**), Meldungen, Aktivitaet, Research, Finanzen. Aktionen ueber die echten Store-Methoden
  (Changelog + CEO-Tor); Mehr-Info legt ein Research-Ticket an. Live per SSE. Lokal verifiziert (Screenshot,
  alle Aktionen ok). Start: `python -m orchestrator.channels.web`.
- **V2 (2026-06-27): NAS-Deployment LIVE.** Zweiter Compose-Dienst `luna-os` (gleiches Image, Befehl
  `python -m orchestrator.channels.web`, Port **8765**), fastapi/uvicorn im Image, **HTTP-Basic-Login**
  (LUNA_OS_USER/LUNA_OS_PASSWORD aus .env; nur aktiv wenn Passwort gesetzt). Verifiziert: ohne Login 401,
  mit Login 200. **Zugriff im LAN: http://192.168.178.129:8765** (User `ceo`, Passwort in orchestrator/.env).
- **V3 (2026-06-27):** ✅ **LUNA-Chat-Panel** im OS (animiertes Mond-Symbol mit Zustaenden
  idle/listening/speaking; Klick -> Chat ueber `/api/chat`, Gemini). ✅ **Antrags-Detailansicht**
  (`GET /api/antraege/{id}` + Detail-Fenster mit vollem Verlauf/Evidenz). ✅ **Mobil-Feinschliff** (Fenster
  vollflaechig auf schmalen Screens, Dock voll breit, Touch-Buttons; Chat-Eingabe nicht mehr hinterm Dock).
  ✅ **Mikrofon-Eingabe + TTS am Orb** (Web Speech API, browser-nativ -- diktieren + Vorlesen; aktiv auf
  localhost/HTTPS). ✅ **„Mehr Info" agentisch** ueber die volle HoaConversation (echte Tool-Schleife:
  delegate CTO/CFO + recherche_beauftragen; Fallback auf einfachen LLM-Call ohne Anthropic-Key).
  ✅ **Echte Umlaute** in der gesamten Oberflaeche (CEO-Wunsch). ✅ **Futuristisches Design** (Sci-Fi-HUD:
  Sternenfeld + Neon-Gitter, Glasmorphismus, Cyan/Violett-Glow). ✅ **Sprach-/Text-Kontextbefehl**
  („zeig/öffne <app>" blendet die App ein -- per Tippen UND Mikrofon, geraeteuebergreifend; erste Stufe der
  geraeteuebergreifenden Sprach-Kontextanzeige). **Diese beiden V3-Commits sind lokal committet (b94a1d3,
  dbda8f3), aber noch NICHT auf den NAS deployt** (Deploy braucht ausdrueckliche CEO-Freigabe).
- ✅ **HTTPS + externer Zugriff LIVE (2026-06-27):** Synology Reverse-Proxy (Quelle HTTPS
  `os.hanserautisch.synology.me`:443 -> Ziel HTTP localhost:8765, WebSocket-Header fuer SSE) + Let's-Encrypt-
  Zertifikat (`luna-encrypt`, gueltig bis 25.09.2026, dem Reverse-Proxy-Dienst zugeordnet) + **Port-443-
  Freigabe in der Fritz!Box 7530 AX** (TCP 443->443). **Ein Lesezeichen fuer ueberall:**
  **`https://os.hanserautisch.synology.me`** -- funktioniert im Heim-WLAN (Fritz!Box-NAT-Loopback) UND
  unterwegs (Mobilfunk), Login ceo + LUNA_OS_PASSWORD. Verifiziert (curl ueber oeffentliche IP + normale DNS:
  HTTP 401 + TLS ok). Der CEO hat die DSM-/Router-Sicherheitseinstellungen selbst ausgefuehrt; der Assistent
  hat live gelotst + read-only mitgelesen + technisch verifiziert. **Schaltet das Mikrofon/Sprach-Eingabe frei**
  (secure context).
- **Command-Center-Redesign (2026-06-28):** LUNA-OS im **Jarvis-HUD-Stil** -- linke Sidebar-Navigation,
  Topbar (System-Status/Uhr/Suche), zentraler AI-Core/Globe mit audio-reaktivem Orb, Panel-Grid (AI Core
  Overview, Live Intelligence Feed, Active Agents, Mission Timeline, Quick Commands, System Monitor mit Gauges,
  Memory Insights, LLM/Provider-Status), durchgehende „TALK TO LUNA"-Leiste; App-Fenster (WinBox) bleiben.
  **Globales Design-System in `UI.md`** (SSOT fuer den Look -- alle neuen Funktionen folgen ihm). Endpunkt
  `/api/overview`. Echte Daten statt Mock.
- **Live-Voice-LUNA am Orb (2026-06-27):** Orb = sprechende LUNA (Browser-STT + ElevenLabs-Stimme „Lola",
  volle HoaConversation). Hoeren auf Mac+Safari verifiziert (CEO); Sprechen+Hoeren auf Safari ok.
  **Web-Audio-Unlock** (Ton auf Safari/iOS), **Kontext-Anzeige** (Frage zu Anträgen/Tickets -> Panel auf +
  gesprochene Erklaerung), **Satz-Streaming-TTS** + **Barge-in** (Orb antippen unterbricht LUNA) +
  **audio-reaktiver Jarvis-Orb** (Reaktor-Ring, pulsiert mit der Stimme) + HUD-Scan-Sweep.
- **Offen (spaeter, auf Roadmap geparkt):** (a) **Sprach-EINGABE auf iPhone/iPad** via Deepgram-STT
  (MediaRecorder -> /api/stt), da iOS Safari keine Web-Speech-Erkennung hat; (b) **echtes hands-free Barge-in**
  (in LUNA reinreden ohne Tap) braucht Echo-Cancellation -> Pipecat-Vollkanal; (c) **agentische
  Voice-Kontext-Steuerung** -- volle HoaConversation/Tools emittieren „zeige Panel X"/Visualisierung (Phase 14)
  fuer komplexe Anfragen; (d) „Mehr Info" mit eigener Session je Antrag; (e) weiterer Mobil-Feinschliff.

#### Naechste Ausbau-Cluster (CEO-Wunsch 2026-06-27, nach OpenJarvis-Vorbild)
- ✅ **Jarvis Intelligent Features -- proaktive Tages-Insights (MVP, 2026-06-28):** `core/insights.py`
  (Lagebild: offene Entscheidungen, heutige Termine, ungelesene Mails, offene Tickets, Agenda; regelbasiert).
  Tool `lagebild`, ans Morgen-Briefing angehaengt, LUNA-OS-App **Lagebild**. **Ausbau:** Erinnerungen/Routinen,
  Kontext-Vorschlaege („naechste Schritte"), echte Anomalie-Erkennung.
- ✅ **„Your Second Brain" (MVP, 2026-06-28):** `core/brain.py` (Wissensbasis, lexikalische Suche), Tools
  `brain_merken`/`brain_suchen` (quellenuebergreifend: Wissen + Research/Antraege + Gmail + Drive), LUNA-OS-App
  **Wissen**. **Ausbau:** Drive-Volltext-Ingest, semantische Suche (Embeddings), Auto-Ingest aus Mails/
  Research, Verknuepfung mit dem geparkten **Partner-/Akten-System (CRM-artig)**.
- 🔲 **Complete Device Control** (LUNA bedient Geraete/Rechner wie OpenJarvis) = **deckt sich mit Phase 17**
  (Computer-Use). Dort weiterfuehren -- harte Governance (nur auf Anweisung, CEO-Tor, Not-Aus, Audit).
- 🔲 **Investmentagent (CEO-Wunsch 2026-06-28, als Naechstes):** Agent, der Maerkte/Werte **recherchiert +
  analysiert** und **Entscheidungsvorlagen/Entwuerfe** erstellt. HART: **keine personalisierte Anlageberatung,
  keine Trades/Geldbewegungen** -- alles Geld-/Recht-relevante bleibt CEO-/Mensch-Tor (AGENTS.md 4). Nur
  Vorschlaege; Ausfuehrung nie autonom.

### Phase 17 — LUNA bedient den Rechner / Live-Co-Working am Rechner — UMBAU AUF WINDOWS (CEO 2026-09-25)
- **Ziel:** Auf **ausdrueckliche CEO-Anweisung** kann LUNA den Rechner des CEO **bedienen** -- Apps oeffnen
  und steuern, klicken, tippen, Workflows/Dateiaktionen ausfuehren („mach X in App Y", „lade das hoch",
  „raeum den Ordner auf"). Wie ein Assistent, der Maus/Tastatur uebernimmt.
- **VISION „Paralleles Co-Working" (CEO 2026-06-28):** Nicht nur Einzelauftraege, sondern **gemeinsames
  Live-Arbeiten im Gespraech**: Der CEO **sieht** die offene App, **erzaehlt/bespricht/weist an**, und LUNA
  **setzt es live um** -- der CEO sieht das Ergebnis sofort und **justiert per Sprache** („nein, den Knoten
  woanders", „aendere die Mail so"), LUNA passt an und **schlaegt selbst Dinge vor**. Beispiele:
  **XMind** offen -> CEO beschreibt einen Prozess -> LUNA legt die Knoten/Aeste an, der CEO korrigiert im
  Dialog; **Mail** -> diktieren/besprechen -> LUNA schreibt/aendert (Senden bleibt Mensch-Tor); generell:
  **alles, was der CEO am Rechner tun kann, im Gespraech anweisen/besprechen und LUNA macht es live**. Das ist
  die Vollausbaustufe von Computer-Use (kollaborativ, sprachgesteuert, vorschlagend) -- nicht nur „Befehl ->
  Tat".
- **Bausteine:** (1) **App-Steuerung**: (a) **Claude Computer-Use** (Anthropic; braucht Modellzugang -- gleiches
  Tor wie Execution), (b) **lokale Automatisierung** (AppleScript/osascript, cliclick, macOS-Accessibility-API;
  app-spezifisch tiefer, wo Scripting existiert, z. B. Mail/XMind-Export). (2) **Bildschirm-/App-Wahrnehmung**:
  LUNA muss **sehen**, was auf dem Schirm/in der App ist (Screenshot + ggf. Accessibility-Baum), um praezise
  zu handeln UND um Vorschlaege zu machen. (3) **Gespraechs-Schleife**: bestehende Live-Voice-LUNA (Orb) treibt
  das Co-Working (du sprichst, sie handelt, du justierst). (4) **Lokaler Mac-Runner** (wie der Cutter) fuehrt
  aus; LUNA (NAS) erteilt den Auftrag -> braucht den **NAS->Mac-Kanal**.
- **Governance (HART -- maechtige, riskante Faehigkeit):** **nur auf ausdrueckliche Anweisung, nie autonom**.
  Jede Aktion mit **Geld/Recht/Oeffentlichkeit/Loeschen** = CEO-Tor mit Bestaetigung. **Least-Privilege**
  (nur freigegebene Apps/Ordner), **Not-Aus** (Stopp jederzeit), **Audit** jeder Aktion im
  Aktivitaetsprotokoll (adc5). Voller Rechnerzugriff = hohes Risiko -> strenge Bestaetigungen, Sandbox/
  eingeschraenkter Scope wo moeglich.
- **GATE:** sehr stark (Kontrolle ueber den Rechner). **Kosten:** ggf. Modellzugang (Computer-Use-Modell).

#### Umbau auf Windows / MACO470 (aufgenommen 2026-09-25, CEO-Entscheidung) — Status: GEPLANT
- **Anlass:** LUNA wird seit 2026-09-25 **nicht mehr am MacBook** entwickelt; Werkbank ist der MACO470
  (Windows 11 + WSL2). Der macOS-MVP unten laeuft dort nicht (4 Tests: `plan() erfordert macOS`). CEO-Wahl
  zwischen „umbauen" und „einstellen": **umbauen**.
- **Ehrlicher Ist-Stand:** Der Mac-MVP kam ueber Entwicklungstests nicht hinaus — **8 Aktionen** im Protokoll
  (29.06. + 08.07.), davon **3 fehlgeschlagen**, seit 08.07. keine Nutzung; ueber NAS/Telegram nie, weil die
  Bruecke fehlt.
- **Bleibt (plattformneutral):** `runner/computer_use.py` (Loop sehen->entscheiden->handeln, Gefahr-/Konfidenz-
  Stopp), `runner/xmind.py` (Dateiformat), `runner/vision.py` (Gemini), die **Tor-Logik** des Aktuators
  (Allowlist, Vorschau/Bestaetigung, Not-Aus, Audit).
- **Neu fuer Windows:**
  - **W1 Windows-Laufzeit.** Die Steuerung muss **unter Windows selbst** laufen, nicht im WSL (von dort ist
    der Windows-Desktop nicht bedienbar). Eigene Python-Umgebung auf der Windows-Seite, als Prozess in der
    **angemeldeten Sitzung** (Desktop-Zugriff braucht sie) -> haengt am offenen Auto-Login-Thema des MACO470.
    Repo-Zugriff entscheiden: `\\wsl$\Ubuntu-24.04\home\luna\ki-unternehmen` oder eigener Klon.
  - **W2 Wahrnehmung:** vordere App/Fenster, laufende und installierte Apps (Windows-APIs statt osascript/
    System Events; Kandidaten: UI Automation / pywinauto — zu pruefen).
  - **W3 Aktuator:** App oeffnen, Text tippen, Tasten — mit der **bestehenden Tor-Logik**.
  - **W4 Bildschirmfoto auf Anfrage** (ersetzt `capturePNG` des Swift-Orbs) -> schliesst den M6-Loop.
  - **W5 Oberflaeche:** den Swift-Orb (768 Zeilen) **nicht** 1:1 nachbauen, sondern zuerst pruefen, ob
    LUNA-OS im Browser + Sprachkanal reicht; ein Tray-Icon nur, wenn wirklich noetig.
  - **W6 Bruecke** LUNA (NAS) -> Windows-Runner (war am Mac schon offen).
  - **W7 Sandbox-Policy scharf schalten:** Phase 25 (Blaupause fertig) wartet auf Phase 17 — der
    Windows-Runner setzt die Policy **von Anfang an** durch, statt sie nachzuruesten.
- **Governance (unveraendert HART) + neu zu beachten:** Auf dem MACO470 liegt seit 2026-09-25 die **volle
  `.env` inkl. CEO-Konto** -> Allowlist fuer Apps/Ordner eng halten; Not-Aus und Audit ab dem ersten Schritt.
- **Offene Entscheidungen (CEO):** (a) Sprachkanal (Pipecat, bisher am Mac) auf den MACO470 umziehen —
  sitzt der CEO mit Mikrofon/Lautsprecher am MACO? (b) Tray-Oberflaeche ja/nein (W5).
- **Tests:** die 4 macOS-Tests bekommen Windows-Gegenstuecke; ohne Gegenprobe (Test wird rot, wenn der Fehler
  wieder drin ist) gilt kein Schritt als fertig.
- **Mac-Code** bleibt als Referenz im Repo, bis die Windows-Fassung ihn abloest.

#### MVP-Status „LUNA am Mac" (Stand 2026-06-29)
- ✅ **M1–M4 umgesetzt:** nativer Menueleisten-Orb (`mac/LunaOrb/`, Swift-`.app`), On-Screen-Awareness
  (welche App vorne/laufend) + App-Wissen (Registry installierter Apps, Empfehlung), Aktuator mit Tor
  (Allowlist, Vorschau/Bestaetigung, Not-Aus, Audit, zwei Modi bestaetigen/sofort), `app_oeffnen` (jede
  installierte App), `text_schreiben` (TextEdit), Live-Gespraech (halbduplex, ElevenLabs, Diagnose).
- 🔲 **M5 — Tiefes App-Verstaendnis: Inhalte SEHEN & BEARBEITEN (CEO-Prio 2026-06-29).** Heute kennt LUNA nur
  App-Namen/Fenstertitel, **nicht den Inhalt** (z. B. die Knoten in XMind). Ziel: Inhalte lesen UND
  bearbeiten. Wege: (a) **Vision** — Screenshot -> multimodales Modell „liest" den Schirm (funktioniert generisch,
  auch fuer Electron/Canvas wie XMind; Sehen geht mit Gemini schon heute). (b) **Accessibility-Baum** (AXUIElement)
  fuer native Apps (begrenzt bei Electron-Apps wie XMind). (c) **App-spezifisch ueber Dateiformat/Scripting**
  (z. B. `.xmind` = ZIP+JSON direkt lesen/schreiben; AppleScript fuer Mail/Notes) — praeziser, aber je App
  einzeln. (d) **Bearbeiten generisch** = **Claude Computer-Use** (Vision -> simulierte Maus/Tastatur; gleiches
  Anthropic-Tor, ab 2026-07-01). **Empfehlung:** zuerst „Sehen" (Vision, Screenshot vom Orb -> Modell), dann
  Bearbeiten gegated (Computer-Use generisch oder app-spezifische Recipe je freigegebenem Verb). Screen-Capture
  = neue Berechtigung (Screen Recording am `.app`).
  - **Fortschritt 2026-07-03:** „Sehen" ist LIVE (Orb `capturePNG` -> `/api/sehen` -> `runner/vision.py`
    Gemini). **XMind-Bearbeiten-Recipe** (app-spezifisch, `runner/xmind.py`) deckt jetzt die volle CEO-
    Korrekturschleife: `knoten_hinzufuegen` · `umbenennen` · **`knoten_loeschen`** · **`knoten_verschieben`**
    (Wurzel-/Zyklus-Schutz), gegated (Vorschau/Bestaetigung/Audit). +12 Tests (XMind-Verben + Vision-Guards).
    Offen: generisches Bearbeiten (Computer-Use, Anthropic-Tor), Voice-integriertes Co-Working, NAS->Mac-Bruecke.
- 🟡 **M6 — Generischer Sprach-Steuer-Loop (Iron-Man-Modus), server-seitig gebaut + getestet 2026-07-08:**
  `runner/computer_use.py` `fuehre_ziel_aus()` — aus EINEM gesprochenen Ziel eine Kette `sehen->entscheiden->
  handeln` (Gemini, gratis) mit strikter JSON-Aktion, normierten Koordinaten (retina-fest), **Gefahr-/CEO-Tor-
  Stopp** + Konfidenz-Stopp, Not-Aus je Schritt, `max_schritte`-Deckel, Audit. Verhalten **„Ansagen & handeln"**
  (CEO 2026-07-08): benignes laeuft direkt + wird angesagt, Gefaehrliches/Unsicheres haelt an + fragt (nie
  automatisch). LUNA-Tool **`rechner_ziel`**; dependency-injected -> **24 Tests gruen** (708 gesamt). **Offen
  (Geraet, Swift):** Orb-Screenshot auf Anfrage (`orb_bridge` `typ:"screenshot"` -> `{ok,bild_base64,breite,
  hoehe}` in Punkten), dann laeuft die Kette end-to-end.
- 🔲 **Voice-Latenz** spaeter optimieren (CEO 2026-06-29: laeuft, aber langsam) — Streaming-TTS, schnelleres
  Modell fuer kurze Antworten, fruehzeitiges Senden.
- 🔲 **NAS-Bruecke „eine LUNA, zwei Gesichter"** — gemeinsamer Live-Zustand (brain/Antraege) statt lokaler Insel.

## 5. Sicherheit & Kosten-Leitplanken (querschnittlich)

- **Niemals Auto-Merge/Auto-Deploy** ohne CEO. Selbst-Modifikation immer auf Branch, mit Tests, reversibel.
- **Kosten-Limits:** harte Monats-/Tages-Caps (CFO/`finance/budget.md`); bei Erreichen pausieren + melden.
- **Least-Privilege:** jede Capability nur fuer die zustaendige Abteilung (CISO-Policy); Secrets nur in `.env`.
- **Audit:** jede Aktion in Changelog + Gedaechtnis; Antrags-Historie nachvollziehbar.
- **Notbremse:** ein „Stopp/Pausieren"-Befehl (Voice/Telegram), der alle laufenden autonomen Arbeiten anhaelt.

---

## 6. Kann sich das System danach selbst entwickeln? Was fehlt heute?

**Antwort: Ja — nach Phasen 6–9 + 12–13, mit der harten Invariante „nur via CEO-Freigabe".** Heute fehlt dafuer:
1. **Handeln statt nur antworten** (Phase 7): Agenten brauchen echte Tools (Datei/Bash/Test) im Branch-Sandbox.
2. **Antrags-/Freigabe-Lebenszyklus** (Phase 6): die kontrollierte Bruecke „Vorschlag → Freigabe → Umsetzung".
3. **Augen nach aussen** (Phase 8) + **Innovations-Pipeline** (Phase 9): damit Vorschlaege fundiert entstehen.
4. **Dauerbetrieb + Fortsetzbarkeit** (Phase 12): 24/7, Resume bei Limit, proaktive Ablaeufe.
5. **Mobiler Draht + Aktionen** (Phase 10/11): Auftraege/Freigaben/Meldungen unterwegs; E-Mail/Kalender.

Das Fundament (Governance, Charten, Gedaechtnis, Delegation, Voice) ist die richtige Basis; die obigen Phasen
bauen kontrolliert darauf auf. Das groesste Risiko ist nicht technischer, sondern **Sicherheits-/Kontroll-Natur**
— exakt deshalb ist der Antrags-/Freigabe-Workflow (Phase 6) das Rueckgrat und kommt vor der Execution-Engine.

---

## 7. GATES-Uebersicht

- **GATE D (jetzt):** Freigabe dieser Roadmap + Reihenfolge.
- **Pro Phase:** eigener GATE wie oben (besonders streng bei Phase 7, 11, 12, 13).
- **Empfohlener Start:** Phase 5 (sichtbarer Quick Win, kostenlos) parallel zur Detailplanung von Phase 6
  (Rueckgrat). Erst danach Phase 7 (handelnde Agenten).

---

## 8. Backlog (niedrige Prioritaet, „ganz nach hinten")

### CEO-Ziel 2026-07-04 (DEMNAECHST, Prio) — Vollautomatische taegliche Reel-Pipeline -> Facebook (Ad-Umsatz)

**Ziel:** Aus einem **Sammelordner mit Videos** schneidet der Cutter **taeglich** automatisch ein kurzes
**45-Sek-Reel**, das **automatisch auf Facebook** hochgeladen wird und via **Ads Umsatz** bringt.
**Stimmung/Inhalt variieren taeglich**; alle Ergebnisse werden in einer **festen Dateistruktur** abgelegt.
**Laeuft vollautomatisch.**

**Stand 2026-07-07 — Plan + Stufe A/B gebaut.** Design-Doc: `docs/reel-pipeline-plan.md` (CEO-Entscheidungen:
1-Tap-Freigabe pro Reel, Themen-Mix ueber Spiele, FB-Reel mit Originalton, Themen-Tagging v0-Heuristik).
Gebaut + getestet (end-to-end mit ffmpeg-Testclips, 5 Unit-Tests gruen): **Stufe A** Clip-Index
(`cutter/reel_source.py`, heuristische Energie), **Stufe B** Themen-Selektor + Tages-Orchestrator
(`cutter/reel_select.py` + `cutter/reel_daily.py`: Tagesthema rotierend, Auswahl ueber Spiele mit Anti-Doppel,
Schnitt via bestehender Pipeline -> `outbox/<datum>/reel.mp4` + `metadata.json`; kein Upload). launchd
`cutter/com.hanserautisch.reel.daily.plist` (REEL_SOURCE/OUTBOX/STATE anpassen, dann installieren).
**Offen:** Stufe C (1-Tap-Freigabe-Bridge), Stufe D (FB-Reels-Upload + Token-Scope `pages_manage_posts`),
Stufe E (Betrieb).

**Bausteine (haben wir / fehlt):**
1. **Sammelordner** (Quelle) — trivial.
2. **Taegliche Auswahl + Schnitt** — der **Cutter existiert** (ffmpeg + whisper.cpp + Gemini-Reihenfolge,
   szenenbewusst, Ziel-Dauer bereits Parameter `ziel_dauer=45`). Fehlt: **Tages-Scheduler** (launchd/cron)
   + **Auswahl-Variation** (jeden Tag andere Clips).
3. **Variation Stimmung/Inhalt** — Rotations-/Themen-Mechanismus (Stimmungs-/Themen-Tag je Tag, ggf. Musik/
   Schnitt-Stil) -> nie zweimal gleich; markenkonform (CBO `markenstimme`).
4. **Dateistruktur** — datumsbasierte Ablage (z. B. `Outbox/JJJJ-MM-TT/reel.mp4` + `metadata.json`: genutzte
   Clips, Stimmung, Thema, Status/Upload-ID).
5. **Auto-Upload Facebook** — Video/Reel-Publishing via Graph API (`pages_manage_posts` + Video-Upload,
   **Seiten-Token**).
6. **Ad-Umsatz** — Facebook-Monetarisierung/In-Stream-Ads-Eligibility (separat, an Meta-Voraussetzungen gebunden).

**Offene Punkte / Governance (ehrlich, VOR dem Bau klaeren):**
- **Auto-Posten = Oeffentlichkeit = CEO-Tor** (AGENTS.md 4). Vollautomatisch veroeffentlichen widerspricht dem
  Standard-Tor -> braucht **entweder** eine ausdrueckliche stehende CEO-Freigabe genau fuer diese Pipeline
  **oder** einen taeglichen 1-Tap-Freigabeschritt (CEO gibt das Reel frei). **CEO legt den Autonomiegrad fest.**
- **Meta-Abhaengigkeit:** Upload + Monetarisierung haengen an der Meta-API/Freigabe (gleiche Baustelle wie
  DMs/Insights). Fuer die **eigene Seite** mit **Seiten-Token** ggf. machbar -> genau pruefen (Publishing-Scope).
- **Marke/Qualitaet:** Vollautomatik ohne Marken-/Qualitaets-Check ist riskant -> CBO-Review oder Mindest-
  Kriterien einbauen.
- **Kosten:** lokal/gratis (ffmpeg) bzw. Cent-Bereich, falls Gemini-Video-KI (`--video-ki`) genutzt wird.

### Investment v4 (Insider) — Feintuning (CEO 2026-07-04, spaeter; erst live sammeln)

Modell **v4-insider-30d** ist live und sammelt automatisch (Backtest-Edge drift-kontrolliert bestaetigt:
Insider-Wochen Richtung ~54-58 % / schlaegt Markt ~53-56 % vs. Basisrate ~41-46 %, Ø-Alpha positiv). Bevor wir
daraus mehr machen, laeuft es erst **out-of-sample live** (Prognosen faellig ab 2026-08-03). Danach diese zwei
Praezisierungen — **niedrige Prio, kein Blocker:**
1. **n-Konsistenz Kontrolle vs. Register.** Der Block „Marktdrift-Kontrolle" rechnet je Lauf frisch (n schwankt,
   z. B. 68 statt 104), weil unter NAS-Last das Alpha-Vantage-Rate-Limit (1 Req/s) einzelne Symbole ausfaellt.
   Fix: Kontrolle ueber dieselbe Symbol-Menge wie das Register rechnen bzw. FMP-only mit kleinem Delay statt
   AV-Fallback, damit kein Wert wegen Rate-Limit fehlt -> beide n stimmen ueberein. (`investment/insider.py`)
2. **Median-Alpha zusaetzlich zum Mittelwert.** Ø-Alpha ist mean-lastig (einzelne Ausreisser wie RIVN ziehen).
   Median-Alpha (robuster) neben dem Mittel in Summary + Dashboard-Block zeigen. (`investment/insider.py`,
   `channels/web/static/app.js`)

Spaetere Ausbaustufen (wenn der Live-Edge haelt): Universum erweitern (mehr n), Positionsgroesse an Cluster-
Staerke koppeln, keyless SEC-EDGAR-Form-4-Fallback (Finnhub-Unabhaengigkeit). Alles CEO-Tor bei Geldwirkung.

### CEO-Ziel 2026-07-04 (spaeter) — Lebendiger 3D-Avatar/Hologramm fuer LUNA

**Ziel:** LUNA bekommt in LUNA-OS ein hochwertiges, **browserbasiertes 3D-Hologramm** (blau/cyan, holografisch),
das **lebt**: schwebt/atmet im Leerlauf, **blinzelt** regelmaessig, hat State-abhaengige Animationen und bewegt
beim Sprechen **Lippen/Kopf/Augen/Glow synchron zur ElevenLabs-Ausgabe (Stimme „Lola")**. Vorbild = das
CEO-Bild (weiblich/androgyner AI-Kopf, leuchtende Augen, kurze leuchtende Haare, Mond-/Luna-Motiv als gebogenes
„L", HUD-Ringe, Partikel, Scanlines). Ersetzt/ergaenzt den heutigen **Orb** als zentrales Voice-Element.

**Reconciliation mit UNSEREM Projekt (wichtig — der ChatGPT-Prompt ist generisch):**
- Frontend ist **Vanilla JS** (kein React) -> **natives Three.js**, **lokal vendored** unter
  `static/vendor/` (Selbstgenuegsamkeit, kein CDN — siehe UI.md), NICHT @react-three/fiber.
- **ElevenLabs „Lola" + Voice-Orb existieren** (`toggleVoice`, Pipecat/Voice-Server am Mac) -> Lip-Sync per
  **Web-Audio AnalyserNode** am vorhandenen Audio-Element (RMS/Frequenz -> Mundoeffnung); Viseme/Timestamps
  optional spaeter, Struktur dafuer vorsehen.
- **States mappen auf vorhandene Zustaende:** idle / listening (Mikro an) / thinking (LLM generiert) /
  speaking (TTS spielt) / error. An UI.md-Identitaet halten (Cyan, prefers-reduced-motion, Umlaute).
- **NAS-Docker + kein GPU-Zwang** -> Partikel begrenzen, Postprocessing optional (graceful degradation),
  responsive Canvas, sauberes dispose (keine Memory-Leaks). Feature-Flag + Umschalter Orb <-> Hologramm.
- **MVP prozedural** (Three.js-Geometrien: emissive Augen, animierbarer Mund, Haar-Kurven/Partikel, L-Mond-Halo,
  HUD-Ringe, Orbit-Linien, Scanlines) mit sauberem Pfad, spaeter ein echtes **GLB/VRM** mit Morph-Targets
  (mouthOpen/jawOpen/viseme_*/blinkLeft/blinkRight) einzuhaengen (Mapping-Tabelle).
- **Erst Repo inspizieren + Plan, dann bauen; bestehende LUNA-OS-Funktionalitaet nicht brechen.** Prompt-Detail
  liegt beim CEO; vor Umsetzung mit dem echten Setup abgleichen.

### Neu — CEO 2026-07-02 (Phasen 19-21 + Recherche-Backlog)

- **Phase 19 — CRM-Akte: Mail-Tracking (CEO 2026-07-02):** Die CRM-Akte eines Unternehmens (`crm_companies`
  + `crm_messages`) soll auch **E-Mails** mit tracken. Baustein vorhanden: Google Workspace (Phase 11) ist live
  (`governance/google_workspace.py`, Gmail-Lesen frei). Umsetzung: je CRM-Unternehmen die zugehoerigen Gmail-
  Mails (Match ueber Domain/Absender/Empfaenger) als CRM-Nachricht-Zeilen (Kanal `mail`) in die Akte spiegeln
  -> erscheinen in der Collab-CRM-App neben Instagram-DMs. **Als Loop** (governance/autonomie-stufen.md): Mail-
  Watcher (schon im Bot-Poll) -> Zuordnung zu Unternehmen -> Write-Through nach Supabase (wie CRM-Projektion).
  Sicher: nur Lesen/Spiegeln; Senden bleibt gated.

- **Phase 20 — Kanaluebergreifende Nachrichten-Timeline (CEO 2026-07-02):** Eine **Timeline**, die Nachrichten
  **kanaluebergreifend chronologisch** zeigt (Instagram-DMs + Mails + Telegram + spaeter weitere) -- je Kontakt/
  Unternehmen und/oder global. Baut auf Phase 19 auf (einheitliches `crm_messages`-Schema mit `kanal`-Feld als
  gemeinsamer Nenner). Umsetzung: LUNA-OS-App/Panel „Timeline" -- ein Endpunkt liefert die gemergten, nach Zeit
  sortierten Nachrichten aller Kanaele; Filter je Kanal/Kontakt. Kein Auto-Antworten (Oeffentlichkeit = CEO-Tor).

- **Phase 21 — Cybersecurity-Agent (CISO-Ausbau) (CEO 2026-07-02, recherchiert):** Dedizierter Security-Agent,
  der drei Stossrichtungen bedient: **(a) Zugriffe verhindern · (b) Luecken finden · (c) Luecken schliessen.**
  **Marktstand/Ablaeufe 2026 (recherchiert):** Security-Agenten laufen als **kontinuierlicher Loop** Scoping ->
  Discovery (Angriffsflaeche/Assets) -> Priorisierung -> **Exploitability-Validation** (nicht nur „CVE da",
  sondern „wirklich ausnutzbar?") -> Remediation/Mobilization. Bausteine anderer: Vulnerability-Discovery im
  eigenen Code inkl. Zero-Days + Auto-Patch (Google DeepMind **CodeMender**), Alert-Triage/Investigation
  (SOC-Tier-1-Automatisierung, Torq **Socrates** ~90 %), autonome Remediation-Pipelines (IBM **Autonomous
  Security**, „Repair Agent"), **Abwehr agentischer Angriffe** (IBM 2026: eigene Agenten koennen Ziel werden).
  **Fuer LUNA (L1->L2, KEINE autonome Systemaenderung):** Loop wie unsere anderen -- L1 melden (Findings), L2
  Vorschlag als **Antrag/Branch+Tests** (CEO-Merge). Kostenlose Bausteine: Dependency-CVEs (`pip-audit`/
  `npm audit`), Secret-Scan (unser `leak_guard` + gitleaks), statische Code-Sicherheitspruefung (Fachagent /
  `security-review`-Skill), Config-/Permission-Audit (Non-root-Container ✓, Supabase-RLS ✓, `.env`-Rechte,
  offene Ports). Nutzt vorhandene **Zugriffs-Governance** (AGENTS.md 5.7: CISO autorisiert, CTO setzt um) +
  Self-Maintenance. **Wirkung (Zugriff sperren/aendern, Keys rotieren) bleibt CEO-Tor.** Verwandt: NVIDIA
  **SkillSpector** (Security-Scanner fuer Agent-Skills) + **OpenShell** (sichere Agenten-Sandbox) -- s. u.

- **PRUEFEN — NVIDIA Agent Skills (Open Source, GitHub) (CEO 2026-07-02):** NVIDIA hat 2026 Agent-Skills/Tools
  frei veroeffentlicht (`github.com/NVIDIA/skills`, `skills.sh`, NeMo-Agent-Toolkit). **Befund:** die Kern-Skills
  sind **NVIDIA-software- + Physical-AI/Robotik-spezifisch** (CUDA-X, Simulation, autonome Fahrzeuge) -> fuer
  unser Content-/Business-Agentenunternehmen **NICHT 1:1** uebernehmbar. **ABER wertvoll:** (1) **SkillSpector**
  (`github.com/NVIDIA/skillspector`) -- Security-Scanner fuer Agent-Skills (Schwachstellen/malicious patterns);
  passt direkt zu Phase 21, da wir Claude-Code-Skills nutzen. (2) **OpenShell** (`github.com/NVIDIA/openshell`)
  -- sichere Sandbox-Runtime fuer autonome Agenten; relevant fuer unsere Execution-Engine (Phase 7). (3)
  Skill-Oekosystem **VoltAgent/awesome-agent-skills** (1000+ Claude-Code-kompatible Skills) gezielt nach fuer uns
  nutzbaren Skills durchsuchen. **Ergebnis = Antrag (CEO-Tor).**

- **PRUEFEN — MemPalace (persistentes Gedaechtnis) (CEO 2026-07-02):** Viral gewordenes Open-Source-Langzeit-
  gedaechtnis: **verlustfrei** + hierarchisch nach **Method-of-Loci** (Wings/Rooms/Halls), local-first
  (ChromaDB+SQLite), **inkrementelles/token-frugales Laden** (~170 Token Startup), Schichten (working/episodic/
  semantic/procedural), Spitzenwerte auf LongMemEval. **Wir haben schon:** Second Brain (`core/brain.py`),
  Memory (`core/memory.py`, JSONL append-only + Recall), Datei-Auto-Memory -- aber **flacher/einfacher**.
  **Lernbar:** hierarchische statt flache Organisation · verlustfreie Speicherung + inkrementelles Recall (passt
  zu unserem Kostenprinzip) · local-first. **Vorsicht:** Provenienz/Hype fragwuerdig („Promi-Entwickler", 22k
  Stars in 48h) -> **Substanz + Lizenz verifizieren** vor Uebernahme; wahrscheinlich **Konzepte** uebernehmen,
  nicht das Tool. **Ergebnis = Second-Brain-Ausbau-Antrag (CEO-Tor).**

- **PRUEFEN — „The Agency" (agency-agents Issue #525) (CEO 2026-07-02):** Sammlung rollen-/persona-basierter
  Spezialisten-Agenten, **deliverable-fokussiert**, „battle-tested" Workflows mit Erfolgsmetriken. **Wir haben
  schon:** 14 Abteilungs-Agenten mit Charten (AGENTS.md). **Uebernehmen-Kandidaten:** staerkerer **Ergebnis-/
  Deliverable-Fokus** + **Erfolgsmetriken je Charta**, ausgepraegtere Personas, validierte Workflows. Umsetzung
  nur ueber den **Head of Agents auf CEO-Anweisung** (Charta-Schreibrecht, AGENTS.md 3.3). Quelle:
  `github.com/msitarzewski/agency-agents/issues/525`. **Ergebnis = Charta-Diff-Vorlage (CEO-Tor).**

### Neu — CEO 2026-07-03 (Phasen 22-26: aus Recherche „Agent-Oekosystem" konkretisiert)

> Ergebnis der Recherche zu **NVIDIA SkillSpector/Skills/OpenShell, MemPalace, ruflo, agency-agents #525**.
> Die drei „PRUEFEN"-Punkte oben (NVIDIA Skills, MemPalace, The Agency) sind hiermit in konkrete Phasen
> ueberfuehrt; ruflo ist neu bewertet. Kurzfazit: **SkillSpector = Volltreffer** (direkter Phase-21-Ausbau),
> NVIDIA-Skills-**Format** + OpenShell-**Prinzip** uebernehmbar, MemPalace **validiert** unseren Ist-Stand,
> ruflo grossteils Overkill (zwei Rosinen). Reihenfolge = Prioritaet. **Volle Begruendung je Quelle (uebernehmen/
> teilweise/verworfen) + Quellen: `docs/entscheidungs-register.md` (Eintrag 2026-07-03).**

- **Phase 22 — CISO-Agent ausbauen (Static-Security-Scan nach SkillSpector-Muster) [HOCH]:**
  - **Ziel:** Phase-21-Agent von 3 Checks (Secret-Hygiene/Hardening/`pip-audit`) auf ein breiteres, regel-
    basiertes Set heben, das SkillSpector-Kategorien nachbaut -- angewandt auf UNSEREN eigenen Code + genutzte
    Tools/Skills. Klarster „1:1 lernbar"-Kandidat (gleicher Stack: Python, regelbasiert wie `security_agent.py`).
  - **Bausteine:** (a) AST-Scan gefaehrlicher Aufrufe (`exec`/`eval`/`subprocess`/`os.system`/`shell=True`);
    (b) Taint-Tracking Credential/Datei -> Netzwerk-Sink (ergaenzt `leak_guard`); (c) **OSV.dev**-Abfrage als
    Ergaenzung zu `pip-audit` (kein API-Key, Offline-Fallback, mehr Oekosysteme); (d) Muster fuer Prompt-
    Injection/Excessive-Agency/Tool-/Memory-Poisoning gegen unsere Tool-Definitionen; (e) **Risiko-Score 0-100**
    + Ausgabe (Terminal/JSON/**SARIF**) + Exit-Code-Gate.
  - **Quelle:** NVIDIA **SkillSpector** (`github.com/nvidia/skillspector`; 68 Muster/17 Kategorien; Studie
    Liu et al. 2026: 26,1% Skills verwundbar, 5,2% boesartig).
  - **Governance/GATE:** reiner Melde-/Vorschlags-Loop (L1 melden, L2 Antrag); jede WIRKUNG (Fix/Sperre/
    Rotation) bleibt CEO-Tor. Scan selbst lokal/kostenlos = kein GATE. **Lizenz vor Code-Uebernahme pruefen**
    (Regel-Nachbau ist unproblematisch). Baut direkt auf Phase 21.
  - **Umsetzung (Inkrement 1, 2026-07-03):** `_check_code_security()` in `core/security_agent.py` -- AST-Scan
    des `orchestrator/`-Codes auf `os.system/os.popen`, `subprocess(..., shell=True)`, `eval/exec`,
    `__import__`, `pickle.load(s)`, `yaml.load` ohne Loader; praezise (nur echte Calls, Tests uebersprungen,
    sicheres Listen-`subprocess.run` bleibt unbeanstandet). **Risiko-Score 0-100** im `lauf()`-Ergebnis + in der
    Meldung. +4 Tests (16 gruen); realer Scan unseres Codes = **0 Funde** (clean). **Offen (naechste Inkremente):**
    Taint-Tracking Credential->Netz, Prompt-Injection-/Tool-Poisoning-Muster, SARIF-Ausgabe. Wirkt nach
    `luna-telegram`-Neustart (reiner Code-Change).
  - **Umsetzung (Inkrement 2, 2026-07-03):** `_check_osv()` -- prueft die **gepinnten** Dependencies aus
    `deploy/Dockerfile` (`name==version`, `>=`-Pins ignoriert) unabhaengig von `pip-audit` gegen **OSV.dev**
    (kein API-Key; injizierbarer HTTP-Client -> offline/testbar; nur aktiv wenn verdrahtet, sonst kein Rauschen).
    HTTP-Client in `hoa_tools.sicherheits_audit` per `urllib` (Timeout 10s, Fehler -> uebersprungen). Live gegen
    unsere 7 Pins verifiziert = 0 CVEs. Ergaenzt `_check_dependencies` (installierte Umgebung) um die DEKLARIERTE
    Pin-Ebene. +4 Tests (Suite 20 gruen, Gesamt 344 gruen).
  - **Status 2026-07-03: KERN FERTIG.** Die zwei hochwertigsten Bausteine (AST-Code-Scan + OSV.dev) sind live.
    **Optionaler Backlog (abnehmender Grenznutzen fuer unser Setup):** (3) Taint-Tracking Credential->Netz --
    `leak_guard` deckt das Kernrisiko schon; (4) Injection-/Tool-Poisoning-Muster -- greift real erst bei
    externen Eingaben -> in **Phase 23** verschoben; (5) SARIF-Ausgabe -- erst sinnvoll mit einer CI, die sie
    konsumiert.

- **Phase 23 — Haertung externer Eingaben (Prompt-Injection-/PII-Filter) [HOCH-MITTEL]:**
  - **Ziel:** Inhalte, die LUNA von aussen verarbeitet (Gmail, Instagram-DMs, Web-Recherche, spaeter weitere),
    werden VOR Modell-/Tool-Nutzung auf Injection-Muster + PII gefiltert/markiert -- Schutz vor „indirect
    prompt injection" ueber Fremdinhalte.
  - **Bausteine:** regelbasierter Input-Sanitizer/Klassifikator (Injection-Muster aus Phase 22 wiederverwenden);
    PII-Erkennung vor Ausleitung nach aussen (ergaenzt `leak_guard` beim Senden). Als Loop mit Not-Aus.
  - **Quelle:** SkillSpector (Injection-Muster) + `ruvnet/ruflo` (AIDefence, 14-Typ-Pipeline).
  - **Governance/GATE:** rein defensiv (filtern/markieren), keine autonome Aktion; verdaechtige Inhalte ->
    Meldung. Lokal = kein GATE. Haengt logisch an Phase 22.
  - **Umsetzung (Inkrement 1, 2026-07-03):** `core/input_guard.py` -- regelbasiert/deterministisch (kein LLM):
    `pruefe(text)` erkennt Prompt-Injection-Muster (Instruktions-Override DE/EN, Rollen-Uebernahme,
    System-Prompt-Leak, Anti-Refusal, Exfiltration, Tool-Schmuggel, versteckte HTML-Anweisung, unsichtbare/
    Bidi-Zeichen) + PII (email/iban/kreditkarte mit Luhn-Check); `umschliesse_extern()` (Untrusted-Boundary
    gegen indirect injection), `redigiere_pii()`, `markiere_wenn_verdaechtig()`. Konservativ -> kein Fehlalarm
    auf harmlosen Nachrichten (verifiziert). **Verankert in `core/crm_mail.py`:** eingehende Mails werden vor
    dem Speichern gescannt und bei Verdacht sichtbar markiert (erscheint in CRM/Timeline). +12 Tests
    (Gesamt 356 gruen). **Offen (naechste Inkremente):** gleiche Verankerung in Web-Recherche-Ergebnissen und
    Instagram-DM-Eingang; optional Injection-Meldung an CISO/Security. Wirkt nach `luna-telegram`-Neustart.
  - **Umsetzung (Inkrement 2, 2026-07-03) -- KERN FERTIG:** Filter zusaetzlich verankert in (a) **Web-Recherche**
    (`governance/web_research._finish` -- zentraler Choke-Point, in dem ohnehin Secrets redigiert werden:
    kombinierter externer Text wird auf Injection geprueft, neues Feld `RechercheErgebnis.sicherheit` + Marker
    an der Zusammenfassung) und (b) **Instagram-DMs/kuenftige Kanaele** (`core/crm.verarbeite_eingang` --
    zentral fuer alle DM-Eingaenge; Klassifikation laeuft auf dem Originaltext, gespeichert wird der markierte).
    Marker `input_guard.MARKER` (oeffentlich). +4 Tests (Gesamt 360 gruen). **Damit sind alle drei genannten
    Vektoren abgedeckt: Mail · Web · DM.** **Optionaler Rest:** bei Verdacht zusaetzlich eine Meldung an
    CISO/Security schicken (verbindet Phase 23 mit Phase 21). Wirkt nach `luna-telegram`-Neustart.
  - **Umsetzung (Inkrement 3, 2026-07-03) -- FERTIG (CISO-Connect):** Bei Injection-Verdacht meldet die
    Ingestion-Stelle zusaetzlich an **CISO/Security** (`input_guard.melde_text` -> `notify(..., abteilung=
    "CISO/Security", kategorie="security", quelle="input-guard")`). `notify`-Callback in `CrmMailTracker`,
    `CrmStore` und `WebResearch` ergaenzt (Default None) und im Bot verdrahtet (`notifications.enqueue`);
    Spam-Schutz durch das eingebaute Dedup des Notifiers (12h). Damit wird aus der stillen Markierung ein
    aktives Sicherheitssignal (Phase 23 -> Phase 21). +4 Tests (Gesamt 364 gruen). CISO-Meldung an ALLEN
    Pfaden: Bot (`bot.py`: Mail-Tick, Web) UND Web-App (`channels/web/app.py`: Instagram-DM-Webhook -> selber
    Outbox-File, Bot stellt zu). **Phase 23 = vollstaendig.**

- **Phase 24 — Skill-/Charta-Standard + gepruefter Skill-Import [MITTEL]:**
  - **Ziel:** Unsere Agenten/Faehigkeiten als portable, versionierbare Skills nach dem offenen „Agent Skills"-
    Format formalisieren; Tuer fuer geprueften Import von Community-Skills oeffnen.
  - **Bausteine:** (a) Schema `SKILL.md` (Instruktion) + `skill-card` (Identitaet/Governance/Version) + Eval-/
    Testset + optional `BENCHMARK.md` + optionale Signatur -- unsere `agents/*.md`-Charten darauf heben; (b) je
    Charta **Ergebnis-/Deliverable-Fokus + Erfolgsmetriken** (aus „The Agency" #525); (c) Import-Pipeline fuer
    Fremd-Skills -- **JEDER Import zuerst durch das Security-Gate aus Phase 22** (Skills mit Skripten 2,12x
    haeufiger verwundbar).
  - **Quelle:** `NVIDIA/skills` (Format), `VoltAgent/awesome-agent-skills` (1000+ Skills), agency-agents #525
    (Metriken). **Inhaltliche** NVIDIA-Skills (CUDA/Jetson) bleiben irrelevant -- nur das Format zaehlt.
  - **Governance/GATE:** Charta-Aenderungen NUR Head of Agents auf ausdrueckliche CEO-Anweisung mit Diff
    (AGENTS.md 3.3); jeder externe Skill = CEO-Tor + Security-Gate.

- **Phase 25 — Execution-Sandbox-Policy (deklarativ) fuer Phase 17 [MITTEL, konzeptionell]:**
  - **Ziel:** Formale, deklarative Sicherheits-Policy fuer die Execution/Computer-Use-Faehigkeit (Phase 7/17):
    allow-listed Dateipfade, Egress-Regeln, Syscall-/Prozess-Deny, Credentials nur als Env (nie im Sandbox-FS)
    -- ergaenzt unser bestehendes „Branch+Tests+CEO-Merge, non-root".
  - **Bausteine:** Policy-Schema (YAML) + Enforcement-Punkt vor Datei-/Netz-/Prozess-Aktionen. Als **Blaupause**,
    nicht Voll-Adoption (OpenShell ist Rust/schwer).
  - **Quelle:** `NVIDIA/openshell` (Defense-in-Depth, deklarative YAML-Policy) + `NVIDIA/NemoClaw` (24/7-Agenten-
    Referenzstack).
  - **Governance/GATE:** staerkt genau die Phase-17-Governance (Least-Privilege, Not-Aus, Audit). Design-Freigabe;
    greift erst mit Phase 17 (daran gekoppelt).

- **Phase 26 — Gedaechtnis: Vektor-Recall + Trajektorien-Lernen (optional) [NIEDRIG]:**
  - **Ziel:** Optionaler Ausbau von `brain.py`/`memory.py`, WENN das Volumen waechst: semantischer Recall via
    Embeddings + „was hat funktioniert"-Lernen aus vergangenen Laeufen.
  - **Bausteine:** (a) Vektor-Recall-Schicht (lokal, z. B. ChromaDB/SQLite) ueber den bestehenden verlustfreien
    Stores -- unsere Zwei-Ebenen-Struktur (`MEMORY.md`-Index ~ „Closets", Fakt-Dateien/JSONL ~ „Drawers")
    entspricht schon MemPalace; (b) Trajektorien-Store fuer erfolgreiche Ablaeufe.
  - **Quelle:** **MemPalace** (Method-of-Loci, ~170-Token-Wake-up, Zero-LLM-Writes -- **validiert** unseren
    Ansatz) + `ruflo` (Trajektorien-Learning).
  - **Governance/GATE:** local-first, token-frugal, keine externe Ausleitung; kein GATE. Heute reicht
    Index+Keyword -> bewusst optional/spaeter. Substanz/Lizenz von MemPalace vor Tool-Uebernahme pruefen
    (eher Konzepte als das Tool uebernehmen).

- **Nicht weiterverfolgen (aus derselben Recherche):** NVIDIA-Skill-**Inhalte** (CUDA/Jetson), **ruflo als
  Framework** (Foederation/Byzantine-Consensus = Overkill fuer ein Ein-CEO-Unternehmen; TS-Stack), **OpenShell
  als Voll-Adoption** (Rust). agency-agents #525 liefert nur den Metrik-/Deliverable-Gedanken (in Phase 24).

### Aelterer Backlog

- **Social Media Analyzer (CEO-Wunsch 2026-06-29):** 🟡 **Kern gebaut 2026-07-03.** (1) Insights-Import ueber
  **Meta Graph API** (eigenes Konto, `core/social_kit.py` `MetaInsights` -- Token vom CEO, KEINE App-Review;
  Setup: `docs/SOCIAL_ANALYZER_SETUP.md`), (2) Kennzahlen (Follower/Reichweite/Profilaufrufe/Engagement/Top-
  Posts) + **Monats-Historie** (`SocialStore`) + **Media-Kit-Entwurf** mit Monatstrend (`media_kit`), Tool
  `social_media_analyzer`. **Offen (3):** **Canva-Autofill** (Canva Connect API -- Zugang/Kosten = CEO-Tor,
  eigener Antrag). Posten/Veroeffentlichen bleibt CEO-Tor.
- **ZEITNAH PRUEFEN — „Gemini Omni" fuer den Cutter (CEO-Wunsch 2026-06-29):** pruefen, ob Googles
  multimodales/Omni-Modell den Cutter (Phase 15) verbessert — z. B. inhaltliches Szenen-/Highlight-Verstaendnis,
  bessere Reihenfolge/Schnittauswahl, Auswahl des „besten Ausschnitts", evtl. Untertitel/Sprachverstaendnis.
  Abklaeren: konkreter Modellname/Verfuegbarkeit, Kosten (CFO-Kostenvoranschlag), Datenschutz (Clips gehen an
  Google), Mehrwert vs. lokale Gratis-Pipeline. Ergebnis = entscheidungsreifer Antrag (CEO-Tor). **Prioritaet:
  zeitnah** (nicht „ganz nach hinten").
- **Cutter „aus Profi-Videos lernen" (Stil-Analyzer, CEO-Idee 2026-06-27):** Realistische Stufe = ein
  **Stil-Profil-Extraktor**: Profi-Reels einlesen -> Schnitt-Grammatik messen (Szenenwechsel/Cliplaengen via
  Scene-Detection, Uebergangs-Typ Hartschnitt-vs-Crossfade, Farbstatistik/Grade, Zoom/Crop-Verhalten,
  Beat-/Musik-Sync) -> `stil-profil.json`, das die bestehende ffmpeg-Pipeline steuert (datengetriebenes
  Tuning, kostenlos, lokal). **Nicht** realistisch: beliebige Effekte/Plugins/LUTs exakt erkennen + 1:1
  reproduzieren (neuronaler Edit-Style-Transfer, Forschungsniveau). Reine Analyse ist lokal/gratis; Feature =
  CTO-Antrag. Gehoert zu „Cutter intelligenter machen" (Phase 15) / OpenCut-Richtung.
- **Execution-Modellzugang (einziger funktionaler Blocker):** Die Code-Ausfuehrung (Phase 7) nutzt die
  Claude-CLI (claude-opus-4-8). Drei Wege: (a) ~5–10 USD Anthropic-Guthaben, (b) automatisch ab 2026-07-01,
  (c) **lokales LLM** auf gesponserter Hardware -> macht Execution dauerhaft kostenlos. Ziel-Hardware:
  Mini-PC mit **128 GB Unified Memory** (NVIDIA DGX Spark / AMD Ryzen AI Max+ 395 / Mac Studio) + 1 TB SSD;
  Modell z. B. GPT-OSS-120B oder Qwen3-Coder. Anbindung: Chat/Fachagenten trivial (OpenAI-kompatibler
  FallbackBackend), Execution braucht einen neuen Nicht-CLI-Ausfuehrungs-Agenten (eigener Bau). Hardware
  laeuft ueber Produkt-Sponsoring.
- **LUNA-Gehirn: Modell-Provider-Robustheit — ZURUECKGESTELLT (CEO 2026-07-08).** Der Chat-/Sprechpfad (auch
  der Orb/Iron-Man-Modus) laeuft aktuell auf dem **Gemini-Gratis-Fallback**, weil Anthropic ohne Guthaben ist.
  Unter Last (der Ziel-Loop haemmert Gemini mit einem Vision-Aufruf pro Schritt, parallel zum Chat) reisst
  gelegentlich Geminis **Gratis-Rate-Limit** -> Meldung „alle Anbieter erschoepft" (intermittierend, kein
  Dauerfehler; funktioniert Sekunden spaeter wieder). **Bewusst nach hinten gestellt** — kein Blocker fuer die
  uebrigen Arbeitspunkte. **Dauerhafte Loesung = das lokale LLM** (siehe Punkt „Execution-Modellzugang" oben):
  es uebernimmt LUNAs Gehirn ganz ohne Cloud-Guthaben/Rate-Limit. Zwischen-Optionen nur bei Bedarf: kleines
  Anthropic-Guthaben (CEO-Tor) ODER Rate-Limit-Retry/Backoff im Fallback (on demand baubar).
- **Container als Non-root:** ✅ erledigt 2026-06-26 (sichere Execution ohne IS_SANDBOX-root-Bypass).
- **Supabase** als Queue-/Store-Backend (laeuft aktuell dateibasiert -- funktioniert; Supabase robuster).
- **Finance Stufe 2.5:** ✅ **umgesetzt 2026-07-03** -- echte Token-/Kostenerfassung JE AGENT. Backend-
  `on_usage`-Callback erfasst Subagenten (SDK-`ResultMessage`-Usage inkl. echtem `total_cost_usd`) + OpenAI-
  Fallback-Usage; `KostenStore` hat `agent`-Dimension + `je_agent`-Aggregat (`core/kosten.py`, `backends.py`,
  `bot.py`). (Aus CEO-Repo-Report; siehe `docs/entscheidungs-register.md`.)
- **Secrets rotieren (operativ):** im Chat geteilte Keys (GitHub-PAT, OpenAI, Gemini) + NAS-Passwort neu erzeugen.
- **Partner-/Akten-System (CRM-artig):** Mail-Router (sortiert neue Mails in Partner-Akten), Context-Parser
  (versteht Inhalte, leitet naechste Schritte ab), Calendar-Sync (Termine zu Akten), zentraler Akte-Manager
  (Verwaltung, Suche, Bericht, Alerts), optionaler Trend-Monitor je Partner. Idee aus einem LUNA-Self-Dev-Lauf
  (2026-06-25); bewusst zurueckgestellt. Baut auf Gmail/Kalender (Phase 11) + Notifier auf.
  **Erster Baustein umgesetzt 2026-07-01 (Branch feat/insider-crm, noch nicht deployt):** Collab-CRM unter dem
  CRO -- kanalagnostischer `CrmStore` (`orchestrator/core/crm.py`), Instagram-Webhook, regelbasierte
  Klassifikation + To-do-Vorschlaege, LUNA-OS-App „Collab-CRM". Das kanalagnostische Fundament (Quelle
  instagram|telegram|gmail) ist die Basis fuer den Rest dieses Systems. Live-Empfang wartet auf die Meta-App
  (GATE B). Details in `CRM_PLAN.md`.
