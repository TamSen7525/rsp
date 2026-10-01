"""
Модуль подключения к СУБД PostgreSQL через пул соединений (internal/database/postgres.py).
Реализует:
1. Ограничение размера пула (min_size, max_size / DB_MAX_CONNS).
2. Механизм повторных попыток подключения (Retry loop с линейной задержкой).
3. Проверку доступности БД (Ping) для эндпоинта /health.
4. Корректное закрытие пула соединений при завершении сервиса (Graceful Shutdown).
"""
import asyncio
import logging
from typing import Optional

try:
    import asyncpg
    from asyncpg.pool import Pool
except ImportError:
    asyncpg = None  # type: ignore
    Pool = None  # type: ignore

from internal.config.config import Settings

logger = logging.getLogger("selfstorage.database")


class DatabasePool:
    """Менеджер пула соединений к PostgreSQL."""

    def __init__(self) -> None:
        self._pool: Optional[Pool] = None
        self._is_connected: bool = False

    @property
    def pool(self) -> Optional[Pool]:
        return self._pool

    @property
    def is_connected(self) -> bool:
        return self._is_connected

    async def connect(self, settings: Settings, max_attempts: int = 10) -> None:
        """
        Инициализирует пул соединений к PostgreSQL с ограничением размера
        и повторными попытками подключения при старте (retry loop).
        """
        if asyncpg is None:
            logger.warning("[DATABASE] asyncpg не установлен, работа в автономном режиме без пула БД")
            return

        last_err: Optional[Exception] = None
        min_conns = min(2, settings.DB_MAX_CONNS)
        max_conns = settings.DB_MAX_CONNS

        for attempt in range(1, max_attempts + 1):
            try:
                # Создаем пул соединений с ограничением размера
                self._pool = await asyncpg.create_pool(
                    host=settings.DB_HOST,
                    port=settings.DB_PORT,
                    user=settings.DB_USER,
                    password=settings.DB_PASSWORD,
                    database=settings.DB_NAME,
                    min_size=min_conns,
                    max_size=max_conns,
                    max_inactive_connection_lifetime=300.0,
                    command_timeout=10.0,
                )

                # Проверяем реальное соединение (активный ping)
                async with self._pool.acquire(timeout=3.0) as connection:
                    await connection.execute("SELECT 1")

                self._is_connected = True
                print(f"[DATABASE] Successfully connected to PostgreSQL at {settings.DB_HOST}:{settings.DB_PORT} (pool size: {min_conns}-{max_conns})")
                return

            except Exception as err:
                last_err = err
                if self._pool is not None:
                    await self._pool.close()
                    self._pool = None

                wait_seconds = attempt * 1.0  # Линейно растущая пауза (как в задании)
                print(f"[DATABASE] attempt {attempt}/{max_attempts} failed: {err}; retry in {wait_seconds:.1f}s")

                if attempt < max_attempts:
                    await asyncio.sleep(wait_seconds)

        self._is_connected = False
        print(f"[DATABASE ERROR] database is unavailable after {max_attempts} attempts: {last_err}")
        # Не блокируем запуск сервера намертво, чтобы эндпоинт /health мог вернуть 503 Service Unavailable

    async def ping(self) -> bool:
        """
        Проверка доступности СУБД (Liveness / Readiness).
        Возвращает True, если соединение активно и выполняет SELECT 1.
        """
        if not self._pool or not self._is_connected:
            return False

        try:
            async with self._pool.acquire(timeout=2.0) as connection:
                await connection.execute("SELECT 1")
            return True
        except Exception:
            return False

    async def disconnect(self) -> None:
        """Безопасное закрытие пула соединений (Graceful Shutdown)."""
        if self._pool:
            print("[DATABASE] Закрытие пула соединений PostgreSQL...")
            await self._pool.close()
            self._pool = None
            self._is_connected = False


# Глобальный синглтон менеджера пула соединений
db_pool = DatabasePool()
