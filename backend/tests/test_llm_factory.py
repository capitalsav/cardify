"""Tests for choosing the LLM provider. No real provider is called."""

import pytest
from pydantic import BaseModel

from app.llm import factory
from app.llm.base import LLMNotConfigured


class Answer(BaseModel):
    text: str


class FakeProvider:
    """Answers with its own name and the model it was asked for."""

    def __init__(self, name):
        self.name = name

    def generate(self, *, model, instructions, prompt, schema):
        return schema(text=f"{self.name}: {model}")


@pytest.fixture(autouse=True)
def fake_providers(monkeypatch):
    for name in ("openai", "other"):
        monkeypatch.setitem(factory.PROVIDERS, name, lambda name=name: FakeProvider(name))


def ask(**kwargs):
    return factory.generate(instructions="i", prompt="p", schema=Answer, **kwargs)


def test_uses_the_default_model_from_settings():
    assert ask().text == "openai: test-model"


def test_a_call_can_choose_another_provider():
    assert ask(model="other/big-model").text == "other: big-model"


def test_model_name_may_contain_slashes():
    assert ask(model="other/team/big-model").text == "other: team/big-model"


@pytest.mark.parametrize("model", ["unknown/some-model", "openai/", "openai"])
def test_unknown_or_incomplete_model_is_an_error(model):
    with pytest.raises(LLMNotConfigured):
        ask(model=model)
