# Jasmin change 1: show jasmin even when the sync fails

Branch `jasmin-sync-errors`, stacked on `jasmin-v2026.12.16` (PR #1524).
Includes fix C4 (superseded import files), which touches the same code.
The scheduled sync is not part of this PR: it comes as 9b, after change 9.

## 1. Time of the last successful sync

- New model `JasminSynchronisation` in `tapir.jasmin_integration`: `finished_at`, `user` (FK, null on
  delete). One row per successful sync, no pruning: a few dozen rows a day.
- `synchronise_everything` creates the row as its last step (`get_now(cache)`), so the page, the
  management command and later the scheduled sync all record it. A failed sync rolls it back with the
  rest.
- Migration in `tapir/jasmin_integration/migrations/`. The app is only installed with `ENABLE_JASMIN`.

## 2. Page: error above the iframe

- `jasmin_iframe.html`: the error goes above the iframe instead of replacing it; the warnings stay
  where they are. Both above, the error first.
- With the error: "Letzte erfolgreiche Synchronisierung: <date and time>" or "noch nie".
- `JasminTemplateView.get` puts the latest `JasminSynchronisation.finished_at` into the context, only
  when the sync failed.

## 3. Logging

- `JasminTemplateView.get` logs the failure with `logger.exception` (logger of the module), so the
  traceback of the refused call, chained with `from error`, reaches the log.
- The management command keeps raising `CommandError`; nothing to add.

## 4. Readable labels in the error message

- `JasminApiClient.create/update/destroy` get a required keyword `label`, for example
  "Verteilort Nord", "Produkttyp Eier", "Produkt Eier / 6 Eier", "Preis von Eier / 6 Eier ab 05.01.2026",
  "Liefertag Mittwoch", "Verteilort Nord, Mittwoch", "Betriebsdaten", "Zuordnung Eier / 6 Eier".
- `build_error_message` takes the label and the action instead of `"<ViewSet>.<action>"`:
  "Jasmin hat folgende Änderung abgelehnt (Verteilort Nord ändern): <details>". Verbs: anlegen, ändern,
  löschen.
- `end_validity`, `end_station_day_validity` and `move_start_back` pass a `label` through from their
  callers.
- Station days need the station's name: `synchronise_delivery_station_days` keeps a name-by-id dict
  next to `station_id_by_name`. Weekdays come from `OPTIONS_WEEKDAYS`.
- The viewset and the method stay visible to developers through the logged traceback.

## 5. Errors from the import of the amounts

- `synchronize_delivery` and `apply_batch`: jasmin's `JasminError` (`core.errors`) from
  `ingest_upload`, `parse_and_validate`, `build_preview` and `apply` becomes
  `JasminSynchronisationException("Die Lieferungen für KW<week> <year> konnten nicht importiert
  werden: <message>")`, chained with `from error`.
- `ShareImportFileAlreadyUsed` is caught before, as today.

## 6. Fix C4: no branch for superseded files

- jasmin v2026.12.16 only refuses a file whose batch is applied: superseded batches are excluded in
  `ingest_upload`. `except ShareImportFileAlreadyUsed` just returns the warnings; the re-upload with a
  `note` and `build_deliveries_csv`'s `note` parameter go.

## Tests

- `views/test_jasmin_template_view.py`: error shown and iframe still rendered; last success time in the
  context, and "noch nie" without one; the failure is logged (`assertLogs`).
- New `jasmin_api_client/test_call.py`: a refused create, update and destroy name the label and the
  verb; a `JasminError` and an `IntegrityError` likewise.
- `test_synchronise_everything.py`: a successful sync creates a `JasminSynchronisation` row with the
  user; a failed one creates none.
- New `jasmin_synchronisation_service/test_synchronize_delivery.py`: a `JasminError` in the import
  names the week; the applied file returns without importing; file A, then B, then A again ends with A
  applied (C4, the D-test of the document doesn't cover it, this does).
- Existing tests asserting the old message format are adapted.

## Checks

- `make test-fast`, `make test-jasmin`, `make reset-jasmin` (sync without warnings).
- Manual: refuse a change in jasmin (for example a station with a too long name) and open the page.
