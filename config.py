"""
Configuration management for Browser Automation API
"""

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # API Settings
    API_TITLE: str = "Browser Automation API"
    API_VERSION: str = "1.0.0"
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    
    # Redis Settings
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: Optional[str] = None
    
    # Celery Settings
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"
    CELERY_TASK_TRACK_STARTED: bool = True
    CELERY_TASK_TIME_LIMIT: int = 600  # 10 minutes max per task
    CELERY_TASK_SOFT_TIME_LIMIT: int = 540  # 9 minutes soft limit
    
    # Browser Automation Settings
    MAX_STEPS: int = 30
    HEADLESS: bool = False
    
    # LLM Settings
    OPENAI_BASE_URL: str = "https://ollama.com/v1"
    OPENAI_API_KEY: str = "9763a2b2a6ea4424a70857e4676f8ab6.nOaCGhtbqGNiGWlmmef6slNb"
    MODEL_NAME: str = "gpt-oss:120b"
    
    # CORS Settings
    CORS_ORIGINS: list[str] = ["*"]  # In production, specify allowed origins
    
    # Rate Limiting (future)
    RATE_LIMIT_PER_MINUTE: int = 10
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Global settings instance
settings = Settings()


def get_redis_url() -> str:
    """Get Redis connection URL"""
    if settings.REDIS_PASSWORD:
        return f"redis://:{settings.REDIS_PASSWORD}@{settings.REDIS_HOST}:{settings.REDIS_PORT}/{settings.REDIS_DB}"
    return f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/{settings.REDIS_DB}"
