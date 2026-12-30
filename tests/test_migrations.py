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
    assert len([row for row in migrated if row[2] == "c"]) == 5  # CHECK: Alembic does not compare the expression


def test_unstamped_database_with_tables_is_refused_until_it_is_stamped(empty):
    _create_from_models()
    _sql(empty, "INSERT INTO shipments (name) VALUES ('invented')")
    before = _structure(empty)

    status, output = _run(empty, "upgrade", "head")
    assert status != 0 and "no Alembic version. Nothing was changed. See README.md, 'Adopt an existing" in output
    assert "alembic stamp" not in output
    assert (_structure(empty), _sql(empty, "SELECT name FROM shipments")) == (before, [("invented",)])

    for arguments in (["stamp", "0001"], ["upgrade", "head"]):
        assert _run(empty, *arguments)[0] == 0
    stamped = _structure(empty)
    assert [row for row in stamped if row[0] != "alembic_version"] == before

    status, output = _run(empty, "downgrade", "base")
    assert status != 0 and "would drop all tables" in output
    assert (_structure(empty), _sql(empty, "SELECT name FROM shipments")) == (stamped, [("invented",)])
    assert _sql(empty, "SELECT version_num FROM alembic_version") == [("0001",)]


def test_creating_the_stores_creates_no_table(empty):
    from crawler.monitor_db import MonitorDB
    from crawler.proxy_health import ProxyHealthStore
    from matcher.store import WatchListStore

    _sql(empty, f"CREATE TABLE {database_guard.MARKER} ()")
    for store in (MonitorDB(), ProxyHealthStore(), WatchListStore("")):
        assert store.conn.info.dbname == "migrations_test"
        store.conn.close()
    assert database_guard.tables(empty) == [database_guard.MARKER]
