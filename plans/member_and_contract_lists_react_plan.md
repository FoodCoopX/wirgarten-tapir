# Member list and contract list as React pages

Follow-up of infra#453. Goal: replace the Django-rendered member list (`/members`) and contract list (`/contracts`) with
React pages.

Priorities, in order:

1. Simple code.
2. Easy to use and read for admins.
3. Same features as today.
4. Similar look as today if possible, but improvements are good

Contract list first: fewer actions, it becomes the template for the member list. One PR per list. Each phase below is
one review step inside that PR: tests pass after every phase, but the page is only complete at the end of the PR.

## Shared decisions

### Backend

- Keep the existing django-filter FilterSets (`SubscriptionListFilter`, `MemberFilter`, `ContractStatusFilter`) as the
  only filter logic; no rewrite as services. The new API views and the existing CSV exports both use them, so list and
  export always agree. Remove only what was purely for the HTML form (widgets, `disabled`/`title` attrs).
- Choices that depend on config (member list: membership type choices, whether the contract status filter exists or is
  disabled) move into one method on the FilterSet. The FilterSet uses it to validate the query value, and the config
  endpoint uses it to send the options to the frontend.
- Per list, two endpoints:
    - `…/list`: GET with filter params, `o`, `limit`, `offset`. Pagination via `LimitOffsetPagination`, as in
      `WaitingListApiView`. Rows are built as dataclasses and serialized with plain read serializers. Everything the row
      shows is computed on the server: formatted member number, email verified flag, pickup location warning, trial end
      date. The frontend has no business logic.
    - `…/config`: GET, once on page load. Feature flags (cooperative/association, deposits, trial period, delivery
      charge) and the options of every filter select.
- Explicit `OpenApiParameter`s for the schema, like the existing API views. Permissions as today
  (`Permission.Accounts.VIEW`).
- Row builders receive the request's single `cache` dict, as the template tags do today, so `TapirCache` lookups run
  once per request and not once per row.
- List API tests assert the query count with `assertNumQueries`, comparing 1 row with 3 rows, so no per-row queries
  creep in.

### Frontend

- One React root per page: `MemberList.tsx` and `SubscriptionList.tsx`, rendered from a minimal Django template (title,
  `vite_asset`, one `div`). The existing entry files keep their names and render only the root.
- **State lives in the URL query:** filters, `o`, `page`, and the selected `member`/`contract`. That keeps bookmarks,
  the browser back button and incoming links (`/contracts?member=…`) working.
    - The state is held by a small shared hook in `src_frontend/hooks/`: it reads the initial value from the URL and
      writes changes back with `history.replaceState`.
    - The query keys stay the same as today, so the CSV export links can be built from the current query string.
- **Filters apply immediately (infra#453):**
    - The "Suchen" button is removed.
    - The text search sends its request after 300 ms without typing. Focus is not lost, since there is no page reload.
    - Any filter change resets to page 1.
    - Stale responses are dropped: the load effect cancels the previous request with an `AbortController`, so a slow
      old response never overwrites a newer one.
- **Sorting:** a click on a column header sorts by that column, ascending. A second click on the same header switches to
  descending, a third back to ascending; there is no "unsorted" step. The default and secondary ordering stay on the
  server.
- **Table:** `<Table striped hover>`, rows with inline `cursor: pointer`, the selected row `table-primary`, the sticky
  `<thead>` with `zIndex: 0` so it stays below the sidebar.
- **Row selection:** a click selects the row; a double-click opens the member page.
- **Filter card:** as high as the table card, scrolls inside. A reset button in its header (only when a filter is set)
  clears all filters except the contract period. The search field has a placeholder naming what it searches.
- **Sticky columns:** the first three columns (member number and name) stay in view when the table scrolls
  sideways (`useStickyColumns`).
- **Existing React buttons:** they currently read `member`/`contract` from the URL via `getParameterFromUrl`. They
  become props-driven: `memberId`/`subscriptionId` plus an `onChanged` callback that reloads the list. They are rendered
  as children of the list.
- **Reused components:** `BootstrapPagination`, `PlaceholderTableRows`, `TapirButton`, `TapirToastContainer`,
  `MemberSearchHelpButton`. Page size stays 20.

## Phase 1.1: contract list API

- `SubscriptionListApiView`: response `{count, quantity_sum, filtered_member, results}`. `filtered_member` is the
  `AdminSubscriptionChangeMemberSummary` of the `member` ID filter (null without one), shown as a badge after loading
  `/contracts?member=…`. `results` holds per row: id, member id, formatted member number,
  member name, email, created at, start/end date, cancellation date, trial end date (null if not in trial), trial
  disabled, product type name, product name, quantity, monthly price, price overridden, pickup location name.
- `SubscriptionListConfigApiView`:
    - default period: `SubscriptionListFilter.get_default_period_id`, shared with the FilterSet, which still
      needs it for export links without `period`
    - periods, pickup locations, product types, products
    - membership type choices, trial period enabled
- `SubscriptionListFilter` moves from the legacy `tapir/wirgarten/views/contracts.py` to `tapir/subscriptions/filters.py`
  and takes the request `cache`.
- Per-row queries: the current view has no `select_related` and the template reads `member.pickup_location`, a property
  with several queries. The API queryset uses `select_related("member", "product__type")`; the pickup location comes
  from `MemberPickupLocationGetter.get_member_pickup_location_id_from_cache`, which keeps the property's behaviour (a
  member's only pickup location is shown even if it starts in the future). The member number check reads coop share
  transactions through `TapirCache` instead of one query per member.
- Tests: API view tests for each filter, the count/quantity sum, and the trial end date only for contracts in trial.
- Regenerate the API client.

The old page keeps working on the moved FilterSet.

## Phase 1.2: contract list page, without filters and actions

- URL-state hook in `src_frontend/hooks/`.
- `SubscriptionList.tsx`:
    - card header: "N Verträge, M Anteile", export
    - table: same columns, the status icon chosen from the row fields, the same tooltips
    - sorting, pagination, row selection
- `SubscriptionListView` becomes a plain `TemplateView` in `tapir/subscriptions/views/subscription_list.py` with the
  minimal template `subscriptions/subscription_list.html`; delete `wirgarten/subscription/subscription_filter.html`.
  `ExportSubscriptionList` uses `SubscriptionListApiView.build_queryset`.
- Add `member__email` to `SubscriptionListFilter.ORDERING_CHOICES`: the old e-mail column header sorted by it without it
  being a valid choice.
- Shared `SortableTableHeader` component, reused by the member list.

## Phase 1.3: contract list filters

- Filter card with all filters. The member select is replaced by:
    - `search`: free text, the only member filter in the card. Same search as the member list
      (`MemberSearchService.filter_queryset`, applied as `member__in=…`), with `MemberSearchHelpButton`, sent after
      300 ms without typing. Finds the contracts of every matching member.
    - `member`: member ID, set only by incoming links (e.g. "Verträge anzeigen" on the member list), because the search
      can't target exactly one member (member numbers match as substrings). Never typed; when set, a removable badge
      "Nur Verträge von <Name> ✕" shows `filtered_member`.
- `SubscriptionListFilter`: add a `search` `CharFilter`; `member` becomes a plain ID filter instead of a
  `ModelChoiceFilter` over all members.
- `MemberSearchHelpButton` moves to `src_frontend/components/`, both lists use it.
- Tests: API view tests for `search`; delete `test_subscription_list_filter_member_dropdown.py`, the member select is
  gone.
- Regenerate the API client.

## Phase 1.4: contract list actions

- Render the five existing action buttons from `SubscriptionList.tsx`, props-driven.
- Remove the `contract` URL parameter reads from:
    - `SubscriptionChangeDatesButton`
    - `SubscriptionChangePriceButton`
    - `SubscriptionTrialPeriodButton`
    - `MemberSearchInput`: its preselection from the `contract` URL parameter moves to the admin modals, which get the
      selected row's member id as a prop.
- The contract buttons are disabled until a row is selected (no more `alert`); the admin buttons pass the selected row's
  member as `initialMemberId`. All buttons use the list's toast container.
- The five modals call `onChanged` (reload the list) instead of `location.reload()`.
- `subscription_list_entry.tsx` renders only the root.

## Phase 2.1: bulk "Email verifiziert" filter

- `MemberFilter.filter_email_verified` currently makes one Keycloak call per member in the database and excludes members
  one query at a time. Replace it with one bulk call: `UnverifiedMembersService._get_verified_keycloak_ids` (one
  `get_users` call, filtered on `emailVerified`) moves to `EmailVerificationService.get_verified_keycloak_ids` and both
  use it, then a single `filter`/`exclude(keycloak_id__in=…)`. Members without Keycloak account count as unverified,
  as before.
- Tests: unit test of the new service method with the Keycloak client patched, integration test of the filter.

Independent of the React work; the old page benefits too.

## Phase 2.2: member list API

- `MemberListApiView` and `MemberListConfigApiView` in `tapir/core/views/member_list.py`. Row fields:
    - id, formatted member number, first/last name, email, email verified, phone
    - coop shares total value (cooperative only)
    - deposit agreed / exported / agreement requested (deposits only)
    - monthly payment, current contribution, future contribution amount + start date
    - pickup location name, `has_pickup_location_without_subscription` (logic of the `pickup_location_warning` tag)
    - entry date, exit date
- Config: legal status flags, deposits shown, delivery charge enabled, pickup locations, membership type choices,
  deposit status choices, contract statuses, and the contract status filter state: `hidden`, `disabled` ("Es gibt noch
  keine neue Vertragsperiode!") or `enabled`.
- `MemberFilter` moves out of `wirgarten` to `tapir/core/filters/member_list_filter.py` as `MemberListFilter`:
    - the config-dependent choices and the contract status filter state are methods used by the FilterSet and the
      config view; filters not available on the instance are removed, so their parameters are ignored
    - ordering via `SecondaryOrderingFilter` (moved to `tapir/core/filters/`, now with an explicit default ordering),
      tiebreakers `member_no`, `last_name_sort_key`, `id`
- `ExportMembersView` and the old page use `MemberListApiView.build_queryset`. Until Phase 2.3 the old page shows no
  contract status filter at all when there is no next period (it was shown disabled).
- The row's `has_trial_contracts` of the old template is dropped: it never existed on `Member`.
- Tests: `test_member_list_view.py` moved to `tapir/core/tests/views/member_list/`. `test_ContractStatusFilter.py`
  stays.
- Regenerate the API client.

## Phase 2.3: member list page, without filters and actions

- `MemberList.tsx` + `MemberListTable.tsx`:
    - card header: member count, navigation buttons disabled until a row is selected (member page, contracts of member
      via `/contracts?member=…`), export filtered list, GenG/association member list export
    - table: same columns, email-not-verified and pickup location warnings
    - sorting, pagination, row selection (`member` URL parameter, a double-click opens the member page)
- `MemberListView` becomes a plain page view in `tapir/core/views/member_list.py` with `core/member_list.html`;
  `wirgarten/views/member/list/member_list.py`, `member_filter.html` and the `pickup_location_warning` /
  `member_email_verified` tags are deleted (`formatted_member_number` stays for `member_detail.html`).
- `member_list_entry.tsx` renders only the root; the existing React buttons are rendered again in Phase 2.5.

## Phase 2.4: member list filters

- `MemberListFilterCard.tsx` to the right of the table (5:1, as on the contract list): search with
  `MemberSearchHelpButton` (300 ms delay), pickup location, contract status (hidden or disabled as the config says),
  email verified, membership type (only if the instance has choices), deposit status (only with deposits). Every
  change applies immediately and goes back to page 1.

## Phase 2.5: existing React buttons

- Render from `MemberList.tsx`, props-driven: `PaymentsButton`, `DeliveriesButton`, `AssociationMembership*Button`,
  `SubscriptionCancellationButton`, `MemberDeleteButton`, `SendVerificationEmailsButton`.
- `member_list_entry.tsx` renders only the root.
- As on the contract list: buttons get the selected member as a prop and are disabled without one (no more `alert`),
  share the list's toast container, and the association membership modals call `onChanged` (reload the list) instead
  of `location.reload()`. Deleting a member clears the selection and reloads the list.
- `SubscriptionCancellationModal` is shared with the member profile and keeps its `location.reload()`; the URL state
  restores filters and selection.
- Header order as on the old page: exports | member page, contracts, payments, deliveries | association membership,
  send verification emails | cancel contracts, delete member.

## Phase 2.6: remaining actions

- **Django form modals (add member, coop shares transfer/cancel):** stay Django forms, opened via the global
  `FormModal.load` from React through `useDjangoFormModal` (`src_frontend/hooks/`), which also listens for the
  `modal-save-successful` message. The three views no longer redirect to the member list (which dropped filters and
  selection): the modal closes and the list reloads. `MEMBER_LIST_URL` is deleted.
- **Resend verification email:** `ResendVerificationEmailApiView` (POST, `accounts/api/resend_verification_email`,
  with tests) replaces the GET → redirect → `?resend_verify_email=` alert round trip. Frontend:
  `ResendVerificationEmailButton` with `ConfirmModal` and a toast. Errors are no longer caught and shown as text: they
  return 500, show the generic error toast and reach the error mails. `resend_verify_email` and its URL are deleted.

`generic/filter-list.html` stays for the job, scheduled task and exported file lists.

## Phase 3: page size fitting the screen

- Shared hook `useFittingPageSize` in `src_frontend/hooks/`: observes the table area (`Card.Body`) and the table with a
  `ResizeObserver`, rows per page = (area height - `thead` height) / height of the smallest `tbody` row, minimum 10,
  maximum 50, resize debounced by 200 ms. The row height is measured because the instance themes change it (most set
  `line-height: 1.7`); the first measurement uses the placeholder rows, and an estimate of 38 px is used only before
  the table has rendered. Rows with two lines overflow slightly, the existing scrollbar covers it.
- Replaces `PAGE_SIZE` in `SubscriptionList.tsx` and `MemberList.tsx`, including the placeholder rows. The list request
  waits for the first measurement.
- When the page size changes, the hook moves to the page containing the previously first visible row.
  `?page=` in links becomes screen-dependent.
- No backend change: the API already takes `limit`; exports ignore pagination.

## Phase 4: action button colors

The standard button rules (`.agents/rules/base-rules.md`) fit a few buttons side by side, not toolbars with ~16
buttons: almost everything is `outline-secondary` or `outline-primary`, so groups can't be told apart. The rules now
have an exception for list page toolbars: create and export buttons are `outline-success`; the other groups keep the
standard variants, which already give each group its own color.

- Create and export (Mitglied anlegen, Vertrag hinzufügen, all exports): `outline-success`. On the contract list,
  "Vertrag hinzufügen" and the export move together to the start of the toolbar, as on the member list.
- Look up (member page, contracts of member, payments, deliveries): `outline-secondary` (payments and deliveries
  change from `outline-info`).
- Change (coop shares, association membership, verification emails, the contract list's other contract buttons):
  `outline-primary`, as before.
- Deletions and cancellations (cancel contracts, delete member): `outline-danger`, as before.
- Apply to both lists in one change.
- Each group is a `ButtonGroup` (joined borders) instead of spacers between groups. The toolbar wraps by whole groups
  on narrow screens (`flex-wrap`, right-aligned, also when it wraps below the count). The table area keeps its fixed
  height, so a wrapped header gives the page a scrollbar.

## Effort

- Contract list: about 2–3 days.
- Member list: about 3–4 days.
- Each includes regenerating the API client and checking every action by hand in the browser.

## Measuring

Before Phase 1.2, record the response time of both list pages on one instance (asking before accessing it), and compare
after each list's PR.
