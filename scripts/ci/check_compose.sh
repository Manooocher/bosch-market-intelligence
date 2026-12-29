#!/usr/bin/env bash
# Validates both Compose files with `docker compose config`. Starts nothing.
# Never reads a real .env: clean environment, empty env file, and a stub project directory
# whose empty ../.env stands in for the env_file of the api service.
# Compose output holds resolved values, so only our own messages are printed.
set -uo pipefail

docker compose version >/dev/null 2>&1 || { echo "FAIL: docker compose is not available"; exit 1; }

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
STUB="$(mktemp -d)"
trap 'rm -rf "$STUB"' EXIT
mkdir "$STUB/docker"
: > "$STUB/.env"

# config <file> [NAME=value ...]
config() {
    local file="$1"; shift
    env -i PATH="$PATH" HOME="${HOME:-/}" "$@" \
        docker compose --env-file /dev/null --project-directory "$STUB/docker" \
        --profile '*' -f "$file" config --format json
}

PORT_CHECK='
import json, sys
services = json.load(sys.stdin)["services"]
databases = {n: s for n, s in services.items()
             if "postgres" in s.get("image", "") or "pgadmin" in s.get("image", "")}
if not databases:
    sys.exit("no postgres or pgadmin service found")
exposed = [n + " publishes " + str(p.get("published")) + " on " + (p.get("host_ip") or "all interfaces")
           for n, s in databases.items() for p in s.get("ports", []) if p.get("host_ip") != "127.0.0.1"]
sys.exit("; ".join(exposed) or 0)
'

failed=0
report() {  # report <ok|FAIL> <text>
    echo "$1: $2"
    [ "$1" = ok ] || failed=1
}

for name in docker-compose.yml docker-compose.db.yml; do
    file="$ROOT/docker/$name"

    if error="$(config "$file" 2>&1 >/dev/null)"; then
        report FAIL "$name is accepted without DB_PASSWORD"
    elif [[ "$error" == *"DB_PASSWORD must be set"* ]]; then
        report ok "$name is refused without DB_PASSWORD, with a clear message"
    else
        report FAIL "$name is refused without DB_PASSWORD, but not with the expected message"
    fi

    if ! resolved="$(config "$file" DB_PASSWORD=dummy_for_validation 2>/dev/null)"; then
        report FAIL "$name is not valid when only DB_PASSWORD is set"
    elif ports="$(python3 -c "$PORT_CHECK" 2>&1 <<<"$resolved")"; then
        report ok "$name is valid with only DB_PASSWORD set; database ports are on 127.0.0.1"
    else
        report FAIL "$name: $ports"
    fi
done

exit "$failed"
