"""Integration tests for the Shipment module (Phase 7.4).

These hit a REAL running uvicorn server + PostgreSQL over HTTP (as the app runs
in production), rather than TestClient's in-process portal — avoiding asyncpg
connection-reuse conflicts. A session fixture starts uvicorn on a test port.

The database is the seeded test database named by TEST_DB_*, and the exchange rate is
fixed (tests/support/stubbed_api.py). README, Testing, tells how to run them.
"""
import json
import os
import re
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import httpx
import network_guard
import pytest
from seed_test_database import LIVE_RATE

from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

BASE_PORT = 8010
pytestmark = pytest.mark.integration


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture(scope="session")
def server_url(database_settings):
    port = _free_port()
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "stubbed_api:app", "--app-dir", "tests/support",
         "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT),
        env={**os.environ, **database_settings},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{port}"
    # wait for readiness (trust_env=False to bypass ambient HTTP/SOCKS proxy vars)
    for _ in range(40):
        try:
            httpx.get(f"{base}/api/system/health", timeout=2, trust_env=False)
            break
        except Exception:
            time.sleep(0.5)
    yield base
    proc.terminate()
    proc.wait(timeout=10)


@pytest.fixture()
def client(server_url):
    with httpx.Client(base_url=server_url, timeout=30, trust_env=False) as c:
        yield c


def _sql(statement, *values):
    from db.sync import connect
    conn = connect()
    with conn, conn.cursor() as cur:
        cur.execute(statement, values)
        rows = cur.fetchall() if cur.description else None
    conn.close()
    return rows


def _set_rate(client, toman_per_usdt, age_seconds=0):
    assert client.post(f"/test/rate/{toman_per_usdt}/{age_seconds}").status_code == 200


@pytest.fixture(autouse=True)
def cleanup(client, integration_database):
    """The seeded rows and a fresh automatic rate, before and after each test."""
    def reset():
        mine = "IN (SELECT id FROM shipments WHERE name LIKE 'ZZTEST%%')"
        for table in ("shipment_calculations", "shipment_items", "shipment_costs"):
            _sql(f"DELETE FROM {table} WHERE shipment_id {mine}")
        _sql("DELETE FROM shipments WHERE name LIKE 'ZZTEST%%'")
        _sql("DELETE FROM monitor_runs WHERE products_total = -1")
        _sql("DELETE FROM market_snapshot WHERE title LIKE 'ZZTEST%%'")
        _sql("DELETE FROM latest_prices WHERE title LIKE 'ZZTEST%%'")
        _sql("UPDATE latest_prices SET min_price_rial = 40000000, median_price_rial = 42000000, title = 'Invented', "
             "last_fetched_at = '2026-01-15 06:00+00' WHERE sku = 'BGL8PRO5'")
        _set_rate(client, LIVE_RATE)
    reset()
    yield
    reset()


WASHER_TOROB = "4e47d29c-f134-4ca3-8ef2-04374ab3845b"  # BGL8PRO5 (has market data)

PAYLOAD = {
    "name": "ZZTEST Integration",
    "notes": "integration",
    "items": [
        {"title": "Washer", "sku": "BGL8PRO5", "quantity": 20,
         "unit_purchase_price_usd": 450, "torob_product_id": WASHER_TOROB},
        {"title": "Vacuum", "sku": "NOPE-SKU-999", "quantity": 10,
         "unit_purchase_price_usd": 200},
    ],
    "costs": [
        {"cost_type": "shipping", "description": "sea", "amount_usd": 1500},
        {"cost_type": "customs", "description": "duty", "amount_usd": 800},
    ],
}


def test_create_shipment(client):
    r = client.post("/api/shipments", json=PAYLOAD)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["status"] == "draft"
    assert d["name"] == "ZZTEST Integration"
    assert len(d["items"]) == 2
    assert len(d["costs"]) == 2


def test_calculation_verification(client):
    d = client.post("/api/shipments", json=PAYLOAD).json()
    assert float(d["total_value_usd"]) == 11000.0
    assert float(d["total_costs_usd"]) == 2300.0
    washer, vacuum = d["items"][0], d["items"][1]
    assert float(washer["landed_cost_usd"]) == pytest.approx(544.09, abs=0.02)
    assert float(washer["allocated_cost_per_unit_usd"]) == pytest.approx(94.09, abs=0.02)
    assert float(vacuum["landed_cost_usd"]) == pytest.approx(241.82, abs=0.02)
    assert float(vacuum["allocated_cost_per_unit_usd"]) == pytest.approx(41.82, abs=0.02)
    assert washer["landed_cost_per_unit_toman"] is not None
    assert float(washer["landed_cost_per_unit_toman"]) > 0


AUTOMATIC = {"rate_source": "automatic", "rate_toman_per_usdt": LIVE_RATE}
MANUAL = {"rate_source": "manual", "rate_toman_per_usd": 210_000, "entered_by": " Invented Name "}


def _create(client):
    return client.post("/api/shipments", json=PAYLOAD).json()["id"]


def _fingerprint(client, sid, query=""):
    return client.get(f"/api/shipments/{sid}{query}").json()["inputs_fingerprint"]


def _finalize(client, sid, body):
    """Sends the fingerprint of the present preview, as the page does, unless the body has its own."""
    seen = _fingerprint(client, sid) or "0" * 64  # a finalized shipment has none
    return client.post(f"/api/shipments/{sid}/finalize", json=body and {"inputs_fingerprint": seen} | body)


def _stored(sid):
    return _sql("""SELECT revision, rate_source, rate_toman_per_usd, rate_toman_per_usdt, rate_entered_by,
                   conversion_basis, spread_toman_per_usd, rate_at, inputs, result
                   FROM shipment_calculations WHERE shipment_id = %s""", sid)


def _monitor_run(toman_per_usdt, hours_from_now):
    _sql("""INSERT INTO monitor_runs (started_at, exchange_rate_rial, exchange_rate_source, products_total)
            VALUES (now() + %s * interval '1 hour', %s, 'tabdeal', -1)""", hours_from_now, toman_per_usdt)


def _wait_for_lock(requests):
    for _ in range(100):
        if _sql("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'") == [(requests,)]:
            return
        time.sleep(0.1)
    pytest.fail("the requests did not wait for the row")


def _assert_nothing_written(client, sid):
    shipment = client.get(f"/api/shipments/{sid}").json()
    assert (shipment["status"], shipment["finalized_at"], _stored(sid)) == ("draft", None, [])
    assert _sql("SELECT dollar_rate FROM shipments WHERE id = %s", sid) == [(None,)]
    assert _sql("SELECT coalesce(sum(landed_cost_usd), 0) FROM shipment_items WHERE shipment_id = %s", sid) == [(0,)]


def _shape(value):
    """Keys and JSON types."""
    if isinstance(value, dict):
        return {key: _shape(item) for key, item in value.items()}
    return [_shape(value[0])] if isinstance(value, list) else type(value).__name__


@pytest.mark.parametrize(("body", "toman_per_usd"), [(AUTOMATIC, 200_000), (MANUAL, 210_000)])
def test_finalized_result_never_changes(client, body, toman_per_usd):
    sid = _create(client)
    finalized = _finalize(client, sid, body)
    assert finalized.status_code == 200, finalized.text
    before = client.get(f"/api/shipments/{sid}").json()
    assert before == finalized.json()
    assert (before["status"], before["result_status"], before["dollar_rate"]) == ("finalized", "stored", toman_per_usd)
    # 5985/11 USD (see test_shipment_calculator.py): * 200,000 = 108,818,181.8; * 210,000 = 114,259,090.9
    landed = {200_000: 108_818_182, 210_000: 114_259_091}[toman_per_usd]
    assert before["items"][0]["landed_cost_per_unit_toman"] == landed
    assert [item["market_fetched_at"] for item in before["items"]] == ["2026-01-15T06:00:00Z", None]

    _set_rate(client, 150_000)
    _sql("UPDATE latest_prices SET min_price_rial = 1000000, median_price_rial = 2000000, title = 'Changed', "
         "last_fetched_at = now()")
    _sql("""INSERT INTO monitor_runs (started_at, exchange_rate_rial, exchange_rate_source, products_total)
            VALUES (now(), 160000, 'tabdeal', -1)""")
    assert client.get(f"/api/shipments/{sid}").json() == before
    assert client.get(f"/api/shipments/{sid}?manual_rate_toman_per_usd=999").json() == before


def test_response_has_the_types_of_the_contract(client):
    contract = (ROOT / "frontend/API_CONTRACT.md").read_text(encoding="utf-8")
    examples = contract.split("`GET /api/shipments/{id}`")[1].split("```json")
    example, draft, manual = (json.loads(part.split("```")[0]) for part in examples[1:4])
    sid = _create(client)
    assert _shape(client.get(f"/api/shipments/{sid}").json()) == _shape(example | draft)
    assert _shape(_finalize(client, sid, AUTOMATIC).json()) == _shape(example)
    assert _shape(_finalize(client, _create(client), MANUAL).json()) == _shape(example | manual)


@pytest.mark.parametrize(("rate", "age", "reason"), [
    (LIVE_RATE, 24 * 3600, None),
    (LIVE_RATE, 24 * 3600 + 1, "rate_stale"),
    (0, 0, "rate_missing"),
    (LIVE_RATE + 1, 0, "rate_changed"),
])
def test_automatic_rate_finalizes_only_when_fresh_and_as_shown(client, rate, age, reason):
    sid = _create(client)
    _set_rate(client, rate, age)
    response = _finalize(client, sid, AUTOMATIC)
    if reason is None:
        (row,) = _stored(sid)
        assert row[:7] == (1, "tabdeal", LIVE_RATE, LIVE_RATE, None, "assumed_1_usd_1_usdt", 0)
        assert response.json()["finalized_at"] and client.put(f"/api/shipments/{sid}", json={}).status_code == 400
        assert row[8]["items"][0]["market"].items() >= {"listing_id": WASHER_TOROB, "min_toman": "40000000"}.items()
    else:
        assert (response.status_code, response.json()["detail"]["code"]) == (409, reason)
        _assert_nothing_written(client, sid)


def test_a_run_dated_in_the_future_does_not_finalize(client):
    sid = _create(client)
    _set_rate(client, 0)  # Tabdeal is down
    _monitor_run(LIVE_RATE, 48)
    response = _finalize(client, sid, AUTOMATIC)
    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "rate_missing"
    _assert_nothing_written(client, sid)


def test_a_monitor_rate_finalizes_and_a_run_in_the_future_does_not_hide_it(client):
    sid = _create(client)
    _set_rate(client, 0)
    _monitor_run(190_000, -3)
    _monitor_run(LIVE_RATE, 48)
    assert client.get(f"/api/shipments/{sid}").json()["automatic_rate"]["toman_per_usdt"] == 190_000
    response = _finalize(client, sid, AUTOMATIC | {"rate_toman_per_usdt": 190_000})
    assert response.status_code == 200, response.text
    (row,) = _stored(sid)
    assert row[:7] == (1, "monitor", 190_000, 190_000, None, "assumed_1_usd_1_usdt", 0)
    assert abs(datetime.now(timezone.utc) - timedelta(hours=3) - row[7]) < timedelta(minutes=1)


@pytest.mark.parametrize("body", [AUTOMATIC, MANUAL])
@pytest.mark.parametrize("change", ["market price", "market time", "item", "cost"])
def test_inputs_that_changed_after_the_preview_are_refused(client, change, body):
    sid = _create(client)
    seen = _fingerprint(client, sid)
    assert _fingerprint(client, sid, "?manual_rate_toman_per_usd=210000") == seen  # the rate is compared on its own
    if change == "market price":
        _sql("UPDATE latest_prices SET min_price_rial = min_price_rial + 1 WHERE sku = 'BGL8PRO5'")
    elif change == "market time":
        _sql("UPDATE latest_prices SET last_fetched_at = '2026-01-16 06:00+00' WHERE sku = 'BGL8PRO5'")
    elif change == "item":
        items = [PAYLOAD["items"][0] | {"unit_purchase_price_usd": 540}, PAYLOAD["items"][1]]
        assert client.put(f"/api/shipments/{sid}", json={"items": items}).status_code == 200
    else:
        assert client.put(f"/api/shipments/{sid}", json={"costs": PAYLOAD["costs"][:1]}).status_code == 200
    response = _finalize(client, sid, body | {"inputs_fingerprint": seen})
    assert (response.status_code, response.json()["detail"]["code"]) == (409, "inputs_changed")
    _assert_nothing_written(client, sid)
    assert _finalize(client, sid, body).status_code == 200  # with the fingerprint of the new preview
    assert _fingerprint(client, sid) is None


def test_stored_amounts_are_text_with_two_decimals_or_the_entered_digits(client):
    """The second item gets no share. First item: 10.1250001 / 3 = 3.375 per unit, landed 0.5 + 3.375 = 3.875."""
    def store(costs):
        items = [{"title": "Invented", "quantity": 3, "unit_purchase_price_usd": "0.5"},
                 {"title": "Gift", "sku": "BGL8PRO5", "quantity": 7, "unit_purchase_price_usd": "0"}]
        sid = client.post("/api/shipments", json=PAYLOAD | {"items": items, "costs": costs}).json()["id"]
        assert _finalize(client, sid, AUTOMATIC).status_code == 200
        return _stored(sid)[0][8:]

    def amounts(value, key=""):
        if isinstance(value, (dict, list)):
            for name, part in value.items() if isinstance(value, dict) else [(key, part) for part in value]:
                yield from amounts(part, name)
        elif key.endswith(("_usd", "_toman")) and value is not None:
            yield value

    inputs, result = store([{"cost_type": "shipping", "amount_usd": "10.125"},
                            {"cost_type": "other", "amount_usd": "0.0000001"}])
    assert [item["unit_purchase_price_usd"] for item in inputs["items"]] == ["0.5", "0"]
    assert [cost["amount_usd"] for cost in inputs["costs"]] == ["10.125", "0.0000001"]
    assert (result["total_value_usd"], result["total_costs_usd"]) == ("1.5", "10.1250001")
    calculated = ("allocated_cost_usd", "allocated_cost_per_unit_usd", "landed_cost_usd")
    assert [[item[key] for key in calculated] for item in result["items"]] == [["10.13", "3.38", "3.88"], ["0.00"] * 3]
    without_costs = store([])
    assert without_costs[1]["total_costs_usd"] == "0"
    for value in amounts([inputs, result, *without_costs]):
        assert isinstance(value, str) and re.fullmatch(r"-?\d+(\.\d+)?", value), value


@pytest.mark.parametrize(("rate", "age"), [(LIVE_RATE, 0), (LIVE_RATE, 10 * 24 * 3600), (0, 0)])
def test_manual_rate_finalizes_whatever_the_automatic_one_is(client, rate, age):
    sid = _create(client)
    _set_rate(client, rate, age)
    assert _finalize(client, sid, MANUAL).status_code == 200
    (row,) = _stored(sid)
    assert row[:7] == (1, "manual", 210_000, None, "Invented Name", "stated_per_usd", None)
    assert abs(datetime.now(timezone.utc) - row[7]) < timedelta(minutes=1)


@pytest.mark.parametrize("body", [
    None, {}, AUTOMATIC | MANUAL, MANUAL | {"rate_toman_per_usdt": 1}, MANUAL | {"rate_toman_per_usd": 0},
    MANUAL | {"rate_toman_per_usd": -1}, MANUAL | {"rate_toman_per_usd": 1.5}, MANUAL | {"rate_toman_per_usd": 10**12},
    MANUAL | {"entered_by": "  "}, {"rate_source": "manual", "rate_toman_per_usd": 1}, {"rate_source": "automatic"},
    AUTOMATIC | {"inputs_fingerprint": None}, MANUAL | {"inputs_fingerprint": "short"},
])
def test_invalid_finalize_body_writes_nothing(client, body):
    sid = _create(client)
    assert _finalize(client, sid, body).status_code == 422
    _assert_nothing_written(client, sid)


@pytest.mark.parametrize("body", [AUTOMATIC, MANUAL])
@pytest.mark.parametrize("items", [[], [PAYLOAD["items"][0] | {"unit_purchase_price_usd": 0}]])
def test_shipment_without_a_purchase_price_is_not_finalized(client, items, body):
    sid = _create(client)
    assert client.put(f"/api/shipments/{sid}", json={"items": items}).status_code == 200
    response = _finalize(client, sid, body)
    assert (response.status_code, response.json()["detail"]["code"]) == (409, "no_purchase_value")
    _assert_nothing_written(client, sid)


def test_two_finalize_requests_write_one_calculation(client):
    """Both wait for the row that this test locks, so they are in the endpoint at the same time."""
    from db.sync import connect
    sid = _create(client)
    lock = connect()
    lock.cursor().execute("SELECT 1 FROM shipments WHERE id = %s FOR UPDATE", (sid,))
    with ThreadPoolExecutor() as pool:
        requests = [pool.submit(_finalize, client, sid, body) for body in (AUTOMATIC, MANUAL)]
        _wait_for_lock(2)
        lock.rollback()
        assert sorted(request.result().status_code for request in requests) == [200, 400]
    lock.close()
    assert len(_stored(sid)) == 1


@pytest.mark.parametrize("edit_first", [True, False])
def test_an_edit_and_a_finalize_at_the_same_time(client, edit_first):
    """Both wait for the row that this test locks; the one that waits longer goes first."""
    from db.sync import connect
    sid = _create(client)
    edited = {"items": [PAYLOAD["items"][0] | {"unit_purchase_price_usd": 540}]}
    calls = [lambda: client.put(f"/api/shipments/{sid}", json=edited), lambda: _finalize(client, sid, AUTOMATIC)]
    lock = connect()
    lock.cursor().execute("SELECT 1 FROM shipments WHERE id = %s FOR UPDATE", (sid,))
    with ThreadPoolExecutor() as pool:
        requests = []
        for call in calls if edit_first else reversed(calls):
            requests.append(pool.submit(call))
            _wait_for_lock(len(requests))
        lock.rollback()
        first, second = (request.result() for request in requests)
    lock.close()
    prices = _sql("SELECT unit_purchase_price_usd FROM shipment_items WHERE shipment_id = %s ORDER BY id", sid)
    if edit_first:  # the user saw the old items
        assert (first.status_code, second.status_code) == (200, 409)
        assert second.json()["detail"]["code"] == "inputs_changed"
        assert prices == [(540,)]
        _assert_nothing_written(client, sid)
    else:
        assert (first.status_code, second.status_code, prices) == (200, 400, [(450,), (200,)])
        assert [item["unit_purchase_price_usd"] for item in _stored(sid)[0][8]["items"]] == ["450", "200"]


def test_finalized_immutable(client):
    sid = _create(client)
    _finalize(client, sid, AUTOMATIC)
    assert client.put(f"/api/shipments/{sid}", json={"name": "x"}).status_code == 400
    assert client.delete(f"/api/shipments/{sid}").status_code == 400
    assert _finalize(client, sid, AUTOMATIC).status_code == 400


def test_finalized_without_a_stored_calculation_has_no_toman_result(client):
    sid = _create(client)
    _sql("UPDATE shipments SET status = 'finalized', dollar_rate = 200000 WHERE id = %s", sid)
    _sql("UPDATE shipment_items SET allocated_cost_usd = 1.5, landed_cost_usd = 7.25 WHERE shipment_id = %s", sid)
    shipment = client.get(f"/api/shipments/{sid}").json()
    assert (shipment["result_status"], shipment["rate"], shipment["total_costs_usd"]) == ("no_stored_result", None, "2300")
    for item in shipment["items"]:
        assert (item["allocated_cost_per_unit_usd"], item["landed_cost_usd"]) == ("1.5", "7.25")
        assert {value for key, value in item.items() if key.endswith(("_toman", "_pct", "profitable"))} == {None}


def test_costs_of_a_shipment_without_items_are_shown(client):
    sid = _create(client)
    shipment = client.put(f"/api/shipments/{sid}", json={"items": []}).json()
    assert (shipment["items"], shipment["total_value_usd"], shipment["total_costs_usd"]) == ([], "0", "2300")


def test_costs_without_a_share_by_value_are_null(client):
    """20 units at 0 USD, costs of 2,300 USD. test_shipment_without_a_purchase_price_is_not_finalized refuses this draft."""
    items = [PAYLOAD["items"][0] | {"unit_purchase_price_usd": 0}]
    shipment = client.put(f"/api/shipments/{_create(client)}", json={"items": items}).json()
    assert (shipment["total_value_usd"], shipment["total_costs_usd"]) == ("0", "2300")
    (item,) = shipment["items"]
    assert (item["unit_purchase_price_usd"], item["total_value_usd"]) == ("0", "0")
    assert {item[key] for key in ("allocated_cost_usd", "allocated_cost_per_unit_usd", "landed_cost_usd",
                                  "landed_cost_per_unit_toman")} == {None}


def test_draft_preview_at_an_automatic_or_a_manual_rate(client):
    sid = _create(client)
    _set_rate(client, LIVE_RATE, 24 * 3600 + 1)
    draft = client.get(f"/api/shipments/{sid}").json()
    assert (draft["rate"]["rate_source"], draft["rate"]["rate_toman_per_usd"]) == ("tabdeal", LIVE_RATE)
    assert (draft["automatic_rate"]["age_seconds"], draft["automatic_rate"]["is_stale"]) == (86_401, True)
    assert "older than 24 hours: finalizing needs" in draft["message"]

    manual = client.get(f"/api/shipments/{sid}?manual_rate_toman_per_usd=210000").json()
    assert (manual["rate"]["rate_source"], manual["rate"]["rate_toman_per_usdt"]) == ("manual", None)
    assert manual["items"][0]["landed_cost_per_unit_toman"] == 114_259_091
    assert manual["automatic_rate"] == draft["automatic_rate"]
    assert client.get(f"/api/shipments/{sid}?manual_rate_toman_per_usd=0").status_code == 422
    _assert_nothing_written(client, sid)


def test_monitor_rate_has_the_time_of_its_run_and_an_estimate_is_never_used(client):
    from crawler.monitor_db import MonitorDB
    from db.money import UsdtRate
    _set_rate(client, 0)  # Tabdeal is down; the seeded run stored the estimate
    overview = client.get("/api/market/overview").json()
    assert (overview["exchange_rate"], overview["usd_irt_rate"], overview["usd_irt_source"]) == (None, None, None)

    db = MonitorDB()
    run_id = db.start_run()
    db.set_run_rate(run_id, UsdtRate(190_000, "tabdeal", datetime.now(timezone.utc)))
    db.finish_run(run_id, {"total": -1})
    without_rate = db.start_run()
    row = {"nabkade_product_id": "ZZTEST", "title": "ZZTEST", "min_price_rial": 1}
    db.insert_snapshot(without_rate, row)
    db.upsert_latest(row)
    db.finish_run(without_rate, {"total": -1})
    db.close()
    assert _sql("SELECT exchange_rate_rial, exchange_rate_toman_per_usdt FROM monitor_runs WHERE id = %s", run_id) == [
        (190_000, 190_000)]
    assert _sql("SELECT exchange_rate_toman_per_usdt FROM monitor_runs WHERE id = %s", without_rate) == [(None,)]
    usd = "min_price_usd, max_price_usd, avg_price_usd, median_price_usd"
    for table in ("market_snapshot", "latest_prices"):  # no rate: NULL, not 0
        assert _sql(f"SELECT {usd} FROM {table} WHERE title = 'ZZTEST'") == [(None,) * 4]
    ((started_at,),) = _sql("UPDATE monitor_runs SET started_at = started_at - interval '3 hours' WHERE id = %s "
                            "RETURNING started_at", run_id)
    rate = client.get("/api/market/overview").json()["exchange_rate"]
    assert (rate["toman_per_usdt"], rate["source"], rate["is_stale"]) == (190_000, "monitor", False)
    assert datetime.fromisoformat(rate["fetched_at"]) == started_at


def test_products_have_no_usd_price(client):
    _sql("UPDATE latest_prices SET min_price_usd = 1")
    (product,) = client.get("/api/products").json()["products"]
    assert {product[key] for key in product if key.endswith("_usd")} == {None}


def test_margin_with_market_data(client):
    d = client.post("/api/shipments", json={
        "name": "ZZTEST Margin",
        "items": [{"title": "Vacuum", "sku": "BGL8PRO5", "quantity": 1,
                   "unit_purchase_price_usd": 200}],
        "costs": [],
    }).json()
    it = d["items"][0]
    assert it["market_min_toman"] is not None
    assert it["market_median_toman"] is not None
    assert it["margin_vs_min_pct"] is not None
    assert it["is_profitable"] in (True, False)
    expected = float(it["market_min_toman"]) - float(it["landed_cost_per_unit_toman"])
    assert float(it["margin_vs_min_toman"]) == pytest.approx(expected, abs=1)


def test_unknown_sku_no_crash(client):
    d = client.post("/api/shipments", json={
        "name": "ZZTEST Unknown",
        "items": [{"title": "Unknown", "sku": "NOPE-ABC", "quantity": 1,
                   "unit_purchase_price_usd": 100}],
        "costs": [],
    }).json()
    it = d["items"][0]
    assert it["market_min_toman"] is None
    assert it["margin_vs_min_pct"] is None
    assert it["is_profitable"] is None
    assert it["landed_cost_usd"] is not None


def test_empty_shipment(client):
    r = client.post("/api/shipments", json={"name": "ZZTEST empty", "items": [], "costs": []})
    assert r.status_code == 422


def test_zero_quantity(client):
    r = client.post("/api/shipments", json={
        "name": "ZZTEST qty0",
        "items": [{"title": "x", "quantity": 0, "unit_purchase_price_usd": 10}],
        "costs": [],
    })
    assert r.status_code == 422


def test_negative_price(client):
    r = client.post("/api/shipments", json={
        "name": "ZZTEST neg",
        "items": [{"title": "x", "quantity": 1, "unit_purchase_price_usd": -5}],
        "costs": [],
    })
    assert r.status_code == 422


def test_list_shipments(client):
    client.post("/api/shipments", json=PAYLOAD)
    client.post("/api/shipments", json=PAYLOAD)
    rows = client.get("/api/shipments").json()
    assert isinstance(rows, list)
    mine = [x for x in rows if x["name"] == "ZZTEST Integration"]
    assert len(mine) == 2
    assert all(k in mine[0] for k in ["id", "name", "status", "item_count", "total_value_usd"])


def test_get_nonexistent_404(client):
    assert client.get("/api/shipments/999999").status_code == 404


def test_cross_module_no_regression(client):
    """Existing endpoints still work (cross-module integration)."""
    assert client.get("/api/products").status_code == 200
    assert client.get("/api/margins").status_code == 200
    assert client.get("/api/market/overview").status_code == 200
    assert client.get("/api/system/health").status_code == 200
    assert client.get(f"/api/products/{WASHER_TOROB}").status_code == 200


def test_overview_uses_the_stubbed_rate(client):
    overview = client.get("/api/market/overview").json()
    assert (overview["usd_irt_rate"], overview["total_products"]) == (LIVE_RATE, 1)
    assert overview["exchange_rate"]["toman_per_usdt"] == LIVE_RATE


def test_guard_covers_the_server_process(client):
    """The service swallows the error, so only the record shows that it tried."""
    assert client.get("/test/real-rate").json() is None
    assert network_guard.take_attempts() == ["rate.invalid"]
