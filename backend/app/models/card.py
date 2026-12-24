from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Card(Base):
    """A card about one term. Must match migration 61f98e3be183 (create cards table).

    The row is created as "pending" as soon as the user asks for it. Later it
    becomes "ready" (title and content filled in) or "failed" (error_code set).
    """

    __tablename__ = "cards"
    __table_args__ = (
        # The naming convention in app/db.py makes this "ck_cards_status_valid"
        CheckConstraint("status IN ('pending', 'ready', 'failed')", name="status_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    # Deleting a user deletes their cards.
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    # What the user typed, e.g. "Dagshund".
    query: Mapped[str] = mapped_column(String(250))

    status: Mapped[str] = mapped_column(String(20), server_default="pending")

    # A short code such as "timeout". Error details go to the server logs only.
    error_code: Mapped[str | None] = mapped_column(String(50))

    # The corrected name, e.g. "Dachshund". Empty until the card is ready.
    title: Mapped[str | None] = mapped_column(String(250))

    # The card data; its keys vary from card to card. Empty until the card is
    # ready. none_as_null saves None as SQL NULL instead of a JSON null.
    content: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
