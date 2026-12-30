# Decision log

Append only. Newest at the bottom. A decision is reversed by a new entry, never by editing an old one.

Format: `D-nnn | date | decided by` then decision, reason, alternatives rejected.

---

**D-001 | 2026-12-28 | owner**
Store price is the client's selling price; comparing it with the market is price position, not margin. Margin exists only in shipments (market price - landed cost). No purchase price is kept per catalog item.
Reason: purchase prices are only known when a purchase invoice is recorded.
Rejected: one "margin" concept for both screens.

**D-002 | 2026-12-28 | owner**
Matching is exact: brand + SKU + the niche's identity attributes. No fuzzy auto-accept. Unmatched is a visible state and coverage is reported.
Reason: the product promise is deterministic, reliable data.
Rejected: confidence thresholds with auto-accept.

**D-003 | 2026-12-28 | owner**
Market data is shared across clients and crawled once per refresh window per product. Client data (catalog, store prices, shipments, users) is private per workspace.
Reason: cost, and two clients selling the same product must see the same market.
Rejected: one deployment and one crawl per client.

**D-004 | 2026-12-28 | owner**
Aggregators are channels. An offer belongs to a shop; the same shop seen on two aggregators is one offer.

**D-005 | 2026-12-28 | owner**
Client catalogs are read from the client's own store site.

**D-006 | 2026-12-28 | owner**
Freshness is bounded by source limits and by cost, not promised. Budget: USD 13 per client per month for proxy and server. Proxy at USD 1.20 per GB (discounted rate).

**D-007 | 2026-12-28 | owner**
No competitor definition for now. All in-stock sellers count; raw offers are always kept.

**D-008 | 2026-12-28 | owner**
First alert: median changes by 10% or more within 48 hours.
Open: minimum-seller guard (proposed 3).

**D-009 | 2026-12-28 | owner**
Roles per workspace: owner, admin, analyst, viewer; seeing shipment purchase costs is a separate permission.

**D-010 | 2026-12-28 | owner**
Data collection continues with the current crawling approach. More aggregators and standalone stores will be added as adapters.

**D-011 | 2026-12-28 | owner**
Agents work in separate roles (CTO, builder, reviewer, release). The owner approves production deploys during the pilot; this passes to the release agent later by a new decision.

**D-012 | 2026-12-28 | owner**
Pilot: 4-5 clients in Renault parts, computer parts and peripherals, and laptops / all-in-ones / mini PCs. Dedicated VPS after the pilot.


---

*Entries D-013 to D-021 record the owner's brief of 2026-12-29.*

**D-013 | 2026-12-29 | owner**
Mission: help businesses in Iran decide what to buy, import and sell, and at what price. Three goals: find profitable purchase and import opportunities; analyse competitors and the market; calculate real landed cost and profitability. Evidence of market demand outranks more endpoints, dashboards or crawled products.
Scope now: Bosch home appliances, Torob, Nabkade. No new niche until the current product meets its exit criteria.

**D-014 | 2026-12-29 | owner**
The repository stays public until the owner announces final release. No active credential may be published. Credentials that were ever published are treated as compromised.
Rejected: making the repository private (CTO recommendation of 2026-12-29).

**D-015 | 2026-12-29 | owner**
Exchange rate contract: **Toman per USDT**, always with value, unit, source, fetch time, freshness and fallback status. USD and USDT are different; a USD invoice converted at a USDT rate records the basis and any spread or fee. Names such as `exchange_rate_rial` and `*_price_rial` are legacy and are not copied into new code.

**D-016 | 2026-12-29 | owner**
Two separate profitability measures, for a selling price P and landed cost C: gross margin = (P - C) / P; markup = (P - C) / C. Shipments show both at market minimum and at market median, labelled as scenarios, never as realised profit. Missing data is shown as missing, never as zero. Extends D-001.

**D-017 | 2026-12-29 | owner**
Product identity needs deterministic evidence. Prefix matches always go to manual review. Conflicting specifications block a link and are recorded. Manufacturer sources outrank retailer listings; Nabkade is not the only SKU source. Several listings of the same verified product feed one canonical product, keeping every listing id and counting each offer once. Extends D-002.

**D-018 | 2026-12-29 | owner**
The public dashboard stays reachable while work continues. Public visitors get approved read-only market data. Shipment data, purchase costs, client data and every write need authorisation.

**D-019 | 2026-12-29 | owner**
The two finalized shipments (ids 46 and 47) are corrected through an auditable revision that keeps the original result and marks it superseded. No business decision was made from the wrong figures.

**D-020 | 2026-12-29 | owner**
Integrate the Proxy-Cheap API for proxy management. No agent buys proxies or bandwidth, enables auto-renewal, or changes or cancels a subscription without explicit approval and a spending limit. The USD 13 limit in D-006 stands.

**D-021 | 2026-12-29 | owner**
Crawling restarts only in this order: fixtures, mocks, canary plan with cost, owner approval, small canary, verification, approval for a wider run.

**D-022 | 2026-12-29 | CTO**
`docs/cto/` is the only home of the CTO documents. `.claude/cto/` was merged into it and removed. `cto-pack/` was removed: all five files were byte-identical to `CLAUDE.md` and `.claude/agents/`. Both remain in git at `a135d8c`.
Session plans live in one file, `docs/cto/PLANS.md`; a finished plan is deleted from it. Because the repository is public, no document names the server address, client amounts or shipment results.

**D-023 | 2026-12-29 | CTO**
Shipment results as shown today are recorded **before** the unit fix ships and before any new monitor run.
Reason: the wrong figures are not stored; they are recalculated on every request from the newest rate and market price. Either event would replace them and D-019 could no longer be met.

---

*Entries D-024 to D-035 record the owner's document "CTO baseline decisions and execution authorization" of 2026-12-29. It overrides conflicting text in earlier reports. Entries marked CTO are recommendations or working choices, not owner decisions.*

**D-024 | 2026-12-29 | owner**
Approved: the corrections to `CLAUDE.md` section 10 and to `ROADMAP.md`. Each correction is checked against the code first. Unresolved issues stay listed as open debt. A resolved issue names its test, change and commit. A reported finding is not written down as verified without independent evidence.

**D-025 | 2026-12-29 | owner**
Unit contract, confirming and extending D-015:
domestic market and store prices are Toman; foreign purchase invoices are USD; the exchange rate comes from the USDT/IRT market and is stored, under an explicit name, as **Toman per USDT**; money arithmetic is `Decimal` or exact integers.
USD and USDT are never silently treated as equal: a conversion of a USD invoice at a USDT rate states the assumption and any settlement spread or fee. Legacy names (`exchange_rate_rial`, `*_price_rial`) are not copied into new code. No destructive schema change is part of the documentation work.

**D-026 | 2026-12-29 | owner**
`docs/cto/` is the official location. The canonical documents are `BASELINE.md`, `STATUS.md`, `ROADMAP.md`, `DECISIONS.md` and `RISK_REGISTER.md`. No duplicates are kept. Shared git history is not rewritten to move files.

**D-027 | 2026-12-29 | owner**
Order of work: (1) security and production containment; (2) reproducible, isolated CI before major code corrections; (3) data correctness before any feature or wider scraping; (4) controlled production recovery last, after security checks, CI, test isolation and approved procedures. No full production crawl in the current sequence.

**D-028 | 2026-12-29 | owner**
Two rules join `CLAUDE.md` section 7. **A:** the tracked `.env.example` is the canonical list of environment variable names; agents never open `.env`. **B:** the test suite fails on any attempt to reach an external network, in every kind of test and subprocess; loopback and dedicated internal test containers are allowed; dependency installation and image builds may use registries, test execution may not; an automated test proves the block. Under A, application code may still load its environment through dotenv.

**D-029 | 2026-12-29 | owner**
The product is in preparation. No external client is known to make commercial decisions from it. The server and its public dashboard are treated as production-like assets: not stopped, restarted, rebuilt, reconfigured or overwritten during the baseline and CI work. The local database is not assumed to be the production database. Claims about the server need authorised, non-destructive inspection.

**D-030 | 2026-12-29 | owner**
No purchase, import, pricing or sales decision was made from the shipment margins. All affected historical results are still treated as financially unreliable.
Correction policy for the two finalized shipments, extending D-019: keep the original inputs, finalization time and stored exchange rate unchanged; flag the original result as computed with an incorrect exchange-rate implementation; store independently verified corrected values beside it, linked to it, with correction time, method, rate source and provenance; show clearly which is which. Use the original business inputs and recorded market evidence, never today's rate or prices. Where evidence is missing, say so; never invent it. The work is auditable and reversible. No production value changes in the current sequence.

**D-031 | 2026-12-29 | owner**
The repository stays **public** until final release, confirming D-014. This is not an open question. Previously published credentials must be revoked or rotated.

**D-032 | 2026-12-29 | owner**
Crawling stopped after 2026-08-16. The owner reports that Proxy-Cheap API integration is needed to restart it; the technical root cause is **not confirmed** and is to be investigated across credentials, account, traffic, configuration, network, source responses, rate limits, database and scheduling. No paid order and no live crawl as part of this work.

**D-033 | 2026-12-29 | owner**
Monitor run 1 reports two processed products and has no snapshot rows. The reason, date and actor are unknown. Investigate backups, PostgreSQL logs, earlier database copies, migration and cleanup history. No speculation about people. Nothing is restored without explicit approval; if recovery is possible, present the original records and a separate restoration plan.

**D-034 | 2026-12-29 | owner**
Proxy credentials and database credentials are recorded as **NOT CONFIRMED, treated as NOT ROTATED**, until verified. Everything previously published is treated as compromised. Credentials are never requested or sent through chat.

**D-035 | 2026-12-29 | owner**
Execution authorised: documentation, then Task A (environment and database configuration), then Task B (CI and test isolation), one at a time, each in its own pull request with builder, reviewer, CTO and release roles. No production deployment, migration or Proxy-Cheap work.
After A and B the work **stops**. Task C (currency, identity, snapshots, missing data; one pull request per risk) starts only when the owner explicitly confirms in the conversation that CI is green on `main`, `main` is protected, and Task C is authorised.

**D-036 | 2026-12-29 | CTO**
Nothing is merged into `main` before CI exists and is green. The three pull requests are stacked: documentation, on it Task A, on it Task B. They are reviewed one by one and merged from the top down: B into A's branch, then A into the documentation branch, then that into `main`. Each merge brings the workflow with it, so each pull request has its own green run on its latest commit before it is merged. Each merge also creates a new head, so the reviewer approves that head again, after confirming that its files equal the ones already approved and nothing else was added. Merge commits are used, not squash, to keep file history.
The last pull request therefore carries all three changes into `main`. Each concern still has its own pull request, diff and review; the last steps only move approved commits and add no edits, so nobody changes CI, tests and code together to make a check pass.
Reason: secret scanning cannot pass before Task A, and Task A has no CI before Task B.
Rejected: merging the first two without CI. That needs an exception to `CLAUDE.md` section 8 and to the release role, which only the owner can give.

**D-037 | 2026-12-29 | CTO**
Reconciliation of the old and new roadmaps. Sixteen items of the previous roadmap were not covered by the approved one. They are listed at the end of `ROADMAP.md` as unscheduled instead of being dropped.
`PLANS.md` (D-022) and `docs/research/` are working files, not canonical documents, and stay unpublished until the owner asks for them. The canonical documents do not depend on them.

**D-038 | 2026-12-29 | CTO**
The documentation, Task A and Task B are accepted. Written record of the verdicts, because all roles share one GitHub account and GitHub shows no review:

| Change | Pull request | Commit approved by the reviewer and accepted by the CTO |
|---|---|---|
| Documentation | #1 | `b007665` |
| Task A | #2 | `47cfef5` |
| Task B | #3 | `0642e5f` |
| Stacked merges (D-036) | #2, #1 | `36cf4e7`, `85e5a64`: same tree as `0642e5f` |

Merged into `main` as `8d7c25b`; CI run 52600959455 on that commit is green in all five jobs.
Accepted limits:
- The secret scan misses common forms of a password, above all short, guessable ones (R-28). A green scan does not prove that a change has no credential.
- The guards inside the test process do not stop native programs other than `curl_cffi` and `libpq`, nor Python started with `-I`, `-S` or `-E`. Only the container network stops those.
- A direct run of `crawler/test_infrastructure.py`, without pytest, bypasses both guards and writes to the configured database (R-23). The matching Phase 0 criterion stays open.
- CI runs on every push to a pull request and every push to `main`, not on a branch without a pull request. The CTO counts the criterion "CI runs on every push" as met on that reading; the owner may reject it.
- Tests have no route to an external network only inside the test containers that CI uses. The CTO counts the criterion "no route to an external network" as met on that reading; the owner may reject it.

Work stops here (D-035).

**D-039 | 2026-12-30 | owner**
The three confirmations of D-035: CI is green on `main` at `478796d`; `main` is protected (pull request and `ci-passed` required, no bypass); Task C is authorised, with four conditions.
1. Before Risk 1: one pull request for the Alembic baseline (no schema change, `create_all` gone from start-up) and one small pull request for the direct run of `crawler/test_infrastructure.py` (R-23).
2. Task C changes code and tests only. No pull request changes data in an existing database, local or server. Each data correction (the 58 prefix links, the USD columns, the two finalized shipments) is a separate reviewed script with a backup step, shown to the owner first and run only after the owner approves it.
3. Work stops after Risk 1 is merged, with a report. Risk 2 needs a new confirmation.
4. `CLAUDE.md` does not grow: what is resolved leaves section 10.

**D-040 | 2026-12-30 | owner**
- The owner protected `main` with the ruleset `protect-main`: pull request and `ci-passed` required, branch up to date, no force push, no deletion, no bypass. The ruleset is not changed after this, for any reason.
- A shipment is finalized with an automatic rate at most 24 hours old, or with a manual rate: the user enters Toman per USD, stored with source `manual`, time and user. Either can finalize. Never a silent fallback.
- Free disk space is checked before each test run; under 3 GB the run does not start.
- Tests are to run only through `scripts/ci/python_tests.sh`. A permission rule that enforces this is proposed by the CTO and applied only after the owner has seen it.

**D-041 | 2026-12-30 | CTO**
The two pull requests before Risk 1 are accepted, and #4, which recorded Tasks A and B. Written record of the verdicts (see D-038 for the reason):

| Change | Pull request | Commit approved by the reviewer and accepted by the CTO |
|---|---|---|
| Record of Tasks A and B | #4 | `d63d343` |
| Direct run of `crawler/test_infrastructure.py` is refused | #6 | `b7c7f46` |
| Alembic baseline | #5 | `1bf88a1`; again as `028813e` after `main` was merged into it, same tree as a clean merge |

`main` is `ff8831a`; CI run 52716930024 on it is green in all five jobs.
- **Protection of `main`.** When D-039 was given, GitHub still showed no protection, so nothing was merged. The ruleset was created on 2026-12-30 at 08:38 UTC; #6 and #5 were merged after that. It asks for no approval: all roles share one account, so GitHub cannot enforce the review, and review stays a rule of `CLAUDE.md` section 8. It also requires resolved review threads and an extra approval for unattributed changes; neither stopped these merges.
- **A database from before Alembic** keeps working with this code, but `alembic upgrade` refuses it. Giving it a version is a write to an existing database, so it needs its own reviewed script under D-039: backup, automatic comparison of the structure, then the version. The code of Risk 1 needs a new table, so **that script must run before Risk 1 code is used on any existing database**, local or server. Rejected: manual steps in `README.md`. Two reviews showed that a person who copies them can mark a database whose comparison failed.
- **The original results of shipments 46 and 47** (D-023) are recorded by their correction script, before Risk 1 code is used on that database. That is what "before any fix ships" means in `ROADMAP.md`. Merging Risk 1 does not touch them.
- **Automatic and manual rates differ in kind.** An automatic rate is Toman per USDT and needs the assumption 1 USD = 1 USDT. A manual rate is Toman per USD and needs none. Both are stored as such.
- **The user of a manual rate is a typed name** until there is a login. It is shown as not verified. The owner asked for the user to be stored and may reject this reading.

**D-042 | 2026-12-30 | CTO**
Risk 1 is accepted. Written record of the verdicts (see D-038 for the reason; from #8 on they are also comments on the pull request):

| Change | Pull request | Commit approved by the reviewer and accepted by the CTO |
|---|---|---|
| Record of the start of Task C | #7 | `30c7392` |
| Risk 1: currency, manual rate, stored shipment results | #8 | `d0d0239`, after two returns |

`main` is `6287c8f`; CI run 52739536295 on it is green in all five jobs. **Work stops here** until the owner confirms Risk 2 (D-039).

Readings of the CTO that the owner has not stated and may reject:
- The 24 hours count from the fetch at the source (for a crawler run: from its start), not from the moment the rate is shown. A rate more than 60 seconds in the future has an unknown age and is not accepted.
- When Tabdeal does not answer, the newest rate that was really fetched there is used: the last one of the API process or the one of a crawler run. Over 24 hours old it is still shown and used for the preview, with a warning, but it cannot finalize. A rate of a crawler run is named as such on the page. The last one of the API process looks like a normal answer: only its time and age show that it is older. **Nothing says that Tabdeal did not answer.** Whether this respects "Never a silent fallback" is for the owner to judge; the CTO reads it as a gap (R-34) and leaves the exit criterion open.
- The manual rate has its own suffix `_toman_per_usd` (`CLAUDE.md` section 4).
- "Save and finalize" left the form. Finalizing cannot be undone, so the user first sees the result.
- Finalizing stores the result that the user saw. When the value of the rate, the items, the costs or the market prices changed in between, it is refused and the new result is shown. The same value from another source is not refused; the stored row names the source that was used.
- The age of the market price is shown but does not block finalizing.

The size limit of the brief was raised from 1,400 to 3,150 changed lines, because the owner wants one pull request per risk. The first review read it commit by commit, the second read the corrections and the whole change once, the third read the last corrections.
