# Rechnungen: Überblick und Zusammenhänge

Tapir erstellt aus den monatlichen Zahlungen automatisch Rechnungen und Gutschriften als PDF mit
E-Rechnung (ZUGFeRD), schickt sie den Mitgliedern per Mail und zeigt sie im Mitgliederbereich. Diese
Seite erklärt, wie die Teile zusammenhängen, was die Status der Belege und Zahlungen bedeuten und wie
die Finanzen-Listen bedient werden. Die Steuer-Einstellungen beschreibt [Steuern auf
Rechnungen](steuern.md).

## Grundgedanke: erst die Zahlung, dann die Rechnung

Rechnungen entstehen aus den gespeicherten Zahlungen, nicht umgekehrt. Tapir legt wie bisher jeden
Monat die Zahlungen an; danach wird daraus pro Mitglied und Zeitraum ein Beleg.

- **Rechnung (RE-…):** fasst die Zahlungen eines Mitglieds für einen Zeitraum zusammen, z. B.
  Ernteanteil, Solidarbeitrag, Lieferzuschlag.
- **Gutschrift (GU-…):** entsteht aus einer Gutschrift an das Mitglied (z. B. Joker, Überzahlung,
  Storno) und verweist auf die korrigierte Rechnung.
- **Eingefroren:** Ein Beleg speichert Beschreibung, Menge, Preis und Steuersatz zum Zeitpunkt der
  Erstellung. Spätere Vertrags- oder Parameteränderungen ändern ausgestellte Belege nicht.
- **Datum:** Eine Rechnung trägt das Datum des Zeitraumbeginns, also z. B. den 01.11. für November.
  Das Zahlungsziel wird darauf aufgeschlagen.

## Nächtlicher Ablauf

Alles läuft automatisch in dieser Reihenfolge; jeder Schritt erkennt, was schon erledigt ist, und
erzeugt nichts doppelt.

1. **23:59** – Die Zahlungen des Monats werden angelegt.
2. **04:00** – Joker-Gutschriften werden angelegt, jeweils mit Auszahlung.
3. **04:45** – Gutschriften ohne Auszahlung bekommen eine (Reparaturlauf).
4. **05:00** – Zahlungsexport: Lastschriften und Überweisungen.
5. **05:10** – Aus Zahlungen und Gutschriften entstehen Rechnungen und Gutschriften (RE/GU), samt
   PDF.
6. **Rechnungsversand** – Mails mit Download-Link gehen an die Mitglieder. Standardmäßig läuft das
   ab dem 1. des Monats um 07:00; Tag und Uhrzeit sind unter „Konfiguration“ → „Rechnungen“
   einstellbar.

Am Monatsersten verarbeitet der Lauf um 05:10 auch den Vortag mit, damit eine späte Gutschrift des
Vormonats noch ihren Beleg bekommt. Eine Mail wird bis zu sieben Tage lang nachgeholt. Stornierte
Belege verschickt der Mail-Lauf nie; die Storno-Gutschrift geht direkt beim Stornieren raus (siehe
unten). Ist der automatische Versand ausgeschaltet oder der Versandtag noch nicht erreicht, bleiben
die Belege liegen und werden im nächsten passenden Lauf beziehungsweise manuell in der
Rechnungsliste versendet.

## Finanzen: Register, Listen und Aktionen

Alle Geld-Listen hängen unter einem einzigen Eintrag „Finanzen“ in der Seitenleiste. Die Seiten
darunter sind in **Gruppen-Register** gegliedert: Die Tabs sitzen als Kopf der Listen-Karte, die
Gruppen sind durch feine Trennstriche abgesetzt. Die Leiste lässt sich auf schmalen Bildschirmen
seitlich scrollen. Der aktive Tab ist in der Akzentfarbe unterstrichen. Die Reihenfolge folgt dem
Geldfluss: erst die Zahlungen, dann die daraus gebauten Rechnungen, dann die Kontrolle, zuletzt die
Bank-Exporte.

Die Aufteilung in getrennte Tabs ist neu: Zahlungen und Auszahlungen, Rechnungen und Gutschriften
sowie der Export in Lastschriften und Überweisungen waren vorher jeweils eine gemeinsame Seite.

Zwei Gruppen tragen das System: „Zahlungen & Auszahlungen“ ist die Geldseite, „Rechnungen &
Gutschriften“ die Belegseite. Die „Zahlungskontrolle“ vergleicht beide, der „Zahlungsexport“ bringt
das Geld zur Bank.

| Gruppe                   | Tabs                                         | Anzeige                                         | Rolle im Ablauf                                                                                                                                            |
| ------------------------- | -------------------------------------------- | ----------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Zahlungen & Auszahlungen  | Zahlungen, Auszahlungen                      | immer                                           | Die Geldbewegungen pro Mitglied: Lastschriften (Zahlungen) und Auszahlungen von Gutschriften. Hier werden Gutschriften angelegt und als bezahlt markiert.   |
| Rechnungen & Gutschriften | Rechnungen, Gutschriften                     | nur wenn die Rechnungsstellung aktiviert ist    | Die Belege, die aus diesen Geldbewegungen entstehen. Hier werden Belege versendet, neu erstellt, storniert und als ZIP oder CSV heruntergeladen.            |
| Zahlungskontrolle         | Zahlungskontrolle                            | nur wenn die Zahlungskontrolle aktiviert ist    | Pro Mitglied der Rechnungsbetrag neben dem eingezogenen und ausgezahlten Geld, mit Differenz und Hinweis „Abweichung“. Prüfhilfe, kein offizieller Bericht. |
| Zahlungsexport            | Lastschriften, Überweisungen                 | nur für Admins mit voller Freigabe (Coop.MANAGE) | Die SEPA-Dateien für die Bank: Lastschriften für Einzüge, Überweisungen für Auszahlungen.                                                                 |

**Zurückverfolgen:** Jede Position einer Rechnung verlinkt auf die Zahlungsliste, gefiltert auf
dieses Mitglied, diese Vertragsperiode, diesen Monat und diese Zahlungsart. So sieht man, aus
welchen Zahlungen ein Beleg entstanden ist.

**Neu erstellen** rendert nur das PDF neu; Inhalt und Beträge bleiben gleich. Falsche Beträge oder
Steuersätze behebt nur „Stornieren und neu erzeugen“.

### Zahlungen und Auszahlungen

- **Zahlungen** zeigt die eingezogenen Beträge. Ist die Rechnungsstellung aktiviert, stehen dort
  die Spalten Rechnungsnr., Gutschriftsnr. und Zahlungsbetrag.
- **Auszahlungen** zeigt die Gutschriften-Auszahlungen: die Gutschriftsnr.- und
  Auszahlungsbetrag-Spalten sowie die Gutschrift-Aktionen (als bezahlt markieren, bearbeiten,
  löschen, neue Gutschrift erstellen).

Der Typ-Filter folgt dem Tab: „Zahlungen“ bietet alle Zahlungsarten außer „Auszahlung“,
„Auszahlungen“ nur „Auszahlung“ – der Filter darf keine Art anbieten, deren Zeilen auf dem
aktuellen Tab nie vorkommen.

### Rechnungen und Gutschriften

- **Rechnungen** führt die Rechnungen (RE) und der **Gutschriften**-Tab die Gutschriften (GU) auf –
  auf jeder Seite nur die jeweilige Belegart. Entsprechend zeigt nur die Rechnungen-Seite die
  Spalte „Rechnungsbetrag“ und nur die Gutschriften-Seite die Spalte „Gutschriftsbetrag“.

### Zahlungsexport

- **Lastschriften** sammelt die Einzüge, **Überweisungen** die Auszahlungen für den Export.
  Beide Seiten sind dieselbe Export-Ansicht, nur mit vorbelegter Sicht; die Überschrift zeigt
  auf beiden Seiten „N Transaktionen“.
- Beide Seiten haben den Button **„Alle Bankdaten vollständig“** und **„Zahlungen neu
  erzeugen“**. Beide wirken auf Lastschriften und Überweisungen **gemeinsam** – eine getrennte
  Neuerzeugung nur einer Exportart ist nicht möglich; das erklärt auch der Hinweistext im
  Neuerzeugen-Fenster.

## Status der Belege und Zahlungen

Jede Liste zeigt in der Spalte „Status“ einen farbigen Badge.

Belege (Rechnungen und Gutschriften):

- **Entwurf** – der Beleg ist angelegt, aber noch nicht abgeschlossen.
- **Erstellt** – das PDF ist erzeugt, aber noch nicht versendet.
- **Versendet** – die E-Mail an das Mitglied ist verschickt.
- **Storniert** – der Beleg ist storniert; die Storno-Gutschrift dokumentiert die Korrektur.

Zahlungen und Auszahlungen:

- **Offen** – noch nicht an die Bank gemeldet.
- **An Bank gemeldet** – die Zahlung ist Teil eines bereits erstellten Exports (Lastschrift oder
  Überweisung).
- **Bezahlt** – der Einzug ist erfolgt bzw. die Auszahlung wurde als bezahlt markiert.

## Filter und Sortierung

Die Filter werden **automatisch angewendet**, sobald sie geändert werden: Dropdowns (Monat, Jahr,
Status, Typ, Periode, Mitglied) filtern sofort, Textfelder mit kurzer Verzögerung. Es gibt keinen
separaten „Suchen“-Knopf. Was eine Liste zeigt, erklärt das **?** neben ihrer Überschrift.

Der **Jahr-Filter ist ein Dropdown**, das nur die Jahre anbietet, die in den Daten tatsächlich
vorkommen, die neuesten zuerst. Beim ersten Öffnen der Seite sind alle Jahre ausgewählt; über das
Dropdown grenzt du auf ein Jahr ein.

Die Spalte „Verträge“ öffnet die Verträge des Mitglieds in einem neuen Tab (Linkziel `_blank`),
damit die offene Liste erhalten bleibt. Das **?** neben der Spaltenüberschrift erklärt, was in der
Spalte steht und wohin die Links führen.

## Zeilen auswählen und Aktionen

Eine Zeile wird über das Kästchen in der ersten Spalte oder durch **Klick auf die Zeile**
ausgewählt. Ein Klick auf einen Link oder Button in der Zeile wählt sie nicht aus. Mehrere Zeilen:

- **Strg/Cmd-Klick** – einzelne Zeilen hinzufügen oder entfernen.
- **Shift-Klick** – alle Zeilen vom zuletzt gewählten bis zur geklickten Zeile auswählen.

Das Kästchen in der Kopfzeile wählt alle Zeilen der aktuellen Seite aus. Die Aktions-Buttons
(z. B. „Stornieren…“, „Als bezahlt markieren“) wirken auf die ausgewählten Zeilen.

## Was Mitglieder sehen

Mitglieder erreichen ihre Belege auf drei Wegen; jeder zeigt nur die eigenen.

- **Mail:** Standardmäßig ab dem 1. des Monats um 07:00 kommt eine Mail mit Download-Link. Tag und
  Uhrzeit sind unter „Konfiguration“ → „Rechnungen“ einstellbar; der Versand lässt sich dort auch
  ganz abschalten. Der Link funktioniert 30 Tage ohne Login; danach verweist die Seite auf den
  Mitgliederbereich.
- **Mitgliederbereich, Seite Rechnungen:** Liste aller eigenen Belege zum Herunterladen.
- **Mitgliederprofil, Karte „Rechnungen“:** Die Karte steht unter „Nächste Zahlung“ und zeigt die
  aktuelle Rechnung sowie die nächsten zwei. Der Knopf „Alle Rechnungen“ öffnet ein Fenster mit
  allen kommenden Rechnungen der aktuellen und der nächsten Vertragsperiode; „Vergangene
  Rechnungen anzeigen“ blendet die früheren Perioden ein. Das **?** an der Karte erklärt die
  Vorschau-Rechnungen.

Zeilen mit dem Badge **VORSCHAU** in der Karte sind Rechnungen, die für die kommenden Monate erst
noch entstehen. Das sind keine gespeicherten Belege, sondern eine Hochrechnung aus den erwarteten
Zahlungen; das PDF trägt den Aufdruck VORSCHAU.

Das heruntergeladene PDF enthält die E-Rechnungsdaten (ZUGFeRD). Fehlen dafür Pflichtangaben in der
Konfiguration, liefert Tapir ein einfaches PDF ohne E-Rechnungsdaten.

## Einstellungen

Fast alles steht unter „Konfiguration“ in der Kategorie „Rechnungen“. Steuersätze für Produkte und
Vereinsbeiträge stehen dort, wo diese angelegt werden; Details in [Steuern auf
Rechnungen](steuern.md).

| Bereich                   | Einstellungen (Bezeichnung in Tapir)                                                                                                                              |
| ------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Schalter                  | Rechnungsstellung aktivieren · Zahlungskontrolle aktivieren · Vereinsbeiträge als Einzelrechnung                                                                  |
| Mailversand               | Rechnungsversand aktivieren (Standard: an) · Rechnungsversand ab Tag des Monats (0 = ab dem 1.) · Uhrzeit des Rechnungsversands (Standard `07:00`)                |
| Nummernkreis              | Rechnungsnummer-Muster (Standard `RE-{YEAR}-{MONTH}-{INVOICE_NUMBER}`) · Gutschriftsnummer-Muster (`GU-…`) · Stellenzahl der laufenden Nummer · Startwert · jährlich zurücksetzen |
| Zahlung                   | Zahlungsziel der Rechnungen (Tage), Standard 14                                                                                                                   |
| Texte auf dem PDF         | Titel, Einleitungstext, Zahlungssatz, Fußtext und rechtlicher Fußtext, jeweils für Rechnung und Gutschrift                                                         |
| Angaben der Organisation  | USt-IdNr. · Steuernummer · Rechnungsformat (ZUGFeRD oder einfaches PDF) · Käuferreferenz                                                                          |
| Steuern                   | Umsatzsteuer-Regime (normal, § 24 Landwirtschaft, § 19 Kleinunternehmer) · Steuerkategorie und -satz von Lieferzuschlag und Solidarbeitrag ohne Produktvertrag · Freistellungsgründe |

Eine geänderte Einstellung gilt nur für neue Belege:

> Steuer- und Rechnungsparameter gelten nur für Rechnungen, die nach der Änderung erzeugt werden.
> Bereits erzeugte Belege behalten ihre gespeicherten Positionen. Über „Stornieren“ → „Stornieren
> und neu erzeugen“ lässt sich der ausgewählte Beleg mit den aktuellen Parametern neu aufbauen.

## Stornieren, neu erzeugen, löschen

„Stornieren…“ in der Rechnungsliste öffnet ein Fenster mit drei Wegen. Nur Rechnungen lassen sich
stornieren; Gutschriften sind Steuerdokumente und bleiben unverändert.

Wird „Stornieren“ mit Storno-Gutschrift ausgeführt, schickt Tapir die Storno-Gutschrift **sofort und
automatisch per E-Mail** an das Mitglied. Der nächtliche Mail-Lauf versendet Storno-Gutschriften
bewusst nicht selbst: die Korrektur-Mail entsteht nur durch die ausdrückliche Storno-Aktion mit
Gutschrift. Ohne diesen Schritt würde das Mitglied die Korrektur nie sehen.

| Weg                         | Wann möglich                                            | Was mit dem Beleg passiert                                                                                                                                                  | Was mit dem Geld passiert                                                                                                                                                                       |
| --------------------------- | ------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Löschen                     | Nur bei nie versendeten Belegen ohne Gutschrift         | Der Beleg verschwindet                                                                                                                                                      | Noch nicht exportierte Zahlungen werden gelöscht oder gekürzt; bereits exportierte Zahlungen verhindern das Löschen                                                                             |
| Stornieren                  | Bei jeder noch nicht stornierten Rechnung               | Bleibt sichtbar mit Status „Storniert“. Optional entsteht eine Storno-Gutschrift, die alle Positionen umkehrt; sie wird sofort per Mail an das Mitglied geschickt            | Nicht exportierte Zahlungen werden gelöscht oder gekürzt. Bereits exportierte bleiben; dafür entsteht eine Gutschrift „Storno“ mit Auszahlung an das Mitglied. Diese setzt die Storno-Gutschrift voraus |
| Stornieren und neu erzeugen | Zum Korrigieren, z. B. nach geändertem Steuersatz       | Der alte Beleg wird storniert (oder gelöscht, wenn nie versendet). Ein neuer entsteht mit neuer Nummer, heutigem Datum, altem Fälligkeitsdatum und aktuellen Einstellungen | Unverändert: Der neue Beleg nutzt dieselben Zahlungen                                                                                                                                          |

Die Zahlungskontrolle zählt stornierte Rechnungen und ihre Storno-Gutschriften nicht mit. Wird eine
schon eingezogene Rechnung ohne Storno-Gutschrift storniert, entsteht keine Auszahlung, und das
Mitglied erscheint dort als Abweichung.

## Gutschriften und Auszahlungen

Jede Gutschrift an ein Mitglied hat zwei Seiten: den Beleg (GU-…) als Steuerdokument und eine
Auszahlung als Geldbewegung.

- **Beleg:** steht unter „Rechnungen & Gutschriften“ → „Gutschriften“ und verweist auf die
  korrigierte Rechnung.
- **Auszahlung:** steht unter „Zahlungen & Auszahlungen“ → „Auszahlungen“ und geht mit dem normalen
  Zahlungsexport als Überweisung raus.

Wann die Auszahlung entsteht, hängt von der Art der Gutschrift ab:

| Art der Gutschrift             | Auszahlung entsteht                                     |
| ------------------------------ | ------------------------------------------------------- |
| Joker                          | sobald der Joker nicht mehr zurückgenommen werden kann |
| Überzahlung, Abholort-Erstattung | beim Anlegen der Gutschrift                           |
| Von Admins angelegt            | sofort                                                  |
| Storno                         | beim Stornieren der Rechnung                            |

Jede Gutschrift wird genau einmal ausgezahlt. Fehlt eine Auszahlung, holt der Reparaturlauf um 04:45
sie nach. Bearbeiten oder Löschen einer Gutschrift geht nur, solange ihre Auszahlung offen ist,
nicht exportiert wurde und noch kein Beleg existiert.

## Stolpersteine

- **Zwei Schalter:** Das Modul braucht die Freischaltung durch das Hosting (Umgebungsvariable
  `INVOICE_MODULE_ENABLED`) und zusätzlich „Rechnungsstellung aktivieren“ in der Konfiguration. Ist
  der Parameter aus, gibt es weder Rechnungs-Register noch Rechnungen.
- **E-Rechnung braucht vollständige Angaben:** USt-IdNr., Gläubiger-ID, Adresse, Kontakt-E-Mail und
  Ansprechperson der Organisation, beim Mitglied Adresse, E-Mail und SEPA-Mandatsreferenz. Fehlt
  etwas, entsteht nur ein einfaches PDF.
- **Geänderte Einstellungen wirken nur nach vorn:** Bestehende Belege bleiben, wie sie sind.
- **VORSCHAU ist keine Rechnung:** Diese Zeilen sind eine Hochrechnung und können sich bis zur
  echten Rechnung noch ändern.
- **Vereinsbeiträge mit Produkten verrechnen:** Ist dieser Parameter an, zahlt ein Mitglied mit
  Produktvertrag für diesen Zeitraum keinen Vereinsbeitrag, und es entsteht keine
  Vereinsbeitragsrechnung. Schon angelegte Zahlungen bleiben davon unberührt.
- **ZIP-Download:** enthält nur Belege, deren PDF schon erzeugt ist.
- **Zahlungskontrolle:** Eine Abweichung heißt, dass Rechnungsbetrag und Geldbewegung pro Mitglied
  nicht übereinstimmen; die Ursache sieht man unter „Zahlungen & Auszahlungen“.
