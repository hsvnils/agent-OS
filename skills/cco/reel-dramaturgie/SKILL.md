---
name: reel-dramaturgie
version: 1.1.0
beschreibung: Waehlt das passende Reel-Format und plant Dramaturgie, Schnittrhythmus und Laenge fuer maximale Watchtime.
lizenz: intern
autor: Claude Code fuer den Head of Agents (AGENTEN_AUSBAU A2, 2026-10-05)
governance: intern
modell: Richtwert (modell-agnostisch)
---

# Skill: Reel-Formate und Dramaturgie (CCO)

## Wann anwenden
Wenn eine Idee in ein Format gegossen wird, beim Schnittplan fuer den Video-Cutter oder wenn ein Reel schwach lief.

## Formate (Auswahl)
- **Spieltag/Stadionerlebnis** (Anreise, Stimmung, Moment) · **Reaktion** (Tor, Ergebnis) · **Vorher/Nachher** ·
  **POV** · **Liste/Ranking** („3 Dinge ...“) · **Mini-Story mit Twist** · **Behind the Scenes** (Kundendreh) ·
  **Test/Challenge** (Produkt, Kunde) · **Talking Head mit B-Roll**.

## Dramaturgie-Regeln
- Spannung bis zum Ende halten (Frage im Hook, Aufloesung spaet); Loop-Faehigkeit pruefen (Ende fuehrt in den Anfang).
- Schnittrhythmus: alle 1-3 s ein neuer Reiz (Schnitt, Zoom, Overlay); ruhige Momente bewusst setzen.
- Untertitel/Overlays fuer Stummschauer; wichtige Infos nicht in die oberen/unteren Plattform-Zonen legen.
- Laenge an Inhalt koppeln: lieber 20 s dicht als 45 s mit Leerlauf.

## Produktionsablauf fuer groessere Videos (CUTTER_ARBEITSWEISE W1, 2026-12-07)
Fuer Sponsor-/Kooperationsvideos, Saison-Trailer und alles ueber einen Nachtlauf-Reel hinaus. Jede Phase endet mit einer
Freigabe durch den CEO; erst danach beginnt die naechste.
1. **Brief als Ereignistabelle:** Geschichte in einem Satz, dann jedes Ereignis mit Sekunde und Bild (30 fps): Hook,
   Schnitte, Bewegungen, Einblendungen, Ton-Akzente, Abspann. Der Name (Marke/Partner) faellt in der ersten Sekunde.
2. **Look-Test:** vier Standbilder (Hook, Mitte, Hoehepunkt, Abspann) im geplanten Look. Erst nach Freigabe wird gerendert.
3. **Rohschnitt** nach der Tabelle; der Cutter schreibt sie in `metadata.json` (`ereignisse`).
4. **Ton:** Akzente genau auf Bildereignisse, Sprache mindestens 15 dB ueber Hintergrund, Master -14 LUFS / -1 dBTP.
5. **Formate:** 9:16 zuerst; andere Formate neu kadrieren, nie nur beschneiden.
6. **Endabnahme** am iPhone; Posten bleibt CEO-Tor.

Regeln dabei:
- **Timing fest, Bild austauschbar:** Steht die Tabelle, bleiben alle Zeitpunkte. Ein schwacher Clip wird getauscht,
  nicht neu geschnitten (Cutter: `python -m cutter.reel_daily --tauschen <metadata.json> --nr N --durch <clip>`).
- **Ein roter Faden:** ein Motiv oder Gegenstand traegt durch das ganze Video (z. B. Schal, Ball, Vereinsfarbe).
- **Klarer Look:** kein starker Weichzeichner-Glanz, kein Filmkorn, keine bunten Farbraender -- das wirkt schnell nach KI.
- **Nur eigenes oder freigegebenes Material:** fremde Logos, Marken, Stimmen und Musik nur mit Recht dazu.

## Diagnose bei schwachem Reel
Abbruch frueh -> Hook; Abbruch Mitte -> Tempo/Beat fehlt; viele Views, wenig Interaktion -> CTA/Pointe;
wenig Reichweite -> Format/Thema/Postingzeit. Zahlen (Watchtime, Reichweite) liefert LUNA bzw. der CDO.

## Ausgabe
Format-Empfehlung mit Begruendung, Beat-Liste mit Zeitmarken, Schnitt-Hinweise fuer den Cutter, bei Diagnose drei
konkrete Aenderungen. Entwurf -- Posten bleibt CEO-Tor.
