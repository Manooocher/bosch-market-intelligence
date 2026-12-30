"""Alembic on databases that these tests create themselves, next to the test database."""

import database_guard
import pytest
from seed_test_database import alembic

pytestmark = pytest.mark.integration

STRUCTURE = """
    SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull, pg_get_expr(d.adbin, d.adrelid)
    FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid
    LEFT JOIN pg_attrdef d ON (d.adrelid, d.adnum) = (a.attrelid, a.attnum)
    WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r' AND a.attnum > 0 AND NOT a.attisdropped
    UNION ALL
    SELECT conrelid::regclass::text, conname, contype::text, convalidated, pg_get_constraintdef(oid)
    FROM pg_constraint WHERE connamespace = 'public'::regnamespace
    UNION ALL
    SELECT tablename, indexname, 'index', true, indexdef FROM pg_indexes WHERE schemaname = 'public'
"""


def _sql(values, statement):
    connection = database_guard.connect(values)
    with connection, connection.cursor() as cursor:
        cursor.execute(statement)
        rows = cursor.fetchall() if cursor.description else None
    connection.close()
    return rows


def _structure(values):
    """Columns with type, NOT NULL and default; constraints; indexes. PostgreSQL's own wording, with names."""
    return sorted(_sql(values, STRUCTURE), key=repr)


@pytest.fixture
def empty(database_settings, monkeypatch):
    """An empty database, and DB_* for it."""
    server = database_guard.connect(database_settings)
    server.autocommit = True
    drop = "DROP DATABASE IF EXISTS migrations_test WITH (FORCE)"  # FORCE: a connection may still be open
    server.cursor().execute(drop)
    server.cursor().execute("CREATE DATABASE migrations_test")
    monkeypatch.setenv("DB_NAME", "migrations_test")
    yield {**database_settings, "DB_NAME": "migrations_test"}
    server.cursor().execute(drop)
    server.close()


def _run(values, *arguments):
    result = alembic(values, *arguments, capture_output=True)
    return result.returncode, result.stdout + result.stderr


def _create_from_models():
    import db.models  # noqa: F401
    from db.base import Base, database_url
    from sqlalchemy import create_engine

    engine = create_engine(database_url("postgresql+psycopg2"))
    Base.metadata.create_all(engine)
    engine.dispose()


def test_migrations_and_models_describe_the_same_schema(empty):
    assert _run(empty, "upgrade", "head")[0] == 0
    _sql(empty, "CREATE TABLE migration_log ()")
    status, output = _run(empty, "check")  # what `revision --autogenerate` would see
    assert status == 0 and "No new upgrade operations detected" in output
    _sql(empty, "DROP TABLE migration_log, alembic_version")
    migrated = _structure(empty)

    _sql(empty, "DROP SCHEMA public CASCADE")
    _sql(empty, "CREATE SCHEMA public")
    _create_from_models()
    assert migrated == _structure(empty)
    assert len([row for row in migrated if row[2] == "c"]) == 7  # CHECK: Alembic does not compare the expression


def test_unstamped_database_with_tables_is_refused_until_it_is_stamped(empty):
    assert _run(empty, "upgrade", "0001")[0] == 0
    _sql(empty, "DROP TABLE alembic_version")  # now it is like a database from before Alembic
    _sql(empty, "INSERT INTO shipments (name) VALUES ('invented')")
    before = _structure(empty)

    status, output = _run(empty, "upgrade", "head")
    assert status != 0 and "no Alembic version. Nothing was changed. See README.md, 'Adopt an existing" in output
    assert "alembic stamp" not in output
    assert (_structure(empty), _sql(empty, "SELECT name FROM shipments")) == (before, [("invented",)])

    for arguments in (["stamp", "0001"], ["upgrade", "0001"]):
        assert _run(empty, *arguments)[0] == 0
    stamped = _structure(empty)
    assert [row for row in stamped if row[0] != "alembic_version"] == before

    status, output = _run(empty, "downgrade", "base")
    assert status != 0 and "would drop all tables" in output
    assert (_structure(empty), _sql(empty, "SELECT name FROM shipments")) == (stamped, [("invented",)])
    assert _sql(empty, "SELECT version_num FROM alembic_version") == [("0001",)]


# The statements of crawler/monitor_db.py at ff8831a, the crawler that is deployed when 0002 runs, with invented
# values. Only the SET lists of the two upserts are shortened.
OLD_CRAWLER = """
    INSERT INTO monitor_runs (started_at, status) VALUES (now(), 'running');
    INSERT INTO market_snapshot (monitor_run_id, nabkade_product_id, torob_product_id, sku, title, category,
        seller_count, min_price_rial, max_price_rial, avg_price_rial, median_price_rial,
        min_price_usd, max_price_usd, avg_price_usd, median_price_usd, competition_score, price_compression,
        price_dispersion, price_spread, fetched_at, source_method, total_sellers_raw, in_stock_count)
        VALUES (1, 'a', 'b', 'c', 'd', 'e', 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 0.5, 0.5, 0, now(), 'sellers_api', 1, 1);
    INSERT INTO seller_snapshot (market_snapshot_id, seller_id, seller_name, price_rial, original_price_rial,
        has_discount, is_in_stock, shipping_cost, offer_url, seller_score, seller_city, warranty_info, is_promoted,
        extra_info_json) VALUES (1, 'a', 'b', 2, 2, false, true, 0, '', 5, '', '', false, NULL);
    INSERT INTO latest_prices (nabkade_product_id, torob_product_id, sku, title, category, last_fetched_at,
        seller_count, min_price_rial, max_price_rial, avg_price_rial, median_price_rial, min_price_usd,
        max_price_usd, avg_price_usd, median_price_usd, competition_score, updated_at)
        VALUES ('a', 'b', 'c', 'd', 'e', now(), 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, now())
        ON CONFLICT (nabkade_product_id) DO UPDATE SET min_price_usd = EXCLUDED.min_price_usd;
    INSERT INTO product_status (torob_product_id, status, detected_at, last_successful_fetch, error_detail)
        VALUES ('b', 'active', now(), now(), '') ON CONFLICT (torob_product_id) DO UPDATE SET status = EXCLUDED.status;
    INSERT INTO monitor_log (monitor_run_id, nabkade_product_id, event, detail, timestamp)
        VALUES (1, 'a', 'b', 'c', now());
    UPDATE monitor_runs SET finished_at = now(), products_total = 1, products_succeeded = 1, products_failed = 0,
        exchange_rate_rial = 190000, exchange_rate_source = 'tabdeal', duration_ms = 1, status = 'completed'
        WHERE finished_at IS NULL;
"""


def test_0002_keeps_the_rows_and_works_with_the_deployed_crawler(empty):
    def rows():
        return [_sql(empty, f"SELECT * FROM {table} ORDER BY 1") for table in
                ("shipments", "shipment_items", "latest_prices", "market_snapshot", "seller_snapshot")]

    assert _run(empty, "upgrade", "0001")[0] == 0
    _sql(empty, OLD_CRAWLER)
    _sql(empty, """INSERT INTO shipments (name, status, dollar_rate) VALUES ('invented', 'finalized', 190000);
                   INSERT INTO shipment_items (shipment_id, title, unit_purchase_price_usd) VALUES (1, 'invented', 7)""")
    before, structure = rows(), _structure(empty)
    assert _run(empty, "upgrade", "head")[0] == 0
    assert (rows(), _sql(empty, "SELECT * FROM shipment_calculations")) == (before, [])
    _sql(empty, OLD_CRAWLER)
    assert _sql(empty, "SELECT exchange_rate_rial, exchange_rate_toman_per_usdt FROM monitor_runs") == [(190_000, None)] * 2
    assert _run(empty, "downgrade", "0001")[0] == 0
    assert _structure(empty) == structure


@pytest.mark.parametrize(("statement", "reason"), [
    ("""INSERT INTO shipment_calculations (shipment_id, revision, method, reason, rate_toman_per_usd, rate_source,
            rate_at, rate_entered_by, conversion_basis, inputs, result, calculated_at)
        VALUES (1, 1, 'invented', 'invented', 1, 'manual', now(), 'invented', 'invented', '{}', '{}', now())""",
     "holds stored results"),
    ("INSERT INTO monitor_runs (exchange_rate_toman_per_usdt) VALUES (190000)", "10 times too high"),
])
def test_downgrade_of_0002_is_refused_while_it_would_lose_data(empty, statement, reason):
    assert _run(empty, "upgrade", "head")[0] == 0
    _sql(empty, "INSERT INTO shipments (name) VALUES ('invented')")
    _sql(empty, statement)
    before = _structure(empty)
    status, output = _run(empty, "downgrade", "0001")
    assert status != 0 and reason in output
    assert (_structure(empty), _sql(empty, "SELECT version_num FROM alembic_version")) == (before, [("0002",)])


def test_creating_the_stores_creates_no_table(empty):
    from crawler.monitor_db import MonitorDB
    from crawler.proxy_health import ProxyHealthStore
    from matcher.store import WatchListStore

    _sql(empty, f"CREATE TABLE {database_guard.MARKER} ()")
    for store in (MonitorDB(), ProxyHealthStore(), WatchListStore("")):
        assert store.conn.info.dbname == "migrations_test"
        store.conn.close()
    assert database_guard.tables(empty) == [database_guard.MARKER]
