"""Tests for app/security.py: password hashing and JWT access tokens. No database."""

import base64
import json
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.config import settings
from app.security import (
    DUMMY_HASH,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def make_token(payload: dict, key: str | None = None, algorithm: str = "HS256") -> str:
    """Sign an arbitrary payload, to build tokens the app itself would never create."""
    return jwt.encode(payload, settings.secret_key if key is None else key, algorithm=algorithm)


def b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def b64url_decode(segment: str) -> bytes:
    return base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4))


# ---- Passwords ----


def test_hash_uses_argon2id():
    assert hash_password("correct horse").startswith("$argon2id$")


def test_hash_is_not_the_password():
    assert "correct horse" not in hash_password("correct horse")


def test_correct_password_verifies():
    hashed = hash_password("correct horse")
    assert verify_password("correct horse", hashed) is True


def test_wrong_password_fails():
    hashed = hash_password("correct horse")
    assert verify_password("wrong horse", hashed) is False


def test_user_without_password_fails():
    # e.g. a future user who signed up with Google only
    assert verify_password("anything", None) is False


def test_unknown_hash_format_fails():
    assert verify_password("anything", "not-a-real-hash") is False


def test_same_password_gives_different_hashes():
    # A random salt per hash: equal passwords don't look equal in the database
    assert hash_password("correct horse") != hash_password("correct horse")


def test_dummy_hash_is_a_real_hash_that_matches_nothing():
    assert DUMMY_HASH.startswith("$argon2id$")
    assert verify_password("", DUMMY_HASH) is False


# ---- Tokens ----


def test_token_round_trip_returns_user_id():
    assert decode_access_token(create_access_token(42)) == 42


def test_token_contains_expected_claims():
    token = create_access_token(42)
    payload = jwt.decode(token, options={"verify_signature": False})

    assert payload["sub"] == "42"  # the JWT standard requires a string
    assert payload["exp"] - payload["iat"] == settings.access_token_expire_minutes * 60


def test_tampered_token_is_rejected():
    # Change the user ID inside the payload but keep the original signature
    header, payload, signature = create_access_token(42).split(".")
    claims = json.loads(b64url_decode(payload))
    claims["sub"] = "1"
    forged = ".".join([header, b64url_encode(json.dumps(claims).encode()), signature])

    assert decode_access_token(forged) is None


def test_token_signed_with_another_key_is_rejected():
    now = datetime.now(UTC)
    token = make_token(
        {"sub": "42", "iat": now, "exp": now + timedelta(minutes=5)},
        key="another-secret-key-that-is-long-enough-0123456789",
    )
    assert decode_access_token(token) is None


def test_expired_token_is_rejected():
    past = datetime.now(UTC) - timedelta(hours=1)
    token = make_token({"sub": "42", "iat": past, "exp": past + timedelta(minutes=1)})
    assert decode_access_token(token) is None


def test_unsigned_token_is_rejected():
    # The "alg: none" attack: a token that claims it needs no signature
    now = datetime.now(UTC)
    token = make_token(
        {"sub": "42", "iat": now, "exp": now + timedelta(minutes=5)},
        key="",
        algorithm="none",
    )
    assert decode_access_token(token) is None


@pytest.mark.parametrize("missing_claim", ["sub", "exp", "iat"])
def test_token_missing_required_claim_is_rejected(missing_claim):
    now = datetime.now(UTC)
    claims = {"sub": "42", "iat": now, "exp": now + timedelta(minutes=5)}
    del claims[missing_claim]
    assert decode_access_token(make_token(claims)) is None


def test_token_with_non_numeric_subject_is_rejected():
    now = datetime.now(UTC)
    token = make_token({"sub": "not-a-number", "iat": now, "exp": now + timedelta(minutes=5)})
    assert decode_access_token(token) is None


@pytest.mark.parametrize("garbage", ["", "not-a-token", "a.b.c"])
def test_garbage_is_rejected(garbage):
    assert decode_access_token(garbage) is None
