# Risk register

Updated 2026-12-29. Ordered by the CTO priority list: correct data, isolation and secrets, cost, reversibility, speed.
Evidence is in `BASELINE.md`, criteria in `ROADMAP.md`. This file is public: details that would help an attacker go to the owner directly.

States: **open**, **contained**, **closed**. A risk is closed only with the commit and test that prove it; writing it down is not closing it.
Labels: V verified, O owner-reported, A assumed, B blocked.

| ID | Risk | Label | State | Next action | Needs owner |
|---|---|---|---|---|---|
| R-01 | Exchange rate (Toman per USDT) handled as Rial: landed cost 10x too low, shipment profitability overstated, stored USD prices 10x too high | V | open | Task C, Risk 1 | Authorise Task C |
| R-02 | Original shipment results are not stored; the unit fix or a new run would erase them | V | open | Record them before Risk 1 ships (D-023, D-030) | No |
| R-03 | Rate is not refreshed: shipments still use the rate of 2026-08-16, while the rate on 2026-12-29 was 59% higher | V | open | Store rate with age and source; show it | No |
| R-04 | Market data is from 2026-08-16 and shown without a clear warning | V | open | Visible age; new data only after recovery | Canary approval |
| R-05 | 58 auto-accepted prefix links; 27 show another product's price (local database) | V | open | Task C, Risk 2 | Authorise Task C |
| R-06 | Missing market price shown as 0 and "loss" (138 of 332 products in the local database) | V | open | Task C, Risk 4 | Authorise Task C |
| R-07 | Seller tables mix all past snapshots; worsens with every run | V | open | Task C, Risk 3, before any new run | Authorise Task C |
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
| R-21 | `main` unprotected: a red or unreviewed change can still be merged or pushed. No matcher tests. (CI exists since `8d7c25b`) | V | open | Branch protection; matcher tests with Task C, Risk 2 | **Branch setting** |
| R-22 | Schema is created at start-up, not by migrations; models and live schema differ | V | open | Alembic baseline | No |
| R-23 | Integration tests write to whatever database is configured, and can call an external API | V | **closed for runs through pytest**; open for a direct run of `crawler/test_infrastructure.py` | `tests/test_database_guard.py`, `tests/test_network_guard.py`; pull request #3, `0642e5f`. The direct run needs its own small fix (`CLAUDE.md`, section 10) | Approve the fix |
| R-24 | Published credentials and database ports open on all interfaces in the Compose files | V | **closed** for the files | `tests/test_config_safety.py`, `scripts/ci/check_compose.sh`; pull request #2, `47cfef5`. Still open elsewhere: published values in git history (R-10, R-11), containers created earlier (R-29) | No |
| R-25 | Snapshots of monitor run 1 are missing; cause, date and actor unknown | V / B | open | Investigate backups and logs (D-033) | Server access |
| R-26 | Reason crawling stopped is unknown; the Proxy-Cheap explanation is unproven | O / B | open | Investigate before building on it (D-032) | Server access |
| R-27 | The production database has never been inspected; local findings may not describe it | B | open | Authorised read-only inspection (D-029) | Server access |
| R-28 | The secret scan is a safety net, not proof. It misses common forms: a short, guessable value after `password:`, `db_password=`, `DB_PASSWD=` or `SECRET_KEY=`; any value after `DB_PWD=`, in a sentence or in a table cell; an unquoted value that starts with `<`, `(`, `[`, `%` or a backtick, or has a quote among its first characters; a value that is added in a merge commit and removed later. The list is not complete | V | open | Accepted for now (D-038); reviewers read every diff for credentials; widen the rules in a later task | No |
| R-29 | A container created before `47cfef5` keeps its old port binding until it is recreated, and its volume keeps the old password until it is changed in PostgreSQL | V | open | Recreate or rebind with the owner's approval; the production server is a separate Phase 0 criterion | Approval to touch existing containers |
