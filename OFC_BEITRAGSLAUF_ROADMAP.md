# Roadmap: OFC-Beitragslauf 2027 -- Zahlungsaufforderung, Abhaken, Erinnerung, Kuendigung

- Status: in Umsetzung
- Stand: 2026-12-08
- Arbeitsbranch: `ai/plan-ofc-beitragslauf` (Plan); Umsetzung je Etappe auf eigenem Branch `ai/ofc-beitrag-b<n>`
- Basiscommit: `682271b`
- Naechster Schritt: B1-B5 live. B6 (Mail bei geaenderter Mitgliedschaft, CEO 2026-12-09) gebaut (Branch
  `ai/ofc-mitgliedschaft-mail`, Beispiele und Texte abgenommen) -> Push, Merge, Deploy. Abnahmen: 08.01.2027 Erinnerung (B4),
  15.01.2027 Vormerk-Telegram und erste Kuendigung (B5); danach Roadmap abschliessen.
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur aktuellen Arbeit.
  Sie aktiviert keine Umsetzung automatisch.

## Auftrag (CEO, 2026-12-08)

„Ich moechte, dass wir die E-Mail fuer die Mitgliedsbeitraege jetzt schon rausschicken, dass sie zum 1.1. faellig sind. Und
dafuer brauche ich irgendwo einen Button. Dann muessen wir natuerlich gucken, dass die, wenn die eingehen, dann abgehakt
werden. Wir brauchen also den Verwendungszweck … Mitglieder, die am 8.1. noch nicht bezahlt haben, sollen nochmal automatisiert
eine Erinnerung bekommen. Wenn sie dann weitere 7 Tage spaeter nicht bezahlt haben, dann werden die vorgemerkt fuer eine
Kuendigung. Und die Kuendigung will ich im System dann aber freigeben. Und wenn ich da drauf druecke, dann sollen die eine
E-Mail bekommen mit der Information Kuendigung wegen nicht bezahlter Mitgliedsbeitraege. Und dann werden die jeweiligen
Kontakte automatisch archiviert.“ Nachtrag: Verwendungszweck „2027-0001“ (Jahr-Mitgliedsnummer).

## Analyse (read-only, 2026-12-08)

- **Mitglieder** (eigenes Verzeichnis `core/ofc_verzeichnis.py`, seit OFC_MITGLIEDER nur noch in LUNA-OS): 119 Mitglieder,
  davon **64 Gold** (alle mit Mailadresse, Beitrag-Feld je 40,00 €), 54 Standard (kostenfrei), 1 unklar, 0 Foerder;
  4 bereits im Archiv („Gekuendigt (Archiv)“ -- an diese Nummern geht schon heute keine Nachricht mehr,
  `gekuendigte_nummern`). Mitgliedsnummern durchgehend vierstellig.
- **Soll-Beitrag** gibt es schon (`core/ofc_beitraege.py`, OFC_KASSE KA0): Gold 40 €, Foerder eigener Betrag (mind. 40,01 €),
  Standard/Ehren 0 €, Beitragsjahr = Kalenderjahr (E-K1).
- **Zahlungseingaenge** kommen schon automatisch: `core/ofc_eingang.py` liest die PayPal-Mails „Zahlung erhalten“ im
  Postfach moin@hsvinside.de (nur lesend) mit Zahlername, Betrag, **Mitteilung** und Transaktionscode; Beitraege werden heute
  ueber Name + Betrag erkannt (OFC_KASSE KA1, E-K4). Mit dem Verwendungszweck wird das eindeutig.
- **Mailversand** an Mitglieder gibt es schon (`core/ofc_versand.py`, Zahlungsbitte fuer Tickets): aus moin@hsvinside.de,
  feste Vorlage ohne KI, nur nach CEO-Klick mit Bestaetigung, Testmail an moin@ selbst, nie doppelt, hoechstens 30 Mails je
  Stunde, Protokoll ohne Mailtext; Zustellfehler werden erkannt (`core/ofc_zustellung.py`).
- **Satzung** (gueltige Fassung in LUNA, `core/ofc_satzung.py`):
  - § 5 (1) f: „Mitgliedsbeitraege sind jaehrlich, **spaetestens bis zum 14.01.** eines jeden Jahres, an den OFC zu entrichten --
    mit dem Verwendungszweck **„Jahr-Mitgliedsnummer“ (z. B. 2027-0001)** …“; § 5 (1) g: „der OFC erinnert per Mail“;
    § 5 (2): einzige Zahlungsmethode PayPal.
  - § 11 (1): „Der Mitgliedsbeitrag ist jaehrlich zum 01.01. und innerhalb von 14 Tagen faellig. **Andernfalls wird die
    Mitgliedschaft auf eine Standardmitgliedschaft herab gestuft.**“
  - § 7 (2): „Der Ausschluss aus dem Fanclub kann erfolgen, wenn sich das Mitglied mit der Beitragszahlung **mehr als 4 Wochen
    im Verzug** befindet.“ § 6 (1) b: Der Ausschluss wird „per digitaler Kontaktwege mitgeteilt“.
  - § 6 (3): bereits gezahlte Beitraege werden nicht erstattet.

**Abweichungen zum Auftrag (rechtlich, CEO-Entscheidung, siehe E-B3):** Zahlbar ist bis 14.01. (nicht 01.01.); die Folge
einer Nichtzahlung ist laut § 11 die **Herabstufung auf Standard**, ein **Ausschluss** ist laut § 7 (2) erst nach **mehr als
4 Wochen Verzug** moeglich (Verzug ab 15.01. -> fruehestens ab 12.02.). Eine Kuendigung schon um den 15.01. traegt die
Satzung so nicht. Ich bin kein Anwalt -- der CLO-Agent liefert hier nur Entwuerfe, die Endzeichnung liegt beim Vorstand.

## Entscheidungen fuer den CEO

| Nr | Frage | Empfehlung / Stand |
|---|---|---|
| E-B1 | Verwendungszweck | **Entschieden (CEO 2026-12-08): „2027-0001“** (Jahr-Mitgliedsnummer, wie § 5 (1) f). |
| E-B2 | Wer bekommt die Zahlungsaufforderung? | **Erledigt (2026-12-08):** Vorstand und unklares Mitglied haben 0 EUR Beitrag und bekommen keine Mail; Abgleich mit den echten Daten: 64 Gold, alle mit Adresse. Faelle mit Beitrag ohne Gold/Foerder landen als „Rueckfrage“ (nur einzeln). Alle **Gold- und Foerdermitglieder** mit Mailadresse (heute 64), nicht Standard/Ehren, nicht Archiv. Vorstand: Beitrag laut Feld (heute 1 Person -- bekommt sie eine Mail?). Mitglied mit unklarer Mitgliedschaft (1): erst klaeren. |
| E-B3 | Was passiert nach der Frist? | **Entschieden (CEO 2026-12-08): Variante a, Kuendigung ab 15.01.** Der CEO laesst die Satzung ergaenzen (Entwurf F3 in LUNA-OS: § 7 (2) Satz 2 und § 11 (2) -- Vorstand kann Gold-/Foerdermitglieder nach Ablauf der Zahlungsfrist kuendigen); der Kuendigungsknopf ab 15.01. setzt die Freigabe von F3 voraus, sonst gilt 12.02. Je Mitglied entweder Herabstufung (ab 15.01.) oder Kuendigung (ab 12.02.); wer herabgestuft ist, faellt aus der Kuendigungsliste. Empfehlung (satzungskonform): 08.01. automatische Erinnerung (Frist 14.01.); ab 15.01. **vorgemerkt** -- Liste „ueberfaellig“ mit Telegram-Hinweis; per Klick **Herabstufung auf Standard** (§ 11) moeglich; **Kuendigung/Ausschluss per Klick fruehestens ab 12.02.** (mehr als 4 Wochen Verzug, § 7 (2)). Alternativen: (b) Satzung vorher aendern (Vorstand einstimmig, Info per WhatsApp-Gruppe, § 5) und dann wie gewuenscht ab 15.01. kuendigen; (c) wie gewuenscht ab 15.01. kuendigen (Satzung stuetzt das nicht -- Risiko). |
| E-B4 | Text der drei Mails | Entwuerfe unten (feste Vorlagen, keine KI); CEO gibt sie frei, Aenderungen jederzeit. |
| E-B5 | Kuendigung: was genau passiert? | Klick je Mitglied (oder alle Vorgemerkten) mit Bestaetigung -> Mail „Kuendigung wegen nicht bezahlter Mitgliedsbeitraege“ -> Status **„Gekuendigt (Archiv)“** im Verzeichnis (gibt es schon; danach keine Nachrichten mehr, Daten bleiben bis zu den Loeschfristen MP10). Zahlt jemand noch vor dem Klick, faellt er automatisch aus der Liste. |
| E-B6 | Zahlung ohne/mit falschem Verwendungszweck, Teil- oder Ueberzahlung | **Entschieden (CEO 2026-12-08): wie empfohlen, aber Teilzahlungen werden nicht angenommen** (kein Abhaken, kein Vorschlag, auch nicht von Hand; Hinweis in den Eingaengen, Beitrag bleibt voll offen). Ueberzahlung: bezahlt + Hinweis. Eindeutig ueber Verwendungszweck -> automatisch abgehakt; sonst wie heute ueber Name + Betrag (E-K4); alles Unklare in der Liste „Zuordnen“ zum Klicken. Ueberzahlung = Hinweis (z. B. Spende), Teilzahlung = bleibt offen mit Restbetrag. |

## Mail-Entwuerfe (E-B4, Variante a, dem CEO am 2026-12-08 gezeigt)

Feste Vorlagen, keine KI. Platzhalter: {Vorname}, {Stufe} (Gold/Foerder), {Betrag} (z. B. 40,00 EUR), {Zweck} (z. B.
2027-0001). Absender moin@hsvinside.de. In der Mail selbst stehen echte Umlaute.

**1. Zahlungsaufforderung (Button, Dezember 2026)** -- Betreff: „HSVInside: Mitgliedsbeitrag 2027 -- faellig zum 01.01.2027“
> Moin {Vorname}, dein Jahresbeitrag fuer deine {Stufe}-Mitgliedschaft bei HSVInside betraegt fuer 2027 {Betrag}. Er ist
> zum 01.01.2027 faellig und muss spaetestens am 14.01.2027 bei uns eingegangen sein (§ 5 und § 11 unserer Satzung).
> So zahlst du: per PayPal an moin@hsvinside.de -- Betrag {Betrag} -- Verwendungszweck {Zweck}. Bitte den Verwendungszweck
> genau so angeben, nur so koennen wir deine Zahlung automatisch zuordnen. PayPal ist laut Satzung unser einziger
> Zahlungsweg. Moechtest du lieber von {Stufe} auf die kostenfreie Standard-Mitgliedschaft wechseln, antworte bitte bis zum
> 14.01.2027 kurz auf diese Mail. Ohne Rueckmeldung und ohne Zahlung bis zum 14.01.2027 kuendigen wir deine Mitgliedschaft
> zum 15.01.2027 (§ 7 (2) unserer Satzung). [Geaendert CEO 2026-12-08, vor dem Versand; setzt Freigabe von Satzung F3 voraus.]
> Eine Rechnung im steuerlichen Sinn stellen wir nicht aus. Danke, dass du dabei bist! Dein HSVInside-Vorstand

**2. Erinnerung (automatisch am 08.01.2027, nur wer noch offen ist; an Mail 1 angepasst, vom CEO freigegeben 2026-12-08)** -- Betreff: „Erinnerung: Mitgliedsbeitrag 2027 -- bitte bis 14.01. zahlen“
> Moin {Vorname}, wir haben deinen Mitgliedsbeitrag 2027 ({Betrag}) noch nicht erhalten. Bitte zahle ihn bis spaetestens
> 14.01.2027 per PayPal an moin@hsvinside.de mit dem Verwendungszweck {Zweck}. Moechtest du lieber auf die kostenfreie
> Standard-Mitgliedschaft wechseln, antworte bitte bis zum 14.01.2027 kurz auf diese Mail. Ohne Rueckmeldung und ohne
> Zahlung kuendigen wir deine Mitgliedschaft zum 15.01.2027 (§ 7 (2) unserer Satzung). Hast du schon gezahlt (vielleicht ohne Verwendungszweck)? Dann antworte kurz auf diese Mail, wir
> ordnen es zu. Dein HSVInside-Vorstand

**3. Herabstufung (nur nach CEO-Klick, fruehestens 15.01.2027)** -- Betreff: „HSVInside: deine Mitgliedschaft ist jetzt Standard“
> Moin {Vorname}, leider ist dein Mitgliedsbeitrag 2027 bis zum 14.01.2027 nicht bei uns eingegangen. Laut § 11 unserer
> Satzung ist deine Mitgliedschaft deshalb ab sofort eine Standard-Mitgliedschaft; die Vorteile der {Stufe}-Mitgliedschaft
> entfallen. Du bleibst Mitglied bei HSVInside. Moechtest du wieder {Stufe} werden, melde dich unter moin@hsvinside.de.
> Hast du doch schon gezahlt, antworte bitte kurz auf diese Mail, dann klaeren wir das. Dein HSVInside-Vorstand

**4. Kuendigung (nur nach CEO-Klick, ab 15.01.2027; Text neu, vom CEO freigegeben 2026-12-08, gilt statt des Entwurfs unten)** -- Betreff: „HSVInside: Kuendigung deiner Mitgliedschaft“
> Moin {Vorname}, leider haben wir deinen Mitgliedsbeitrag 2027 ({Betrag}) trotz Zahlungsaufforderung und Erinnerung bis zum
> 14.01.2027 nicht erhalten, und du hast dich auch nicht fuer einen Wechsel auf die kostenfreie Standard-Mitgliedschaft
> gemeldet. Der Vorstand kuendigt deshalb deine Mitgliedschaft bei HSVInside wegen nicht bezahlter Mitgliedsbeitraege zum
> {Datum des Klicks} (§ 7 (2) unserer Satzung). [Nur wenn zutreffend: Karten fuer kommende Spiele, die noch nicht bezahlt
> sind, gehen an den Fanclub zurueck.] Du erhaeltst danach keine Vereinsnachrichten mehr. Hast du doch gezahlt, antworte bitte
> umgehend auf diese Mail, dann klaeren wir das. Danke fuer die gemeinsame Zeit! Dein HSVInside-Vorstand

Alter Entwurf (ueberholt):
> Moin {Vorname}, leider haben wir deinen Mitgliedsbeitrag 2027 trotz Zahlungsaufforderung und Erinnerung nicht erhalten;
> du bist damit mehr als 4 Wochen im Verzug. Der Vorstand beendet deshalb deine Mitgliedschaft wegen nicht bezahlter
> Mitgliedsbeitraege (Ausschluss nach § 7 (2) unserer Satzung) mit Wirkung zum {Datum}. Du erhaeltst danach keine
> Vereinsnachrichten mehr. Hast du doch gezahlt, antworte bitte umgehend auf diese Mail, dann klaeren wir das. Danke fuer
> die gemeinsame Zeit! Dein HSVInside-Vorstand

## Etappen

### B1 Beitragsliste 2027 in LUNA-OS (mittel, Risiko niedrig)
- **Gebaut 2026-12-08:** bestehende Beitragsseite (🎫 Beitraege) je Zeile um Verwendungszweck und Versandstand ergaenzt, Reiter „Zu klaeren“; Abgleich mit Kopie der echten Daten: 64 Gold, alle bereit.
- Unter OFC eine Ansicht „Beitraege 2027“: je zahlendem Mitglied Nummer, Name, Art, Betrag, Verwendungszweck `2027-NNNN`,
  Stand (offen / bezahlt am / erinnert am / vorgemerkt / herabgestuft / gekuendigt), Summen (Soll, eingegangen, offen).
- Ereignisse im Fanclub-Speicher (`fanclub/log.jsonl`, append-only, nur CEO sichtbar): `ofc_beitrag_lauf` je Schritt.
- Gate: Tests mit Gegenprobe; Liste stimmt mit dem Verzeichnis (64 Gold) ueberein.

### B2 Button „Zahlungsaufforderung senden“ (mittel, Risiko mittel -- Mails an Mitglieder)
- **Gebaut 2026-12-08:** `core/ofc_beitragslauf.py` (Vorschau, Testmail-Pflicht, Start nur mit passender Zahl, Lauf im 15-Minuten-Takt, Anhalten, je Mitglied einmal, zwei Fehlversuche), Ereignis `ofc_beitrag_lauf`, Protokoll `ofc_mail` art `beitrag_aufforderung`; Kachel „📧 Zahlungsaufforderung“ auf der Beitragsseite. Tests `test_ofc_beitragslauf.py` (13, mit Gegenproben).
- Button in der Ansicht: Vorschau (Text + Empfaengerzahl), **Testmail an moin@**, dann Versand nach Bestaetigung; je Mitglied
  hoechstens einmal (erneut nur bewusst einzeln); 30 Mails je Stunde (64 Mails -> gut 2 Stunden), Zustellfehler sichtbar.
- Gate: Testmail vom CEO geprueft; Versandprotokoll ohne Mailtext.

### B3 Automatisch abhaken (mittel, Risiko niedrig)
- **Gebaut 2026-12-08:** Verwendungszweck auch mit Leerzeichen, ohne Trenner, mit / _ . (3-5 Ziffern); Ueberzahlung automatisch bezahlt (Rest als Hinweis `ueberzahlung` am Eingang, in der Beitragsliste); Teilzahlung nicht angenommen (`beitrag_hinweis`, Hand-Zuordnung abgelehnt). Tests `test_ofc_beitrag_b3.py` (7, mit Gegenproben), Alt-Tests in `test_ofc_beitraege.py` auf E-B6 umgestellt.
- Jeder PayPal-Eingang (`ofc_eingang`) mit Verwendungszweck `2027-NNNN` und passendem Betrag -> Beitrag bezahlt; sonst Name +
  Betrag (E-K4) oder Liste „Zuordnen“; Kassenbuch-Kategorie „Beitraege“ wie bisher.
- Gate: Tests (Verwendungszweck in verschiedenen Schreibweisen, Teil-/Ueberzahlung, falsche Nummer); Probe mit dem ersten
  echten Eingang.

### B4 Erinnerung am 08.01. automatisch (klein, Risiko mittel -- automatischer Versand, vom CEO ausdruecklich gewuenscht)
- **Gebaut 2026-12-08:** `ofc_beitragslauf.erinnerung_termine` im 15-Minuten-Lauf: 07.01. ab 18 Uhr Trockenlauf-Liste per Telegram (einmal), 08.01. ab 10 Uhr Lauf `erinnerung` an alle dann Offenen (nachholbar bis 13.01.), Abschlussmeldung per Telegram; Notbremse `ofc_einstellung` beitrag_erinnerung_aus_<Jahr> (Knopf „Automatik aus“), Anhalten ohne Neustart; Vorschau/Testmail `art=erinnerung`; Protokoll `ofc_mail` art `beitrag_erinnerung`. Tests in `test_ofc_beitragslauf.py` (8 neu, Gegenproben).
- Am 08.01.2027 ab 10:00 Mail 2 an alle noch Offenen, einmal; Telegram-Zusammenfassung an den CEO (wie viele erinnert, wie
  viele offen). Notbremse: Schalter in LUNA-OS „automatische Erinnerung aus“.
- Gate: Test mit kuenstlichem Datum; Trockenlauf-Liste am 07.01. per Telegram.

### B5 Vormerken und Freigabe (mittel, Risiko mittel -- Rechtsfolge, nur nach CEO-Klick)
- **Gebaut 2026-12-08:** Lauf `kuendigung` in `ofc_beitragslauf.py`: vor dem 15.01. gesperrt (nur Zaehler, Vorschau, Testmail), ab 15.01. „vorgemerkt“ (offen, Gold/Foerder, nicht umgestellt), 15.01. ab 09:00 Liste per Telegram (einmal); Kuendigung je Zeile oder alle (Testmail-Pflicht, Zahl muss passen, 30 je Stunde); nach gesendeter Mail: unbezahlte Karten kommender Spiele zurueck an den Fanclub, Archiv „Gekuendigt (Archiv)“, Beitrag des Jahres „erlassen“; Mail fehlgeschlagen -> kein Archiv; Vorstand/unklar nie per Klick. Protokoll `ofc_mail` art `beitrag_kuendigung`. Tests in `test_ofc_beitragslauf.py` (9 neu, Gegenproben).
- CEO 2026-12-08: Wechsel auf Standard nach Rueckmeldung stellt der CEO selbst im Verzeichnis um (👥 Mitglieder) -- kein eigener Knopf in B5.
- Ab dem Stichtag laut E-B3 Liste „vorgemerkt“ (Telegram-Hinweis); je Mitglied Buttons laut E-B3 („auf Standard herabstufen“
  und/oder „Kuendigung freigeben“), mit Bestaetigung.
- „Kuendigung freigeben“ -> Mail 3 -> Status „Gekuendigt (Archiv)“ im Verzeichnis (keine weiteren Nachrichten) -> Protokoll.
- Gate: Tests mit Gegenprobe; erster echter Fall nur nach CEO-Klick.

### B6 Mail bei geaenderter Mitgliedschaft (klein, Risiko niedrig -- Senden nur per Klick; CEO 2026-12-09)
- Nachtrag 2026-12-09 (CEO): Beim Wechsel passt LUNA das Feld „Beitrag“ automatisch an (BF-129).
- **Gebaut 2026-12-09:** Nach dem Speichern im Verzeichnis (Feld Mitgliedschaft geaendert) oeffnet LUNA-OS die Vorschau der Mail an
  das Mitglied mit „Senden“ / „Nicht senden“. `core/ofc_mitgliedschaft_mail.py`: Wechsel aus dem Verlauf (gleicher Wert erneut
  = kein Wechsel), Text Standard (kein Beitrag mehr) bzw. Gold/Foerder (offener Beitrag des Beitragsjahres mit Zweck
  `<Jahr>-<Nr>`; Beitragsjahr ab November = Folgejahr), nur aktive Mitglieder mit Adresse, je Aenderung einmal (`erneut`),
  30 je Stunde gemeinsam, Protokoll `ofc_mail` art `mitgliedschaft`. Texte vom CEO freigegeben. Tests
  `test_ofc_mitgliedschaft_mail.py` (9, Gegenproben).

Reihenfolge: B1 -> B2 (Versand im Dezember) -> B3 -> B4 (vor dem 08.01.) -> B5 (vor dem 15.01., Kuendigung ab 15.01. nach Freigabe von Satzung F3).

## Scope / Nicht-Scope

- Scope: Beitragsjahr 2027, Gold- und Foerdermitglieder, Mails aus moin@hsvinside.de, Zahlungen per PayPal.
- Nicht-Scope: PayPal-API (kein Zugang, OFC_KASSE E-K7), Rechnungen im steuerlichen Sinn (§ 5 (1) g), Loeschen von Daten
  (Loeschfristen MP10, CEO-Tor), Satzungsaenderung selbst (Vorstand; der CLO-Agent liefert bei Bedarf nur einen Entwurf).

## Risiko und Umkehrbarkeit

Mails an Mitglieder sind nicht rueckholbar -> Testmail, Vorschau, Bestaetigung, nie doppelt, Notbremse fuer die
Automatik. Abhaken, Vormerken und Archivieren sind Ereignisse (append-only) und per Klick umkehrbar (z. B. „wieder Mitglied“).

## Gate je Etappe

Tests mit Gegenprobe, volle Suite gruen, Doku-Check gruen, Deploy mit Readback; Oberflaeche zuerst als Beispielbilder
(iPhone, iPad, Rechner), dann finaler Einbau.

## Dokumentationspflicht

`projekt_changelog.md`, diese Roadmap und `ROADMAP.md`, `docs/datenfluesse.md` (Mails, Ereignisse), `docs/entscheidungs-register.md`
(E-B1 bis E-B6), `UI.md`, `OFC_KASSE_ROADMAP.md` (Verweis).

## Definition of Done

Aufforderung verschickt, Eingaenge 2027 werden automatisch abgehakt, Erinnerung am 08.01. gelaufen, Vormerken/Freigabe
funktioniert laut E-B3, CEO-Abnahme.
