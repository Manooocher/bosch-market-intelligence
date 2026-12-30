# Risk register

Updated 2026-12-30. Ordered by the CTO priority list: correct data, isolation and secrets, cost, reversibility, speed.
Evidence is in `BASELINE.md`, criteria in `ROADMAP.md`. This file is public: details that would help an attacker go to the owner directly.

States: **open**, **contained**, **closed**. A risk is closed only with the commit and test that prove it; writing it down is not closing it.
Labels: V verified, O owner-reported, A assumed, B blocked.

| ID | Risk | Label | State | Next action | Needs owner |
|---|---|---|---|---|---|
| R-01 | Exchange rate (Toman per USDT) handled as Rial: landed cost 10x too low, shipment profitability overstated, stored USD prices 10x too high | V | **closed for the code**; open for stored values | `tests/test_shipment_calculator.py`, `tests/test_monitor_modules.py`; pull request #8, `d0d0239`. Old USD prices are hidden, not corrected. Next: correction script | Approve the script |
| R-02 | Original shipment results are not stored; the unit fix or a new run would erase them | V | open | Correction script records them before Risk 1 code is used on a database that has them (D-023, D-030, D-041) | Approve the script |
| R-03 | Rate is not refreshed: shipments still use the rate of 2026-08-16, while the rate on 2026-12-29 was 59% higher | V | **closed for the code** | `tests/test_exchange_rate_service.py`, `test_automatic_rate_finalizes_only_when_fresh_and_as_shown`; pull request #8, `d0d0239` | No |
| R-04 | Market data is from 2026-08-16 and shown without a clear warning | V | open | Visible age; new data only after recovery | Canary approval |
| R-05 | 58 auto-accepted prefix links; 27 show another product's price (local database) | V | open | Task C, Risk 2 | Confirm Risk 2 (D-039) |
| R-06 | Missing market price shown as 0 and "loss" (138 of 332 products in the local database) | V | open | Task C, Risk 4 | Confirm Risk 2 first (D-039) |
| R-07 | Seller tables mix all past snapshots; worsens with every run | V | open | Task C, Risk 3, before any new run | Confirm Risk 2 first (D-039) |
| R-08 | Unlisted HTTP errors count as success and can overwrite a price with 0 | V | open | Only 200 succeeds, before any new run | No |
| R-09 | Failed or interrupted runs are stored as `completed` | V | open | Store the true state | No |
| R-10 | Proxy credentials were published in this repository | V | open | Rotation NOT CONFIRMED, treated as **not rotated** (D-034) | **Rotate** |
| R-11 | Database password was published in this repository; whether production uses it is unknown | V / B | open | Rotation NOT CONFIRMED, treated as **not rotated** (D-034) | **Rotate** |
| R-12 | No authentication or authorisation; private shipment operations are not separated from public data | V | open | Containment at the reverse proxy, then Phase 4 | Approve containment |
| R-13 | A login must not go live before HTTPS does | A | open | HTTPS before login | Owner's input |
| R-14 | Import eligibility of large appliances is unclear: press reports quote contradicting statements and no official text was obtained | A | open | Obtain the current official notice and tariff table | Customs broker |
| R-15 | Sanctions exposure of suppliers, payment and shipping | A | open | Legal advice before any import recommendation | Lawyer |
| R-16 | The product holds no demand data; seller counts could be mistaken for demand | V | open | Research; ask for store data | Data from Nabkade |
| R-17 | Proxy cost unknown: bytes never recorded | V | open | Record bytes, then canary | Canary approval |
| R-18 | Iran exits, traffic expiry and remaining balance at the provider unknown | B | open | Owner checks the provider dashboard | Yes |
| R-19 | App, database and backups probably share one server; not inspected | A | open | Off-site backup first; redundancy later | Cost approval |
| R-20 | Backups are never pruned correctly; no restore has been tested | V | open | Restore test in Phase 0 | Access |
| R-21 | A red change could be merged, or `main` pushed to directly. GitHub cannot enforce the review, because all roles share one account. No matcher tests | V | **contained**: ruleset `protect-main` since 2026-12-30 (D-040) | Review stays a written rule (D-041); matcher tests with Task C, Risk 2 | No |
| R-22 | Schema was created at start-up, not by migrations; models and live schema differed. A database from before Alembic has no version yet, so migrations cannot reach it | V | **closed for the code**; open for existing databases | `tests/test_migrations.py`, `tests/test_config_safety.py`; pull request #5, `1bf88a1`. Next: adoption script (D-041) | Approve the script |
| R-23 | Integration tests write to whatever database is configured, and can call an external API | V | **closed** | `tests/test_database_guard.py`, `tests/test_network_guard.py`; pull request #3, `0642e5f`; direct run: pull request #6, `b7c7f46` | No |
| R-24 | Published credentials and database ports open on all interfaces in the Compose files | V | **closed** for the files | `tests/test_config_safety.py`, `scripts/ci/check_compose.sh`; pull request #2, `47cfef5`. Still open elsewhere: published values in git history (R-10, R-11), containers created earlier (R-29) | No |
| R-25 | Snapshots of monitor run 1 are missing; cause, date and actor unknown | V / B | open | Investigate backups and logs (D-033) | Server access |
| R-26 | Reason crawling stopped is unknown; the Proxy-Cheap explanation is unproven | O / B | open | Investigate before building on it (D-032) | Server access |
| R-27 | The production database has never been inspected; local findings may not describe it | B | open | Authorised read-only inspection (D-029) | Server access |
| R-28 | The secret scan is a safety net, not proof. It misses common forms: a short, guessable value after `password:`, `db_password=`, `DB_PASSWD=` or `SECRET_KEY=`; any value after `DB_PWD=`, in a sentence or in a table cell; an unquoted value that starts with `<`, `(`, `[`, `%` or a backtick, or has a quote among its first characters; a value that is added in a merge commit and removed later. The list is not complete | V | open | Accepted for now (D-038); reviewers read every diff for credentials; widen the rules in a later task | No |
| R-29 | A container created before `47cfef5` keeps its old port binding until it is recreated, and its volume keeps the old password until it is changed in PostgreSQL | V | open | Recreate or rebind with the owner's approval; the production server is a separate Phase 0 criterion | Approval to touch existing containers |
| R-30 | Agents ran the tests on the owner's machine instead of in the isolated containers, three times by the owner's count. There, only the guard inside the test process protects the network and the local database; once, two connection attempts left the machine, to an address reserved for documentation | V / O | open | Permission rule that denies direct pytest, proposed to the owner (D-040). `test_there_is_no_route_even_without_the_guard` should also check that it is inside the container, not only `CI=true` | Approve the rule |
| R-31 | The code on `main` since `6287c8f` needs revision `0002`. On a database from before Alembic the market overview (with the rate in the header), the health check, the page of a finalized shipment, finalizing and the crawler fail, while drafts still work; seen in the code, not tried | V | open | Do not run this code on an existing database before the adoption script (D-041) | Approve the script |
| R-32 | A shipment can be finalized with a fresh rate and an old market price. The age is shown and stored, but nothing limits it; market prices in the local database are from 2026-08-16 | V | open | Owner decides whether market prices get an age limit too | Decide |
| R-33 | Two people who edit the same draft: the last one wins without a warning, and a copy loaded less than 60 seconds ago counts as current | V | open | Version check on saving, with the login in Phase 4 | No |
| R-34 | When Tabdeal does not answer, an earlier rate is used (to finalize: at most 24 hours old). A rate of a crawler run is named as such; for the last rate of the API process only its time and age show it. `CLAUDE.md` section 4 asks for a fallback state in the API and on the page | V | open | Small pull request: a fallback field, stored with the result, and a text on the page | Allow it, because work is stopped after Risk 1 |

## Resolved debt

Items that left `CLAUDE.md` section 10, with the check that keeps them resolved.

| Item | Test or check | Pull request, commit |
|---|---|---|
| Real credentials in tracked files | `tests/test_config_safety.py` | PR #2, `47cfef5` |
| Default database passwords in `db/` and the Compose files | `tests/test_config_safety.py`, `scripts/ci/check_compose.sh` | PR #2, `47cfef5` |
| Database and pgAdmin ports published on all interfaces | `tests/test_config_safety.py`, `scripts/ci/check_compose.sh` | PR #2, `47cfef5` |
| No CI, no lock file, API image copies a missing path | `.github/workflows/ci.yml` | PR #3, `0642e5f` |
| Integration tests write to any configured database | `tests/test_database_guard.py` | PR #3, `0642e5f` |
| Tests can call the exchange-rate API | `tests/test_network_guard.py`, `frontend/src/test/networkGuard.test.ts` | PR #3, `0642e5f` |
| Direct run of `crawler/test_infrastructure.py` bypasses the guards | `tests/test_database_guard.py` | PR #6, `b7c7f46` |
| Schema created by `create_all` and raw SQL files; models incomplete | `tests/test_migrations.py`, `tests/test_config_safety.py` | PR #5, `1bf88a1` |
| Rate treated as Rial; USD prices and landed cost wrong by a factor of 10 | `tests/test_shipment_calculator.py`, `tests/test_monitor_modules.py` | PR #8, `d0d0239` |
| USD and USDT treated as equal without a stated assumption | `test_automatic_rate_finalizes_only_when_fresh_and_as_shown` | PR #8, `d0d0239` |
| Source and time of the rate lost; hard-coded estimate | `tests/test_exchange_rate_service.py` | PR #8, `d0d0239` |
| Finalized shipment recalculated on every read | `test_finalized_result_never_changes` | PR #8, `d0d0239` |
| Shipment margin was markup | `tests/test_shipment_calculator.py` | PR #8, `d0d0239` |
| Floats in the money code of rates and shipments | `test_no_float_in_money_code` | PR #8, `d0d0239` |
