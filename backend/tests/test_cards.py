"""Tests for the /cards endpoints. They use cardify_test; every test is rolled back."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Card, User
from app.security import ACCESS_TOKEN_COOKIE, create_access_token

CONTENT = {
    "schema_version": 1,
    "summary": "A small dog.",
    "category": ["Animal"],
    "images": [],
    "facts": [{"label": "Origin", "value": {"type": "text", "text": "Germany"}}],
    "sections": [],
}
NOT_AUTHENTICATED = {"detail": "Not authenticated"}
CARD_NOT_FOUND = {"detail": "Card not found"}


def create_user(db: Session, email: str) -> User:
    user = User(email=email)
    db.add(user)
    db.commit()
    return user


def create_card(db: Session, owner: User, **changes) -> Card:
    """A ready card, plus the given changes."""
    values = {"query": "Dog", "status": "ready", "title": "Dog", "content": CONTENT}
    card = Card(owner_id=owner.id, **(values | changes))
    db.add(card)
    db.commit()
    return card


@pytest.fixture
def anna(client: TestClient, db_session: Session) -> User:
    """The logged-in user: the client sends this user's token cookie."""
    user = create_user(db_session, "anna@example.com")
    client.cookies.set(ACCESS_TOKEN_COOKIE, create_access_token(user.id))
    return user


@pytest.fixture
def ben(db_session: Session) -> User:
    """Another user, not logged in."""
    return create_user(db_session, "ben@example.com")


# ---- Login required ----


@pytest.mark.parametrize("url", ["/cards", "/cards/1"])
def test_login_is_required(client: TestClient, url: str):
    response = client.get(url)
    assert response.status_code == 401
    assert response.json() == NOT_AUTHENTICATED


# ---- GET /cards ----


def test_list_is_empty_without_cards(client: TestClient, anna: User):
    response = client.get("/cards")
    assert response.status_code == 200
    assert response.json() == []


def test_list_shows_newest_cards_first(client: TestClient, db_session: Session, anna: User):
    # Explicit dates: inside one test transaction, now() is always the same
    for title, day in [("Middle", 2), ("Oldest", 1), ("Newest", 3)]:
        created_at = datetime(2026, 12, day, tzinfo=UTC)
        create_card(db_session, anna, title=title, created_at=created_at)

    titles = [card["title"] for card in client.get("/cards").json()]
    assert titles == ["Newest", "Middle", "Oldest"]


def test_list_shows_only_own_cards(
    client: TestClient, db_session: Session, anna: User, ben: User
):
    own = create_card(db_session, anna)
    create_card(db_session, ben)

    assert [card["id"] for card in client.get("/cards").json()] == [own.id]


# ---- GET /cards/{id} ----


def test_get_returns_the_card(client: TestClient, db_session: Session, anna: User):
    card = create_card(db_session, anna, query="Dogg")

    response = client.get(f"/cards/{card.id}")

    assert response.status_code == 200
    body = response.json()
    datetime.fromisoformat(body.pop("created_at"))  # a valid timestamp
    # Comparing the whole body also proves that owner_id isn't returned
    assert body.pop("content") == CONTENT
    assert body == {
        "id": card.id,
        "query": "Dogg",
        "status": "ready",
        "error_code": None,
        "title": "Dog",
    }


def test_get_returns_a_pending_card(client: TestClient, db_session: Session, anna: User):
    card = create_card(db_session, anna, status="pending", title=None, content=None)

    body = client.get(f"/cards/{card.id}").json()
    assert body["status"] == "pending"
    assert body["title"] is None
    assert body["content"] is None


def test_get_hides_cards_of_other_users(
    client: TestClient, db_session: Session, anna: User, ben: User
):
    card = create_card(db_session, ben)

    response = client.get(f"/cards/{card.id}")
    assert response.status_code == 404
    assert response.json() == CARD_NOT_FOUND


@pytest.mark.parametrize("card_id", [1, 2**31 - 1])
def test_get_unknown_card_returns_404(client: TestClient, anna: User, card_id: int):
    # No cards exist in this test, so every id is unknown
    response = client.get(f"/cards/{card_id}")
    assert response.status_code == 404
    assert response.json() == CARD_NOT_FOUND


@pytest.mark.parametrize("card_id", ["abc", "0", "-1", str(2**31)])
def test_get_rejects_invalid_ids(client: TestClient, anna: User, card_id: str):
    assert client.get(f"/cards/{card_id}").status_code == 422
