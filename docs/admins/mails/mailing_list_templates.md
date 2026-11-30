# Vorlagen für Mailing-Listen

Die Mailing-Listen verschicken einige Texte selbst, zum Beispiel die
Willkommensnachricht nach der Anmeldung oder die Fußzeile unter jeder
Nachricht. Diese Texte kannst du in Tapir anpassen.

## Welche Texte du anpassen kannst

| Vorlage                                              | Wann sie verwendet wird                                                                                                    |
|------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------|
| Kopfzeile jeder Nachricht                            | Steht über jeder Nachricht an die Liste. Standardmäßig leer.                                                               |
| Fußzeile jeder Nachricht                             | Steht unter jeder Nachricht an die Liste.                                                                                  |
| Willkommensnachricht                                 | Nach der Anmeldung zu einer Liste.                                                                                         |
| Abmeldebestätigung                                   | Nach der Abmeldung von einer Liste.                                                                                        |
| Einladung                                            | Wenn jemand zu einer Liste eingeladen wird.                                                                                |
| Nachricht zurückgehalten                             | An die Absender:in, wenn eine Nachricht auf Freigabe wartet.                                                               |
| Nachricht automatisch abgelehnt                      | An die Absender:in, wenn der Mailing-Listen-Server die Nachricht ohne Moderator:in abweist, zum Beispiel von Nicht-Mitgliedern. |
| Nachricht oder Anmeldung von Moderator:in abgelehnt  | Wenn eine Moderator:in eine zurückgehaltene Nachricht oder eine Anmeldung ablehnt.                                         |

Alle anderen Texte der Mailing-Listen, zum Beispiel Hinweise an die
Listen-Admins oder zu unzustellbaren Nachrichten, kommen unverändert vom
Mailing-Listen-Server. Auch die Betreffzeilen lassen sich nicht anpassen.

## Für alle Listen oder für eine Liste

- **Für alle Listen**: auf der Seite "Mailing-Listen" über den Button
  "Vorlagen".
- **Für eine Liste**: in der Tabelle der Mailing-Listen über den
  Vorlagen-Button in der Zeile der Liste.

Für jede Liste gilt der erste vorhandene Text in dieser Reihenfolge:

1. der Text dieser Liste,
2. der Text für alle Listen,
3. der Standardtext von Tapir.

"Auf Standard zurücksetzen" löscht den Text der gewählten Ebene. Danach gilt
wieder die nächste Ebene. Ein gespeicherter leerer Text ist etwas anderes: Er
gilt, und die Nachricht wird dann ohne diesen Text verschickt.

## Platzhalter

Unter dem Textfeld steht, welche Platzhalter die gewählte Vorlage kennt, zum
Beispiel `$display_name` für den Namen der Liste. Sie werden beim Verschicken
ersetzt. `$subscription_management_url` ist der Link zur Seite, auf der
Mitglieder ihre Mailing-Listen verwalten.
