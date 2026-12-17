export const COVERAGE_HELP_TEXT =
  "Wie viel des zu deckenden Jahresbudgets die bisherigen Gebote, automatisch verlängerte Verträge, Mitgliedsbeiträge und Lieferzuschläge bereits erreichen.";

export const FULL_UTILIZATION_COVERAGE_HELP_TEXT =
  "Wie viel des zu deckenden Jahresbudgets erreicht wird, wenn alle verfügbaren Ernteanteile vergeben sind. So ist erkennbar, ob das Jahresbudget bei voller Auslastung gedeckt ist.";

export const UTILIZATION_HELP_TEXT =
  "Wie viele der verfügbaren Ernteanteile schon vergeben wurden; automatisch verlängerte Verträge zählen mit.";

export const PUBLIC_AVERAGE_BID_HELP_TEXT =
  "Das vorläufige Durchschnittsgebot der Bietenden im Verhältnis zum Richtwert. 110 % heißt: Die Bietenden bieten zusammen 10 % mehr als die Richtwerte ihrer Anteile. Nach der Bietrunde wird der Faktor festgesetzt.";

export const ADMIN_AVERAGE_BID_HELP_TEXT =
  "Der Solidaritätsfaktor an der gewählten Position des Reglers: die Summe der Gebote geteilt durch die Summe der Richtwerte der gebotenen Anteile. Beim Festlegen wird er gesperrt und für die Verträge und den Beitrag der Nicht-Bietenden übernommen.";

export const NON_BIDDER_CONTRIBUTION_HELP_TEXT =
  "Der Beitrag je Anteil und Monat für alle, die nicht geboten haben. Er ist so berechnet, dass das zu deckende Jahresbudget bei voller Auslastung erreicht wird; Nicht-Bietende zahlen mindestens den Richtwert ihres Anteils.";

export const REFERENCE_VALUE_HELP_TEXT =
  "Der Richtwert ist der Beitrag je Anteil und Monat, bei dem das Jahresbudget gedeckt ist, wenn jedes Mitglied diesen Preis zahlt. Er dient als Orientierung für dein Gebot und ist kein Festpreis.";

export const MINIMUM_CONTRIBUTION_HELP_TEXT =
  "Der Mindestbeitrag ist die Untergrenze für dein Gebot je Anteil und Monat. Darunter kann kein Gebot abgegeben werden; bei der Gebotsspanne gilt er für Wunsch- und Schmerzgrenze.";

export const REFERENCE_VALUE_TABLE_HELP_TEXT =
  "Der Richtwert ist der Preis der Anteilsgröße aus der gewählten Vertragsperiode. Er wird aus der Produktkonfiguration übernommen, ist hier nicht änderbar und wird beim Festsetzen des Solidaritätsfaktors festgeschrieben. Die Vertragspreise ergeben sich aus Richtwert mal Faktor.";

export const UPDATE_EXISTING_CONTRACTS_HELP_TEXT =
  "Existierende Verträge bekommen den neuen Preis aus Richtwert mal Solidaritätsfaktor gesetzt. Außerdem werden noch nicht existierende automatisch verlängerte Verträge angelegt, auch wenn die Kündigungsfrist der Verträge noch nicht abgelaufen ist.";

export const AUTO_RENEWED_EVALUATION_HELP_TEXT =
  "Automatisch verlängerte Verträge zählen bei Deckung, Auslastung, Finanzierung und Prognose mit. Ist der Schalter aus, rechnet die Auswertung ohne sie. Verträge lassen sich dann nicht erzeugen, weil beim Erzeugen immer auch die automatisch verlängerten Verträge angelegt bzw. aktualisiert werden.";

export const AVERAGE_BID_ROUNDING_HELP_TEXT =
  "Im Feld „Runden auf“ legst du die Rundungsstufe der aus der Bietrunde erzeugten Preise und Beiträge fest. Standard sind 0,50 €, die Stufe ist frei zwischen 0 und 1,00 € wählbar und wird mit Komma eingegeben. Eine leere Eingabe oder 0 bedeutet keine Rundung. Gerundet wird immer aufwärts; die Stufe wirkt auf die Vertragspreise, die Standardpreise und die Beiträge der Nicht-Bietenden. Nach dem Sperren ist die Stufe festgeschrieben.";
