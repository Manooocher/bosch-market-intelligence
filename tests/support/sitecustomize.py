"""Python imports this at start-up of every child process of a test run: see network_guard.py."""

import os

try:
    import network_guard

    network_guard.install(os.environ["NETWORK_GUARD_LOG"], os.environ["NETWORK_GUARD_HOST"])
except Exception as error:  # Python would only print it and go on without the guard
    raise SystemExit(f"the test network guard could not start: {error!r}")
