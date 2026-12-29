"""Stops every attempt to reach an external network, and records it so that the test fails.

The root conftest.py installs the guard in the pytest process and sitecustomize.py in every Python
child, also in one that gets a clean environment. Loopback and the one test database host are allowed.
curl_cffi and libpq do not use Python sockets, so their entry points are wrapped; uvloop is hidden so that
asyncio is used. Other native programs and python -I, -S or -E are held back only by the network of scripts/ci/.
"""

import ipaddress
import os
import socket
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

IP = (socket.AF_INET, socket.AF_INET6)
_allowed = {"", "localhost"}
_child_env = {}
_installed = False
_seen = 0


def _check(host) -> None:
    host = (host.decode() if isinstance(host, bytes) else host or "").lower()
    try:
        address = ipaddress.ip_address(host)
        allowed = host in _allowed or address.is_loopback or address.is_unspecified
    except ValueError:
        allowed = host in _allowed
    if not allowed:
        with open(_child_env["NETWORK_GUARD_LOG"], "a", encoding="utf-8") as log:
            log.write(f"{host}\n")
        raise ConnectionError(f"blocked by the test network guard: {host}")


def take_attempts() -> list[str]:
    """Hosts blocked since the last call, in this process and in its children."""
    global _seen
    attempts = Path(_child_env["NETWORK_GUARD_LOG"]).read_text(encoding="utf-8").splitlines()
    _seen, new = len(attempts), attempts[_seen:]
    return new


def _audit(event, args) -> None:
    if event in ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"):
        _check(args[0])
    elif event in ("socket.connect", "socket.sendto", "socket.sendmsg") and args[0].family in IP and args[1]:
        _check(args[1][0])


def _guard_socket_methods() -> None:
    """These methods look a host name up before Python raises the audit event."""
    for name, position in {"connect": 0, "connect_ex": 0, "sendto": -1}.items():
        def guarded(self, *args, _method=getattr(socket.socket, name), _position=position):
            if self.family in IP:
                _check(args[_position][0])
            return _method(self, *args)

        setattr(socket.socket, name, guarded)


def _guard_native_clients() -> None:
    import psycopg2
    from curl_cffi import Curl, CurlOpt

    setopt, connect = Curl.setopt, psycopg2._connect

    def guarded_setopt(self, option, value):
        if option in (CurlOpt.URL, CurlOpt.PROXY, CurlOpt.PRE_PROXY) and value:
            url = value.decode() if isinstance(value, bytes) else value
            _check(urlsplit(url if "://" in url else f"//{url}").hostname)
        if option == CurlOpt.FOLLOWLOCATION:
            value = 0  # libcurl would follow a redirect to another host unseen
        return setopt(self, option, value)

    def guarded_connect(dsn, *args, **kwargs):
        target = psycopg2.extensions.parse_dsn(dsn)
        _check(target.get("hostaddr") or target.get("host"))
        return connect(dsn, *args, **kwargs)

    Curl.setopt, psycopg2._connect = guarded_setopt, guarded_connect


def _guard_children() -> None:
    start = subprocess.Popen.__init__

    def guarded_start(self, *args, **kwargs):
        if kwargs.get("env") is not None:
            kwargs["env"] = {**kwargs["env"], **_child_env}
        start(self, *args, **kwargs)

    subprocess.Popen.__init__ = guarded_start


def install(log: str, database_host: str) -> None:
    global _installed
    _child_env.update(PYTHONPATH=str(Path(__file__).parent), NETWORK_GUARD_LOG=log, NETWORK_GUARD_HOST=database_host)
    os.environ.update(_child_env)
    if _installed:
        return
    if database_host:
        addresses = {info[4][0] for info in socket.getaddrinfo(database_host, None)}
        if not all(ipaddress.ip_address(address).is_private for address in addresses):
            raise RuntimeError("TEST_DB_HOST must be loopback or a container on an internal network")
        _allowed.update({database_host, *addresses})
    for name in [n for n in os.environ if n.lower().endswith("_proxy")]:
        del os.environ[name]  # a proxy on this machine would forward requests to the outside
    import dotenv

    dotenv.load_dotenv = lambda *args, **kwargs: False  # a developer's .env never reaches the tests
    sys.modules["uvloop"] = None
    _guard_socket_methods()
    _guard_native_clients()
    _guard_children()
    sys.addaudithook(_audit)
    _installed = True
