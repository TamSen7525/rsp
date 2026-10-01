"""
Реализация репозитория пользователей для PostgreSQL (internal/repository/postgres/user_repo.py).
Использует только параметризованные SQL-запросы ($1, $2, ...), явный список столбцов
и преобразует ошибки СУБД в доменные ошибки.
"""
from typing import List
from internal.domain import User, ErrNotFound
from .db import DBTX, map_error


class PostgresUserRepository:
    """Репозиторий пользователей на PostgreSQL."""

    def __init__(self, db: DBTX) -> None:
        self._db = db

    async def create(self, user: User) -> User:
        """Вставка пользователя с возвратом сгенерированных id и created_at."""
        query = """
            INSERT INTO users (email, password_hash, full_name, phone, role)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING id, created_at;
        """
        try:
            row = await self._db.fetchrow(
                query,
                user.email,
                user.password_hash,
                user.full_name,
                user.phone,
                user.role,
            )
            if row:
                user.id = str(row["id"])
                user.created_at = row["created_at"]
            return user
        except Exception as err:
            raise map_error(err) from err

    async def get_by_id(self, user_id: str) -> User:
        """Поиск пользователя по первичному ключу (UUID)."""
        query = """
            SELECT id, email, password_hash, full_name, phone, role, created_at
            FROM users
            WHERE id = $1;
        """
        try:
            row = await self._db.fetchrow(query, user_id)
            if row is None:
                raise ErrNotFound(f"User with id={user_id} not found")
            return User(
                id=str(row["id"]),
                email=row["email"],
                password_hash=row["password_hash"],
                full_name=row["full_name"],
                phone=row["phone"],
                role=row["role"],
                created_at=row["created_at"],
            )
        except Exception as err:
            raise map_error(err) from err

    async def get_by_email(self, email: str) -> User:
        """Поиск пользователя по уникальному email (безопасен к SQL-инъекциям)."""
        query = """
            SELECT id, email, password_hash, full_name, phone, role, created_at
            FROM users
            WHERE email = $1;
        """
        try:
            row = await self._db.fetchrow(query, email)
            if row is None:
                raise ErrNotFound(f"User with email='{email}' not found")
            return User(
                id=str(row["id"]),
                email=row["email"],
                password_hash=row["password_hash"],
                full_name=row["full_name"],
                phone=row["phone"],
                role=row["role"],
                created_at=row["created_at"],
            )
        except Exception as err:
            raise map_error(err) from err

    async def list(self, limit: int = 20, offset: int = 0) -> List[User]:
        """Постраничная выборка с детерминированной сортировкой."""
        if limit <= 0 or limit > 100:
            limit = 20
        if offset < 0:
            offset = 0

        query = """
            SELECT id, email, password_hash, full_name, phone, role, created_at
            FROM users
            ORDER BY created_at DESC, id DESC
            LIMIT $1 OFFSET $2;
        """
        try:
            rows = await self._db.fetch(query, limit, offset)
            return [
                User(
                    id=str(r["id"]),
                    email=r["email"],
                    password_hash=r["password_hash"],
                    full_name=r["full_name"],
                    phone=r["phone"],
                    role=r["role"],
                    created_at=r["created_at"],
                )
                for r in rows
            ]
        except Exception as err:
            raise map_error(err) from err

    async def delete(self, user_id: str) -> None:
        """Удаление пользователя по ID с проверкой затронутых строк."""
        query = "DELETE FROM users WHERE id = $1;"
        try:
            res = await self._db.execute(query, user_id)
            # asyncpg execute возвращает строку вида "DELETE 1" или "DELETE 0"
            parts = res.split()
            count = int(parts[-1]) if len(parts) >= 2 else 0
            if count == 0:
                raise ErrNotFound(f"User with id={user_id} not found")
        except Exception as err:
            raise map_error(err) from err
