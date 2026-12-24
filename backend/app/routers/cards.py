"""Card endpoints: /cards/..."""

from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status
from sqlalchemy import select

from app.dependencies import NOT_AUTHENTICATED, CurrentUser, DbSession
from app.models import Card
from app.schemas import CardRead

router = APIRouter(
    prefix="/cards",
    tags=["cards"],
    responses={status.HTTP_401_UNAUTHORIZED: {"description": NOT_AUTHENTICATED}},
)

CARD_NOT_FOUND = "Card not found"

# The limit is the largest id the integer column can hold; without it, a bigger
# number in the URL would cause a database error (500).
CardId = Annotated[int, Path(ge=1, le=2**31 - 1)]


@router.get("", response_model=list[CardRead])
def list_cards(user: CurrentUser, db: DbSession) -> Sequence[Card]:
    """The logged-in user's cards, newest first."""
    return db.scalars(
        select(Card)
        .where(Card.owner_id == user.id)
        .order_by(Card.created_at.desc(), Card.id.desc())
    ).all()


@router.get(
    "/{card_id}",
    response_model=CardRead,
    responses={status.HTTP_404_NOT_FOUND: {"description": CARD_NOT_FOUND}},
)
def get_card(card_id: CardId, user: CurrentUser, db: DbSession) -> Card:
    """One of the logged-in user's cards."""
    card = db.scalar(select(Card).where(Card.id == card_id, Card.owner_id == user.id))
    # Same answer for a missing card and someone else's card, so the
    # response doesn't reveal which ids exist.
    if card is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=CARD_NOT_FOUND)
    return card
