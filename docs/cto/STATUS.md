# Status

Last updated: 2026-12-29, first CTO session. Commit `bf56bc4`. Evidence: `docs/cto/BASELINE.md`.

## Phase

Phase 0 — Hygiene. 0 of 10 exit criteria met.

## Stop items (wrong data or exposed secrets, found today)

1. The repository is public and `.env.example:7-10` holds non-placeholder proxy credentials.
2. The exchange rate is Toman per USD but handled as Rial: landed cost is 10x too low, every USD price 10x too high.
3. Seller tables mix all past snapshots; after the next run every product is affected.
4. 138 of 332 products have no market price and are labelled "loss".
5. 58 links are prefix matches; 27 show the price of a different SKU.
6. Finalized shipments change when the rate or market changes.

## Waiting on the owner

1. Rotate the proxy credentials at the provider and make the repository private.
2. Change the database password; the local Postgres listens on all interfaces with the published one.
3. Say whether a production deployment exists and where.
4. Capture fixture responses from one normal monitor run.
5. Turn on branch protection for `main` once CI exists.
6. Confirm the minimum-seller guard for the median alert (proposed: 3).

## Known facts (verified)

- Python: 41 unit tests pass. Integration: 13 pass on real data, 5 of 13 fail on an empty database.
- Frontend: lint, 53 tests and build pass.
- Docker build fails at `docker/Dockerfile.api:19`; steps after that are not verified.
- Newest local market data: 2026-08-16, collected before the outlier filter existed.
- A run makes 333 requests for 303 distinct listings. Bytes are not recorded.
- Failed and interrupted runs are recorded as `completed`.
- No CI, auth, workspace scoping, alerts or fixtures. The matcher has no tests.
- `ROADMAP.md` and `DECISIONS.md` are in `.claude/cto/`, not `docs/cto/`.

## Next task

Remove credentials from tracked files, once the owner has rotated them.
Then CI with a seeded test database, and the Dockerfile path.

## Open questions

- Identity attributes per pilot niche.
- Refresh tiers, once bytes per request are measured.
- How often a client's own store is re-read.
- What happens to shipments already finalized with the wrong rate.
