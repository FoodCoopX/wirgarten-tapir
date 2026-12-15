# Considerations: association memberships and deposits in confirm/revoke

Follow-up to `plans/contract_updates_refactoring_plan.md` (step 8). Not a plan yet: input for writing one.

Today `AssociationMembership` and `AssociationDepositTransaction` have no admin confirmation, don't appear in the "Zeichnungen und Kündigungen" card, and stay in place when a member's order is revoked.

## Estimated size
A mid-sized follow-up: ~4–6 steps, ~25–35 files including tests. The confirm/revoke design (per-member selection, fingerprint, `MemberPendingChanges`, `PendingChangesDecisionManager`) is reused; no API redesign. Most effort and risk is in the open questions.

## What it takes
- **Models + migrations**
  - `AdminConfirmableMixin` on `AssociationMembership` and `AssociationDepositTransaction`; `cancellation_admin_confirmed` on memberships if cancellations need confirmation.
  - Data migration marking existing rows as confirmed (otherwise all old memberships show up in the card).
  - Deposits: only `Type.SUBSCRIPTION` is relevant; `IMPORT`, `IMPORT_OUTSTANDING`, `REPAYMENT`, `CORRECTION` are created confirmed.
- **Creation paths** (set `admin_confirmed` or leave it null)

  | Path | Where | `admin_confirmed` |
  |---|---|---|
  | Admin membership | `tapir/associations/views.py:269`, `:404` | set |
  | Admin deposit | `tapir/associations/deposit_views.py:94` | set |
  | BestellWizard | `tapir/bestell_wizard/services/bestell_wizard_order_fulfiller.py:160`, `:367` | null |
  | Waiting-list confirmation | `tapir/waiting_list/services/waiting_list_entry_confirmation_applier.py:159` | null |
  | Importers, test-data generators | `tapir/utils/services/member_importer.py`, `association_deposit_importer.py`, `test_data_generation/*` | set |

- **Membership change:** `AssociationMembershipChangeHandler.start_membership` deletes future memberships (`AssociationMembershipDeletedLogEntry`) and cuts the running one (`end_date`, `cancellation_ts`). Same pattern as a subscription contract change → per-kind handling like creations / cancellations / deletions.
- **Provider + fingerprint:** 2–4 more lists in `MemberPendingChanges`; more parts in `build_fingerprint` and in the UNION of `get_number_of_members_with_pending_changes`.
- **Validator** (`validate_revocable`): pending membership cancellation/deletion blocks revoke; started membership (`start_date`) or deposit (`valid_at`) blocks revoke.
- **Auto-confirmation:** both kinds through `get_objects_to_confirm`, like solidarity contributions.
- **Confirm:** one more `.update()` per kind in `PendingChangesDecisionManager._mark_as_confirmed`.
- **Revoke:** delete membership and deposit, plus the deposit's open payments from `AssociationDepositPaymentCreator`; log entries; decide whether the waiting-list entry carries the association membership.
- **Mails:** membership/deposit tokens in `ORDER_CONFIRMED_BY_ADMIN` and `ORDER_REVOKED` (`ASSOCIATION_DEPOSIT_MAIL_TOKENS` exists); update drafts; release note that existing templates need the tokens by hand.
- **Frontend:** display lines in `ContractUpdatesCard`; `classify_changes` if a membership change should show as a pair.

## Open questions
- Membership cancellations (`cancellation_ts`): admin confirmation like subscription cancellations? Adds a whole cancellation path (field, provider list, validator rule, display).
- Revoking a membership: also delete its deposit and the payments? What about already exported payments?
- Log entry on revoke (`AssociationMembershipDeletedLogEntry` exists).
- Existing never-confirmed memberships and deposits: mark confirmed in the migration?
- Instances without association features must not see any of this: gate on the relevant parameter in provider and frontend.
- Mail tokens and drafts.
