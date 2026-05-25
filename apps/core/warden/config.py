from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="WARDEN_", env_file=".env", extra="ignore")

    env: str = "development"
    secret_key: str = "dev-secret"
    cors_origins: str = "http://localhost:3000"

    database_url: str = "postgresql+asyncpg://warden:warden@localhost:5432/warden"
    redis_url: str = "redis://localhost:6379/0"
    slack_webhook_url: str | None = None
    api_public_url: str = "http://localhost:8000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
