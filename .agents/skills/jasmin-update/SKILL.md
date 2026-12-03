---
name: jasmin-update
description: Updates Jasmin (the "Kommissionierungsmodul") end to end - merges upstream into the FoodCoopX fork, builds and publishes a new wheel, pins it in Tapir and checks the integration. Use when asked to update Jasmin, pull the latest Jasmin changes, or pin a new Jasmin build.
---

# Update Jasmin

Two repos: the fork `FoodCoopX/jasmin` (checkout `J=/var/home/theo/PycharmProjects/fcx-jasmin`)
and Tapir. Run every step; stop only where a step says so. Never merge the fork's PR.

## Prerequisites

- `$J` exists; if not, ask where the fork's checkout is.
- `git status` is clean in both repos.
- The fork's dev containers are up (`make -C $J dev-up`), `make check-backend` needs them.
- Tapir's containers run with Jasmin off: if `docker compose exec -T web printenv ENABLE_JASMIN`
  isn't `0`, run `docker compose up -d --wait`.

## Fork half

1. Merge upstream on a new branch:
   ```bash
   git -C $J fetch origin upstream
   git -C $J switch -c sync-upstream-$(date +%F) origin/main
   git -C $J merge upstream/main
   ```
   "Already up to date": stop and report that there's nothing to update. Conflicts: stop and
   list them.
2. `make -C $J check-backend`. Stop on failure.
3. `make -C $J poetry-build`. It replaces the wheel at the fork's root. Commit only the wheel:
   ```bash
   git -C $J add -A -- 'jasmin_django_core-*.whl'
   git -C $J commit -m "new build"
   git -C $J push -u origin HEAD
   gh pr create --repo FoodCoopX/jasmin --base main --head <branch> --title "Sync upstream <date>" --body ""
   ```
   Leave any other file the build changed uncommitted and mention it in the report.

## Tapir half

1. In `pyproject.toml`, point `jasmin-django-core` at
   `https://github.com/FoodCoopX/jasmin/raw/<sha of the "new build" commit>/<wheel file name>`.
   Then `docker compose exec -T web poetry lock` and `git add poetry.lock`.
2. Dependencies: `git diff --cached poetry.lock | grep -E '^[-+]name = '`. For each dropped
   package, grep `tapir/` for direct imports and check whether `pyproject.toml` declares it; an
   imported but undeclared package goes into `pyproject.toml`.
3. `.claude/skills/jasmin-update/diff_wheels.sh <old url from git show HEAD:pyproject.toml> <new url>`:
   - new required setting: add it to the `if ENABLE_JASMIN:` block of `tapir/settings/base.py`,
     with Jasmin's default from `$J/jasmin-core/django-core/config/settings.py`;
   - unresolved Tapir import: fix it against the new wheel;
   - lost module: only matters if Tapir imports it (the previous section).

   If Jasmin changed what `tapir/jasmin_integration/jasmin_compat.py` mirrors (login payload,
   auth metadata, localStorage key), adapt it.
4. Checks, in this order (recreating `web` resets its venv to the image's wheel, so sync after):
   ```bash
   docker compose exec -T web poetry sync --extras bakery
   make test-fast
   make test-jasmin
   make reset-jasmin
   ```
   `make reset-jasmin` wipes the local DB and ends with `synchronise_jasmin`; any warning it prints
   is a failure. Containers stay in Jasmin mode afterwards: say so.
5. Report only: failures, dependencies added or dropped, changes made in step 3, the fork PR link.
   Tapir's changes stay uncommitted.
