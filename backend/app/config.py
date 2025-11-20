from functools import lru_cache
from typing import Optional
from pydantic import PostgresDsn, RedisDsn, validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str
    SYNC_DATABASE_URL: str  # For SQLAlchemy operations that require sync driver
    
    # Redis
    REDIS_URL: str
    
    # Celery
    CELERY_BROKER_URL: str
    CELERY_RESULT_BACKEND: str
    
    # App
    SECRET_KEY: str
    DEBUG: bool = False
    
    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:8000"]
    
    # Model Config
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    
    @validator('SYNC_DATABASE_URL', pre=True)
    def set_sync_database_url(cls, v: Optional[str], values: dict) -> str:
        if v:
            return v
        # Convert asyncpg URL to psycopg2 URL if needed
        db_url = values.get('DATABASE_URL', '')
        if db_url.startswith('postgresql+asyncpg'):
            return db_url.replace('postgresql+asyncpg', 'postgresql+psycopg2')
        return db_url
    
    @validator('CELERY_BROKER_URL', 'CELERY_RESULT_BACKEND', pre=True)
    def set_celery_redis_url(cls, v: str) -> str:
        if not v.startswith('redis://'):
            return f'redis://{v}'
        return v


@lru_cache()
def get_settings() -> Settings:
    return Settings()


# Create settings instance
settings = get_settings()

# Export commonly used settings
DATABASE_URL = settings.DATABASE_URL
SYNC_DATABASE_URL = settings.SYNC_DATABASE_URL
REDIS_URL = settings.REDIS_URL
CELERY_BROKER_URL = settings.CELERY_BROKER_URL
CELERY_RESULT_BACKEND = settings.CELERY_RESULT_BACKEND
SECRET_KEY = settings.SECRET_KEY
DEBUG = settings.DEBUG