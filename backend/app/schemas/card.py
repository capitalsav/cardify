"""The card content format (what may be stored in cards.content) and API responses."""

from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    UrlConstraints,
    model_validator,
)

# The length limits stop a runaway LLM response from being saved.
# 250 matches the cards.title column.
ShortText = Annotated[str, Field(min_length=1, max_length=250)]
SummaryText = Annotated[str, Field(min_length=1, max_length=1000)]
LongText = Annotated[str, Field(min_length=1, max_length=5000)]
Unit = Annotated[str, Field(min_length=1, max_length=30)]
HttpsUrl = Annotated[
    HttpUrl, UrlConstraints(max_length=2000, allowed_schemes=["https"])
]


class StrictModel(BaseModel):
    """Base for all parts of a card. Unknown keys are errors, so typos are caught."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        allow_inf_nan=False,  # JSON has no NaN or Infinity
    )


# ---- Fact values: one class per "type" ----


class TextValue(StrictModel):
    """Any text. Also the fallback for values that fit no other type."""

    type: Literal["text"]
    text: ShortText


class NumberValue(StrictModel):
    """One number, e.g. 3 or 13 years."""

    type: Literal["number"]
    number: int | float
    unit: Unit | None = None


class RangeValue(StrictModel):
    """A range. One end may be missing: "up to 15 kg", "from 18 years"."""

    type: Literal["range"]
    min: int | float | None = None
    max: int | float | None = None
    unit: Unit | None = None

    @model_validator(mode="after")
    def check_ends(self) -> Self:
        if self.min is None and self.max is None:
            raise ValueError("a range needs min, max or both")
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError("min must not be larger than max")
        return self


class ListValue(StrictModel):
    """Several short texts, e.g. colors."""

    type: Literal["list"]
    items: list[ShortText] = Field(min_length=1, max_length=30)


# Pydantic picks the class by the "type" key
FactValue = Annotated[
    TextValue | NumberValue | RangeValue | ListValue,
    Field(discriminator="type"),
]


# ---- Parts of a card ----


class Fact(StrictModel):
    """One row of data. The label is free text: "Weight", "Top speed", ..."""

    label: ShortText
    value: FactValue


class Image(StrictModel):
    """An image on another website. Only its address is stored.

    The credit fields are optional because some images don't need them (e.g.
    public domain). Licenses such as CC BY require showing them with the image.
    """

    url: HttpsUrl
    alt: ShortText
    author: ShortText | None = None
    license: ShortText | None = None  # e.g. "CC BY-SA 3.0"
    license_url: HttpsUrl | None = None
    source_url: HttpsUrl | None = None  # the page the image comes from


class Section(StrictModel):
    """A titled block of text."""

    title: ShortText
    text: LongText


# ---- The whole card ----


class CardContent(StrictModel):
    """Everything in cards.content. The title has its own column."""

    schema_version: Literal[1]
    summary: SummaryText
    category: list[ShortText] = Field(default=[], max_length=5)
    # The first image is the primary one
    images: list[Image] = Field(default=[], max_length=10)
    facts: list[Fact] = Field(default=[], max_length=50)
    sections: list[Section] = Field(default=[], max_length=20)


class GeneratedCard(StrictModel):
    """What a generator (demo files now, an LLM later) returns for a query."""

    title: ShortText
    content: CardContent


# ---- API responses ----


class CardRead(BaseModel):
    """A card as returned by the API."""

    # Lets FastAPI build this schema directly from a Card model object
    model_config = ConfigDict(from_attributes=True)

    id: int
    query: str
    status: Literal["pending", "ready", "failed"]
    error_code: str | None
    title: str | None
    content: CardContent | None
    created_at: datetime
