"""Tests write only to a database that is proven to be a test database: by its name and by a marker
table inside it that only seed_test_database.py creates. The address comes from TEST_DB_* alone."""

import re

import psycopg2

MARKER = "test_database_marker"
VARIABLES = ("TEST_DB_HOST", "TEST_DB_PORT", "TEST_DB_NAME", "TEST_DB_USER", "TEST_DB_PASSWORD")


def settings(environ) -> dict[str, str]:
    """The DB_* values for the application. Does not connect."""
    missing = [name for name in VARIABLES if not environ.get(name)]
    if missing:
        raise RuntimeError(f"{', '.join(missing)} not set. DB_*, DB_URL and .env are never used instead.")
    if not re.fullmatch(r"test_\w+|\w+_test", environ["TEST_DB_NAME"]):
        raise RuntimeError("TEST_DB_NAME must start with test_ or end with _test")
    return {name.removeprefix("TEST_"): environ[name] for name in VARIABLES}


def connect(values):
    return psycopg2.connect(host=values["DB_HOST"], port=values["DB_PORT"], dbname=values["DB_NAME"],
                            user=values["DB_USER"], password=values["DB_PASSWORD"], connect_timeout=10)


def tables(values) -> list[str]:
    connection = connect(values)
    connection.set_session(readonly=True)
    with connection.cursor() as cursor:
        cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        names = [name for name, in cursor.fetchall()]
    connection.close()
    return names


def verified_settings(environ) -> dict[str, str]:
    values = settings(environ)
    if MARKER not in tables(values):
        raise RuntimeError(f"the database has no {MARKER} table (see tests/support/seed_test_database.py)")
    return values
