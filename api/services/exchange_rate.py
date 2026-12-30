"""The automatic exchange rate, in Toman per USDT.

Tabdeal is asked at most once per hour. When it does not answer, the newest rate that was really
fetched is used: the last one of this process, or the one a crawler run stored. Each keeps its own
source and time, so its age is real. There is no built-in estimate: without a rate the result is None.
"""

import httpx
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from db.models import MonitorRun
from db.money import UsdtRate, toman_per_usdt_from_order_book

logger = logging.getLogger(__name__)

CACHE_TTL = timedelta(hours=1)
RETRY_AFTER_FAILURE = timedelta(minutes=5)  # a request does not have to wait for a source that is down
TABDEAL_URL = "https://api1.tabdeal.org/r/api/v1/depth?symbol=USDTIRT&limit=1"

_last_rate: UsdtRate | None = None
_next_fetch_at: datetime | None = None


def utc_now() -> datetime:
    """The clock for rates and shipments: tests replace it to reach an exact age."""
    return datetime.now(timezone.utc)


async def fetch_from_tabdeal(timeout: int = 10) -> int | None:
    """The current rate in Toman per USDT, or None if the fetch fails."""
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(TABDEAL_URL)
            response.raise_for_status()
            rate = toman_per_usdt_from_order_book(response.json())
    except (httpx.RequestError, httpx.HTTPStatusError, ValueError) as e:
        logger.warning(f"Failed to fetch from Tabdeal: {e}")
        return None
    logger.info(f"Tabdeal: {rate} Toman per USDT")
    return rate


async def get_latest_monitor_run_rate(session: AsyncSession) -> UsdtRate | None:
    """The newest rate that a crawler run fetched from Tabdeal, with the start of that run as its time.

    A run whose source is "fallback" stored the hard-coded estimate that the crawler used to have.
    """
    row = (await session.execute(
        select(MonitorRun.exchange_rate_rial, MonitorRun.started_at)  # holds Toman per USDT
        .where(MonitorRun.exchange_rate_source == "tabdeal", MonitorRun.exchange_rate_rial > 0)
        .order_by(MonitorRun.started_at.desc())
        .limit(1)
    )).first()
    return UsdtRate(row.exchange_rate_rial, "monitor", row.started_at) if row else None


async def get_automatic_rate(session: AsyncSession) -> UsdtRate | None:
    """The rate to use now. It can be stale: the caller checks that."""
    global _last_rate, _next_fetch_at
    now = utc_now()
    if _next_fetch_at is None or now >= _next_fetch_at:
        toman_per_usdt = await fetch_from_tabdeal()
        _next_fetch_at = now + (CACHE_TTL if toman_per_usdt else RETRY_AFTER_FAILURE)
        if toman_per_usdt:
            _last_rate = UsdtRate(toman_per_usdt, "tabdeal", now)

    if _last_rate and now - _last_rate.fetched_at < CACHE_TTL:
        return _last_rate
    rates = [rate for rate in (_last_rate, await get_latest_monitor_run_rate(session)) if rate]
    return max(rates, key=lambda rate: rate.fetched_at, default=None)


def describe(rate: UsdtRate | None) -> dict | None:
    """The rate as the API returns it."""
    now = utc_now()
    return rate and {
        "toman_per_usdt": rate.toman_per_usdt,
        "source": rate.source,
        "fetched_at": rate.fetched_at,
        "age_seconds": int((now - rate.fetched_at).total_seconds()),
        "is_stale": rate.is_stale(now),
    }
