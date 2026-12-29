# Status

Last updated: 2026-12-29, third CTO session. Describes `main` at `8d7c25b`.

## Phase

Phase 0: 4 of 15 exit criteria met. **Work is stopped** and waits for the owner (D-035).

| Step | State |
|---|---|
| Documentation | Merged, pull request #1 |
| Task A: environment and database configuration | Merged, pull request #2 |
| Task B: CI and test isolation | Merged, pull request #3 |
| Task C: four data-integrity risks | **Not started.** Needs the owner's explicit confirmation |

## Verified

- CI run 52600959455 on `main` at `8d7c25b`: python, frontend, docker, secrets and ci-passed are green. 139 Python tests and 69 frontend tests passed, none skipped; 2 more Python tests are expected failures that prove the network guard.
- No published credential is left in a tracked file. They remain in git history.
- `main` is **not protected**: no branch protection and no ruleset.
- No financial, matching, snapshot or missing-data defect is fixed. Existing tests still assert the wrong currency unit.

## Stated by the CTO, not independently checked

- Nothing was deployed, and neither the server nor a database with real data was changed in this work.

## Owner-reported

- An existing server runs the public dashboard; the crawler there is off; no external client depends on the data.
- Credential rotation: proxy NOT CONFIRMED, database NOT CONFIRMED. Treated as not rotated.

## Blocked

- Server facts, the reason crawling stopped, monitor run 1: need authorised read-only access.
- Proxy balance, expiry and Iran exits: need the owner's provider dashboard.
- Bytes per request: needs the canary, after Task C.

## Waiting on the owner

1. Protect `main`: pull request required, `ci-passed` required, no bypass, no force push. While every role uses one account, GitHub cannot enforce the review, so the Phase 0 criterion "green CI and review" needs a second account or new wording.
2. Rotate the proxy and database credentials.
3. Authorise Task C.
4. Decide on a small fix for the direct run of `crawler/test_infrastructure.py`, which bypasses the test-database guard (R-23).
5. Later: Phase 4 asks for cross-workspace tests, but workspaces arrive in Phase 5. One of the two must move.

## Before any deploy

- `DB_PASSWORD` has no default. Docker Compose, the crawler and the matcher need it, also when `DB_URL` is set; only the API started without Compose accepts `DB_URL` alone. It is the plain password, not percent-encoded.
- An existing container keeps its old port binding until it is recreated, and a new `DB_PASSWORD` does not change an existing volume (R-29; `README.md`).

## Next task

After authorisation: Risk 1, currency. Its first step records the original results of the two finalized shipments (D-023, D-030).
Small documentation debt: two places in `README.md` still install from `requirements.txt` instead of the lock file.
