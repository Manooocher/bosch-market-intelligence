# CLAUDE.md

Project instructions for coding agents. Read this fully before changing anything.
Keep this file short and true: if something here stops matching the code, fix this file in the same PR.

## 1. What this product is

A market-intelligence tool for Iranian online stores. A client gives us the address of their store; we read their catalog and prices, match each product to the same product in the wider market, and show:

1. **Price position:** where the store's selling price sits against the market (min, median, number of sellers), and which products need a price change. This is the daily screen.
2. **Shipment margin:** when the client records a purchase invoice for a shipment, landed cost and real margin against the market.

Market data comes from aggregators (Torob today, Emalls and others later) and, later, from standalone stores that are on no aggregator.

Today the code serves one client (Nabkade), one brand (Bosch home appliances) and one source (Torob). The pilot is 4-5 clients in these niches: Renault parts and accessories; computer parts and peripherals; laptops, all-in-ones and mini PCs. After the pilot the product moves to its own VPS.

**The product promise is deterministic, traceable data.** Every number on screen must be reproducible from stored snapshots. No estimated, interpolated, model-generated or "smart" numbers. Price recommendation is a possible future feature, not current scope.

UI language is Persian, RTL. Code, comments, commits and docs are English.

## 2. Architecture map

| Path | Role | Notes |
|---|---|---|
| `crawler/` | Fetches seller lists from a source, computes market stats | Synchronous (`curl_cffi`), writes Postgres through `db/sync.py` (psycopg2) |
| `matcher/` | Maps catalog products to market listings | SKU extraction, scoring, confidence, review queue |
| `api/` | FastAPI, async SQLAlchemy + asyncpg | Routers: market, products, margins, shipments, health |
| `db/models/` | Single source of truth for the schema | Crawler and API share the same Postgres tables |
| `frontend/` | React 18 + TS strict + Vite + Tailwind + TanStack Query | See `frontend/ARCHITECTURE.md` and `frontend/API_CONTRACT.md` |
| `cli/`, `scripts/` | Entry points for cron (`cli.monitor`, `cli.bootstrap`) | |

## 3. Commands

```bash
# backend
pip install -r requirements.txt
python -m pytest tests/ -v                 # test_shipments_integration needs a running Postgres
uvicorn api.main:app --reload              # API on :8000

# frontend
cd frontend && npm install
npm run dev          # Vite on :5173, proxies /api to :8000
npm run lint && npm run test:run && npm run build
```

A change is not done until lint, tests and build pass for every layer it touched. Paste the real command output in your summary; never describe tests as passing without running them.

## 4. Domain rules (do not break these)

**Two prices, two questions. Never mix them.**
- **Store price** is the client's own selling price. Store price vs market = **price position**. It is not profit. Never label it margin, profitable or loss.
- **Purchase price** exists only inside a shipment (`shipment_items.unit_purchase_price_usd`), entered from a purchase invoice. **Margin** = market price - landed cost, computed only in `api/services/shipment_calculator.py`.
- There is no purchase price per catalog item and none should be added.

**Product identity.** Two listings are the same product only if they are the same thing a buyer would receive.
- Identity = brand + normalized SKU / manufacturer part number + the **identity attributes** the niche profile declares (for example: CPU, RAM, storage and GPU for a laptop; colour for a peripheral; manufacturer and original/aftermarket for a car part sharing an OEM number).
- An identity attribute that cannot be read from a listing by an explicit rule is **unknown**, never assumed. A listing with an unknown identity attribute is not linked; it goes to the review queue.
- Collect whatever the source exposes that helps identity (spec fields, variant labels, part numbers) and store the raw source payload, so parsing rules can improve without re-crawling. Identity attributes are static: fetch them once per listing, not on every price refresh.

**Matching is exact or it does not exist.**
- A catalog product is linked to a market product only when the full identity above is equal. No auto-accept on prefix match, token overlap, category similarity or score threshold.
- Fuzzy signals may only rank candidates in the review queue for a human. They never create a link.
- An unmatched product is a valid, visible state. Report **match coverage** per workspace (matched / total). Never raise coverage by loosening the rule.
- SKU rules (patterns, normalization, variant suffixes) are per-niche data, not code.

**Market data is shared; client data is private.**
- Market tables (products, listings, offers, snapshots, stats) have no workspace column. One crawl of a product serves every client that sells it. Never crawl the same product twice in one refresh window because two clients have it.
- Private tables (catalog, store prices, shipments, alert settings, users) carry `workspace_id`. Every query on them is filtered by workspace through one shared dependency, never by hand in each route. Each private endpoint has a test proving another workspace's data is not returned.

**One shop, one offer.** Aggregators are channels, not sellers. An offer belongs to a shop and a product; the source is where we saw it. The same shop seen through two aggregators is one offer. Keep which sources reported it.

**Sellers.** There is no competitor definition yet. All in-stock sellers count. Never drop or pre-filter seller rows at ingest; keep raw offers so filters can be added later without re-crawling.

**Freshness is capacity-bound and always visible.**
- Sources cap how often we can fetch. The scheduler spends a fixed request budget per source per day across products by priority tier; it never promises an interval.
- Every price, statistic and alert carries the time it was fetched. The UI shows data age and never says "live" or "realtime".
- **Cost is a constraint:** USD 13 per client per month for proxy and server together. The proxy is billed by traffic (USD 1.20 per GB at the current discounted rate), so bytes matter as much as request count. The crawler must record bytes sent and received per request and per run. Any change that alters requests per product per day, or response size, must state old and new numbers in the PR.
- Prefer the smallest response that answers the question; never fetch a page or endpoint whose data is not stored.

**Market stats** use in-stock sellers only, after the low-outlier filter. `seller_count` means in-stock sellers; `total_sellers_raw` means everything returned.

**Alerts** are rule-based on stored snapshots.
- First rule, **median shift:** fire when a product's latest median differs by 10% or more from its median in any snapshot fetched within the previous 48 hours.
- Guard (proposed, confirm with owner): both snapshots have at least 3 in-stock sellers.
- An alert stores the rule, both medians, both snapshot ids and the USD rate change over the same window, so it can be re-derived and a market-wide currency move can be told apart from a product-specific one.
- The rule needs at least two snapshots per product inside 48 hours; a refresh tier slower than that cannot raise this alert and the UI must say so.

**Money.** Market prices are stored in **Toman**, even though columns are named `*_price_rial`. `exchange_rate_rial` is Rial per USD; Toman per USD = `exchange_rate_rial / 10`. `*_price_usd` columns hold **USD cents**. Integers or `Decimal` only, no floats. Every new money field names its unit (`_toman`, `_usd_cents`).

**Snapshots are append-only.** `latest_prices` is the only mutable projection.

**Exchange rate** always carries its source and fetch time. A stale or fallback rate is visible in the API and UI, never silent.

**Shipment maths** stays pure and tested. A finalized shipment is immutable.

## 5. Decisions

Decided by the owner (2026-12-28): everything in sections 1 and 4, plus:

- Client catalogs are collected by reading the client's own store site. A new client means a full read of their store.
- Data collection continues with the current crawling approach; more aggregators and standalone stores will be added as adapters.
- Auth must follow standard practice with per-user access levels. Before designing it, review how comparable price-monitoring products structure accounts and roles, and bring a proposal.
- Agents may review and verify each other's work before merge and deploy, with separate permissions (section 8).
- Roles per workspace: owner, admin, analyst, viewer, with "see shipment purchase costs" as a separate permission.
- Production deploys are approved by the project owner. Later this passes to a release agent with a written, structured persona; until that persona file exists in the repo, no agent deploys.

Still open (stop and ask if your task depends on one):

- TODO(owner): Identity attribute list for each pilot niche. Propose it from real sample listings, not from general knowledge.
- TODO(owner): Refresh tiers, once bytes per request are measured.
- TODO(owner): How often a client's own store is re-read.
- TODO(owner): Minimum-seller guard for the median alert (proposed: 3).

## 6. Target model

Vocabulary for all **new** code:

| Today | Target | Scope | Meaning |
|---|---|---|---|
| Nabkade | `workspace` | private | A client business |
| Nabkade product | `catalog_item` | private | A product in the client's own store, with its store price history |
| (none) | `product` | shared | Canonical product: brand + normalized SKU + identity attributes |
| Bosch prefixes, brand id | `niche` profile | shared | SKU rules, identity attribute list and category map, stored as data |
| Torob | `source` | shared | An aggregator or standalone-store adapter behind `crawler/interfaces.py` |
| Torob product | `listing` | shared | A product page on a source |
| Seller | `shop` | shared | A store that sells; identified across sources |
| Seller row | `offer` | shared | One shop's price for one product at one time |
| (none) | `store adapter` | private | Reads a client's own store site into `catalog_item` |

Rules:
- No new identifiers, columns, routes or UI strings containing `bosch`, `nabkade` or `torob` outside adapter and config modules.
- Rename existing names only inside a planned migration task, never as a drive-by edit.

## 7. Hard rules

**Secrets.** Never write real credentials into any tracked file, including `.env.example`, tests, docs and commit messages. Placeholders only. Never print the contents of `.env`.

**Crawler safety.** The crawler talks to third-party services through a paid proxy.
- Never send live requests to a source or a client store from tests, from a dev session, or to "check if it works". Use recorded fixtures in `tests/fixtures/`.
- Do not change rate profiles, delays, batch sizes, proxy or fingerprint behaviour, or add concurrency, unless the task explicitly asks for it.
- Do not run `cli.monitor` or `cli.bootstrap` yourself.
- Rate limits are per-source configuration. A new adapter starts at the most conservative profile.

**Database.**
- Every schema change ships as a migration plus the matching change in `db/models/`. Do not rely on `create_all` to alter existing tables.
- Migrations must be backward compatible with the currently deployed crawler (it runs from cron independently of the API).
- Never run destructive SQL against anything except a local dev database you created.

**API contract.** `frontend/API_CONTRACT.md` and `frontend/src/api/types.ts` change in the same PR as any response shape change. Add fields, deprecate, then remove.

**Frontend.** TypeScript strict, no `any`. Server state through TanStack Query hooks in `src/hooks/`. Every page handles loading, empty, error and stale-data states. Check RTL layout and a 375px viewport for every UI change. Numbers use the helpers in `src/utils/format.ts`.

**Dependencies.** Ask before adding one.

## 8. How to work

1. For anything touching more than about three files, or any schema, matcher, crawler or auth change: write a short plan first (files, migration, risks, test plan) and wait for approval.
2. One concern per PR. Conventional commits (`feat(api): ...`, `fix(frontend): ...`).
3. Write or update tests with the change. Bug fix = failing test first.
4. Report plainly: what changed, what you ran, what failed, what you did not verify. No quality scores, no "production-ready" claims, no new top-level `*_REPORT.md` files.
5. Update docs when behaviour changes. Stale docs are bugs.
6. If the code contradicts this file, say so and ask.

**Agent roles.** Defined in `.claude/agents/`. One agent never holds two of these on the same change. Roadmap, status and the decision log live in `docs/cto/`.

| Role | May | May not |
|---|---|---|
| CTO | Choose and order work inside the current phase, write task briefs, accept or reject a change, keep `docs/cto/` current | Write product code, change sections 4 or 7 without the owner, deploy |
| Builder | Write code on a branch, open a PR | Merge, deploy, touch production data or secrets |
| Reviewer | Read the diff with a fresh context, check it against this file, request changes | Edit the branch it reviews, see the builder's reasoning |
| Release | Merge after CI is green and review approved; deploy only after the owner approves | Change code, approve its own deploy |

CI is the base gate and is not an agent: no merge on red, and no role may edit CI config, tests and the code under test in the same PR to make a check pass. A reviewer's approval never replaces a failing or missing test.

## 9. Ask before you

- change anything in section 4 or section 7
- add a new source, store adapter, background job or docker-compose service
- change auth, roles or workspace scoping
- delete or rename a database column or table
- touch deployment, cron or production data

## 10. Known debt (do not copy these patterns)

- **Matcher breaks the exact-match rule.** `matcher/confidence.py` auto-accepts `sku_prefix` matches and score-threshold matches, and the monitor loads HIGH and MEDIUM. SKU extraction depends on `data/bosch_prefixes.json`.
- **Price position is shown as profit.** `api/routers/margins.py`, the "حاشیه سود" page and `PriceComparisonCards` present `store price - market min` as margin with "سودآور / زیان".
- No authentication, no workspace scoping. CORS allows only GET while shipments use POST/PUT/DELETE.
- `*_price_rial` columns store Toman. Store price is a string parsed on every request.
- Position/margin list is computed in Python over the whole table on each request.
- Schema is created by `create_all` plus two raw SQL files; Alembic is installed but unused.
- Two database access layers (async SQLAlchemy in the API, raw psycopg2 in the crawler).
- Catalogs are loaded from CSV files; there is no store adapter yet.
- Offers are stored per Torob product; there is no shop identity across sources.
- `docker/Dockerfile.api` copies `matcher/data/bosch_prefixes.json`, which does not exist (the file is in `data/`).
- `README.md` still describes the SQLite-era layout.
- No CI.
