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