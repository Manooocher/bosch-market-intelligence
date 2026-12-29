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
