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
| bidding round (`BiddingRound`) | Beitragsrunde (Bietrunde) | The yearly round in which members submit their contribution bids |
| annual budget to cover (`BiddingRound.target_amount_per_year`) | Zu deckendes Jahresbudget | The total the season's contributions should cover, from the Wirtschaftsplan; the reference for coverage |
| reference value (`BiddingRoundProductPrice.reference_value`) | Richtwert | Orientation amount per share and month, from `ProductPrice.price`; not a fixed price, and the floor for auto-renewed contracts |
| minimum contribution (`BiddingRoundProductPrice.min_amount`) | Mindestbeitrag | Lower bound per share and month; the bid validator compares the bid amount directly with `min_amount` |
| round share size (`BiddingRoundProductPrice.size`) | Anteilsgröße (Äquivalent) | Capacity factor of a share size, read from the contract period's `ProductPrice.size`; it does not enter any price |
| coverage (`coverage_percent`) | Deckung | Reached contributions (bids, auto-renewed contracts at the dynamic non-bidder contribution, membership, delivery) divided by the annual budget to cover |
| utilization (`utilization_percent`) | Auslastung | Allocated shares (bids plus auto-renewed contracts when the round includes them) divided by the available shares |
| solidarity factor (`BiddingRound.locked_bidder_average_factor`, `bidder_average_factor`) | Solidaritätsfaktor | Sum of the bids divided by the sum of the reference values of the bid shares; contract prices are `reference_value × factor` |
| auto-renewed contract (`include_auto_renewed`, `is_auto_renewed`) | Automatisch verlängerte Verträge | Contracts that renew at the start of the growing period without a bid; they pay at least the reference value |
