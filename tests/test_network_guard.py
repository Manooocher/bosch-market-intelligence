"""The network guard (tests/support/network_guard.py). Only reserved addresses and names are used."""

import errno
import os
import subprocess
import sys
from pathlib import Path

import network_guard
import pytest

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


def test_swallowed_error_still_fails_the_test():
    result = subprocess.run([sys.executable, "-m", "pytest", "tests/support/planted_attempts.py"],
                            cwd=Path(__file__).parents[1], text=True, capture_output=True)
    assert "2 failed" in result.stdout, result.stdout
    for host in ("rate.invalid", "child.invalid"):
        assert f"tried to reach an external network: {host}" in result.stdout


@pytest.mark.skipif(not os.getenv("CI"), reason="needs a network without a route: scripts/ci/python_tests.sh")
def test_there_is_no_route_even_without_the_guard():
    code = ("import socket, sys; assert 'network_guard' not in sys.modules; s = socket.socket(); "
            "s.settimeout(5); print(s.connect_ex(('192.0.2.1', 80)))")
    result = subprocess.run([sys.executable, "-I", "-c", code], text=True, capture_output=True)  # -I: no guard
    assert (result.stdout.strip(), result.stderr) == (str(errno.ENETUNREACH), "")
