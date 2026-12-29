#!/usr/bin/env bash
# All frontend checks, as CI runs them. Needs only Docker. Only `npm ci` has a network.
set -euo pipefail

NODE=node:22-bookworm-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
git ls-files -z --cached --others --exclude-standard frontend | tar --null -T - -c | tar -x -C "$WORK"

in_node() {  # in_node <network> <command>; with CI set, Vitest refuses a forgotten it.only
    echo "== $2"
    docker run --rm --network "$1" --user "$(id -u):$(id -g)" -e HOME=/tmp -e CI=true -v "$WORK/frontend:/app" -w /app "$NODE" sh -ec "$2"
}
in_node bridge "npm ci --no-audit --no-fund"
in_node none "npm run lint"
in_node none "HTTP_PROXY=http://127.0.0.1:1 npm run test:run"  # the network guard must ignore the proxy
in_node none "npx tsc -b"
in_node none "npm run build"
