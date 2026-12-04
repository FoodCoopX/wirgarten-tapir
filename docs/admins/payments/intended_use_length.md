# Länge und Zeichen im Verwendungszweck

Banken akzeptieren im Verwendungszweck einer Lastschrift höchstens 140 Zeichen
und nur bestimmte Zeichen. Tapir passt die Verwendungszwecke beim Export
automatisch an. Was dabei passiert, erklärt diese Seite.

## Erlaubte Zeichen

Erlaubt sind Buchstaben ohne Umlaute, Ziffern, Leerzeichen und `/ - ? : ( ) . , ' +`.

Andere Zeichen werden beim Export ersetzt:

- Umlaute werden umgeschrieben: "ä" wird zu "ae", "ß" zu "ss".
- "&" wird zu "und".
- Akzente fallen weg: "é" wird zu "e".
- Alle anderen Zeichen (zum Beispiel `#`, `;`, `%`, `*`, `_`, `@`) werden
  durch ein Leerzeichen ersetzt.
- Zeilenumbrüche und mehrere Leerzeichen hintereinander werden zu einem
  einzigen Leerzeichen.

Die Länge wird nach diesen Ersetzungen gezählt: Ein "ä" zählt also als zwei
Zeichen.

## Wenn der Verwendungszweck zu lang ist

Wenn ein Verwendungszweck nach dem Einsetzen der Platzhalter länger als 140
Zeichen ist:

1. Bei Beitragsabbuchungen kürzt Tapir zuerst die Vertragsliste
   (`{vertragsliste}`): Verträge am Ende der Liste werden weggelassen und durch
   "u.a." ersetzt, bis der Text passt. Aus "1×Gemüse M, 2×Eier S, 1×Brot" wird
   zum Beispiel "1×Gemüse M, 2×Eier S u.a.". Der restliche Text der Vorlage
   bleibt vollständig.
2. Wenn der Text dann immer noch zu lang ist, schneidet Tapir ihn nach 140
   Zeichen ab. Das passiert, wenn der feste Text der Vorlage oder die
   eingesetzten Werte (zum Beispiel Name oder Beträge) zu lang sind.

Die Lastschrift wird in jedem Fall exportiert.

## Im Editor prüfen

Im Editor für Verwendungszwecke ("Konfiguration", Kategorie "Zahlungen") zeigt
die Vorschau gekürzte Vertragslisten so, wie sie exportiert werden. Die
Zeichen werden erst beim Export ersetzt, die Vorschau zeigt also noch Umlaute
und Zeilenumbrüche, außer bei Texten, die abgeschnitten werden mussten.

Wenn ein Text abgeschnitten werden musste, erscheint eine Warnung. Kürze dann
die Vorlage, damit am Ende nichts Wichtiges fehlt.

Dasselbe gilt für die Verwendungszwecke von Genossenschaftsanteilen und
Joker-Gutschriften, nur ohne Vertragsliste: Zu lange Texte werden nach 140
Zeichen abgeschnitten.
