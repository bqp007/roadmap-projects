from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    All all configuration, read from environment veriables and the .env file.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    jwt_secret: SecretStr  # cannot print it out, but can be used to sign and verify JWT tokens
    jwt_expire_minutes: int = 30
    stripe_secret_key: SecretStr
    stripe_webhook_secret: SecretStr
    client_url: str = "http://localhost:8000"


settings = Settings()
