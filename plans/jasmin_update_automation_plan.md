# Jasmin update automation

## Context

Updating Jasmin currently takes two conversations: one in `fcx-jasmin` (merge upstream, build the wheel) and one in Tapir (pin the build, smoke-test). The Tapir half was improvised: throwaway scripts, a temporary compose override, and several traps rediscovered on the way (Postgres anonymous volume survives `--force-recreate`, recreating `web` resets its venv to the image's wheel, `poetry install` keeps dropped packages). Three pre-existing problems also made the smoke test noisy.

Goal: "do the whole Jasmin update" works in one prompt. To get there:
- the pre-existing problems are fixed
- the checks are committed (a pytest suite plus a make target)
- a skill holds the procedure for both repos and stops only where a decision is needed

Decisions taken:
- **Sizes:** whole-token size match.
- **CI:** the Jasmin job runs on master only.
- **Local check:** a local instance via a make target.
- **Fork:** Claude pushes and opens the PR; the user merges.

## Phase 1: Jasmin test suite infrastructure

- `tapir/jasmin_integration/tests/` (new package, replaces the empty `tapir/jasmin_integration/tests.py`), with a `conftest.py` that sets `collect_ignore_glob = ["*"]` when `not settings.ENABLE_JASMIN`. Jasmin's models can't be imported while its apps aren't installed, so the suite must not even be collected in the default run.
- `tapir/settings/base.py`, Jasmin block: `DATABASES["default"]["TEST"] = {"NAME": "test_tapir_jasmin"}`. The schema differs with Jasmin on, so `--reuse-db` must not share one test DB between the two modes. Check that `DATABASES` is defined before that block (it may live in `deployment.py`) and put it where it applies.
- `docker-compose.yml`: add `ENABLE_JASMIN: ${ENABLE_JASMIN:-0}` to `x-tapir-environment`, so `ENABLE_JASMIN=1 docker compose up …` turns it on without a temporary override file.
- `Makefile`: `test-jasmin` target, `$(IN_WEB)` with `-e ENABLE_JASMIN=1`, runs `poetry run pytest tapir/jasmin_integration --reuse-db`. Inside a container (CI), the env var comes from the `run` call.

## Phase 2: Fix the pre-existing problems (each with tests in the new suite)

1. **Size names.** `JasminSynchronisationService.get_jasmin_size` (`tapir/core/services/jasmin_synchronisation_service.py:349`):
   - Keep the exact match and the `KEYWORD_TO_JASMIN_SIZE_MAP` pass first.
   - Then split the name at every non-letter run (`re.split(r"[^\wÄÖÜäöüß]+|_", …)` or equivalent) and collect the tokens that equal an uppercase size value exactly (case-sensitive): XS, S, M, L, XL, XXL.
   - Exactly one distinct size: return it. None or several: raise the existing `JasminSynchronisationException`.
   - Unit test, one class per file: `L-Ernteanteil` → L, `XL-Ernteanteil` → XL, `Lieferung` raises, `S/M-Anteil` raises, `Ernteanteil s` raises, keyword and exact matches unchanged.
2. **Missing setting.** Add `STEP_UP_TTL_SECONDS = 300` to the Jasmin block in `tapir/settings/base.py`, matching Jasmin's own default (`fcx-jasmin/jasmin-core/django-core/config/settings.py:983`).
3. **Jasmin errors become 500s.** Done: `tapir/jasmin_integration/exception_handler.py`, set as `REST_FRAMEWORK["EXCEPTION_HANDLER"]` in the Jasmin block.
   - `JasminAwareExceptionHandler.handle` routes by where the view comes from. Views from Jasmin's `apps.`/`core.` modules get `jasmin_exception_handler`, because they also rely on it for Django `ValidationError`, `ObjectDoesNotExist` and DRF errors. Tapir's views get DRF's default.
   - `JasminAuthApiView.get_exception_handler` stays: those views are Tapir's.
   - `STEP_UP_TTL_SECONDS` gets no dedicated test; phase 3's API sweep covers it.

## Phase 3: Integration tests (new suite, `TapirIntegrationTest`, one class per file)

Shared fixture: the Jasmin `Tenant` with `schema_name=settings.JASMIN_TENANT_SCHEMA_NAME`, if migration `jasmin_integration.0004` doesn't create it in an empty DB. Put it in a `_` helper method or a small mixin in the suite.

- **`jasmin_compat`.** `issue_login_payload` and `build_auth_metadata` return the keys the Jasmin frontend reads (`access`, `tenant`, `user`; user keys incl. `roles`, `member_id`).
- **Sync.**
  - Factories for product types, products (named like populate's, e.g. `L-Ernteanteil`), pickup locations and subscriptions.
  - `synchronise_everything` creates stations, share types, variations and applied `ShareImportBatch`es.
  - A second run changes nothing: same counts, no new batch.
  - A product that can't be mapped raises `JasminSynchronisationException`.
- **Views.** `GET /jasmin/` returns 200 and runs the sync. `/jasmin/home` returns 200. `POST /api/auth/refresh/` with a session returns 200 with `access`. Login with wrong credentials gets a 4xx from Jasmin's handler.
- **API sweep.**
  - Walk `apps.commissioning.urls` for parameterless routes and GET each, logged in through the Tapir session. Tapir's DRF authentication has no JWT class, so Jasmin's frontend inside Tapir also authenticates by session, and a bearer token alone gets a 401 everywhere. Assert every status is below 500.
  - Any endpoint that legitimately can't run in Tapir goes into an explicit skip list with a reason.
  - Use subtests, so one run lists all failures.

## Phase 4: CI

`.github/workflows/tests-jasmin.yml`: new workflow with job `test-jasmin`.
- Triggers: push to master and `workflow_dispatch`, so it doesn't show up on PRs.
- Command: `docker compose run -e ENABLE_JASMIN=1 web make test-jasmin`.
- No coverage upload; Sonar keeps using the main job.

## Phase 5: Local instance with Jasmin

- **Sync command.** New management command `tapir/jasmin_integration/management/commands/synchronise_jasmin.py --username <name>`. It runs `JasminSynchronisationService.synchronise_everything` in `transaction.atomic()` as that user and prints the warnings. Stage the new `__init__.py` files.
- **Reset script.** `scripts/reset_all_containers.sh`:
  - `up -d --wait` instead of `up -d`, so `migrate` no longer races the startup `poetry install`.
  - `poetry sync --extras bakery` before `migrate`, so packages dropped from the lock are removed.
  - `ENABLE_JASMIN` from the caller's environment is passed through by compose interpolation (phase 1).
- **Make target.** `reset-jasmin`: `ENABLE_JASMIN=1 ./scripts/reset_all_containers.sh`, then `synchronise_jasmin` for populate's admin user (look up a stable username in the generator).

## Phase 6: Skill and session setup

- **The skill.** `.claude/skills/jasmin-update/SKILL.md` in Tapir, committed next to `regenerate-api-client`. Short, imperative, no rationale beyond one line per trap.
  - **Prerequisites.**
    - The fcx-jasmin checkout (default `../fcx-jasmin`; ask if absent) is reachable through `additionalDirectories`.
    - Both working trees are clean, and the fork's dev containers are up for its `make check-backend`.
  - **Fork half:**
    1. `git fetch origin upstream`, then branch `sync-upstream-<YYYY-MM-DD>` from `origin/main` and `git merge upstream/main`. Stop on conflicts.
    2. `make check-backend`. Stop on failure.
    3. `make poetry-build`, then commit only the wheel as `new build`, push, `gh pr create`. Don't merge.
  - **Tapir half:**
    1. Point `pyproject.toml` at `https://github.com/FoodCoopX/jasmin/raw/<new-build-sha>/<wheel>`, run `poetry lock` in `web`, and stage `poetry.lock`.
    2. Read the lock diff. For each dropped dependency, grep Tapir for direct imports, and check whether `pyproject.toml` declares it.
    3. Run the wheel diff script (below). If a setting is new, add it to the Jasmin block. If a removed module is imported by Tapir, fix the import. If a `jasmin_compat` target changed, adapt it.
    4. With `web` running Jasmin off (a prerequisite): `docker compose exec -T web poetry sync --extras bakery`, then `make test-fast`, then `make test-jasmin`, then `make reset-jasmin`.
    5. Report only failures, the dropped or added dependencies, and the open PR link.
- **Wheel diff script.** `.claude/skills/jasmin-update/diff_wheels.sh <old-url> <new-url>`:
  - Downloads both wheels into a fresh temp dir.
  - Lists `settings.X` names that only the new wheel reads and Tapir doesn't define (checked in `web` with Jasmin on), and `getattr(settings, "X")` names that only the new wheel reads. Settings Tapir already lacked are left out: most belong to Jasmin features Tapir doesn't run, and the API sweep catches the ones that matter.
  - Leaves out the wheel's `tests/` folders.
  - Lists modules under `apps/` and `core/` that the new wheel lost.
  - Lists every `apps.`/`core.` import in Tapir that no longer resolves.
  - The GitHub compare API caps at 300 files, so diff the wheels instead.
- **Permissions.** `.claude/settings.local.json` (user-local, not committed):
  - `additionalDirectories: ["/var/home/theo/PycharmProjects/fcx-jasmin"]`
  - allow `make test-jasmin`, `make reset-jasmin`, `make test-fast`, `docker compose exec -T web poetry *`, `docker compose exec -T web printenv ENABLE_JASMIN`, the wheel diff script, `gh api repos/FoodCoopX/jasmin/*`, and in the fork `make check-backend`, `make poetry-build` and `make dev-up`, called as `make -C <fork>`.
- **Leftover checkout.** `fcx-jasmin-sync` is a stale worktree from 2026-11-10. Leave it; mention it in the report.

## Verification

- `make test-jasmin`: the new suite passes, including the API sweep with no 5xx. Before the phase 2 fixes, the sweep and the size test fail. Check this once by stashing a fix.
- `make test-fast` with Jasmin off: the suite isn't collected and nothing else changes.
- `make reset-jasmin` from a running instance gives a fresh DB with populate's data, and `synchronise_jasmin` prints no warnings. A second `synchronise_jasmin` creates no new batch.
- Browser: log in as populate's admin and open `/jasmin/`. The Jasmin SPA loads in the iframe without a login page.
- Dry run of the skill without pushing: run the Tapir half against the current pin (`6cf26755`) to confirm every step and command works.
- `act` or a manual `workflow_dispatch` of the new CI job after merge.
