"""Application settings, read from environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str


settings = Settings()
