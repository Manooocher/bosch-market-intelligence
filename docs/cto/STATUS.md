# Status

Last updated: 2026-12-29, third CTO session.

## Phase

Phase 0. The owner approved the roadmap, the `CLAUDE.md` corrections and Tasks A and B (D-024 to D-035). No technical risk is resolved yet.

| Step | State |
|---|---|
| Documentation | In review |
| Task A: environment and database configuration | Not started |
| Task B: CI and test isolation | Not started |
| Task C: four data-integrity risks | **Blocked** until the owner's explicit confirmation (D-035) |

## Verified

- Code is unchanged since the baseline (`bf56bc4`); every finding in `BASELINE.md` is still open.
- No CI. `main` is unprotected. The repository is public, by decision.

## Owner-reported

- An existing server runs the public dashboard; the crawler there is off; no external client depends on the data.
- Credential rotation: proxy NOT CONFIRMED, database NOT CONFIRMED. Treated as not rotated.

## Blocked

- Server facts, the reason crawling stopped, monitor run 1: need authorised read-only access.
- Proxy balance, expiry and Iran exits: need the owner's provider dashboard.
- Bytes per request: needs the canary, after Task C.

## Waiting on the owner

1. Rotate the proxy and database credentials.
2. Protect `main` once CI is green.
3. Authorise Task C.
4. Later: Phase 4 asks for cross-workspace tests, but workspaces arrive in Phase 5. One of the two must move.
