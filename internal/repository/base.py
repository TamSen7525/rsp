"""
Слой доступа к данным (Repository / Data Access Layer).
Отвечает за непосредственное взаимодействие с базой данных (PostgreSQL / кэшем).
Предоставляет абстрактный интерфейс для слоя сервисов.
"""
from typing import Any, Dict, Optional


class BaseRepository:
    """Базовый класс репозитория доступа к данным."""

    def __init__(self, db_session: Optional[Any] = None) -> None:
        self._db_session = db_session

    async def ping(self) -> bool:
        """Проверка соединения с базой данных (для health check)."""
        # Заглушка до подключения PostgreSQL в следующей лабораторной работе
        return True
