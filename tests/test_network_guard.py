"""The network guard (tests/support/network_guard.py). Only reserved addresses and names are used."""

import asyncio
import errno
import os
import subprocess
import sys

import network_guard
import pytest

from api.services import exchange_rate

ATTEMPTS = {
    "tcp": "import socket; socket.create_connection(('HOST', 80), 2)",
    "socket": "import socket; socket.socket().connect(('HOST', 80))",
    "udp": "import socket; socket.socket(type=socket.SOCK_DGRAM).sendto(b'x', ('HOST', 53))",
    "dns": "import socket; socket.getaddrinfo('HOST', 443)",
    "httpx": "import httpx; httpx.get('http://HOST/')",
    "httpx-async": "import asyncio, httpx; asyncio.run(httpx.AsyncClient().get('http://HOST/'))",
    "curl_cffi": "from curl_cffi import requests as r; r.get('http://HOST/')",
    "curl_cffi-async": "import asyncio; from curl_cffi import requests as r; asyncio.run(r.AsyncSession().get('http://HOST/'))",
    "curl_cffi-proxy": "from curl_cffi import requests as r; r.get('http://127.0.0.1:1/', proxy='http://HOST:80')",
    "libpq": "import psycopg2; psycopg2.connect(host='HOST', connect_timeout=2)",
}


@pytest.mark.parametrize("host", ["192.0.2.1", "blocked.example"])
@pytest.mark.parametrize("name", ATTEMPTS)
def test_external_attempt_is_blocked_and_recorded(name, host):
    code = ATTEMPTS[name].replace("HOST", host)
    with pytest.raises(Exception):  # the type depends on the library; only the guard writes the record
        exec(code, {})
    assert set(network_guard.take_attempts()) == {host}
    assert subprocess.run([sys.executable, "-c", code], env={}, capture_output=True).returncode == 1
    assert set(network_guard.take_attempts()) == {host}


# Strict: the run is red when the guard does not fail the test, and also when something else fails it.
_must_fail = pytest.mark.xfail(strict=True, raises=pytest.fail.Exception, reason="the guard must fail it")


@_must_fail
def test_error_swallowed_by_application_code_still_fails_the_test(monkeypatch):
    monkeypatch.setattr(exchange_rate, "TABDEAL_URL", "https://rate.invalid/")
    assert asyncio.run(exchange_rate.fetch_from_tabdeal()) is None


@_must_fail
def test_error_in_an_ignored_child_process_still_fails_the_test():
    subprocess.run([sys.executable, "-c", ATTEMPTS["dns"].replace("HOST", "child.invalid")], env={}, capture_output=True)


@pytest.mark.skipif(not os.getenv("CI"), reason="needs a network without a route: scripts/ci/python_tests.sh")
def test_there_is_no_route_even_without_the_guard():
    code = ("import socket, sys; assert 'network_guard' not in sys.modules; s = socket.socket(); "
            "s.settimeout(5); print(s.connect_ex(('192.0.2.1', 80)))")
    result = subprocess.run([sys.executable, "-I", "-c", code], text=True, capture_output=True)  # -I: no guard
    assert (result.stdout.strip(), result.stderr) == (str(errno.ENETUNREACH), "")


def test_a_skipped_test_makes_the_ci_run_red_also_when_ci_is_not_set():
    command = [sys.executable, "-m", "pytest", "-k", "no_route", __file__]
    env = {k: v for k, v in os.environ.items() if k != "CI"}
    results = [subprocess.run([*command, *option], env=env, text=True, capture_output=True) for option in ([], ["--no-skips"])]
    assert [(r.returncode, "1 skipped" in r.stdout) for r in results] == [(0, True), (1, True)]
