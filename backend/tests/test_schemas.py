"""Tests for app/schemas: request validation and safe responses. No database."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.models import User
from app.schemas import UserCreate, UserLogin, UserRead
from app.schemas.user import MAX_PASSWORD_LENGTH

VALID_PASSWORD = "longenough"


def error_fields(exc: ValidationError) -> set[str]:
    """Names of the fields that failed validation."""
    return {str(err["loc"][0]) for err in exc.errors()}


# ---- Email (shared by UserCreate and UserLogin) ----


@pytest.mark.parametrize("schema", [UserCreate, UserLogin])
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("anna@example.com", "anna@example.com"),
        ("Anna@Example.COM", "anna@example.com"),
        ("  anna@example.com  ", "anna@example.com"),
        ("\tANNA@EXAMPLE.COM\n", "anna@example.com"),
    ],
)
def test_email_is_trimmed_and_lowercased(schema, raw, expected):
    assert schema(email=raw, password=VALID_PASSWORD).email == expected


@pytest.mark.parametrize("schema", [UserCreate, UserLogin])
@pytest.mark.parametrize(
    "bad_email",
    ["", "not-an-email", "anna@", "@example.com", "anna@@example.com", "anna example@example.com"],
)
def test_invalid_email_is_rejected(schema, bad_email):
    with pytest.raises(ValidationError) as exc_info:
        schema(email=bad_email, password=VALID_PASSWORD)
    assert error_fields(exc_info.value) == {"email"}


# ---- UserCreate (register) ----


@pytest.mark.parametrize("length", [8, 9, MAX_PASSWORD_LENGTH])
def test_register_accepts_password_within_limits(length):
    user = UserCreate(email="anna@example.com", password="x" * length)
    assert len(user.password) == length


@pytest.mark.parametrize("length", [0, 7, MAX_PASSWORD_LENGTH + 1])
def test_register_rejects_password_outside_limits(length):
    with pytest.raises(ValidationError) as exc_info:
        UserCreate(email="anna@example.com", password="x" * length)
    assert error_fields(exc_info.value) == {"password"}


def test_register_keeps_password_unchanged():
    # Passwords must not be trimmed or lowercased: spaces and case are part of them
    assert UserCreate(email="anna@example.com", password=" Pass Word ").password == " Pass Word "


@pytest.mark.parametrize("missing", ["email", "password"])
def test_register_requires_all_fields(missing):
    data = {"email": "anna@example.com", "password": VALID_PASSWORD}
    del data[missing]
    with pytest.raises(ValidationError) as exc_info:
        UserCreate(**data)
    assert error_fields(exc_info.value) == {missing}


# ---- UserLogin ----


def test_login_accepts_short_password():
    # Wrong short passwords should get "invalid credentials" later, not a validation error
    assert UserLogin(email="anna@example.com", password="short").password == "short"


def test_login_rejects_too_long_password():
    with pytest.raises(ValidationError) as exc_info:
        UserLogin(email="anna@example.com", password="x" * (MAX_PASSWORD_LENGTH + 1))
    assert error_fields(exc_info.value) == {"password"}


@pytest.mark.parametrize("missing", ["email", "password"])
def test_login_requires_all_fields(missing):
    data = {"email": "anna@example.com", "password": VALID_PASSWORD}
    del data[missing]
    with pytest.raises(ValidationError) as exc_info:
        UserLogin(**data)
    assert error_fields(exc_info.value) == {missing}


# ---- UserRead (responses) ----


@pytest.fixture
def user() -> User:
    """A User object in memory only: it is never added to a session or saved."""
    return User(
        id=1,
        email="anna@example.com",
        hashed_password="$argon2id$v=19$m=65536,t=3,p=4$secret",
        is_active=True,
        created_at=datetime(2026, 12, 21, 10, 0, tzinfo=UTC),
    )


def test_user_read_is_built_from_model(user):
    data = UserRead.model_validate(user).model_dump()
    assert data == {
        "id": 1,
        "email": "anna@example.com",
        "is_active": True,
        "created_at": datetime(2026, 12, 21, 10, 0, tzinfo=UTC),
    }


def test_user_read_never_exposes_password_hash(user):
    json_output = UserRead.model_validate(user).model_dump_json()
    assert "hashed_password" not in json_output
    assert "argon2" not in json_output
