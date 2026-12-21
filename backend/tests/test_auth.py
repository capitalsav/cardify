"""Tests for the /auth endpoints. They use cardify_test; every test is rolled back."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import app.routers.auth as auth_router
from app.config import settings
from app.models import User
from app.security import (
    ACCESS_TOKEN_COOKIE,
    DUMMY_HASH,
    create_access_token,
    decode_access_token,
    verify_password,
)

REGISTER_URL = "/auth/register"
LOGIN_URL = "/auth/login"
ME_URL = "/auth/me"
LOGOUT_URL = "/auth/logout"
EMAIL = "anna@example.com"
PASSWORD = "correct horse battery"
INVALID_CREDENTIALS = {"detail": "Invalid email or password"}
NOT_AUTHENTICATED = {"detail": "Not authenticated"}


def register(client: TestClient, email: str = EMAIL, password: str = PASSWORD):
    return client.post(REGISTER_URL, json={"email": email, "password": password})


def login(client: TestClient, email: str = EMAIL, password: str = PASSWORD):
    return client.post(LOGIN_URL, json={"email": email, "password": password})


def cookie_attributes(set_cookie_header: str) -> set[str]:
    """'access_token=abc; HttpOnly; Path=/' -> {'httponly', 'path=/'} (value left out)."""
    _, *attributes = set_cookie_header.split(";")
    return {attr.strip().lower() for attr in attributes}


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


# ======================= POST /auth/login =======================


# ---- Success ----


def test_login_returns_the_user(client: TestClient):
    user_id = register(client).json()["id"]

    response = login(client)

    assert response.status_code == 200
    assert response.json()["id"] == user_id
    assert response.json()["email"] == EMAIL
    assert "hashed_password" not in response.json()


def test_login_sets_a_token_cookie_for_the_user(client: TestClient):
    user_id = register(client).json()["id"]

    response = login(client)

    token = response.cookies.get(ACCESS_TOKEN_COOKIE)
    assert token is not None
    assert decode_access_token(token) == user_id
    # The token travels only in the cookie, never in the body
    assert token not in response.text


def test_login_cookie_has_safe_attributes(client: TestClient):
    register(client)

    attributes = cookie_attributes(login(client).headers["set-cookie"])

    assert "httponly" in attributes
    assert "samesite=lax" in attributes
    assert "path=/" in attributes
    assert f"max-age={settings.access_token_expire_minutes * 60}" in attributes
    assert "secure" not in attributes  # COOKIE_SECURE=false in tests


def test_login_cookie_is_secure_when_enabled(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    register(client)
    monkeypatch.setattr(settings, "cookie_secure", True)

    attributes = cookie_attributes(login(client).headers["set-cookie"])

    assert "secure" in attributes


def test_login_accepts_email_in_any_case(client: TestClient):
    register(client)

    assert login(client, email="  ANNA@Example.com ").status_code == 200


# ---- Failures: always the same 401, and no cookie ----


@pytest.mark.parametrize(
    ("email", "password"),
    [(EMAIL, "wrong password"), ("nobody@example.com", PASSWORD)],
    ids=["wrong-password", "unknown-email"],
)
def test_login_rejects_bad_credentials(client: TestClient, email: str, password: str):
    register(client)

    response = login(client, email=email, password=password)

    assert response.status_code == 401
    assert response.json() == INVALID_CREDENTIALS
    assert "set-cookie" not in response.headers


def test_login_rejects_inactive_user(client: TestClient, db_session: Session):
    register(client)
    user = get_user(db_session)
    user.is_active = False
    db_session.commit()

    response = login(client)

    assert response.status_code == 401
    assert response.json() == INVALID_CREDENTIALS
    assert "set-cookie" not in response.headers


def test_login_rejects_user_without_password(client: TestClient, db_session: Session):
    # e.g. a future user who signed up with Google only
    db_session.add(User(email=EMAIL, hashed_password=None))
    db_session.commit()

    response = login(client, password="")

    assert response.status_code == 401
    assert response.json() == INVALID_CREDENTIALS


def test_login_unknown_email_still_checks_a_password(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """Timing protection: an unknown email costs one password check, like a known one."""
    checked_hashes = []

    def spy_verify_password(password, hashed):
        checked_hashes.append(hashed)
        return verify_password(password, hashed)

    monkeypatch.setattr(auth_router, "verify_password", spy_verify_password)

    login(client, email="nobody@example.com")

    assert checked_hashes == [DUMMY_HASH]


# ---- Invalid input ----


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email", "password": PASSWORD},
        {"email": EMAIL, "password": "x" * 129},
        {"email": EMAIL},
        {"password": PASSWORD},
        {},
    ],
    ids=["bad-email", "long-password", "no-password", "no-email", "empty"],
)
def test_login_rejects_invalid_input(client: TestClient, payload):
    response = client.post(LOGIN_URL, json=payload)

    assert response.status_code == 422
    assert "set-cookie" not in response.headers


# ======================= GET /auth/me =======================


def test_me_returns_the_logged_in_user(client: TestClient):
    user_id = register(client).json()["id"]
    login(client)  # TestClient keeps the cookie, like a browser

    response = client.get(ME_URL)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"id", "email", "is_active", "created_at"}
    assert body["id"] == user_id
    assert body["email"] == EMAIL


def test_me_never_returns_the_hash_or_the_token(client: TestClient):
    register(client)
    token = login(client).cookies[ACCESS_TOKEN_COOKIE]

    response = client.get(ME_URL)

    assert "hashed_password" not in response.json()
    assert "argon2" not in response.text
    assert token not in response.text


def test_me_accepts_a_valid_cookie_on_its_own(client: TestClient):
    # Only the cookie counts: a valid token works without calling /login first
    user_id = register(client).json()["id"]
    client.cookies.set(ACCESS_TOKEN_COOKIE, create_access_token(user_id))

    assert client.get(ME_URL).json()["id"] == user_id


def test_me_without_login_is_rejected(client: TestClient):
    register(client)  # the user exists, but nobody logged in

    response = client.get(ME_URL)

    assert response.status_code == 401
    assert response.json() == NOT_AUTHENTICATED


def test_me_with_garbage_cookie_is_rejected(client: TestClient):
    client.cookies.set(ACCESS_TOKEN_COOKIE, "not-a-token")

    response = client.get(ME_URL)

    assert response.status_code == 401
    assert response.json() == NOT_AUTHENTICATED


def test_me_with_tampered_cookie_is_rejected(client: TestClient):
    register(client)
    token = login(client).cookies[ACCESS_TOKEN_COOKIE]
    # Break the signature: change its first character. (Not the last one: in
    # base64 the last character can carry unused bits, so changing it may
    # leave the decoded signature the same.)
    header, payload, signature = token.split(".")
    new_first = "A" if signature[0] != "A" else "B"
    tampered = f"{header}.{payload}.{new_first}{signature[1:]}"
    client.cookies.clear()  # remove the login cookie, so only the tampered one is sent
    client.cookies.set(ACCESS_TOKEN_COOKIE, tampered)

    response = client.get(ME_URL)

    assert response.status_code == 401
    assert response.json() == NOT_AUTHENTICATED


def test_me_rejects_user_deactivated_after_login(client: TestClient, db_session: Session):
    register(client)
    login(client)
    assert client.get(ME_URL).status_code == 200

    user = get_user(db_session)
    user.is_active = False
    db_session.commit()

    # Same valid cookie, but the account is no longer active
    response = client.get(ME_URL)

    assert response.status_code == 401
    assert response.json() == NOT_AUTHENTICATED


# ======================= POST /auth/logout =======================


def test_logout_ends_the_session(client: TestClient):
    register(client)
    login(client)
    assert client.get(ME_URL).status_code == 200

    response = client.post(LOGOUT_URL)

    assert response.status_code == 204
    assert response.content == b""
    # TestClient dropped the cookie, like a browser would
    assert ACCESS_TOKEN_COOKIE not in client.cookies
    assert client.get(ME_URL).status_code == 401


def test_logout_deletes_the_cookie_with_matching_attributes(client: TestClient):
    register(client)
    login(client)

    set_cookie = client.post(LOGOUT_URL).headers["set-cookie"]
    attributes = cookie_attributes(set_cookie)

    assert set_cookie.startswith(f"{ACCESS_TOKEN_COOKIE}=")
    assert "max-age=0" in attributes  # "delete this cookie now"
    # Same attributes as at login, so the browser replaces the right cookie
    assert "path=/" in attributes
    assert "httponly" in attributes
    assert "samesite=lax" in attributes


def test_logout_without_login_is_fine(client: TestClient):
    # Safe to repeat: no cookie, or an expired one, still gets 204
    assert client.post(LOGOUT_URL).status_code == 204


def test_logout_twice_is_fine(client: TestClient):
    register(client)
    login(client)

    assert client.post(LOGOUT_URL).status_code == 204
    assert client.post(LOGOUT_URL).status_code == 204


def test_logout_requires_post(client: TestClient):
    # A GET could be triggered by any page (e.g. <img src=".../logout">)
    assert client.get(LOGOUT_URL).status_code == 405
