"""Tests for app/dependencies.py: get_current_user, called directly (no HTTP)."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.dependencies import get_current_user
from app.models import User
from app.security import create_access_token, hash_password


@pytest.fixture
def user(db_session: Session) -> User:
    """An active user saved in the test database (rolled back after the test)."""
    user = User(email="anna@example.com", hashed_password=hash_password("correct horse"))
    db_session.add(user)
    db_session.commit()
    return user


def assert_not_authenticated(token: str | None, db: Session) -> None:
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(token, db)
    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Not authenticated"


def test_valid_token_returns_the_user(db_session: Session, user: User):
    assert get_current_user(create_access_token(user.id), db_session) is user


@pytest.mark.parametrize("token", [None, "", "not-a-token"], ids=["no-cookie", "empty", "garbage"])
def test_missing_or_garbage_token_is_rejected(db_session: Session, user: User, token):
    assert_not_authenticated(token, db_session)


def test_expired_token_is_rejected(db_session: Session, user: User):
    past = datetime.now(UTC) - timedelta(hours=1)
    token = jwt.encode(
        {"sub": str(user.id), "iat": past, "exp": past + timedelta(minutes=1)},
        settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )
    assert_not_authenticated(token, db_session)


def test_token_for_missing_user_is_rejected(db_session: Session, user: User):
    # A correctly signed token for a user ID that doesn't exist (e.g. deleted)
    assert_not_authenticated(create_access_token(user.id + 1000), db_session)


def test_deleted_user_loses_access(db_session: Session, user: User):
    token = create_access_token(user.id)
    db_session.delete(user)
    db_session.commit()

    assert_not_authenticated(token, db_session)


def test_deactivated_user_loses_access(db_session: Session, user: User):
    token = create_access_token(user.id)
    user.is_active = False
    db_session.commit()

    assert_not_authenticated(token, db_session)
