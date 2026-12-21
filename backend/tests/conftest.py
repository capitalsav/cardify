"""Shared test setup. pytest loads this file before any test module.

The environment is overridden here, at import time, so the app's settings
(app/config.py) are created from these test values and never from the real
ones that docker-compose passes in.
"""

import os

import pytest
from sqlalchemy.engine import make_url

TEST_DB_SUFFIX = "_test"


def _test_database_url() -> str:
    """The test database URL.

    TEST_DATABASE_URL wins if set (e.g. in CI). Otherwise it's DATABASE_URL
    with "_test" appended to the database name: cardify -> cardify_test.
    """
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        return explicit

    base = os.environ.get("DATABASE_URL")
    if not base:
        raise RuntimeError(
            "Set DATABASE_URL or TEST_DATABASE_URL to run tests "
            "(run them with docker compose, which sets DATABASE_URL)."
        )
    url = make_url(base)
    if not url.database.endswith(TEST_DB_SUFFIX):
        url = url.set(database=f"{url.database}{TEST_DB_SUFFIX}")
    return url.render_as_string(hide_password=False)


# Forced overrides, not defaults: the values docker-compose passes in must not win.
os.environ["DATABASE_URL"] = _test_database_url()
os.environ["SECRET_KEY"] = "test-secret-key-only-for-automated-tests-0123456789abcdef0123"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "30"

# Safety guard: never let tests touch a database that isn't a test database.
_test_db_name = make_url(os.environ["DATABASE_URL"]).database
if not _test_db_name.endswith(TEST_DB_SUFFIX):
    pytest.exit(
        f"Refusing to run tests against database '{_test_db_name}': "
        f"its name must end with '{TEST_DB_SUFFIX}'.",
        returncode=1,
    )


def pytest_report_header() -> str:
    """Show which database the tests use at the top of every test run."""
    return f"test database: {_test_db_name}"
