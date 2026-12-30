"""Fetches the USDTIRT rate from Tabdeal, in Toman per USDT."""

import logging
import os
from datetime import datetime, timedelta, timezone

from db.money import UsdtRate, toman_per_usdt_from_order_book, toman_to_usd, toman_to_usd_cents

__all__ = ["ExchangeRateFetcher", "UsdtRate", "toman_to_usd", "toman_to_usd_cents"]

logger = logging.getLogger(__name__)

TABDEAL_API_URL = os.getenv(
    "TABDEAL_API_URL",
    "https://api1.tabdeal.org/r/api/v1/depth?symbol=USDTIRT&limit=1"
)


class ExchangeRateFetcher:
    """Asks Tabdeal once per monitoring cycle, at most once per hour."""

    def __init__(self, http_client):
        self.client = http_client
        self._cached_rate: UsdtRate | None = None

    def fetch(self) -> UsdtRate | None:
        """The current rate, else the last one that was fetched, with its own time, else None. Never an estimate."""
        now = datetime.now(timezone.utc)
        if self._cached_rate and now - self._cached_rate.fetched_at < timedelta(hours=1):
            return self._cached_rate

        toman_per_usdt = None
        try:
            resp = self.client.request(TABDEAL_API_URL)
            if resp and resp.success:
                toman_per_usdt = toman_per_usdt_from_order_book(resp.data)
        except Exception as e:
            logger.warning(f"Tabdeal API failed: {e}")

        if toman_per_usdt:
            self._cached_rate = UsdtRate(toman_per_usdt, "tabdeal", now)
        else:
            logger.warning(f"No new exchange rate; last one: {self._cached_rate}")
        return self._cached_rate
