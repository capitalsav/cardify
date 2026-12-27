"""OpenAI as an LLM provider. The only module that knows about OpenAI."""

import httpx2
import openai
from pydantic import ValidationError

from app.config import settings
from app.llm.base import (
    LLMError,
    LLMInvalidResponse,
    LLMNotConfigured,
    LLMQuotaExceeded,
    LLMRateLimited,
    LLMUnavailable,
    T,
)

TIMEOUT_SECONDS = 60
MAX_RETRIES = 1
# Limits the cost of one answer. Includes the model's hidden reasoning.
MAX_OUTPUT_TOKENS = 10_000

# OpenAI also answers 429 when there is no money left. Retrying doesn't help then.
QUOTA_CODES = {
    "credit_balance_exhausted",
    "insufficient_quota",
    "organization_spend_limit_exceeded",
    "project_spend_limit_exceeded",
    "api_key_spend_limit_exceeded",
    "organization_usage_limit_exceeded",
}


class OpenAIProvider:
    def __init__(self, http_client: httpx2.Client | None = None) -> None:
        """Tests pass their own `http_client`, so nothing reaches the network."""
        if settings.openai_api_key is None:
            raise LLMNotConfigured("OPENAI_API_KEY is not set")
        self._api_key = settings.openai_api_key
        self._http_client = http_client

    def generate(
        self, *, model: str, instructions: str, prompt: str, schema: type[T]
    ) -> T:
        try:
            with openai.OpenAI(
                api_key=self._api_key.get_secret_value(),
                timeout=TIMEOUT_SECONDS,
                max_retries=MAX_RETRIES,
                http_client=self._http_client,
            ) as client:
                response = client.responses.parse(
                    model=model,
                    instructions=instructions,
                    input=prompt,
                    text_format=schema,
                    max_output_tokens=MAX_OUTPUT_TOKENS,
                    store=False,  # don't keep users' prompts as stored responses
                )
        except openai.OpenAIError as error:
            raise _translate(error) from error
        except ValidationError as error:
            raise LLMInvalidResponse("The answer doesn't match the schema") from error

        if response.status != "completed" or response.output_parsed is None:
            raise LLMInvalidResponse(f"No usable answer (status: {response.status})")
        return response.output_parsed


def _translate(error: openai.OpenAIError) -> LLMError:
    """Turn an OpenAI error into one of ours."""
    match error:
        case openai.RateLimitError() if error.code in QUOTA_CODES or error.type in QUOTA_CODES:
            return LLMQuotaExceeded("No OpenAI credits left, or a spending limit was reached")
        case openai.RateLimitError():
            return LLMRateLimited("Too many OpenAI requests")
        case openai.AuthenticationError() | openai.PermissionDeniedError():
            return LLMNotConfigured("OpenAI rejected the API key")
        case openai.NotFoundError():
            return LLMNotConfigured("OpenAI doesn't know this model, or the key can't use it")
        case openai.APIConnectionError() | openai.InternalServerError():
            return LLMUnavailable("OpenAI can't be reached or has a problem")
        case _:
            return LLMError(f"OpenAI request failed: {type(error).__name__}")
