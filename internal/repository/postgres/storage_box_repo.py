"""
Реализация репозитория складских ячеек (боксов) для PostgreSQL (internal/repository/postgres/storage_box_repo.py).
Поддерживает операции CRUD, блокировку SELECT ... FOR UPDATE и обработку CHECK/FK ошибок.
"""
from decimal import Decimal
from typing import List, Optional
from internal.domain import StorageBox, ErrNotFound
from .db import DBTX, map_error


class PostgresStorageBoxRepository:
    """Репозиторий складских ячеек на PostgreSQL."""

    def __init__(self, db: DBTX) -> None:
        self._db = db

    async def create(self, box: StorageBox) -> StorageBox:
        """Создание ячейки с возвратом сгенерированных id и created_at."""
        query = """
            INSERT INTO storage_boxes (warehouse_id, box_number, volume_cbm, floor, monthly_rate, status)
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING id, created_at;
        """
        try:
            row = await self._db.fetchrow(
                query,
                box.warehouse_id,
                box.box_number,
                box.volume_cbm,
                box.floor,
                box.monthly_rate,
                box.status,
            )
            if row:
                box.id = str(row["id"])
                box.created_at = row["created_at"]
            return box
        except Exception as err:
            raise map_error(err) from err

    async def get_by_id(self, box_id: str) -> StorageBox:
        """Поиск ячейки по ID."""
        query = """
            SELECT id, warehouse_id, box_number, volume_cbm, floor, monthly_rate, status, created_at
            FROM storage_boxes
            WHERE id = $1;
        """
        try:
            row = await self._db.fetchrow(query, box_id)
            if row is None:
                raise ErrNotFound(f"StorageBox with id={box_id} not found")
            return StorageBox(
                id=str(row["id"]),
                warehouse_id=str(row["warehouse_id"]),
                box_number=row["box_number"],
                volume_cbm=Decimal(str(row["volume_cbm"])),
                floor=row["floor"],
                monthly_rate=Decimal(str(row["monthly_rate"])),
                status=row["status"],
                created_at=row["created_at"],
            )
        except Exception as err:
            raise map_error(err) from err

    async def get_by_id_for_update(self, box_id: str) -> StorageBox:
        """Пессимистическая блокировка строки ячейки (SELECT ... FOR UPDATE) внутри транзакции."""
        query = """
            SELECT id, warehouse_id, box_number, volume_cbm, floor, monthly_rate, status, created_at
            FROM storage_boxes
            WHERE id = $1
            FOR UPDATE;
        """
        try:
            row = await self._db.fetchrow(query, box_id)
            if row is None:
                raise ErrNotFound(f"StorageBox with id={box_id} not found")
            return StorageBox(
                id=str(row["id"]),
                warehouse_id=str(row["warehouse_id"]),
                box_number=row["box_number"],
                volume_cbm=Decimal(str(row["volume_cbm"])),
                floor=row["floor"],
                monthly_rate=Decimal(str(row["monthly_rate"])),
                status=row["status"],
                created_at=row["created_at"],
            )
        except Exception as err:
            raise map_error(err) from err

    async def list(self, limit: int = 20, offset: int = 0) -> List[StorageBox]:
        """Постраничная выборка боксов с детерминированным порядком."""
        if limit <= 0 or limit > 100:
            limit = 20
        if offset < 0:
            offset = 0

        query = """
            SELECT id, warehouse_id, box_number, volume_cbm, floor, monthly_rate, status, created_at
            FROM storage_boxes
            ORDER BY created_at DESC, id DESC
            LIMIT $1 OFFSET $2;
        """
        try:
            rows = await self._db.fetch(query, limit, offset)
            return [
                StorageBox(
                    id=str(r["id"]),
                    warehouse_id=str(r["warehouse_id"]),
                    box_number=r["box_number"],
                    volume_cbm=Decimal(str(r["volume_cbm"])),
                    floor=r["floor"],
                    monthly_rate=Decimal(str(r["monthly_rate"])),
                    status=r["status"],
                    created_at=r["created_at"],
                )
                for r in rows
            ]
        except Exception as err:
            raise map_error(err) from err

    async def update(self, box: StorageBox) -> StorageBox:
        """Обновление параметров бокса с проверкой количества измененных строк."""
        query = """
            UPDATE storage_boxes
            SET box_number = $1, volume_cbm = $2, floor = $3, monthly_rate = $4, status = $5
            WHERE id = $6;
        """
        try:
            res = await self._db.execute(
                query,
                box.box_number,
                box.volume_cbm,
                box.floor,
                box.monthly_rate,
                box.status,
                box.id,
            )
            parts = res.split()
            count = int(parts[-1]) if len(parts) >= 2 else 0
            if count == 0:
                raise ErrNotFound(f"StorageBox with id={box.id} not found")
            return box
        except Exception as err:
            raise map_error(err) from err

    async def delete(self, box_id: str) -> None:
        """Удаление бокса по ID."""
        query = "DELETE FROM storage_boxes WHERE id = $1;"
        try:
            res = await self._db.execute(query, box_id)
            parts = res.split()
            count = int(parts[-1]) if len(parts) >= 2 else 0
            if count == 0:
                raise ErrNotFound(f"StorageBox with id={box_id} not found")
        except Exception as err:
            raise map_error(err) from err
