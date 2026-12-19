# Begriffe in der Beitragsrunde

Diese Seite erklärt die Begriffe, die in der Konfiguration, der Auswertung und der Mitgliederansicht
der Beitragsrunde verwendet werden.

## Zu deckendes Jahresbudget

Das **zu deckende Jahresbudget** ist die Summe, die die Beiträge der kommenden Saison decken sollen.
Es kommt aus dem Wirtschaftsplan der Organisation und wird pro Beitragsrunde eingetragen.

Das Jahresbudget ist die Planungsgröße. Der Richtwert wird nicht aus dem Jahresbudget berechnet,
sondern aus dem monatlichen Produktpreis der gewählten Vertragsperiode abgeleitet (siehe
„Richtwert“). Die Summe der tatsächlich gebotenen Beiträge kann vom Jahresbudget abweichen; die
Auswertung zeigt die Differenz als „Lücke zum Jahresbudget“.

## Richtwert

Der **Richtwert** ist ein Orientierungswert je Anteil und Monat. Er ist kein Festpreis:

- Mitglieder dürfen darüber bieten.
- Sie dürfen auch darunter bieten, solange das Gebot mindestens dem Mindestbeitrag entspricht.
- Automatisch verlängerte Verträge (Mitglieder ohne Gebot) zahlen mindestens den Richtwert; liegt
  der Solidaritätsfaktor über 1, gilt der erhöhte Betrag.

Der Richtwert gilt je Anteil des Produkts und Monat und wird aus dem Feld „Preis (monatlich, €)“ der
Anteilsgröße in der gewählten Vertragsperiode übernommen. Die Anteilsgröße fließt nicht in den
Richtwert ein.

## Preissperre während der Bietrunde

Solange eine Beitragsrunde **aktiv** ist, ist der Preis der Anteilsgrößen des Runden-Produktanteils
in der Produktkonfiguration gesperrt. Das Anteilsgrößen-Modal zeigt einen Hinweis und deaktiviert
das Preisfeld.

Grund: Der Preis der Anteilsgröße ist der Richtwert der Runde. Eine Preisänderung würde ihn während
der laufenden Runde verschieben. Nach dem Ende der Bietrunde, also sobald die Runde nicht mehr aktiv
ist, ist das Feld wieder editierbar.

Die Anteilsgröße selbst bleibt während der Runde editierbar. Sie beeinflusst die Kapazitäts- und
Auslastungsrechnung, aber keinen Preis.

## Mindestbeitrag

Der **Mindestbeitrag** ist die Untergrenze für ein Gebot je Anteil und Monat. Er wird pro
Anteilsgröße frei gepflegt und darf den Richtwert nicht übersteigen.

- Er ist kein Preis und kein Zielwert, sondern eine Schutzgrenze.
- Er gilt für jedes einzelne Gebot. Beim Gebot mit Gebotsspanne müssen sowohl der Wunschbetrag
  (Grün) als auch die Schmerzgrenze (Rot) mindestens den Mindestbeitrag erreichen.
- Das Gebot ist der Monatsbetrag des Mitglieds für einen Anteil; der Mindestbeitrag gilt dafür
  direkt, ohne Umrechnung.
- Bei mehreren Anteilen multipliziert sich die Untergrenze mit der Anzahl der Anteile; geprüft
  wird jedes eingegebene Gebot weiterhin je Anteil.

## Anteilsgröße (Äquivalent)

Die **Anteilsgröße (Äquivalent)** ist der Faktor, der ein Produkt dieser Größe auf den einfachen
Anteil umrechnet, zum Beispiel 0,5 für einen kleinen, 1 für einen großen und 1,5 für einen sehr
großen Anteil.

Die Beitragsrunde verwendet diesen Faktor nur für die Kapazitäts- und Auslastungsrechnung: Er
bestimmt, wie viele der verfügbaren Ernteanteile ein Anteil belegt. Preise, Gebote, Richtwerte und
Beiträge gelten dagegen je Anteil des Produkts und werden nicht mit der Anteilsgröße umgerechnet.

Der Wert wird aus der Produktkonfiguration der gewählten Vertragsperiode übernommen und ist in der
Beitragsrunde nicht editierbar. Die Spalte „Anteilsgröße“ in der Tabelle „Werte je Anteilsgröße“
zeigt ihn zur Orientierung.

## Preise runden

Über den Aktionen **„Aufschlag anzeigen“** und **„Durchschnittsgebot festlegen“** stehen
nebeneinander der Schalter **„Automatisch verlängerte Verträge berücksichtigen“** und das Feld
**„Runden auf“** für die Rundungsstufe der erzeugten Preise und Beiträge. Standard ist `0,50 €`; die
Stufe ist frei zwischen `0` und `1,00 €` wählbar und wird mit Komma eingegeben. Eine leere Eingabe
oder `0` bedeutet keine Rundung. Gerundet wird immer aufwärts.

Die Stufe wirkt sofort auf alle daraus abgeleiteten Beträge: Vertragspreise, Standardpreise,
Nicht-Bietenden-Beiträge, individuelle Gebotsdifferenzen (Solidaritätsbeiträge), Deckung,
Finanzierungstabelle, die Spalte „Effektiv“ der Gebote-Tabelle, die Beispiel-Tabelle und die
12-Monats-Prognose. Finanzierungstabelle und Beispiel-Tabelle verwenden dieselben gerundeten
Effektivbeträge. Beim Sperren des Durchschnittsgebots wird die Stufe festgeschrieben; danach ist
das Feld deaktiviert. Gibt es keine Gebote, wird nicht gerundet und kein Aufschlag angewendet; der
Solidaritätsfaktor bleibt dann 1. Der Ablauf und die Pflichten beim Vertragserzeugen stehen in
[ablauf.md](ablauf.md).

## Existierende Verträge aktualisieren

Der Pflicht-Schalter **„Existierende Verträge für die Vertragsperiode auf den Preis der Beitragsrunde
aktualisieren“** gehört zur Beitragsrunde und wird beim Anlegen bzw. Bearbeiten gesetzt. Erst diese
Freigabe erlaubt es, bestehende und automatisch verlängerte Verträge beim Vertragserzeugen zu
überschreiben. Der Schalter lebt ausschließlich in der Beitragsrunde; der Dialog „Verträge erzeugen“
zeigt keinen eigenen Status dafür.

## Deckung

Die **Deckung** vergleicht die erreichten Beiträge mit dem zu deckenden Jahresbudget. In die
erreichten Beiträge fließen die Gebote, die automatisch verlängerten Verträge (mit dem dynamischen
Nicht-Bietenden-Beitrag), Mitgliedsbeiträge und Lieferzuschläge ein.

Die Auswertung zeigt die aktuelle Deckung und die Deckung bei voller Auslastung.

In der Mitglieder-Statuskarte heißt dieser Wert „Aktuelle Deckung des Jahresbudgets“.

## Auslastung

Die **Auslastung** beschreibt, wie viele der verfügbaren Ernteanteile schon vergeben wurden.
Automatisch verlängerte Verträge zählen mit.

Die Auslastung ist unabhängig von der Deckung: Eine Runde kann gut ausgelastet sein und trotzdem
eine Lücke im Jahresbudget haben.

In der Mitglieder-Statuskarte heißt dieser Wert „Aktuelle Auslastung Ernteanteile“.

## Solidaritätsfaktor der Bietenden

Der **Solidaritätsfaktor** fasst die Gebote der Runde zu einer Zahl zusammen. Er beschreibt, wie
viel die Bietenden im Verhältnis zu den Richtwerten ihrer Anteile bieten:

> Solidaritätsfaktor = Summe der Gebote ÷ Summe der Richtwerte der gebotenen Anteile

Jedes Gebot zählt mit `Betrag je Anteil × Anzahl Anteile`, jeder Richtwert mit
`Richtwert × Anzahl Anteile`. Die Anteilsgröße (Äquivalent) fließt nicht ein.

- Ein Faktor von `1,10` heißt: Die Bietenden bieten zusammen 10 % mehr, als ihre Anteile laut
  Richtwert kosten. Ein Faktor unter `1` heißt: Sie bieten weniger.
- Hat ein Gebot mehrere Stufen oder eine Spanne, zählt je Gebot der Betrag an der **gewählten
  Position** des Reglers, nicht zwingend der Wunschbetrag. Der Faktor ändert sich also mit dem
  Regler (siehe „Verfahren“).
- Ohne Gebote ist der Faktor `1`.
- Der Faktor wird auf vier Nachkommastellen kaufmännisch gerundet.
- Ein **Aufschlag auf die Gebote** erhöht die Beträge vor der Division und steckt danach im Faktor;
  ein **Aufschlag auf das Durchschnittsgebot** multipliziert den Faktor zusätzlich. Beim Sperren
  werden Position, Aufschlag und Faktor festgeschrieben.

Der Faktor gilt für alle Produkte der Runde gemeinsam; jedes Produkt wird mit seinem eigenen
Richtwert gerechnet. Er ist die Grundlage für:

- die **Standardpreise** der Produkte: „Preise der Anteilsgrößen angleichen“ schreibt
  `Richtwert × Faktor` in die Produktkonfiguration,
- den **Vertragspreis der Bietenden**: `Richtwert × Faktor`, aufgerundet auf die Rundungsstufe. Das
  ist die Preisbasis des Vertrags. Gezahlt wird das Gebot an der gesperrten Position; die Differenz
  wird als Solidaritätsbeitrag gebucht und kann positiv oder negativ sein,
- den **Beitrag der Nicht-Bietenden**: `Richtwert × Faktor`, mindestens der Richtwert, also
  `Richtwert × max(1, Faktor)`, aufgerundet. Bestehende höhere Beiträge werden nicht gesenkt.

Die Empfehlung für Stufe und Position richtet sich nach der Deckung, nicht allein nach dem Faktor.
Beim einfachen Verfahren ist die empfohlene Stufe die erste mit mindestens 90 % Deckung; bei der
Gebotsspanne führt „Ziel decken“ zur gedeckten Position.

In der Mitgliederansicht erscheint der Zwischenstand als Prozentwert, zum Beispiel `110 %`
(„Durchschnittsgebot im Verhältnis zum Richtwert“). Solange der Faktor nicht gesperrt ist, rechnet
diese Ansicht je Gebot mit dem Mittel aus kleinstem und größtem Betrag. Bei der Gebotsspanne ist das
genau die Mitte zwischen Grün und Rot, beim einfachen Verfahren nicht zwingend eine Gebotsstufe; der
Prozentwert kann deshalb von der Auswertung an der eingestellten Stufe abweichen.

## Verfahren der Beitragsrunde

Eine Beitragsrunde nutzt genau ein **Verfahren**. Es wird beim Anlegen unter „Verfahren“ gewählt und
steuert, wie viele Beträge ein Mitglied je Anteil abgibt und wie die Auswertung sie liest. Ändern
lässt es sich nur, solange noch kein Gebot abgegeben wurde. Richtwert, Mindestbeitrag,
Solidaritätsfaktor und die Regel für Nicht-Bietende gelten in beiden Verfahren gleich.

| Verfahren           | Eingabe je Anteil und Monat                            | Regler der Auswertung                      |
| ------------------- | ------------------------------------------------------ | ------------------------------------------ |
| Einfaches Verfahren | 1, 2 oder 3 Beträge (Gebotsstufen)                     | wählt eine Stufe                           |
| Gebotsspanne        | genau 2 Beträge: Grün (Wunsch) und Rot (Schmerzgrenze) | Position 0–100 zwischen Grün und Rot       |

### Einfaches Verfahren (1–3 Gebotsstufen)

**Mitgliedersicht**

- Das Formular zeigt je nach Einstellung eine, zwei oder drei Eingaben. Alle sind Pflicht, müssen
  aufsteigend sein und mindestens den Mindestbeitrag erreichen.
- Die Beschriftungen sind Parameter („Beitragsrunde: Beschriftung Gebotsstufe 1/2/3“); darunter
  stehen der Jahresbetrag und bei mehreren Anteilen der Monatsbetrag für alle Anteile.
- Die Stufen sind eine Rangfolge: Gebot 1 ist der Wunschbetrag; reicht das Budget damit nicht,
  gilt die nächste Stufe. Welcher Betrag tatsächlich gilt, legt die Auswertung nach dem Ende der
  Runde fest.
- Die Beträge gelten je Anteil; bei mehreren Anteilen wird mit der Anzahl multipliziert.

**Auswertungssicht**

- Der Regler wählt die Stufe (bei einer Stufe entfällt er). Jede Stufe entspricht einer festen
  Position auf der Skala (Stufe 1 = `0`, Stufe 2 = `50`, Stufe 3 = `100`, soweit vorhanden);
  gerechnet wird mit dem Betrag dieser Stufe, es wird nicht interpoliert.
- Die **empfohlene Stufe** ist die erste, die mindestens 90 % Deckung erreicht.
- Die Auswertung zeigt je Stufe erreichte Beiträge, Deckung und Durchschnittsgebot. Die
  Gebote-Tabelle zeigt unter „Gebot“ alle Beträge der Stufen und unter „Effektiv“ den Betrag der
  gewählten Stufe (mit Aufschlag, aufgerundet).
- Beim Sperren wird die Stufe festgeschrieben. Verträge der Bietenden bekommen
  `Richtwert × Faktor` als Preisbasis; gezahlt wird der Effektivbetrag der Stufe, die Differenz wird
  Solidaritätsbeitrag. Nicht-Bietende zahlen `Richtwert × max(1, Faktor)`.

### Gebotsspanne (Grün und Rot)

**Mitgliedersicht**

- Das Formular zeigt genau zwei Eingaben: **Grün (Wunsch)** und **Rot (Schmerzgrenze)**. Beide sind
  Pflicht, müssen aufsteigend sein und mindestens den Mindestbeitrag erreichen; ein dritter Betrag
  ist nicht möglich.
- Die Beschriftungen und der Erklärungstext sind Parameter („Beitragsrunde: Beschriftung Grün/Rot“,
  „Beitragsrunde: Erklärung Gebotsspanne“).
- Der Erklärungstext sagt, dass der tatsächliche Betrag nach der Runde zwischen Grün und Rot
  festgelegt wird: Je besser die Auslastung und Deckung, desto näher liegt er an Rot.
- Die Beträge gelten je Anteil; bei mehreren Anteilen wird mit der Anzahl multipliziert.

**Auswertungssicht**

- Der Regler läuft von `0` (Grün) bis `100` (Rot) und interpoliert für jedes Gebot linear:
  `Betrag = Grün + (Rot − Grün) × Position ÷ 100`. Position `50` ist die Mitte.
- Die Auswertung zeigt erreichte Beiträge, Deckung und Durchschnittsgebot an der Position; die
  Gebote-Tabelle zeigt unter „Effektiv“ den interpolierten Betrag je Anteil.
- „Ziel decken“ setzt den Regler auf die Position, an der das Jahresbudget laut
  Finanzierungsprojektion gedeckt ist, und warnt, wenn selbst Rot nicht reicht.
- Ein Aufschlag auf die Gebote wird bei jedem Gebot auf die Schmerzgrenze (Rot) begrenzt; er treibt
  den Faktor daher nur bis zu diesem Punkt nach oben.
- Beim Sperren wird die Position festgeschrieben. Verträge der Bietenden bekommen
  `Richtwert × Faktor` als Preisbasis; gezahlt wird der interpolierte Betrag an der gesperrten
  Position, die Differenz wird Solidaritätsbeitrag (positiv oder negativ). Nicht-Bietende zahlen
  `Richtwert × max(1, Faktor)`.

### Was beide Verfahren teilen

- Die Karte **„Finanzierung & Durchschnittsgebot“** ist eine Was-wäre-wenn-Rechnung: Sie leitet aus
  dem Jahresbudget einen durchschnittlichen Beitrag je Anteil und Monat ab, mit dem das Budget bei
  voller Auslastung gedeckt ist. Dieser Durchschnitt ist eine Projektion; die Verträge der
  Nicht-Bietenden nutzen `Richtwert × max(1, Faktor)`.
- Deckung, Auslastung, Gebote-Tabelle, Verträge erzeugen und Zurücknehmen, Mails und CSV sind für
  beide Verfahren gleich; unterschiedlich sind nur die Beträge und der Regler.
- Nach dem Sperren sind Gebote und Regler unveränderlich. Danach folgen „Preise angleichen“ und
  „Verträge erzeugen“ (siehe [ablauf.md](ablauf.md)).

## Automatisch verlängerte Verträge

**Automatisch verlängerte Verträge** sind Verträge von Mitgliedern, die kein Gebot abgeben und deren
Vertrag zum Start der Vertragsperiode automatisch verlängert wird. Sie fließen in die Deckung mit dem
Richtwert ein; ist der Solidaritätsfaktor gesperrt und größer als `1`, mit dem erhöhten Betrag. Sie
zahlen später mindestens diesen Wert. Bestehende höhere Beiträge werden nicht gesenkt.

Ist der Schalter **„Automatisch verlängerte Verträge berücksichtigen“** auf der Auswertungsseite
aus, rechnet die Auswertung ohne sie. „Verträge erzeugen“ bleibt dann gesperrt, weil beim Erzeugen
immer auch automatisch verlängerte Verträge angelegt bzw. aktualisiert werden.
