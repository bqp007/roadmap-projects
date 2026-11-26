from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    All configuration, read from environment variables and the .env file.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    test_database_url: str | None = None  # only the test suite uses it
    jwt_secret: SecretStr  # cannot print it out, but can be used to sign and verify JWT tokens
    jwt_expire_minutes: int = 30
    stripe_secret_key: SecretStr
    stripe_webhook_secret: SecretStr
    client_url: str = "http://localhost:8000"
    # Step 6 only: POST /dev/orders/{id}/pay. Off unless .env turns it on.
    enable_dev_routes: bool = False


settings = Settings()
