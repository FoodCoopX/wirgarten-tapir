# Vereinseinlagen

Vereinseinlagen sind rückzahlbare Beträge pro Mitglied. Sie sind unabhängig
von Vereinsbeiträgen, Ernteanteilen und Solidarbeiträgen.

## Konfiguration

Aktiviere unter „Konfiguration“, Kategorie „Verein“, die Vereinseinlagen.
Lege Bezeichnung, Mindestbetrag und Schrittgröße fest. Die Schrittgröße gilt
auch für Erhöhungen durch die Verwaltung und bleibt deshalb bei aktivierten
Einlagen sichtbar.

Du kannst höhere Einlagen bei der Anmeldung und Erhöhungen im
Mitgliederbereich erlauben. Für Fördermitglieder lässt sich die Pflicht zur
Einlage ausschalten; eine freiwillige Einlage bleibt möglich.

Die Option für individuelle Vereinbarungen erlaubt die Anmeldung ohne
vereinbarten Betrag. Den Text der Anfrage kannst du anpassen. Eine Anfrage
löst noch keinen Einzug aus.

Die Aktivierung fordert keine Einlagen von bestehenden Mitgliedern nach.
Auch ein höherer Mindestbetrag führt zu keiner automatischen Nachbelastung.
Bei Deaktivierung bleiben vorhandene Einlagen erhalten.

## Übersicht und Austritte

Die Mitgliederliste zeigt vereinbarte sowie exportierte oder als erhalten
übernommene Einlagen. Der Filter „Vereinbarte Einlage noch offen“ vergleicht
diese Beträge miteinander. Eine vollständig erfasste individuelle
Vereinbarung unter dem regulären Mindestbetrag gilt deshalb nicht als offen.
Die Einlagenbeträge stehen auch im CSV-Export der Mitgliederliste.

Unter den CSV-Exportvorlagen kannst du „Vereinseinlagen ausgeschiedener
Mitglieder“ anlegen. Die Übersicht enthält Austritte aus der letzten vor dem
Exporttermin abgeschlossenen Vertragsperiode und die erfassten Einlagen
mit Bankdaten. Die Übersicht berücksichtigt exportierte Lastschriften und als erhalten
übernommene Beträge. Die Auszahlung erfolgt außerhalb
von Tapir.

Die Vorlage ist zunächst jährlich für den 1. Januar um 09:00 Uhr eingestellt.
Termin und Empfänger kannst du im Exporteditor anpassen. Entscheidend für
die enthaltene Vertragsperiode ist der Exporttermin; die Übersicht wird
nicht automatisch unmittelbar nach jedem Periodenende erstellt.

## Individuelle Vereinbarungen und Erhöhungen

Anfragen findest du über den Filter „Individuelle Vereinbarung erbeten“ in
der Mitgliederliste. Klärt den Betrag persönlich. Im Profil eines aktiven
Mitglieds kannst du unter „Vereinseinlage“ mit „Einlage vereinbaren“ den
vereinbarten positiven Betrag eintragen; er darf unter der regulären
Mindesteinlage liegen.

Mit der ausdrücklichen Bestätigung wird eine einmalige Lastschrift für den
nächsten Einzug vorgemerkt und die offene Anfrage abgeschlossen. Dafür muss
eine gültige SEPA-Zustimmung hinterlegt sein. Eine Anfrage allein erzeugt
weder eine Einlagenbuchung noch eine Zahlung.

Eine bestehende Einlage kannst du als Verwaltung über „Einlage erhöhen“
ändern. Hier gelten Mindestbetrag und Schrittgröße; eingezogen wird nur die
Differenz zum bisher vereinbarten Gesamtbetrag. Das Mitglied kann diese
Funktion selbst nutzen, wenn sie in der Konfiguration freigeschaltet ist.

## Offene Einlagen aus der Erstübernahme

Bereits vereinbarte, aber noch offene Beträge aus der Erstübernahme werden
nicht automatisch eingezogen. Im Mitgliedsprofil zeigt „Ausstehender Einzug“
den noch nicht vorgemerkten Betrag. Als Verwaltung kannst du ihn mit
„Offenen Betrag einziehen“ ausdrücklich bestätigen, wenn eine gültige
SEPA-Zustimmung vorliegt. Das gilt auch für bestehende Schulden nach dem
Austritt; eine neue Einlage lässt sich dann nicht vereinbaren.

Die Lastschrift gehört zur vorhandenen Einlagenbuchung und erhöht den
vereinbarten Gesamtbetrag nicht. Bereits vorgemerkte oder exportierte
Lastschriften werden nicht nochmals zur Auswahl angeboten. Eine spätere
Einlagenerhöhung zieht nur die neue Differenz ein, nicht zusätzlich diesen
alten offenen Betrag.

## Platzhalter in E-Mails

Bei Bestellbestätigung, Vereinsbeitritt und Kündigung steht der Platzhalter
„Vereinseinlage (vereinbarter Gesamtbetrag)“ zur Verfügung. Er enthält die
vereinbarte Einlage einschließlich noch offener Beträge, keinen bestätigten
Zahlungseingang oder freigegebenen Rückzahlungsbetrag. Ohne vereinbarten
Betrag bleibt er leer, auch bei einer offenen individuellen Anfrage.
