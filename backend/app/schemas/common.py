"""Field types shared by several schemas."""

from typing import Annotated, Any

from pydantic import AfterValidator, BeforeValidator, EmailStr


def _strip(value: Any) -> Any:
    return value.strip() if isinstance(value, str) else value


# A valid email address, trimmed and lowercased, so " Anna@Example.com"
# and "anna@example.com" refer to the same account.
NormalizedEmail = Annotated[
    EmailStr,
    BeforeValidator(_strip),
    AfterValidator(str.lower),
]
