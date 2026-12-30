# API Contract — Nabkade Market Intelligence

Documentation of every backend endpoint the frontend consumes, with verified
response shapes. Backend: FastAPI (`api/main.py`) on port **8000**.
In development the Vite proxy forwards `/api/*` to `http://localhost:8000`; in
production the client uses `VITE_API_URL`.

**Headers (client sends):**
- `Accept: application/json`

**Error shape (FastAPI):** unhandled errors return
`{"detail": "<message>"}` (client logs it via an axios interceptor).

**HTTP methods allowed by backend CORS:** `GET` only.

---

## 1. `GET /api/products`

List products with server-side pagination, sorting, search, and category filter.

**Query params:**

| Param | Type | Default | Notes |
|-------|------|---------|-------|
| `page` | int | `1` | 1-based |
| `per_page` | int | `20` | max 100 |
| `sort_by` | string | `competition_score` | column name on `LatestPrice` |
| `sort_dir` | `asc`/`desc` | `desc` | |
| `search` | string | — | case-insensitive `ilike` on `title` + `sku` |
| `category` | string | — | exact match on `category` column (e.g. `washing_machine`, `refrigerator`) |

**Response:**

```json
{
  "pagination": { "page": 1, "per_page": 20, "total": 2, "total_pages": 1 },
  "products": [ "ProductItem" ]
}
```

**`ProductItem`:**

```json
{
  "nabkade_product_id": "TEST-WASHER-1",
  "torob_product_id": "759291d9-d194-4fdf-a868-5a9976402eb9",
  "sku": "WAT24460IR",
  "title": "ماشین لباسشویی بوش ...",
  "category": "washing_machine",
  "torob_url": "https://torob.com/p/759291d9-d194-4fdf-a868-5a9976402eb9",
  "last_fetched_at": "2026-08-11 15:14:47+00:00",
  "seller_count": 1,
  "min_price_rial": 139344000,
  "max_price_rial": 139344000,
  "avg_price_rial": 139344000,
  "median_price_rial": 139344000,
  "min_price_usd": null,
  "max_price_usd": null,
  "avg_price_usd": null,
  "median_price_usd": null,
  "competition_score": 37,
  "margin_vs_min_pct": -54.8,
  "margin_vs_min_rial": -49344000,
  "margin_vs_median_pct": -54.8,
  "margin_vs_median_rial": -49344000,
  "updated_at": "2026-08-11 15:14:47+00:00"
}
```

> **Units:** despite the `_rial` names, `*_price_rial` / `margin_*_rial` values
> are **Toman**. `min_price_rial = 139344000` is the real Torob price in Toman.
> Margin = Nabkade − market. Negative ⇒ we sell below market.
> `*_price_usd` are always `null`: older stored values are 10 times too high.

---

## 2. `GET /api/products/{torob_id}`

Product detail. **Response = `ProductItem` plus:**

```json
{
  "market_stats": {
    "seller_count": 1,
    "min_price_rial": 139344000,
    "max_price_rial": 139344000,
    "avg_price_rial": 139344000,
    "median_price_rial": 139344000,
    "competition_score": 37,
    "fetched_at": "2026-08-11 15:14:47+00:00",
    "freshness": "fresh" | "acceptable" | "stale" | "unknown"
  },
  "price_distribution": {
    "buckets": [
      { "range": "139M-139M", "count": 1 },
      { "range": "139M-139M", "count": 0 }
    ]
  }
}
```

- 4 buckets computed server-side from seller prices.
- Not found → `{"error": "Product not found", "torob_product_id": "<id>"}`.

---

## 3. `GET /api/products/{torob_id}/sellers`

List sellers for a product, sorted by `price_rial` ascending.

**Response:**

```json
{
  "torob_product_id": "759291d9-...",
  "sellers": [
    {
      "seller_id": "75823",
      "seller_name": "آرکانا هوم",
      "price_rial": 139344000,
      "seller_score": 5,
      "seller_city": "تهران",
      "is_in_stock": true,
      "is_promoted": false
    }
  ]
}
```

**Mapping (adapter):** `seller_city → shop_city`, `seller_score → shop_score`,
`is_promoted → is_advertisement`.

---

## 4. `GET /api/margins`

Margin analytics with server-side pagination + sorting. Margins are computed in
Python across the full dataset, sorted, then sliced.

**Query params:** `page`, `per_page` (≤100), `sort_by`
(one of `margin_vs_min_pct`, `margin_vs_median_pct`, `margin_vs_min_toman`,
`margin_vs_median_toman`, `nabkade_price_toman`, `market_min_price_toman`),
`sort_dir`.

**Response:**

```json
{
  "pagination": { "page": 1, "per_page": 20, "total": 2, "total_pages": 1 },
  "margins": [
    {
      "sku": "WAT24460IR",
      "torob_product_id": "759291d9-...",
      "title": "ماشین لباسشویی بوش ...",
      "category": "washing_machine",
      "torob_url": "https://torob.com/p/759291d9-...",
      "nabkade_price_toman": 90000000,
      "market_min_price_toman": 139344000,
      "market_median_price_toman": 139344000,
      "margin_vs_min_toman": -49344000,
      "margin_vs_median_toman": -49344000,
      "margin_vs_min_pct": -54.8,
      "margin_vs_median_pct": -54.8,
      "is_profitable": false
    }
  ]
}
```

> `is_profitable = margin_vs_min > 0`. Here `false` because Nabkade (90,000,000)
> is below the Torob market min (139,344,000).

---

## 5. `GET /api/market/overview`

Global market statistics + exchange rate.

**Response:**

```json
{
  "total_products": 2,
  "products_with_sellers": 2,
  "avg_sellers_per_product": 1.0,
  "avg_competition_score": 37.0,
  "exchange_rate": {
    "toman_per_usdt": 200000,
    "source": "tabdeal",
    "fetched_at": "2026-08-14T21:15:23Z",
    "age_seconds": 1800,
    "is_stale": false
  },
  "usd_irt_rate": 200000,
  "usd_irt_source": "tabdeal",
  "usd_irt_updated_at": "2026-08-14T21:15:23Z",
  "last_monitor_run": {
    "started_at": "...",
    "finished_at": "...",
    "products_succeeded": 2,
    "products_failed": 0,
    "status": "completed"
  }
}
```

- The exchange rate is exposed **here** only (no dedicated `/api/exchange-rate`
  endpoint). It is **Toman per USDT**, or `null` when there is none: never an estimate.
- `source`: `tabdeal`, or `monitor` for a rate that a crawler run fetched from Tabdeal.
  `fetched_at` is the time at the source, also for a cached rate. `is_stale`: older than 24 hours. A rate dated more
  than 60 seconds in the future is not used; up to that it is a clock difference and `age_seconds` is 0.
- Tabdeal gets at most 8 seconds to answer; then the last stored rate is returned.
- Deprecated, the same values: `usd_irt_rate`, `usd_irt_source`, `usd_irt_updated_at`.
- `last_monitor_run` may be `null` if no run has occurred.

---

## 6. `GET /api/system/health`

**Response:**

```json
{
  "status": "healthy",
  "database": { "connected": true },
  "monitor": {
    "last_run_finished_at": "...",
    "last_run_status": "completed",
    "seconds_since_last_run": 279511
  },
  "timestamp": "2026-08-14T20:54:10Z"
}
```

`monitor` may be `{}` if no run has occurred.

---

## 7. Shipments

**JSON types:** Toman amounts and rates are integers. USD amounts and percentages are decimal **strings**;
`src/api/shipments.ts` turns them into numbers. A missing value is `null`, never 0.

### `GET /api/shipments/{id}`

```json
{
  "id": 1,
  "name": "Invented shipment",
  "status": "finalized",
  "notes": "invented",
  "result_status": "stored",
  "calculation_revision": 1,
  "rate": {
    "rate_toman_per_usd": 200000,
    "rate_toman_per_usdt": 200000,
    "rate_source": "tabdeal",
    "rate_at": "2026-01-15T06:00:00Z",
    "rate_entered_by": null,
    "conversion_basis": "assumed_1_usd_1_usdt",
    "spread_toman_per_usd": 0
  },
  "automatic_rate": null,
  "inputs_fingerprint": null,
  "dollar_rate": 200000,
  "created_at": "2026-01-15T06:00:00Z",
  "finalized_at": "2026-01-15T07:00:00Z",
  "total_value_usd": "100",
  "total_costs_usd": "10",
  "items": [
    {
      "id": 1,
      "title": "Invented washer",
      "sku": "INVENTED1",
      "nabkade_product_id": null,
      "torob_product_id": "invented-listing",
      "quantity": 1,
      "unit_purchase_price_usd": "100",
      "total_value_usd": "100",
      "allocated_cost_usd": "10.00",
      "allocated_cost_per_unit_usd": "10.00",
      "landed_cost_usd": "110.00",
      "landed_cost_per_unit_toman": 22000000,
      "market_min_toman": 27500000,
      "market_median_toman": 33000000,
      "market_fetched_at": "2026-01-14T06:00:00Z",
      "margin_vs_min_toman": 5500000,
      "gross_margin_at_market_min_pct": "20.0",
      "markup_at_market_min_pct": "25.0",
      "margin_vs_median_toman": 11000000,
      "gross_margin_at_market_median_pct": "33.3",
      "markup_at_market_median_pct": "50.0",
      "margin_vs_min_pct": "25.0",
      "margin_vs_median_pct": "50.0",
      "is_profitable": true
    }
  ],
  "costs": [{ "id": 1, "cost_type": "shipping", "description": "invented", "amount_usd": "10" }],
  "message": "finalized"
}
```

In a draft these fields differ:

```json
{
  "status": "draft",
  "result_status": "preview",
  "calculation_revision": null,
  "automatic_rate": { "toman_per_usdt": 200000, "source": "tabdeal", "fetched_at": "2026-01-15T06:00:00Z", "age_seconds": 12600, "is_stale": false },
  "inputs_fingerprint": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "finalized_at": null,
  "message": "not finalized yet: preview at the rate shown"
}
```

And in a shipment that was finalized with a manual rate:

```json
{
  "rate": {
    "rate_toman_per_usd": 210000, "rate_toman_per_usdt": null, "rate_source": "manual", "rate_at": "2026-01-15T07:00:00Z",
    "rate_entered_by": "name", "conversion_basis": "stated_per_usd", "spread_toman_per_usd": null
  },
  "dollar_rate": 210000
}
```

- `result_status`: `preview` (a draft: calculated now, not stored); `stored` (read from the newest stored
  calculation, never recalculated); `no_stored_result` (finalized before results were stored: `rate`, every
  `*_toman`, `*_pct` and `is_profitable` are `null`).
- `automatic_rate` has the form of `exchange_rate` in section 5. Drafts only.
- `inputs_fingerprint`: a hash over the inputs of this preview, that is the items, the costs and the market prices
  with their fetch time, and over the calculation method. It is the same at every rate. Drafts only; it is stored
  nowhere.
- `?manual_rate_toman_per_usd=<int>` calculates a draft at that rate, with `rate_source` `manual`. Nothing is stored.
- `conversion_basis`: `assumed_1_usd_1_usdt` for an automatic rate. A manual rate is `stated_per_usd`; it has no
  `rate_toman_per_usdt` and no spread.
- Two scenarios, a sale at market minimum and at market median. For price P and landed cost C the gross margin is
  (P − C) / P and the markup (P − C) / C. For C = 0 the markup is `null`. `market_fetched_at` is the time of both
  market prices.
- Costs are allocated by value. In a draft whose items all cost 0 USD, costs have no share: `allocated_cost_usd`,
  `allocated_cost_per_unit_usd` and `landed_cost_usd` are `null`. Without costs they are 0.
- Calculated USD amounts have two decimals; prices, costs and their totals keep the digits that were entered.
- Deprecated: `margin_vs_min_pct` and `margin_vs_median_pct` (= markup), `dollar_rate` (= `rate.rate_toman_per_usd`).

### `POST /api/shipments/{id}/finalize`

One of these bodies. The answer is the shipment, with `result_status` `stored`.

```json
{ "rate_source": "automatic", "rate_toman_per_usdt": 200000, "inputs_fingerprint": "aaaa..." }
{ "rate_source": "manual", "rate_toman_per_usd": 210000, "entered_by": "name", "inputs_fingerprint": "aaaa..." }
```

- `rate_toman_per_usdt` and `inputs_fingerprint` are the values of the preview that the user saw. The server sets the
  time of a manual rate.
- `entered_by` is a typed name. There is no login yet, so it is **not verified**.
- `409` with `{"detail": {"code", "message"}}`: nothing was written and the other kind of rate was not used. `code`:
  `rate_missing`, `rate_stale` (older than 24 hours), `rate_changed` (no longer the value shown),
  `inputs_changed` (the items, costs, market prices or method are not the ones of the preview), `no_purchase_value`
  (no items, or all cost 0 USD). `422`: invalid body. `400`: already finalized, for example by another request.

### Other shipment endpoints

`POST /api/shipments`, `PUT /api/shipments/{id}` (drafts only) return the shipment. `DELETE /api/shipments/{id}`:
drafts only. `GET /api/shipments`: a list of `id`, `name`, `status`, `created_at`, `finalized_at`, `item_count`,
`total_value_usd`, `total_costs_usd`.

---

## Frontend adapter layer

Raw shapes (`Raw*` in `src/api/types.ts`) map to UI shapes in
`src/api/mappers.ts`:

| Mapped | Derivation |
|--------|-----------|
| `ProductListItem.category` | `raw.category ?? 'دستهبندی نشده'` |
| `ProductListItem.torob_url` | `raw.torob_url ?? ''` (already built by backend) |
| `ProductListItem.freshness_hours` | hours since `last_fetched_at` |
| `ProductListItem.is_profitable` | `raw.margin_vs_min_rial != null && > 0` |
| `Seller.is_advertisement` | `raw.is_promoted` |
| `ProductDetail` | `mapProductItem(detail) + market_stats + price_distribution + sellers` |

## Verified discrepancies

| Endpoint | Spec assumption | Reality |
|----------|-----------------|---------|
| Health | `GET /api/health` | `GET /api/system/health` |
| Exchange rate | dedicated endpoint | embedded in `/api/market/overview` |
| Market categories | `GET /api/market/categories` | **does not exist** — Categories page dropdown is derived from fetched products + `CATEGORY_GROUPS` map |
| Margins | `/api/products/{id}/margin` | via `/api/margins` + fields in product list/detail |
| Seller fields | `shop_score`, `is_advertisement`, `warranty_info` | backend returns `seller_score`, `is_promoted`, no warranty |
| Units | rial | **Toman stored in `_rial` columns** — fixed in the bugfix sprint |

> **Known live-data caveats (test dataset):** the DB currently holds only the 2
> seeded products. `seller_snapshot` has 2 rows total.