"""Toman, USDT and US dollars: the only place that converts between them.

USDTIRT is quoted in Toman per USDT; no rate in this project is in Rial. The unit is in every name,
and amounts are Decimal or int. The crawler and the API both use this module.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

MAX_RATE_AGE = timedelta(hours=24)
CLOCK_TOLERANCE = timedelta(seconds=60)  # a time this far in the future is only the difference between two clocks


@dataclass(frozen=True)
class UsdtRate:
    """An automatic rate. It keeps its source and fetch time when it is served from a cache."""

    toman_per_usdt: int
    source: str  # "tabdeal", or "monitor" for a rate that a crawler run had fetched there
    fetched_at: datetime  # at the source

    def is_from_the_future(self, now: datetime) -> bool:
        """One of the clocks was wrong, so nobody knows how old this rate is."""
        return self.fetched_at > now + CLOCK_TOLERANCE

    def is_stale(self, now: datetime) -> bool:
        return self.is_from_the_future(now) or now - self.fetched_at > MAX_RATE_AGE


def round_half_up(value: Decimal, step: str = "1") -> Decimal:
    return value.quantize(Decimal(step), rounding=ROUND_HALF_UP)


def toman_per_usdt_from_order_book(order_book: dict) -> int | None:
    """The best ask of USDTIRT, as whole Toman. None when there is no usable quote."""
    try:
        rate = int(round_half_up(Decimal(str(order_book["asks"][0][0]))))
    except (ArithmeticError, LookupError, TypeError, ValueError):
        return None
    return rate if rate > 0 else None


def usd_to_toman(amount_usd: Decimal, toman_per_usd: int) -> int:
    return int(round_half_up(amount_usd * toman_per_usd))


def toman_to_usd(amount_toman: int, toman_per_usd: int) -> Decimal:
    return round_half_up(Decimal(amount_toman) / toman_per_usd, "0.01")


def toman_to_usd_cents(amount_toman: int, toman_per_usd: int) -> int:
    return int(toman_to_usd(amount_toman, toman_per_usd) * 100)
