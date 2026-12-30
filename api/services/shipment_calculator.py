"""Shipment landed-cost calculation engine.

Pure functions — no DB access, no I/O.

Market prices and results are Toman, purchase prices and costs USD. The rate is Toman per USD;
where it comes from is not known here. For a market price P and landed cost C (D-016):
gross margin = (P - C) / P, markup = (P - C) / C.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from db.money import round_half_up, usd_to_toman


@dataclass
class ShipmentItemCalc:
    """Input: a shipment item for calculation."""
    item_id: int
    title: str
    sku: str | None
    quantity: int
    unit_price_usd: Decimal


@dataclass
class ShipmentCostCalc:
    """Input: a shipment cost for calculation."""
    cost_type: str
    amount_usd: Decimal
    allocation_method: str = "by_value"


@dataclass
class ItemResult:
    """Output: calculated result for one item."""
    item_id: int
    title: str
    sku: str | None
    quantity: int
    unit_price_usd: Decimal
    total_value_usd: Decimal
    # None where costs have no share by value: no item has a purchase price.
    allocated_cost_usd: Decimal | None
    allocated_cost_per_unit_usd: Decimal | None
    landed_cost_per_unit_usd: Decimal | None
    landed_cost_per_unit_toman: int | None
    # Two scenarios, a sale at market minimum and at market median. None where a value is missing.
    market_min_toman: int | None = None
    market_median_toman: int | None = None
    margin_vs_min_toman: int | None = None
    gross_margin_at_market_min_pct: Decimal | None = None
    markup_at_market_min_pct: Decimal | None = None
    margin_vs_median_toman: int | None = None
    gross_margin_at_market_median_pct: Decimal | None = None
    markup_at_market_median_pct: Decimal | None = None
    is_profitable: bool | None = None


@dataclass
class ShipmentCalcResult:
    """Output: full shipment calculation."""
    total_value_usd: Decimal
    total_costs_usd: Decimal
    items: list[ItemResult]


def _scenario(price_toman: int, landed_toman: int) -> tuple[int, Decimal, Decimal | None]:
    """Profit in Toman, gross margin and markup in percent, for a sale at this price. No markup on a cost of 0."""
    profit = price_toman - landed_toman
    return (profit, round_half_up(Decimal(profit) / price_toman * 100, "0.1"),
            round_half_up(Decimal(profit) / landed_toman * 100, "0.1") if landed_toman else None)


def calculate_shipment(
    items: list[ShipmentItemCalc],
    costs: list[ShipmentCostCalc],
    toman_per_usd: int | None,
    market_prices: dict[str, dict] | None = None,
) -> ShipmentCalcResult:
    """
    Calculate landed costs and margins for all items.

    Allocation: proportional to dollar value.
    Each item's share = (item_total_value / total_shipment_value) * total_costs

    market_prices: dict mapping SKU -> {"min_toman": int, "median_toman": int}
    (TOMAN values; latest_prices.*_price_rial are stored as Toman).
    """
    # Step 1: Calculate total values
    total_value_usd = sum((i.unit_price_usd * i.quantity for i in items), Decimal("0"))
    total_costs_usd = sum((c.amount_usd for c in costs), Decimal("0"))

    if total_value_usd == 0:
        # Edge case: no items, or all items have $0 price. Costs then have no share by value: unknown, not 0.
        allocated = None if total_costs_usd else Decimal("0")
        return ShipmentCalcResult(
            total_value_usd=Decimal("0"),
            total_costs_usd=total_costs_usd,
            items=[
                ItemResult(
                    item_id=i.item_id,
                    title=i.title,
                    sku=i.sku,
                    quantity=i.quantity,
                    unit_price_usd=i.unit_price_usd,
                    total_value_usd=Decimal("0"),
                    allocated_cost_usd=allocated,
                    allocated_cost_per_unit_usd=allocated,
                    landed_cost_per_unit_usd=None if total_costs_usd else i.unit_price_usd,
                    landed_cost_per_unit_toman=None,
                )
                for i in items
            ],
        )

    # Step 2: Allocate costs proportionally
    results = []
    for item in items:
        item_total_value = item.unit_price_usd * item.quantity

        # Proportional allocation
        allocation_ratio = item_total_value / total_value_usd
        allocated_total = total_costs_usd * allocation_ratio
        allocated_per_unit = allocated_total / item.quantity if item.quantity > 0 else Decimal("0")

        # Landed cost
        landed_usd = item.unit_price_usd + allocated_per_unit

        # Convert to Toman if exchange rate available
        landed_toman = usd_to_toman(landed_usd, toman_per_usd) if toman_per_usd else None

        result = ItemResult(
            item_id=item.item_id,
            title=item.title,
            sku=item.sku,
            quantity=item.quantity,
            unit_price_usd=item.unit_price_usd,
            total_value_usd=item_total_value,
            allocated_cost_usd=round_half_up(allocated_total, "0.01"),
            allocated_cost_per_unit_usd=allocated_per_unit.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            landed_cost_per_unit_usd=landed_usd.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            landed_cost_per_unit_toman=landed_toman,
        )

        # Step 3: Market comparison (if available)
        if market_prices and item.sku and item.sku in market_prices:
            mp = market_prices[item.sku]
            result.market_min_toman = mp["min_toman"]
            result.market_median_toman = mp["median_toman"]
            if landed_toman is not None:
                (result.margin_vs_min_toman, result.gross_margin_at_market_min_pct,
                 result.markup_at_market_min_pct) = _scenario(mp["min_toman"], landed_toman)
                (result.margin_vs_median_toman, result.gross_margin_at_market_median_pct,
                 result.markup_at_market_median_pct) = _scenario(mp["median_toman"], landed_toman)
                result.is_profitable = result.margin_vs_min_toman > 0

        results.append(result)

    return ShipmentCalcResult(
        total_value_usd=total_value_usd,
        total_costs_usd=total_costs_usd,
        items=results,
    )