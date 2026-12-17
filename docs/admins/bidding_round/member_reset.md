# Mitglieder zurücksetzen (Beitragsrunde)

Aus einer geschlossenen Beitragsrunde erstellt Tapir für die nächste Saison die Verträge der
Bieter und gleicht die Beiträge der Nicht-Bieter an das Durchschnittsgebot an. Das
Zurücksetzen macht das für einzelne Mitglieder oder für alle verarbeiteten Mitglieder bewusst
und endgültig wieder rückgängig. Es betrifft ausschließlich die nächste Saison: Die laufenden
Verträge der aktuellen Saison bleiben unberührt. Diese Seite erklärt, wann das Zurücksetzen
möglich ist, was dabei passiert und was danach zu tun ist.

## Grundgedanke: erst die Verträge, dann das Zurücksetzen

Die Runde gilt als angewendet, wenn aus ihr Verträge erstellt wurden. Davor legt Tapir in
fester Reihenfolge den Durchschnitt der Gebote fest, gleicht die Standardpreise an ihn an und
bestätigt die Gebote; anschließend entstehen die Verträge der nächsten Saison und die
Solidarbeiträge der Nicht-Bieter. Erst danach ist das Zurücksetzen möglich. Es rechnet nicht
die ganze Runde zurück, sondern gezielt einzelne Mitglieder – immer nur für die nächste Saison.

## Wann das Zurücksetzen möglich ist

Eine Runde, aus der Verträge erstellt wurden, bietet beide Wege an. Den Einstieg pro Mitglied
gibt es nur für Mitglieder, die die Runde verarbeitet hat.

| Weg                | Wo                                                                                             | Wann möglich                                                                   |
| ------------------ | ---------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| Alle zurücksetzen  | Auswertungsseite der Runde, Button in der Gebotstabelle                                        | sobald aus der Runde Verträge erstellt wurden                                  |
| Zurücksetzen       | Vertragsliste der Runde, pro Mitgliedszeile                                                    | das Mitglied ist verarbeitet                                                   |

Als **verarbeitet** gilt ein Mitglied, wenn aus der Runde ein Vertrag für es erstellt wurde
oder sich sein Solidarbeitrag durch die Runde geändert hat.

## Was das Zurücksetzen bewirkt

Das Zurücksetzen ist absichtlich endgültig und lässt sich in Tapir nicht rückgängig machen.
Bei einem Mitglied passiert Folgendes:

- Der aus der Runde erzeugte Vertrag für die nächste Saison wird gelöscht.
- Der Solidarbeitrag geht auf den Stand vor der Runde zurück, sofern der vorherige Beitrag
  noch existiert; ein durch die Runde erzeugter Beitrag wird gelöscht.
- Eine dadurch verwaiste Mandatsreferenz (SEPA-Einzug) wird entfernt, sofern kein anderer
  noch bestehender Vertrag sie nutzt.

Danach musst du den Vertrag für das Mitglied manuell neu erstellen; Tapir erzeugt ihn beim
Zurücksetzen nicht erneut (siehe Stolpersteine).

## Bestätigung und Protokoll

Beide Wege öffnen denselben Bestätigungsdialog: die Warnung „Achtung, unwiderruflich“, die
betroffenen Mitglieder und das Pflichtfeld „Begründung“. Erst nach Bestätigung wird
ausgeführt.

Jedes Zurücksetzen schreibt einen Eintrag ins **Protokoll** des Mitglieds (Mitgliedsprofil).
Der Eintrag nennt die Runde, die Anzahl der gelöschten Verträge, ob der Solidarbeitrag
zurückgesetzt wurde und die Begründung.

## Alle Mitglieder zurücksetzen

„Alle zurücksetzen“ behandelt alle von der Runde verarbeiteten Mitglieder, also die mit
erstelltem Vertrag oder geändertem Solidarbeitrag. Nicht verarbeitete Mitglieder werden
übersprungen. Sind bereits alle Mitglieder zurückgesetzt, meldet der Vorgang keine weiteren
Änderungen; der Lauf lässt sich also bedenkenlos wiederholen.

## Einzelnes Mitglied zurücksetzen

Über „Zurücksetzen“ in der Vertragsliste wird genau dieses Mitglied zurückgesetzt, sofern es
als verarbeitet gilt. Bei nicht verarbeiteten Mitgliedern gibt es diesen Button nicht.

## Stolpersteine

- **Nur die nächste Saison:** Zurückgesetzt werden ausschließlich die Verträge, die aus der
  Runde für die nächste Saison entstanden sind. Laufende Verträge der aktuellen Saison bleiben
  bestehen.
- **Unwiderruflich:** Gelöschte Verträge und Beiträge sind weg; der Vorgang lässt sich nicht
  zurückdrehen.
- **Vertrag neu erstellen:** Das Zurücksetzen erzeugt keinen neuen Vertrag. Der Vertrag für
  die nächste Saison muss danach manuell neu angelegt werden, sofern das Mitglied weiterhin
  einen Vertrag haben soll.
- **Nur verarbeitete Mitglieder:** Mitglieder ohne erstellten Vertrag und ohne geänderte
  Solidarbeitrag werden übersprungen und bekommen keinen Protokoll-Eintrag.
- **Keine Doppel-Wirkung:** Ein erneutes „Alle zurücksetzen“ nach vollständigem Reset meldet
  keine weiteren Änderungen.
- **Unbekannte Mitglieder:** Nicht vorhandene Mitglieder-IDs in einer Anfrage werden
  ignoriert, ohne Eintrag und ohne Fehler.
- **Vorheriger Beitrag fehlt:** Steht der Solidarbeitrag vor der Runde nicht mehr zur
  Verfügung, wird nur der erzeugte Beitrag gelöscht.
- **Mandatsreferenz:** Entfernt wird nur die Referenz, die kein noch bestehender Vertrag mehr
  verwendet.
- **Begründung ist Pflicht:** Ohne ausgefülltes Feld „Begründung“ lässt sich das
  Zurücksetzen nicht ausführen. Der Text landet im Protokoll des Mitglieds.
