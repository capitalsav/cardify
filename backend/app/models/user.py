from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class User(Base):
    """A registered user. Must match migration 375743036f65 (create users table)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Stored lowercased by the app, so lookups are case-insensitive.
    # 320 characters is the maximum length of an email address.
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)

    # Argon2 hash, never the password itself. Nullable so users who sign in
    # only through an external provider (e.g. Google) can exist later.
    hashed_password: Mapped[str | None] = mapped_column(String(255))

    # Lets an account be disabled without deleting it.
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=true())

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
