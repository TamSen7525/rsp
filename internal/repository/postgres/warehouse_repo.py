"""
Реализация репозитория складских комплексов для PostgreSQL (internal/repository/postgres/warehouse_repo.py).
"""
from typing import List
from internal.domain import Warehouse, ErrNotFound
from .db import DBTX, map_error


class PostgresWarehouseRepository:
    """Репозиторий складов на PostgreSQL."""

    def __init__(self, db: DBTX) -> None:
        self._db = db

    async def create(self, wh: Warehouse) -> Warehouse:
        """Создание склада с возвратом сгенерированных id и created_at."""
        query = """
            INSERT INTO warehouses (owner_id, name, address, working_hours, is_active)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING id, created_at;
        """
        try:
            row = await self._db.fetchrow(
                query,
                wh.owner_id,
                wh.name,
                wh.address,
                wh.working_hours,
                wh.is_active,
            )
            if row:
                wh.id = str(row["id"])
                wh.created_at = row["created_at"]
            return wh
        except Exception as err:
            raise map_error(err) from err

    async def get_by_id(self, wh_id: str) -> Warehouse:
        """Поиск склада по ID."""
        query = """
            SELECT id, owner_id, name, address, working_hours, is_active, created_at
            FROM warehouses
            WHERE id = $1;
        """
        try:
            row = await self._db.fetchrow(query, wh_id)
            if row is None:
                raise ErrNotFound(f"Warehouse with id={wh_id} not found")
            return Warehouse(
                id=str(row["id"]),
                owner_id=str(row["owner_id"]),
                name=row["name"],
                address=row["address"],
                working_hours=row["working_hours"],
                is_active=row["is_active"],
                created_at=row["created_at"],
            )
        except Exception as err:
            raise map_error(err) from err

    async def list(self, limit: int = 20, offset: int = 0) -> List[Warehouse]:
        """Постраничная выборка складов."""
        if limit <= 0 or limit > 100:
            limit = 20
        if offset < 0:
            offset = 0

        query = """
            SELECT id, owner_id, name, address, working_hours, is_active, created_at
            FROM warehouses
            ORDER BY created_at DESC, id DESC
            LIMIT $1 OFFSET $2;
        """
        try:
            rows = await self._db.fetch(query, limit, offset)
            return [
                Warehouse(
                    id=str(r["id"]),
                    owner_id=str(r["owner_id"]),
                    name=r["name"],
                    address=r["address"],
                    working_hours=r["working_hours"],
                    is_active=r["is_active"],
                    created_at=r["created_at"],
                )
                for r in rows
            ]
        except Exception as err:
            raise map_error(err) from err

    async def update(self, wh: Warehouse) -> Warehouse:
        """Обновление информации о складе."""
        query = """
            UPDATE warehouses
            SET name = $1, address = $2, working_hours = $3, is_active = $4
            WHERE id = $5;
        """
        try:
            res = await self._db.execute(
                query,
                wh.name,
                wh.address,
                wh.working_hours,
                wh.is_active,
                wh.id,
            )
            parts = res.split()
            count = int(parts[-1]) if len(parts) >= 2 else 0
            if count == 0:
                raise ErrNotFound(f"Warehouse with id={wh.id} not found")
            return wh
        except Exception as err:
            raise map_error(err) from err

    async def delete(self, wh_id: str) -> None:
        """Удаление склада по ID."""
        query = "DELETE FROM warehouses WHERE id = $1;"
        try:
            res = await self._db.execute(query, wh_id)
            parts = res.split()
            count = int(parts[-1]) if len(parts) >= 2 else 0
            if count == 0:
                raise ErrNotFound(f"Warehouse with id={wh_id} not found")
        except Exception as err:
            raise map_error(err) from err
