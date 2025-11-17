from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    ENV: str = "development"
    LOG_LEVEL: str = "DEBUG"
    ALLOWED_ORIGINS: str = "*"

    DATABASE_URL: str = "sqlite:///./dev.db"

    ADMIN_API_KEY: str = "dev-admin-key"

    GRAPH_VERSION: str = "v21.0"
    VERIFY_TOKEN: str = "test-verify-token"
    PAGE_ACCESS_TOKEN: str | None = None
    WEBHOOK_APP_SECRET: str | None = "test-secret-key"
    IG_BUSINESS_ID: str | None = None

    FEATURE_DM_ENABLED: bool = False
    RATE_LIMIT_PER_MINUTE: int = 120
    # ... mavjud sozlamalar ...
    SECRET_KEY: str = "dev-secret-key-change-this"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXP_MINUTES: int = 60 * 24  # token muddati (minutes)
    class Config:
        env_file = ".env"

@lru_cache
def get_settings():
    return Settings()
