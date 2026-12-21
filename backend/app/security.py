"""Password hashing and JWT access tokens."""

from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

from app.config import settings

# Name of the httpOnly cookie that carries the access token
ACCESS_TOKEN_COOKIE = "access_token"

# Argon2 with pwdlib's recommended parameters
password_hash = PasswordHash.recommended()

# A real hash of a throwaway value. Login verifies against it when the email
# doesn't exist, so "unknown email" and "wrong password" take the same time
# and response timing can't reveal which emails are registered.
DUMMY_HASH = password_hash.hash("dummy-password-for-timing")


def hash_password(password: str) -> str:
    """Return an Argon2 hash of the password, safe to store in the database."""
    return password_hash.hash(password)


def verify_password(password: str, hashed: str | None) -> bool:
    """Check a password against a stored hash.

    Returns False for users without a password (e.g. external sign-in only)
    and for hashes in an unrecognized format.
    """
    if hashed is None:
        return False
    try:
        return password_hash.verify(password, hashed)
    except UnknownHashError:
        return False


def create_access_token(user_id: int) -> str:
    """Create a signed JWT that identifies the user until it expires."""
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),  # the JWT standard requires "sub" to be a string
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> int | None:
    """Return the user ID from a valid token, or None if the token is invalid.

    Invalid means: bad signature (tampered or signed with another key),
    expired, malformed, or missing required claims.
    """
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            # Accept only our algorithm, never what the token's header claims
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "iat"]},
        )
        return int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None
