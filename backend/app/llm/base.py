"""What every LLM provider must offer, and the errors it may raise."""

from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """Base for all LLM failures. `code` is short and safe to store or show."""

    code = "llm_error"


class LLMNotConfigured(LLMError):
    """The provider is unknown, or its API key is missing or rejected."""

    code = "llm_not_configured"


class LLMRateLimited(LLMError):
    """Too many requests. Trying again later may work."""

    code = "llm_rate_limited"


class LLMQuotaExceeded(LLMError):
    """No credits left, or a spending limit was reached. Retrying won't help."""

    code = "llm_quota_exceeded"


class LLMUnavailable(LLMError):
    """A timeout, a network problem, or an error on the provider's side."""

    code = "llm_unavailable"


class LLMInvalidResponse(LLMError):
    """The model refused, or its answer doesn't match the schema."""

    code = "llm_invalid_response"


class LLMProvider(Protocol):
    """One LLM service. Each provider turns its own errors into the ones above."""

    def generate(
        self, *, model: str, instructions: str, prompt: str, schema: type[T]
    ) -> T:
        """Ask `model` for an answer and return it as a checked `schema` object."""
        ...
