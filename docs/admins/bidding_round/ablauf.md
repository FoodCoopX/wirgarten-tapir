# Ablauf der Beitragsrunde

Diese Seite beschreibt, wie eine Beitragsrunde von der Konfiguration bis zu den
Verträgen abläuft und wann sie als gescheitert gilt.

## Überblick

1. **Beitragsrunde anlegen**: Vertragsperiode, Ziel („zu deckendes Jahresbudget“),
   Verfahren (einfach oder Gebotsspanne), Anteilsgrößen und die Pflicht-Freigabe
   „Existierende Verträge aktualisieren“ festlegen.
2. **Beitragsrunde starten** und Gebote abgeben lassen.
3. **Beitragsrunde schließen**, sobald keine Gebote mehr eingehen sollen.
4. **Durchschnittsgebot festlegen**: Position auf dem Regler, Aufschlag und die
   Rundungsstufe für die erzeugten Preise im Feld „Runden auf“ wählen und sperren;
   damit steht der Solidaritätsfaktor der Runde fest.
5. **Preise der Anteilsgrößen angleichen** (Pflicht).
6. **Verträge erzeugen** (die Freigabe aus Schritt 1 wird angewendet).
7. **Auswertung und 12-Monats-Prognose** prüfen.

## Richtwert und Solidaritätsfaktor

Der **Richtwert** ist der Preis je Anteil und Monat, der aus dem Produktpreis der
gewählten Vertragsperiode übernommen wird. Er ist eine Orientierung und kein
Festpreis. Bis zum Sperren des Durchschnittsgebots wird er live aus dem Produktpreis
gelesen, danach ist er festgeschrieben.

Der **Solidaritätsfaktor** fasst alle abgegebenen Gebote zu einer Zahl zusammen: die
Summe der Gebote geteilt durch die Summe der Richtwerte der gebotenen Anteile. Er
bestimmt die Preisbasis der Verträge (Richtwert × Faktor). Bietende zahlen ihr Gebot an
der gesperrten Position, die Differenz zur Preisbasis wird als Solidaritätsbeitrag
gebucht; Nicht-Bietende zahlen Richtwert × Faktor, mindestens den Richtwert. Details und
die beiden Verfahren stehen in [begriffe.md](begriffe.md).

### Rundung der Preise

Über den Aktionen **„Aufschlag anzeigen“** und **„Durchschnittsgebot festlegen“** stehen
nebeneinander der Schalter **„Automatisch verlängerte Verträge berücksichtigen“** und das Feld
**„Runden auf“** für die Rundungsstufe der erzeugten Preise. Standard ist `0,50 €`; die Stufe
ist frei zwischen `0` und `1,00 €` wählbar und wird mit Komma eingegeben. Eine leere Eingabe oder
`0` bedeutet **keine Rundung**.

Gerundet wird immer **aufwärts**. Die Stufe wirkt sofort auf alle abgeleiteten
Beträge: Vertragspreise, Standardpreise, individuelle Gebotsdifferenzen
(Solidaritätsbeiträge), Nicht-Bietenden-Beiträge, die Finanzierungstabelle, die
Spalte **„Effektiv“** in der Gebote-Tabelle und die Beispiel-Tabelle. Die
Finanzierungstabelle summiert die gerundeten Effektivbeträge. Die Spalte „Gebot“
zeigt weiterhin die ungerundeten Einzelgebote. Beim Sperren des
Durchschnittsgebots wird die Stufe festgeschrieben; danach ist das Feld deaktiviert.

### Ohne abgegebene Gebote

Gibt es keine Gebote, wird nicht gerundet und kein Aufschlag angewendet. Der
Solidaritätsfaktor bleibt dann `1`: Bieter und Nicht-Bietende zahlen den Richtwert,
und auch Sperren und Vertragserzeugung verwenden diesen Richtwert.

## Preise angleichen (Pflicht)

Vor dem Erzeugen von Verträgen müssen die Preise der Anteilsgrößen in der
Vertragsperiode an den gesperrten Stand angeglichen werden: Der Preis jeder
Anteilsgröße wird auf Richtwert × Solidaritätsfaktor gesetzt. Der Dialog
„Verträge erzeugen“ zeigt eine gelbe Warnung und darunter einen Schalter
**„Preise der Anteilsgrößen aus der Vertragsperiode angleichen (Pflicht)“**.
Solange die Preise nicht passen, bleibt „Verträge erzeugen“ gesperrt.

## Existierende Verträge aktualisieren (Pflicht)

Beim Anlegen und Bearbeiten einer Beitragsrunde gibt es den Pflicht-Schalter
**„Existierende Verträge für die Vertragsperiode auf den Preis der Beitragsrunde
aktualisieren“**. Ohne aktiven Schalter lässt sich die Runde nicht speichern.

Die Freigabe setzt beim Erzeugen der Verträge bestehende und automatisch
verlängerte Verträge auf den Preis aus Richtwert × Solidaritätsfaktor. Bitte vorher prüfen, ob die
Vertragsbedingungen das erlauben. Der Schalter lebt ausschließlich in der
Beitragsrunde.

## Automatisch verlängerte Verträge in der Auswertung

Der Schalter **„Automatisch verlängerte Verträge berücksichtigen“** auf der
Auswertungsseite nimmt sie in Deckung, Auslastung, Finanzierung und Prognose auf.
Ist er aus, bleibt **„Verträge erzeugen“** gesperrt, weil beim Erzeugen immer auch
automatisch verlängerte Verträge angelegt bzw. aktualisiert werden.

## 12-Monats-Prognose

Die 12-Monats-Prognose ist eine **Schätzung**, keine Garantie. Sie hilft
einzuschätzen, ob der Start der Vertragsperiode wirtschaftlich vertretbar ist,
auch wenn noch nicht alle Anteile vergeben sind oder das zu deckende Jahresbudget
noch nicht erreicht wird.

Annahmen:

- Die Zahl der neuen Mitglieder pro Monat folgt dem Regler.
- Jedes neue Mitglied zahlt den dynamischen Beitrag der Nicht-Bietenden.
- Den tatsächlichen Solidarbeitrag der Mitglieder kennen wir nicht.
- Die Kosten entsprechen dem zu deckenden Jahresbudget geteilt durch 12 und werden
  gleichmäßig verteilt.
- Es gibt keine Kündigungen, keine Preisänderungen und keine Einmaleffekte.

Der Graph zeigt den kumulierten Saldo aus Beiträgen und anteiligen Kosten über
12 Monate. Unter der 0-Linie entsteht ein Verlust; das Erreichen der 0-Linie ist
der Break-even.

## Wann gilt eine Beitragsrunde als gescheitert?

Eine Beitragsrunde gilt insbesondere dann als gescheitert, wenn

1. **der Solidaritätsfaktor unter 1 liegt** (die Bietenden bieten weniger als die Richtwerte), oder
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
