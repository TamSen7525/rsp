import os
from functools import lru_cache
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Класс конфигурации серверного приложения.
    Считывает переменные окружения из файла .env или системных переменных окружения.
    """
    # Основные параметры приложения
    APP_NAME: str = "SelfStorage Hub Platform"
    APP_ENV: str = "development"
    APP_DEBUG: bool = True
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    HTTP_PORT: int | None = None
    APP_VERSION: str = "1.0.0"

    # Параметры подключения к СУБД PostgreSQL
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_USER: str = "postgres"
    DB_PASSWORD: str = "secretpassword"
    DB_NAME: str = "selfstorage_db"

    # Параметры подключения к Redis
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379

    # Параметры безопасности и JWT
    JWT_SECRET: str = "super-secret-jwt-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @model_validator(mode="after")
    def sync_http_port(self) -> "Settings":
        if self.HTTP_PORT is not None:
            self.APP_PORT = self.HTTP_PORT
        return self

    @property
    def database_url(self) -> str:
        """Сформированная строка подключения к PostgreSQL."""
        return f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"


@lru_cache()
def get_settings() -> Settings:
    """Возвращает кэшированный экземпляр конфигурации (Singleton)."""
    return Settings()
