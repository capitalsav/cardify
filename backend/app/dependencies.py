"""FastAPI dependencies shared by all routers (used with Depends)."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyCookie
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.security import ACCESS_TOKEN_COOKIE, decode_access_token

DbSession = Annotated[Session, Depends(get_db)]

# Reads the access token cookie. auto_error=False: a missing cookie gives None,
# so we can answer with our own 401. Also shows the cookie auth in /docs.
access_token_cookie = APIKeyCookie(name=ACCESS_TOKEN_COOKIE, auto_error=False)

NOT_AUTHENTICATED = "Not authenticated"


def get_current_user(
    token: Annotated[str | None, Depends(access_token_cookie)],
    db: DbSession,
) -> User:
    """The logged-in user, or 401.

    The user is loaded from the database on every request, so a deleted or
    deactivated user loses access at once, even while their token is valid.
    """
    user_id = decode_access_token(token) if token else None
    user = db.get(User, user_id) if user_id is not None else None

    # One answer for every failure: no cookie, bad or expired token,
    # deleted user, inactive user.
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=NOT_AUTHENTICATED)
    return user


# Use as a parameter type to require login: def endpoint(user: CurrentUser): ...
CurrentUser = Annotated[User, Depends(get_current_user)]
