# Roadmap: Google-Zugang der KI auf Googles MCP-Server umstellen

- Status: geplant
- Stand: 2026-12-17
- Arbeitsbranch: `ai/plan-google-mcp` (Plan); Umsetzung je Etappe auf eigenem Branch `ai/google-mcp-g<n>`
- Basiscommit: `9f9ea49`
- Naechster Schritt: CEO-Go fuer G0 (nur lesen und messen, keine Aenderung am Betrieb)
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur
  aktuellen Arbeit. Sie aktiviert keine Umsetzung automatisch.

## Anlass

Google-Mails an den CEO vom Dezember 2026 (Projekt `luna-500508`): KI-Agenten muessen Gmail, Drive und Kalender ab
**2027-02-01** ueber Googles MCP-Server nutzen statt ueber die REST-Schnittstellen. CEO-Auftrag 2026-12-17: Umbauplan schreiben.

## Befund (nur gelesen, 2026-12-17)

**Regel** ([Addendum](https://workspace.google.com/terms/ai-tools), [Kontingente](https://developers.google.com/workspace/guides/quota-pricing)):

- MCP ist Pflicht, wo ein Werkzeug eine KI ist oder von ihr gesteuert wird. Fester Code ohne KI ist nicht genannt (eigene Lesart).
- Ausnahme fuer interne Nutzung gilt nur fuer Google-Workspace-Organisationen. LUNA nutzt ein normales Gmail-Konto: trifft nicht zu.
- Folge bei direktem Zugriff laut Kontingent-Seite: Grenze auf den Standard-Tarif, keine Sperre genannt. Laut Addendum darf Google den
  Zugang aber einschraenken oder beenden. Dann fielen auch Belege, Kalender und Drive-Ablage aus.
- Standard-Tarif kostet nichts; MCP dort 5.000 Anfragen je Tag, Projekt und Produkt. „Scaled“ kostet ab 2027-04-01 und wird **nicht** gewaehlt.

**LUNA heute** (`orchestrator/governance/google_workspace.py`, alles REST):

| Weg | Stellen | Gesteuert von | Ziel |
|---|---|---|---|
| Chat-Werkzeuge fuer Mail, Kalender, Drive, Tabellen | `hoa_tools.py` (`_GOOGLE_TOOLS`), `desktop_werkzeuge.py` | KI | MCP |
| Interne Suche im Chat (Gmail + Drive live) | `hoa_tools.py`, Abschnitt „Live-Quellen“ | KI | MCP |
| Termin-Abgleich und Belegvorschlag aus dem Chat | `hoa_tools.py` (`kalender_abgleichen`, `mail_roh`) | KI loest festen Code aus | G0 klaert |
| Belege, Mail-Auftraege, Firmenakte, Mail-Waechter, Drive-Ablage | `eingangsbelege.py`, `mail_auftraege.py`, `firmenakte.py`, `scheduler.py`, `bot.py` | fester Code | bleibt REST |

**Googles MCP-Server** (Werkzeuglisten am 2026-12-17 direkt von den Servern gelesen, ohne Anmeldung):

| Bedarf | Stand |
|---|---|
| Suchen, lesen, markieren, Entwurf, senden mit Anhang | vorhanden |
| Termin anlegen/aendern/loeschen mit Gaesten und Erinnerung | vorhanden |
| Drive suchen, lesen, hochladen; Tabellen lesen/schreiben | vorhanden |
| Anhang einer Mail herunterladen, Rohfassung mit Anhang | **fehlt** -> Belege bleiben fester Code ueber REST |
| Senden ohne Rueckfrage | offen: Hauptzugang kann eine Bestaetigung verlangen, der einfache Zugang `/mcp/v1self` sendet gar nicht |

## Offene Fragen (werden in G0 beantwortet)

1. Funktioniert der Zugang mit LUNAs Gmail-Konto und einem Dienst ohne Bildschirm? Google nennt persoenliche Konten, aber nicht diesen Fall.
2. Liegt die Nutzung unter den Standard-Grenzen? (Screenshot des CEO aus dem Nutzungs-Dashboard)
3. Duerfen Belege aus Mails dauerhaft gespeichert bleiben? Das Addendum verlangt das Loeschen von Nutzerdaten nach Trennung des Zugangs, die
   Aufbewahrungspflicht verlangt das Gegenteil. Rechtsfrage: CLO-Entwurf, Entscheidung beim CEO, im Zweifel Anwalt.
4. Zaehlt fester Code, dessen Ergebnis spaeter eine KI liest (z. B. Mailtext im Briefing), als „von KI gesteuert“?

## Scope und Nicht-Scope

- **Scope:** Google-Zugriffe, die ein KI-Modell ausloest; Umschalter; Zaehler; Doku.
- **Nicht-Scope:** Kundenversand ueber All-Inkl, Belegimport, Telegram-Bot-Poller, YouTube-Zahlen, Kontowechsel, Tarif „Scaled“,
  Aenderungen an Schluesseln oder Zustimmungen ohne eigene Freigabe (CISO, CEO).

## Etappen

### Etappe G0: Pruefen und messen

- Status: geplant
- Ziel / Scope: offene Fragen 1-4 klaeren; alle Google-Aufrufe nach „KI“ und „fester Code“ zaehlen (eine Woche, nur Anzahl, keine Inhalte).
  Probe gegen den Gmail- und Kalender-MCP mit eigenem OAuth-Client, nur lesen.
- Nicht-Scope: Umstellung des Betriebs.
- Gate: Probe liest eine Testmail und einen Testtermin; Antwort je offener Frage im Register; CISO-Entwurf liegt vor.
- Verifikation: Probeskript -> erwartet: `search_threads` findet genau die eine Testmail.
- Dry-Run: Werkzeugliste abrufen, bevor ein Konto verbunden wird.
- Risiko / Rueckweg: neuer OAuth-Client im Google-Projekt (**CEO legt ihn an und stimmt zu**); Rueckweg = Client loeschen.
- Aufwand / Risiko: klein / niedrig.

### Etappe G1: MCP-Anbindung mit Umschalter

- Status: geplant
- Ziel / Scope: `GoogleMcp` mit denselben Methoden und Rueckgaben wie `GoogleWorkspace`, nur fuer den Chat; Schalter `GOOGLE_KI_WEG=rest|mcp`.
  Alle Schutzregeln bleiben: Bestaetigung vor Senden/Aendern, Fremdtext-Markierung, Schwaerzung von Geheimnissen.
- Gate: Tests fuer jedes Chat-Werkzeug auf beiden Wegen; Gegenprobe: bei `mcp` macht der Chat keinen REST-Aufruf.
- Verifikation: Wachtest -> erwartet: 0 REST-Aufrufe aus Chat-Werkzeugen.
- Dry-Run: Schalter steht nach dem Deploy zunaechst auf `rest`.
- Risiko / Rueckweg: anderes Antwortformat; Schalter zurueck auf `rest`.
- Abhaengig von: G0. Aufwand / Risiko: mittel / mittel.

### Etappe G2: Lesen umschalten

- Status: geplant
- Ziel / Scope: Mail, Kalender, Drive und Tabellen lesen sowie interne Suche ueber MCP.
- Gate: fuenf echte Fragen des CEO im Chat, Antworten gleichwertig; Zaehler unter 5.000 je Tag.
- Verifikation: Zaehler -> erwartet: KI-Aufrufe nur noch „mcp“.
- Risiko / Rueckweg: Schalter zurueck.
- Abhaengig von: G1. Aufwand / Risiko: klein / niedrig.

### Etappe G3: Schreiben umschalten

- Status: geplant
- Ziel / Scope: Termine, Markieren, Entwuerfe, Drive und Tabellen ueber MCP. Verlangt Google beim Senden eine eigene Bestaetigung, legt LUNA
  stattdessen einen Entwurf an (Vorschlag, CEO entscheidet mit dem Go).
- Gate: Testtermin angelegt, geaendert, geloescht; Testmail kommt beim CEO an (Empfaenger pruefen).
- Verifikation: Testmail im Postfach des CEO -> erwartet: genau eine, mit richtigem Betreff.
- Risiko / Rueckweg: doppelte Termine; Schalter zurueck, Testtermine loeschen.
- Abhaengig von: G2. Aufwand / Risiko: mittel / mittel.

### Etappe G4: Trennung festziehen und abschliessen

- Status: geplant
- Ziel / Scope: REST-Weg fuer die KI entfernen, Wachtest dauerhaft, Warnung bei 80 Prozent des Tageskontingents, Doku.
- Gate: eine Woche ohne REST-Aufruf aus dem Chat, CEO-Abnahme.
- Verifikation: Zaehler 7 Tage -> erwartet: KI ueber REST = 0.
- Abhaengig von: G3. Aufwand / Risiko: klein / niedrig.

## Zeitplan (Vorschlag)

| Bis | Etappe |
|---|---|
| 2027-01-06 | G0 |
| 2027-01-15 | G1 |
| 2027-01-20 | G2 |
| 2027-01-27 | G3 |
| 2027-02-01 | Stichtag Google |
| 2027-02-08 | G4 |

## Plan B

Scheitert G0 (Konto oder Dienst ohne Bildschirm nicht moeglich), werden die Google-Werkzeuge im Chat vor dem Stichtag abgeschaltet. Belege,
Termin-Erinnerungen und Drive-Ablage laufen als fester Code weiter. So bleibt das Konto regelkonform, der Chat kann dann nur keine Mails suchen.

## Dokumentation und Definition of Done

Fortschreiben: Changelog, `ROADMAP.md`, `docs/datenfluesse.md` (neue Hosts), `docs/entscheidungs-register.md`, `docs/bekannte-fehler.md`,
`docs/datenschutz-ki-nutzung.md`. Fertig, wenn G0-G4 verifiziert sind und der CEO abgenommen hat.
