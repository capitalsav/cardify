"""Tests for app/schemas/card.py: which card content is accepted. No database."""

import pytest
from pydantic import ValidationError

from app.schemas import CardContent, GeneratedCard

FULL_CONTENT = {
    "schema_version": 1,
    "summary": "A short-legged, long-bodied hound.",
    "category": ["Animal", "Dog breed"],
    "images": [
        {
            "url": "https://example.com/dachshund.jpg",
            "alt": "A dachshund on grass",
            "author": "Jane Doe",
            "license": "CC BY-SA 3.0",
            "license_url": "https://creativecommons.org/licenses/by-sa/3.0/",
            "source_url": "https://example.com/photos/dachshund",
        }
    ],
    "facts": [
        {"label": "Origin", "value": {"type": "text", "text": "Germany"}},
        {"label": "Lifespan", "value": {"type": "number", "number": 13, "unit": "years"}},
        {"label": "Height", "value": {"type": "range", "min": 20, "max": 27.5, "unit": "cm"}},
        {"label": "Colors", "value": {"type": "list", "items": ["Red", "Cream"]}},
    ],
    "sections": [{"title": "History", "text": "Bred to hunt badgers."}],
}


def content(**changes) -> dict:
    """The smallest valid content, plus the given changes."""
    return {"schema_version": 1, "summary": "A small dog.", **changes}


def content_with_value(value: dict) -> dict:
    """Valid content with one fact that has the given value."""
    return content(facts=[{"label": "Weight", "value": value}])


def error_types(data: dict) -> list[str]:
    """Pydantic's error codes for content that must be rejected."""
    with pytest.raises(ValidationError) as exc_info:
        CardContent.model_validate(data)
    return [err["type"] for err in exc_info.value.errors()]


# ---- Accepted content ----


def test_full_content_is_unchanged_after_validation():
    # mode="json" is how the content will be saved in the JSONB column
    result = CardContent.model_validate(FULL_CONTENT)
    assert result.model_dump(mode="json", exclude_none=True) == FULL_CONTENT


def test_only_version_and_summary_are_required():
    result = CardContent.model_validate(content())
    assert result.category == []
    assert result.images == []
    assert result.facts == []
    assert result.sections == []


def test_text_is_trimmed():
    assert CardContent.model_validate(content(summary="  A dog. \n")).summary == "A dog."


def test_image_credit_is_optional():
    images = [{"url": "https://example.com/dog.jpg", "alt": "A dog"}]
    image = CardContent.model_validate(content(images=images)).images[0]
    assert image.author is None
    assert image.license is None
    assert image.license_url is None
    assert image.source_url is None


@pytest.mark.parametrize(
    "ends",
    [
        {"min": 7},
        {"max": 15},
        {"min": 0},  # 0 is a real value, not a missing one
        {"min": -10, "max": 0},
        {"min": 5, "max": 5},
    ],
)
def test_range_accepts_one_or_both_ends(ends):
    result = CardContent.model_validate(content_with_value({"type": "range", **ends}))
    value = result.facts[0].value
    assert (value.min, value.max) == (ends.get("min"), ends.get("max"))


# ---- Rejected content ----


@pytest.mark.parametrize("ends", [{}, {"min": 27, "max": 20}])
def test_range_rejects_missing_or_reversed_ends(ends):
    assert error_types(content_with_value({"type": "range", **ends})) == ["value_error"]


def test_unknown_value_type_is_rejected():
    data = content_with_value({"type": "color", "text": "Red"})
    assert error_types(data) == ["union_tag_invalid"]


def test_empty_list_value_is_rejected():
    data = content_with_value({"type": "list", "items": []})
    assert error_types(data) == ["too_short"]


@pytest.mark.parametrize("missing", ["schema_version", "summary"])
def test_required_fields(missing):
    data = content()
    del data[missing]
    assert error_types(data) == ["missing"]


def test_blank_summary_is_rejected():
    assert error_types(content(summary="   ")) == ["string_too_short"]


def test_unknown_schema_version_is_rejected():
    assert error_types(content(schema_version=2)) == ["literal_error"]


def test_unknown_key_is_rejected():
    assert error_types(content(sumary="A typo")) == ["extra_forbidden"]


def test_unknown_key_inside_a_fact_is_rejected():
    data = content_with_value({"type": "range", "max": 15, "maximum": 15})
    assert error_types(data) == ["extra_forbidden"]


@pytest.mark.parametrize("field", ["url", "license_url", "source_url"])
def test_image_links_must_be_https(field):
    image = {"url": "https://example.com/dog.jpg", "alt": "A dog"}
    image[field] = "http://example.com/dog"
    assert error_types(content(images=[image])) == ["url_scheme"]


def test_too_many_images_are_rejected():
    images = [{"url": "https://example.com/dog.jpg", "alt": "A dog"}] * 11
    assert error_types(content(images=images)) == ["too_long"]


# ---- GeneratedCard ----


def test_generated_card_has_title_and_content():
    card = GeneratedCard.model_validate({"title": "Dachshund", "content": FULL_CONTENT})
    assert card.title == "Dachshund"
    assert card.content == CardContent.model_validate(FULL_CONTENT)


def test_generated_card_requires_title():
    with pytest.raises(ValidationError) as exc_info:
        GeneratedCard.model_validate({"content": content()})
    assert [err["loc"] for err in exc_info.value.errors()] == [("title",)]
