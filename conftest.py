"""Applies to every test run: no external network, no .env, no database except a proven test database."""

import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "tests" / "support"))

import database_guard  # noqa: E402
import network_guard  # noqa: E402

_log = tempfile.NamedTemporaryFile(prefix="network-guard-")
network_guard.install(_log.name, os.getenv("TEST_DB_HOST", ""))

# Nothing from a developer's shell reaches the code under test. Importing db needs a password; the
# address leads nowhere, so a test without the integration marker cannot write to a real database.
for _name in [n for n in os.environ if n.startswith(("DB_", "PG", "TOROB_", "TABDEAL_"))]:
    del os.environ[_name]
os.environ.update(DB_HOST="127.0.0.1", DB_PORT="1", DB_PASSWORD="dummy_for_unit_tests")


def pytest_addoption(parser):
    parser.addoption("--no-skips", action="store_true", help="a skipped test makes the run fail, as in CI")


def pytest_sessionfinish(session):
    """Also counts a file that is skipped as a whole. A strict xfail is not a skip."""
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    if session.config.getoption("--no-skips") and reporter.stats.get("skipped"):
        reporter.write_line("\nFAIL: a test was skipped, and --no-skips is set", red=True)
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call():
    """A blocked attempt fails the test, also when the code under test swallowed the error."""
    try:
        return (yield)
    finally:
        attempts = network_guard.take_attempts()
        if attempts:
            pytest.fail(f"tried to reach an external network: {', '.join(attempts)}", pytrace=False)


pytest_runtest_setup = pytest_runtest_teardown = pytest_runtest_call


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items):
    for item in items:
        if item.path.name == "test_infrastructure.py":  # lies in crawler/ and writes to proxy_sessions
            item.add_marker("integration")


@pytest.fixture(scope="session")
def database_settings():
    """DB_* values of the test database, checked before anything can write to it."""
    if not os.getenv("CI") and not any(os.getenv(name) for name in database_guard.VARIABLES):
        pytest.skip("TEST_DB_* is not set: see README, Testing")
    return database_guard.verified_settings(os.environ)


@pytest.fixture(autouse=True)
def integration_database(request, monkeypatch):
    if request.node.get_closest_marker("integration"):
        for name, value in request.getfixturevalue("database_settings").items():
            monkeypatch.setenv(name, value)
