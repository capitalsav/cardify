from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """App settings, read from environment variables (names are case-insensitive)."""

    # e.g. postgresql+psycopg://user:password@db:5432/cardify
    database_url: str


settings = Settings()
