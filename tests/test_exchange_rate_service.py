"""The automatic exchange rate (api/services/exchange_rate.py, crawler/currency.py), in Toman per USDT.

Deterministic: Tabdeal, the stored runs and the clock are replaced. No network, no database.
"""

import ast
import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from api.services import exchange_rate as er
from crawler.currency import ExchangeRateFetcher
from crawler.monitor import DailyMonitor
from db.money import UsdtRate

NOW = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)


@pytest.fixture(autouse=True)
def service(monkeypatch):
    """An empty service at NOW, with Tabdeal down and no stored run. Tests change its parts."""
    monkeypatch.setattr(er, "_last_rate", None)
    monkeypatch.setattr(er, "_next_fetch_at", None)
    monkeypatch.setattr(er, "_fetch_lock", asyncio.Lock(), raising=False)  # a lock belongs to the loop of one test
    parts = SimpleNamespace(now=NOW, tabdeal=AsyncMock(return_value=None), monitor=AsyncMock(return_value=None))
    parts.rate = lambda: er.get_automatic_rate(None)
    monkeypatch.setattr(er, "utc_now", lambda: parts.now)
    monkeypatch.setattr(er, "get_latest_monitor_run_rate", parts.monitor)
    parts.real_fetch = er.fetch_from_tabdeal
    monkeypatch.setattr(er, "fetch_from_tabdeal", parts.tabdeal)
    return parts


@pytest.mark.asyncio
async def test_cached_rate_keeps_its_source_and_time(service):
    service.tabdeal.return_value = 185_000
    assert await service.rate() == UsdtRate(185_000, "tabdeal", NOW)
    service.now += timedelta(minutes=59)
    assert await service.rate() == UsdtRate(185_000, "tabdeal", NOW)
    assert service.tabdeal.await_count == 1


@pytest.mark.asyncio
async def test_when_tabdeal_is_down_the_newest_real_rate_is_used(service):
    service.tabdeal.return_value = 185_000
    await service.rate()
    service.tabdeal.return_value = None
    service.now += 5 * HOUR
    service.monitor.return_value = UsdtRate(170_000, "monitor", NOW - HOUR)
    assert await service.rate() == UsdtRate(185_000, "tabdeal", NOW)
    service.monitor.return_value = UsdtRate(190_000, "monitor", NOW + HOUR)
    assert await service.rate() == UsdtRate(190_000, "monitor", NOW + HOUR)
    assert service.tabdeal.await_count == 2  # not again within 5 minutes after a failure
    service.now += timedelta(minutes=5)
    await service.rate()
    assert service.tabdeal.await_count == 3


@pytest.mark.asyncio
async def test_without_any_source_there_is_no_rate(service):
    assert await service.rate() is None
    assert er.describe(None) is None


def test_stale_means_older_than_24_hours(service):
    exactly, older = (UsdtRate(185_000, "monitor", NOW - 24 * HOUR - timedelta(seconds=s)) for s in (0, 1))
    assert (er.describe(exactly)["age_seconds"], er.describe(exactly)["is_stale"]) == (86_400, False)
    assert (er.describe(older)["age_seconds"], er.describe(older)["is_stale"]) == (86_401, True)


def test_a_time_in_the_future_is_not_fresh(service):
    """Up to 60 seconds are a difference between two clocks: the age is then 0."""
    near, far = (UsdtRate(185_000, "monitor", NOW + timedelta(seconds=s)) for s in (60, 61))
    assert (er.describe(near)["age_seconds"], er.describe(near)["is_stale"]) == (0, False)
    assert far.is_stale(NOW)


@pytest.mark.asyncio
async def test_a_clock_that_is_set_back_asks_again(service):
    service.tabdeal.return_value = 185_000
    await service.rate()
    service.now -= timedelta(seconds=60)
    assert await service.rate() == UsdtRate(185_000, "tabdeal", NOW)  # within the tolerance
    service.now -= 48 * HOUR
    service.tabdeal.return_value = 186_000
    assert await service.rate() == UsdtRate(186_000, "tabdeal", service.now)
    service.now -= 48 * HOUR
    service.tabdeal.return_value = None
    assert await service.rate() is None  # the cached rate is from later: not served, however fresh it looks
    assert service.tabdeal.await_count == 3
    service.now -= HOUR / 2
    await service.rate()
    assert service.tabdeal.await_count == 4  # also after a failure


@pytest.mark.asyncio
async def test_two_callers_make_one_request(service):
    answer = asyncio.Event()

    async def slow_tabdeal():
        await answer.wait()
        return 185_000

    service.tabdeal.side_effect = slow_tabdeal
    callers = asyncio.gather(service.rate(), service.rate())
    for _ in range(5):
        await asyncio.sleep(0)  # both are now in the service
    answer.set()
    assert await callers == [UsdtRate(185_000, "tabdeal", NOW)] * 2
    assert service.tabdeal.await_count == 1


@pytest.mark.asyncio
async def test_a_slow_answer_ends_in_the_stored_rate(service, monkeypatch):
    assert er.FETCH_LIMIT == timedelta(seconds=8)  # the page waits 15 seconds
    monkeypatch.setattr(er, "FETCH_LIMIT", timedelta(milliseconds=50))
    monkeypatch.setattr(httpx.AsyncClient, "get", lambda *_: asyncio.sleep(60))
    monkeypatch.setattr(er, "fetch_from_tabdeal", service.real_fetch)
    service.monitor.return_value = stored = UsdtRate(190_000, "monitor", NOW - HOUR)
    async with asyncio.timeout(5):
        assert await service.rate() == stored


@pytest.mark.asyncio
@pytest.mark.parametrize(("body", "expected"), [
    ({"asks": [["185703.4900000000000000", "262"]]}, 185_703),
    ({"asks": [["185703.5000000000000000", "262"]]}, 185_704),
    *[({"asks": asks}, None) for asks in ([["0.0", "1"]], [["-5", "1"]], [["NaN", "1"]], [["Infinity", "1"]], [[]], [])],
    ({}, None), ([], None), (None, None),
])
async def test_order_book_is_read_the_same_way_by_api_and_crawler(service, monkeypatch, body, expected):
    monkeypatch.setattr(httpx.AsyncClient, "get", AsyncMock(
        return_value=httpx.Response(200, json=body, request=httpx.Request("GET", "https://rate.invalid/"))))
    assert await service.real_fetch() == expected
    crawler_rate = ExchangeRateFetcher(MagicMock(request=lambda url: SimpleNamespace(success=True, data=body))).fetch()
    assert (crawler_rate and crawler_rate.toman_per_usdt) == expected


@pytest.mark.asyncio
async def test_failed_request_gives_no_rate(service, monkeypatch):
    monkeypatch.setattr(httpx.AsyncClient, "get", AsyncMock(side_effect=httpx.ConnectError("boom")))
    assert await service.real_fetch() is None
    fetcher = ExchangeRateFetcher(MagicMock(request=MagicMock(side_effect=OSError("boom"))))
    assert fetcher.fetch() is None
    fetcher._cached_rate = old = UsdtRate(185_000, "tabdeal", NOW)
    assert fetcher.fetch() is old


@pytest.mark.parametrize(("rate", "expected"), [(UsdtRate(200_000, "tabdeal", NOW), 25_000), (None, None)])
def test_crawler_calculates_usd_only_with_a_rate(rate, expected):
    """50,000,000 Toman / 200,000 = 250.00 USD. Without a rate or a price there is no USD value."""
    sellers = [{"id": 1, "shop_id": 1, "shop_name": "Invented", "price": 50_000_000, "availability": True}]
    crawler = MagicMock()
    crawler.get_sellers.return_value = SimpleNamespace(success=True, data={"results": sellers})
    monitor = DailyMonitor(crawler, None, None, MagicMock(), None, None)
    data = monitor._process_product({"preferred_torob_id": "invented"}, rate)
    assert (data.error, data.min_price_rial, data.min_price_usd) == ("", 50_000_000, expected)
    sellers[0]["availability"] = False
    assert monitor._process_product({"preferred_torob_id": "invented"}, rate).min_price_usd is None


def test_rate_of_a_run_is_stored_before_anything_can_fail():
    db = MagicMock(get_watch_list=MagicMock(side_effect=RuntimeError("boom")))
    rate = UsdtRate(200_000, "tabdeal", NOW)
    with pytest.raises(RuntimeError):
        DailyMonitor(None, None, MagicMock(fetch=lambda: rate), db, None, None).run()
    db.set_run_rate.assert_called_once_with(db.start_run(), rate)


@pytest.mark.parametrize("path", ["db/money.py", "crawler/currency.py", "api/services/exchange_rate.py",
                                  "api/services/shipment_calculator.py", "api/schemas/shipments.py"])
def test_no_float_in_money_code(path):
    tree = ast.parse((Path(__file__).parents[1] / path).read_text(encoding="utf-8"))
    assert not [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id == "float"
                or isinstance(node, ast.Constant) and isinstance(node.value, float)]
