"""
Базовый модуль для работы с PostgreSQL через asyncpg (internal/repository/postgres/db.py).
Определяет:
1. Интерфейс DBTX (общий для Connection, Pool и Transaction).
2. Преобразование ошибок СУБД (PostgreSQL SQLSTATE / asyncpg) в доменные ошибки.
3. Хелпер управления транзакциями (WithTx).
"""
from typing import Any, Callable, Coroutine, Protocol, Sequence, TypeVar, Optional
import asyncpg
from internal.domain import (
    ErrNotFound,
    ErrAlreadyExists,
    ErrConflict,
    ErrInvalidInput,
    DomainError,
)

T = TypeVar("T")


class DBTX(Protocol):
    """Общий интерфейс исполнителя запросов (Pool, Connection, Transaction)."""

    async def fetch(self, query: str, *args: Any, timeout: Optional[float] = None) -> list:
        ...

    async def fetchrow(self, query: str, *args: Any, timeout: Optional[float] = None) -> Any:
        ...

    async def fetchval(self, query: str, *args: Any, column: int = 0, timeout: Optional[float] = None) -> Any:
        ...

    async def execute(self, query: str, *args: Any, timeout: Optional[float] = None) -> str:
        ...


def map_error(err: Exception) -> Exception:
    """
    Преобразует низкоуровневые ошибки asyncpg и PostgreSQL в доменные ошибки.
    Опирается на SQLSTATE-коды ошибок PostgreSQL.
    """
    if err is None:
        return None  # type: ignore

    # 1. Ошибки нарушения уникальности (SQLSTATE 23505)
    if isinstance(err, asyncpg.UniqueViolationError):
        detail = err.detail or err.message
        return ErrAlreadyExists(detail=detail)

    # 2. Ошибки нарушения внешних ключей (SQLSTATE 23503)
    if isinstance(err, asyncpg.ForeignKeyViolationError):
        detail = err.detail or err.message
        return ErrConflict(detail=detail)

    # 3. Нарушение CHECK-ограничений (SQLSTATE 23514)
    if isinstance(err, asyncpg.CheckViolationError):
        detail = err.detail or err.message
        return ErrInvalidInput(detail=detail)

    # 4. Некорректный формат данных (например, невалидный UUID, SQLSTATE 22P02)
    if isinstance(err, (asyncpg.DataError, asyncpg.InvalidTextRepresentationError)):
        return ErrInvalidInput(detail=str(err))

    # 5. Прочие доменные или системные ошибки
    if isinstance(err, DomainError):
        return err

    return DomainError("Database error", str(err))


async def with_tx(pool: asyncpg.Pool, fn: Callable[[asyncpg.Connection], Coroutine[Any, Any, T]]) -> T:
    """
    Выполняет корутину fn в транзакции:
    Автоматический COMMIT при успехе, ROLLBACK при ошибке.
    """
    async with pool.acquire() as conn:
        async with conn.transaction():
            return await fn(conn)
