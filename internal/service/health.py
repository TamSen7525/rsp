"""
Слой бизнес-логики (Service / Domain Layer).
Инкапсулирует сценарии использования (Use Cases) приложения,
включая проверку состояния приложения и СУБД PostgreSQL.
"""
import time
from typing import Dict, Any
from internal.config import Settings
from internal.database import db_pool


class HealthService:
    """Сервис проверки работоспособности приложения и зависимостей (СУБД)."""

    def __init__(self, settings: Settings, start_time: float) -> None:
        self._settings = settings
        self._start_time = start_time

    async def get_health_status(self) -> Dict[str, Any]:
        """
        Формирует информацию о текущем состоянии сервера и подключении к PostgreSQL.
        При недоступности БД возвращает статус db='down', что приводит к HTTP 503.
        """
        is_db_alive = await db_pool.ping()
        uptime_seconds = round(time.time() - self._start_time, 2)

        return {
            "status": "ok" if is_db_alive else "unavailable",
            "db": "up" if is_db_alive else "down",
            "name": self._settings.APP_NAME,
            "version": self._settings.APP_VERSION,
            "environment": self._settings.APP_ENV,
            "uptime_seconds": uptime_seconds,
        }
