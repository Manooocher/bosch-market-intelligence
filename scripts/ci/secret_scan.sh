#!/usr/bin/env bash
# Secret scan of the committed files and, with a range such as origin/main..HEAD, of the added commits.
# Older history is not scanned: it is known to hold published values (docs/cto/DECISIONS.md, D-034).
set -euo pipefail

GITLEAKS=zricethezav/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

scan() {  # scan <dir|git> <path> [options]
    docker run --rm --network none --user "$(id -u):$(id -g)" -v "$(realpath "$2"):/scan:ro" \
        -v "$PWD/.gitleaks.toml:/config.toml:ro" "$GITLEAKS" "$1" /scan -c /config.toml --redact --no-banner "${@:3}"
}

echo "== Self-test: every planted value is found, no placeholder is"
mkdir "$WORK/self-test" "$WORK/tree"
plant() { printf "$1\n" "$2" "$3" >> "$WORK/self-test/planted.txt"; }  # values never stand in this file
fake="invented$RANDOM"
plant '%s=%s' TOROB_PROXY_PASS "$fake"
plant '%s=%s' DB_PASSWORD "$fake"
plant '# %s: %s' DB_PASSWORD "$fake"
plant '  %s: %s' POSTGRES_PASSWORD "$fake"
plant '  %s: ${X:-%s}' POSTGRES_PASSWORD "$fake"
plant 'os.getenv("%s", "%s")' DB_PASSWORD "$fake"
plant 'postgresql://%s:%s@db.example/market' someone "$fake"
planted="$(wc -l < "$WORK/self-test/planted.txt")"
for value in your_db_password change_me_password dummy_value '${X}' '${X:?must be set}'; do
    plant '%s=%s' DB_PASSWORD "$value"
done
report="$(scan dir "$WORK/self-test" --report-format json --report-path - 2>/dev/null || true)"
found="$(grep -o '"StartLine": [0-9]*' <<< "$report" | sort -u | grep -o '[0-9]*' | sort -n | xargs)"
[ "$found" = "$(seq -s ' ' "$planted")" ] || { echo "FAIL: lines found: $found; expected 1 to $planted"; exit 1; }
[[ "$report" != *"$fake"* ]] || { echo "FAIL: the report is not redacted"; exit 1; }
echo "ok: $planted of $planted found, output redacted"

echo "== Committed files"
git archive HEAD | tar -x -C "$WORK/tree"
scan dir "$WORK/tree"

if [ $# -gt 0 ]; then
    count="$(git rev-list --count "$1")"  # stops here if the range is not valid: gitleaks would report no leaks
    echo "== $count commits in $1"
    scan git . --log-opts="$1"
fi
