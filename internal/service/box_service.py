"""
Сервис управления складскими боксами (internal/service/box_service.py).
Реализует полный CRUD (Т1) для первой сущности, изолирован от HTTP и СУБД.
"""
from decimal import Decimal
from typing import List, Optional
from internal.domain import StorageBox, ErrInvalidInput, ErrNotFound
from internal.repository import StorageBoxRepository, WarehouseRepository


class BoxService:
    """Сервис бизнес-логики для сущности StorageBox (Складской бокс)."""

    def __init__(
        self,
        box_repo: StorageBoxRepository,
        warehouse_repo: Optional[WarehouseRepository] = None,
    ) -> None:
        self._box_repo = box_repo
        self._warehouse_repo = warehouse_repo

    async def create(
        self,
        warehouse_id: str,
        box_number: str,
        volume_cbm: Decimal,
        floor: int,
        monthly_rate: Decimal,
        status: str = "available",
    ) -> StorageBox:
        """Создание нового бокса с валидацией бизнес-правил."""
        cleaned_number = box_number.strip() if box_number else ""
        if not cleaned_number:
            raise ErrInvalidInput("Номер бокса не может быть пустым")
        if volume_cbm <= Decimal("0"):
            raise ErrInvalidInput("Объем бокса должен быть строго больше нуля")
        if floor < 0:
            raise ErrInvalidInput("Номер этажа не может быть отрицательным")
        if monthly_rate < Decimal("0"):
            raise ErrInvalidInput("Ежемесячная ставка аренды не может быть отрицательной")
        if status not in ("available", "reserved", "occupied", "maintenance"):
            raise ErrInvalidInput(f"Недопустимый статус бокса: '{status}'")

        # Проверка существования связанного склада (если репозиторий складов передан)
        if self._warehouse_repo:
            await self._warehouse_repo.get_by_id(warehouse_id)

        box = StorageBox(
            warehouse_id=warehouse_id,
            box_number=cleaned_number,
            volume_cbm=volume_cbm,
            floor=floor,
            monthly_rate=monthly_rate,
            status=status,
        )
        return await self._box_repo.create(box)

    async def get(self, box_id: str) -> StorageBox:
        """Получение данных бокса по идентификатору."""
        return await self._box_repo.get_by_id(box_id)

    async def list(self, limit: int = 20, offset: int = 0) -> List[StorageBox]:
        """Постраничная выборка боксов с безопасным ограничением лимита."""
        safe_limit = max(1, min(limit, 100))
        safe_offset = max(0, offset)
        return await self._box_repo.list(limit=safe_limit, offset=safe_offset)

    async def update(
        self,
        box_id: str,
        box_number: str,
        volume_cbm: Decimal,
        floor: int,
        monthly_rate: Decimal,
        status: str = "available",
    ) -> StorageBox:
        """Полное обновление параметров бокса (PUT)."""
        existing = await self._box_repo.get_by_id(box_id)

        cleaned_number = box_number.strip() if box_number else ""
        if not cleaned_number:
            raise ErrInvalidInput("Номер бокса не может быть пустым")
        if volume_cbm <= Decimal("0"):
            raise ErrInvalidInput("Объем бокса должен быть строго больше нуля")
        if floor < 0:
            raise ErrInvalidInput("Номер этажа не может быть отрицательным")
        if monthly_rate < Decimal("0"):
            raise ErrInvalidInput("Ежемесячная ставка аренды не может быть отрицательной")
        if status not in ("available", "reserved", "occupied", "maintenance"):
            raise ErrInvalidInput(f"Недопустимый статус бокса: '{status}'")

        existing.box_number = cleaned_number
        existing.volume_cbm = volume_cbm
        existing.floor = floor
        existing.monthly_rate = monthly_rate
        existing.status = status

        return await self._box_repo.update(existing)

    async def delete(self, box_id: str) -> None:
        """Удаление бокса по ID."""
        await self._box_repo.delete(box_id)
