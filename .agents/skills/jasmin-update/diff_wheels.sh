#!/bin/bash
# Usage: diff_wheels.sh <old-wheel-url> <new-wheel-url>
# Run from Tapir's root, with the web container up. Lists what a Jasmin update may
# break in Tapir. Jasmin's own tests are left out.
set -euo pipefail

if [[ $# -ne 2 ]]; then
    echo "usage: $0 <old-wheel-url> <new-wheel-url>" >&2
    exit 1
fi

work_dir=$(mktemp -d)
trap 'rm -rf "$work_dir"' EXIT

download() {
    local name=$1 url=$2
    curl -fsSL -o "$work_dir/$name.whl" "$url"
    unzip -q "$work_dir/$name.whl" 'apps/*' 'core/*' -x '*/tests/*' -d "$work_dir/$name"
}
download old "$1"
download new "$2"

required_settings() {
    local dir=$1
    grep -rhoE '\bsettings\.[A-Z][A-Z0-9_]+' "$dir" --include='*.py' \
        | sed 's/^settings\.//' | sort -u
}

settings_with_default() {
    local dir=$1
    grep -rhoE 'getattr\(\s*settings,\s*["'"'"'][A-Z][A-Z0-9_]+' "$dir" --include='*.py' \
        | sed -E 's/.*["'"'"']//' | sort -u
}

modules() {
    local dir=$1
    (cd "$dir" && find apps core -name '*.py') \
        | sed -E 's#/__init__\.py$##; s#\.py$##; s#/#.#g' \
        | sort -u
}

echo "== Settings only the new wheel requires, and Tapir doesn't define =="
comm -13 <(required_settings "$work_dir/old") <(required_settings "$work_dir/new") \
    | docker compose exec -T -e ENABLE_JASMIN=1 -e DJANGO_SETTINGS_MODULE=tapir.settings web \
        poetry run python -c 'import sys
from django.conf import settings
for name in sys.stdin.read().split():
    if not hasattr(settings, name):
        print(name)'

echo
echo "== Settings with a default that only the new wheel reads =="
comm -13 <(settings_with_default "$work_dir/old") <(settings_with_default "$work_dir/new")

echo
echo "== Modules the new wheel lost =="
comm -23 <(modules "$work_dir/old") <(modules "$work_dir/new")

echo
echo "== Tapir imports that no longer resolve =="
grep -rnoE '^\s*(from|import) (apps|core)(\.[A-Za-z0-9_]+)*' tapir --include='*.py' \
    | while IFS=: read -r file line statement; do
        module=$(echo "$statement" | awk '{print $2}')
        path="$work_dir/new/${module//.//}"
        if [[ ! -f "$path.py" && ! -f "$path/__init__.py" ]]; then
            echo "$file:$line $module"
        fi
    done
