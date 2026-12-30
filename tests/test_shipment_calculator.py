"""Tests for the shipment landed-cost calculation engine."""

import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))

import unittest
from decimal import Decimal
from unittest import mock

from api.services.shipment_calculator import (
    calculate_shipment, ShipmentItemCalc, ShipmentCostCalc,
)


def _item(i, sku, qty, price):
    return ShipmentItemCalc(item_id=i, title=f"Item {i}", sku=sku,
                            quantity=qty, unit_price_usd=Decimal(str(price)))


class TestShipmentCalculator(unittest.TestCase):
    def test_basic_allocation(self):
        """20×$450 + 10×$200, costs $2,300 → washer $544.09, vacuum $241.82."""
        items = [_item(1, "WASH", 20, 450), _item(2, "VAC", 10, 200)]
        costs = [ShipmentCostCalc(cost_type="shipping", amount_usd=Decimal("1500")),
                 ShipmentCostCalc(cost_type="customs", amount_usd=Decimal("800"))]
        res = calculate_shipment(items, costs, 185703)

        self.assertEqual(res.total_value_usd, Decimal("11000"))
        self.assertEqual(res.total_costs_usd, Decimal("2300"))

        washer = res.items[0]
        self.assertEqual(washer.allocated_cost_per_unit_usd, Decimal("94.09"))
        self.assertEqual(washer.landed_cost_per_unit_usd, Decimal("544.09"))

        vacuum = res.items[1]
        self.assertEqual(vacuum.allocated_cost_per_unit_usd, Decimal("41.82"))
        self.assertEqual(vacuum.landed_cost_per_unit_usd, Decimal("241.82"))

    def test_zero_costs(self):
        """No costs → landed = purchase price."""
        items = [_item(1, "A", 5, 100)]
        res = calculate_shipment(items, [], 100000)
        self.assertEqual(res.total_costs_usd, Decimal("0"))
        self.assertEqual(res.items[0].landed_cost_per_unit_usd, Decimal("100.00"))

    def test_single_item(self):
        """One item gets 100% of costs."""
        items = [_item(1, "A", 2, 100)]
        costs = [ShipmentCostCalc(cost_type="shipping", amount_usd=Decimal("50"))]
        res = calculate_shipment(items, costs, 100000)
        # 50/2 = 25 per unit; landed 125
        self.assertEqual(res.items[0].allocated_cost_per_unit_usd, Decimal("25.00"))
        self.assertEqual(res.items[0].landed_cost_per_unit_usd, Decimal("125.00"))

    def test_zero_quantity_no_divzero(self):
        """quantity=0 should not cause division by zero (not created via API but defensive)."""
        items = [_item(1, "A", 0, 100)]
        res = calculate_shipment(items, [], 100000)
        self.assertEqual(res.items[0].allocated_cost_per_unit_usd, Decimal("0.00"))

    def test_vector_calculated_by_hand(self):
        """Price 100 USD, allocated cost 10 USD, 200,000 Toman per USD, market 27,500,000 and 33,000,000 Toman."""
        costs = [ShipmentCostCalc(cost_type="shipping", amount_usd=Decimal("10"))]
        res = calculate_shipment([_item(1, "WASH", 1, 100)], costs, 200_000,
                                 {"WASH": {"min_toman": 27_500_000, "median_toman": 33_000_000}})
        it = res.items[0]
        self.assertEqual(it.landed_cost_per_unit_toman, 22_000_000)  # (100 + 10) * 200,000
        self.assertEqual(it.margin_vs_min_toman, 5_500_000)  # 27,500,000 - 22,000,000
        self.assertEqual(it.gross_margin_at_market_min_pct, Decimal("20.0"))  # 5.5 / 27.5
        self.assertEqual(it.markup_at_market_min_pct, Decimal("25.0"))  # 5.5 / 22
        self.assertEqual(it.margin_vs_median_toman, 11_000_000)  # 33,000,000 - 22,000,000
        self.assertEqual(it.gross_margin_at_market_median_pct, Decimal("33.3"))  # 11 / 33
        self.assertEqual(it.markup_at_market_median_pct, Decimal("50.0"))  # 11 / 22
        self.assertTrue(it.is_profitable)

    def test_loss(self):
        """100 USD at 200,000 = 20,000,000 Toman; market 19,000,000: -1/19 = -5.26 %, -1/20 = -5.0 %."""
        res = calculate_shipment([_item(1, "WASH", 1, 100)], [], 200_000,
                                 {"WASH": {"min_toman": 19_000_000, "median_toman": 20_000_000}})
        it = res.items[0]
        self.assertEqual(it.margin_vs_min_toman, -1_000_000)
        self.assertEqual((it.gross_margin_at_market_min_pct, it.markup_at_market_min_pct),
                         (Decimal("-5.3"), Decimal("-5.0")))
        self.assertEqual(it.margin_vs_median_toman, 0)
        self.assertFalse(it.is_profitable)

    def test_item_that_cost_nothing_in_a_shipment_with_value(self):
        """Costs go by value, so its share is 0 and C = 0: profit = P, gross margin = P / P, markup = P / 0."""
        costs = [ShipmentCostCalc(cost_type="shipping", amount_usd=Decimal("10"))]
        res = calculate_shipment([_item(1, "WASH", 1, 100), _item(2, "GIFT", 1, 0)], costs, 200_000,
                                 {"GIFT": {"min_toman": 5_000_000, "median_toman": 6_000_000}})
        it = res.items[1]
        self.assertEqual((it.landed_cost_per_unit_usd, it.landed_cost_per_unit_toman), (Decimal("0.00"), 0))
        self.assertEqual((it.margin_vs_min_toman, it.margin_vs_median_toman), (5_000_000, 6_000_000))
        self.assertEqual((it.gross_margin_at_market_min_pct, it.gross_margin_at_market_median_pct),
                         (Decimal("100.0"), Decimal("100.0")))
        self.assertEqual({it.markup_at_market_min_pct, it.markup_at_market_median_pct}, {None})
        self.assertTrue(it.is_profitable)

    def test_without_a_rate_there_is_no_toman_result(self):
        res = calculate_shipment([_item(1, "WASH", 1, 100)], [], None,
                                 {"WASH": {"min_toman": 19_000_000, "median_toman": 20_000_000}})
        it = res.items[0]
        self.assertEqual((it.landed_cost_per_unit_usd, it.market_min_toman), (Decimal("100.00"), 19_000_000))
        self.assertEqual({it.landed_cost_per_unit_toman, it.margin_vs_min_toman, it.markup_at_market_min_pct,
                          it.gross_margin_at_market_median_pct, it.is_profitable}, {None})

    def test_no_market_data(self):
        """Item with no matching SKU → all margin fields None."""
        items = [_item(1, "NOPE", 1, 100)]
        res = calculate_shipment(items, [], 185703, market_prices={"OTHER": {"min_toman": 1000, "median_toman": 2000}})
        it = res.items[0]
        self.assertIsNone(it.market_min_toman)
        self.assertIsNone(it.markup_at_market_min_pct)
        self.assertIsNone(it.is_profitable)

    def test_toman_comes_from_the_unrounded_usd_cost(self):
        """450 + 2300 * 9000/11000 / 20 = 5985/11 USD; * 187,790 = 102,174,831.8 Toman (544.09 USD would give 102,174,661)."""
        items = [_item(1, "WASH", 20, 450), _item(2, "VAC", 10, 200)]
        costs = [ShipmentCostCalc(cost_type="shipping", amount_usd=Decimal("2300"))]
        res = calculate_shipment(items, costs, 187_790)
        self.assertEqual(res.items[0].landed_cost_per_unit_toman, 102_174_832)

    def test_empty_items(self):
        res = calculate_shipment([], [], 100000)
        self.assertEqual(res.total_value_usd, Decimal("0"))
        self.assertEqual(res.items, [])

    def test_zero_total_value(self):
        """5 units at 0 USD. Without costs a unit costs 0 USD; costs of 100 USD have no share by value (100 * 0 / 0)."""
        def calculated(costs):
            res = calculate_shipment([_item(1, "A", 5, 0)], costs, 100000)
            it = res.items[0]
            return (res.total_value_usd, res.total_costs_usd, it.allocated_cost_usd, it.allocated_cost_per_unit_usd,
                    it.landed_cost_per_unit_usd, it.landed_cost_per_unit_toman)

        self.assertEqual(calculated([]), (0, 0, 0, 0, 0, None))
        costs = [ShipmentCostCalc(cost_type="shipping", amount_usd=Decimal("100"))]
        self.assertEqual(calculated(costs), (0, 100, None, None, None, None))

    def test_another_method_gives_another_fingerprint(self):
        """A result that the user saw before a change of the maths is not the one that would be stored."""
        from api.routers import shipments  # needs the settings of conftest.py
        inputs = {"items": [], "costs": []}
        seen = shipments._fingerprint(inputs)
        with mock.patch.object(shipments, "METHOD", "another_method"):
            self.assertNotEqual(shipments._fingerprint(inputs), seen)
        self.assertEqual(shipments._fingerprint(inputs), seen)


if __name__ == "__main__":
    unittest.main()