# Finanzen: Register, Listen und Aktionen

Alle Geld-Listen hängen unter einem einzigen Eintrag „Finanzen“ in der Seitenleiste. Die Seiten darunter
sind in **Gruppen-Register** gegliedert: Die Tabs sitzen als Kopf der Listen-Karte, die Gruppen sind
durch feine Trennstriche abgesetzt. Die Leiste lässt sich auf schmalen Bildschirmen seitlich scrollen.
Der aktive Tab ist in der Akzentfarbe unterstrichen. Die Reihenfolge folgt dem Geldfluss: erst die
Zahlungen, dann die daraus gebauten Rechnungen, dann die Kontrolle, zuletzt die Bank-Exporte.

In den Listenseiten dieser Register gibt es ein „?“-Symbol (Hilfe-Button), das ein Fenster
„Was zeigt diese Liste?“ öffnet. Die Status werden dort erklärt und zusätzlich als farbige
**Status-Badges** direkt in der Tabelle angezeigt.

## Gruppen und Tabs

| Gruppe                   | Tabs                                         | Anzeige                                         |
| ------------------------- | -------------------------------------------- | ----------------------------------------------- |
| Zahlungen & Auszahlungen  | Zahlungen, Auszahlungen                      | immer                                           |
| Rechnungen & Gutschriften | Rechnungen, Gutschriften                     | nur wenn die Rechnungsstellung aktiviert ist    |
| Zahlungskontrolle         | Zahlungskontrolle                            | nur wenn die Zahlungskontrolle aktiviert ist    |
| Zahlungsexport            | Lastschriften, Überweisungen                 | nur für Admins mit voller Freigabe (Coop.MANAGE) |

Die Aufteilung in getrennte Tabs ist neu: Zahlungen und Auszahlungen, Rechnungen und Gutschriften
sowie der Export in Lastschriften und Überweisungen waren vorher jeweils eine gemeinsame Seite.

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

## Status-Badges

Rechnungen und Gutschriften tragen einen Status-Badge:

- **Entwurf** – der Beleg ist angelegt, aber noch nicht abgeschlossen.
- **Erstellt** – das PDF ist erzeugt, aber noch nicht versendet.
- **Versendet** – die E-Mail an das Mitglied ist verschickt.
- **Storniert** – der Beleg ist storniert; die Storno-Gutschrift dokumentiert die Korrektur.

Zahlungen und Auszahlungen tragen einen eigenen Status-Badge:

- **Offen** – noch nicht an die Bank gemeldet.
- **An Bank gemeldet** – die Zahlung ist Teil eines bereits erstellten Exports.
- **Bezahlt** – der Einzug ist erfolgt bzw. die Auszahlung wurde als bezahlt markiert.

Der Hilfe-Button auf jeder Liste erklärt dieselben Status noch einmal im Zusammenhang.
Zusätzlich erklärt ein „?“-Tooltip direkt neben der Spaltenüberschrift „Status“ und neben dem
Status-Filter dieselben Status – so ist die Bedeutung sofort sichtbar, ohne die Liste zu öffnen.

## Filter und Sortierung

Die Filter werden **automatisch angewendet**, sobald sie geändert werden: Dropdowns (Monat, Jahr,
Status, Typ, Periode, Mitglied) filtern sofort, Textfelder mit kurzer Verzögerung. Es gibt keinen
separaten „Filtern“-Knopf mehr.

Der **Jahr-Filter ist ein Dropdown**, das nur die Jahre anbietet, die in den Daten tatsächlich
vorkommen, die neuesten zuerst. Beim ersten Öffnen der Seite sind alle Jahre ausgewählt; über das
Dropdown grenzt du auf ein Jahr ein.

Die Spalte „Verträge“ öffnet die Verträge des Mitglieds in einem neuen Tab (Linkziel
`_blank`), damit die offene Liste erhalten bleibt.

## Zeilen auswählen und Aktionen

Eine Zeile wird durch **Klick auf die Zeile** ausgewählt (nicht über ein Kästchen). Ein Klick auf
einen Link oder Button in der Zeile wählt sie nicht aus. Mehrere Zeilen:

- **Strg/Cmd-Klick** – einzelne Zeilen hinzufügen oder entfernen.
- **Shift-Klick** – alle Zeilen vom zuletzt gewählten bis zur geklickten Zeile auswählen.

Oben in der Tabelle wählt das alles-auswählen-Kästchen die ganze gefilterte Seite aus. Die
Aktions-Buttons (z. B. „Stornieren…“, „Als bezahlt markieren“) wirken auf die ausgewählten Zeilen.

## Stornieren versendet die Storno-Gutschrift automatisch

Wird in der Rechnungs-Liste „Stornieren“ mit Storno-Gutschrift ausgeführt, schickt Tapir die
Storno-Gutschrift **sofort und automatisch per E-Mail** an das Mitglied. Der nächtliche Mail-Lauf
versendet Storno-Gutschriften bewusst nicht selbst, damit die Korrektur nur über die ausdrückliche
Admin-Aktion hinausgeht – ohne diesen Schritt würde das Mitglied die Korrektur nie sehen.

## Rechnungen-Karte im Mitgliedsprofil

Die Karte „Rechnungen“ im Profil eines Mitglieds zeigt nicht mehr alle Perioden untereinander,
sondern eine **Vertragsperiode zur Zeit**, wählbar über ein Dropdown. Voreingestellt ist die aktuelle
Periode; angeboten werden zuerst die aktuelle, dann die nächste (falls vorhanden) und danach die
vergangenen Perioden, die neuesten zuerst.
