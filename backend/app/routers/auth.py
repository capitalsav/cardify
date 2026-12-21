"""Authentication endpoints: /auth/..."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.schemas import UserCreate, UserRead
from app.security import hash_password

router = APIRouter(prefix="/auth", tags=["auth"])

DbSession = Annotated[Session, Depends(get_db)]

EMAIL_TAKEN = "Email already registered"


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
