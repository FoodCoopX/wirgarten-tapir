# Improvements to bidding rounds

This document lists the changes that we'd like to apply to the bidding round PR stack
(https://github.com/FoodCoopX/wirgarten-tapir/pull/1425/changes), but that are too complex to apply directly to the PRs
without causing a lot of rework later in the stack.
The changes will be applied once the full stack is merged or as a new PR on top of the stack.

Comments from #1425

- BiddingRoundStatsService is mostly one line forwards to other services, consider removing it.

Comments from #1426

- For code like this:
  `if bidding_round.bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE: red = bid.amount_2 or bid.amount_1 or Decimal("0")`,
  bid.amount_2 is guaranteed to be set, so we can skip anything after the `or`
- For service parameters of the form `position: Decimal | None,`, check if the None case can really happen, remove it if
  possible. If not, consider removing None and sending the default value and all call sites.
- BiddingRoundFinancingService.build_locked_average_bid returns a dict but only one of the returned values is used.
  Simplify to return just the one value, and search for other functions returning `dict`s to see if we can simplify them
  too.
- For all checks of type
  `if (bidding_round.average_bid_locked_at is not None and bidding_round.locked_bidder_average_per_share_per_month is not None):`
  the part before the "and" can probably be removed. Other simplifications of this kind can maybe be found. For cases
  like `if (
            bidding_round.average_bid_locked_at is not None
            and bidding_round.locked_surcharge_on_average
        ):
            rate = rate * (
                Decimal("1") + Decimal(bidding_round.locked_surcharge_percent) / 100
            )` we could consider using a helper like "locked surcharge or 0"
- rename `_validate_proposition` to `_validate_bid_content`or something like that.
- type annotation is missing in BiddingRoundService.lock_average_bid
- in lock_average_bid, a string to decimal is done: `surcharge = Decimal(str(surcharge_percent or 0))`, the names are
  confusing. Consider something like "surcharge_percent_as_string" and "surcharge_percent_as_decimal".
- lock_average_bid contains both the action and the validation. Consider splitting to a validator. That comment may
  apply more generally to the services of this PR.
- Review all usages of `.objects.select_for_update()`, they are probably not necessary.
- in save_admin_bid, the `with transaction.atomic()` block should probably be a method annotation.
- save_admin_bid should be split in create_admin_bid and update_admin_bid or something like that.
- consider using a DictWriter in BiddingRoundCsvExportService
- Check BiddingRoundCsvExportService for n+1 query problems
- BidCreateView has code comments in german

Comments from #1427

- build_current_pickup_location should not str() the yearly charge, instead let the frontend do the formatting
- test_get_withMemberPickupLocation_returnsLocationAndCharge should use an annotation instead of a "with" for the
  mocking, also autospec is missing. That may apply more generally in the PR stack
- getPickupLocationTitle should be removed, just use the value from the config directly
- The PickupLocationRow has 2 variants that have nothing in common. We can probably just remove one of the variants, if
  not we should use 2 spearate components
- Check if PickupLocationHint could be a TapirHelpButton

Comments from #1428

- the way the context is set on member_details.py can be simplified.
- The member profile should show the current bid if one exists, instead of telling to go bid. A small overview of the
  current status would be nice too.
- _build_bid_link doesn't need the try/catch

Comments from #1429

- BIDDING_ROUND_BID_SHARES_ENABLED: the description talks about "serverseitig", that's irrelevant for users. Also, the
  server should probably validate.
- Same for BIDDING_ROUND_BID_CAROUSEL_ENABLED
- The new parameters add a big warning to their descriptions, we may not want that.
- test_get_includesProductImage and others don't fit the naming convention

Comments from #1430

- tapir/wirgarten/parameter_definitions/parameter_definitions_bidding_round.py should use the "order_priority--" pattern
  instead of changing the numbers on each PR

Comments from #1432

-
tapir.bidding_round.services.bidding_round_previous_amount_service.BiddingRoundPreviousAmountService.get_previous_period
should use get_from_cache_or_compute
- same for tapir.bidding_round.services.bidding_round_subscription_price_service.BiddingRoundSubscriptionPriceService._
  get_link
- does the cache in
  tapir.bidding_round.services.bidding_round_subscription_price_service.BiddingRoundSubscriptionPriceService._get_link
  really make sense? It'll fetch once for each subscription, should we fetch once for all subscriptions?
- it looks like
  tapir.bidding_round.services.bidding_round_subscription_price_service.BiddingRoundSubscriptionPriceService.attach_monthly_prices
  does nothing because the field it sets is already set before in an annotation
- All services and functions that have a "row" in the name can probably use a more descriptive name, like
  BiddingRoundContractRowService
- Review all local imports and see if they can be avoided
- tapir.bidding_round.services.bidding_round_contract_row_service.BiddingRoundContractRowService._get_bid_amounts should
  probably not convert to str and let the frontend or serializer do the cocnversion
- in tapir.bidding_round.services.bidding_round_contract_row_service.BiddingRoundContractRowService._
  add_bidder_contract_rows, bids_by_member_id being nullable looks like it should be a cache thing
- The related name for round in BiddingRoundCreatedSubscription makes it look like it returns subscriptions
- BiddingRoundContractRowService does a lot a serializing manually. It should do only the things that can't be done in a
  serializer class (gathering the data, grouping the relevant entries), put that in dataclasses, then passe the result
  to serializers
- tapir.bidding_round.services.bidding_round_view_service.BiddingRoundViewService._get_boolean_parameter assumes some
  parameters can be missing, never do that
- BiddingRoundViewService doesn't have a clear responsibility, it should probadbly be split so that we can give it a
  good name
- BiddingRoundViewService has many optional parameters that should probably be required
- check_contracts_from_bids looks like it should return a list of dataclasses
- StandardPriceView should have a better name
- src_frontend/utils/interpolate.ts needs a better name, also make sure it needs to exist

Comments from #1433

- there is more "get_parameter_value() except KeyError" that must be removed

Comments from #1434

- remove the :meth: thing from RoundMemberEffectService
- RoundMemberEffectService is a very bad name

Comments from #1435

- Rename the "adr" folder to "architecture_decision_record"
- `docs/dev/glossary.md` has entries that are rarely used and too close to the implementation; kept for
  now (see `plans/bidding_round_docs_review_plan.md`), revisit when the docs topic comes up again
