"""Application settings, read from environment variables."""

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Never print setting values, such as a secret key that is too short.
    model_config = SettingsConfigDict(hide_input_in_errors=True)

    database_url: str
    secret_key: SecretStr = Field(min_length=32)  # signs the login tokens


settings = Settings()
