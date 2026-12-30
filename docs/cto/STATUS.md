# Status

Last updated: 2026-12-30, fourth CTO session. Describes `main` at `ff8831a`.

## Phase

Phase 0: 5 of 15 exit criteria met. Phase 1: 1 of 16. **Risk 1 (currency) is in progress**, authorised by D-039; work stops after it.

| Step | State |
|---|---|
| Documentation, Task A, Task B | Merged: #1 to #4 |
| Direct run of `crawler/test_infrastructure.py` | Merged, #6 |
| Alembic baseline | Merged, #5 |
| Task C, Risk 1: currency | In progress |
| Task C, Risks 2 to 4 | Stopped until the owner confirms Risk 2 |

## Verified

- CI run 52716930024 on `main` at `ff8831a`: python, frontend, docker, secrets and ci-passed are green.
- `main` is protected by the ruleset `protect-main`: pull request, `ci-passed` and an up-to-date branch are required, nobody can bypass it.
- No financial, matching, snapshot or missing-data defect is fixed yet. Existing tests still assert the wrong currency unit.

## Stated by the CTO, not independently checked

- Nothing was deployed and the server was not touched.
- The owner's local database was not changed: on 2026-12-30 the CTO compared a structure dump with an earlier one (equal) and read `pg_stat_user_tables` (no write counted), in a read-only session.

## Owner-reported

- An existing server runs the public dashboard; the crawler there is off; no external client depends on the data.
- Credential rotation: proxy NOT CONFIRMED, database NOT CONFIRMED. Treated as not rotated.

## Waiting on the owner

1. The permission rule against direct pytest (R-30).
2. Rotate the proxy and database credentials.
3. Until there is a login, the user of a manual rate is a typed name, shown as not verified (D-041). Say so if that is not enough.
4. Later: Phase 4 asks for cross-workspace tests, but workspaces arrive in Phase 5. One of the two must move.

## Scripts to come, each reviewed, shown first and run only after approval (D-039)

1. Give an existing database its Alembic version. **Needed before Risk 1 code is used on it.**
2. Shipments 46 and 47: record the original results, then the linked correction. **The recording is needed before Risk 1 code is used on that database.**
3. Stored USD prices.
4. The 58 prefix links.

## Blocked

- Server facts, the reason crawling stopped, monitor run 1: need authorised read-only access.
- Proxy balance, expiry and Iran exits: need the owner's provider dashboard.
- Bytes per request: needs the canary, after Task C.

## Before any deploy

- `DB_PASSWORD` has no default. Docker Compose, the crawler and the matcher need it, also when `DB_URL` is set. It is the plain password, not percent-encoded.
- The application no longer creates tables, also not a missing one. A new, empty database needs `alembic upgrade head` first. For the server, compare its schema with revision `0001` before this code is installed; until then a missing table would only show at the first query.
- An existing container keeps its old port binding until it is recreated, and a new `DB_PASSWORD` does not change an existing volume (R-29).

Small documentation debt: two places in `README.md` still install from `requirements.txt`, and its Testing section still describes direct pytest.
