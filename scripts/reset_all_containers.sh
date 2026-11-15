#!/bin/sh
set -e

rm -f .env.local
docker compose down
docker compose up -d --wait --remove-orphans
docker compose exec web poetry sync --extras bakery
docker compose exec web poetry run python manage.py migrate
docker compose exec web poetry run python manage.py keycloak sync
docker compose exec web poetry run python manage.py parameter_definitions
docker compose exec web poetry run python manage.py populate --reset_all
