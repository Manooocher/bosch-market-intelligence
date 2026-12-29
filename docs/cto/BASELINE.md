# Baseline

- **Date:** 2026-12-29
- **Commit inspected:** `bf56bc47f84a5eb4c7fbad501d604da468f507da` (`main`, equal to `origin/main`)
- **How:** every tracked source file read; commands run in a `git archive` copy with no `.env`; the local project database queried in read-only sessions; API behaviour probed on a clone of that database in a throwaway container (removed afterwards).
- **V** = VERIFIED (ran it or read it). **NV** = NOT VERIFIED, reason given.
- "Local DB" is the `torob_postgres` container on this machine. It may not be the production database.

## What could not be verified

| Item | Reason |
|---|---|
| Whether the committed proxy credentials still work | Would need a live request |
| Whether the Docker image builds past `docker/Dockerfile.api:19` | With the path corrected in a scratch copy, `apt-get` could not reach `deb.debian.org` from the build container |
| Fields and size of a real Torob sellers response | No recorded response in the repository; no live requests allowed |
| That Torob prices are Toman, from the source itself | Inferred from magnitude and earlier bug-fix notes; no fixture |
| Tabdeal's own definition of the `USDTIRT` unit | No official document found; unit inferred from magnitude (section 4) |
| Production host, its cron, its database, its reverse proxy | Nothing in the repository describes them |
| Contents of `.env`; whether `DB_URL` and `DB_*` agree there | Not to be opened |
| Whether port 5432 is reachable from outside this machine | Firewall state needs root |
| Rendered pages, RTL, 375px viewport | No browser used; UI findings come from code and API responses |
| Python dependency vulnerabilities | No audit tool run |

**Requests that left this machine:** one GET to the Tabdeal exchange-rate API, by accident, from an API process under test (the block on outbound HTTP was incomplete). Nothing was sent to Torob or a client store, and the paid proxy was not used.

---

## 1. What runs

| Check | Command | Result | Last lines of output |
|---|---|---|---|
| Install (Python 3.12.3) | `pip install -r requirements.txt` | V exit 0 | `Successfully installed Mako-1.4.3 ... ` |
| Python unit tests | `python -m pytest tests/ -v --deselect tests/test_shipments_integration.py` | V pass | `41 passed, 13 deselected in 4.46s` |
| Integration, empty Postgres 15 | `python -m pytest tests/test_shipments_integration.py -v` | V **fail** | `5 failed, 8 passed in 15.34s` |
| Integration, clone of local DB | same | V pass | `13 passed in 6.31s` |
| Crawler infrastructure tests | `python -m pytest crawler/test_infrastructure.py -q` | V pass | `10 passed in 0.80s` |
| Frontend install | `npm ci` | V exit 0 | `30 vulnerabilities (15 moderate, 10 high, 5 critical)` |
| Frontend lint | `npm run lint` | V pass | `> eslint .` (no findings) |
| Frontend tests | `npm run test:run` | V pass | `Test Files 7 passed (7)`, `Tests 53 passed (53)` |
| Frontend build | `npm run build` | V pass | `✓ built in 27.66s` |
| Docker build | `docker build -f docker/Dockerfile.api .` | V **fail** | `COPY matcher/data/bosch_prefixes.json ...: "/matcher/data/bosch_prefixes.json": not found` |

- The 5 integration failures need rows that only exist in the real dataset: a `monitor_runs` rate and SKU `BGL8PRO5` (`tests/test_shipments_integration.py:86`, `:145-158`). CI on an empty database will be red until they are seeded. V
- The integration tests run `DELETE` and `INSERT` on whatever `DB_HOST`/`DB_PORT` point to (`tests/test_shipments_integration.py:62-83`). On this machine that is the project's real local database. V
- `requirements.txt:5-27` uses only `>=`. The existing `venv` has FastAPI 0.141.1; a fresh install today gives 0.170.1. V

## 2. Local state git does not show

| Path | Size | Records | Last modified |
|---|---|---|---|
| `data/bosch_products_links.final.csv` (market catalog) | 2.4 MB | 7,053 | 2026-07-31 |
| `data/nabkade_products.csv` (client catalog; root symlink points here) | 121 KB | 435 | 2026-08-03 |
| `data/torob.sqlite3` | 8.6 MB | `products` 8,765; `crawl_state` 133 | 2026-07-31 |
| `data/review_queue.csv` | 110 KB | 96 | 2026-08-16 |
| `data/matcher_qa_report.md` | 20 KB | - | 2026-08-16 |
| `data/metrics.json` | 425 B | last run only | 2026-08-16 |
| `data/logs/application.log`, `error.log` | 27 KB, 5 KB | 5 errors, 5 warnings | 2026-08-16 |
| `data/backups/` | 788 KB | 8 dumps (6 on 08-11, 2 on 08-16) | 2026-08-16 |
| `data/cookies`, `data/daily`, `data/recovered` | empty | 0 | 2026-08-10 |
| `.env` (mode 0664) | 1.7 KB | not opened (see note) | 2026-09-07 |
| `frontend/.env.production` | 35 B | 1 line; name `VITE_API_URL` only | 2026-08-12 |
| `frontend/dist` | 976 KB | build output | 2026-09-08 |
| `venv`, `frontend/node_modules` | 324 MB, 238 MB | - | - |

Note: variable **names** in `.env` were listed once with `grep`, no values shown. That still opened the file, against the session rule.

**Local DB** (volume `docker_pgdata`, container created 2026-08-10):

| Table | Rows | Table | Rows |
|---|---|---|---|
| `watch_list` | 435 | `monitor_runs` | 2 (ids 1 and 6) |
| `latest_prices` | 332 | `product_status` | 305 |
| `market_snapshot` | 332 (all run 6) | `proxy_sessions` | 32 |
| `seller_snapshot` | 3,232 | `shipments` / `items` / `costs` | 2 / 4 / 4 (both finalized) |
| `match_candidates` | 5,512 | `migration_log` | 1 |
| `review_queue` | 96 | `monitor_log` | 0 |

- Newest market data: **2026-08-16**, 135 days old. V
- Run 6 finished before the price floor and outlier filter were committed (`a995c67` 2026-08-17, `3f993f0` 2026-08-17). **No stored statistic was produced by the code at HEAD.** 75 stored seller rows, in 41 snapshots, have a price of 1,000 or less. V
- Run 1 reports 2 products succeeded but has no snapshots: snapshot rows have been deleted at least once. V

## 3. Claim check

### CLAUDE.md section 2

| Claim | Verdict | Evidence |
|---|---|---|
| Crawler synchronous, `curl_cffi`, writes through `db/sync.py` | Confirmed | `crawler/http_client.py:14`, `crawler/monitor_db.py:12` |
| Matcher: SKU, scoring, confidence, review queue | Confirmed | `matcher/main.py:90-130` |
| API: FastAPI, async, five routers | Confirmed | `api/main.py:45-49` |
| `db/models/` is the single source of truth | **Wrong** | CHECK constraints, `idx_shipments_status`, `migration_log` exist only in SQL (section 5) |
| Crawler and API share the same tables | Partly | Same tables, but the API honours `DB_URL` and the crawler ignores it (`db/base.py:10-13`, `db/sync.py:21-30`) |
| Frontend stack | Confirmed | `frontend/package.json` |
| `cli/`, `scripts/` are cron entry points | Partly | Scripts are not executable, call `python` (absent from PATH here), and no cron or timer exists here |
| `docs/cto/` holds roadmap, status, decisions | **Wrong** until today | They are in `.claude/cto/`; `docs/` did not exist |

### CLAUDE.md section 4

| Claim | Verdict | Evidence |
|---|---|---|
| Purchase price only inside a shipment | Confirmed | `db/models/__init__.py:263`; no such catalog column |
| Margin computed only in `shipment_calculator.py` | **Wrong** | Also `api/routers/margins.py:25-52`, `api/routers/products.py:67-70`, `api/services/__init__.py:61-78` |
| Store price vs market is never labelled margin or loss | **Wrong** | Section 9 |
| Identity = brand + SKU + attributes; unknown goes to review | **Not implemented** | No attribute is read; brand is not required (`matcher/confidence.py:99-114`) |
| Raw source payload stored | **Not implemented** | Only parsed fields plus `more_info` (`crawler/seller_parser.py:316-340`) |
| Matching is exact | **Wrong** | Section 6 |
| Unmatched is visible, coverage reported | **Wrong** | Coverage only in a local report, and it counts 96 rejected rows as matched (`matcher/store.py:39`, `matcher/qa.py:61`) |
| SKU rules are data, not code | Partly | Prefixes are data; the pattern, length and suffix rules are code (`matcher/sku.py:44-59`, `:89-122`) |
| Market tables are independent of a client | **Wrong** | `market_snapshot.nabkade_product_id` NOT NULL (`db/models/__init__.py:21`); it is the primary key of `latest_prices` (`:96`) |
| Same product never crawled twice in one window | **Wrong** | Loop is per catalog row (`crawler/monitor_db.py:266-282`); run 6 made 332 fetches for 303 listings |
| Workspace scoping on private tables | **Not implemented** | No such column or dependency |
| One shop, one offer | **Not implemented** | Shop id is Torob's; a shop's second offer is dropped (`crawler/seller_parser.py:252`) |
| Seller rows never dropped at ingest | **Wrong** | Price limits (`crawler/seller_parser.py:124-136`), duplicate shop (`:252`), out-of-stock-only listings (`crawler/monitor.py:283-288`) |
| Freshness visible; UI never says "live" | **Wrong** | `Header.tsx:44` shows `لحظه‌ای`; list and position pages show no age |
| Bytes recorded per request | **Not implemented** | `crawler/metrics.py:26-44` |
| Stats: in-stock, after outlier filter | Confirmed in code | `crawler/monitor.py:280-298`; not true of stored data (section 2) |
| `total_sellers_raw` = everything returned | **Wrong** | Counted after price rejection and de-duplication (`crawler/monitor.py:268-277`) |
| Alerts | **Not implemented** | No code |
| `*_price_rial` holds Toman | Confirmed | Section 4 |
| `exchange_rate_rial` is Rial per USD | **Wrong** | It holds **Toman** per USD (section 4) |
| `*_price_usd` holds USD cents | Partly | Cents, but 10 times too high |
| No floats for money | **Wrong** | `api/services/exchange_rate.py:62`, `api/schemas/shipments.py:13,21`, `api/routers/products.py:35` |
| Snapshots append-only | Confirmed in code | Rows were removed by hand (section 2) |
| Exchange rate source and age never silent | **Wrong** | Section 4 |
| Shipment maths pure and tested | Confirmed | `api/services/shipment_calculator.py`, 10 tests |
| A finalized shipment is immutable | **Wrong for what is shown** | Section 8 |

### CLAUDE.md section 10 and STATUS "Known facts"

| Claim | Verdict | Evidence |
|---|---|---|
| Matcher auto-accepts `sku_prefix` | Confirmed | `matcher/confidence.py:107-114`; 58 of 332 crawled links |
| Matcher auto-accepts by score threshold | Partly | Branch exists (`matcher/confidence.py:115-118`) but is unreachable: without a SKU the maximum score is 0.30 (`matcher/scorer.py:18-24`), the threshold 0.60 |
| Monitor loads HIGH and MEDIUM | Confirmed | `crawler/monitor_db.py:276-277` |
| Price position shown as profit | Confirmed | Section 9 |
| No auth, no workspace scoping, CORS GET only | Confirmed | `api/main.py:36-42` |
| Store price is a string parsed per request | Confirmed | `api/routers/margins.py:15-22`, `api/routers/products.py:54-59` |
| Position list computed in Python over the whole table | Confirmed | `api/routers/margins.py:84-110` |
| `create_all` plus two SQL files; Alembic unused | Confirmed | `api/main.py:19`, `db/sync.py:44-55`; no Alembic import |
| Two database access layers | Confirmed | `db/base.py`, `db/sync.py` |
| Catalogs come from CSV | Confirmed | `matcher/main.py:34-35` |
| Offers stored per Torob product | Partly | Per snapshot, and a snapshot is per catalog row |
| Dockerfile copies a missing path | Confirmed | `docker/Dockerfile.api:19`, build run |
| README describes the SQLite era | Confirmed | Also says the tool compares with *purchase* prices (`README.md:7`) |
| No CI | Confirmed | No `.github/`; `main` is not protected |
| Crawler does not record bytes | Confirmed | `crawler/metrics.py:26-44` |
| Proxy values are in git history | **Understated** | Also at HEAD, and the repository is **public** (section 11) |

## 4. Life of a price

| # | Where | What happens | Unit held | Unit the name says |
|---|---|---|---|---|
| 1 | Torob `/base-product/sellers/` field `price` | Integer | Toman (NV at source) | - |
| 2 | `crawler/torob.py:64-75`, `crawler/http_client.py:107-119` | Fetch, JSON decode | Toman | - |
| 3 | `crawler/monitor.py:262` | Takes `results` only | Toman | - |
| 4 | `crawler/seller_parser.py:103-138` | Rejects below 100,000 and above 10,000,000,000 | Toman | **Rial**; the limits were written for Rial, so the floor is 10 times higher than intended |
| 5 | `crawler/seller_parser.py:252` | Keeps the first row per shop | Toman | `price_rial` |
| 6 | `crawler/monitor.py:280-295` | In-stock only, above 0, then drops prices under 5% of median if 3 or more | Toman | `prices_rial` |
| 7 | `crawler/statistics.py:40-55` | Average and even-count median use floor division | Toman | "Rial prices" (`:4`) |
| 8 | `crawler/monitor.py:310-313`, `crawler/currency.py:97-108` | `toman * 10 * 100 / rate` | USD cents, **10 times too high** | USD |
| 9 | `crawler/monitor_db.py:83-129`, `:172-222` | Insert snapshot, upsert latest | Toman | `*_price_rial` |
| 10 | `api/routers/products.py:61-95`, `api/routers/margins.py:25-52` | `store - market`, divided by store price | Toman, % of store price | `margin_vs_*_rial` |
| 11 | `frontend/src/api/mappers.ts:29-39` | `is_profitable = margin > 0` | Toman | `_rial` |
| 12 | `frontend/src/utils/format.ts:5-8` | fa-IR grouping, no unit | Toman | Two labels say Rial (below) |

**Exchange rate**

| Where | What happens |
|---|---|
| `crawler/currency.py:60-73`, `api/services/exchange_rate.py:61-69` | First ask of `USDTIRT` stored as "Rial per USD" with no conversion |
| `crawler/monitor_db.py:62` | Saved to `monitor_runs.exchange_rate_rial` |
| `api/routers/shipments.py:34-42`, `api/services/shipment_calculator.py:132-133` | Divided by 10 to get "Toman per USD", so landed cost in Toman is **10 times too low** |
| `api/routers/market.py:56`, `Header.tsx:36-37` | Shown as `185,703 ریال` |

**The rate is Toman, not Rial.** V, three independent signs:

1. Stored on 2026-08-16: 185,703. Press reports put the free-market dollar near 190,000 *Toman* on 2026-08-20 ([Shafaq News](https://shafaq.com/en/Economy/US-Dollar-nears-record-190K-toman-in-Iran)).
2. Median product: 124,445,000 Toman, stored as USD 6,701. At 185,703 Toman per USD it is USD 670.
3. The stored shipment items give implausible market-to-cost ratios until the unit is corrected. Figures are kept out of this public file (D-022).

The tests encode the same mistake: `tests/test_monitor_modules.py:74-81`, `tests/test_shipment_calculator.py:60-77`, `:88-103`.

**Rate provenance is lost** V

- A monitor or fallback rate is stamped with the current time (`api/services/exchange_rate.py:147-161`).
- Any cached value is then reported as `tabdeal-cached` (`:130-134`). Probe: first call `fallback`, second call `tabdeal-cached`, same hard-coded 187790.
- Shipments use the last run's rate and ignore its source, so a fallback rate is used silently (`api/routers/shipments.py:36-41`).

**Names that disagree with their unit**

| Name | Location | Holds |
|---|---|---|
| `min/max/avg/median_price_rial` | `db/models/__init__.py:28-31`, `:103-106` | Toman |
| `price_rial`, `original_price_rial` | `db/models/__init__.py:62-63` | Toman |
| `exchange_rate_rial` | `db/models/__init__.py:86` | Toman per USD |
| `*_price_usd` | `db/models/__init__.py:32-35`, `:107-110` | USD cents, 10 times too high |
| `price_spread`, `shipping_cost`, `dollar_rate` | `db/models/__init__.py:40`, `:65`, `:243` | No unit in the name |
| `allocated_cost_usd` | `db/models/__init__.py:264`, `api/routers/shipments.py:290` | Per unit in the database, total in the API (`:90`) |
| `landed_cost_usd` | `db/models/__init__.py:265`, `api/routers/shipments.py:92` | Per unit |
| `MIN/MAX_VALID_PRICE_RIAL` | `crawler/seller_parser.py:99-100` | Applied to Toman |
| `RialRate`, `FALLBACK_RIAL_PER_USDT`, `rial_rate` | `crawler/currency.py:22-30`, `:97` | Toman per USD |
| `FALLBACK_RATE_RIAL` | `api/services/exchange_rate.py:30` | Toman per USD |
| `market_min_rial`, `market_median_rial` | `api/services/__init__.py:65` | Toman |
| `margin_vs_min_rial`, `margin_vs_median_rial` | `api/routers/products.py:91-93`, `frontend/src/api/types.ts:32-34` | Toman |
| `nabkadePriceRial` | `PriceDistribution.tsx:18` | Toman |
| Label `ریال` on a Toman value | `Header.tsx:37`, `SellerTable.tsx:46`, `PriceDistribution.tsx:71`, `ShipmentDetailPage.tsx:190`, `:213` | Toman |

## 5. Schema truth

Live schema compared with a schema freshly made by `create_all`. All V.

| Drift | Models | SQL files | Local DB |
|---|---|---|---|
| CHECK on `shipments.status`, `shipment_costs.cost_type`, quantity, prices | Missing | `003:13`, `:24-25`, `:37-41` | Present |
| `idx_shipments_status` | Missing | `003:46` | Present |
| `migration_log` table | Missing | `002:6-10` | Present |
| `latest_prices.category` | VARCHAR(255) (`:100`) | TEXT (`002:13`) | TEXT |
| `shipment_items.sku`, `nabkade_product_id`, `torob_product_id` | VARCHAR | TEXT | TEXT |
| Server defaults on shipment columns | Python-side only | Present | Present |

| Other finding | Evidence |
|---|---|
| SQL files cannot build the schema alone: `002` fails on an empty database, `latest_prices` does not exist | Run in throwaway container |
| There is no `001`; `003` does not log itself, so `migration_log` shows only `002` | `db/migrations/` |
| 11 of 15 tables exist only through `create_all`, which runs on every API start and every crawler or matcher start | `api/main.py:19`, `crawler/monitor_db.py:35`, `crawler/proxy_health.py:51`, `matcher/store.py:31` |
| Hand-written `INSERT` and `UPDATE` columns all exist in the models | `crawler/monitor_db.py`, `matcher/store.py` |
| No index on `latest_prices.torob_product_id`, `sku` or `category`, all used in API filters | `api/routers/products.py:124`, `:217`; `api/routers/shipments.py:49` |
| `idx_latest_nabkade` duplicates the primary key | `db/models/__init__.py:94-96` |
| No foreign keys: snapshot to run, latest to watch list, shipment item to product | `db/models/__init__.py:20`, `:96`, `:258-259` |
| `canonical_sku` VARCHAR(50) holds a comma-joined list, so multi-SKU rows never match a shipment | `matcher/store.py:88`, `api/routers/shipments.py:49` |
| `preferred_torob_url` holds the listing title in 428 of 428 linked rows | `matcher/main.py:106` |
| Two compose files share volume `docker_pgdata` and port 5432 with different users | `docker/docker-compose.db.yml:7-13`, `docker/docker-compose.yml:29-34` |

## 6. Matching

| # | Path that creates or changes a link | Full equality? | Evidence |
|---|---|---|---|
| 1 | `sku_exact` | SKU equality only; brand not required | `matcher/candidate.py:43-51`, `matcher/confidence.py:95-106` |
| 2 | Choosing among several listings with the same SKU | **No**: highest fuzzy score wins | `matcher/scorer.py:135`, `matcher/confidence.py:72` |
| 3 | `sku_prefix`: first 5 characters equal | **No**, auto-accepted | `matcher/candidate.py:53-64`, `matcher/confidence.py:107-114` |
| 4 | Score of 0.60 or more | **No**; unreachable today | `matcher/confidence.py:115-118` |
| 5 | Token overlap, confidence `none` | **No**; stored with `status='matched'`, not crawled | `matcher/store.py:39` |
| 6 | Bootstrap adds a listing if the SKU is a substring of its title, then re-runs the matcher | **No** | `crawler/recovery.py:69`, `crawler/bootstrap.py:180-201` |
| 7 | Every matcher run overwrites the stored link, including any manual correction | - | `matcher/store.py:61-79` |
| 8 | Monitor copies the link into `latest_prices` | Inherits the above | `crawler/monitor_db.py:186-187` |
| 9 | Shipment item to market price by typed SKU text | SKU text only, case-sensitive, no brand | `api/routers/shipments.py:45-59` |
| 10 | Detail page picks one catalog row when several share a listing | **No**: highest `seller_count`, ties in database order | `api/routers/products.py:225` |

Local DB:

| Method | Confidence | Rows | Listing title contains the SKU |
|---|---|---|---|
| `sku_exact` | high | 151 | 151 |
| `sku_exact` | medium (category differs) | 123 | 122 |
| `sku_prefix` | high | 34 | **0** |
| `sku_prefix` | medium | 24 | **0** |
| `token_overlap` | none | 96 | 1 |
| none | none | 7 | - |

- 27 prefix-linked products currently show a market price that belongs to a different SKU. V
- 200 of 274 exact links had more than one listing with that SKU; one is kept and the others are ignored. V
- 25 listings are linked to 54 catalog rows. For these the detail page may show another product's title and store price (path 10). V
- The local report says coverage is 98.4%. Exact-SKU links are 274 of 435, 63.0%. V
- Re-running the matcher appends duplicates to `match_candidates` and `review_queue` (`matcher/store.py:107-140`). Nothing resolves a review item. V

**SKU extraction** (`matcher/sku.py`)

- 149 active prefixes are loaded at import (`:19-40`). Every regex starts with one of them, so **a title with no known prefix yields no SKU** and falls back to token overlap.
- Probes: laptop title, Renault part number, Bosch tool number 2608595051 and Bosch `WAT24460IR` all return nothing.
- `SMS 46MI20M` (with a space) returns nothing.
- `sms46mi20m/01` becomes `SMS46MI20M01`, not equal to `SMS46MI20M`. Suffix removal at `:89-93` never fires, because `/`, `-` and `.` are stripped earlier (`matcher/normalize.py:284-286`).
- 3,328 of 7,053 market titles and 28 of 435 catalog titles yield no SKU.

## 7. Crawl cost

| Question | Answer |
|---|---|
| Requests per product per run | 1: `GET /v4/base-product/sellers/?prk=` (`crawler/torob.py:70-71`) |
| Other requests per run | 1 exchange-rate request, through the same proxy (`crawler/currency.py:52`) |
| Warm-up | None; `warm_up` is never called (`crawler/torob.py:84`) |
| Attempts per request | Up to 3; 5xx and timeouts too (`crawler/config.py:54-67`, `crawler/http_client.py:105`) |
| **Requests per run, 332 rows** | **333** without retries, 999 at most |
| Run 6, measured | 335 attempts, 2 connection resets, 25 rotations, 44.6 minutes |
| Avoidable | 29 per run (8.7%): the same listing fetched for several catalog rows |
| Rotation | Every 15 requests: the manager always uses the recovery value; `rotate_every_monitor = 50` is never read (`crawler/proxy.py:78`, `crawler/config.py:103-104`). Each one opens a new connection |
| Stops after | 5 consecutive failures (`crawler/monitor.py:139`, `:182`) |
| Bootstrap | 1 search per missing SKU (`crawler/recovery.py:62`); no delays: the scheduler is created and never used (`cli/bootstrap.py:73`) |

| From each response | |
|---|---|
| Kept | shop id and name, price, original price, stock, score, city, warranty text, promoted flag, `more_info`, shipping cost |
| Thrown away | Every other field; any paging information (`crawler/monitor.py:262`); rows with a rejected price; a shop's second row; all rows when nothing is in stock |
| Empty in practice | `offer_url`, 3,232 of 3,232 rows |

**Where to record bytes:** `crawler/http_client.py:110`, right after the response returns and before classification, so failed attempts are counted too. `curl_cffi` exposes `r.request_size`, `r.header_size` and `r.download_size`. Pass them to `MetricsCollector.record_request` (`crawler/metrics.py:26`) and total them in `finish_run` (`crawler/monitor_db.py:53`). NV: whether these counters equal the proxy's billed bytes (TLS and CONNECT overhead are probably not included).

## 8. API surface

Nothing protects any endpoint. `/docs` and `/openapi.json` are open.

| Method and path | Input validation | Reads | Writes | Whole table in memory |
|---|---|---|---|---|
| GET `/api/products` | `page`, `per_page` 1-1000; `sort_by` unchecked | `latest_prices`, `watch_list` | - | Yes, by default (256 KB) |
| GET `/api/products/categories` | - | `latest_prices` | - | No |
| GET `/api/products/{torob_id}` | String | `latest_prices`, `watch_list`, all sellers of the listing | - | All history of the listing |
| GET `/api/products/{torob_id}/sellers` | String | `seller_snapshot`, `market_snapshot` | - | All history of the listing |
| GET `/api/margins` | `sort_by` whitelisted | `watch_list`, `latest_prices` | - | Always (179 KB) |
| GET `/api/market/overview` | - | `latest_prices`, `monitor_runs`, **calls Tabdeal** | - | No |
| GET `/api/system/health` | - | `monitor_runs` | - | No |
| GET `/api/shipments` | - | All shipments, 2 queries each | - | Yes |
| POST `/api/shipments` | Pydantic; money as `float` | - | 3 shipment tables | No |
| GET `/api/shipments/{id}` | Integer | shipment, `latest_prices`, `monitor_runs` | - | No |
| PUT `/api/shipments/{id}` | Pydantic; allows an empty item list or name | - | Deletes and re-inserts items and costs | No |
| DELETE `/api/shipments/{id}` | Drafts only | - | Deletes | No |
| POST `/api/shipments/{id}/finalize` | Drafts only | - | Status, rate, per-unit costs | No |

| Finding | Evidence |
|---|---|
| **Sellers are returned from every snapshot ever taken**, not the latest, and shown as current. Chart and "cheapest" badge use the same rows | `api/routers/products.py:230-234`, `:290-295`. Already visible on 11 listings, up to 398 repeated rows; every listing after the next run |
| **A finalized shipment is recalculated with today's rate and market** while showing the frozen rate | `api/routers/shipments.py:175-183`, `:196`. Probe: doubling the newest rate doubled its landed cost; displayed rate unchanged |
| `sort_by=metadata` or `sort_by=__class__` returns 500 | `api/routers/products.py:141` |
| CORS allows GET only: preflight for POST, PUT and DELETE returns 400. Works only when the UI is served from the same origin | `api/main.py:40` |
| Health returns 500, not "unhealthy", when the database is down | `api/routers/health.py:26-28`, outside the `try` |
| Health reports `healthy` with the last run 135 days old | Probe |
| Prices are stored as `Numeric` but arrive as `float` | `api/schemas/shipments.py:13`, `:21` |

## 9. Frontend against API

| Page | Endpoints |
|---|---|
| Overview `/` | `/api/market/overview`, `/api/products?per_page=100` |
| Products | `/api/products`, `/api/products/categories` |
| Product detail | `/api/products/{id}`, `/api/products/{id}/sellers` |
| Margins | `/api/margins`, `/api/products/categories` |
| Shipments, form, detail | `/api/shipments...` |
| Every page (header) | `/api/market/overview` |

**Contract mismatches**

| Topic | `API_CONTRACT.md` | Backend | `types.ts` |
|---|---|---|---|
| Shipments (6 endpoints), categories | Missing | Exist | In `shipments.ts`, `categories.ts` |
| `per_page` | Default 20, max 100 (`:27`) | Default all, max 1000 | - |
| Not found | `{"error": ...}` (`:103`) | `{"detail": ...}` | - |
| Seller fields | Lacks `seller_page_url`, `is_outlier`, `outlier_reason` | Returned | Present |
| `usd_irt_rate` | "hardcoded at 0" (`:203`) | Live or fallback | - |
| Category values | English keys (`:50`) | Persian breadcrumbs, 97 distinct, 0 English keys | `CATEGORY_GROUPS` expects English keys, so all fall into "Other" |
| Shipment decimals | - | JSON **strings** | Typed `number` (`frontend/src/api/shipments.ts:36-49`) |
| `margin_vs_*` | - | Never null; 0 means "unknown" | Typed nullable, so "no data" branches never run |
| `duplicate_nabkade_ids`, `note`, `pagination_disabled` | Missing | Returned | Missing |

**Where "margin", "profitable" or "loss" appears**

| Location | Label | Number behind it |
|---|---|---|
| `Sidebar.tsx:7`, `MarginsPage.tsx:44` | `حاشیه سود` | Store price minus market min |
| `MarginsPage.tsx:78-79` | `حاشیه` | (store - market) / store |
| `MarginsPage.tsx:112` | `سودآور` / `زیان‌ده` | Store price above market min |
| `PriceComparisonCards.tsx:51`, `:54`, `:61`, `:66` | `سودآور` / `زیان`, `حاشیه` | Same |
| `ProductTable.tsx:43` | `حاشیه %` | Same |
| `MarketOverviewPage.tsx:135` | `توزیع حاشیه سود` | Same, first 100 products only |
| `ShipmentDetailPage.tsx:32`, `:216-217` | `سودآور` / `زیان‌ده`, `حاشیه` | Real margin, but the landed cost is 10 times too low |

**Wrong numbers shown now** V (API on a clone of the local DB)

| Finding | Count | Cause |
|---|---|---|
| "Loss" and 0.0% shown for products with **no market price** | 138 of 332 | `api/routers/margins.py:33-36`, `:51` |
| Store price shown equal to market minimum for products with **no store price** | 3 | `PriceComparisonCards.tsx:16-23` |
| Products labelled "loss" in total | 300 of 332 | A store priced at or under market is called a loss |
| Listings with a repeated shop in the seller table | 11 | Section 8 |

## 10. Coupling map

Tracked files, lock file excluded, Persian spellings included.

| Kind | bosch | nabkade | torob |
|---|---|---|---|
| Database column or API field | 0 | 116 | 123 |
| Identifier or other string | 31 | 156 | 188 |
| UI string | 2 | 4 | 1 |
| Data (`data/`) | 1 | 149 | 149 |
| Data inside code (brand text) | 9 | 0 | 0 |
| Config, URL | 4 | 0 | 31 |
| Comment | 5 | 18 | 50 |
| Docs | 32 | 21 | 81 |
| **Total** | **84** | **464** | **623** |

| Module (column, identifier, UI, URL and brand-text kinds) | bosch | nabkade | torob |
|---|---|---|---|
| `matcher` | 22 | 119 | 97 |
| `crawler` | 16 | 21 | 109 |
| `api` | 1 | 87 | 37 |
| `db` | 0 | 25 | 20 |
| `frontend` | 3 | 24 | 49 |
| `cli`, `tests` | 0 | 0 | 10 |

- Classification is by script and approximate at the edges; totals are exact.
- Schema: 25 columns in 9 tables carry a client or source name; `nabkade_product_id` is in 8 tables, `torob_product_id` in 5. Plus 4 index names.
- Routes: 2, both only in the parameter `{torob_id}` (`api/routers/products.py:203`, `:284`).
- UI strings: `index.html:8`, `Sidebar.tsx:24`, `PriceComparisonCards.tsx:45`, `PriceDistribution.tsx:86`, `MarginsPage.tsx:75`, `ProductDetailHeader.tsx:41`.
- Outside names: env variables `TOROB_PROXY_*`, database `torob_intel`, container `torob_postgres` (also hard-coded at `crawler/production.py:255`).

## 11. Security

**The GitHub repository is public and `main` is not protected.** V (GitHub API)

| Secret | Location | Since |
|---|---|---|
| Proxy user, password and URL: not placeholders, unchanged since | `.env.example:7`, `:8`, `:10` at HEAD | `e0cdcba` (2026-08-09) |
| Database password | `.env.example:24`, `:25`; `docker/docker-compose.db.yml:8`; `tests/test_shipments_integration.py:40` | `8232a4f` (2026-08-10), `d5c0b28`, `926451d` |
| Default passwords `torob` and `admin` | `db/base.py:12`, `db/sync.py:28`, `docker/docker-compose.yml:30`, `:50` | `e0cdcba` onward |

- The running `torob_postgres` container was created with that published password and listens on `0.0.0.0:5432`. V

| Exposure | Evidence |
|---|---|
| Postgres on all interfaces | `docker/docker-compose.db.yml:11`, `docker/docker-compose.yml:34` |
| API on `0.0.0.0:8000`, no auth | `docker/docker-compose.yml:12`, `docker/Dockerfile.api:23` |
| pgAdmin on 5050 (dev profile), default password | `docker/docker-compose.yml:49-52` |
| Four endpoints change data with no protection, including purchase costs: create, update, delete, finalize | `api/routers/shipments.py:109`, `:213`, `:253`, `:264` |
| Shipment purchase costs readable by anyone who reaches the API | `api/routers/shipments.py:137`, `:208` |
| Database password passed on a command line in the backup fallback | `crawler/production.py:254` |
| `.env` is readable by every user of this machine (0664) | `stat` |
| No `.dockerignore` | Repository root |

## 12. Tests

| File | Exercises | Network | Database |
|---|---|---|---|
| `tests/test_exchange_rate_service.py` (7) | Rate fetch, cache, fallbacks | Mocked | Mocked |
| `tests/test_monitor_modules.py` (14) | Statistics, currency helpers | - | - |
| `tests/test_phase6_fixes.py` (10) | Price parsing, outlier filter | - | - |
| `tests/test_shipment_calculator.py` (10) | Landed cost, margin | - | - |
| `tests/test_shipments_integration.py` (13) | Shipments over HTTP; status codes of other endpoints | **Can call Tabdeal** through `/api/market/overview` | **Writes and deletes** |
| `crawler/test_infrastructure.py` (10) | Crawler wiring | - | Writes; outside `tests/`, so the documented command never runs it |
| Frontend (53) | Mappers, formatting, dates, categories, modal, toast, error boundary | - | - |

| Critical path | Test |
|---|---|
| Matching: SKU extraction, candidates, confidence | **None** |
| Money unit | Encodes the wrong unit (section 4) |
| Price position maths and "no data" cases | **None** |
| Seller list restricted to the latest snapshot | **None** |
| Seller parsing of a real response | **None**, no fixture |
| Monitor run: failure, halt, storage | **None** |
| Finalized shipment keeps its numbers | **None**; tests only reject edits |
| Response shape against `types.ts` | **None** |
| Any page of the UI | **None** |

## 13. Operations

| Topic | State |
|---|---|
| Schedule | Documented in a comment (`scripts/monitor.sh:4`) and `README.md`. None on this machine; last run 2026-08-16 |
| Wrapper | `set -e` (`scripts/monitor.sh:6`) ends the script when the monitor fails, so the failure line and log rotation (`:36-46`) never run. Does not activate a venv |
| Lock | `flock` on `data/.monitor.lock`, shared by monitor and bootstrap (`crawler/production.py:151-214`) |
| Logging | `application.log` and `error.log` grow without rotation (`crawler/production.py:441-474`) |
| **Run fails, is interrupted, or halts** | Always recorded as **`completed`** (`crawler/monitor_db.py:65`); the `error` and `interrupted` values passed at `crawler/monitor.py:208-217` are ignored |
| Killed by SIGTERM | Row stays `running`; exit code 0 (`cli/monitor.py:108-111`) |
| Halfway failure | Stored products stay. Snapshot, sellers and latest price are three separate commits (`crawler/monitor.py:369-374`), so a snapshot can exist without sellers |
| One storage error | Ends the whole run: storing is outside the per-product `try` (`crawler/monitor.py:148`) |
| Unexpected HTTP status | 400, 401, 410, 422 and any other unlisted code count as **success** (`crawler/retry.py:228-231`). A JSON error body then becomes "no sellers" and **overwrites the latest price with 0** (`crawler/monitor.py:256-288`) |
| Proxy error counters | Blocks and rate limits are counted as 5xx: names do not match (`crawler/proxy_health.py:111-117`, `crawler/http_client.py:154`) |
| Backup | `pg_dump` before each run, same disk (`cli/monitor.py:66-68`). A failed backup is a warning and the run continues |
| Backup retention | Does not work across days: files are grouped by date (`crawler/production.py:291`). Probe: 30 daily files, limit 7, 30 left |
| Restore | No script or record of one |
| Alerting | None |
| Production start | API: compose, but its image does not build. Frontend: no image or web server config. Crawler: cron line only |

## 14. Dead weight

| Item | Evidence |
|---|---|
| Unused Python dependencies: `aiohttp`, `redis`, `playwright`, `alembic` | No import |
| Unused frontend dependency: `@tanstack/react-virtual` | Named only in `vite.config.ts` |
| `crawler/discovery.py` | Nothing imports it, and importing it fails (`:11`, `:13` name things that do not exist) |
| `api/services/__init__.py` (`MarginCalculator`, `FreshnessAnalyzer`, `parse_toman`) | Never used |
| `api/schemas/__init__.py` | Never used |
| `crawler/production.py`: `HealthChecker`, `RunLogger`, shutdown handlers | Never used |
| `crawler/retry.py`: `calculate_backoff`, `classify_response_content`; `crawler/scheduler.py:91` slowdown | Never called |
| `matcher/normalize.py`: `CATEGORY_MAP`, `normalize_category`, `normalize_brand` | Never called |
| `crawler/interfaces.py:35` `ICrawler` | Not implemented by `TorobCrawler` |
| `data/leaf_categories.json` | Never read |
| `frontend/src/hooks/useSellers.ts`, `components/products/index.tsx`; colour helpers, `formatPercent`, `getHealth` | Never used |
| Env keys `TOROB_PROXY_URL`, `TOROB_MIN_DELAY`, `TOROB_MAX_DELAY`, `API_HOST`, `API_PORT` | Never read |
| Price position computed twice in use, once unused | `margins.py:25`, `products.py:49`, `services/__init__.py:65` |
| Outlier rule written twice | `crawler/statistics.py:134`, `api/routers/products.py:17` |
| Exchange-rate fetch written twice | `crawler/currency.py`, `api/services/exchange_rate.py` |
| Old reports: `PHASE1_IMPLEMENTATION_REPORT.md`, `REPOSITORY_QUALITY_REPORT.md` (and an identical copy in `data/`), `RELEASE_NOTES.md`, `frontend/TEST_RESULTS.md` | - |
| `cto-pack/` | Copy of `CLAUDE.md` and the agent files; untracked |

---

## Addendum, 2026-12-29, second session

Commit `a135d8c` ("new level") was pushed after the inspection above. It adds only documents and agent files; no code changed, so the findings above still hold at that commit. V

| Topic | Update | Label |
|---|---|---|
| Rate unit (section 4) | Confirmed as Toman against a second source for the same asset: 295,980 from the exchange on 2026-12-29 against a median of 290,371 Toman on six Iranian exchanges on 2026-12-28 ([Nabz Gheymat](https://nabzgheymat.ir/)). Tabdeal's documentation does not define the unit | V |
| Shipment percentages | "Margin" on shipments is (market - landed) / landed, which is markup under D-016 | V |
| Stored shipment values, **local database only** | Per-unit landed cost in USD was recomputed independently from the stored inputs for all four items and agrees. The stored rate has the right number under a misleading name. The Toman results, calculated on each read, are wrong | V |
| Public dashboard | Seen through ordinary page requests only: the page and the API answer, the API reports a database connection, and the newest run it returns is of 2026-08-16. The production database itself was not inspected | V for what the API returned |
| Proxy price | USD 1.20 per GB is the provider's current 4 GB tier | V |
| Proxy use | The crawler needs only gateway credentials; it never calls the provider's REST API (`crawler/proxy.py:92`). `TOROB_PROXY_COUNTRY` is loaded and never used | V |
| Last local run | Ended normally with exit code 0. No failure on this machine explains why crawling stopped | V |
| GitHub | Secret scanning and push protection are on, with 0 alerts, although real values are published | V |
| `cto-pack/`, `.claude/cto/` (section 14) | Merged and removed, D-022 | V |
| Redaction | Item 3 under "The rate is Toman" in section 4 was shortened to remove shipment ratios. It is the only finding edited in place | V |

## Addendum, 2026-12-29, owner's answers

Recorded as given (D-024 to D-035). **O** = OWNER-REPORTED: stated by the owner and not independently verified.

| Topic | Statement | Label |
|---|---|---|
| Rate unit | The stored rate is Toman per USDT. Closes the open item "Tabdeal's own definition" as an owner decision; the exchange still documents no unit | O, consistent with V above |
| Server | An existing server runs the public dashboard; the crawler there is off. Details are kept out of this public file | O |
| Customers | No external client is known to decide anything from the platform. Public access is not evidence of use | O |
| Shipment margins | No purchase, import, pricing or sales decision was based on them. The results are still unreliable | O |
| Crawling | Stopped after 2026-08-16. The owner names missing Proxy-Cheap integration; the technical cause is not confirmed | O |
| Monitor run 1 | Two products reported as processed, no snapshot rows. Cause, date and actor unknown | V on the local database only |
| Credential rotation | Proxy: NOT CONFIRMED. Database: NOT CONFIRMED. Both treated as not rotated | O |
| Production database | Never inspected. Every database finding in this document describes the local copy | - |

**Basis of risks that are not about code** (A = assumed)

| Risk | Basis | Label |
|---|---|---|
| R-13 HTTPS before login | Nothing in the repository configures TLS; the server's own setup was not inspected | A |
| R-19 one server | Assumed: the repository describes one host and local backups. The server was not inspected | A |
| R-14 import eligibility | Iranian press reports of 2025 and 2026 quote officials and trade bodies who contradict each other. No official text was obtained, and the reports are not cited here | A |
| R-16 no demand data | No table, field or source in the code records searches, views or orders (sections 5 and 8) | V |
