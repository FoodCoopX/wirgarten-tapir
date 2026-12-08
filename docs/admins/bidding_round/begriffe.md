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
- Automatisch verlängerte Verträge zahlen mindestens den Richtwert; liegt das Durchschnittsgebot
  höher, gilt das Durchschnittsgebot.

Der Richtwert wird aus dem Feld „Preis (monatlich, €)“ der Anteilsgröße in der gewählten
Vertragsperiode übernommen und auf den Basisanteil umgerechnet:

> Richtwert = Produktpreis ÷ Produktgröße

Er ist in der Beitragsrunde nicht editierbar und wird bis zum Sperren des Durchschnittsgebots live
aus dem Produktpreis gelesen. Mit dem Sperren wird er festgeschrieben; „Preise der Anteilsgrößen
aus der Vertragsperiode angleichen“ kann ihn danach nicht mehr verschieben. Die Auswertung nutzt
ihn für die erwarteten Beiträge
automatisch verlängerter Verträge und als Untergrenze für die Beiträge der nicht bietenden
Mitglieder. Siehe ADR 0001, E16.

## Preissperre während der Bietrunde

Solange eine Beitragsrunde **aktiv** ist, sind Preis und Produktgröße der Anteilsgrößen des
Runden-Produktanteils in der Produktkonfiguration gesperrt. Das Anteilsgrößen-Modal zeigt einen
Hinweis und deaktiviert beide Felder; auch das Backend lehnt Änderungen ab.

Grund: Der Richtwert der Runde ist `Produktpreis ÷ Produktgröße`. Eine Änderung an Preis oder Größe
würde den Richtwert während der laufenden Runde verschieben. Nach dem Ende der Bietrunde, also sobald
die Runde nicht mehr aktiv ist, sind beide Felder wieder editierbar.

## Mindestbeitrag

Der **Mindestbeitrag** ist die Untergrenze für ein Gebot je Anteil der jeweiligen Anteilsgröße und
Monat. Er wird pro Anteilsgröße frei gepflegt und darf den Richtwert der Anteilsgröße
(`Richtwert je Anteil × Anteilsgröße`) nicht übersteigen.

- Er ist kein Preis und kein Zielwert, sondern eine Schutzgrenze.
- Er gilt für jedes einzelne Gebot. Beim Gebot mit Gebotsspanne müssen sowohl der Wunschbetrag
  (Grün) als auch die Schmerzgrenze (Rot) mindestens den Mindestbeitrag erreichen.
- Das Gebot ist der Monatsbetrag des Mitglieds für einen Anteil der gewählten Anteilsgröße; der
  Mindestbeitrag gilt dafür direkt, ohne Umrechnung.
- Bei mehreren Anteilen multipliziert sich die Untergrenze mit der Anzahl der Anteile; geprüft
  wird jedes eingegebene Gebot weiterhin je Anteil der gewählten Anteilsgröße.
- Er darf den Richtwert der Anteilsgröße nicht übersteigen.

## Anteilsgröße (Äquivalent)

Die **Anteilsgröße (Äquivalent)** ist der Faktor, der ein Produkt dieser Größe auf den einfachen
Anteil umrechnet, zum Beispiel 0,5 für einen kleinen, 1 für einen großen und 1,5 für einen sehr
großen Anteil.

Die Beitragsrunde verwendet diesen Faktor für die Umrechnung von Anteilen, Durchschnittsgebot und
Vertragspreis. Der Wert wird aus der Produktkonfiguration der gewählten Vertragsperiode übernommen
(`ProductPrice.size`) und ist in der Beitragsrunde nicht editierbar. Die Tabelle „Werte je
Anteilsgröße“ zeigt deshalb den tatsächlichen Monatspreis dieser Anteilsgröße:

> Preis der Anteilsgröße = Richtwert je Anteil × Anteilsgröße

## Durchschnittsgebot runden

Über den Aktionen **„Aufschlag anzeigen“** und **„Durchschnittsgebot festlegen“** stehen
nebeneinander der Schalter **„Automatisch verlängerte Verträge berücksichtigen“** und das Feld
**„Runden auf“** für die Rundungsstufe des Durchschnittsgebots. Standard ist `0,50 €`; die Stufe
ist frei zwischen `0` und `1,00 €` wählbar und wird mit Komma eingegeben. Eine leere Eingabe oder
`0` bedeutet keine Rundung. Gerundet wird immer aufwärts.

Die Stufe wirkt sofort auf alle daraus abgeleiteten Beträge: Durchschnittsgebot, individuelle
Gebotsdifferenzen (Solidaritätsbeiträge), Nicht-Bieter-Sätze, Vertragspreise, Deckung,
Finanzierungstabelle, die Spalte „Effektiv“ der Gebote-Tabelle, die Beispiel-Tabelle und
12-Monats-Prognose. Finanzierungstabelle und Beispiel-Tabelle verwenden dieselben gerundeten
Effektivbeträge. Beim Sperren des Durchschnittsgebots wird die Stufe festgeschrieben; danach ist
das Feld deaktiviert. Gibt es keine Gebote, wird nicht gerundet und kein Aufschlag angewendet; die
drei Durchschnittswerte entsprechen dann dem Richtwert. Der Ablauf und die Pflichten beim
Vertragserzeugen stehen in [ablauf.md](ablauf.md).

## Existierende Verträge aktualisieren

Der Pflicht-Schalter **„Existierende Verträge für die Vertragsperiode auf das Durchschnittsgebot
aktualisieren“** gehört zur Beitragsrunde und wird beim Anlegen bzw. Bearbeiten gesetzt. Erst diese
Freigabe erlaubt es, bestehende und automatisch verlängerte Verträge beim Vertragserzeugen zu
überschreiben. Der Schalter lebt ausschließlich in der Beitragsrunde; der Dialog „Verträge erzeugen“
zeigt keinen eigenen Status dafür.

## Abholort und Anteilsgröße ändern

Der **Abholort** ist in der Beitragsrunde nicht einstellbar. Mitglieder ändern ihn im
Mitgliederbereich. Die Beitragsrunde zeigt ihn nur an und verwendet ihn für Lieferzuschlag,
Auswertung und Vertragserzeugung. Wer den Abholort zur neuen Saison ändern möchte, sollte das vor der
Gebotsabgabe tun.

Die **Anteilsgröße** kann im Gebotsformular gewählt werden, wenn die Organisation die Produktauswahl
bzw. die Mengenwahl in der Beitragsrunde freigeschaltet hat. Sind diese Optionen aus (Default),
verwendet die Runde die aktuelle Anteilsgröße bzw. Menge. Änderungen außerhalb der Beitragsrunde
richten sich nach den Vertragsregeln: Während eines laufenden Vertrags ist eine Verkleinerung in der
Regel nicht möglich und muss über die Organisation geklärt werden; vor dem Start der neuen
Vertragsperiode gelten die normalen Wechselregeln.

Der Hinweistext am Abholort erinnert an diese Reihenfolge und kann in der Konfiguration angepasst
werden. Er erscheint als „?“-Tooltip direkt am Abholort.

## Deckung

Die **Deckung** vergleicht die erreichten Beiträge mit dem zu deckenden Jahresbudget. In die
erreichten Beiträge fließen die Gebote, die automatisch verlängerten Verträge (mit dem dynamischen
Nicht-Bietenden-Satz), Mitgliedsbeiträge und Lieferzuschläge ein.

> Deckung = erreichte Beiträge ÷ Jahresbudget

Die Auswertung zeigt die aktuelle Deckung und die Deckung bei voller Auslastung. Die Farbe wechselt
bei 90 % auf Gelb und unter 90 % auf Rot.

In der Mitglieder-Statuskarte heißt dieser Wert „Aktuelle Deckung des Jahresbudgets“.

## Auslastung

Die **Auslastung** beschreibt, wie viele der verfügbaren Ernteanteile schon vergeben wurden.
Automatisch verlängerte Verträge zählen mit.

> Auslastung = (gebotene + automatisch verlängerte Anteile) ÷ verfügbare Anteile

Die Auslastung ist unabhängig von der Deckung: Eine Runde kann gut ausgelastet sein und trotzdem
eine Lücke im Jahresbudget haben.

In der Mitglieder-Statuskarte heißt dieser Wert „Aktuelle Auslastung Ernteanteile“.

## Durchschnittsgebot der Bietenden

Das **Durchschnittsgebot der Bietenden** ist der gewichtete Durchschnitt aller abgegebenen Gebote je
Äquivalenzanteil und Monat:

> Durchschnittsgebot = Σ(Mittelpunkt × Anteile) ÷ Σ(Anteilsgröße × Anteile)

Dabei ist der Mittelpunkt `(niedrigstes Gebot + höchstes Gebot) ÷ 2`. Die Anteilsgröße ist der
Äquivalenzfaktor aus der Produktkonfiguration; sie rechnet die Gebote auf den einfachen Anteil um.
Das Durchschnittsgebot ist die Grundlage für:

- die Vertragspreise der Bietenden,
- den Nicht-Bietenden-Satz zusammen mit dem Richtwert (der höhere Wert gilt).

Die Empfehlung für das Gebotsniveau richtet sich nach der Deckung, nicht allein nach dem
Durchschnittsgebot.

## Automatisch verlängerte Verträge

**Automatisch verlängerte Verträge** sind Verträge von Mitgliedern, die kein Gebot abgeben und deren
Vertrag zum Start der Vertragsperiode automatisch verlängert wird. Sie fließen in die Deckung mit dem
Richtwert ein; ist das Durchschnittsgebot gesperrt und höher, mit dem Durchschnittsgebot. Sie zahlen
später mindestens diesen Wert. Bestehende höhere Beiträge werden nicht gesenkt.

Ist der Schalter **„Automatisch verlängerte Verträge berücksichtigen“** auf der Auswertungsseite
aus, rechnet die Auswertung ohne sie. „Verträge erzeugen“ bleibt dann gesperrt, weil beim Erzeugen
immer auch automatisch verlängerte Verträge angelegt bzw. aktualisiert werden.
