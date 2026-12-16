# Versand prüfen und Mails erneut senden

Für jede verschickte Mail zeigt Tapir, an welche Adressen sie ging und ob der
Versand geklappt hat. Fehlgeschlagene Mails kannst du dort erneut verschicken.

## Versand-Details öffnen

Gehe zu "E-Mail". In der Karte "Zuletzt gesendete E-Mails" klickst du in der
Zeile der Mail auf die Öffnungsrate (der farbige Balken ganz rechts). Es öffnet
sich das Fenster "Versand Details".

Dort steht jede Adresse mit Zeitpunkt, Status und Details, zum Beispiel der
Fehlermeldung. Über "Status filtern" siehst du nur Adressen mit einem
bestimmten Status. Was die einzelnen Status bedeuten, erklärt der Info-Button
neben dem Filter.

Wurde eine Mail an eine Adresse schon einmal erneut verschickt, stehen die
früheren Versuche mit einem Pfeil (→) unter der Zeile.

## Automatische neue Versuche

Scheitert der Versand an einem vorübergehenden Fehler, zum Beispiel weil der
Mailserver nicht erreichbar war, versucht Tapir es bis zu dreimal von selbst
noch einmal: 5 Minuten nach dem ersten Fehler, 30 Minuten nach dem zweiten und
2 Stunden nach dem dritten. Bis dahin hat die Adresse den Status "Wird
versendet", und in den Details steht, ab wann der nächste Versuch läuft. Dafür
musst du nichts tun. Scheitert auch der dritte automatische Versuch, steht die
Adresse auf "Fehler beim Versand".

## Alle Fehler erneut versuchen

Der Button "Alle Fehler erneut versuchen" verschickt die Mail noch einmal an
alle Adressen, bei denen der letzte Versuch den Status "Fehler beim Versand"
oder "Bounce" hat. Adressen mit einem anderen Status bekommen die Mail nicht
noch einmal. Gibt es keine fehlgeschlagenen Adressen, ist der Button
ausgegraut.

Verschickt wird immer die aktuell veröffentlichte Version der Mail. Hast du
die Mail nach dem ersten Versuch korrigiert und neu veröffentlicht, geht also
die korrigierte Fassung raus und nicht noch einmal die fehlerhafte. Die
Empfänger-Adresse bleibt dieselbe wie beim ersten Versuch.

Bei einem Bounce lohnt sich der neue Versuch meist erst, wenn das Mitglied das
Problem (zum Beispiel eine volle Mailbox) behoben hat. Schlägt der Versand
erneut fehl, wende dich an FoodCoopX über das Ticketportal.

## Eine einzelne Mail erneut senden

Mit dem Pfeil-Button am Ende einer Zeile ("Erneut senden") verschickst du die
Mail nur an diese Adresse noch einmal. Das geht bei jedem Status außer "Wird
versendet", zum Beispiel auch, wenn ein Mitglied sagt, dass die Mail nicht
angekommen ist. Auch hier wird die aktuell veröffentlichte Version an dieselbe
Adresse geschickt.
