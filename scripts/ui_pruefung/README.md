# UI-Pruefung (UI_FEINSCHLIFF F0)

Prueft alle Seiten von LUNA-OS auf leere Flaechen, Luecken in Kachelreihen, Asymmetrien und seitlichen Ueberlauf -- als
iPhone 17 Pro (402 px), iPad (820 px) und Rechner (1440 px). Gate jeder Feinschliff-Etappe (`UI_FEINSCHLIFF_ROADMAP.md`).

Laeuft auf dem MACO470 (WSL + Edge unter Windows). Daten liegen ausserhalb des Repos in `~/.cache/luna-ui-pruefung`
(enthalten Geschaeftsdaten, nie committen; Ordner per `UI_PRUEFUNG_DATEN` aenderbar).

1. Testdaten lesend holen: `python3 scripts/ui_pruefung/daten_holen.py`
2. Testserver starten: `python3 scripts/ui_pruefung/server.py &` (Port 8898, nur lokal; POST wird nicht gespeichert)
3. Messen und abbilden: `python3 scripts/ui_pruefung/lauf.py --name vorher` (alle 80 Ansichten aus `ansichten.txt`)
4. Auswerten: `python3 scripts/ui_pruefung/auswerten.py --lauf nachher --vergleich vorher`

Messregeln stehen in `audit.js` (Reihe mit > 12 % Luecke rechts, Kachel mit > 110 px leerer Hoehe, Inhalt < 45 % der
Kachelbreite, senkrechte Luecke > 90 px, seitlicher Ueberlauf). Fehlende Datenquellen schreibt der Server nach `fehlt.txt`;
der naechste `daten_holen.py` holt sie mit.
