"""
Слой бизнес-логики (Service / Domain Layer).
Инкапсулирует сценарии использования (Use Cases) приложения,
не зависит от протокола передачи данных (HTTP, gRPC, CLI).
"""
import time
from typing import Dict, Any
from internal.config import Settings


class HealthService:
    """Сервис проверки работоспособности приложения и сбора метрик."""

    def __init__(self, settings: Settings, start_time: float) -> None:
        self._settings = settings
        self._start_time = start_time

    def get_health_status(self) -> Dict[str, Any]:
        """
        Формирует информацию о текущем состоянии сервера.
        Возвращает статус, имя сервиса, версию, окружение и uptime в секундах.
        """
        uptime_seconds = round(time.time() - self._start_time, 2)
        return {
            "status": "ok",
            "name": self._settings.APP_NAME,
            "version": self._settings.APP_VERSION,
            "environment": self._settings.APP_ENV,
            "uptime_seconds": uptime_seconds,
        }
