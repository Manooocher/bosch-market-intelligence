"""Tests that swallow a blocked attempt: all must fail. Only tests/test_network_guard.py runs them."""

import asyncio
import subprocess
import sys

from api.services import exchange_rate


def test_application_code_swallows_the_error(monkeypatch):
    monkeypatch.setattr(exchange_rate, "TABDEAL_URL", "https://rate.invalid/")
    assert asyncio.run(exchange_rate.fetch_from_tabdeal()) is None


def test_child_process_fails_unnoticed():
    subprocess.run([sys.executable, "-c", "import socket; socket.gethostbyname('child.invalid')"], env={})
