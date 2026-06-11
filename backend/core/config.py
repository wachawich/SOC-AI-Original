from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # App
    APP_NAME: str = "SOC AI Suggestion"
    APP_ENV: str = "development"
    DEBUG: bool = False

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://socai:socai_secret@soc-db:5432/socai"

    # Redis / ARQ
    REDIS_HOST: str = "soc-redis"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0

    # Ollama
    OLLAMA_BASE_URL: str = "http://soc-ollama:11434"
    OLLAMA_MODEL: str = "qwen2.5:7b"
    OLLAMA_TIMEOUT: int = 120

    # JWT
    JWT_SECRET_KEY: str = "change-me-in-production-use-long-random-string"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_EXPIRE_MINUTES: int = 15
    JWT_REFRESH_EXPIRE_DAYS: int = 7

    # Admin bootstrap
    DEFAULT_ADMIN_USERNAME: str = "admin"
    DEFAULT_ADMIN_PASSWORD: str = "Admin@1234!"
    DEFAULT_ADMIN_EMAIL: str = "admin@soc.local"

    # Maintenance & Retention
    RETENTION_DAYS_JOBS: int = 30
    RETENTION_DAYS_AUDIT: int = 90
    CLEANUP_HOUR: int = 2
    CLEANUP_MINUTE: int = 0

    # CORS — stored as comma-separated string in .env
    ALLOWED_ORIGINS: str = "http://localhost:3000"

    @property
    def allowed_origins_list(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    model_config = {"env_file": ".env", "case_sensitive": True, "extra": "ignore"}


settings = Settings()
