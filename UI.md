# UI.md — Design-System der LUNA-Oberflaeche (LUNA-OS Command Center)

> **Single Source of Truth fuer das Aussehen von LUNA-OS.** Jede neue Funktion/jedes neue Panel folgt diesen
> Regeln, damit die Oberflaeche EIN konsistentes, futuristisches „Command Center" bleibt (Jarvis-/HUD-Stil).
> Technische Datei (englische Bezeichner/Tokens erlaubt); nutzersichtbare Texte sind **Deutsch mit echten
> Umlauten** (ae/oe/ue/ss vermeiden -- siehe AGENTS.md Abschnitt 6 gilt fuer .md-Fliesstext, aber UI-STRINGS
> im Code nutzen echte Umlaute).

Ort der Oberflaeche: `orchestrator/channels/web/static/` (`index-v2.html`, `style-v2.css`, `app-v2.js`).

> **Seit 2026-09-29 gibt es nur noch EIN Design: UI-V2 (Abschnitt 11).** Das fruehere Command Center (UI-V1:
> `index.html`, `style.css`, `app.js`, WinBox) wurde auf CEO-Anweisung entfernt; es liegt nur noch in der Git-Historie.
> Die Abschnitte 1–10 beschreiben die Identitaet (Orb, Stimme, Farben, Regeln), die in V2 weiter gilt; Hinweise auf
> Fenster/WinBox/Sidebar sind historisch.

---

## 1. Designsprache (Kurz)

Dunkles, holografisches **Command Center**: tiefes Weltraum-Navy, Neon-**Cyan** als Leitfarbe, **Violett**
als Akzent, Status in Gruen/Amber/Rot. Glasmorphismus-Panels mit duennem Neon-Rand und HUD-Eckwinkeln,
Mono-Schrift fuer Zahlen/Labels, sanfte Animationen (Orb pulsiert mit der Stimme, langsamer Scan-Sweep,
rotierender Reaktor-Ring). Wirkung: ruhig, technisch, „lebendig" -- nie verspielt oder bunt.

---

## 1a. Feste Identitaet (NICHT entfernen / nicht ersetzen)

Diese zwei Elemente sind die unveraenderliche Identitaet von LUNA und bleiben in jeder kuenftigen Version
erhalten:

- **Der LUNA-Orb** (`#luna-orb`) -- das animierte Mond-/Reaktor-Symbol mit den Zustaenden
  **idle / listening / speaking**, audio-reaktiv ueber die CSS-Variable `--energy` (pulsiert mit Lolas echter
  Stimme), mit rotierendem Reaktor-Ring. Er ist das visuelle Herz der Oberflaeche (gross im zentralen
  AI-Core/Hero) und zugleich der **Einstieg ins Live-Gespraech** (antippen = `toggleVoice`). Redesigns duerfen
  ihn umstellen/vergroessern, aber **nie weglassen** und seine drei Zustaende + Audio-Reaktivitaet erhalten.
- **Die Stimme „Lola"** -- die deutsche **ElevenLabs**-Stimme (`voice_id SiMvlSW9cKKHDYT4BzOp`, Modell
  `eleven_turbo_v2_5`, aufgeloest in `voice/voices.py` per Name; ueber `.env LUNA_OS_VOICE_ID` ueberschreibbar)
  ist LUNAs **Standard-Sprachausgabe**. Sie bleibt die hoerbare Identitaet; Browser-Stimme nur als Fallback,
  wenn ElevenLabs nicht erreichbar ist. Stimme nur auf ausdrueckliche CEO-Anweisung wechseln.

**Hologramm (opt-in, ab 2026-07-05, 2D-Living-Portrait ab 2026-07-05):** Alternativ zum Orb gibt es ein
**2D-Living-Portrait** (`static/luna-avatar.js`, **kein 3D/WebGL, kein Three.js**): es nutzt **direkt das
LUNA-Kunstbild** (`static/luna-portrait.png`, per CEO abgelegt) als Ebene und legt darueber ein Canvas mit
holografischem Glow, **Scanline-Sweep**, **pulsierenden Augen-Glints**, **Blinzeln** und einem **Mund-Bloom**,
der **live auf Lolas Amplitude reagiert** (`setEnergy`, gleicher `AnalyserNode` wie der Orb). Screen-Blend stellt
dunkle Bildteile frei -> Hologramm-Look auf dunklem Grund. Zustaende **idle/listening/thinking/speaking/error**.
Es **ersetzt den Orb** an gleicher Stelle (Ecke unten-rechts), **ergaenzt** ihn also, statt die Identitaet zu
brechen: Klick = `toggleVoice`, gleiche Stimme. Umschalter **Orb <-> Hologramm** pro Nutzer (Pref `avatar`),
Feature-Flag `/api/me.avatar_enabled` (env `LUNA_AVATAR`), **lazy-load**, `prefers-reduced-motion` respektiert.
Fehlt das Bild, zeigt das Modul einen holografischen Rahmen ohne Gesicht. Der **Orb bleibt Default und
Pflicht-Fallback** -- das Hologramm ist eine opt-in Darstellungsvariante, kein Ersatz der Identitaet.
Gesichtspunkte (Augen/Mund) sind im Modul als Konstanten justierbar. Der fruehere prozedurale 3D-/GLB-Ansatz
(Three.js/Ready-Player-Me) wurde zugunsten des bildtreuen 2D-Portraits **verworfen** (Aehnlichkeit zum
Kunstbild nur so erreichbar, ohne kostenpflichtige Foto-Avatar-Dienste).

**Stil „Glas“ (CEO 2026-12-07, GLAS G1):** Im Glas-Stil zeigt der LUNA-Knopf (`#v2-orb`) **LUNAs Bild**
(`static/luna-portrait.png`) statt Mond-Orb oder Hologramm (CEO: „lass den Orb weg und nutze Lunas Bild -- ueberall,
wo LUNA dargestellt wird“). Der Knopf bleibt der Einstieg ins Gespraech (`toggleVoice`), die Zustaende bleiben
(listening = Puls). Auf dem iPhone sitzt LUNAs Bild in der Mitte der Menueleiste unten. Im Stil „Jarvis“ bleibt
alles wie oben beschrieben.

---

## 2. Farb-Tokens (CSS-Variablen in `:root`)

Immer diese Variablen nutzen, **keine** Hex-Werte direkt im Komponenten-CSS.

```
--bg0 #03060f   --bg1 #060b1c   --bg2 #0a1430        /* Hintergrund-Tiefen          */
--glass rgba(14,24,52,.55)      --glass-hi rgba(22,38,78,.65)   /* Panel-Fuellungen   */
--fg #e6f1ff    --muted #8aa0c8 --line rgba(120,170,255,.18)    /* Text + Trennlinien */
--cyan #2ee6ff  --violet #a874ff --magenta #ff5cc8              /* Leit-/Akzentfarben */
--green #45f0a6 --amber #ffc14d  --red #ff5c7a                  /* Status             */
--accent = --cyan
--glow-cyan / --glow-violet     /* Standard-Leuchtschatten      */
--radius 14px
--font  (System-Sans)           --mono (System-Mono)
```

**Status-Semantik:** Gruen = aktiv/verbunden/ok · Cyan = live/Information/primär · Amber = Standby/Warnung ·
Rot = Fehler/ueberfaellig/dringend · Violett = sekundaerer Akzent/„erledigt".

---

## 3. Typografie

- **Fliesstext/Titel:** `--font` (System-Sans).
- **Zahlen, Labels, Statuszeilen, Uhr, IDs:** `--mono` (wirkt „technisch").
- **Sektion-/Panel-Header:** UPPERCASE, `letter-spacing: 1.2–3px`, klein (11–13px), Farbe `--muted` oder
  `--cyan`, dezenter `text-shadow` in Cyan.
- **Marke „LUNA":** fett, weit gesperrt (`letter-spacing: 3px`), Cyan-Glow.
- Keine externen Web-Fonts/CDNs (Selbst-Genuegsamkeit + Datenschutz).

---

## 4. Layout (Command Center)

Fester Rahmen, scrollender Inhalt:

```
┌───────────────────────────────────────────────────────────────┐
│ TOPBAR  (Orb · Marke · System-Status · Suche · Uhr · Aktionen) │
├───────────┬───────────────────────────────────────────────────┤
│ SIDEBAR   │  MAIN  =  Panel-Grid (responsive)                  │
│ (Nav +    │   - Hero/Core (animierter Globe/Reaktor)           │
│  Theme +  │   - Panels: Overview, Live-Feed, Organigramm,      │
│  Fokus)   │     Timeline, System/Stats, Memory/Brain, …        │
└───────────┴───────────────────────────────────────────────────┘
```

- **Topbar:** fixe Hoehe, Glas + Blur, untere Neon-Kante.
- **Sidebar:** Navigation; aktiver Eintrag mit Cyan-Balken links + Glas-Highlight; unten Theme-Umschalter +
  Fokus-Modus. Klick auf einen Eintrag oeffnet die jeweilige App (WinBox-Fenster) bzw. das Home-Grid.
- **Main:** CSS-Grid aus Panels (`auto-fit`, min ~280–360px). Reihenfolge nach Wichtigkeit.
- **Voice-Ausloeser:** der **Orb** im Dashboard (antippen = `toggleVoice`, Live-Gespraech). Keine separate
  „TALK TO LUNA"-Leiste unten und **kein** Voice-Status in der Sidebar mehr (2026-07-04 entfernt).
- **Organigramm:** Baum **von oben nach unten** mit Live-Status (`renderAgenten`, App „Organigramm").
  CEO -> LUNA -> **Abteilungen auf ZWEI Reihen** (Reihe A = Dept 0-7, Reihe B = Dept 8-15, je mittig unter
  LUNA) -> Unter-Agenten je darunter. Reihenfolge vertikal: LUNA -> Reihe A -> Reihe-A-Subs -> Reihe B ->
  Reihe-B-Subs; zwischen den Reihen bleibt genug Abstand (`rowGap`), damit Reihe-A-Subs nicht in Reihe B
  stossen. Zwei Reihen halten die Breite bei ~830px (statt ~1580px einreihig) -> kein Horizontal-Scroll
  mehr. Kompakte Boxen (Kuerzel gross + Nummer, Rolle als `<title>`-Tooltip).
- **Hintergrund:** `#starfield` + `#grid` + `#scan` (siehe vorhandenes CSS) -- nie entfernen.
- **App-Fenster:** Detailarbeit laeuft weiter in **WinBox**-Fenstern (Stil `.winbox.modern`), die ueber dem
  Dashboard schweben. Das Dashboard ist die Startseite/Uebersicht, die Fenster sind die Tiefe.

**Responsive:** <=900px -> Sidebar wird zur oberen/aufklappbaren Leiste oder Icons-only; Panel-Grid einspaltig;
WinBox-Fenster vollflaechig (`winGeom()` Mobil-Pfad). <=640px -> Touch-Groessen, Voice-Bar bleibt erreichbar.

---

## 5. Komponenten (Bausteine)

Alle Panels folgen demselben Grundgeruest:

- **Panel:** `.glass`-Card, `border:1px var(--line)`, `border-radius:var(--radius)`, Blur, dezenter
  Innen-Glanz (`inset 0 1px 0 rgba(255,255,255,.06)`), beim Hover Cyan-Rand + `--glow-cyan`.
  Optional **HUD-Eckwinkel** (kleine Cyan-Eckmarkierungen) und ein **Header** (UPPERCASE-Label links,
  optional „● LIVE"-Pille oder „Mehr ›"-Link rechts).
- **Status-Pille:** kleiner runder Farbpunkt + Label (z. B. „● Active", „● Connected", „● Standby") in der
  jeweiligen Status-Farbe, Mono, klein.
- **Feed-/List-Item:** Icon links, Titel (fett) + Unterzeile (muted), rechts Zeit/Badge; Hover dezent
  Cyan-getoent.
- **Stat/Gauge:** runder SVG-Ring (Cyan-Verlauf) mit grosser Mono-Zahl in der Mitte + Label darunter; nutze
  reale LUNA-Zahlen (Antraege, Tickets, Wissens-Items, Meldungen) statt fiktiver Hardware-Werte.
- **Agent-Card:** Name + Status-Pille + dezente Wellenform/Aktivitaet.
- **Quick-Command-Button:** Glas-Button mit Icon + Label, Cyan-Hover-Glow.
- **Orb / Core:** zentrales animiertes Mond-/Reaktor-Symbol (`#luna-orb`, Zustaende idle/listening/speaking,
  audio-reaktiv ueber `--energy`) im AI-Core/Hero -- die feste visuelle Identitaet von LUNA (siehe **1a**),
  zugleich Einstieg ins Live-Gespraech; spricht mit der Stimme **„Lola"** (siehe 1a).
- **Buttons:** `.btn` mit Varianten `ok/warn/info/danger/ghost` (siehe `style.css`); gefuellt = Aktion,
  `ghost` = sekundaer.
- **Badges:** Status-/Kategorie-Badges (`.badge.<status>`), Pillenform, UPPERCASE, Mono.

---

## 6. Bewegung & Effekte

- Subtil und zweckmaessig: Orb-Atmen/Pulsieren, Scan-Sweep, rotierender Reaktor-Ring, „● LIVE"-Blinken.
- Keine harten/schnellen Bewegungen, kein Geblinke ausser Status.
- **`@media (prefers-reduced-motion: reduce)`** schaltet Animationen ab (Pflicht).

---

## 7. Sprache & Inhalt

- Alle nutzersichtbaren Texte **Deutsch mit echten Umlauten** (ä, ö, ü, ß). Code-Bezeichner/IDs/Keys ASCII.
- Labels kurz und praezise; LUNA „spricht" wie ein Teammate, nicht wie ein Debug-Log.
- Echte Daten bevorzugen; wo (noch) keine Daten existieren, klaren leeren Zustand zeigen
  („Keine offenen Aufträge. 🎉"), nicht mit Mock-Zahlen fuellen.

---

## 8. Technische Regeln

- **Theming nur ueber CSS-Variablen** (Abschnitt 2). Neue Farbe noetig? -> zuerst Token definieren.
- **Selbst-genuegsam:** keine externen Fonts/Icon-CDNs/JS-CDNs; vendored Libs unter `static/vendor/`
  (seit 2026-09-29 keine mehr -- WinBox ging mit V1).
- **Cache-Bust:** bei jeder Frontend-Aenderung `?v=N` in `index-v2.html` erhoehen (app-v2.js und style-v2.css).
- **Investment-Command-Center (App „Investment"):** ueber der Watchlist ein „Lern-Loop (Walk-Forward)"-Block
  aus `/api/investment/loop` -- KPI-Kacheln (Richtungsquote, MAE, Baseline, Anteil besser Baseline), Fehler-
  Verlauf als **Inline-SVG** (Modell cyan vs. Baseline gestrichelt, niedriger = besser), Balken je Anlageklasse,
  offene Prognosen und das **Abweichungs-Register**. Charts als Inline-SVG (kein Chart-CDN; selbst-genuegsam).
- **Daten ueber die bestehenden Endpunkte** (`/api/state`, `/api/overview`, `/api/lagebild`, `/api/brain`,
  `/api/chat`, `/api/tts`, SSE `/api/events`); Aktionen laufen ueber die echten Store-Methoden (Changelog +
  CEO-Tor bleiben hart -- die UI ist nur der bequeme Weg).
- **Leck-Schutz/Sicherheit:** keine Secrets ins Frontend; Login (HTTP-Basic) bleibt aktiv.
- **Barrierefreiheit:** ausreichender Kontrast, `prefers-reduced-motion`, Touch-Ziele >=40px.

---

## 9. Eine neue Funktion hinzufuegen — Checkliste

1. Braucht sie eine eigene Ansicht? -> als **App** (WinBox-Fenster) UND/ODER als **Panel** im Command Center.
2. Nur vorhandene **Tokens/Komponenten** verwenden (Panel, Header, Status-Pille, Button, Badge, Gauge).
3. Daten ueber einen `/api/...`-Endpunkt; leeren Zustand sauber gestalten.
4. Deutsch mit Umlauten; `?v=N` erhoehen; `prefers-reduced-motion` beachten.
5. Im Preview verifizieren (Desktop + mobil), dann committen + (bei Bedarf) deployen.

---

## 10. Referenz

Inspiriert vom „JARVIS Command Center"-HUD (CEO-Vorlage 2026-06-28): Sidebar-Navigation, zentraler
AI-Core/Globe, Panel-Grid (AI Core Overview, Live Intelligence Feed, Active Agents, Mission Timeline,
System Monitor, Memory Insights, LLM Status, Quick Commands), durchgehende „Talk to …"-Leiste.
LUNA-Umsetzung nutzt **reale** Daten (Antraege, Meldungen, Research, Second Brain, Lagebild, Provider-Status).

---

## 11. UI-V2 — helles „Flux"-Dashboard (einziges Design seit 2026-09-29)

Seit 2026-07-04 gab es UI-V2 neben dem Command Center („UI-V1"); **am 2026-09-29 wurde V1 entfernt (CEO)** -- V2 ist
das einzige Design. UI-V2 ist ein **helles, glasiges, dashboard-/sektionsbasiertes** Design (Vorbild: „Flux"-Screenshots
@orbixstudiollc) — **ohne Fenster-Paradigma (kein WinBox)**.

- **Einstieg:** Der `/`-Handler liefert immer `index-v2.html`; alte Lesezeichen mit `?ui=v1` und eine gespeicherte
  Einstellung `luna_os_prefs.prefs.ui_version` werden ignoriert. Kein Umschalter mehr.
- **Dateien:** `static/index-v2.html`, `static/style-v2.css`, `static/app-v2.js` (Token-Set `--v2-*`); gemeinsam mit
  der Sprach-/Hologramm-Darstellung: `static/luna-avatar.js`, `static/luna-portrait.png`. Die Dateinamen behalten das
  „-v2“ bewusst (Umbenennen = eigener, spaeterer Schritt).
- **Bindende Regeln gelten weiter:** **echte Daten** (keine Mock-Zahlen; alle Kacheln aus `/api/...`),
  **Deutsch mit Umlauten**, `prefers-reduced-motion`, `?v=N`-Cache-Bust (V2-Assets eigener Zaehler),
  selbstgenuegsam (kein CDN), Modul-Gating via `/api/me`.
- **Feste Identitaet bleibt (Punkt 1a):** **Orb + Stimme „Lola"** sind auch in V2 Pflicht — als Orb-/Voice-
  Launcher unten rechts + Inline-Chat-Panel (kein Fenster). Reuse `/api/chat`, `/api/tts`, `/api/sehen`.
- **Struktur V2 (seit 2026-09-30, `LUNA_OS_UI_ROADMAP.md`):** Kopfzeile mit **4 beschrifteten Bereichen** (`BEREICHE`
  in `app-v2.js`: Geschaeft, Social-Media (bis 2026-12-05 „Content & Collabs“), Investment, LUNA & System), darunter die Unterreihe des Bereichs;
  Glocke oben rechts = Anzahl „dringend“ aus `/api/handlungsbedarf`. Startseite: Handlungsbedarf, 4 Bereichs-Kacheln,
  darunter „Dein Dashboard“ (anpassbar). Bereichs-Startseiten `b-<bereich>` mit Kennzahlen und „Als Naechstes“. Unter
  **900 px** (iPhone, iPad hochkant) ersetzt ein Seitenmenue (☰) die Bereiche. Apps bleiben **geroutete
  Voll-Sektionen** in `#v2-app`. Helles Default-Theme; Dunkel-Variante `html.v2-dark` optional.
- **Neue Sektion einhaengen:** in `SECTIONS` anlegen **und** in `BEREICHE[].teile` eines Bereichs eintragen (sonst ist
  sie nur per Link erreichbar); Kurztext in `TEIL_INFO`.
- **Mobil-Regeln:** `[hidden]` gewinnt immer (BF-46); Abstaende mit `env(safe-area-inset-*)`; unter 700 px stapeln
  Seitenkoepfe, Tabellen wischen in der Karte; auf Touch-Geraeten Tipp-Flaechen >= 44 px, Eingabefelder 16 px
  (sonst zoomt iOS). Pruefung: keine Seite breiter als 390 px.
- **Anmeldung:** `/login` (Formular fuer den Schluesselbund, Passkey/Face ID ueber `static/passkey.js`), Sitzungs-Cookie
  30 Tage; 401 aus der API leitet automatisch zur Login-Seite.
- **Belege ganzseitig (CEO 2026-09-28):** Angebote, Auftraege, Rechnungen, Belege und alle weiteren Buchhaltungs-Ansichten
  (Editor **und** Detail) oeffnen immer ueber die ganze Flaeche (`openModal(titel, html, true)` -> `.v2-modal-card.breit`),
  mehrspaltig auf breiten Bildschirmen. Auch die Firmenseite (Kunden/Lieferanten/Partner) oeffnet seit 2026-12-04 ganzseitig, ab 1100 px zweispaltig
  (`.v2-kd`). Seit FIRMENSEITE F1-F5: Kopfkarte mit Knoepfen + vier Kennzahlen, darunter Reiter Uebersicht · Projekte
  (Lieferant: Belege & Zahlungen) · Dokumente · Mails · Kontakt & Stammdaten · Verlauf (Zeitachse); Stammdaten nur lesend,
  Formular per „Bearbeiten“; Reiterleiste klebt oben und ist am iPhone seitlich wischbar.
  Am breiten Bildschirm nutzen die Listen die Breite (CEO 2026-12-04 „nicht so viel weisser Platz“): Dokumente als
  Kacheln je Art (kleine Gruppen nebeneinander, ab 3 Dateien volle Breite), Mails/Projekte/Verlauf in Spalten (`.v2-spalten`).
- **Neue Funktion in V2:** als Kachel (Dashboard) und/oder als Sektion; nur `--v2-*`-Tokens/`.v2-*`-Komponenten
  (`.v2-tile`, `.v2-kpi`, `.v2-badge`, `.v2-table`, Gauge) verwenden; Daten ueber vorhandene `/api/...`-Endpunkte.

### Stil „Glas“ neben „Jarvis“ (GLAS G1, CEO 2026-12-07)

- Umschalter in Einstellungen -> Darstellung: **Stil Jarvis / Glas**, je Geraet (`localStorage luna-v2-stil`), flackerfrei
  im Kopf von `index-v2.html` gesetzt (Klasse `html.v2-glas`). Hell/Dunkel gilt in beiden Stilen.
- Glas: farbige weiche Flaechen im Hintergrund, Karten/Leisten mit `backdrop-filter: blur(22px) saturate(180%)`, helle
  Lichtkante oben, Glanz-Verlauf; Text auf ausreichend deckenden Flaechen (hell `.52`/`.78`, dunkel `.55`/`.82`).
  Am Rechner schwebt die Kopfzeile als Glas-Leiste.
- iPhone (bis 700 px): schlanke, symmetrische Menueleiste unten (`#v2-tabbar`, 54 px hoch, gleich breite Felder):
  Start, To-dos, **LUNA (Bild) in der Mitte**, Geschaeft, Social -- immer gerade Zahl Ziele links/rechts; Safe Area unten.
  Der schwebende LUNA-Knopf entfaellt dort.
- Alle Glas-Regeln haengen an `html.v2-glas`; Jarvis bleibt unveraendert (Test `test_ui_glas.py`).
- **GLAS G2 (Glas-Pruefung 2026-12-07):** Unschaerfe nur auf der Bedienebene (Kopfzeile, Unterreihe, Menues, Fenster,
  Leiste unten; Fuellung `--g-glas` hell .72 / dunkel .58). Inhaltskarten nahezu deckend (`--v2-card` .86) mit Glanz, ohne
  Unschaerfe; Karte in Karte ohne zweiten Glas-Rand. Saettigung 150 %. Statusfarben im Glas-Stil auf mind. 4,5:1 ueber
  allen Hintergrundfarben (hell dunkler, dunkel heller; weisse Schrift auf Statusflaechen dunkel eigene Flaechenfarbe).
  „Transparenz reduzieren“/„Kontrast erhoehen“ (iOS/macOS) schalten auf feste Flaechen. Kontraste rechnet der Test nach.
- **GLAS G3 (CEO 2026-12-07: „nicht wirklich Glas … zartes Feeling, leicht wirken“):** Kopfzeile ist EINE Glasleiste, das
  Hauptmenue darin ohne eigenen Kasten (Regel per `#v2-nav`, sonst gewinnt die spezifischere G1-Regel), nur der aktive Punkt
  als zarte Pille; Untermenue nur Schrift, aktiver Punkt als Glaspille mit Akzentschrift (dunkel: helle Schrift). Inhalt als
  mattes Material: Karten 50 % (hell) / 56 % (dunkel) mit Unschaerfe ohne Saettigung, weicher Schatten, feine Lichtkante;
  Hintergrund dafuer blasser. Eingaben/Umschalter halbdurchsichtig. Lesbarkeit weiter >= 4,5:1 (Textfarben im Glas-Stil
  nachgedunkelt, im Dunkeln Flaechen mit weisser Schrift in dunklerem Blau); der Test liest Werte und Hintergrund aus dem CSS.
- **GLAS G4 (CEO 2026-12-07: „jeder Hauptmenuepunkt einen eigenen kleinen Container, der frei steht“):** am Rechner (ab 901 px)
  keine Kopfleiste mehr -- Logo, jeder Menuepunkt, Suche, „LUNA fragen“, Glocke und Profil schweben als eigene Glas-Chips
  (`--g-chip`, eigene Unschaerfe, 8 px Abstand); aktiver Bereich als hellerer Chip. 901-1320 px: nur Symbole, aktiver Bereich
  mit Namen (Name sonst als Tooltip). „LUNA fragen“ wird nie abgeschnitten (die Suche gibt nach). Schmal (iPhone/iPad hoch)
  bleibt die Glasleiste.
- **UI_FEINSCHLIFF F7 (CEO 2026-12-07) -- leere Zustaende und Kleinigkeiten:** `emptyRow()` allein in einer Kachel oder einem
  Kartenraster wird automatisch zur Hinweiskarte mit Symbol; Knoepfe nur fuer das iPhone mit `.v2-nur-schmal`.
- **OFC_BEITRAGSLAUF B1/B2 (CEO 2026-12-08) -- Beitragsseite:** Kachel „📧 Zahlungsaufforderung <Jahr>“ (w12) zwischen KPI-Reihe
  und Liste: Zaehler als Badges, Stand-Zeile, Knoepfe Vorschau/Testmail, „An N senden“ (erst nach Testmail aktiv), Anhalten.
  Je Zeile „Zweck <Jahr>-<Nr>“ und Versand-Badge; Mails an Mitglieder immer mit `confirm()` und Zahl/Empfaenger im Text.
  B3: Teil-/Ueberzahlung als gelbes Badge in der Zeile des Zahlungseingangs (💶 Eingaenge).
  B4: Abschnitt „🔔 Erinnerung“ in derselben Kachel (`.v2-ofc-erin`, Trennlinie oben): Stand, „Erinnerung ansehen“, „Automatik aus/an“, „Anhalten“; Zeilen-Badge „🔔 erinnert <Datum>“.
  B5: Abschnitt „✂️ Kuendigung“ (vor dem 15.01. nur Hinweis und Vorschau, danach „Alle N kuendigen“), Reiter „Vorgemerkt“,
  Zeilen-Knopf „✂️ kuendigen“ und rote Badges „zur Kuendigung vorgemerkt“ / „gekuendigt <Datum>“.
  B6: Nach „Speichern“ im Mitglieder-Dialog mit geaenderter Mitgliedschaft oeffnet sich sofort die Mail-Vorschau (An, Betreff,
  Text) mit „📧 Senden“ / „Nicht senden“; ohne Adresse oder im Archiv nur ein Hinweis.
- **Verlauf wie ein Chat (OFC_NACHRICHTEN N3, CEO 2026-12-09):** ganzseitiger Dialog, `.v2-nv-liste` mit festem Hintergrund (nie halb
  durchsichtig ueber der Seite), `.v2-nv-mail.rein` links grau, `.raus` rechts blau, `.neu` gelb umrandet, `.v2-nv-tag` Tagestrenner,
  lange Texte `.v2-nv-text.zu` + Knopf „mehr anzeigen“, Mailtext immer per `esc()` als Text. Muster auch fuer andere Konversationen.
  Baustein `nvListe(ziel, daten, suche)`; seit 2026-12-09 auch im Geschaeftsbereich: Firmenseite Reiter „Mails“ (`.v2-nv-inline`,
  hoechstens 70 % Bildhoehe) und „Verlauf (n)“ am Ansprechpartner; „📄 Original“ in der Kopfzeile oeffnet die PDF-Ansicht.
- **Saeulen S22 (CEO 2026-12-09) -- Soll/Ist:** Kachel „Wo stehen wir?“ (`.v2-sl-stand`, drei Spalten, iPhone untereinander) mit
  Gate-Auswahl (`select[data-sl-gate]`, Gates ohne Geldziele `disabled`) und `<details class="v2-sl-erkl">`; Kachel „Ziele je Saeule“
  (Spalten Ist Ø 3, Soll, erreicht mit Balken `.v2-sl-balken` gruen ab 95/gelb ab 80 %, Ist letzter Monat), Wisch-Hinweis auf dem iPhone.
- **Saeulen (CEO 2026-12-09) -- Unterpunkte klappbar:** Gruppen mit Unterpunkten bekommen einen Knopf `.v2-sl-auf` (›, gedreht = offen,
  `aria-expanded`) in der ersten Zelle -- nie `data-act` an der Zeile, sonst wird die Rechentabelle auf dem iPhone zur Karte;
  Standard zu (`tr.v2-sl-zu`), Zustand je Geraet in `localStorage` (`luna-sl-auf`); Unterpunkte unter dem Namen eingerueckt.
- **UI_FEINSCHLIFF F6 (CEO 2026-12-07) -- Kartenraster:** `.v2-cards` ab 621 px automatisch als Mauerwerk (`mauerwerk`), iPad
  2 Spalten, iPhone 1 Spalte; lange Texte in Karten mit `.v2-kuerzen` + Knopf `.v2-mehr` (`data-act="mehr-zeigen"`). Fremdtexte mit
  HTML-Codes vor dem Ausliefern umwandeln (Beispiel `_ohne_html_codes` in `app.py`), die Oberflaeche maskiert selbst.
  Karten, die nachtraeglich wachsen (Video, Bild), misst `MAUER_WAECHTER` neu (BF-134); Videos trotzdem mit `aspect-ratio` anlegen.
- **UI_FEINSCHLIFF F5 (CEO 2026-12-07) -- Rechner-Breiten:** Kachelbreiten `w3 w4 w5 w6 w7 w8 w12` (jede benutzte Breite muss im
  CSS stehen -- Test prueft das). Lange OFC-Listen ab 1200 px zweispaltig (`.v2-liste-zwei`, automatisch). Stapel (`stapel()`)
  zaehlen fuer die F2-Regel als Nachbar.
- **UI_FEINSCHLIFF F4 (CEO 2026-12-07) -- iPhone-Tabellen und -Zeilen:** Tabellen mit anklickbaren Zeilen (`tr.klick` oder
  `data-act`) werden unter 620 px automatisch zu Karten (Spaltenueberschrift als `data-label`); wer eine Liste als Tabelle baut,
  braucht nur `<thead>` und anklickbare Zeilen. Rechentabellen ohne anklickbare Zeilen bleiben wischbar. Gequetschte
  `.v2-list-row` stapeln sich auf dem iPhone (Datum/Status oben, Text volle Breite).
- **UI_FEINSCHLIFF F3 (CEO 2026-12-07) -- „Direkt zu“:** Karten der Bereichs-Uebersicht als `.v2-sprung-reihe` mit `--sp-n`
  (Rechner gleichmaessig ueber die Breite, max. 4 je Reihe, ausgeglichen; iPad/iPhone 2 Spalten). Bereiche mit nur einer Seite haben
  keine Uebersicht (Weiterleitung auf die Seite).
- **UI_FEINSCHLIFF F2 (CEO 2026-12-07) -- kurze Kacheln:** eine Kachel, die neben einem Nachbarn > 110 px leer waere, endet mit
  ihrem Inhalt (`kurzeKacheln`, `.v2-kurz`, automatisch). Mehrere kurze Kacheln neben einer langen: `stapel("w4", kachel1 + kachel2)`
  (Spalte untereinander); lange Listen in breiten Kacheln: `.v2-zwei-spalten`; Einstellungs-Zeilen zweispaltig: `.v2-set-zwei`.
  Startseite: Zeit als Leiste (`v2-zeit-leiste`) ueber dem Handlungsbedarf.
- **UI_FEINSCHLIFF F1 (CEO 2026-12-07) -- Kennzahl-Reihe:** Kennzahl-Kacheln nicht mehr von Hand anordnen; aufeinanderfolgende
  reine Kennzahl-Kacheln (Titel, Zahl, Unterzeile, kleiner Balken), die eine ganze Reihe bilden, fasst `kennzahlReihen` nach jedem
  Seitenaufbau zu `.v2-kz-reihe` zusammen: Rechner volle Breite gleich verteilt, iPad 2 (bzw. 3) Spalten, iPhone 2 Spalten, ungerade
  letzte volle Breite. Neue Kennzahl-Kacheln einfach hintereinander in das Raster setzen. Pruefung jeder UI-Aenderung mit
  `scripts/ui_pruefung/` (F0).
- **MENUE M1-M3 (CEO 2026-12-07):** Bereich „🏛 Selbststaendigkeit“ (Saeulen, Plan & Meilensteine, Kneipen); Zeit nicht im
  Seitenmenue (Start-Kachel, Auftrag). Hauptmenue frei anordnen (Griff ziehen im Seitenmenue oder in den Einstellungen,
  `PREFS.menue`); Leiste unten in den Einstellungen waehlen und anordnen (`PREFS.leiste`). Sortierlisten: Griff 44 px,
  `touch-action: none`, Pfeiltasten. Kopfzeile am Rechner bis 1680 px (Glas) bzw. 1320 px (Jarvis) nur Symbole.
- **GLAS G6 (CEO 2026-12-07):** Menuebaender (Untermenue, Knopfleiste im Seitenkopf, Leiste unten) wischen seitlich und blenden
  am Rand weich aus, solange dort noch Punkte liegen; die Seite selbst verschiebt sich nie seitlich. Leiste unten = Start + alle
  Bereiche, ohne LUNA-Knopf. Seitenmenue: Hauptpunkte mit Symbol, Bereiche klappbar (Standard zu), Unterpunkte eingerueckt an einer
  Linie; Hintergrund Glas (`--g-lade`, Lesbarkeit >= 4,5:1 im Test).
- **GLAS G5 (CEO 2026-12-07):** LUNA-Logo und Schriftzug oben links ohne Chip/Rahmen, frei auf dem Hintergrund.
- **Standard seit 2026-12-07 (CEO):** Glas ist der Standard-Stil (auch ohne gespeicherte Wahl bzw. ohne Browser-Speicher); Jarvis
  bleibt in Einstellungen -> Darstellung je Geraet waehlbar.

### Social-Media -> Reichweiten: Meta-Zahlen (META_ZAHLEN MZ5, 2026-12-05)

- Bereich heisst seit 2026-12-05 **Social-Media** (vorher „Content & Collabs“, CEO).
- Unter den Plattform-Karten: Facebook und Instagram „letzte 28 Tage“ (Tageskurve Aufrufe als SVG mit
  `preserveAspectRatio="none"` + `vector-effect="non-scaling-stroke"`, Summen-Zeilen `v2-kv`), „Top-Beitraege · 30 Tage“
  (zwei Spalten `.v2-mz-zwei`, unter 760 px untereinander), „Instagram-Zielgruppe“ (Prozent-Balken `.v2-mz-bar`),
  „Stories & Einnahmen“. Aktive Waechter-Meldungen als rote Zeile ueber den Kacheln.
- Zahlen kommen aus `GET /api/reichweite/meta` (nur lesend); Einnahmen sind immer als Meta-Schaetzung gekennzeichnet.
- **Abdeckung (SOCIAL_ZAHLEN_NETZ N5, 2026-12-08):** Kachel `w12` „🧩 Abdeckung · letzte 30 Tage“ unter dem Engagement-Verlauf:
  je Reihe eine Zeile `.v2-abd-zeile` (Name + „gesichert/erwartet“, Farbe gruen voll / gelb offen / rot verloren) und 30
  Tagesfelder `.v2-abd` im Raster `repeat(30, minmax(0, 1fr))` (volle Breite, keine Leerflaeche): `ok` ✓ gruen, `nach` ↺
  Akzent, `fehlt` ✗ rot, `offen` · gelb, `morgen` nur Rahmen, `vor` schraffiert; Legende oben, Achse (erster Tag, Mitte,
  „heute“) unten, darunter das Lebenszeichen des Story-Laufs. Unter 700 px Name ueber der Tageszeile, Felder 14 px hoch,
  gruene Felder ohne Zeichen. Tageskurven (`mzLinie`, `mzErKurve`) legen die Werte auf eine lueckenlose Tagesachse
  (`mzTagesachse`) und zeichnen fehlende Tage als Unterbrechung (`mzStuecke`), nicht als Verbindungslinie.
  Seit N6c (2026-12-08) zusaetzlich die YouTube-Reihen (erst ab dem ersten gesicherten Tag); `morgen` heisst „kommt noch“
  (heute bzw. 3 Tage YouTube-Verzug). App v254.
  **CEO 2026-12-08:** Tagesfelder **heute links**, nach rechts in die Vergangenheit (Achse „heute“ · Mitte · aeltester Tag);
  eigene Legende `.v2-abd-leg` (nicht `.v2-legend` -- deren `<i>` sind runde 9-px-Punkte) mit Feldern wie im Raster
  (22×18 px) fuer alle sechs Zustaende inkl. „kommt noch“. Style v148 / App v255.
- **Postings (POSTINGS P3, 2026-12-08):** Unterpunkt `postings` („🧾 Postings“) unter Social-Media zwischen Reichweiten und
  CRM. Kopf mit Summen (Beitraege, Aufrufe, Interaktionen, +Follower der Auswahl); Kachel „Filter“ mit Chips `.v2-chip`
  (Kanal, Art, Zeitraum) und Textsuche (Enter); Liste `.v2-po-liste`: Vorschaubild 56 px, Kanal · Format · Datum, Text-Anfang
  (Stories grau „Story“), dann Aufrufe, Erreicht, Interaktionen, Engagement, +Follower; am Rechner Tabelle mit sortierbaren
  Spaltenkoepfen, bis 900 px Zahlen in einer Reihe unter Bild/Text (feste 64-px-Bildspalte), bis 520 px fuenf gleiche Spalten
  ueber die volle Breite mit kurzen Beschriftungen. „–“ = liefert der Kanal fuer die Beitragsart nicht (Tooltip). Klick ->
  Verlauf je Beitrag (`mzBeitragDetail`). 50 je Seite, „Weitere laden“. Daten `GET /api/reichweite/postings`, Bilder
  `GET /api/reichweite/bild/<plattform>/<id>`. Style v150 / App v257.
  **Neu gestaltet (CEO 2026-12-08, „ohne die ganzen Freiflaechen“):** statt Filter-Kachel und Tabelle eine kompakte Leiste
  `.v2-po-leiste` (Chips Kanal/Art/Zeitraum, darunter Sortierung `#po-sort` + Suche ueber die volle Breite) und Karten
  `.v2-po-karte` im Raster `repeat(auto-fill, minmax(300px, 1fr))` (Rechner 4, iPad 2, iPhone 1): oben Bild 76 px + Kanal/Datum
  + bis zu 3 Zeilen Text, unten Zahlenleiste `.v2-po-zahlen` (5 gleiche Spalten, sortierte Zahl in Akzentfarbe).
- **Kopfreihe Social-Media symmetrisch (CEO 2026-12-08):** fuenf gleich aufgebaute Kacheln `kanalTile` in einer
  Kennzahl-Reihe (`.v2-sm-kopf`, `--kz-n:5`): Follower (YouTube = Abonnenten), **Engagement-Rate (eigene Kachel, gesamt + je
  Kanal, YouTube eingerechnet)**, Aufrufe 7 Tage, Interaktionen 7 Tage, neue Follower 7 Tage -- je grosse Zahl (+ Delta), dann
  Instagram/Facebook/YouTube mit Farbpunkt `.v2-sm-kanaele`, Fusszeile `.v2-sm-fuss` per `margin-top:auto` auf einer Linie.
  Style v151 / App v258.
- **Startseite Social-Media (MZ7):** ueber den Bereichs-Kennzahlen vier Kacheln `w3` (Follower gesamt mit Engagement-Rate daneben `.v2-sm-zwei`, Aufrufe 7 Tage,
  Interaktionen 7 Tage, neue Follower netto; Vergleich zur Vorwoche nur als Prozent im Badge, Vorwochenwert in der
  Unterzeile), Kurve `w8` „Aufrufe je Tag · 28 Tage“ (Facebook `--v2-ak-0`, Instagram `--v2-ak-2`, gemeinsame Skala,
  Legende immer sichtbar), Kachel `w4` „Diese Woche“. Einnahmen nur mit Recht „finanzen“.
- **YouTube in der Uebersicht (CEO 2026-12-08):** Follower gesamt, Aufrufe/Interaktionen/neue Follower 7 Tage rechnen YouTube
  mit (Abonnenten = Follower; Interaktionen = Likes + Kommentare + Shares), Aufschluesselung „Facebook · Instagram · YouTube“.
  YouTube hat ein eigenes 7-Tage-Fenster bis zum letzten gelieferten Tag (`woche.youtube.bis`, 2-3 Tage Verzug), Hinweis in der
  Fusszeile. Dritte Farbe `--v2-ak-3` (hell #0e7490, dunkel #5eead4; OKLab-Abstand >= 10,5 auch bei Rot-Gruen-Schwaeche --
  YouTube-Rot waere zu nah am Instagram-Pink). Aufrufe-Kurve mit drei Linien und Unterbrechung bei fehlenden Tagen;
  Follower-Wachstum dreispaltig `.v2-mz-drei` (YouTube aus Tageswerten zurueckgerechnet). Style v149 / App v256.
- **Startseite Social-Media (MZ9):** unter „Diese Woche“ die Kacheln „Neue Leute erreicht“ (`w4`), „Format-Mix“ (`w8`,
  gestapelte Balken `.v2-mz-stapel` mit Legende), „Qualitaet je 1.000 Erreichte“ (`w6`, Tabelle IG/FB, „Ø davor“),
  „Geld je 1.000 Aufrufe“ (`w6`, Saeulen `.v2-mz-saeulen`, nur Finanzrecht), „Follower-Wachstum“ (`w12`, zwei Linien +
  Wochenbalken `.v2-mz-netto`). **Detail je Posting** nur per Klick (`data-act="mz-beitrag"`) als ganzseitiges Modal:
  Kachel „Letzter Stand“ (`.v2-mz-kpis`), Kurven ueber Stunden seit Veroeffentlichung, Zuschauer-Kurve, Tabelle der Staende.


- **AGB in der Versandvorschau (VERTRAGSWERK V4, 2026-12-15):** Angebot/Auftragsbestaetigung zeigen unter „Anhang“ eine
  zweite Zeile „AGB (Stand TT.MM.JJJJ)“ (`agbZeile(v)`, Link auf `/api/crm/agb/<art>/<nr>/pdf`), nur mit gepruefter
  Fassung; Belegblatt-Kopf: „AGB: Stand … (Version n)“. Teilen-Menue teilt beide PDFs.

- **Kooperationsvertrag am Auftrag (VERTRAGSWERK V3, 2026-12-15):** Box „📝 Kooperationsvertrag“ (`vtLaden`, `#vt-box`) mit
  Status-Badge, Versionen, fehlenden Angaben, Vorschau, Senden, „Unterschrieben zurueck“ (Upload). AB-Versand: Haken
  „Kooperationsvertrag mitsenden“ (`#abs-vertrag`) laedt Text und Anhaenge neu.

## EÜR wie in WISO (2026-12-17)
- Finanzen -> EÜR, Umschalter „Wie in WISO“ / „Nach LUNA-Kategorien“. Je WISO-Seite eine Kachel mit Weg, Feldern in WISO-Reihenfolge und Seitensumme.
- `.v2-wiso-feld`: Name, Betrag, „Betrag kopieren“, „Eingetragen“; aufgeklappt Einzelposten, „Liste kopieren“ und ⇄ (Feld wechseln). iPhone: Knoepfe unter dem Feld.

**OFC-Mails gelesen (2026-12-18):** In der Mitgliederliste stehen bei neuen Mails „✓ Gelesen“ je Person (Text auch auf dem iPhone sichtbar) und
darueber „✓ Alle Mails als gelesen markieren“; der Filter „neue Mails“ zeigt auch Anfragen und Archiv. Glocke und „Zu erledigen“ haben denselben
Knopf. Markiert wird nur bis zum Stand der Anzeige, spaeter eingetroffene Mails bleiben neu.
