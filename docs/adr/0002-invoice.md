# ADR 0002: Rechnungsstellung in Tapir

- **Status:** angenommen, umgesetzt
- **Datum:** 2026-11-12
- **Kontext:** Tapir (`FoodCoopX/wirgarten-tapir`), Rechnungsstellung für Mitglieder und
  Leistungszeiträume
- **Quellen:** [Issue #1327](https://github.com/FoodCoopX/wirgarten-tapir/issues/1327),
  [`docs/dev/invoice.md`](../dev/invoice.md)

## Problem

Tapir kennt die Zahlungen, Verträge, Beiträge und Gutschriften, erzeugt aber keine Rechnungen. Die
Rechnungsstellung läuft außerhalb des Systems; die Buchhaltung bekommt PDFs per Hand oder aus einem
zweiten Werkzeug. Das Issue #1327 verlangt Rechnungen für jedes Mitglied und jeden
Leistungszeitraum, ZUGFeRD für den Import in die Buchhaltung, Gutschriften, den Zugriff für
Mitglieder und Verwaltung, konfigurierbare Nummernkreise und einen belastbaren Mailversand.

Nicht trivial sind vor allem vier Punkte:

1. **Die Zahlungen sind die Quelle.** Rechnungen dürfen nur aus bereits gespeicherten Zahlungen
   entstehen; in-memory-Zahlungen aus dem Vorschau-Pfad sind keine Rechnungsgrundlage. Die
   Rechnung muss trotzdem ein unveränderlicher Beleg bleiben, auch wenn Zahlungen später neu
   aufgebaut werden.
2. **Gutschriften sind Steuerdokumente und Zahlungen zugleich.** Eine Gutschrift ist eine Rechnung
   mit eigenem Nummernkreis und Bezug auf die korrigierte Rechnung; die Auszahlung ist dagegen eine
   negative Zahlung, die exportiert wird.
3. **Der Versand braucht Grenzen.** Eine Rechnung oder Gutschrift darf nicht doppelt und nicht
   Monate später verschickt werden; ein Backfill soll keine alten Belege an Mitglieder senden.
4. **Die nächtliche Reihenfolge muss zusammenpassen.** Zahlungen, Verlängerungen, Joker-Gutschriften,
   Export, Rechnungserzeugung und Versand laufen zeitlich versetzt und hängen voneinander ab.

## Entscheidungen

### E1 — Rechnungen sind Snapshots gespeicherter Zahlungen, ohne Vorlauf

Eine Rechnung wird ausschließlich aus gespeicherten `Payment`-Zeilen gebaut. `InvoiceItem` hält
Beschreibung, Menge, Einzelpreis, Steuersatz und Beträge als Snapshot; ein späterer
`rebuild_payment_history` ändert eine bereits erstellte Rechnung nicht. Es gibt keine Vorlaufzeit:
Eine Periode wird abgerechnet, sobald ihre Zahlungen existieren. Ein Payment gehört genau zu einer
Periode (Range-Start, sonst Fälligkeit). Zahlungen, die nach der Rechnung entstehen, werden nicht
nachträglich eingefügt; „Neu erstellen“ ist eine eigene Admin-Aktion.

*Begründung:* Eine Rechnung ist ein Buchhaltungsbeleg und darf sich nicht mit einem Payment-Rebuild
ändern. Der Verzicht auf einen Vorlauf hält die Erzeugung einfach und vermeidet Rechnungen aus
geschätzten Zahlungen.

### E2 — Ein Dokumentmodell, die Gutschrift als Rechnungstyp

`Invoice` trägt `document_type=invoice|credit_note`; beide Typen nutzen `InvoiceItem`, den Renderer,
die Nummerierung und den Versand. Eine Gutschrift speichert negative Positionen und verweist über
`references_invoice` auf die korrigierte Rechnung (BT-25); beim Rendern wird das Vorzeichen
gedreht. `Invoice.member` ist `PROTECT`. Versendete Rechnungen und Rechnungen mit Gutschrift werden
nicht gelöscht, sondern storniert (E18); nur der Datenreset löscht hart und entfernt die
Gutschriften zuerst, damit die Referenz nicht ins Leere läuft.

*Begründung:* Ein zweites Modell hätte Builder, Renderer, Nummernkreis und Mail dupliziert. Die
Gutschrift bleibt so ein normales Dokument mit eigener Nummer und eigenem PDF, ohne die
Rechnungslogik zu gabeln.

### E3 — Perioden und Anlässe

Rechnungen folgen dem Zahlungsrhythmus des Mitglieds: monatlich, vierteljährlich, halbjährlich oder
jährlich, jeweils auf die Vertragsperiode begrenzt. Eine erste, mitten in der Periode beginnende
Rhythm wird an ihrem Start abgeschnitten, damit die Perioden lückenlos bleiben. Gutschriften sind
immer monatlich, unabhängig vom Zahlungsrhythmus. Die Anlässe sind Produktverträge und laufende
Beiträge, Vereinsbeiträge (nur mit `INVOICE_ASSOCIATION_MEMBERSHIP_SEPARATE_INVOICE` als eigenes
Dokument), Genossenschaftsanteile und Rechnungsgutschriften.

*Begründung:* Die Periode muss zur Zahlung passen, die sie abbildet. Gutschriften sind monatliche
Korrekturen; sie dürfen nicht an einen längeren Zahlungsrhythmus gebunden werden.

### E4 — Nummernkreis pro Jahr und Dokumenttyp

Die Nummer entsteht aus einem Muster: `INVOICE_NUMBER_PREFIX` für Rechnungen (Default
`RE-{YEAR}-{MONTH}-{INVOICE_NUMBER}`), `INVOICE_CREDIT_NOTE_NUMBER_PREFIX` für Gutschriften (Default
`GU-{YEAR}-{MONTH}-{INVOICE_NUMBER}`). Verfügbare Tokens sind `{YEAR}`, `{MONTH}`, `{DAY}` und
`{INVOICE_NUMBER}`; `{INVOICE_NUMBER}` ist Pflicht, sonst würden Nummern doppelt vergeben. Das
Rechnungsdatum liefert Jahr, Monat und Tag, der Zähler läuft pro Jahr und Dokumenttyp und wird mit
einem Row-Lock reserviert, damit parallele Läufe keine doppelte Nummer erzeugen.
`InvoiceNumberSequence` ist dafür ein reiner Zähler; Stellenanzahl, Startwert und die jährliche
Rücksetzung bleiben eigene Parameter. Das Muster wird bei jeder Vergabe gelesen: Eine Änderung wirkt
auf die nächste Nummer, bereits vergebene Nummern bleiben am Dokument unverändert. Ein Backfill
erhält dadurch Jahr und Monat des abgerechneten Zeitraums.

*Begründung:* Die Buchhaltung braucht eine lückenlose, eindeutige Reihenfolge. Ein gemeinsamer
Nummernkreis für Rechnungen und Gutschriften wäre steuerlich und operativ unübersichtlich.

### E5 — Immer ein PDF, ZUGFeRD nur mit vollständigen Einstellungen

Jede Rechnung erhält ein normales PDF. Zusätzlich wird bei vollständigen Einstellungen eine
PDF/A-3b mit eingebettetem `factur-x.xml` und XMP-Paket erzeugt; `INVOICE_PDF_KIND=zugferd` ist der
Default, `minimal` schreibt nur das normale PDF und optimiert die Bilder. `InvoiceSettingsValidator`
ist ein hartes Gate: Fehlt eine Pflichtangabe (USt-IdNr., Gläubiger-ID, Betriebsadresse, Kontakt,
Mitgliedsadresse, E-Mail, SEPA-Mandatsreferenz), entsteht kein ZUGFeRD-File, das normale PDF aber
schon. Downloads bevorzugen die ZUGFeRD-Datei; der Monats-ZIP enthält nur Dokumente, die bereits
eine Datei haben.

Der 05:10-Cron rendert die Dokumente der neu erzeugten Rechnungen; der Download rendert nur als
Fallback, wenn die Datei fehlt (Tests, Demo-Daten, manuelle Erzeugung).

Die Bytes liegen in `ExportedFile.file` (`BinaryField`), verknüpft über `Invoice.pdf_file` und
`Invoice.zugferd_file`; der Cron schreibt sie für neue Dokumente, der Download nur als Fallback.

*Begründung:* Die Buchhaltung kann die maschinenlesbare Rechnung direkt importieren, ohne dass eine
halb konfigurierte Instanz ein formal ungültiges E-Rechnungsdokument ausliefert. Das normale PDF
bleibt als Fallback verfügbar.

### E6 — E-Invoice-Details nach EN 16931

Die ZUGFeRD-Ausgabe ist EN 16931 (Comfort) als CII. Negative Positionen (reduzierter
Solidarbeitrag) werden als Dokumentenrabatt (BG-20) mit positivem Betrag und BT-107/BT-109
abgebildet; Gutschriften sind Typ 381 mit positiven Beträgen und BT-25. Die Datumsfelder nutzen die
vorgeschriebenen Typen (`qdt:DateTimeString` für BT-25, `udt:DateTimeString` sonst). Die
Konformität wird mit dem echten Mustang-Validator (veraPDF) geprüft; ein normales PDF ohne XML muss
dort abgelehnt werden. `INVOICE_VALIDATION=1` aktiviert den Test, mit gesetztem Flag schlägt ein
nicht erreichbarer Validator fehl statt zu skippen. `INVOICE_VALIDATE_RENDERED_PDF` prüft auch die
Laufzeit-Ausgabe.

*Begründung:* Die Details stammen aus den Validator-Funden. Ein selbstgebautes XML ohne echte
Validierung wäre für die Buchhaltung wertlos.

### E7 — Mitgliederzugriff, signierte Links und Vorschauen

`/invoices/` zeigt die eigenen Rechnungen und Gutschriften mit Vorschau und Download. Der Link aus
der Mail ist ein signierter Token mit 30 Tagen Gültigkeit und ohne Login. Auf der Mitgliederseite
gibt es die Karte „Rechnungen“ mit der aktuellen, der nächsten und den vergangenen Vertragsperioden;
noch nicht erzeugte Dokumente erscheinen als „VORSCHAU“-Zeilen. Diese Zeilen werden aus den
geschätzten Zahlungen des `MonthPaymentBuilder` gebaut und nicht gespeichert. Die Mitgliederliste
lädt über den Invoice-List-Endpunkt; die Admin-Liste bleibt serverseitig gerendert.

Der Cron rendert die Dokumente; der Download ist der Fallback.

*Begründung:* Mitglieder sollen ihre Belege ohne Umweg sehen. Vorschauen dürfen keine
Rechnungsdatensätze erzeugen, sonst würden Schätzungen zu Buchhaltungsbelegen. Der signierte Link
deckt den Mailzugriff ab, ohne ein zweites Login einzuführen.

### E8 — Mail über den Transactional Trigger mit begrenztem Wiederholfenster

Der Versand läuft über den Trigger `invoice_created` mit MJML-Draft, signiertem Download-Link und
den Rechnungs-Tokens. Die Admin-Aktion, der Einzel-Endpunkt und der 07:00-Cron nutzen denselben
`InvoiceMailSender`. Ein Dokument wird nur innerhalb von sieben Tagen verschickt; das Fenster folgt
dem Rechnungsdatum, bei einer regulären Gutschrift dem Periodenende und bei einer Storno-Gutschrift
dem Storno-Datum (E20). Stornierte Dokumente werden nie verschickt. `sent_at` und der Status
verhindern Doppelversand. Ein fehlgeschlagener Dispatch wird derzeit nicht automatisch wiederholt;
das bleibt ein offener Punkt.

*Begründung:* Eine Regel für Cron und Admin-Aktion verhindert, dass beide auseinanderlaufen. Das
Periodenende ist für eine spät erzeugte Gutschrift der richtige Bezug; würden wir ihr
Rechnungsdatum verwenden, wäre sie nach dem 7. des Monats nicht mehr mailbar. Eine Storno-Gutschrift
wird dagegen erst am Storno-Tag erzeugt und trägt deshalb dessen Datum.

### E9 — Nächtliche Reihenfolge mit Monatserstem-Catch-up

Die Reihenfolge ist: 23:59 Zahlungen erzeugen, 02:00/02:10 Verträge und Solidarbeiträge verlängern,
04:00 Joker-Gutschriften erzeugen, 04:45 fehlende Auszahlungen reparieren, 05:00 fehlende Zahlungen
erzeugen und exportieren, 05:10 Rechnungen erzeugen und ihre PDFs rendern, 07:00 Mails senden. Am
Monatsersten verarbeitet der Rechnungslauf zusätzlich den Vortag.

*Begründung:* Verlängerungen und Zahlungserzeugung passieren nach Mitternacht; der Export erzeugt
fehlende Zahlungen vor dem Rechnungslauf, die Joker-Gutschriften liegen vor dem Export. Die
Auszahlungsreparatur um 04:45 liegt ebenfalls vor dem Export, damit eine nachgeholte Auszahlung
noch im selben Lauf mitgeht. Der Rechnungslauf um 05:10 sieht damit sowohl die Zahlungen als auch
die Joker-Gutschriften. Ohne den Catch-up am Monatsersten würden Gutschriften, die nach dem letzten
Lauf des alten Monats entstehen, nie einen Beleg bekommen, weil der nächste reguläre Lauf bereits
zum neuen Monat gehört.

### E10 — Jede Gutschrift bekommt genau eine Auszahlung

Jede Gutschrift erzeugt beim Anlegen genau eine negative `Payment` vom Typ „Auszahlung“;
`MemberCredit.payout_payment` ist der Idempotenzschlüssel. Eine Gutschrift, die vor diesem Feature
verrechnet wurde, behält `payout_payment=NULL` und wird nicht doppelt ausgezahlt. Der
Zahlungsexport enthält die Auszahlungen. Er schreibt ISO 20022 XML: Lastschriften als
`pain.008.001.08` und Überweisungen – einschließlich der Gutschrift-Auszahlungen – als
`pain.001.001.09`. Die Auszahlung verlässt das System mit dem regulären Zahlungsexport, nicht als
separates Format. Die Gutschrift hängt an der Auszahlung, nicht an `settled_on`; die Auszahlung
selbst ist kein Steuerdokument.

*Begründung:* Die Gutschrift ist die Steuerkorrektur, die Auszahlung der Geldfluss. Beide müssen
getrennt bleiben, aber lückenlos verknüpft sein. Die SEPA-Formate sind die von der Bank
unterstützten ISO-20022-Versionen; ein separater Auszahlungsexport wäre ein zweiter Pfad. Die alte
`settled_on`-Logik hätte Gutschriften ohne Auszahlung und Auszahlungen ohne Beleg erlaubt.

### E11 — Zahlungsstatus und eine gemeinsame Zahlungsliste

`PaymentStatus` lautet `OPEN`, `EXPORTED`, `PAID`. Die Migration mappt altes `DUE` auf `OPEN` und
altes `PAID` auf `EXPORTED`; `PAID` bleibt als neuer, tatsächlich bezahlter Zustand reserviert. Der
Export setzt `EXPORTED`, „Als bezahlt markieren“ setzt `PAID` und `paid_on`. Die frühere
Gutschriftliste entfällt; `/payments/payment_list` heißt „Zahlungen & Auszahlungen“ und zeigt
Zahlungen und Gutschrift-Auszahlungen zusammen. Die Credit-Aktionen (erstellen, bearbeiten,
löschen, als bezahlt markieren) arbeiten auf der `MemberCredit`; `/payments/credit_list` leitet auf
die gemeinsame Liste um.

*Begründung:* Ein exportierter Lastschrifteinzug ist nicht „bezahlt“. Die gemeinsame Liste zeigt
den tatsächlichen Geldfluss und vermeidet eine zweite, parallele Gutschriftansicht.

### E12 — Admin-Liste und Aktionen

Die Admin-Liste heißt „Rechnungen & Gutschriften“, filtert nach Mitglied, Zeitraum, Monat, Jahr,
Status und Dokumenttyp, sortiert nach Nummer, Mitglied, E-Mail, Rechnungs- und Versanddatum, Status,
Zeitraum, Positionen sowie Rechnungs- und Gutschriftsbetrag und trennt Rechnungs- und
Gutschriftsbeträge.
Sie bietet Auswahl und Sammelaktionen (senden, neu erstellen, stornieren, löschen) sowie CSV- und
ZIP-Export. Die Liste braucht `payments.view`, die Aktionen `payments.manage`. Der Statusfilter
bietet Erstellt, Versendet und Storniert. „Neu erstellen“ rendert das Dokument mit aktuellen Daten
und derselben Nummer neu. „Löschen“ entfernt nur Dokumente im Status Entwurf oder Erstellt, solange
keine Gutschrift verweist; versendete oder bereits stornierte Dokumente werden storniert (E18). Der Datenreset löscht hart und entfernt
zugehörige Gutschriften zuerst.

*Begründung:* Die Verwaltung arbeitet serienweise; einzelne Zeilenaktionen ohne Sammelaktion wären
zu langsam. Die Trennung von Ansehen und Ändern hält die Berechtigungen sauber.

### E13 — Zahlungskontrolle als optionale Diagnose

Mit `INVOICE_RECONCILIATION_ENABLED` erscheint `/invoices/admin/reconciliation/` und der
Sidebar-Eintrag „Zahlungskontrolle“. Die Tabelle stellt pro Mitglied Rechnungen plus Gutschriften
den Lastschriften minus Auszahlungen gegenüber, zeigt die Differenz und markiert Abweichungen;
filterbar nach Vertragsperiode und „nur Abweichungen“. Bekannte Ausnahmen (Gutschrift ohne
Rechnung, Alt-Gutschrift ohne Auszahlung) sind dokumentiert. Die Seite ist eine Diagnosehilfe, kein
gesetzlicher Abschluss.

*Begründung:* Die Rechnung ist ein Snapshot; ändern sich Zahlungen später, soll das sichtbar werden,
ohne die Buchhaltung mit einer stillen Differenz zu überraschen.

### E14 — Vereinsbeiträge entfallen bei Produkten

Der Parameter `ASSOCIATIONS_MEMBERSHIP_FEE_WAIVED_WITH_PRODUCTS` lässt die Zahlungserzeugung den
Vereinsbeitrag überspringen, wenn das Mitglied im abgerechneten Zahlungszeitraum einen
Produktvertrag hat; Probe-Abos zählen mit. Weil Rechnungen aus den gespeicherten Zahlungen entstehen,
folgt daraus weder eine Mitgliedschaftsrechnung noch eine Mitgliedschaftsposition auf der
Produktrechnung. Bestehende Zahlungen und Rechnungen bleiben unverändert; für Altdaten hilft ein
Payment-Rebuild oder frisches Demo-Datenmaterial. Der Bestell-Wizard zeigt den Preis weiterhin an.

*Begründung:* Wo die Produktbeiträge den Verein finanzieren, wäre ein zusätzlicher Beitrag für
Produkthalter eine Doppelbelastung. Es ist eine Zahlungsregel, keine Preisänderung.

### E15 — Harte Feature-Flags und getrennte Rechte

`INVOICE_ENABLED=false` liefert auf allen Seiten und Endpunkten 404 und lässt die Cron-Tasks
nichts tun. Die Zahlungskontrolle hat mit `INVOICE_RECONCILIATION_ENABLED` ein eigenes Gate. Die
E-Invoice-Pflichtfelder sind ein eigenes Gate für die ZUGFeRD-Ausgabe. Die Testsuite aktiviert
Rechnungen und Zahlungskontrolle standardmäßig; ein Test, der sie aus braucht, setzt die Parameter
selbst.

*Begründung:* Die Schichten sind einzeln deploybar, und eine unvollständig konfigurierte Instanz
zeigt keine halbe Rechnungsfunktion.

### E16 — Demo, Dokumentation und Konformität

`populate` erzeugt Demo-Rechnungen für alle wachsenden Perioden, markiert vergangene Dokumente als
um 07:00 versendet und richtet für den `invoice_created`-Trigger eine freigegebene Mailvorlage ein.
Das Vierlande-Profil bringt eigene Mitglieder, Verträge, Abholorte und Rechnungen mit. Die
Dokumentation [`docs/dev/invoice.md`](../dev/invoice.md) beschreibt Ablauf, Datenmodell,
Berechtigungen und offene Punkte und enthält eine Gesamtübersicht des Flusses. Die Mustang-Suite
prüft echte Rechnungen, negative Positionen, Gutschriften und die Ablehnung eines PDFs ohne XML;
Migrationstests decken die Status-Migration ab.

*Begründung:* Demo und Doku sind Teil der Abnahme: ohne realistische Rechnungen und ohne geprüfte
E-Rechnung ist das Feature im Betrieb nicht beurteilbar.

### E17 — Menge je Position in Monaten

Die Menge einer Position ist bei Produktverträgen und beim Solidarbeitrag die Anzahl der Monate,
die der Zahlungszeitraum abdeckt; ein angebrochener Monat zählt mit seinen Tagen (halber Februar =
"Löschen" only works for a draft or created document without a credit note - a sent or already
cancelled document is cancelled instead (the endpoint answers 409 with `invoice_sent`,
`invoice_cancelled` or `invoice_has_credit_note`).
Anteilen zeigt die Zeile „6 Monate“ mit dem Monatspreis für beide Anteile. Der Einzelpreis wird aus
dem Betrag abgeleitet (Betrag ÷ Menge) und auf zwei Nachkommastellen gerundet; das Produkt aus
Menge und Einzelpreis kann daher um Cents vom Betrag abweichen. `amount_net` und `amount_gross`
bleiben unverändert. Die Menge ist wie die übrigen Felder ein Snapshot; bereits erstellte Rechnungen
behalten ihre 1.

In der E-Rechnung trägt die Position für diese Kinds `unitCode="MON"`, alle übrigen `unitCode="C62"`
(„Eins“, der Standardcode für Pauschalen). Beides sind Codes aus UN/ECE Rec 20 und damit nach
BR-CL-23 zulässig. Die Menge an „monatsbasierten“ Kinds lebt in
`invoice_item_quantity.MONTH_BASED_ITEM_KINDS` und wird von der Mengenregel und dem ZUGFeRD-Builder
gemeinsam genutzt, damit Menge und Einheit nicht auseinanderlaufen.

*Begründung:* Eine halbjährliche Rechnung mit einem monatlichen Anteil liest sich sonst als
„1 × 107,00 €“ statt „6 × 17,84 €“. Der abgeleitete Einzelpreis verhindert, dass die Menge einen
anderen Betrag erzeugt als die abgebuchte Zahlung. Die Zahl in der Spalte zählt Monate, weil das
die Zeiteinheit ist, die die Position tatsächlich abdeckt; die Anteile gehören in den Preis.

### E18 — Stornieren statt Löschen

Gelöscht werden darf ein Dokument nur im Status Entwurf oder Erstellt und solange keine Gutschrift
darauf verweist. Eine versendete oder bereits stornierte Rechnung wird deshalb storniert: Status
`cancelled`, `sent_at` bleibt, und
das Dokument bleibt überall
sichtbar (Admin-Liste, Mitgliederseite, API, Downloads); es wird nicht mehr gemailt. Der Admin kann
beim Stornieren eine Storno-Gutschrift erzeugen lassen und muss sie bestätigen; eine bereits
vorhandene Gutschrift verhindert eine zweite. Die Storno-Gutschrift ist eine Gutschrift mit
`references_invoice`, invertierten Positionen, eigener Nummer und dem Storno-Datum als
Rechnungsdatum; sie erzeugt weder `MemberCredit` noch Auszahlung. Ein Audit-Log gibt es im ersten
Wurf nicht. Hart gelöscht wird nur im Datenreset.

*Begründung:* Eine versendete Rechnung ist ein Beleg, der nicht verschwinden darf; der
Storno-Status und die Gutschrift dokumentieren die Korrektur. Die Bestätigung verhindert, dass eine
Datenbereinigung versehentlich Steuerdokumente erzeugt.

### E19 — Fehlende Auszahlungen reparieren

`repair_credit_payouts` und der Task `repair_missing_credit_payouts` um 04:45 erzeugen für
Gutschriften ohne `payout_payment`, die kein `settled_on` haben, die fehlende Auszahlung über
`CreditPayoutService`. Beide sind idempotent; Gutschriften mit `settled_on` bleiben unangetastet,
weil sie vor dem Auszahlungsfeature verrechnet wurden. Der Task liegt vor dem Export um 05:00,
damit eine nachgeholte Auszahlung noch im selben Lauf mitgeht.

*Begründung:* Ein abgebrochener Lauf oder ein Import kann eine Gutschrift ohne Geldfluss
hinterlassen. Ohne Reparatur bliebe sie für immer offen, ohne dass ein erneuter Lauf sie findet.

### E20 — Stornierte Dokumente und Storno-Gutschriften im Mailfenster

Stornierte Rechnungen und Gutschriften werden nie gemailt. Das Fenster bleibt bei sieben Tagen. Für
eine reguläre Rechnung zählt das Rechnungsdatum, für eine reguläre Gutschrift das Periodenende. Eine
Storno-Gutschrift trägt das Storno-Datum als Rechnungsdatum, ihre Periode ist aber die der
stornierten Rechnung und kann Monate zurückliegen; deshalb zählt für sie das Rechnungsdatum. Sie
wird nicht automatisch gemailt, sondern über die reguläre Sendeaktion innerhalb des Fensters.

*Begründung:* Ein Storno darf dem Mitglied nicht als offener Betrag erscheinen. Das Storno-Datum
ist der Zeitpunkt, an dem die Korrektur entstanden ist; das Periodenende der stornierten Rechnung
wäre dagegen bereits vorbei und würde die Gutschrift fälschlich blockieren.

## Konsequenzen

- Die Rechnungsstellung liegt vollständig in Tapir; ein externes Rechnungswerkzeug und manuelle
  PDF-Erzeugung entfallen.
- Jede Rechnung ist ein unveränderlicher Snapshot der gespeicherten Zahlungen. Ein
  Payment-Rebuild ändert bestehende Rechnungen nicht; neue Zahlungen nach der Rechnung werden nicht
  automatisch nachgezogen.
- Gutschriften sind eigene Steuerdokumente mit eigenem Nummernkreis und Bezug auf die korrigierte
  Rechnung; die Auszahlung ist eine negative Zahlung und wird mit den übrigen Zahlungen exportiert.
- Der SEPA-Export nutzt `pain.008.001.08` für Lastschriften und `pain.001.001.09` für Überweisungen
  und Auszahlungen.
- Die Buchhaltung bekommt PDF/A-3b mit ZUGFeRD, sobald die Pflichtfelder gesetzt sind; sonst bleibt
  das normale PDF.
- Mitglieder sehen ihre Rechnungen, Vorschauen und signierten Mail-Links; die Verwaltung hat Liste,
  Filter, Sammelaktionen, Export und eine optionale Zahlungskontrolle.
- Der Nachtlauf ist auf die Abhängigkeiten abgestimmt und holt am Monatsersten den Vortag nach.
- Stornierte Rechnungen bleiben sichtbar und können mit einer Storno-Gutschrift korrigiert werden;
  hart gelöscht wird nur im Datenreset.
- Fehlende Auszahlungen werden täglich um 04:45 repariert.
- Offene Punkte: CSV-Spalten und Umsatzsteuer sind mit dem Steuerbüro abzustimmen; XRechnung ist
  nicht Ziel; elektronische Adressen und Buyer Reference sind konfigurierbar; die Zahlungskontrolle
  gleicht noch keine Bankauszüge ab; ein fehlgeschlagener Mail-Dispatch wird nicht automatisch
  wiederholt; Mahnwesen ist nur als Status reserviert.
