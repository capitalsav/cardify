"""Send one small real request to check the LLM settings.

Usage: python -m app.check_llm [provider/model]
"""

import sys

from pydantic import BaseModel

from app.config import settings
from app.llm.base import LLMError
from app.llm.factory import generate


class CapitalCity(BaseModel):
    city: str
    country: str


def main() -> None:
    model = sys.argv[1] if len(sys.argv) > 1 else settings.llm_model
    print(f"Asking {model} ...")
    try:
        answer = generate(
            instructions="Answer the question.",
            prompt="What is the capital of Portugal?",
            schema=CapitalCity,
            model=model,
        )
    except LLMError as error:
        # The cause is the provider's own error, which has more detail
        sys.exit(f"Failed ({error.code}): {error}\nCause: {error.__cause__}")
    print(f"It works: {answer!r}")


if __name__ == "__main__":
    main()
