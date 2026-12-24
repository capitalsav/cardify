"""Load the demo cards into one user's account.

Usage: python -m app.load_demo_cards you@example.com
"""

import argparse
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Card, User
from app.schemas import GeneratedCard

DEMO_CARDS_DIR = Path(__file__).parent / "demo_cards"


def read_demo_cards() -> list[GeneratedCard]:
    """Read and check every JSON file in demo_cards/."""
    cards = []
    for path in sorted(DEMO_CARDS_DIR.glob("*.json")):
        try:
            cards.append(GeneratedCard.model_validate_json(path.read_bytes()))
        except ValidationError as exc:
            exc.add_note(f"File: {path.name}")  # shown below the error
            raise
    return cards


def load_demo_cards(db: Session, owner: User) -> list[str]:
    """Save the demo cards the user doesn't have yet. Returns the added titles."""
    # Reading everything first means an invalid file stops us before any save
    demo_cards = read_demo_cards()
    existing = set(db.scalars(select(Card.title).where(Card.owner_id == owner.id)))
    new_cards = [card for card in demo_cards if card.title not in existing]

    for card in new_cards:
        db.add(
            Card(
                owner_id=owner.id,
                query=card.title,
                status="ready",
                title=card.title,
                content=card.content.model_dump(mode="json"),
            )
        )
    db.commit()
    return [card.title for card in new_cards]


def main() -> None:
    parser = argparse.ArgumentParser(description="Load the demo cards for one user.")
    parser.add_argument("email", help="email of a registered user")
    # Emails are stored trimmed and lowercased
    email = parser.parse_args().email.strip().lower()

    with SessionLocal() as db:
        owner = db.scalar(select(User).where(User.email == email))
        if owner is None:
            raise SystemExit(f"No user with the email {email}. Register first.")
        added = load_demo_cards(db, owner)

    print(f"Added: {', '.join(added)}" if added else "Nothing to add.")


if __name__ == "__main__":
    main()
