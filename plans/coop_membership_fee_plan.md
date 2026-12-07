# Plan: cooperative membership fee (Genossenschaftsbeitrag)

Source: "Mitgliedsbeitrag Genossenschaft in Tapir – Beschreibung und Varianten (Stand 28.11.2026)", Variante 1, plus Variante 0 as phase 0. Section numbers (3.x, 5.x, E-numbers) refer to that document.
Google Doc: https://docs.google.com/document/d/15U_0MC8pD17fI_1w2aWRgSgfggEKdVmlzlHW4CX9vIk/edit

> **⚠️ Before executing any phase:** check the Google Doc (content, comments, decisions E1–E9) for changes since the last plan update and update this plan first. Last plan update: 2026-12-04, written from a local text export; the doc's last known modification was 2026-12-04 16:19 UTC, which may not be in that export.

One branch, one reviewable commit per phase.

## Progress

- [ ] Phase 0 — Variante 0: "SEPA-Mandat" column in the member CSV export
- [ ] Phase 1 — configuration parameters + price editor
- [ ] Phase 2 — fee obligation model + sync from coop shares
- [ ] Phase 3 — calculation, payments, SEPA export
- [ ] Phase 4 — automatic credits
- [ ] Phase 5 — backend profile + correction, member area
- [ ] Phase 6 — BestellWizard (variant A)
- [ ] Phase 7 — mail tokens, exports, mail segment
- [ ] Phase 8 — import column "Beitrag bezahlt bis"
- [ ] Phase 9 — discuss: last day of the year not billed on cancellation

## Decisions

- **Scope:** all of Variante 1; Variante 0 column first.
- **Obligation is stored**, one row per member and membership period, synced from coop share transactions. Manually corrected dates are never overwritten by the sync.
- **Admin correction changes the fee only**, never the shares (doc comment [d]).
- **BestellWizard:** variant A (checkbox in the "Anteile" step). Variant B (own sub-step) is described as an optional extension.
- **Open Solawi decisions use the FCX proposals**, marked *pending Solawi* where they matter: E2 day-exact, E5 minimum credit parameter defaulting to 0, E6 credit + fee from transfer day, E9 segment included.
- **Doc comments:** [a] is covered by the tokens in 3.8, [b] is the "Monatliche Übersicht eingezogene Zahlungen" export (3.9). [e] invoice tool → follow-up.
- **January 2027 (E7):** no catch-up code. Variante 0 for 2027 + import with "bezahlt bis".
- **Configuration:** plain `TapirParameter`s; the price history is a JSON string parameter with its own editor. Temporary until the config page refactoring.
  - Only annual amounts are stored; the monthly amount is derived.
  - Financial year start is an integer month (1–12), not a date.

## Phase 0 — "SEPA-Mandat" column

- `MemberColumnProvider`: new column `member_sepa_consent` ("SEPA-Mandat"), value = `sepa_consent` date formatted `%d.%m.%Y`, empty if none.
- Test in its own file under `tapir/generic_exports/tests/`.

## Phase 1 — configuration

New parameters, category of the cooperative settings, all `show_only_when` cooperative (and fee enabled, except the switch):

| Key | Type | Notes |
|---|---|---|
| `COOP_MEMBERSHIP_FEE_ENABLED` | `BOOLEAN` | validator: needs at least one price row |
| `COOP_MEMBERSHIP_FEE_PRICES` | `STRING`, `textarea` | JSON, own editor, `WARNING_USE_EDITOR` description |
| `COOP_MEMBERSHIP_FEE_INTERVAL` | `STRING` with options | monthly / quarterly / semiannually / yearly |
| `COOP_FINANCIAL_YEAR_START_MONTH` | `INTEGER` with options 1–12 | general cooperative setting, default 1 |
| `PAYMENT_INTENDED_USE_COOP_MEMBERSHIP_FEE` | `STRING`, `textarea`, `vars_hint` | new token set (year, period, member number…) |
| `COOP_MEMBERSHIP_FEE_CHECKBOX_TEXT` | `STRING`, `textarea` | HTML, BestellWizard |
| `COOP_MEMBERSHIP_FEE_MINIMUM_CREDIT` | `DECIMAL` | E5, default 0, *pending Solawi* |

Payment day: reuses `PAYMENT_DUE_DAY`.

Price history:
- Format: `[{"valid_from": "2027-01-01", "yearly_amount": "24.00"}]`.
- `CoopMembershipFeePriceProvider`: parses into a list of frozen dataclasses (`valid_from: date`, `yearly_amount: Decimal`), `get_yearly_amount(reference_date, cache)`.
- Validator `CoopMembershipFeePriceValidator`:
  - valid JSON, dates parse, `valid_from` is the first of a month, unique dates, amounts ≥ 0 with at most 2 decimals;
  - rows with `valid_from <= today` are unchanged compared to the stored value (reads the current `TapirParameter`; temporary).
- Editor: `src_frontend/configuration/coop_membership_fee_prices/…`, mounted from `configuration_entry.tsx` like the intended-use editors (key passed via `data-*` attribute from `tapir/configuration/views.py`). Table with date + amount, add/remove, past rows read-only, writes the JSON into the hidden textarea.

Interval change:
- Validator rejects a change while fee payments exist for the current contribution year (5.7).

Intended-use editor:
- New `IntendedUseType` "coop_membership_fee" with its tokens, previewed like the others.

## Phase 2 — fee obligation

Model `CoopMembershipFeeObligation` (app `coop`):
- `member` FK, `start_date`, `end_date` (null), `paid_until` (null), `start_date_set_manually`, `end_date_set_manually`.
- Log entries: created, updated (`UpdateModelLogEntry`), deleted.
- `TapirCache` accessor for all obligations by member.
- Added to the `TapirContract` union.

`CoopMembershipFeeObligationSynchronizer.sync_member(member, actor, cache)`:
- Derives membership periods from the member's share transactions: a period starts when the share balance goes from 0 to > 0 and ends when it returns to 0.
  - End date = `valid_at − 1 day` of the transaction that brings the balance to 0, for cancellations and transfers alike. This matches the existing behaviour (`annotate_member_queryset_with_coop_shares_total_value` counts shares with `valid_at <= date`): the member has no shares on `valid_at`.
- Reconciles with stored obligations: creates missing ones, updates dates not set manually, deletes obligations whose period vanished (trial cancellation, rejected entry, 5.1) unless dates were set manually. Re-entry gives a new row (5.1).
- Does nothing if the fee is disabled or the legal status isn't cooperative.
- Called from every share mutation path:
  - `CoopSharePurchaseHandler.buy_cooperative_shares` (BestellWizard, waiting list, backend creation)
  - `transfer_coop_shares` (both members), `cancel_coop_shares`
  - `CoopMembershipCancellationManager.cancel_coop_membership` (trial cancellation)
  - `PendingChangesDecisionManager._delete_revoked_items` (rejected entry)
  - `ShareImporter`
  - member deletion in `coop/views.py` (cascade is enough if FK is `CASCADE`)
- Management command / data migration step: `sync_member` for all members, run once when the fee gets enabled. Triggered from config save when `COOP_MEMBERSHIP_FEE_ENABLED` switches on (see phase 4, config hook).

## Phase 3 — calculation and payments

Contribution periods:
- `CoopMembershipFeePeriodService`: first/last day of the contribution period containing a date, based on `COOP_FINANCIAL_YEAR_START_MONTH` and `COOP_MEMBERSHIP_FEE_INTERVAL` (yearly with start month 1 → 01.01.–31.12.).

Calculation parts (`MonthPaymentBuilderCoopMembershipFee.get_calculation_parts`):
- Billable range of an obligation: `max(start_date, paid_until + 1)` to `end_date`.
- Per month: monthly amount for month index *m* (1–12 in the financial year) = `round(yearly × m / 12) − round(yearly × (m − 1) / 12)`. A full year adds up to exactly the yearly amount (25 € → 2.08 / 2.09 / 2.08 …).
- Partial month: monthly amount × days covered / days in month, rounded to cents. Explanation like "Mai 2027: 2,00 € × 15 von 31 Tagen = 0,97 €".
- Price at the first of the month (prices only change on the 1st, enforced by the validator).

Payment building:
- `MonthPaymentBuilderUtils.build_payment_for_contract_and_member` takes the period (`first_day_of_period`, `last_day_of_period`) instead of `rhythm`; existing callers compute it from the member rhythm, the fee builder from `CoopMembershipFeePeriodService`.
- `MonthPaymentBuilderCoopMembershipFee.build_payments_for_coop_membership_fees`, called from `MonthPaymentBuilder`, `in_trial=False`, `allow_negative_amounts=False`.
- `get_minimum_due_date` for an obligation: `start_date` (first debit after entry, 3.5).
- Payment type `PAYMENT_TYPE_COOP_MEMBERSHIP_FEE` in `tapir/payments/config.py`; label "Genossenschaftsbeitrag" in `PaymentTypeLabelGetter`.

SEPA export (3.5):
- `PaymentExportBuilder.split_payments` separates fee payments. They go into the same monthly "Verträge" CSV/XML file but are not passed through `combine_contract_payments_by_mandate_ref`: one transaction per fee payment, same mandate reference.
- Exclusion periods apply as for contract payments (5.5).
- `PaymentExportIntendedUseBuilder`: fee payments use `PAYMENT_INTENDED_USE_COOP_MEMBERSHIP_FEE` (legacy path: fixed text).

## Phase 4 — credits (3.6)

`CoopMembershipFeeCreditCreator.create_credits_if_necessary(member, actor, cache)`:
- For each contribution period with fee payments: owed (calculation parts) − paid (payments − existing fee credits). If negative and its absolute value ≥ `COOP_MEMBERSHIP_FEE_MINIMUM_CREDIT`, create a `MemberCredit` with `source = PAYMENT_TYPE_COOP_MEMBERSHIP_FEE`, explanation and log entry (`MemberCreditCreator.create_credit_and_log_entry` generalised to accept the fee source).
- Never credits days ≤ `paid_until` (3.10).

Triggers:
- `CoopMembershipFeeObligationSynchronizer` after it changed an obligation (transfer of the whole balance, 5.6).
- Admin correction (phase 5).
- Config save (`ParameterView.form_valid`): when `COOP_MEMBERSHIP_FEE_PRICES` changed, run for all members with obligations (retroactive reduction, 5.7). Same hook runs the initial sync when the fee gets enabled.

## Phase 5 — backend and member area (3.7, 3.8)

- Member profile: card "Genossenschaftsbeitrag" with start, end, paid until, manual flags; edit modal (start, end, paid until) → view sets the `*_set_manually` flags, saves under `transaction.atomic()`, writes the update log entry, runs the credit creator.
- Member area payment overview: fee payments show with label and calculation explanation (check what the existing payment list needs beyond the type label).

## Phase 6 — BestellWizard (3.4), variant A

- Checkbox after the statute/cancellation checkbox, text from `COOP_MEMBERSHIP_FEE_CHECKBOX_TEXT`, shown for every new coop entry incl. "Mitgliedschaft ohne Ernteanteil", not for existing members ordering via the member area. Required when the fee is enabled.
- Endpoint for the first-year amount: entry date from contract start + trial period (same logic as the order fulfiller's `shares_valid_at`), amount = calculation parts until the end of the contribution period.
- Summary: own accordion "Genossenschaftsbeitrag (24,00 € / Jahr)" + line under "Deine Zahlungen"; that section must also render for orders without harvest share.
- Variant B (extension): own sub-step after the shares reusing the same endpoint and checkbox.

## Phase 7 — tokens, exports, segment (3.8, 3.9)

- Mail tokens in `TokenBuilderCoopEntry` (and order confirmation if relevant): yearly amount, start date, first-year amount, interval, payment day.
- "Monatliche Übersicht eingezogene Zahlungen": fee as own source in `MonthlyActualIncomeSegmentProvider`; check `MonthlySalesSegmentProvider` too.
- Member export columns: fee start, fee end.
- Mail segment "beitragspflichtige Mitglieder" (E9, *pending Solawi*).

## Phase 8 — import (3.10)

- Share import file gets a column "Beitrag bezahlt bis"; `ShareImporter` runs the sync and sets `paid_until` on the resulting obligation (not marked as manual).
- Members leaving by 31.12.2026 get an obligation ending before the import's first billable day → nothing billed.

## Phase 9 — discuss: last day of the year not billed on cancellation

To be discussed before any change; no action decided yet.

- Cancellations are entered with `valid_at` = 31.12. With the end-date rule from phase 2, the fee ends on 30.12., so 31.12. is never billed for leaving members (about 0.06 € at 24 €/year).
- Same for death and exclusion (5.3, 5.4), which are also entered as 31.12.

## Resolved review points

- **End date:** follows the existing share behaviour, see phase 2.
- **Contract start moved by admin (3.4):** no code path moves share `valid_at` when a subscription start changes; the fee follows the shares only. Accepted.
- **Validator reading the stored value** for the "past rows unchanged" rule: accepted as a shortcut until the config refactoring.
- **Interval change block** (no change while the current contribution year has fee payments): accepted.

## Follow-ups

- Invoice tool (#1327, doc comment [e]): how the fee appears in invoices and its VAT status, with Eike once both exist.
