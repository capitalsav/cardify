"""Authentication endpoints: /auth/..."""

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.dependencies import NOT_AUTHENTICATED, CurrentUser, DbSession
from app.models import User
from app.schemas import UserCreate, UserLogin, UserRead
from app.security import (
    ACCESS_TOKEN_COOKIE,
    DUMMY_HASH,
    create_access_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])

EMAIL_TAKEN = "Email already registered"
INVALID_CREDENTIALS = "Invalid email or password"


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_409_CONFLICT: {"description": EMAIL_TAKEN}},
)
def register(data: UserCreate, db: DbSession) -> User:
    """Create a user account. The email is stored lowercased; the password only as a hash."""
    # data.email is already trimmed and lowercased by the schema
    if db.scalar(select(User.id).where(User.email == data.email)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=EMAIL_TAKEN)

    user = User(email=data.email, hashed_password=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # Two requests with the same email at the same moment: both passed the
        # check above, and the unique index rejected the second insert.
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail=EMAIL_TAKEN) from None

    # Load the values Postgres filled in (id, is_active, created_at)
    db.refresh(user)
    return user


@router.post(
    "/login",
    response_model=UserRead,
    responses={status.HTTP_401_UNAUTHORIZED: {"description": INVALID_CREDENTIALS}},
)
def login(data: UserLogin, response: Response, db: DbSession) -> User:
    """Check the credentials and set the access token as an httpOnly cookie."""
    user = db.scalar(select(User).where(User.email == data.email))

    # Always run one password check, even for an unknown email or a user
    # without a password, so the response time doesn't reveal which emails
    # are registered.
    stored_hash = user.hashed_password if user is not None else None
    password_ok = verify_password(data.password, stored_hash or DUMMY_HASH)

    # One error for every failure, so the answer doesn't reveal which part was wrong
    if user is None or stored_hash is None or not password_ok or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=INVALID_CREDENTIALS)

    response.set_cookie(
        key=ACCESS_TOKEN_COOKIE,
        value=create_access_token(user.id),
        max_age=settings.access_token_expire_minutes * 60,
        httponly=True,  # JavaScript can't read it, so XSS can't steal it
        secure=settings.cookie_secure,  # HTTPS only (except in tests)
        samesite="lax",  # not sent on cross-site POSTs, which blocks CSRF
        path="/",
    )
    return user


@router.get(
    "/me",
    response_model=UserRead,
    responses={status.HTTP_401_UNAUTHORIZED: {"description": NOT_AUTHENTICATED}},
)
def me(user: CurrentUser) -> User:
    """The logged-in user. The frontend can't read the httpOnly cookie, so it asks here."""
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    """Tell the browser to delete the access token cookie.

    Doesn't require login, so it's safe to repeat (e.g. with an expired token).
    The token itself stays valid until it expires; logout removes the browser's copy.
    """
    response.delete_cookie(
        key=ACCESS_TOKEN_COOKIE,
        # Must match the attributes set at login, or the browser keeps the cookie
        path="/",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )
