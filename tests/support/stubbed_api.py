"""The real API for the integration tests, with a fixed exchange rate instead of the Tabdeal call."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

from api.main import app
from api.services import exchange_rate
from db.money import UsdtRate
from seed_test_database import LIVE_RATE

real_fetch = exchange_rate.fetch_from_tabdeal
exchange_rate.fetch_from_tabdeal = AsyncMock(return_value=LIVE_RATE)
exchange_rate.TABDEAL_URL = "https://rate.invalid/"


@app.get("/test/real-rate")
async def real_rate():
    """Runs the code behind the stub, to prove that the network guard covers this process."""
    return await real_fetch()


@app.post("/test/rate/{toman_per_usdt}/{age_seconds}")
async def set_rate(toman_per_usdt: int, age_seconds: int):
    """The rate that Tabdeal gave this long ago, before it went down; 0 for none. The clock stops, so the age is exact."""
    now = datetime.now(timezone.utc)
    exchange_rate.utc_now = lambda: now
    exchange_rate._next_fetch_at = now + exchange_rate.CACHE_TTL
    exchange_rate._last_rate = (
        UsdtRate(toman_per_usdt, "tabdeal", now - timedelta(seconds=age_seconds)) if toman_per_usdt else None)
