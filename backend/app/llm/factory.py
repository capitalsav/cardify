"""Sends each LLM request to the provider named in "provider/model"."""

from collections.abc import Callable

from app.config import settings
from app.llm.base import LLMNotConfigured, LLMProvider, T
from app.llm.openai import OpenAIProvider

# To add a provider: write its module, then add it here.
PROVIDERS: dict[str, Callable[[], LLMProvider]] = {"openai": OpenAIProvider}


def generate(
    *, instructions: str, prompt: str, schema: type[T], model: str | None = None
) -> T:
    """Ask an LLM and return a checked `schema` object. Raises LLMError.

    `model` is "provider/model"; without it, the LLM_MODEL setting is used.
    """
    full_name = model or settings.llm_model
    provider_name, _, model_name = full_name.partition("/")
    create_provider = PROVIDERS.get(provider_name)
    if create_provider is None or not model_name:
        raise LLMNotConfigured(f"Unknown LLM: {full_name!r}")
    return create_provider().generate(
        model=model_name, instructions=instructions, prompt=prompt, schema=schema
    )
