"""Tests for the LLM settings in app/config.py."""

import pytest
from pydantic import ValidationError

from app.config import Settings


def test_empty_llm_variables_count_as_missing(monkeypatch):
    # Docker Compose passes "" for optional variables that aren't in .env
    monkeypatch.setenv("LLM_MODEL", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")

    settings = Settings()

    assert settings.llm_model == "openai/gpt-6-luna"
    assert settings.openai_api_key is None


@pytest.mark.parametrize("value", ["gpt-6-luna", "OpenAI/gpt-6-luna", "openai/", "/gpt-6-luna"])
def test_llm_model_must_be_provider_and_model(monkeypatch, value):
    monkeypatch.setenv("LLM_MODEL", value)

    with pytest.raises(ValidationError):
        Settings()


def test_api_key_is_hidden_when_printed(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "very-secret")

    settings = Settings()

    assert "very-secret" not in repr(settings)
    assert settings.openai_api_key.get_secret_value() == "very-secret"
