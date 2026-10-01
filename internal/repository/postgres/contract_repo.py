"""
Реализация репозитория договоров аренды для PostgreSQL (internal/repository/postgres/contract_repo.py).
"""
from decimal import Decimal
from typing import List
from internal.domain import RentContract, ErrNotFound
from .db import DBTX, map_error


class PostgresRentContractRepository:
    """Репозиторий договоров аренды на PostgreSQL."""

    def __init__(self, db: DBTX) -> None:
        self._db = db

    async def create(self, contract: RentContract) -> RentContract:
        """Создание договора аренды с возвратом сгенерированных id и created_at."""
        query = """
            INSERT INTO rent_contracts (contract_number, tenant_id, box_id, start_date, end_date, monthly_price, status)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            RETURNING id, created_at;
        """
        try:
            row = await self._db.fetchrow(
                query,
                contract.contract_number,
                contract.tenant_id,
                contract.box_id,
                contract.start_date,
                contract.end_date,
                contract.monthly_price,
                contract.status,
            )
            if row:
                contract.id = str(row["id"])
                contract.created_at = row["created_at"]
            return contract
        except Exception as err:
            raise map_error(err) from err

    async def get_by_id(self, contract_id: str) -> RentContract:
        """Поиск договора по ID."""
        query = """
            SELECT id, contract_number, tenant_id, box_id, start_date, end_date, monthly_price, status, created_at
            FROM rent_contracts
            WHERE id = $1;
        """
        try:
            row = await self._db.fetchrow(query, contract_id)
            if row is None:
                raise ErrNotFound(f"RentContract with id={contract_id} not found")
            return RentContract(
                id=str(row["id"]),
                contract_number=row["contract_number"],
                tenant_id=str(row["tenant_id"]),
                box_id=str(row["box_id"]),
                start_date=row["start_date"],
                end_date=row["end_date"],
                monthly_price=Decimal(str(row["monthly_price"])),
                status=row["status"],
                created_at=row["created_at"],
            )
        except Exception as err:
            raise map_error(err) from err

    async def list(self, limit: int = 20, offset: int = 0) -> List[RentContract]:
        """Постраничная выборка договоров аренды."""
        if limit <= 0 or limit > 100:
            limit = 20
        if offset < 0:
            offset = 0

        query = """
            SELECT id, contract_number, tenant_id, box_id, start_date, end_date, monthly_price, status, created_at
            FROM rent_contracts
            ORDER BY created_at DESC, id DESC
            LIMIT $1 OFFSET $2;
        """
        try:
            rows = await self._db.fetch(query, limit, offset)
            return [
                RentContract(
                    id=str(r["id"]),
                    contract_number=r["contract_number"],
                    tenant_id=str(r["tenant_id"]),
                    box_id=str(r["box_id"]),
                    start_date=r["start_date"],
                    end_date=r["end_date"],
                    monthly_price=Decimal(str(r["monthly_price"])),
                    status=r["status"],
                    created_at=r["created_at"],
                )
                for r in rows
            ]
        except Exception as err:
            raise map_error(err) from err

    async def update_status(self, contract_id: str, status: str) -> None:
        """Обновление статуса договора с проверкой существования записи."""
        query = "UPDATE rent_contracts SET status = $1 WHERE id = $2;"
        try:
            res = await self._db.execute(query, status, contract_id)
            parts = res.split()
            count = int(parts[-1]) if len(parts) >= 2 else 0
            if count == 0:
                raise ErrNotFound(f"RentContract with id={contract_id} not found")
        except Exception as err:
            raise map_error(err) from err

    async def delete(self, contract_id: str) -> None:
        """Удаление договора по ID."""
        query = "DELETE FROM rent_contracts WHERE id = $1;"
        try:
            res = await self._db.execute(query, contract_id)
            parts = res.split()
            count = int(parts[-1]) if len(parts) >= 2 else 0
            if count == 0:
                raise ErrNotFound(f"RentContract with id={contract_id} not found")
        except Exception as err:
            raise map_error(err) from err
