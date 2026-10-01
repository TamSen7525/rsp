import sys
from functools import lru_cache
from typing import Optional
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Класс конфигурации серверного приложения (12-Factor App).
    Считывает переменные окружения из файла .env или системных переменных.
    Валидирует обязательные параметры подключения к PostgreSQL и пулу соединений.
    """
    # Основные параметры приложения
    APP_NAME: str = "SelfStorage Hub Platform"
    APP_ENV: str = "development"
    APP_DEBUG: bool = True
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    HTTP_PORT: Optional[int] = None
    APP_VERSION: str = "1.0.0"

    # Параметры подключения к СУБД PostgreSQL (ЛР №5)
    DB_HOST: str = Field(default="localhost", description="Хост СУБД PostgreSQL")
    DB_PORT: int = Field(default=5432, description="Порт СУБД PostgreSQL")
    DB_USER: str = Field(default="app_user", description="Пользователь БД")
    DB_PASSWORD: str = Field(default="change_me", description="Пароль пользователя БД")
    DB_NAME: str = Field(default="app_db", description="Имя базы данных")
    DB_MAX_CONNS: int = Field(default=10, description="Максимальный размер пула соединений")

    # Параметры подключения к Redis
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379

    # Параметры безопасности и JWT (ЛР №9, А1: секрет не хранится в коде)
    JWT_SECRET: str = Field(..., min_length=16, description="Секретный ключ подписи JWT из переменных окружения")
    JWT_ALGORITHM: str = Field(default="HS256", description="Алгоритм подписи JWT")
    JWT_TTL: int = Field(default=3600, ge=60, description="Время жизни JWT токена в секундах")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @field_validator("DB_MAX_CONNS")
    @classmethod
    def validate_max_conns(cls, v: int) -> int:
        if v < 1:
            raise ValueError("DB_MAX_CONNS must be a positive integer")
        return v

    @model_validator(mode="after")
    def validate_and_sync(self) -> "Settings":
        # Синхронизация HTTP_PORT, если он передан (например, в docker-compose или docker run)
        if self.HTTP_PORT is not None:
            self.APP_PORT = self.HTTP_PORT

        # Проверка обязательных переменных подключения к БД
        required_fields = {
            "DB_HOST": self.DB_HOST,
            "DB_USER": self.DB_USER,
            "DB_PASSWORD": self.DB_PASSWORD,
            "DB_NAME": self.DB_NAME,
        }
        for name, val in required_fields.items():
            if not val or not str(val).strip():
                raise ValueError(f"required environment variable {name} is not set")

        return self

    @property
    def database_dsn(self) -> str:
        """Строка подключения (DSN) к PostgreSQL."""
        return f"postgresql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"


@lru_cache()
def get_settings() -> Settings:
    """Возвращает кэшированный экземпляр конфигурации (Singleton)."""
    try:
        return Settings()
    except Exception as e:
        print(f"[CONFIG ERROR] Ошибка загрузки конфигурации: {e}", file=sys.stderr)
        raise
