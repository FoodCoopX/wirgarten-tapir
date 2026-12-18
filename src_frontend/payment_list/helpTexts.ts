export const PAYMENT_LIST_HELP = {
  payments:
    "Die Liste zeigt die einzelnen Zahlungen, aus denen die Rechnungen gebaut werden: Mitglied, Fälligkeit, Export-Monat, Zeitraum, Zahlungstyp, Verwendungszweck, Rechnungs-/Gutschriftsnummer, Betrag und Status. Die Zahlung ist die Quelle, die Rechnung nur ein Schnappschuss der Positionen zum Erstellungszeitpunkt. Status: Offen = noch nicht an die Bank gemeldet; An Bank gemeldet = Teil eines erstellten Exports; Bezahlt = Einzug erfolgt.",
  payouts:
    "Die Liste zeigt die Auszahlungen von Gutschriften: Mitglied, Fälligkeit, Export-Monat, Zeitraum, Verwendungszweck, Auszahlungsbetrag und Status. Eine Gutschrift wird dem Mitglied als Auszahlung ausgezahlt. Hier lassen sich Gutschriften erstellen, bearbeiten, löschen und als bezahlt markieren. Status: Offen = noch nicht an die Bank gemeldet; An Bank gemeldet = Teil eines erstellten Exports; Bezahlt = Auszahlung als bezahlt markiert.",
};

export const STATUS_HELP =
  "Offen – noch nicht an die Bank gemeldet. An Bank gemeldet – die Zahlung ist Teil eines bereits erstellten Exports (Lastschrift oder Überweisung). Bezahlt – der Einzug ist erfolgt bzw. die Auszahlung wurde als bezahlt markiert.";

export const CONTRACTS_COLUMN_HELP =
  "Zeigt die Verträge, aus denen diese Zahlung entsteht: Der Link öffnet die Vertragsliste gefiltert nach Mitglied, Vertragsperiode und Produkttyp. Bei Auszahlungen von Gutschriften und bei Positionen ohne Produktvertrag steht „–“.";
