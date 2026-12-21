"""Request and response bodies for users and authentication."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import NormalizedEmail

# The upper limit stops huge passwords from making Argon2 hashing
# a way to slow down the server.
MAX_PASSWORD_LENGTH = 128


class UserCreate(BaseModel):
    """Body of POST /auth/register."""

    email: NormalizedEmail
    password: str = Field(min_length=8, max_length=MAX_PASSWORD_LENGTH)


class UserLogin(BaseModel):
    """Body of POST /auth/login.

    No minimum length here: a wrong password should get the same
    "invalid credentials" answer as any other wrong password.
    """

    email: NormalizedEmail
    password: str = Field(max_length=MAX_PASSWORD_LENGTH)


class UserRead(BaseModel):
    """A user as returned by the API. Never includes the password hash."""

    # Lets FastAPI build this schema directly from a User model object
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    is_active: bool
    created_at: datetime
