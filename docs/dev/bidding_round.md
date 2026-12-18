# Bidding round (Beitragsrunde)

The bidding round lets existing members submit a monthly contribution for a harvest share. When the
round ends, the operator confirms the bids, locks an average bid and creates the matching
subscriptions. Everything sits behind `BIDDING_ROUND_ENABLED`: while it is off, the member pages and
the member-facing endpoints answer 404 and no bids can be submitted.

German is the language of everything a member or an administrator sees (templates, parameters,
mails, frontend strings). Code, comments and this document are English, like the rest of the
repository.

## Overview

The feature has four moving parts: the member wizard writes bids, the live evaluation reads them,
the admin tools confirm and lock them, and contract creation turns them into subscriptions and
solidarity contributions. The round is the only place where the annual budget to cover, the bid
levels and the non-bidder rule meet.

```mermaid
flowchart LR
    bid["Bid<br/>product, 1–5 shares,<br/>1–3 amounts"] --> stats["BiddingRoundStatsService"]
    stats --> public["public_results<br/>live aggregates"]
    stats --> admin["results<br/>financing, pickup fill,<br/>all members, contracts"]
```

```mermaid
flowchart LR
    confirm["confirm_bids"] --> lock["lock_average_bid"] --> create["create_contracts"]
    create --> subscription["Subscription<br/>bidding-round price"]
    create --> contribution["SolidarityContribution<br/>bid – contract price"]
    create --> effect["BiddingRoundMemberEffect<br/>pre-state and post-state"]
    rollback["rollback_members"] --> effect
    rollback --> audit["BiddingRoundMemberRollbackLogEntry"]
```

The evaluation only reads bids and stored contracts; the stored effects are written by the admin
actions and replayed by the rollback.

## Terminology

| UI (German) | Code | Meaning |
|---|---|---|
| Beitragsrunde (Bietrunde) | `BiddingRound` | The yearly round in which members submit their contribution bids. |
| Zu deckendes Jahresbudget | `target_amount_per_year` | The total the season's contributions should cover, derived from the Wirtschaftsplan. It is the reference for coverage, not `reference_value * shares`. |
| Richtwert | `reference_value` | Orientation amount per share and month, taken from `ProductPrice.price` of the contract period. Bids, minimum amounts and prices apply per share of the product; `size` does not enter the price. Read-only in the admin form; live until the average bid is locked, then frozen. See ADR 0001 E16/E17. |
| Mindestbeitrag | `min_amount` | Lower bound per share and month. The bid validator compares the bid amount directly with `min_amount`; it may not exceed the reference value. |
| Anteilsgröße (Äquivalent) | `size` | Factor that converts a share size to simple shares for the capacity and utilization math. Taken from `ProductPrice.size` of the contract period; not editable in the round. Only the product price, not the size, is locked while a round is active. |
| Deckung | `coverage_percent` | Reached contributions divided by the annual budget to cover. |
| Auslastung | `utilization_percent` | Allocated shares (bids plus auto-renewed contracts when the round includes them) divided by the available shares. |
| Solidaritätsfaktor | `bidder_average_factor` | Sum of the bids divided by the sum of the reference values of the bid shares; four decimal places. Contract price = `reference_value × factor`. |
| Durchschnittsgebot der Bietenden | `bidder_average_per_month` | Monthly amount per bid, derived from the factor; admin payload only. |
| Automatisch verlängerte Verträge | `include_auto_renewed`, `is_auto_renewed` | Contracts that renew at the start of the growing period without a bid; they pay at least the reference value, or `reference_value × factor` when the factor is above 1. |

The member-facing texts can use "Bietrunde" freely. Fixed UI labels use "Beitragsrunde" because the
parameter keys and code use that term.

## Where the code lives

| Piece | Path |
|---|---|
| Models, status/procedure constants, share limits | `tapir/bidding_round/models.py`, `tapir/bidding_round/config.py` |
| Round lifecycle and bid persistence | `tapir/bidding_round/services/bidding_round_service.py` |
| Bid input and validation | `tapir/bidding_round/services/bid_input.py`, `tapir/bidding_round/services/bid_validator.py` |
| Evaluation, financing projection, results table | `tapir/bidding_round/services/bidding_round_stats_service.py` |
| Public data, pickup location and admin serialization | `tapir/bidding_round/services/bidding_round_view_service.py` |
| Contract rows for the evaluation | `tapir/bidding_round/services/bidding_round_contract_row_service.py` |
| Contract creation and member-level rollback | `tapir/bidding_round/services/contract_creator.py`, `tapir/bidding_round/services/round_member_effect_service.py` |
| Non-bidder floor and auto-renewed contracts | `tapir/bidding_round/services/non_bidder_contribution_service.py` |
| Mails and tokens | `tapir/bidding_round/services/bidding_round_mail_token_builder.py`, `tapir/wirgarten/mail_events.py` |
| Pages, API, admin actions | `tapir/bidding_round/views.py`, `urls.py` |
| Member wizard | `src_frontend/bidding_round/**` |
| Admin evaluation | `src_frontend/bidding_round_results/**` |
| Admin configuration | `src_frontend/bidding_round_config/**` |
| Demo data | `tapir/utils/services/test_data_generation/bidding_round_generator.py` |
| Tests | `tapir/bidding_round/tests/**`, `tapir/utils/tests/services/test_data_generation/test_bidding_round_generator.py` |

## Feature flags

The flags and their German descriptions live in
`tapir/wirgarten/parameter_definitions/parameter_definitions_bidding_round.py`.
`BIDDING_ROUND_ENABLED` is the master switch and gates everything: while it is off, every page and
endpoint answers `404` (`BiddingRoundFeatureFlagMixin`). The remaining switches only add or remove a
wizard step or a control; they never gate the API and never invalidate an existing bid.

## Texts

Member-facing texts are parameters in the `Beitragsrunde` category;
`BiddingRoundViewService.build_texts` maps them to `RoundTexts`, and the frontend gets them through
`public_data` instead of hardcoding organization-specific wording.

The round has these text groups:

- intro, ended and login texts, the live status title, status explanation and the
  change-before-bid hint;
- price note (brutto/netto), pickup location hint, delivery charge and membership labels;
- bid labels, reference value label/hint, minimum contribution hint/error, level labels, units;
- summary title, privacy title, submit and edit labels, confirmation, success and error texts.

`BIDDING_ROUND_BID_MIN_AMOUNT_HINT` and `BIDDING_ROUND_BID_REFERENCE_VALUE_HINT` are short
explanatory texts below the values; the bid form renders the amounts separately.
`BIDDING_ROUND_BID_MIN_AMOUNT_ERROR` supports `{min_amount}`.

## Data model

The models, their fields and the generated ER and class diagrams are in
[data_model/bidding_round.md](data_model/bidding_round.md). That page is generated with
`python manage.py mermaid_model_diagrams`; do not edit it by hand.

The round-specific invariants:

- `BiddingRoundProductPrice` is unique per round and product. `reference_value` (Richtwert) is
  derived from `ProductPrice.price` of the growing period while the round is open and frozen when
  the average bid is locked; `min_amount` stays manual and is bounded by `reference_value`. The
  round's `size` comes from `ProductPrice.size`, is not editable and only feeds the capacity and
  utilization math, never a price.
- `Bid` is unique per round and member. The share count is 1–5 and enforced by the validators; the
  amounts are `amount_1..3` (the bid range uses `amount_1` = green and `amount_2` = red). A bid
  stores no pickup location: evaluation, CSV export, mails and contract creation read the member's
  location at the contract start date through `MemberPickupLocationGetter`.
- `BiddingRoundCreatedSubscription` links the created `Subscription` to the round;
  `monthly_price_per_share` freezes the price the round gave the contract, `is_bidder_contract`
  separates bidder from auto-renewed contracts and `was_reused`/`original_quantity` describe a
  reused subscription.
- `BiddingRoundMemberEffect` holds the serialized pre-state and post-state per member and round,
  `BiddingRoundMemberRollbackLogEntry` is its rollback audit entry, and `OrderFeedback`
  (`wirgarten`) stores the optional member feedback.

## Lifecycle

`BiddingRoundService` owns the transitions:

`CONFIGURATION` → `ACTIVE` (`start_round`, at most one active round) → `CLOSED` (`close_round`).
`reopen_round` and `delete_round` are blocked while any member effect is applied, i.e. after
contracts have been created.

Validation and persistence are split: `BiddingRoundValidator` checks creation, prices and
configuration changes, `BiddingRoundConfigService.update_round_config` applies a **full** payload
(`name`, `start_at`, `end_at`, `product_type_id`, `bidding_procedure`, `bid_levels`,
`target_amount_per_year`, `prices`), and `BiddingRoundService` owns creation, lifecycle and bid
writes. `growing_period_id` and `product_type_id` are required on create; there is no fallback to
the only product type with capacity. The bid quantity range is enforced by `BidSubmitSerializer`
and `BidValidator`, `amount_1` is required on a member bid, and `quantity` defaults to 1. There is
no database check constraint for the range. `start_at`, `target_amount_per_year` and `prices` stay
optional on create: the round starts in `configuration`, and `start_round` enforces the target
amount and at least one price with a size.

```mermaid
stateDiagram-v2
    [*] --> CONFIGURATION
    CONFIGURATION --> ACTIVE: start (target required, no other active round)
    ACTIVE --> CLOSED: close
    CLOSED --> ACTIVE: reopen (no applied contracts)
    CONFIGURATION --> [*]: delete
    CLOSED --> [*]: delete (no contracts created)
```

Admin order after the round: **confirm bids** → **lock the average bid** → **create contracts**.
CSV export, manual bids and the results table are available before the contracts are created.

## Member journey

**Only logged-in existing members bid during the round.** New members are created before or after the
round through the regular order wizard, never during the round. There is no registration and no
waiting-list path inside the bidding round.

1. Open `/bidding_rounds/` (login first if needed).
2. Intro with the live interim status, skippable with `?skip_intro=1` for logged-in members.
3. Product choice as a carousel with product images and the reference value per share. With
   `BIDDING_ROUND_BID_CAROUSEL_ENABLED` off, the current or first variant is shown statically.
4. Choose the number of shares. With `BIDDING_ROUND_BID_SHARES_ENABLED` off, the controls are hidden
   and the current quantity (or 1) is used.
5. Bid: one amount (`SIMPLE`, 1–3 levels) or the Gebotsspanne (`BID_RANGE`, wish and pain amount).
   Switching the share variant scales the entered amount by the ratio of the reference values.
6. Read-only pickup location with its yearly delivery charge.
7. Optional SEPA step: account owner, IBAN and payment rhythm, prefilled from the member; the
   mandate must be confirmed again.
8. Privacy step with the withdrawal notice, the contract principles and the privacy consent; all
   three are required.
9. Optional feedback step.
10. Final "Dein Gebot" summary with accordions.
11. Confirmation.
12. Mail (`BIDDING_ROUND_BID_RECEIVED` or `_UPDATED`) on save.

```mermaid
flowchart TD
    VISIT["Open /bidding_rounds/"] --> FLAG{"BIDDING_ROUND_ENABLED?"}
    FLAG -- No --> D404["404"]
    FLAG -- Yes --> URL{"BIDDING_ROUND_URL_ENABLED?"}
    URL -- "No, anonymous" --> REDIRECT["Redirect to Keycloak with next"]
    URL -- "No, authenticated" --> OPEN{"Round ACTIVE within start_at/end_at?"}
    URL -- Yes --> OPEN
    OPEN -- No --> ENDED["Intro with the ended text"]
    OPEN -- Yes --> MEMBER{"Logged in as member?"}
    MEMBER -- No --> LOGIN["Intro, public status if enabled, login button"]
    MEMBER -- Yes --> JOURNEY["Intro -> product -> bid -> optional SEPA -> privacy -> optional feedback -> summary -> confirmation"]
```

## Bidding

- `BidValidator` validates round openness and the time window, product/round consistency, the number
  of levels, ascending amounts and the minimum amount. Amounts are parsed defensively (finite,
  non-negative).
- `SIMPLE` requires exactly `bid_levels` (1–3) ascending amounts. `BID_RANGE` (Gebotsspanne) uses
  exactly two amounts (`amount_1` = green/wish, `amount_2` = red/pain threshold); both are required,
  `amount_3` must be empty, and the amounts must be ascending.
- One bid per member and round; saving again updates the same row, so the last write wins. Two
  simultaneous first submits are covered by the unique constraint on `(round, member)`; the lookup is
  retried on that error. The validator and `BiddingRoundService.save_bid` share a typed `BidInput`
  instead of passing a dict around, so a management command validates exactly like the API.
- A bid needs a price row of the round for its product; the wizard only offers products that have
  one.
- The bid does not store a pickup location. Statistics, CSV export, mails and contract creation use
  the member's location at the round's contract start date (`MemberPickupLocationGetter`). There is
  no pickup location selection or change in the bidding round or the admin bid dialog; the UI links
  to the member area instead.
- Bids can no longer be created, changed or deleted once the average bid is locked. Admin edits
  and deletes are additionally blocked for a member whose effect is applied; unlocking requires
  rolling back all effects first.

## Checkout: SEPA, Datenschutz, Feedback, Zusammenfassung

After the bid the wizard runs: optional SEPA, privacy, optional feedback, the final "Dein Gebot"
summary and the confirmation.

- **SEPA** (`BIDDING_ROUND_SEPA_ENABLED`, default on): account owner, IBAN and payment rhythm are
  prefilled from the member, the mandate checkbox always starts unchecked. The step needs an account
  owner, a valid IBAN and the confirmed mandate; submitting updates the member's account data, sets
  `sepa_consent` and takes the payment rhythm from the round's contract start date.
- **Privacy**: three required checkboxes — Widerruf, Vertragsgrundsätze (hidden while its text
  parameter is empty) and Datenschutz. The bid carries `cancellation_policy_read`,
  `contract_accepted` and `privacy_consent`; submitting stores the withdrawal and privacy consent on
  the member and only validates the contract flag. Service calls and demo data may submit without
  them.
- **Feedback** (`BIDDING_ROUND_FEEDBACK_ENABLED`, default on): reuses the order wizard's feedback
  step; a non-empty text is stored as an `OrderFeedback` on the member.
- **Summary** ("Dein Gebot"): accordions for the product (shares, bid levels, pickup location,
  "Gebot anpassen"), the association membership (only when it applies) and "Deine Zahlungen"
  (monthly and yearly bid, membership, delivery charge). No privacy block, no shopping cart.

Labels and titles are parameters in the `Beitragsrunde` category; the parameter import leaves stored
values untouched.

## Evaluation

`BiddingRoundStatsService` computes the evaluation; `RoundResultsView` serves the admin page and
`PublicResultsView` only the aggregates for the live card.

- **Position**: the bid range maps level 1 → 0 (green) and level 2 → 100 (red), simple rounds keep
  1/2/3 → 0/50/100, and amounts interpolate linearly between the anchors. `bid_range_position`
  selects the position behind the displayed effective amounts; a locked average bid fixes the
  default position for evaluation, mails and contract creation.
- **Live snapshot, not a projection**: for an unlocked round the public card uses the midpoint of
  each bidder's lowest and highest amount (`(min + max) / 2 × quantity × 12`) plus membership,
  delivery charge and auto-renewed shares at the reference value. It stays at position 50 and does
  not auto-jump to 100 %; a locked round uses the locked position and the locked factor.
- **Solidarity factor**: `bidder_average_factor` is the sum of the bid midpoints divided by the sum
  of the reference values of the bid shares, quantized to four decimal places.
- **Reached per year**: the bid amounts at the position plus the reference contribution of
  auto-renewed members while `include_auto_renewed` is on.
- **Without bids**: the bidder average falls back to the reference value (the base product,
  otherwise the first priced product by name); locking and contract creation use it without
  surcharge or rounding, so the public card and the admin evaluation show the Richtwert.
- **Coverage** = reached ÷ target, green at ≥ 100 %, yellow at ≥ 90 %, red below. **Utilization**
  counts bids plus auto-renewed shares when the round includes them. The admin payload also carries
  the unweighted mean per bidder (`bidder_average_per_month`); the public card only the aggregates.
- **Recommended level**: level 2 (red) for the bid range, otherwise the first level reaching 90 %
  coverage. **Projection per level**: reached amount, coverage and bidder average for green/red
  (bid range) or green/yellow/red (simple rounds). The admin slider starts at the smallest position
  whose coverage reaches 100 % (a manual movement stays; "Ziel decken" resets it) and stops at 100
  with a warning if the target is not covered even at red.
- **Non-bidder factor**: `max(1, factor)` is always the floor.
- **Extra positions**: the association membership (while the waiver parameter is off) and the yearly
  delivery charge of the bidders' pickup locations, listed separately.
- **Filter and sort** (`filter`: `active_in_contract_period` (default), `all`, `has_bid`, `no_bid`,
  `auto_renewed`; `sort`: `name`, `date`) apply to the members table before it is serialized; the
  separate `bids` list stays complete.
- **Performance**: the endpoint caches bid items, product sizes, auto-renewed contributions, extra
  positions and pickup capacity in the request cache and serializes each bid once for the members
  table.

## Non-bidders and membership fees

- Auto-renewed members (contract renews automatically, no bid) are included with their reference
  value when the round's `include_auto_renewed` is on.
- `NonBidderContributionService` applies the floor per share: non-bidders pay
  `reference_value × max(1, factor)`, i.e. at least the reference value. Existing higher
  contributions are never lowered. The floor is always active; there is no parameter.
- The floor is what contract creation writes; the financing projection on the evaluation page is a
  **what-if** model with an annual-budget-covered average and does not change contract prices.
- The floor runs for auto-renewed members when contracts are created and for latecomers when they
  join through the order wizard (only when exactly one closed round exists for their period).
- The parameter `wirgarten.associations.membership_fee_waived_with_products`
  ("Vereinsbeiträge mit Produkten verrechnen") waives the association membership fee for members
  with at least one product contract. It is a rule of the payment generation
  (`MonthPaymentBuilderAssociationMembership`), not of the bidding round. Trial subscriptions count;
  a single overlapping day waives the whole rhythm period.
- In the bidding round the membership extra position in the evaluation and the membership row in
  the final summary are omitted while the parameter is on. Every bid produces a product contract,
  so no bidder pays the membership fee. The order wizard still displays the membership price: the
  waiver is a billing rule, not a price shown to the member.

## Contracts and rollback

Contract creation requires: round `CLOSED`, **average bid locked**, **all selected bids confirmed**,
the round's **`update_existing_contracts` confirmation**, **`include_auto_renewed` on** and no other
round of the same growing period with contracts. Locking is only allowed for a `CLOSED` round.

- Selection: `bid_ids` limits the bids and `auto_renewed_member_ids` limits which auto-renewed
  members are materialised; the auto-renewed part always runs once the round confirmation is set,
  there is no per-run flag. `bid_level` selects the position for an unlocked round.
- Per bid a `Subscription` with `price_mode = bidding_round_bid` is created. Its price is
  `reference_value × factor`, multiplied by the quantity, so the difference to the individual bid
  becomes a `SolidarityContribution`, positive or negative. Contract lists and payments resolve the
  price through `BiddingRoundSubscriptionPriceService`.
- Existing non-cancelled subscriptions for the same member, product and period are reused with the
  bid's quantity. The member's contracts of the round's other share sizes are replaced through the
  order wizard's `cancel_or_delete_subscriptions`: the automatic renewal runs independently of the
  round, so a bid on another size would otherwise leave two contracts, only one of them priced from
  the round. A contract of another size that has already started is not replaced; the bid is
  reported as an error and nothing is written for that member.
- Every write for a member runs inside a `BiddingRoundMemberEffect`: it freezes the member's
  subscriptions, solidarity contributions, contribution log links and mandate references before the
  mutation, stores the resulting state and is unique per round and member. A no-op writes no effect.
  The auto-renewed subscriptions are materialised together with their non-bidder floor, one effect
  per member.
- `contracts_created_at` is set on the first successful creation and cleared when no applied effect
  remains; applied members are skipped on re-runs. A rollback brings a replaced contract back with
  its original id and removes the contract the bid created.
- `POST .../check_contracts` returns the reasons a selected bid cannot become a contract without
  writing anything: one entry per unconfirmed bid and a single entry on the first selected bid when
  the shares or pickup location capacity is exceeded. Saving a bid does not check capacity.
- `POST .../rollback_members` with `member_ids` or `all` replays the recorded pre-state: created
  subscriptions and contributions are deleted, changed rows restored, log links relinked, orphan
  mandate references removed and an audit entry written. Divergences are refused with
  `409 diverged` unless `force` and a reason are given, cross-round dependencies with
  `409 cross_round`, rounds without recorded effects with `409 untracked`. A repeated call returns
  `skipped`.

## Price provenance

For a contract that a round created, the round result is the price by design. `ProductPrice` has no
notion of "this contract's price came from round X", so reading the price from it would silently
move contracts that are already fixed when the catalog is edited later.

- `Subscription.price_mode` names the source: `standard`, `custom`, `free`, `bidding_round_bid` and
  `bidding_round_auto_renewed`. Only the bidding round writes the two bidding-round modes; the price
  form disables them.
- `BiddingRoundCreatedSubscription.monthly_price_per_share` freezes the per-share amount the round
  gave the contract. Bidder contracts freeze `reference_value × locked factor`; auto-renewed
  contracts freeze `reference_value × max(1, locked factor)`. The reference value itself is read
  from `ProductPrice.price` until the average bid is locked and stored as a snapshot at the lock, so
  "Preise der Anteilsgrößen aus der Vertragsperiode angleichen" cannot move it afterwards (ADR 0001
  E16/E17).
  `BiddingRoundSubscriptionPriceService` multiplies the frozen value by the quantity, and
  `price_override` keeps priority, including `0`.
- Lists and exports that annotate instead of calling the calculator get the same price:
  `SubscriptionPriceProvider.register_annotation` lets the feature add its queryset annotation and
  the `When` for the monthly price, so the member list and the contract list show the round price
  even before the standard prices are aligned.
- `ProductPrice` stays a projection. "Preise der Anteilsgrößen aus der Vertragsperiode angleichen"
  writes `reference_value × locked factor` into the catalog so every path that reads `ProductPrice`
  agrees again, including later joiners in the same season. It is a convenience, not the source of
  truth.

## Admin configuration

A round belongs to one product type of its growing period. The "Neue Beitragsrunde" modal offers the
product types that are connected to the selected period: a `ProductCapacity` row must exist for the
period. Its capacity value does not filter the list, so a type that is connected but not planned yet
(capacity `0`, the default when connecting a type in the product configuration) is selectable; the
evaluation then reports `0` available shares. Types without a `ProductCapacity` row are not offered
and the modal links to the product configuration of the period instead.

The form shows the period reference value read-only. It is the period's product price and is frozen
at the average lock. The size comes from `ProductPrice.size` of the period, is no longer editable in
the round and only feeds the capacity math. Product types
with a `custom` delivery cycle are not offered and are rejected by the validator, because their
catalog price is per delivery and not monthly.

`ExtendedProductView` (`tapir/subscriptions/views/other.py`) accepts an optional
`growing_period_id`, returns `price_locked` and the product price of that period, and rejects a
price change while `BiddingRoundProductPriceLockService` finds an active round for the product type
and period. The lock covers the price because the reference value is `ProductPrice.price`; the size
may change during a round. The admin product modal warns and disables the price field.

## Admin tools

- **Confirm bids**: single or all, sets `admin_confirmed`.
- **Lock average bid**: position (0–100), surcharge percent, surcharge on bids and/or on the average,
  plus an `average_bid_rounding` step from 0 to 1 € (0 = no rounding). The evaluation form exposes
  this as a single `Runden auf` field (German comma, default 0.50; empty or 0 = no rounding). Locking
  freezes the position, the surcharge and the factor (four decimal places) and stores the step in
  `locked_average_bid_rounding`; unlocking resets them. Without bids the factor is locked as `1`.
  Unlocking is blocked while any member effect is applied. `PriceRoundingService.round_up` is the
  shared ceiling helper for the prices and contributions derived from the factor.
- **Align share-size prices**: writes `round_up(reference_value × locked factor,
  locked_average_bid_rounding)` as the next `ProductPrice.price` of every product; `ProductPrice.size`
  stays untouched. The contracts modal shows `reference_value × factor` per product. Requires a
  locked factor and refuses an ended contract period. `are_standard_prices_aligned` compares the
  current `ProductPrice` at the next price-change date with that rounded target; contract creation
  raises until it returns `True`.
- **Contract prices**: the frozen contract prices, the positive non-bidder floor and the positive
  solidarity contributions are rounded up to `locked_average_bid_rounding`; negative contributions
  stay at exact cents. Without bids the reference value is used unchanged.
- **Results response**: exposes `locked_average_bid_rounding`, `update_existing_contracts` and
  `standard_prices_aligned` so the evaluation page can initialise the `Runden auf` field, show the
  round confirmation and gate contract creation. The bids table renders the effective monthly value
  (and the yearly value derived from it) with the same step.
- **Contract list**: filters by `price_mode`, for example `bidding_round_bid` or
  `bidding_round_auto_renewed`; the product-type filter label is "Produktanteil".
- **Manual bids**: create, edit and delete bids for members, flagged through the `entered_by_admin`
  checkbox; the dialog carries the share count but no pickup-location override. Members without a
  bid are offered in a dropdown. Changes are blocked while the average bid is locked and for
  members whose effect is applied; after a rollback and an unlock the bid is editable again.
  `admin_confirmed` is set through "Alle bestätigen" / the confirm action and shown read-only as a
  checkmark; changing items without confirming them resets it.
- **Check contracts**: reports unconfirmed bids and, once per selection, a capacity overflow
  without writing anything. Applied members are skipped.
- **Rollback**: per contract "Zurücknehmen" or "Alle zurücknehmen", with a reason field, a force
  option for divergences and a conflict table for cross-round dependencies.
- **CSV export**: member, e-mail, product type, product, shares, effective amount, monthly amount,
  yearly amount, confirmation, pickup location (UTF-8 BOM, `;` separator).
- **Members without a bid**: members with a non-cancelled subscription in the round's period and no
  bid.

## Mails

The transactional triggers `BIDDING_ROUND_BID_RECEIVED` and `BIDDING_ROUND_BID_UPDATED` are
registered with their MJML drafts and these tokens:

| Token | Content |
|---|---|
| Rundenname | Round name |
| Gebotsliste | Product type, product, shares, monthly and yearly amount per item |
| Gesamtbetrag pro Jahr | Effective yearly total including shares |
| Abholort | Pickup location name |
| Link zur Beitragsrunde | Absolute URL (`SITE_URL` + route) |
| Enddatum der Beitragsrunde | Round end date |

`populate` creates a released default email configuration for every required trigger.

## Demo data

`populate --reset_all VIERLANDE` creates four rounds for the next growing period:

- an **active** simple round with one amount,
- a **closed** bid range round with two amounts,
- a **closed** bid range round without bids,
- a **closed** simple round with three levels.

The member split follows the automatic renewal setting: with automatic renewal on, about 60 % bid,
30 % keep renewing automatically and 10 % are cancelled; without automatic renewal, about 90 % bid
and 10 % are cancelled. Bidders use their existing product, size and quantity, and never bid below
the product's minimum amount. The bids are fixed multiples of the reference amount per share: the
bid range takes `0.9` (green) and `1.1` (red), the simple round with three levels takes
`0.9/1.0/1.1` and the active round uses the reference amount itself (`1.0`). With the fixed
contributions from delivery charges, membership fees and auto-renewed reference values, the bid
range reaches about 82 % (green) and 100 % (red), so its middle position is 91 %, and the simple
round with three levels reaches 82/91/100 %. Vierlande keeps the fixed target amount; other
organisations derive it from the reference bids plus the fixed contributions.

The VIERLANDE profile enables `ASSOCIATIONS_MEMBERSHIP_FEE_WAIVED_WITH_PRODUCTS`; the payment
history built at the end of `populate` therefore contains no membership payments for members with
products.

## Working with the bidding round

```bash
make manage ARGS="parameter_definitions"          # import new/changed parameters
make manage ARGS="populate --reset_all VIERLANDE" # demo profile with bidding rounds
make test-app APP=bidding_round                   # app tests
make test-fast                                    # full suite
```

The UI is served through `django_vite`; after a frontend change run `make frontend-build`.

## Testing

The app suite covers the lifecycle, validation, evaluation, contract creation, rollback, mails and
the API gates:

```bash
make test-app APP=bidding_round
make test-app APP=utils        # demo data / Vierlande profile
make test-fast
make test-migrations
```

The browser path is manual: `populate --reset_all VIERLANDE`, open `/bidding_rounds/`, bid with and
without the share/carousel switches, then inspect the admin evaluation and create/rollback contracts.

## Deliberate omissions

- No registration or participation of new members during the round.
- No pickup location change inside the bidding round. Contract creation refuses a round whose bids
  and auto-renewals exceed the share or pickup location capacity; `check_contracts` reports
  unconfirmed bids and that overflow.
- Bidding-round contracts are priced from the round via `Subscription.price_mode`; the price modal
  disables the bidding-round modes and no manual override is offered for them.
- The frontend uses German string literals without gettext.
- Bids must be greater than 0 €; the validator rejects 0 and negative amounts.
- Privacy policy, withdrawal notice and (when configured) the contract principles are enforced in
  `BiddingRoundService.save_bid` via `enforce_consents=True`, not only in the view. A SEPA consent
  requires an IBAN.
- The feedback step reuses the order wizard's step 13 title and text; there is no separate
  bidding-round feedback text parameter.
- No snapshot of the old kind; rollback replays the member effect ledger (see above).
- No invoice integration in this repository; the membership waiver is a payment rule.

## Open points

| Topic | State |
|---|---|
| Pickup location change with capacity check | intentionally out of scope |
| per-bid capacity check at bid time | the check runs when contracts are created |
| Second bidding procedure / price override | open for a later layer |
| Frontend localization | German literals only |
| Invoice / credit note integration | separate repository / PR |
| Contract deletion after a successful creation | replaced by `rollback_members` |
| Auto-renewed contracts materialised outside the round | not counted in `auto_shares` / pickup location demand of the evaluation (`get_auto_renewed_subscriptions`); known limitation, the round sees only the contracts it created |
