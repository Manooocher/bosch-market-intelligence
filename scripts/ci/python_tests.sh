#!/usr/bin/env bash
# All Python tests, as CI runs them. Needs only Docker.
# Installation phase: with network, runs no test. Test phase: an internal Docker network without a
# route to any other host, with an empty Postgres that is seeded first and removed at the end.
set -euo pipefail

PYTHON=python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
POSTGRES=postgres:15-alpine@sha256:9b8a3e9df409af98166c2faa940273f65a7a09fe4d5639c12027106aaaf3f8c1
ID="market-tests-$$"
WORK="$(mktemp -d)"
export TEST_DB_PASSWORD="dummy_$RANDOM$RANDOM" CI=true
trap '{ docker rm -f "$ID-db"; docker network rm "$ID"; docker volume rm "$ID"; rm -rf "$WORK"; } &>/dev/null || true' EXIT

# A copy without ignored files: a developer's .env never enters a container.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
git ls-files -z --cached --others --exclude-standard | tar --null -T - -c | tar -x -C "$WORK"

echo "== Installation phase"
docker run --rm -v "$ID:/venv" -v "$WORK:/repo:ro" -w /repo "$PYTHON" sh -ec '
    python -m venv /venv
    /venv/bin/pip install -q --require-hashes --only-binary :all: -r requirements.lock
    /venv/bin/pip install -q --no-index -r requirements.txt  # fails if the lock file misses something'

echo "== Test phase"
docker network create --internal "$ID" >/dev/null
docker run -d --name "$ID-db" --network "$ID" --network-alias test-db --tmpfs /var/lib/postgresql/data \
    -e POSTGRES_USER=tester -e POSTGRES_PASSWORD="$TEST_DB_PASSWORD" -e POSTGRES_DB=market_test "$POSTGRES" >/dev/null
timeout 60 sh -c "until docker exec $ID-db pg_isready -q -h 127.0.0.1; do sleep 1; done"

in_test_network() {
    echo "== python $*"
    docker run --rm --network "$ID" --user "$(id -u):$(id -g)" -v "$ID:/venv:ro" -v "$WORK:/repo" -w /repo \
        -e CI -e TEST_DB_HOST=test-db -e TEST_DB_PORT=5432 -e TEST_DB_NAME=market_test -e TEST_DB_USER=tester \
        -e TEST_DB_PASSWORD "$PYTHON" /venv/bin/python "$@"
}
pytest_in_test_network() { in_test_network -m pytest --no-skips -rs "$@"; }  # an option, so it does not depend on CI
in_test_network tests/support/seed_test_database.py
pytest_in_test_network tests -m "not integration"
pytest_in_test_network tests -m integration
pytest_in_test_network crawler/test_infrastructure.py
pytest_in_test_network -m integration  # again on the same database: no test depends on a fresh one
