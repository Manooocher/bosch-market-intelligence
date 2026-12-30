"""The automatic exchange rate, in Toman per USDT.

Tabdeal is asked at most once per hour. When it does not answer in time, the newest rate that was really
fetched is used: the last one of this process, or the one a crawler run stored. Each keeps its own
source and time, so its age is real. There is no built-in estimate: without a rate the result is None.
"""

import asyncio
import httpx
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from db.models import MonitorRun
from db.money import CLOCK_TOLERANCE, UsdtRate, toman_per_usdt_from_order_book

logger = logging.getLogger(__name__)

CACHE_TTL = timedelta(hours=1)
RETRY_AFTER_FAILURE = timedelta(minutes=5)  # a request does not have to wait for a source that is down
FETCH_LIMIT = timedelta(seconds=8)  # for the whole request: the page gives up after 15 seconds
TABDEAL_URL = "https://api1.tabdeal.org/r/api/v1/depth?symbol=USDTIRT&limit=1"

_last_rate: UsdtRate | None = None
_next_fetch_at: datetime | None = None
_wait = CACHE_TTL  # from the last request to _next_fetch_at
_fetch_lock = asyncio.Lock()  # one request at a time: other callers wait for its answer


def utc_now() -> datetime:
    """The clock for rates and shipments: tests replace it to reach an exact age."""
    return datetime.now(timezone.utc)


async def fetch_from_tabdeal() -> int | None:
    """The current rate in Toman per USDT, or None if the fetch fails."""
    try:
        async with asyncio.timeout(FETCH_LIMIT.total_seconds()), httpx.AsyncClient(timeout=None) as client:
            response = await client.get(TABDEAL_URL)
            response.raise_for_status()
            rate = toman_per_usdt_from_order_book(response.json())
    except (httpx.RequestError, httpx.HTTPStatusError, TimeoutError, ValueError) as e:
        logger.warning(f"Failed to fetch from Tabdeal: {e!r}")
        return None
    logger.info(f"Tabdeal: {rate} Toman per USDT")
    return rate


async def get_latest_monitor_run_rate(session: AsyncSession) -> UsdtRate | None:
    """The newest rate that a crawler run fetched from Tabdeal, with the start of that run as its time.

    A run whose source is "fallback" stored the hard-coded estimate that the crawler used to have.
    A run dated in the future is left out, so that it does not hide an older one with a known age.
    """
    row = (await session.execute(
        select(MonitorRun.exchange_rate_rial, MonitorRun.started_at)  # holds Toman per USDT
        .where(MonitorRun.exchange_rate_source == "tabdeal", MonitorRun.exchange_rate_rial > 0,
               MonitorRun.started_at <= utc_now() + CLOCK_TOLERANCE)
        .order_by(MonitorRun.started_at.desc())
        .limit(1)
    )).first()
    return UsdtRate(row.exchange_rate_rial, "monitor", row.started_at) if row else None


async def get_automatic_rate(session: AsyncSession) -> UsdtRate | None:
    """The rate to use now. It can be stale: the caller checks that."""
    global _last_rate, _next_fetch_at, _wait
    async with _fetch_lock:
        now = utc_now()
        if _last_rate and _last_rate.is_from_the_future(now):
            _last_rate = None  # the clock was set back
        if _next_fetch_at is None or not now < _next_fetch_at <= now + _wait + CLOCK_TOLERANCE:  # due, or set back
            toman_per_usdt = await fetch_from_tabdeal()
            _wait = CACHE_TTL if toman_per_usdt else RETRY_AFTER_FAILURE
            _next_fetch_at = now + _wait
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
        "age_seconds": max(0, int((now - rate.fetched_at).total_seconds())),
        "is_stale": rate.is_stale(now),
    }
