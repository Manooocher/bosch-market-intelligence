"""The test-database guard (tests/support/database_guard.py) and the seed script."""

import os
import socket
import subprocess
import sys
from pathlib import Path

import database_guard
import dotenv
import psycopg2
import pytest
import seed_test_database

VALID = dict(TEST_DB_HOST="127.0.0.1", TEST_DB_PORT="1", TEST_DB_NAME="market_test", TEST_DB_USER="dummy",
             TEST_DB_PASSWORD="dummy")
APPLICATION = dict(DB_HOST="127.0.0.1", DB_PORT="1", DB_NAME="market_test", DB_USER="dummy", DB_PASSWORD="dummy")
DB_URL = {"DB_URL": "postgresql+asyncpg://127.0.0.1:1/market_test"}
WRITING_TESTS = ["tests/test_shipments_integration.py", "crawler/test_infrastructure.py"]


def _pytest(path, **env):
    env = {k: v for k, v in os.environ.items() if k != "CI" and "DB_" not in k} | env
    return subprocess.run([sys.executable, "-m", "pytest", "-x", "-rs", path], cwd=Path(__file__).parents[1],
                          text=True, capture_output=True, env=env)


def test_only_test_settings_reach_the_application():
    assert database_guard.settings({**VALID, **DB_URL, "DB_NAME": "market"}) == APPLICATION


@pytest.mark.parametrize("environ, message", [
    ({**APPLICATION, **DB_URL}, "TEST_DB_HOST, TEST_DB_PORT, TEST_DB_NAME, TEST_DB_USER, TEST_DB_PASSWORD not set"),
    ({**VALID, **APPLICATION, "TEST_DB_NAME": ""}, "TEST_DB_NAME not set"),
    ({**VALID, "TEST_DB_NAME": "market"}, "must start with test_ or end with _test"),
    ({**VALID, "TEST_DB_NAME": "latest"}, "must start with test_ or end with _test"),
])
def test_configuration_is_refused_without_a_connection(environ, message, monkeypatch):
    monkeypatch.setattr(psycopg2, "connect", lambda **_: pytest.fail("connected"))
    with pytest.raises(RuntimeError, match=message):
        database_guard.verified_settings(environ)


def test_env_file_is_not_loaded(tmp_path):
    (tmp_path / ".env").write_text("TEST_DB_NAME=market_test\n")
    assert dotenv.load_dotenv(tmp_path / ".env") is False


def test_alembic_of_the_seed_script_ignores_db_url(monkeypatch):
    monkeypatch.setenv("DB_URL", "postgresql+asyncpg://dummy:dummy@127.0.0.1:1/somebodys_database")
    result = seed_test_database.alembic(APPLICATION, "current", capture_output=True)  # nothing listens on port 1
    assert result.stderr.splitlines()[0] == "Database: host 127.0.0.1, port 1, name market_test"


@pytest.mark.parametrize("path", WRITING_TESTS)
def test_application_settings_alone_fail_in_ci_and_skip_locally(path):
    in_ci, local = _pytest(path, **APPLICATION, **DB_URL, CI="true"), _pytest(path, **APPLICATION, **DB_URL)
    assert in_ci.returncode == 1 and "TEST_DB_PASSWORD not set" in in_ci.stdout
    assert local.returncode == 0 and "TEST_DB_* is not set" in local.stdout and "passed" not in local.stdout


@pytest.mark.parametrize("start", [["-m", "crawler.test_infrastructure"], ["crawler/test_infrastructure.py"]])
def test_direct_run_is_refused_without_a_connection(start, monkeypatch):
    """Without pytest there is no conftest.py, so no guard: the file itself must refuse."""
    root = Path(__file__).parents[1]
    # Set here and not with env=, which would lose this PYTHONPATH: the network guard must stay on it.
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join([os.environ["PYTHONPATH"], str(root)]))
    monkeypatch.setenv("PGCONNECT_TIMEOUT", "2")  # the listener never answers
    with socket.create_server(("127.0.0.1", 0)) as listener:
        for name, value in {**APPLICATION, "DB_PORT": str(listener.getsockname()[1])}.items():
            monkeypatch.setenv(name, value)
        result = subprocess.run([sys.executable, *start], cwd=root, text=True, capture_output=True, timeout=60)
        listener.setblocking(False)
        with pytest.raises(BlockingIOError):  # nothing waits to be accepted
            listener.accept()
    assert result.returncode != 0 and "python -m pytest crawler/test_infrastructure.py" in result.stderr


@pytest.fixture
def unmarked(database_settings):
    """A second database, removed at the end also when the test fails."""
    server = database_guard.connect(database_settings)
    server.autocommit = True
    drop = "DROP DATABASE IF EXISTS unmarked_test WITH (FORCE)"  # FORCE: a connection may still be open
    server.cursor().execute(drop)
    server.cursor().execute("CREATE DATABASE unmarked_test")
    yield {**database_settings, "DB_NAME": "unmarked_test"}  # good name, somebody's table, no marker
    server.cursor().execute(drop)
    server.close()


@pytest.mark.integration
def test_unmarked_database_is_refused_and_not_changed(unmarked):
    with database_guard.connect(unmarked) as other:
        other.cursor().execute("CREATE TABLE somebodys_data ()")
    for path in WRITING_TESTS:
        result = _pytest(path, CI="true", **{f"TEST_{name}": value for name, value in unmarked.items()})
        assert result.returncode == 1 and "has no test_database_marker table" in result.stdout
    with pytest.raises(RuntimeError, match="nothing was changed"):
        seed_test_database.seed(unmarked)
    assert database_guard.tables(unmarked) == ["somebodys_data"]
