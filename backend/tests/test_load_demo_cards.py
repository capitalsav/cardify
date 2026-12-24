"""Tests for app/load_demo_cards.py: the demo files and saving them for a user."""

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import load_demo_cards as loader
from app.models import Card, User


def create_user(db: Session, email: str = "anna@example.com") -> User:
    user = User(email=email)
    db.add(user)
    db.commit()
    return user


def cards_of(db: Session, user: User) -> list[Card]:
    db.expire_all()  # read from the database, not from the session's memory
    return list(db.scalars(select(Card).where(Card.owner_id == user.id)))


def test_all_demo_files_are_valid():
    # Raises an error that names the file if one is invalid
    assert loader.read_demo_cards()


def test_cards_are_saved_as_ready(db_session):
    user = create_user(db_session)
    demo_cards = {card.title: card for card in loader.read_demo_cards()}

    added = loader.load_demo_cards(db_session, user)

    cards = cards_of(db_session, user)
    assert sorted(added) == sorted(demo_cards)
    assert sorted(card.title for card in cards) == sorted(demo_cards)
    for card in cards:
        assert card.status == "ready"
        assert card.error_code is None
        assert card.query == card.title
        assert card.content == demo_cards[card.title].content.model_dump(mode="json")


def test_loading_twice_adds_no_duplicates(db_session):
    user = create_user(db_session)
    first = loader.load_demo_cards(db_session, user)

    assert loader.load_demo_cards(db_session, user) == []
    assert len(cards_of(db_session, user)) == len(first)


def test_each_user_gets_their_own_cards(db_session):
    anna = create_user(db_session, "anna@example.com")
    ben = create_user(db_session, "ben@example.com")

    assert loader.load_demo_cards(db_session, anna) == loader.load_demo_cards(db_session, ben)
    assert len(cards_of(db_session, anna)) == len(cards_of(db_session, ben)) > 0


def test_invalid_file_is_named_and_nothing_is_saved(db_session, tmp_path, monkeypatch):
    user = create_user(db_session)
    valid = '{"title": "Dog", "content": {"schema_version": 1, "summary": "A dog."}}'
    (tmp_path / "a-valid.json").write_text(valid)
    (tmp_path / "b-broken.json").write_text('{"title": "No content"}')
    monkeypatch.setattr(loader, "DEMO_CARDS_DIR", tmp_path)

    with pytest.raises(ValidationError) as exc_info:
        loader.load_demo_cards(db_session, user)

    assert exc_info.value.__notes__ == ["File: b-broken.json"]
    assert cards_of(db_session, user) == []
