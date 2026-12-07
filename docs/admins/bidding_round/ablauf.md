# Ablauf der Beitragsrunde

Diese Seite beschreibt, wie eine Beitragsrunde von der Konfiguration bis zu den
Verträgen abläuft und wann sie als gescheitert gilt.

## Überblick

1. **Beitragsrunde anlegen**: Vertragsperiode, Ziel („zu deckendes Jahresbudget“),
   Verfahren (einfach oder Gebotsspanne) und Anteilsgrößen festlegen.
2. **Beitragsrunde starten** und Gebote abgeben lassen.
3. **Beitragsrunde schließen**, sobald keine Gebote mehr eingehen sollen.
4. **Durchschnittsgebot festlegen**: Position auf dem Regler, Aufschlag und den
   Auf- oder Abschlag für das Durchschnittsgebot wählen und sperren.
5. **Preise der Anteilsgrößen angleichen** (Pflicht).
6. **Verträge erzeugen** (Pflicht: existierende Verträge aktualisieren).
7. **Auswertung und 12-Monats-Prognose** prüfen.

## Richtwert und Durchschnittsgebot

Der **Richtwert** ist der Preis je Anteil und Monat, der aus dem Produktpreis der
gewählten Vertragsperiode übernommen wird. Er ist eine Orientierung und kein
Festpreis.

Das **Durchschnittsgebot der Bietenden** ist der gewichtete Durchschnitt aller
abgegebenen Gebote je Anteil und Monat. Es ist die Grundlage für die Vertragspreise
der Bietenden und für den Beitrag der Nicht-Bietenden.

### Auf- oder Abschlag auf das Durchschnittsgebot

Oben auf der Auswertungsseite steht neben dem Schalter für automatisch verlängerte
Verträge ein Regler für das Durchschnittsgebot. Er verschiebt das
Durchschnittsgebot in Schritten von 0,25 €:

- −0,75 € bis +1,00 €,
- Standardwert: **+1,00 €**,
- keine zusätzliche Rundung auf 0,50 €.

Der gewählte Wert wirkt sofort auf alle abgeleiteten Beträge: Vertragspreise,
Nicht-Bieter-Satz, Deckung, Finanzierungstabelle und 12-Monats-Prognose. Beim
Sperren des Durchschnittsgebots wird der Wert festgeschrieben; danach ist der
Regler deaktiviert.

## Preise angleichen (Pflicht)

Vor dem Erzeugen von Verträgen müssen die Preise der Anteilsgrößen in der
Vertragsperiode an das gesperrte Durchschnittsgebot angeglichen werden. Der Dialog
„Verträge erzeugen“ zeigt eine gelbe Warnung und darunter einen Schalter
**„Preise der Anteilsgrößen aus der Vertragsperiode angleichen (Pflicht)“**.
Solange die Preise nicht passen, bleibt „Verträge erzeugen“ gesperrt.

## Existierende Verträge aktualisieren (Pflicht)

Im Dialog „Verträge erzeugen“ gibt es den Schalter **„Existierende Verträge für
Vertragsperiode auf Durchschnittsgebot aktualisieren“**. Er ist standardmäßig
aktiv und ebenfalls Pflicht: Ohne ihn lassen sich keine Verträge erzeugen.

Die Option setzt bestehende Verträge auf das Durchschnittsgebot und legt noch
nicht existierende automatisch verlängerte Verträge an. Bitte vorher prüfen, ob
die Vertragsbedingungen das erlauben.

## 12-Monats-Prognose

Die 12-Monats-Prognose ist eine **Schätzung**, keine Garantie. Sie hilft
einzuschätzen, ob der Start der Vertragsperiode wirtschaftlich vertretbar ist,
auch wenn noch nicht alle Anteile vergeben sind oder das zu deckende Jahresbudget
noch nicht erreicht wird.

Annahmen:

- Die Zahl der neuen Mitglieder pro Monat folgt dem Regler.
- Jedes neue Mitglied zahlt das dynamische Durchschnittsgebot.
- Den tatsächlichen Solidarbeitrag der Mitglieder kennen wir nicht.
- Die Kosten entsprechen dem zu deckenden Jahresbudget geteilt durch 12 und werden
  gleichmäßig verteilt.
- Es gibt keine Kündigungen, keine Preisänderungen und keine Einmaleffekte.

Der Graph zeigt den kumulierten Saldo aus Beiträgen und anteiligen Kosten über
12 Monate. Unter der 0-Linie entsteht ein Verlust; das Erreichen der 0-Linie ist
der Break-even.

## Wann gilt eine Beitragsrunde als gescheitert?

Eine Beitragsrunde gilt insbesondere dann als gescheitert, wenn

1. **das Durchschnittsgebot unter dem Richtwert liegt**, oder
2. **nicht alle Anteile vergeben sind** und absehbar ist, dass sie bis zum Start
   der Vertragsperiode nicht mehr vergeben werden.

Für Punkt 2 hilft die 12-Monats-Prognose: Reichen die prognostizierten neuen
Mitglieder pro Monat nicht aus, um die offenen Anteile bis zum Start zu vergeben,
ist ein Start wirtschaftlich zu prüfen. Die Prognose kann auch zeigen, ob ein
Start trotz verbleibender Lücke vertretbar ist.

## Nach dem Erzeugen

Nach dem Erzeugen der Verträge ist die Beitragsrunde schreibgeschützt. Die
Verträge tragen die Bietrunden-Preisart („Bietrunde: Gebot“ oder „Bietrunde:
Auto-Verlängert“). In der Vertragsansicht lässt sich nach dieser Vertragsart
filtern.
