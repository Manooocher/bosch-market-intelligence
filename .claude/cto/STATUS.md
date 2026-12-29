# Status

Last updated: 2026-12-28 (seeded from the initial repository review; not yet verified by a CTO session)

## Phase

Phase 0 — Hygiene. 0 of 10 exit criteria met.

## Waiting on the owner

1. Rotate the proxy credentials at the provider. The values in `.env.example` are in git history.
2. Turn on branch protection for `main` once CI exists.
3. Capture fixture responses from one normal monitor run.
4. Confirm the minimum-seller guard for the median alert (proposed: 3).

## Known facts (from code, 2026-12-28)

- No CI, no auth, no workspace scoping.
- `docker/Dockerfile.api` copies a path that does not exist.
- Matcher auto-accepts prefix and score-threshold matches.
- Catalog pages label price position as margin.
- Crawler does not record bytes per request.
- Schema is created by `create_all`; Alembic is installed but unused.

## Next task

Add CI (Python tests, frontend lint + tests + build, Docker build) and fix the Dockerfile path so the Docker job passes.

## Open questions

- Identity attributes per pilot niche.
- Refresh tiers, once bytes per request are measured.
- How often a client's own store is re-read.
