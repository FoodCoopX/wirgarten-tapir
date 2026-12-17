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

Der **Solidaritätsfaktor** fasst alle abgegebenen Gebote zu einer einzigen Zahl zusammen. Er
beschreibt, wie viel die Bietenden im Verhältnis zu den Richtwerten ihrer Anteile bieten:

> Solidaritätsfaktor = Summe der Gebote ÷ Summe der Richtwerte der gebotenen Anteile

Ein Faktor von `1,10` heißt: Die Bietenden bieten zusammen 10 % mehr, als ihre Anteile laut
Richtwert kosten. Ein Faktor unter `1` heißt: Sie bieten weniger. Der Faktor wird auf vier
Nachkommastellen gerundet.

Er gilt für alle Produkte der Runde gemeinsam und ist die Grundlage für:

- die Vertragspreise der Bietenden (Richtwert des Produkts × Faktor),
- den Beitrag der Nicht-Bietenden (Richtwert × Faktor, mindestens der Richtwert).

Die Empfehlung für das Gebotsniveau richtet sich nach der Deckung, nicht allein nach dem Faktor.
In der Mitgliederansicht wird der Zwischenstand als Prozentwert angezeigt, zum Beispiel `110 %`.

## Automatisch verlängerte Verträge

**Automatisch verlängerte Verträge** sind Verträge von Mitgliedern, die kein Gebot abgeben und deren
Vertrag zum Start der Vertragsperiode automatisch verlängert wird. Sie fließen in die Deckung mit dem
Richtwert ein; ist der Solidaritätsfaktor gesperrt und größer als `1`, mit dem erhöhten Betrag. Sie
zahlen später mindestens diesen Wert. Bestehende höhere Beiträge werden nicht gesenkt.

Ist der Schalter **„Automatisch verlängerte Verträge berücksichtigen“** auf der Auswertungsseite
aus, rechnet die Auswertung ohne sie. „Verträge erzeugen“ bleibt dann gesperrt, weil beim Erzeugen
immer auch automatisch verlängerte Verträge angelegt bzw. aktualisiert werden.
