# Plan: the rest of tapir-changes-for-jasmin.md

## Done
- Jasmin pin v2026.12.16-fcx: PR #1524.

## Not code (hand to ops)
- A2: outgoing SMTP, web server timeout ≥ 30 s, no transaction-mode pooler; SMTP_ALLOW_PRIVATE_HOSTS only for a private mail server.
- Change 10: production volume for /app/tapir/media (also keeps bakery pictures); no web server publishing MEDIA_ROOT.

## Jasmin PRs, in this order
- 1 Show jasmin when the sync fails: error above the iframe, logging, readable labels, JasminError → JasminSynchronisationException. No scheduled sync yet.
- 2 Recognise objects by Tapir's id (ExternalCodeMapping); rename instead of recreate.
- 3 Import amounts first, end objects afterwards. End station days per week, not once for the first week, so it still holds once C1 makes deliveries week-dependent.
- 4 Size codes by position; size_name, sort_order. Leave out deleted products without deliveries in the six weeks already here: today they are never ended in jasmin.
- 5 Custom delivery weeks: delivery_cycle None, price unchanged. Before updating a changed cycle: check that jasmin accepts it on a share type with data.
- 6 Check tenant values before sending; skip locations without opening times; timezone.localdate().
- 7 Prices: prefer non-deleted products, lookup by product.id; keep price_sum_articles.
- 8 Six Mondays; include the current week; warn on DeliveryDayAdjustment.
- 9 One sync at a time: pg_advisory_lock, per-phase transactions, no outer atomic().
- 9b Scheduled sync as a Celery beat task under ENABLE_JASMIN, nightly at 23:00 local time; the sync on page load stays.
  - It runs as the user whose email address is in a new env var; superuser or Permission.Coop.MANAGE.
  - Env var unset, or no such user: the task logs an error and syncs nothing.
- 10 Media view for jasmin's folders, MANAGE permission only.
- 11 Celery beat upkeep tasks, audit log mask and middleware: all three under ENABLE_JASMIN. Ghostscript enlarges the image for every deployment.
- C1, C2, C4, C5: with the change they touch (C1 after 3, C2 with 7, C4 with 1 or 3, C5 with 2).

## Separate Tapir PR
- C3 donations by ISO year: fixes pick lists, delivery list, joker management for all farms, not only jasmin.

## Tests
- Section D's tests go into the PR of the change they cover.

## Per PR
- Stacked: each PR branches off the previous one, starting from jasmin-v2026.12.16.
- Plan as a repo file under plans/, reviewed before starting.
- make test-fast, make test-jasmin, make reset-jasmin (no sync warnings).
