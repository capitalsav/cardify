"""Tests for the /auth endpoints. They use cardify_test; every test is rolled back."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import User
from app.security import verify_password

REGISTER_URL = "/auth/register"
EMAIL = "anna@example.com"
PASSWORD = "correct horse battery"


def register(client: TestClient, email: str = EMAIL, password: str = PASSWORD):
    return client.post(REGISTER_URL, json={"email": email, "password": password})


def count_users(db: Session) -> int:
    # execute() rather than scalar(): one test below replaces db.scalar
    return db.execute(select(func.count()).select_from(User)).scalar_one()


def get_user(db: Session, email: str = EMAIL) -> User | None:
    return db.execute(select(User).where(User.email == email)).scalar_one_or_none()


# ---- Success ----


def test_register_returns_201_with_the_new_user(client: TestClient):
    response = register(client)

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "email", "is_active", "created_at"}
    assert isinstance(body["id"], int)
    assert body["email"] == EMAIL
    assert body["is_active"] is True
    datetime.fromisoformat(body["created_at"])  # a valid timestamp


def test_register_saves_the_user(client: TestClient, db_session: Session):
    user_id = register(client).json()["id"]

    user = get_user(db_session)
    assert user is not None
    assert user.id == user_id


def test_register_stores_email_normalized(client: TestClient, db_session: Session):
    response = register(client, email="  Anna@Example.COM ")

    assert response.status_code == 201
    assert response.json()["email"] == EMAIL
    assert get_user(db_session, EMAIL) is not None


def test_register_stores_only_a_password_hash(client: TestClient, db_session: Session):
    register(client)

    user = get_user(db_session)
    assert user.hashed_password != PASSWORD
    assert user.hashed_password.startswith("$argon2id$")
    assert verify_password(PASSWORD, user.hashed_password)


def test_register_response_never_contains_the_hash(client: TestClient):
    response = register(client)

    assert "hashed_password" not in response.json()
    assert "argon2" not in response.text
    assert PASSWORD not in response.text


# ---- Duplicate email ----


@pytest.mark.parametrize("same_email", [EMAIL, "ANNA@example.com", " anna@EXAMPLE.com "])
def test_register_rejects_existing_email(client: TestClient, db_session: Session, same_email):
    assert register(client).status_code == 201

    response = register(client, email=same_email, password="another password")

    assert response.status_code == 409
    assert response.json() == {"detail": "Email already registered"}
    assert count_users(db_session) == 1


def test_register_race_on_same_email_returns_409(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
):
    """Two simultaneous signups: both pass the duplicate check, the unique
    index rejects the second insert, and the endpoint must answer 409, not 500."""
    assert register(client).status_code == 201

    # Simulate losing the race: the duplicate check doesn't see the first user
    monkeypatch.setattr(db_session, "scalar", lambda *args, **kwargs: None)
    response = register(client, password="another password")

    assert response.status_code == 409
    assert response.json() == {"detail": "Email already registered"}
    assert count_users(db_session) == 1


# ---- Invalid input ----


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email", "password": PASSWORD},
        {"email": EMAIL, "password": "short"},
        {"email": EMAIL, "password": "x" * 129},
        {"email": EMAIL},
        {"password": PASSWORD},
        {},
    ],
    ids=["bad-email", "short-password", "long-password", "no-password", "no-email", "empty"],
)
def test_register_rejects_invalid_input(client: TestClient, db_session: Session, payload):
    response = client.post(REGISTER_URL, json=payload)

    assert response.status_code == 422
    assert count_users(db_session) == 0


def test_register_rejects_non_json_body(client: TestClient, db_session: Session):
    response = client.post(REGISTER_URL, content="email=anna@example.com")

    assert response.status_code == 422
    assert count_users(db_session) == 0
