"""Alembic environment. The address is the one the API uses (db.base), with the synchronous driver."""

import logging
import sys

from alembic import context
from alembic.util import CommandError
from sqlalchemy import create_engine

import db.models  # noqa: F401  (registers all tables)
from db.base import Base, engine

IGNORED_TABLES = {"migration_log"}  # made by legacy/002; nothing uses it

if context.is_offline_mode():
    raise CommandError("--sql is not supported: revision 0001 has to look at the database first")

logging.basicConfig()
logging.getLogger("alembic").setLevel(logging.INFO)

url = engine.url.set(drivername="postgresql+psycopg2")
print(f"Database: host {url.host}, port {url.port or 'default'}, name {url.database}", file=sys.stderr, flush=True)

with create_engine(url).connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        compare_server_default=True,
        include_name=lambda name, kind, parents: kind != "table" or name not in IGNORED_TABLES,
    )
    with context.begin_transaction():
        context.run_migrations()
