"""
Слой бизнес-логики (Service / Domain Layer).
Инкапсулирует сценарии использования (Use Cases) приложения,
включая диагностическую проверку состояния приложения и СУБД PostgreSQL (ЛР №10, Ф1).
"""
import time
from datetime import datetime, timezone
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
        Выполняет проверку подключения к PostgreSQL (SELECT 1).
        При работающей БД возвращает status="UP", db="UP" (HTTP 200 OK).
        При недоступной БД возвращает status="DOWN", db="DOWN" (HTTP 503 Service Unavailable).
        """
        is_db_alive = await db_pool.ping()
        uptime_seconds = round(time.time() - self._start_time, 2)
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        return {
            "status": "UP" if is_db_alive else "DOWN",
            "db": "UP" if is_db_alive else "DOWN",
            "name": self._settings.APP_NAME,
            "version": self._settings.APP_VERSION,
            "environment": self._settings.APP_ENV,
            "uptime_seconds": uptime_seconds,
            "timestamp": timestamp,
        }
