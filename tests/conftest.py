"""Shared test setup.

Importing `db.base` needs DB_PASSWORD or DB_URL. Unit tests never open a connection, so
they run with a dummy password when neither the environment nor `.env` provides one.
"""

import os

from dotenv import load_dotenv

load_dotenv()  # same lookup as db.base, so a configured password always wins
if not os.getenv("DB_PASSWORD"):
    os.environ["DB_PASSWORD"] = "dummy_for_unit_tests"
