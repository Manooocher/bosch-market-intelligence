# Roadmap

**State: approved by the owner on 2026-12-29 (D-024, D-027).** Change this file only with the owner's approval. The previous version is in git at `a135d8c`.

A phase is finished when every criterion is true and verified by the CTO. A box is ticked only with evidence: the test or command, and the commit.

## Approved order of work

1. **Security and production containment**: credential handling, environment configuration, production boundaries.
2. **Reproducible, isolated CI** before any major code correction.
3. **Data correctness** before any feature or wider scraping.
4. **Controlled production recovery last**: proxy, crawler restart and production data collection, only after the steps above and approved procedures.

| Step | Content | Gate |
|---|---|---|
| Task A | Environment and database configuration | Own pull request |
| Task B | CI and test isolation | Own pull request, CI green |
| **STOP** | The owner confirms: CI green on `main`, `main` protected, Task C authorised | D-035 |
| Task C | Risk 1 currency, Risk 2 identity, Risk 3 snapshots, Risk 4 missing data | One pull request per risk |

The gate for the start of Task C was D-035, met on 2026-12-30. Inside Task C the conditions of D-039 apply: stop after Risk 1, a new confirmation for Risk 2, and an approved script for each data correction. The Phase 0 items that need the server or the owner stay open beside it and must be met before Phase 3, because production recovery comes last.
Phase 2 is research and needs no code, so it may run beside Phases 0 and 1. All other phases run in order.

## Phase 0 — Security and containment

- [x] No real credential in any tracked file; a missing database password is a clear error (Task A). *`tests/test_config_safety.py`, `scripts/ci/secret_scan.sh`; `8d7c25b`*
- [x] Database and administration ports in the Compose files bind to loopback only (Task A). *`scripts/ci/check_compose.sh`; `8d7c25b`*
- [x] CI runs on every push: Python tests on a seeded throwaway database, crawler infrastructure tests, frontend lint, tests, type check and build, Docker build, secret scan (Task B). *Runs on every push to a pull request and every push to `main`; a branch without a pull request gets no run (D-038). Run 52600959455 on `8d7c25b`*
- [x] Test execution has no route to an external network, and a test proves it (Task B). *True for the test containers of `scripts/ci/python_tests.sh` and `scripts/ci/frontend_checks.sh`, which CI uses; a run outside them has only the guard in the test process. A test proves the missing route for Python (`tests/test_network_guard.py`); for the frontend it comes from `--network none`, and `frontend/src/test/networkGuard.test.ts` proves only the guard (D-038). `8d7c25b`*
- [x] Destructive tests refuse to run on a database that is not marked as a test database (Task B). *`tests/test_database_guard.py`; `8d7c25b`, and `1c294a6` for a direct run of `crawler/test_infrastructure.py`*
- [ ] `main` accepts no merge without green CI and review (owner's setting). *Green CI: enforced by the ruleset `protect-main` since 2026-12-30. Review: a written rule only, GitHub does not enforce it with one account (D-041)*
- [ ] Proxy credentials rotated at the provider (owner). Until verified: not rotated.
- [ ] The database password in production differs from the published one; Postgres is not reachable from outside the server.
- [ ] An anonymous request to any shipment path or any write method is refused; the public market pages still answer 200.
- [ ] The server is inspected without changes: deployed commit, services, database location, schedule, open ports, backups.
- [ ] The technical reason crawling stopped is established from evidence, or recorded as not determinable (D-032).
- [ ] The missing snapshots of monitor run 1 are investigated and the result recorded (D-033).
- [ ] One production backup is stored off the server and was restored once, with row counts compared.
- [ ] An alert reaches the owner when the dashboard is down for 5 minutes.
- [ ] `README.md` describes the current system; old report files are removed.

## Phase 1 — Data and financial correctness

**Risk 1, currency**

- [ ] Original results of the two finalized shipments are recorded before any fix ships (D-023).
- [ ] The rate is Toman per USDT everywhere, with value, unit, source, time, freshness and fallback state. A missing rate fails safely. *D-040 adds: a manual rate in Toman per USD, with source, time and user; an automatic rate older than 24 hours does not finalize a shipment. All of this is met at `6287c8f` (`tests/test_exchange_rate_service.py`, `tests/test_shipments_integration.py`) except the fallback state: no field and no text says that Tabdeal did not answer (R-34)*
- [x] USD to USDT conversion names its assumption and any spread or fee. *Stored with each result and shown: 1 USD = 1 USDT, spread 0. `test_automatic_rate_finalizes_only_when_fresh_and_as_shown`; `6287c8f`*
- [x] Test vector passes: price 100 USD, allocated cost 10 USD, rate 200,000 Toman per USDT taken at 1 USD = 1 USDT with no spread, market 27,500,000 Toman; landed 22,000,000 Toman, profit 5,500,000 Toman, gross margin 20.0%, markup 25.0%. *`test_vector_calculated_by_hand`; `6287c8f`*
- [ ] Both finalized shipments keep their original record and have a linked, corrected calculation, recalculated by the reviewer (D-030).
- [x] A finalized shipment returns identical figures after the rate and market change (test). *`test_finalized_result_never_changes`; `6287c8f`*
- [x] Gross margin and markup are separate fields (D-016). *`tests/test_shipment_calculator.py`; `6287c8f`*

**Risk 2, identity**

- [ ] Zero links exist without full identity equality; the 58 prefix links are in review.
- [ ] Identical listings can be grouped and keep their source ids; conflicting listings stay separate and go to review.

**Risk 3, snapshots**

- [ ] The current seller list contains only the latest valid snapshot and no shop twice; history stays queryable.
- [ ] Any status other than 200 is a failure and never changes a stored price (test per status).
- [ ] A failed, interrupted or halted run is stored as such.

**Risk 4, missing data**

- [ ] No API field returns 0 for a missing price, rate or statistic.
- [ ] Catalog pages say price position, never profit or loss; minimum and median positions are distinguishable.

**Foundation**

- [x] Schema is managed by Alembic; `create_all` no longer runs at start-up. *`tests/test_migrations.py`, `tests/test_config_safety.py`; `ff8831a`. Existing databases get their version by a separate script (D-041)*
- [ ] Every page shows the age of its data.

## Phase 2 — Market and demand intelligence

- [ ] The market research answers its ten questions, or states what evidence is missing.
- [ ] Import status, HS code and duty for each candidate category come from an official source dated within 60 days.
- [ ] At least one direct demand source is in use (for example store searches or orders supplied by a client).
- [ ] Two manufacturer identifier sources are compared on a sample of 100 catalog products; coverage and conflicts are reported.
- [ ] The opportunity model (gates, inputs, evidence levels) is approved by the owner. No weight is in code before that.
- [ ] Each proposed feature has a one-page business case.

## Phase 3 — Crawler and Proxy-Cheap recovery

- [ ] Recorded responses exist and the parser passes on them.
- [ ] The Proxy-Cheap client reads status, usage and prices; a test proves it contains no paid call.
- [ ] Bytes sent and received are stored per request and per run, and compared with the provider's usage.
- [ ] Each listing is fetched once per run.
- [ ] Approved canary: 20 of 20 listings checked by hand for identity, sellers and unit.
- [ ] Measured cost is at or under USD 13 per client per month, server included.
- [ ] One approved full run is stored, with at least 95% of listings fetched.

## Phase 4 — Reliability and access

Targets are proposals; the owner has not confirmed the numbers:

| Measure | Proposed target |
|---|---|
| Dashboard and API availability | 99.5% a month (at most 3.6 hours down) |
| Data loss after a failure (RPO) | 24 hours |
| Time to restore (RTO) | 4 hours |
| Freshness | 90% of tracked listings no older than 4 days |

- [ ] HTTPS on every page.
- [ ] Login with four roles; purchase cost is a separate permission.
- [ ] Every private endpoint has a test that another workspace is refused.
- [ ] Scheduled runs survive a restart, never overlap, and alert on failure or absence.
- [ ] Backup and restore run monthly; deployment has a tested rollback in `docs/ops/DEPLOY.md`.
- [ ] The targets above are measured for 30 days.

## Phase 5 — Expansion

Starts only after the owner accepts Phase 4.

- [ ] Workspace model: `workspace`, `catalog_item`, `product`, `listing`, `shop`, `offer`, `source`, `niche`. Money columns are renamed here, once.
- [ ] A second client is live with no cross-workspace finding.
- [ ] Store adapter, then a second aggregator, then new niches: one at a time.
- [ ] Price or product recommendations only after clients have trusted the data for a full month.

## Unscheduled: carried over from the previous roadmap

Not dropped and not yet placed in a phase. The owner decides where each belongs.

- Price position replaces "margin" in the API and types too, not only on the pages.
- Store price is stored as an integer.
- Match coverage is computed and shown.
- The review queue has a UI.
- The raw source payload is stored with each fetch.
- A labelled set of 100-200 catalog-to-market pairs tests the matcher.
- The scheduler spends a daily request budget per source by priority tier.
- A Postgres backup is taken every day.
- Median-shift alert: 10% within 48 hours, with the currency change stored beside it (D-008).
- Pilot of 4-5 clients, each with coverage shown and measured cost (D-012).
- Current data is migrated as workspace 1 and niche 1.
- A store adapter tries structured data before HTML.
- Standalone stores that are on no aggregator (D-010).
- Shops de-duplicated across sources, so that one shop seen on two aggregators is one offer (D-004).
- Dedicated VPS after the pilot (D-012).
- Deploy approval passes from the owner to the release agent, by a recorded decision (D-011).
