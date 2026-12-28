"""Tests for the OpenAI provider. The network is faked, so nothing is spent."""

import json

import httpx2
import pytest
from pydantic import BaseModel

from app.config import settings
from app.llm.base import (
    LLMError,
    LLMInvalidResponse,
    LLMNotConfigured,
    LLMQuotaExceeded,
    LLMRateLimited,
    LLMUnavailable,
)
from app.llm.openai import OpenAIProvider


class City(BaseModel):
    name: str
    population: int


def ask(handler):
    """Ask for a City; `handler` plays the role of OpenAI's server."""
    http_client = httpx2.Client(transport=httpx2.MockTransport(handler))
    return OpenAIProvider(http_client).generate(
        model="test-model", instructions="Be brief", prompt="Lisbon", schema=City
    )


def answer(content, status="completed"):
    """A reply from OpenAI with one message."""
    message = {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "status": status,
        "content": [content],
    }
    return httpx2.Response(
        200,
        json={
            "id": "resp_1",
            "object": "response",
            "created_at": 0,
            "model": "test-model",
            "status": status,
            "output": [message],
            "parallel_tool_calls": True,
            "tool_choice": "auto",
            "tools": [],
        },
    )


def text(value):
    return {"type": "output_text", "text": value, "annotations": []}


def test_returns_a_checked_object_and_sends_the_right_request():
    requests = []

    def handler(request):
        requests.append(request)
        return answer(text('{"name": "Lisbon", "population": 545796}'))

    assert ask(handler) == City(name="Lisbon", population=545796)

    [request] = requests
    body = json.loads(request.content)
    assert request.url.path == "/v1/responses"
    assert request.headers["authorization"] == "Bearer test-openai-key"
    assert body["model"] == "test-model"
    assert body["instructions"] == "Be brief"
    assert body["input"] == "Lisbon"
    assert body["store"] is False


@pytest.mark.parametrize(
    "reply",
    [
        answer(text("not json")),
        answer(text('{"name": "Lisbon"}')),
        answer({"type": "refusal", "refusal": "I can't help with that"}),
        answer(text('{"name": "Lis'), status="incomplete"),
    ],
    ids=["not-json", "missing-field", "refusal", "cut-off"],
)
def test_unusable_answer(reply):
    with pytest.raises(LLMInvalidResponse):
        ask(lambda request: reply)


@pytest.mark.parametrize(
    ("status", "code", "expected"),
    [
        (429, "rate_limit_exceeded", LLMRateLimited),
        (429, "credit_balance_exhausted", LLMQuotaExceeded),
        (429, "project_spend_limit_exceeded", LLMQuotaExceeded),
        (401, "invalid_api_key", LLMNotConfigured),
        (403, None, LLMNotConfigured),
        (404, "model_not_found", LLMNotConfigured),
        (500, None, LLMUnavailable),
        (400, None, LLMError),
    ],
)
def test_api_errors_become_our_errors(status, code, expected):
    reply = httpx2.Response(
        status,
        headers={"x-should-retry": "false"},  # keeps the test fast
        json={"error": {"message": "Failed", "type": "some_error", "code": code}},
    )

    with pytest.raises(LLMError) as caught:
        ask(lambda request: reply)

    assert type(caught.value) is expected


def test_network_problem():
    def handler(request):
        raise httpx2.ConnectError("No connection", request=request)

    with pytest.raises(LLMUnavailable):
        ask(handler)


def test_missing_api_key(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", None)

    with pytest.raises(LLMNotConfigured):
        OpenAIProvider()
