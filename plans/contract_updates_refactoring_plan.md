# Plan: confirm and revoke member changes per member ("Zeichnungen und Kündigungen")

Repo copy: `plans/contract_updates_refactoring_plan.md` (not under `docs/`, which mkdocs publishes).

## Progress
Tick a box right after finishing the step.

- [x] Step 1 — `UnconfirmedChangesProvider`: per-member pending changes, fingerprint, badge count
- [x] Step 2 — `MemberChangesSelectionValidator`
- [x] Step 3a — auto-confirmation of solidarity contributions
- [x] Step 3b — object-based mail sender methods; auto-confirmation mail fix; solidarity tokens + drafts
- [x] Step 4 — list view on the provider, with fingerprint
- [x] Step 5 — confirm view `confirm_member_changes`
- [x] Step 6a — revoke view `revoke_member_changes`: rejection rules
- [x] Step 6b — revoke view: revoking, mails, log entries, waiting list; old revoke view removed
- [x] Step 7 — manual check with seeded data
- [ ] Step 8 — consider a follow-up plan for association memberships and deposits
- [ ] Step 9 — consider fixing the parent link in `MemberFactory.build()` and similar factories

## Code principles
- The main goal is readability for humans.
- No micro-optimizations.
- Readability over brevity: prefer explicit, longer code to compact code that is harder to follow.

## Context

The "Zeichnungen und Kündigungen" card (`src_frontend/contract_updates/ContractUpdatesCard.tsx`) shows one row per member and always confirms or revokes everything of a selected row. The API does not reflect that:

- The frontend collects item IDs of five kinds (`getCreationIdsToConfirm`, `getCancellationIdsToConfirm`, `getSharePurchaseIdsToConfirm`, `getDeletionIdsToConfirm`, `getSolidarityContributionIds`); the backend re-validates each list (`ConfirmSubscriptionChangesView.apply_confirmation` with `id_as_int`, `RevokeChangesApiView.get_objects_to_delete_or_404`).
- `MemberDataToConfirmApiView.build_changes_by_member` mixes three shapes: subscriptions nested by product type, deletions under a magic `"deleted"` key, shares and contributions only as empty member entries, re-read later through three `TapirCache` accessors used nowhere else.
- Revoke reads lists from query parameters of a POST; confirm uses a JSON body.
- The revoke mail mixes ID-based re-queries (`OrderConfirmationMailSender.build_data_by_member`) with objects.

Bugs fixed by this refactor:

1. **Revoking a contract change loses the contract.** A member change (`cancel_or_delete_subscriptions`, `tapir/wirgarten/forms/subscription.py:1003`) cuts the old subscription's `end_date` and creates a new one. `classify_changes` lists the pair under `subscription_changes`; the frontend's `isAtLeastOneCancellationSelected` only checks `subscriptionCancellations`, so the revoke goes through, deletes the new subscription and leaves the old one cut off.
2. **Automatic confirmation never sends its mail.** `AutomaticConfirmationManager` sets `auto_confirmed` first (`automatic_confirmation_manager.py:25,37`), then `send_confirmation_mail_if_necessary` re-queries the IDs with `skip_auto_confirmed=True` and skips all of them. Hidden by tests that mock the sender. Since e67558a0f no auto-confirmation mail has been sent; after this change members get it again → mention in the release notes.

## Design decisions

### Selection is per member, guarded by a fingerprint
- The list returns a `fingerprint` per member row: a hash over that member's pending items.
- Confirm and revoke receive `{member_id, fingerprint}` per selected member. The backend rebuilds the member's pending changes, recomputes the fingerprint and rejects with **409** on any mismatch (new item, removed item, edited item, or no pending changes left).
- Fingerprint input: sorted `kind:id:updated_at` per item; `SubscriptionChangeLogEntry` has no `updated_at`, so `kind:id` (log entries don't change). Hash: SHA-256 hex.
- Known limit: `QuerySet.update()` doesn't bump `updated_at` (`auto_now`). In-place edits through `.update()` on pending items are not detected. None were found on the pending fields; `auto_confirmed` is set through `.update()`, which is fine (see mails).

### All or nothing
Any rejected member rejects the whole request (both views stay `transaction.atomic`). Error responses are a plain message, shown through `handleRequestError`.

### Revoke rules
A member row can be revoked only if everything in it can be revoked:
- **400** if the member has any pending cancellation or deletion log entry (pure cancellations and contract changes alike). Fixes bug 1.
- **400** if any revocable item already started: subscription creation `start_date <= today`, share purchase `valid_at <= today`, contribution `start_date <= today`.
- Revocable items: subscription creations, share purchases (with their open payments, `transaction__isnull=True`), solidarity contributions.
- Waiting list stays one entry per member, only for members with subscriptions or shares.

### Data structure
In `tapir/subscriptions/services/unconfirmed_changes_provider.py`:

```python
@dataclass
class MemberPendingChanges:
    member: Member
    subscription_creations: list[Subscription]
    subscription_cancellations: list[Subscription]
    subscription_deletions: list[SubscriptionChangeLogEntry]
    share_purchases: list[CoopShareTransaction]
    solidarity_contributions: list[SolidarityContribution]
```

`UnconfirmedChangesProvider`:
- `get_pending_changes_by_member(member_ids: set[str] | None) -> dict[str, MemberPendingChanges]`: one query per kind on the existing querysets, filtered by member when IDs are given.
- `build_fingerprint(changes: MemberPendingChanges) -> str`.
- `get_number_of_members_with_pending_changes() -> int`: the SQL union for the nav badge, moved from `MemberDataToConfirmApiView.get_number_of_unconfirmed_changes` (caller: `tapir/core/templatetags/core.py:179`).

### API
Old endpoints and parameters are removed; `ContractUpdatesCard` is the only client.
- `GET member_data_to_confirm`: each row gains `fingerprint`.
- `POST api/confirm_member_changes` (`ConfirmMemberChangesApiView`, URL name `confirm_member_changes`): body `{"members": [{"member_id", "fingerprint"}]}`.
- `POST api/revoke_member_changes` (`RevokeMemberChangesApiView`, URL name `revoke_member_changes`): same body plus `"put_on_waiting_list": bool`.
- Serializers in `tapir/subscriptions/serializers.py`: `MemberChangesSelectionSerializer` (`member_id`, `fingerprint`), `ConfirmMemberChangesRequestSerializer` (`members`), `RevokeMemberChangesRequestSerializer` (`members`, `put_on_waiting_list`). `ConfirmSubscriptionChangesRequestSerializer` is deleted.

### Validation
`tapir/subscriptions/services/member_changes_selection_validator.py`, `MemberChangesSelectionValidator`, works on `MemberPendingChanges` only (unit-testable without DB):
- `validate_fingerprints(selected_fingerprints: dict[str, str], pending_changes_by_member: dict[str, MemberPendingChanges])` → raises `ValidationError`; view answers 409.
- `validate_revocable(pending_changes: list[MemberPendingChanges], cache: dict)` → raises `ValidationError` for pending cancellations/deletions or started items; view answers 400.
Messages name the members (`first_name last_name #member_no`), except for selected members without pending changes left: only their ID is known, so the message stays generic.

### Auto-confirmation covers solidarity contributions
Today `AutomaticConfirmationManager` only auto-confirms subscription creations and share purchases (the two models with `AdminConfirmableMixin`, `tapir/wirgarten/models.py:599`). Without contributions, a BestellWizard order would get an auto-confirmation mail with "0,00 €" in the solidarity tokens, and later a second admin-confirmation mail containing only the contribution.

- `SolidarityContribution` uses `AdminConfirmableMixin` instead of its own `admin_confirmed` field → migration adds `auto_confirmed` only.
- `AutomaticConfirmationManager` auto-confirms contributions with `admin_confirmed`/`auto_confirmed` both null, by `start_date`, with the same deadline rule (`get_objects_ids_to_confirm`). This includes contributions changed from the member profile.
- Cancellations and deletion log entries stay without auto-confirmation.
- Auto-confirmation still doesn't remove items from the list; the admin confirms them later, without a second mail.
- `get_objects_ids_to_confirm` returns the objects instead of IDs, so the mail gets the objects it just confirmed. The entry point `confirm_subscriptions_and_coop_share_purchases_if_necessary` is renamed `auto_confirm_pending_changes_if_necessary` (caller `tapir/subscriptions/tasks.py:18`).

### Mails
`OrderConfirmationMailSender` is renamed `PendingChangesDecisionMailSender` (it sends both mails) and takes objects:
- `send_confirmation_mails(subscriptions, share_transactions, solidarity_contributions)` → `ORDER_CONFIRMED_BY_ADMIN`.
- `send_revocation_mails(subscriptions, share_transactions, solidarity_contributions)` → `ORDER_REVOKED` (moved out of the revoke view).
- Both group by member; one mail per member with anything in the lists; tokens `contract_list`, `number_of_coop_shares` plus `TokenBuilderCoopEntry.build_mail_tokens_for_solidarity_contribution` of the member's earliest contribution.
- `send_confirmation_mail_if_necessary`, `build_data_by_member` and `skip_auto_confirmed` are removed once their last caller is gone (steps 5 and 6b). Callers choose:
  - Admin confirm: creations, share purchases and contributions with `auto_confirmed is None`.
  - `AutomaticConfirmationManager`: exactly the objects it just auto-confirmed (fixes bug 2).
  - Revoke (not waiting list): everything it deletes.
- Confirming cancellations or deletions sends no mail (unchanged).
- `tapirmail.py`: `ORDER_CONFIRMED_BY_ADMIN` tokens `| TOKENS_SOLIDARITY_CONTRIBUTION` (`ORDER_REVOKED` already has them).
- Drafts `tapir/wirgarten/email_drafts/order_confirmed_by_admin.mjml` and `order_revoked.mjml`: add a line with `Solidarbeitrag - Betrag` / `Solidarbeitrag - Startdatum` to the suggested text and to the "Folgende Tokens sind hier relevant" list. Drafts are only `default_content`; existing instances must add the tokens to their saved templates by hand → release notes.

### Release notes
- The auto-confirmation mail is sent again (bug 2).
- Solidarity contributions are auto-confirmed like contracts and shares, and appear in both confirmation mails.
- New tokens `Solidarbeitrag - Betrag` / `Solidarbeitrag - Startdatum` in "Bestellung vom Admin bestätigt" and "Bestellung widerrufen"; saved templates must be updated by hand.

## Steps
Every step leaves the app working end to end: the frontend switches to a new endpoint in the same step that removes the old one. Whenever a step changes an API surface, run `make schema` and stage `schema.yml`, `.schema.hash` and `src_frontend/api-client`.

### Step 1 — provider
- Add `MemberPendingChanges`, `get_pending_changes_by_member`, `build_fingerprint`, `get_number_of_members_with_pending_changes`; the nav badge switches to the latter and `get_number_of_unconfirmed_changes` is deleted.
- Tests: `tapir/subscriptions/tests/services/unconfirmed_changes_provider/`, one file per method:
  - grouping per kind and member; filter by member IDs; members without pending items absent.
  - fingerprint stable for same input, changes on added/removed item and on `updated_at`, independent of list order.
  - badge count equals `len(get_pending_changes_by_member(None))` (moved from `test_get_number_of_unconfirmed_changes.py`).

### Step 2 — validator
- Add `MemberChangesSelectionValidator`.
- Unit tests (`TapirUnitTest`, factories `.build()`), `tapir/subscriptions/tests/services/member_changes_selection_validator/`, one file per method: matching fingerprints pass; mismatch and missing member raise with the full message; cancellations, deletions, started creation/share/contribution each raise; only future revocable items pass.

### Step 3a — auto-confirmation of solidarity contributions
- `SolidarityContribution` on `AdminConfirmableMixin` + migration (`makemigrations`, staged).
- `AutomaticConfirmationManager`: contributions block; rename the entry point and its caller. It still passes IDs to the old sender (contributions aren't in the mail yet; the mail itself is still broken until 3b).
- Frontend: contribution lines show "(automatische Bestätigung schon versendet)" when `autoConfirmed` is set (regenerate the client for the new field).
- Tests in `test_automatic_confirmation_manager.py`: contribution before / after the deadline; already admin-confirmed contribution untouched.
- The celery task is renamed `automatic_confirmation` (was `automatic_confirmation_subscriptions_and_share_purchases`), matching its beat entry in `tapir/settings/deployment.py`.
- Review order:
  1. `tapir/solidarity_contribution/models.py`
  2. `tapir/solidarity_contribution/migrations/0012_solidaritycontribution_auto_confirmed.py`
  3. `tapir/subscriptions/services/automatic_confirmation_manager.py`
  4. `tapir/subscriptions/tests/services/test_automatic_confirmation_manager.py`
  5. `tapir/subscriptions/tasks.py`
  6. `tapir/settings/deployment.py`
  7. `src_frontend/contract_updates/ContractUpdatesCard.tsx`
  8. Generated: `schema.yml`, `.schema.hash`, `src_frontend/api-client/models/SolidarityContribution.ts`

### Step 3b — mail sender methods, auto-confirmation mail fix, tokens, drafts
- Rename `OrderConfirmationMailSender` → `PendingChangesDecisionMailSender` (update the existing callers' imports).
- Add `send_confirmation_mails` and `send_revocation_mails` taking objects. The old `send_confirmation_mail_if_necessary` / `build_data_by_member` stay for the old confirm and revoke views.
- `AutomaticConfirmationManager`: `get_objects_ids_to_confirm` returns objects; it calls `send_confirmation_mails` with the subscriptions, shares and contributions it just auto-confirmed (fixes bug 2).
- `tapirmail.py`: solidarity tokens on `ORDER_CONFIRMED_BY_ADMIN`; both drafts.
- Tests:
  - `pending_changes_decision_mail_sender/`, one file per new method (the old `test_order_confirmation_mail_sender.py` stays until its methods are deleted).
  - `test_automatic_confirmation_manager.py`: one test without mocking the sender asserting `TransactionalTrigger.fire_action` gets the auto-confirmed member with subscription, shares and contribution tokens.
- Done differently: the module is renamed too (`pending_changes_decision_mail_sender.py`); the new methods take no `cache` (nothing needs it); `get_objects_ids_to_confirm` is renamed `get_objects_to_confirm`.
- Review order:
  1. `tapir/subscriptions/services/pending_changes_decision_mail_sender.py`
  2. `tapir/subscriptions/tests/services/pending_changes_decision_mail_sender/test_send_confirmation_mails.py`
  3. `tapir/subscriptions/tests/services/pending_changes_decision_mail_sender/test_send_revocation_mails.py`
  4. `tapir/subscriptions/services/automatic_confirmation_manager.py`
  5. `tapir/subscriptions/tests/services/test_automatic_confirmation_manager.py`
  6. `tapir/wirgarten/tapirmail.py`
  7. `tapir/wirgarten/email_drafts/order_confirmed_by_admin.mjml`
  8. `tapir/wirgarten/email_drafts/order_revoked.mjml`
  9. Import renames only: `tapir/subscriptions/views/confirmations.py`, `tapir/subscriptions/tests/services/test_order_confirmation_mail_sender.py`, `tapir/subscriptions/tests/views/test_confirm_subscription_changes_view.py`

### Step 4 — list view
- `MemberDataToConfirmApiView` uses `get_pending_changes_by_member(None)`; `build_data_to_confirm_for_member` and `classify_changes` take a `MemberPendingChanges`; `MemberDataToConfirmSerializer` gains `fingerprint`.
- Delete `build_changes_by_member`, `group_changes_by_member_and_product_type`, and `TapirCache.get_unconfirmed_coop_share_purchases`, `get_unconfirmed_coop_share_purchases_by_member_id`, `get_unconfirmed_solidarity_contributions_by_member_id`.
- Tests: adapt `test_member_data_to_confirm_api_view/` (`test_build_changes_by_member.py` is replaced by the provider tests; `test_get.py` asserts the fingerprint).
- Regenerate the client (new `fingerprint` field); no frontend change yet.
- The provider test for a cancelled subscription whose creation is still unconfirmed (listed as cancellation only) moved over from `test_build_changes_by_member.py`.
- Review order:
  1. `tapir/subscriptions/views/confirmations.py`
  2. `tapir/subscriptions/tests/views/test_member_data_to_confirm_api_view/test_classify_changes.py`
  3. `tapir/subscriptions/tests/views/test_member_data_to_confirm_api_view/test_get.py`
  4. `tapir/subscriptions/serializers.py`
  5. `tapir/utils/services/tapir_cache.py`
  6. `tapir/subscriptions/tests/services/unconfirmed_changes_provider/test_get_pending_changes_by_member.py`
  7. Deleted: `test_build_changes_by_member.py`
  8. Generated: `schema.yml`, `.schema.hash`, `src_frontend/api-client/models/MemberDataToConfirm.ts`

### Step 5 — confirm view
- `ConfirmMemberChangesApiView`: load pending changes for the selected members, `validate_fingerprints`, then `PendingChangesDecisionManager.confirm`: one update per kind, `send_confirmation_mails` with the items that have no `auto_confirmed`.
- Delete `ConfirmSubscriptionChangesView`, `apply_confirmation`, and `PendingChangesDecisionMailSender.send_confirmation_mail_if_necessary` with its tests.
- Frontend (`ContractUpdatesCard.tsx`): confirm sends `{memberId, fingerprint}` per selected row to `confirm_member_changes`; remove `getCancellationIdsToConfirm`, `getSharePurchaseIdsToConfirm`, `getDeletionIdsToConfirm` (and whatever else only confirm used); on error show the toast and reload the list.
- Tests: rewrite `test_confirm_subscription_changes_view.py` as `test_confirm_member_changes_api_view.py`: 403 for non-admins; 409 on mismatch confirms nothing; default calls `confirm` with the selected members' pending changes. `pending_changes_decision_manager/test_confirm.py`: confirms all five kinds and calls the sender with only non-auto-confirmed creations, shares and contributions.
- `skip_auto_confirmed` is removed from `build_data_by_member` now: its only remaining caller (revoke) passed `False`.
- On error the frontend also clears the selection, since the reloaded list replaces the selected rows.
- Review order:
  1. `tapir/subscriptions/services/pending_changes_decision_manager.py`
  2. `tapir/subscriptions/tests/services/pending_changes_decision_manager/test_confirm.py`
  3. `tapir/subscriptions/views/confirmations.py` (`ConfirmMemberChangesApiView`; `skip_auto_confirmed` removal in `send_mail_to_members`)
  4. `tapir/subscriptions/tests/views/test_confirm_member_changes_api_view.py`
  5. `tapir/subscriptions/serializers.py`
  6. `tapir/subscriptions/urls.py`
  7. `tapir/subscriptions/services/pending_changes_decision_mail_sender.py`
  8. `src_frontend/contract_updates/ContractUpdatesCard.tsx`
  9. Deleted: `test_confirm_subscription_changes_view.py`, `test_order_confirmation_mail_sender.py`
  10. Generated: `schema.yml`, `.schema.hash`, `src_frontend/api-client/`

### Step 6a — revoke view: rejection rules
- New `RevokeMemberChangesApiView` + URL `revoke_member_changes` + `RevokeMemberChangesRequestSerializer`: load pending changes, `validate_fingerprints` (409), `validate_revocable` (400). The success path only returns `"OK"` for now; the frontend still uses the old `RevokeChangesApiView`.
- Tests in `test_revoke_member_changes_api_view.py`: 403 for non-admins; 409 on mismatch; 400 for pending cancellation, for a contract change pair, for a deletion log entry, for a started subscription / share purchase / contribution — each deleting nothing.
- Added: a 200 test with only future creation, share purchase and contribution; the 409 and 400 tests assert the full message.

### Step 6b — revoke view: revoking
- Success path in `PendingChangesDecisionManager.revoke(pending_changes, put_on_waiting_list, actor, cache)`: mails through `send_revocation_mails` unless waiting list, delete open share payments, delete creations/shares/contributions, log entries (subscriptions, shares, contributions), waiting-list entries per member. The view only parses, loads, validates (`validate_fingerprints`, `validate_revocable`) and builds the response, like the confirm view.
- Delete `RevokeChangesApiView`, `get_objects_to_delete_or_404`, `PendingChangesDecisionMailSender.build_data_by_member` and `test_revoke_changes_api_view.py`.
- Frontend (`ContractUpdatesCard.tsx`): revoke sends `{memberId, fingerprint}` per selected row plus `putOnWaitingList` to `revoke_member_changes`; remove the remaining ID collectors and `isAtLeastOneCancellationSelected`/`alert`; disable the revoke button when a selected row has `subscriptionCancellations`, `subscriptionChanges` or `subscriptionsDeleted` (button text names the reason, like the existing "Nur zukünftige Zeichnungen können widerrufen werden"); on error show the toast and reload the list. `ConfirmRevokeModal.tsx` unchanged apart from props if needed.
- Tests: `test_revoke_member_changes_api_view.py` covers 403, 409 and the rejection messages, and that `revoke` gets the selected members' pending changes (patched). The behaviour tests from `test_revoke_changes_api_view.py` move to `pending_changes_decision_manager/test_revoke.py`, keeping coverage of: open share payments deleted (exported kept); one waiting-list entry per member; contribution-only revoke writes the log entry (12 → 0) and sends the mail with solidarity tokens; contribution-only + waiting list creates no entry; mails not sent with waiting list.
- Done differently: the view test patches `revoke` and checks that it is not called on 409/400 instead of checking that items still exist. The mail tests assert the `send_revocation_mails` arguments; token content is covered by the sender tests. `actor` is the request's `TapirUser`.
- The frontend's confirm and revoke share `getSelectedMembers()`.
- Review order:
  1. `tapir/subscriptions/services/pending_changes_decision_manager.py` (`revoke` and its helpers)
  2. `tapir/subscriptions/tests/services/pending_changes_decision_manager/test_revoke.py`
  3. `tapir/subscriptions/views/confirmations.py` (`RevokeMemberChangesApiView`; old view and unused imports removed)
  4. `tapir/subscriptions/tests/views/test_revoke_member_changes_api_view.py`
  5. `tapir/subscriptions/urls.py`
  6. `tapir/subscriptions/services/pending_changes_decision_mail_sender.py` (`build_data_by_member` removed)
  7. `src_frontend/contract_updates/ContractUpdatesCard.tsx`
  8. Deleted: `tapir/subscriptions/tests/views/test_revoke_changes_api_view.py`
  9. Generated: `schema.yml`, `.schema.hash`, `src_frontend/api-client/`

### Step 7 — manual check
Extend `/tmp/claude-1000/s/455180690454/scratchpad/seed_contract_updates.py` with: a member contract change (cancel + new subscription), a pure pending cancellation, a deletion log entry. Check in the browser: confirm, revoke, revoke blocked per reason, 409 after changing a member's contribution in a second tab.
- Done: seed script at `/tmp/claude-1000/s/254713957184/scratchpad/seed_contract_updates.py`; contract change and pure cancellation use 15.12.2026 (no local subscription runs across 01.01.2027). The local DB needed `migrate` for `0012_solidaritycontribution_auto_confirmed`. The 409 was triggered by saving the contribution from a shell instead of a second tab.
- Results: revoke button disabled with the cancellation text for the deletion log entry, the contract change and the pure cancellation, and with the started-items text for the started contribution; confirming the pure cancellation removed the row; revoking Felipe Calvo deleted subscription and shares and wrote both log entries; 409 toast names the member, selection cleared, list reloaded.

### Step 8 — association memberships and deposits
Consider writing a new plan to bring `AssociationMembership` and `AssociationDepositTransaction` into the confirm/revoke flow. Today they have no admin confirmation, don't appear in the card, and stay in place when an association member's order is revoked. Open questions for that plan:
- Revoking a membership: also delete its deposit and the payments from `AssociationDepositPaymentCreator`?
- Membership cancellations (`cancellation_ts`): admin confirmation like subscription cancellations?
- Log entry on revoke (`AssociationMembershipDeletedLogEntry` exists).
- Existing never-confirmed memberships and deposits: mark as confirmed in the migration?
- Mail tokens and drafts.

### Step 9 — parent link in built factories
`MemberFactory.build()` leaves `tapiruser_ptr_id` (Member's primary key, multi-table inheritance) at `None`, so objects built with `member=member` get `member_id=None`. Consider declaring the ID in the factory and deriving the parent link from it:

```python
id = factory.Sequence(lambda n: f"{n:010d}")
tapiruser_ptr_id = factory.SelfAttribute("id")
```

- Check the other factories of models with multi-table inheritance for the same issue.
- Remove `_build_member` from `tapir/subscriptions/tests/services/pending_changes_decision_mail_sender/test_send_*.py` afterwards.
- Run the whole suite: every test creating members goes through these factories.

## Out of scope
- Member account / member list after a full revoke (issue 1472 point 3, separate issue).
