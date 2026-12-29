# Status

Last updated: 2026-12-29, third CTO session. Describes `main` at `8d7c25b`.

## Phase

Phase 0: 5 of 15 exit criteria met. **Work is stopped** and waits for the owner (D-035).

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
- Nothing was deployed. Neither the server nor any database with real data was changed.

## Owner-reported

- An existing server runs the public dashboard; the crawler there is off; no external client depends on the data.
- Credential rotation: proxy NOT CONFIRMED, database NOT CONFIRMED. Treated as not rotated.

## Blocked

- Server facts, the reason crawling stopped, monitor run 1: need authorised read-only access.
- Proxy balance, expiry and Iran exits: need the owner's provider dashboard.
- Bytes per request: needs the canary, after Task C.

## Waiting on the owner

1. Protect `main`: pull request required, `ci-passed` required, no bypass, no force push. GitHub cannot enforce a review while every role uses one account; the verdicts are recorded in `DECISIONS.md` instead.
2. Rotate the proxy and database credentials.
3. Authorise Task C.
4. Later: Phase 4 asks for cross-workspace tests, but workspaces arrive in Phase 5. One of the two must move.

## Before any deploy

- `DB_PASSWORD` has no default. The crawler and matcher need it, also when `DB_URL` is set; the API needs one of the two. It is the plain password, not percent-encoded.

## Next task

After authorisation: Risk 1, currency. Its first step records the original results of the two finalized shipments (D-023, D-030).
Small documentation debt: two places in `README.md` still install from `requirements.txt` instead of the lock file.
