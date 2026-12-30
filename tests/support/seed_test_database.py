"""Fills the test database with a fixed, invented data set: python tests/support/seed_test_database.py"""

import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import database_guard
import network_guard

ROOT = Path(__file__).resolve().parents[2]
LIVE_RATE = 200_000  # Toman per USDT, returned by stubbed_api.py; differs from the monitor rate


def rows():
    from db.models import LatestPrice, MonitorRun, WatchListProduct

    fetched = datetime(2026, 1, 15, 6, 0, tzinfo=timezone.utc)
    listing = "4e47d29c-f134-4ca3-8ef2-04374ab3845b"  # sku and id that test_shipments_integration.py uses
    yield MonitorRun(started_at=fetched, finished_at=fetched, exchange_rate_rial=120_000,
                     exchange_rate_source="fallback", status="completed")  # the old hard-coded estimate: never used
    yield WatchListProduct(nabkade_product_id="test-item", nabkade_title="Invented vacuum cleaner",
                           nabkade_price="45,000,000", canonical_sku="BGL8PRO5", preferred_torob_id=listing)
    yield LatestPrice(nabkade_product_id="test-item", torob_product_id=listing, sku="BGL8PRO5",
                      title="Invented vacuum cleaner", last_fetched_at=fetched, seller_count=3,
                      min_price_rial=40_000_000, median_price_rial=42_000_000, avg_price_rial=43_000_000,
                      max_price_rial=47_000_000)


def alembic(values, *arguments, **options):
    """Runs Alembic on exactly this database. A new process, because db.base reads the address on import;
    without DB_URL, because that would win over DB_* and could name a real database."""
    env = {name: value for name, value in os.environ.items() if name != "DB_URL"} | values
    return subprocess.run([sys.executable, "-m", "alembic", *arguments], cwd=ROOT, env=env, text=True, **options)


def seed(values) -> None:
    existing = database_guard.tables(values)
    if existing and database_guard.MARKER not in existing:
        raise RuntimeError("the database has tables but no marker: nothing was changed")
    with database_guard.connect(values) as connection, connection.cursor() as cursor:
        cursor.execute(f"CREATE TABLE IF NOT EXISTS {database_guard.MARKER} ()")

    alembic(values, "upgrade", "head", check=True)
    os.environ.update(values)
    import db.models  # noqa: F401  (registers all tables)
    from db.base import Base, database_url
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    with Session(create_engine(database_url("postgresql+psycopg2"))) as session, session.begin():
        session.execute(text(f"TRUNCATE {', '.join(Base.metadata.tables)} RESTART IDENTITY CASCADE"))
        session.add_all(rows())


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    with tempfile.NamedTemporaryFile() as log:
        network_guard.install(log.name, os.getenv("TEST_DB_HOST", ""))
        seed(database_guard.settings(os.environ))
    print("Test database seeded")
