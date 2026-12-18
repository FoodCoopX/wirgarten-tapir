export const INVOICE_LIST_HELP = {
  invoices:
    "Die Liste zeigt die Rechnungen (RE) mit Nummer, Mitglied, Rechnungsdatum, Versanddatum, Status, Leistungszeitraum, Positionen und Rechnungsbetrag. Jede Position verlinkt auf die Zahlungen, aus denen sie entstanden ist. Hier werden Rechnungen versendet, neu erstellt und storniert. Status: Entwurf = angelegt, aber nicht abgeschlossen; Erstellt = PDF erzeugt, noch nicht versendet; Versendet = Mail an das Mitglied ist raus; Storniert = Beleg ist storniert, die Storno-Gutschrift dokumentiert die Korrektur.",
  credit_notes:
    "Die Liste zeigt die Gutschriften (GU) mit Nummer, Mitglied, Rechnungsdatum, Versanddatum, Status, Leistungszeitraum, Positionen und Gutschriftsbetrag. Eine Gutschrift korrigiert eine Rechnung und verweist auf sie; Gutschriften lassen sich nicht stornieren oder neu erzeugen.",
};

export const STATUS_HELP =
  "Entwurf – der Beleg ist angelegt, aber noch nicht abgeschlossen. Erstellt – das PDF ist erzeugt, aber noch nicht versendet. Versendet – die E-Mail an das Mitglied ist verschickt. Storniert – der Beleg ist storniert; die Storno-Gutschrift dokumentiert die Korrektur.";

export const CONTRACTS_COLUMN_HELP =
  "Zeigt die Verträge hinter den Positionen dieses Belegs: Der Link öffnet die Vertragsliste gefiltert nach Mitglied, Vertragsperiode und Produkttyp. Positionen ohne Produktvertrag (z. B. Genossenschaftsanteile, Vereinsbeiträge oder Gutschriften) haben keinen Link.";

export const INVOICE_ACTION_MODAL_HELP =
  "Löschen entfernt unversendete Belege ohne Gutschrift. Stornieren behält den Beleg und setzt ihn auf „Storniert“; noch nicht exportierte Zahlungen werden gelöscht oder reduziert, bereits exportierte Zahlungen werden als Auszahlung erstattet. „Stornieren und neu erzeugen“ baut den ausgewählten Beleg mit den aktuellen Steuerparametern neu auf, ohne Zahlung oder Auszahlung zu verändern; andere Belege des Mitglieds bleiben unverändert.";

export const INVOICE_ERROR_MESSAGES: Record<string, string> = {
  invoice_sent:
    "Die Rechnung wurde bereits versendet und kann nicht gelöscht werden.",
  invoice_has_credit_note:
    "Für die Rechnung existiert bereits eine Gutschrift.",
  invoice_cancelled: "Die Rechnung ist bereits storniert.",
  invoice_is_credit_note:
    "Gutschriften können nicht storniert oder neu erzeugt werden.",
  invoice_cancellation_credit_note:
    "Eine Storno-Gutschrift kann nicht gelöscht werden.",
  invoice_payment_exported:
    "Die Rechnung enthält bereits exportierte oder bezahlte Zahlungen. Bitte stornieren; dabei wird eine Auszahlung erzeugt.",
  invoice_payment_shared:
    "Die Zahlung ist mit einem weiteren Beleg verknüpft. Bitte den gesamten Zeitraum bearbeiten.",
  invoice_payment_negative_balance:
    "Die Zahlung ist kleiner als der zu stornierende Anteil. Bitte die Zahlung prüfen.",
  invoice_refund_requires_credit_note:
    "Für die Auszahlung ist eine Storno-Gutschrift erforderlich. Bitte die Checkbox aktivieren.",
  invoice_has_no_payments:
    "Die Rechnung hat keine Zahlungen, aus denen sie neu gebaut werden kann.",
  invoice_has_no_rebuildable_items:
    "Mit der aktuellen Konfiguration entstehen keine Positionen.",
  invoice_purpose_conflict:
    "Für die neue Rechnungsart existiert bereits ein Beleg. Bitte den gesamten Zeitraum neu erzeugen lassen.",
  invoice_reissue_ambiguous:
    "Die Positionen würden auf mehrere Rechnungsarten verteilt. Bitte den gesamten Zeitraum neu erzeugen lassen.",
  invoice_reissue_invalid_configuration:
    "Die aktuelle Steuerkonfiguration erlaubt keinen Neuaufbau dieses Belegs.",
};
