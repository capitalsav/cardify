"""Shared test setup. pytest loads this file before any test module.

The environment is overridden here, at import time, so the app's settings
(app/config.py) are created from these test values and never from the real
ones that docker-compose passes in.
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session

# Note: nothing from `app` is imported at module level. The app reads its
# settings on first import, which must happen after the overrides below.

TEST_DB_SUFFIX = "_test"
BACKEND_DIR = Path(__file__).resolve().parent.parent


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
# The test client uses plain http://, where a Secure cookie wouldn't be sent back
os.environ["COOKIE_SECURE"] = "false"
# A fake model and key, so tests can never spend real LLM credits
os.environ["LLM_MODEL"] = "openai/test-model"
os.environ["OPENAI_API_KEY"] = "test-openai-key"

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


# ---- Test database ----


def _recreate_database(url: URL) -> None:
    """Drop and create the test database, connected to the 'postgres' maintenance DB."""
    name = url.database
    # Checked again right before the DROP: this must never hit a non-test database.
    assert name.endswith(TEST_DB_SUFFIX), f"refusing to drop database '{name}'"

    # CREATE/DROP DATABASE can't run inside a transaction, hence AUTOCOMMIT.
    admin_engine = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as conn:
            quoted = conn.dialect.identifier_preparer.quote(name)
            # WITH (FORCE) closes leftover connections, e.g. from a crashed test run
            conn.execute(text(f"DROP DATABASE IF EXISTS {quoted} WITH (FORCE)"))
            conn.execute(text(f"CREATE DATABASE {quoted}"))
    finally:
        admin_engine.dispose()


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    """Alembic config for the test run (logging left to pytest)."""
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.attributes["configure_logger"] = False
    return config


@pytest.fixture(scope="session")
def test_database(alembic_config: Config) -> None:
    """A fresh test database with all migrations applied. Runs once per test run,
    and only if some test needs the database."""
    _recreate_database(make_url(os.environ["DATABASE_URL"]))
    # Same migrations as development, so a broken migration fails the tests
    command.upgrade(alembic_config, "head")


@pytest.fixture
def db_session(test_database: None) -> Iterator[Session]:
    """A session whose changes are rolled back after the test.

    Each test runs inside one outer transaction. The session joins it with
    savepoints, so even session.commit() in the code under test doesn't end
    it, and the final rollback undoes everything.
    """
    from app.db import SessionLocal, engine

    with engine.connect() as connection:
        transaction = connection.begin()
        session = SessionLocal(bind=connection, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()
            transaction.rollback()


# ---- API client ----


@pytest.fixture
def client(db_session: Session) -> Iterator["TestClient"]:
    """An HTTP client for the app whose endpoints use the test session.

    Overriding get_db makes every endpoint read and write through db_session,
    so whatever a request changes is rolled back after the test.
    """
    from fastapi.testclient import TestClient

    from app.db import get_db
    from app.main import app

    def override_get_db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
