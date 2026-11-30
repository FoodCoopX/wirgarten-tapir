# Zusätzliche E-Mail-Adressen

Mitglieder können neben ihrer Hauptadresse weitere E-Mail-Adressen eintragen,
zum Beispiel für Mitbewohner:innen oder Partner:innen, die die Mails der
Organisation auch lesen möchten.

## Funktion aktivieren

Die Funktion ist standardmäßig ausgeschaltet. Um sie zu aktivieren, gehe zu
"Konfiguration", Kategorie "Mail", und aktiviere "Zusätzlich E-Mail-Adressen
erlauben". Den Text, den Mitglieder beim Eintragen sehen, kannst du unter
"Erklärungstext zu zusätzliche Adressen" anpassen. Einen angepassten Text
ändert Tapir bei Updates nicht.

Beim Ausschalten wird nichts gelöscht: Adressen, Anmeldungen und
Mailinglisten-Abos bleiben erhalten. Tapir schickt nur keine Mails mehr an
diese Adressen, und Mitglieder können sie nicht mehr verwalten. Auf
Mailinglisten bleiben die Adressen, bis ein Admin sie entfernt. Nach dem
Wiedereinschalten ist alles wie vorher.

## Eine Adresse hinzufügen

Das Mitglied trägt die Adresse in seinem Profil unter "Zusätzliche
Mail-Adressen verwalten" ein. Tapir schickt einen Bestätigungslink an die
neue Adresse. Erst nach der Bestätigung erhält die Adresse Mails.

Der Bestätigungslink ist 7 Tage gültig. Ist er abgelaufen, muss das Mitglied
die Adresse löschen und neu eintragen. Wird ein abgelaufener Link einer schon
bestätigten Adresse geöffnet, kann dort ein Verwaltungslink angefordert werden.

Beim Eintragen wählt das Mitglied, ob die Adresse auch persönliche Mails
erhält. Ein Info-Button neben der Auswahl erklärt den Unterschied:

- **Persönliche Mails**: Die Adresse bekommt eine Kopie aller Mails an die
  Hauptadresse (Verträge, Abholung, Rundmails an alle Mitglieder). Bei der
  Bestätigung übernimmt sie außerdem die Anmeldungen des Mitglieds zu
  Mail-Kategorien und Mailinglisten.
- **Nur Mail-Kategorien und Mailinglisten**: Die Adresse bekommt nur Mails der
  Kategorien und Mailinglisten, für die sie angemeldet ist.

Mailinglisten kommen in der Auswahl und den Erklärungen nur vor, wenn sie auf
eurer Instanz eingeschaltet sind, Mail-Kategorien nur, wenn es für das Mitglied
welche gibt. Gibt es beides nicht, fehlt die Auswahl, und neue Adressen
bekommen immer die persönlichen Mails.

Die Anmeldungen werden nur bei der ersten Bestätigung übernommen. Danach sind
die Anmeldungen der Adresse unabhängig von denen des Mitglieds.

## Eine Adresse gehört genau einer Person

Eine Adresse ist entweder die Hauptadresse eines Mitglieds oder die bestätigte
zusätzliche Adresse eines Mitglieds, nie beides.

- Die Bestätigung wird abgelehnt, wenn die Adresse schon die Hauptadresse
  eines Mitglieds ist oder bei einem anderen Mitglied als zusätzliche Adresse
  bestätigt ist.
- Wird eine Adresse zur Hauptadresse eines Mitglieds (durch eine
  Adressänderung oder ein neues Mitglied), werden alle zusätzlichen Adressen
  mit dieser Adresse gelöscht.
- Eine Adresse darf zusätzlich auch als externe Empfänger:in für öffentliche
  Kategorien eingetragen sein.

## Abos verwalten

Wer eine zusätzliche Adresse besitzt, hat kein eigenes Konto. Die Abos der
Adresse werden über einen Verwaltungslink geändert. Direkt nach der
Bestätigung landet die Adresse auf ihrer Verwaltungsseite. Danach bekommt sie
den Link auf diesen Wegen:

- Das Mitglied kann den Link im Profil über "Link senden" an die Adresse
  schicken.
- Auf der öffentlichen Seite `(http://solawi.de/)core/subscription_management_link_request` kann
  jede:r den Link für eine Adresse anfordern. Er wird nur an bestätigte
  zusätzliche Adressen und externe Empfänger:innen geschickt, höchstens einmal
  alle 15 Minuten pro Adresse.
- In Mail-Vorlagen liefert das Token "Empfänger (extra).Newsletter -
  Verwaltungslink" an zusätzlichen Adressen und externen Empfänger:innen einen
  frischen Verwaltungslink, an Hauptadressen einen Link zum Mitgliederprofil.

Der Link ist 72 Stunden gültig. Danach muss ein neuer angefordert werden. Auf
der Seite kann die Adresse ihre Kategorien und Mailinglisten ändern oder sich
über "Von allen E-Mails abmelden" abmelden, was die zusätzliche Adresse löscht.
Ein Info-Button daneben erklärt die Folgen und wie die Adresse wieder
eingetragen wird.

## Ehemalige Mitglieder

Wenn ein Mitglied die Organisation verlässt, entfernt Tapir in der Nacht seine
Hauptadresse und alle seine zusätzlichen Adressen von allen Mailinglisten.
Neue Anmeldungen zu Mailinglisten sind für diese Adressen gesperrt.
