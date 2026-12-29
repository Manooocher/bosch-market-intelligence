"""Configuration safety: no published credentials, no password defaults, loopback databases.

The repository and its logs are public, so a failure names the variable or the line and
never shows the value. No Docker, database or network is needed.
"""

import ast
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
COMPOSE_FILES = sorted((ROOT / "docker").glob("docker-compose*.yml"))
APP_DIRS = ("api", "cli", "crawler", "db", "matcher", "scripts")

SENSITIVE_NAME = re.compile(r"USER|PASS|SECRET|TOKEN|KEY|COOKIE")
PLACEHOLDER = re.compile(r"(your|change_me)(_[a-z]+)+")
# The only two forms allowed in .env.example besides blank lines. dotenv accepts more spellings
# (`NAME = value`, `export NAME=value`, leading spaces, quotes): those are refused, not parsed.
EXAMPLE_VARIABLE = re.compile(r"(?:#\s*)?([A-Z][A-Z0-9_]*)=([^\s'\"]*)")
PLAIN_COMMENT = re.compile(r"#[^=]*|#\s*=+")
ENV_READERS = {"os.getenv", "getenv", "os.environ.get", "environ.get"}


# ── .env.example ──────────────────────────────────────────

def _example_text():
    return (ROOT / ".env.example").read_text(encoding="utf-8")


def _example_variables(text):
    """(name, value) pairs. Commented-out optional variables count: they are published too."""
    return [m.groups() for m in map(EXAMPLE_VARIABLE.fullmatch, text.splitlines()) if m]


def _example_problems(text):
    """Lines in a form that is not checked, and variables that hold a real value. No values."""
    unchecked = [f"line {number}" for number, line in enumerate(text.splitlines(), 1)
                 if line.strip() and not PLAIN_COMMENT.fullmatch(line) and not EXAMPLE_VARIABLE.fullmatch(line)]
    return unchecked + _names_with_real_values(_example_variables(text))


def _names_with_real_values(pairs):
    bad = []
    for name, value in pairs:
        value = value.strip().strip("'\"")
        if SENSITIVE_NAME.search(name):
            secrets = [value]
        elif "@" in value:  # user:password@host, with or without a scheme
            secrets = value.rpartition("@")[0].rpartition("://")[2].split(":")
        else:
            secrets = []
        if any(s and not PLACEHOLDER.fullmatch(s) for s in secrets):
            bad.append(name)
    return bad


def test_env_example_holds_only_placeholders():
    problems = _example_problems(_example_text())  # not inside the assert: pytest prints call arguments
    assert problems == []


@pytest.mark.parametrize("line, problem", [
    ("X_PASSWORD=dummy1", "X_PASSWORD"),
    ("# X_PASSWORD=dummy1", "X_PASSWORD"),
    ("X_PASSWORD = dummy1", "line 3"),
    ("export X_PASSWORD=dummy1", "line 3"),
    ("  X_PASSWORD=dummy1", "line 3"),
    ("# export X_PASSWORD=dummy1", "line 3"),
    ("x_password=dummy1", "line 3"),
    ("X_PASSWORD: dummy1", "line 3"),
])
def test_env_example_check_sees_every_spelling(line, problem):
    assert _example_problems(f"# ====\n\n{line}\n# A comment\n") == [problem]


@pytest.mark.parametrize("name, value, is_real", [
    ("X_PASSWORD", "change_me_password", False),
    ("X_PASSWORD", "", False),
    ("X_PASSWORD", "abc123", True),
    ("X_USER", "'someone'", True),
    ("X_URL", "http://your_user:your_password@proxy.example:80", False),
    ("X_URL", "http://your_user:abc123@proxy.example:80", True),
    ("X_URL", "http://someone:your_password@proxy.example:80", True),
    ("X_URL", "someone:a/b@proxy.example:80", True),
    ("X_URL", "https://api.example/depth?symbol=A", False),
])
def test_placeholder_check_recognises_real_values(name, value, is_real):
    assert bool(_names_with_real_values([(name, value)])) is is_real


def _literal(node):
    return node.value if isinstance(node, ast.Constant) else None


def _environment_reads():
    """(file, variable name) for every environment read; the name is None if not a literal."""
    for directory in APP_DIRS:
        for path in (ROOT / directory).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and ast.unparse(node.func) in ENV_READERS:
                    key = node.args[0]
                elif isinstance(node, ast.Subscript) and ast.unparse(node.value) in ("os.environ", "environ"):
                    key = node.slice
                else:
                    continue
                yield path.relative_to(ROOT).as_posix(), _literal(key)


def test_env_example_lists_every_variable_the_code_reads():
    reads = set(_environment_reads())
    listed = {name for name, _ in _example_variables(_example_text())}
    assert ("db/sync.py", "DB_PASSWORD") in reads or ("db/base.py", "DB_PASSWORD") in reads
    assert sorted({name for _, name in reads if name} - listed) == []
    # A computed name cannot be checked here. This one loops over a literal list of listed names.
    assert {path for path, name in reads if name is None} <= {"crawler/production.py"}


# ── Database settings ─────────────────────────────────────

DB_SETTINGS = {
    "DB_HOST": "127.0.0.1", "DB_PORT": "6543", "DB_NAME": "probe_name", "DB_USER": "probe_user",
    "DB_PASSWORD": "dummy@:/%41?#",  # %41 must not be decoded to "A"
}

DB_URL_ONLY = {"DB_URL": "postgresql+asyncpg://127.0.0.1/probe_name"}

# Runs in a child process with only the variables given, and never reads a developer's .env.
CHILD_SETUP = """
import dotenv, os
from unittest.mock import MagicMock
dotenv.load_dotenv = lambda *args, **kwargs: False
def differing(**seen):
    print(sorted(k for k, v in seen.items() if str(v) != os.environ[k]))
"""


def _run(code, env):
    return subprocess.run(
        [sys.executable, "-c", CHILD_SETUP + code], cwd=ROOT, text=True, capture_output=True,
        env={"PATH": os.environ.get("PATH", ""), **env},
    )


@pytest.mark.parametrize("password", [{}, {"DB_PASSWORD": ""}], ids=["missing", "empty"])
@pytest.mark.parametrize("code, db_url", [
    ("import db.base", {}),
    ("from db import sync; sync.pg_params()", {}),
    # DB_URL is enough for the API; the crawler reads only DB_*. The import itself must stop: later,
    # validate_startup() would hide the reason. cli.monitor and cli.bootstrap import crawler.production
    # first, matcher.main imports matcher.store.
    ("import db.sync", DB_URL_ONLY),
    ("import crawler.production", DB_URL_ONLY),
    ("import matcher.store", DB_URL_ONLY),
], ids=["api", "crawler", "sync-with-db-url", "crawler-with-db-url", "matcher-with-db-url"])
def test_missing_password_is_a_clear_error(code, db_url, password):
    others = {k: v for k, v in DB_SETTINGS.items() if k != "DB_PASSWORD"}
    result = _run(code, {**others, **db_url, **password})
    assert result.returncode != 0
    message = result.stderr.strip().splitlines()[-1]
    assert "DB_PASSWORD" in message and ".env.example" in message
    assert [k for k, v in {**others, **db_url}.items() if v in result.stderr] == []


# Runs `alembic current` up to the connection.
ALEMBIC = """
import psycopg2
from alembic.config import main
psycopg2.connect = MagicMock(side_effect=SystemExit)
try:
    main(["current"])
except SystemExit:
    seen = psycopg2.connect.call_args.kwargs
"""


@pytest.mark.parametrize("code", [
    """
from db.base import engine
_, seen = engine.dialect.create_connect_args(engine.url)
differing(DB_HOST=seen["host"], DB_PORT=seen["port"], DB_NAME=seen["database"],
          DB_USER=seen["user"], DB_PASSWORD=seen["password"])
""",
    """
import psycopg2
from db import sync
psycopg2.connect = MagicMock()
sync.connect()
seen = psycopg2.connect.call_args.kwargs
differing(DB_HOST=seen["host"], DB_PORT=seen["port"], DB_NAME=seen["dbname"],
          DB_USER=seen["user"], DB_PASSWORD=seen["password"])
""",
    ALEMBIC + """
differing(DB_HOST=seen["host"], DB_PORT=seen["port"], DB_NAME=seen["dbname"],
          DB_USER=seen["user"], DB_PASSWORD=seen["password"])
""",
], ids=["api", "crawler", "alembic"])
def test_settings_reach_the_connection_unchanged(code):
    result = _run(code, DB_SETTINGS)
    assert (result.returncode, result.stdout.strip()) == (0, "[]")


def test_db_url_alone_is_enough_for_the_api():
    code = "from db.base import engine; print(engine.url.render_as_string(False) == os.environ['DB_URL'])"
    result = _run(code, {"DB_URL": "postgresql+asyncpg://probe_user:dummy%40@127.0.0.1:6543/probe_name"})
    assert (result.returncode, result.stdout.strip()) == (0, "True")


@pytest.mark.parametrize("env", [
    DB_SETTINGS,
    # With both, the API uses DB_URL, so Alembic must not follow DB_*.
    {**DB_SETTINGS, "DB_HOST": "127.0.0.2",
     "DB_URL": "postgresql+asyncpg://probe_user:dummy%40%3A%2F%2541%3F%23@127.0.0.1:6543/probe_name"},
], ids=["db-variables", "db-url"])
def test_alembic_uses_the_address_of_the_api_and_does_not_print_the_password(env):
    result = _run(ALEMBIC + """
from db.base import engine
_, api = engine.dialect.create_connect_args(engine.url)
print([api[name] == seen[name] for name in ("host", "port", "user", "password")], api["database"] == seen["dbname"])
""", env)
    assert (result.returncode, result.stdout.strip()) == (0, "[True, True, True, True] True")
    assert result.stderr.strip() == "Database: host 127.0.0.1, port 6543, name probe_name"


def test_a_failed_connection_of_alembic_does_not_print_the_password():
    result = _run("from alembic.config import main; main(['current'])", {**DB_SETTINGS, "DB_PORT": "1"})
    leaked = DB_SETTINGS["DB_PASSWORD"] in result.stdout + result.stderr
    assert (result.returncode, leaked) == (1, False) and "port 1 failed" in result.stderr


def test_no_application_code_creates_tables_outside_alembic():
    assert [path.name for directory in APP_DIRS for path in (ROOT / directory).rglob("*.py")
            if "create_all" in path.read_text(encoding="utf-8")] == []


def test_api_starts_with_an_unreachable_database_and_opens_no_connection():
    result = _run("""
import asyncio, asyncpg
from api.main import app
asyncpg.connect = MagicMock(side_effect=OSError)
async def start():
    async with app.router.lifespan_context(app):  # what uvicorn runs before it accepts requests
        print("started", asyncpg.connect.called)
asyncio.run(start())
""", {**DB_SETTINGS, "DB_PORT": "1"})
    assert (result.returncode, result.stdout.strip()) == (0, "started False")


def test_api_starts_with_db_url_alone_and_does_not_load_the_crawler_layer():
    result = _run("import sys, api.main; print('db.sync' in sys.modules)", DB_URL_ONLY)
    assert (result.returncode, result.stdout.strip()) == (0, "False")


# ── Literal passwords ─────────────────────────────────────

@pytest.mark.parametrize("path", COMPOSE_FILES, ids=lambda p: p.name)
def test_compose_file_has_no_password_and_no_public_database_port(path):
    bad = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        for name, value in re.findall(r"(?<!\$\{)(?<!\w)(\w*PASS\w*)[\"']?\s*[:=]\s*(.*)", line):
            # Allowed: ${VAR}, ${VAR:?message} and an empty default ${VAR:-}.
            if not re.fullmatch(r"\$\{\w+(:\?[^}]*|:-)?\}", value.strip(" \"'")):
                bad.append(f"line {number}: {name}")
        if re.search(r"//[^/\s:]+:(?!\$\{)[^@\s]+@", line):
            bad.append(f"line {number}: password in a URL")
        if re.search(r":(5432|80)[\"']?\s*$", line) and not re.search(r"[\s\"']127\.0\.0\.1:", line):
            bad.append(f"line {number}: port not bound to loopback")
    assert bad == []


def test_both_compose_files_require_the_password():
    required = "POSTGRES_PASSWORD: ${DB_PASSWORD:?DB_PASSWORD must be set}"
    assert [p.name for p in COMPOSE_FILES if required in p.read_text(encoding="utf-8")] == [
        "docker-compose.db.yml", "docker-compose.yml"]


@pytest.mark.parametrize("path", [
    *sorted((ROOT / "db").rglob("*.py")), ROOT / "tests" / "test_shipments_integration.py",
], ids=lambda p: p.relative_to(ROOT).as_posix())
def test_python_file_has_no_password_literal_or_default(path):
    bad = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        pairs = []
        if re.search(r"//[^/\s:]+:[^@\s]+@", str(_literal(node))):
            bad.append(f"line {node.lineno}: password in a URL")
        if isinstance(node, ast.Dict):
            pairs = [(_literal(k), v) for k, v in zip(node.keys, node.values)]
        elif isinstance(node, ast.keyword):
            pairs = [(node.arg, node.value)]
        elif isinstance(node, ast.Assign):
            pairs = [(ast.unparse(t), node.value) for t in node.targets]
        elif isinstance(node, ast.Call) and ast.unparse(node.func) in ENV_READERS and len(node.args) > 1:
            pairs = [(_literal(node.args[0]), node.args[1])]
        # `value or "default"` counts as a default too.
        bad += [f"line {v.lineno}" for name, v in pairs if "pass" in str(name).lower()
                and any(_literal(part) for part in getattr(v, "values", [v]))]
    assert bad == []
