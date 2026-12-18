# Steuern auf Rechnungen

Diese Seite beschreibt, wo Steuerkategorie und Steuersatz in Tapir gesetzt werden. Sie ersetzt keine
Steuerberatung: Die fachliche Einordnung und die Auswahl der Sätze trifft die Organisation bzw. das
Steuerbüro. Tapir prüft nur, ob eine Eingabe eine gültige Prozentzahl ist.

## Wo wird was gesetzt?

| Einstellung                        | Ort                                                                                                              |
| ---------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| Produktsteuerkategorie und -satz   | „Vertragsperiode & Produkte“ → Produkttypen → Zeile öffnen → Tab „Verträge“                                      |
| Lieferzuschlag                     | „Konfiguration“ → „Rechnungen“ → „Steuerkategorie des Lieferzuschlags“ und „Steuersatz des Lieferzuschlags in %“ |
| Vereinsbeitrag                     | „Vereinsmitgliedschaften“ → Mitgliedschaftstyp anlegen/bearbeiten → „Steuerkategorie“                            |
| Genossenschaftsanteile             | „Konfiguration“ → Kategorie der Rechtsform → „Steuerkategorie der Genossenschaftsanteile“                        |
| Solidarbeitrag ohne Produktvertrag | „Konfiguration“ → „Rechnungen“ → Kategorie und „Steuersatz … in %“                                               |
| Steuerregime                       | „Konfiguration“ → „Rechnungen“ → „Umsatzsteuer-Regime“                                                           |
| Freistellungsgründe                | „Konfiguration“ → „Rechnungen“ → „Freistellungsgrund …“ und „§ 19-Freistellungsgrund“                            |

## Kategorien

- **S – steuerpflichtig:** Der Steuersatz wird als Prozentzahl daneben gesetzt.
- **O – nicht steuerbar:** Kein Steuersatz, z. B. echter Mitgliedsbeitrag, Spende, Einlage.
- **E – steuerfrei:** 0 %, aber mit Freistellungsgrund nach § 4 UStG.
- **Z – Nullsatz:** 0 % steuerpflichtig; entsteht bei einem Produktsatz von 0 %.

Kategorien tragen keinen Satz im Namen. Die Kategorie ist `S`, der Satz wird als einfache
Prozentzahl eingetragen.

Auf einem Beleg, dessen Positionen alle `O` sind, zeigt das PDF weder die Spalte „MwSt." noch eine
Netto- oder Steuerzeile, sondern nur den Gesamtbetrag: `O` hat keinen Satz, Netto- und
Gesamtbetrag sind gleich. Belege mit `S`, `E` oder `Z` zeigen Netto- und Steuerzeile weiterhin.
Bereits gerenderte PDFs behalten die alte Darstellung, bis der Beleg neu gerendert wird. Eine
Änderung der Steuerkategorie wirkt nur auf neu erzeugte Rechnungen; bestehende Belege behalten ihre
gespeicherten Positionen.

## Welche Sätze sind üblich?

Tapir gibt keine Sätze vor. Als Orientierung:

- 7 % für Lebensmittel nach Anlage 2 UStG,
- 19 % für die übrigen regelbesteuerten Leistungen,
- 7,8 % und 5,5 % für landwirtschaftliche Durchschnittssätze nach § 24 UStG,
- 0 % nur mit einem gesetzlichen Grund bzw. im § 19-Regime.

Die Organisation entscheidet selbst; Tapir prüft nur, ob die Eingabe zwischen 0 und 100 liegt. Ein
Wert wie 10 % wird gespeichert, auch wenn er steuerlich unüblich ist.

## Lieferzuschlag

Der Lieferzuschlag hat eine eigene Kategorie:

- **Wie die Produkte** (`FOLLOW_PRODUCTS`): Standard: folgt den Produkten. Sind alle Produktverträge `O`, ist
  auch der Zuschlag `O`; im § 19-Regime ist er `E`; sonst gilt der höchste Satz der Produktverträge.
- **S – steuerpflichtig:** Der Zuschlag nutzt den eingetragenen Prozentsatz, unabhängig von den
  Produkten.
- **O – nicht steuerbar:** Der Zuschlag ist nicht steuerbar.

Die Einstellung gilt für die ganze Organisation, nicht je Abholort.

## Belege korrigieren und neu erzeugen

Die Liste erreichst du über „Finanzen“ → Gruppe „Rechnungen & Gutschriften“: Rechnungen (RE) und
Gutschriften (GU) liegen als getrennte Register „Rechnungen“ und „Gutschriften“. „Stornieren“ in
der Admin-Liste öffnet einen Dialog mit drei Aktionen:

- **Löschen:** entfernt einen noch nicht versendeten Beleg ohne Gutschrift. Ein stornierter Beleg,
  der nie versendet wurde und keine Gutschrift hat, darf ebenfalls gelöscht werden. Noch nicht
  exportierte Zahlungen werden dabei gelöscht oder reduziert; bereits exportierte Zahlungen
  blockieren das Löschen.
- **Stornieren:** behält den Beleg, setzt ihn auf „Storniert“ und erzeugt optional eine
  Storno-Gutschrift. Noch nicht exportierte Zahlungen werden gelöscht oder reduziert; bereits
  exportierte oder bezahlte Zahlungen erzeugen eine „Auszahlung“ in „Zahlungen & Auszahlungen“.
  Für die Auszahlung muss die Storno-Gutschrift aktiviert sein. Die Storno-Gutschrift wird dabei
  **sofort automatisch per E-Mail an das Mitglied geschickt** – der nächtliche Mail-Lauf versendet
  Storno-Gutschriften bewusst nicht selbst. Ein bereits stornierter Beleg kann nicht erneut
  storniert werden; Gutschriften bleiben als Steuerdokumente unangetastet.
- **Stornieren und neu erzeugen:** baut nur den ausgewählten Beleg mit den aktuellen
  Steuerparametern neu auf. Zahlungen und Auszahlungen bleiben unverändert. Ein nie versendeter
  Beleg wird dabei gelöscht, ein versendeter bleibt als Storno erhalten. Andere Belege des Mitglieds
  bleiben unverändert.

Wenn die neue Steuerkategorie die Positionen auf eine andere Rechnungsart verschiebt und dafür
bereits ein Beleg existiert, bricht Tapir ab. Dann muss der gesamte Zeitraum neu erzeugt werden.

## Was Tapir nicht prüft

- Keine Prüfung, ob 7 %, 19 %, 7,8 % oder ein anderer Satz fachlich richtig ist.
- Keine Prüfung, ob die Organisation die Voraussetzungen des § 19 oder § 24 erfüllt.
- Keine Prüfung, ob ein Produkt mit einem bestimmten Satz auf dieselbe Rechnung wie eine andere
  Kategorie gehört; `O` ist exklusiv und erzeugt getrennte Belege.

## Testdaten

`make populate --reset_all --org <name>` legt für die Organisationen der Umsatzsteuerumfrage eigene
Profile an, z. B. `superschmelz`, `katringer`, `tannberg` oder `vierlande`. Die Profile und ihre
Steuerwerte stehen in `docs/dev/invoice.md`.
