from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """App settings, read from environment variables (names are case-insensitive)."""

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


settings = Settings()
