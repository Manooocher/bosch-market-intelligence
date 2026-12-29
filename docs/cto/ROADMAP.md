# Roadmap

Phases run in order. A phase is finished when every exit criterion is true and verified. Change this file only with the owner's approval.

## Phase 0 — Hygiene

Goal: every later change can be checked and undone.

- [ ] Proxy credentials rotated at the provider (owner). `.env.example` holds placeholders only.
- [ ] Secret scan runs in CI.
- [ ] CI runs on every push: Python tests, frontend lint + tests + build, Docker build.
- [ ] `main` is protected: no merge without green CI.
- [ ] `docker/Dockerfile.api` builds.
- [ ] Alembic baseline matches the live schema; `create_all` no longer runs at startup.
- [ ] Recorded source responses exist under `tests/fixtures/` (captured by the owner from a normal monitor run).
- [ ] Crawler records bytes sent and received per request and per run.
- [ ] A failed or missing monitor run raises an alert. Daily Postgres backup exists and a restore was tried once.
- [ ] `README.md` describes the current system. Self-assessment report files are removed.

## Phase 1 — Truthful for one client

Goal: what the current client sees is correct and correctly named.

- [ ] "Margin" on catalog pages is renamed to price position in API, types and UI; "profitable / loss" removed there.
- [ ] Money columns are named for their unit; store price is an integer.
- [ ] Matcher links only on full identity equality; prefix and score-based auto-accept removed.
- [ ] Match coverage is computed and shown.
- [ ] Review queue has a UI.
- [ ] Raw source payload is stored with each fetch.
- [ ] A labelled set of 100-200 catalog-to-market pairs exists and the matcher is tested against it.

## Phase 2 — Generic model and access

Goal: a second client can exist safely.

- [ ] Schema: `workspace`, `catalog_item`, `product`, `listing`, `shop`, `offer`, `source`, `niche`. Current data migrated as workspace 1 and niche 1.
- [ ] Authentication and the four roles; purchase-cost permission.
- [ ] All private queries go through one workspace dependency; a cross-workspace test exists for every private endpoint.
- [ ] Scheduler spends a daily request budget per source by priority tier.
- [ ] Every price and statistic shows its age in the UI.
- [ ] Measured cost per client per month is known and reported.

## Phase 3 — Pilot

Goal: 4-5 clients using it, one added at a time.

- [ ] Store adapter reads a client's own site into the catalog; structured paths tried before HTML.
- [ ] Niche profiles for Renault parts, computer parts and peripherals, and laptops / all-in-ones / mini PCs, with identity attributes derived from real listings.
- [ ] Median-shift alert (10% within 48 hours) with the currency change stored alongside.
- [ ] Each client onboarded has: coverage shown, zero cross-workspace findings, measured cost at or under USD 13 per month.
- [ ] `docs/ops/DEPLOY.md` exists with a tested rollback.

## Phase 4 — After the pilot

- [ ] Second source (Emalls) as an adapter, with shops de-duplicated across sources.
- [ ] Dedicated VPS.
- [ ] Deploy approval passes from the owner to the release agent, by a recorded decision.
- [ ] Standalone stores that are on no aggregator.
- [ ] Price recommendation: explore only after the data has been trusted by clients for a full month.
