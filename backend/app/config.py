from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """App settings, read from environment variables (names are case-insensitive)."""

    # Docker Compose passes unset optional variables as "". Treat them as missing.
    model_config = SettingsConfigDict(env_ignore_empty=True)

    # e.g. postgresql+psycopg://user:password@db:5432/cardify
    database_url: str

    # Signs and verifies JWTs. Required: generate with `openssl rand -hex 32`.
    secret_key: str
    # How long an access token stays valid after login. Required: set
    # ACCESS_TOKEN_EXPIRE_MINUTES in the environment.
    access_token_expire_minutes: int
    jwt_algorithm: str = "HS256"

    # Send the auth cookie over HTTPS only. Keep true in production; tests
    # set COOKIE_SECURE=false because their client uses plain http://.
    cookie_secure: bool = True

    # The default LLM, as "provider/model". Code can ask for another one per call.
    llm_model: str = Field(default="openai/gpt-6-luna", pattern=r"^[a-z]+/.+$")

    # One optional key per provider. Only the providers in use need one, and the
    # app also runs without any.
    openai_api_key: SecretStr | None = None


settings = Settings()
