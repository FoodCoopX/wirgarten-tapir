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
| reference value (`BiddingRoundProductPrice.reference_value`) | Richtwert | Orientation amount per share and month; not a fixed price, and the floor for auto-renewed contracts |
| minimum contribution (`BiddingRoundProductPrice.min_amount`) | Mindestbeitrag | Lower bound per month for one share of the product's size; the bid validator compares the per-share amount with `min_amount / size` |
| round share size (`BiddingRoundProductPrice.size`) | Anteilsgröße (Äquivalent) | Factor that converts a share size to the simple share; read from the contract period's `ProductPrice.size` and not editable in the round |
| coverage (`coverage_percent`) | Deckung | Reached contributions (bids, auto-renewed contracts at the dynamic non-bidder average, membership, delivery) divided by the annual budget to cover |
| utilization (`utilization_percent`) | Auslastung | Allocated shares (bids plus auto-renewed contracts when the round includes them) divided by the available shares |
| bidder average per share (`bidder_average_per_share_per_month`) | Durchschnittsgebot der Bietenden | Share-weighted average per share and month; exposed explicitly by the public evaluation |
| bidder mean per bidder (`bidder_average_per_month`) | — | Unweighted mean monthly amount per bid; admin payload only |
| auto-renewed contract (`include_auto_renewed`, `is_auto_renewed`) | Automatisch verlängerte Verträge | Contracts that renew at the start of the growing period without a bid; they pay at least the reference value |
