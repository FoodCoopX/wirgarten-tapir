# Glossary

Domain terms, their names in the code and in the German frontend. Use these names in new or changed code, texts and
documentation.
The current code and frontend may not match these recommendations. Update files you change.

| Code                                | German (frontend)     | Meaning                                                                                                            |
|-------------------------------------|-----------------------|--------------------------------------------------------------------------------------------------------------------|
| contract                            | Doesn't show up       | Anything with regular payments: subscription, solidarity contribution, association membership                      |
| subscription (`Subscription`)       | Vertrag               | A contract tied to a product, with a quantity                                                                      |
| product type (`ProductType`)        | Produktanteil         | A category of products, e.g. Gemüseanteil                                                                          |
| product (`Product`)                 | Anteilsgröße          | A size within a product type, e.g. S-Gemüseanteil                                                                  |
| growing period (`GrowingPeriod`)    | Vertragsperiode       | The period subscriptions start and end in                                                                          |
| coop share (`CoopShareTransaction`) | Genossenschaftsanteil | A share of the cooperative; always `coop_share` in code, never just `share` to avoid confusion with product shares |
| pickup location (`PickupLocation`)  | Abholort              | Where the member picks up deliveries                                                                               |
| solidarity contribution             | Solidarbeitrag        | Voluntary monthly amount on top of or below the subscription prices                                                |
| trial period                        | Probezeit             | Period after a subscription start during which the member can cancel at short notice                               |
| bidding round (`BiddingRound`) | Beitragsrunde | The yearly round in which members submit their contribution bids |
| annual budget to cover (`BiddingRound.target_amount_per_year`) | Zu deckendes Jahresbudget | The total the season's contributions should cover, from the Wirtschaftsplan; the reference for coverage |
| reference value (`BiddingRoundProductPrice.reference_value`) | Richtwert | Orientation amount per share and month, from `ProductPrice.price`; not a fixed price, and the floor for auto-renewed contracts |
| minimum contribution (`BiddingRoundProductPrice.min_amount`) | Mindestbeitrag | Lower bound per share and month; the bid validator compares the bid amount directly with `min_amount` |
| round share size (`BiddingRoundProductPrice.size`) | Anteilsgröße (Äquivalent) | Capacity factor of a share size, read from the contract period's `ProductPrice.size`; it does not enter any price |
| coverage (`coverage_percent`) | Deckung | Reached contributions (bids, auto-renewed contracts at the dynamic non-bidder contribution, membership, delivery) divided by the annual budget to cover |
| utilization (`utilization_percent`) | Auslastung | Allocated shares (bids plus auto-renewed contracts when the round includes them) divided by the available shares |
| solidarity factor (`BiddingRound.locked_bidder_average_factor`, `bidder_average_factor`) | Solidaritätsfaktor | Sum of the bids divided by the sum of the reference values of the bid shares; contract prices are `reference_value × factor` |
| auto-renewed contract (`include_auto_renewed`, `is_auto_renewed`) | Automatisch verlängerte Verträge | Contracts that renew at the start of the growing period without a bid; they pay at least the reference value |

## Spelling and wording of German texts

These rules are binding for every German text we ship: member area, order form, admin pages, emails, error messages,
default texts of the configuration, exports and `docs/admins/`. Existing texts may still differ. Update the texts you
change.

| Use                                                                       | Don't use                                                  |
|---------------------------------------------------------------------------|------------------------------------------------------------|
| Abholort                                                                  | Verteilstation, Verteilort, Abholstation, Station          |
| Genossenschaftsanteil                                                     | Geno-Anteil, Genoanteil, Geschäftsanteil                   |
| Solidarbeitrag                                                            | Solibeitrag, Solidaritätsbeitrag                           |
| Beitragsrunde (the bids stay Gebot, Bietende)                             | Bietrunde, Bieterrunde                                     |
| Produktanteil, Anteilsgröße                                               | Produkttyp, Produkt-Typ, Variante                          |
| Bestellformular                                                           | BestellWizard, Bestell-Wizard                              |
| E-Mail, also in compounds: E-Mail-Adresse, E-Mail-Modul, E-Mail-Kategorie | Email, Mail, Mailmodul                                     |
| Mailingliste                                                              | Mailing-Liste                                              |
| Startdatum, Enddatum, Versanddatum                                        | Start-Datum, End-Datum                                     |
| Wartelisteneintrag, Wartelistenmodus                                      | Warteliste-Eintrag, Warteliste-Modus                       |
| Konfiguration, bearbeiten                                                 | Konfig, editieren                                          |
| selbst                                                                    | selber, selbstständig                                      |
| Betrieb                                                                   | Organisation                                               |

- **Address**: du and dein in lower case, never Sie. "ihr" is fine for the Betrieb as a team.
- **Who helps**: member texts refer to "die Verwaltung", admin texts to "Admins". Write "FoodCoopX" where only we can
  help.
- **Gender**: use the colon (Empfänger:innen, Kontoinhaber:in) or a neutral word (Mitglied, Studierende).
- **Quotation marks**: „so“, not "so" or 'so'.
- **Abbreviations and units**: with a space, as in z. B., d. h., u. a., 0,01 € and 10 %.

Leave these as they are, even if they break a rule:

- Names of email triggers and tokens. Published emails use them, so a new name breaks these emails.
- Column names in export and import files.
- Legal texts, such as the SEPA mandate and the declaration for coop shares ("Geschäftsanteile").
- Words a Betrieb has set itself, such as its own name for the Abholort.
