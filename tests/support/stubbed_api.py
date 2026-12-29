"""The real API for the integration tests, with a fixed exchange rate instead of the Tabdeal call."""

from unittest.mock import AsyncMock

from api.main import app
from api.services import exchange_rate
from seed_test_database import LIVE_RATE

real_fetch = exchange_rate.fetch_from_tabdeal
exchange_rate.fetch_from_tabdeal = AsyncMock(return_value=LIVE_RATE)
exchange_rate.TABDEAL_URL = "https://rate.invalid/"


@app.get("/test/real-rate")
async def real_rate():
    """Runs the code behind the stub, to prove that the network guard covers this process."""
    return await real_fetch()
