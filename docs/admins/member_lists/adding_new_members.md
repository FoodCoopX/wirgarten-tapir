# Mitglieder importieren

Unter **Mitgliederimport** können Verwaltende neue Mitglieder aus einer CSV-Datei (UTF-8, Semikolon als Trennzeichen) übernehmen.

1. Die Vorlage herunterladen und die Mitgliederdaten ab der zweiten Zeile eintragen.
   Die Spalte `Nr` ist erforderlich. Spaltennamen nicht umbenennen.
2. Abholorte und gegebenenfalls Vereinsmitgliedschaftstypen vorher in Tapir anlegen.
3. Die Datei auswählen und **Datei prüfen** anklicken. Die Vorschau speichert nichts.
   Fehler werden mit der Zeilennummer angezeigt; bitte in der Quelldatei korrigieren
   und diese erneut hochladen.
4. Mit **Mitglieder importieren** die geprüfte Datei übernehmen. Bei einem Fehler
   wird nichts aus der Datei gespeichert. Die Prüfung ist eine Stunde gültig.

Bereits vorhandene Mitgliedsnummern werden übersprungen; bestehende Mitglieder
werden nicht geändert. Bereits vorhandene Benutzerkonten ohne Mitgliedschaft
können in diesem ersten Schritt noch nicht zugeordnet werden; die Prüfung zeigt
dafür einen Zeilenfehler. Es gelten die bestehenden Importregeln.

Dieser Import übernimmt keine Ernteanteilverträge oder Genossenschaftsanteile und
versendet keine Aktivierungsmails.

Dateien aus Excel oder LibreOffice Calc zuerst als CSV (UTF-8, Semikolon) speichern.
