"""Tests for the test database setup itself (conftest.py). Uses cardify_test only."""

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import func, inspect, select, text
from sqlalchemy.orm import Session

from app.models import User


def count_users(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(User))


def test_connected_to_test_database(db_session: Session):
    assert db_session.scalar(text("SELECT current_database()")).endswith("_test")


def test_migrations_created_users_table(db_session: Session):
    assert "users" in inspect(db_session.connection()).get_table_names()


def test_migrations_are_at_head(db_session: Session, alembic_config: Config):
    head = ScriptDirectory.from_config(alembic_config).get_current_head()
    assert db_session.scalar(text("SELECT version_num FROM alembic_version")) == head


# Runs twice. Each run starts by checking the table is empty, so whichever
# run goes second proves the first run's data was rolled back, even though
# it was committed.
@pytest.mark.parametrize("run", [1, 2])
def test_each_test_starts_with_empty_tables(db_session: Session, run: int):
    assert count_users(db_session) == 0

    db_session.add(User(email=f"isolation-{run}@example.com", hashed_password="x"))
    db_session.commit()

    assert count_users(db_session) == 1
