"""
Сервис управления договорами аренды и бронированиями (internal/service/contract_service.py).
Реализует сценарии второй сущности (Т2) с проверкой бизнес-правил (Т3) и инъекцией источника времени (Т4).
"""
import time
import uuid
from datetime import date
from typing import Callable, List, Optional
from internal.domain import (
    RentContract,
    ErrInvalidInput,
    ErrNotFound,
    ErrConflict,
    ErrForbidden,
)
from internal.repository import (
    RentContractRepository,
    StorageBoxRepository,
    UserRepository,
)


class ContractService:
    """Сервис бизнес-логики для сущности RentContract (Договор аренды / Бронирование ячейки)."""

    def __init__(
        self,
        contract_repo: RentContractRepository,
        box_repo: StorageBoxRepository,
        user_repo: Optional[UserRepository] = None,
        clock: Optional[Callable[[], date]] = None,
    ) -> None:
        self._contract_repo = contract_repo
        self._box_repo = box_repo
        self._user_repo = user_repo
        self._clock: Callable[[], date] = clock or date.today

    async def create(
        self,
        tenant_id: str,
        box_id: str,
        start_date: date,
        end_date: date,
        actor_id: Optional[str] = None,
        actor_role: Optional[str] = None,
    ) -> RentContract:
        """
        Оформление договора аренды ячейки.
        Проверяет 3 ключевых бизнес-правила (Т3) и владение ресурсом (А7):
        1. Инварианты времени: end_date >= start_date и аренда не может начинаться в прошлом.
        2. Право создания: обычный пользователь может оформить договор только на себя.
        3. Существование связанных сущностей: пользователь и бокс обязаны существовать.
        4. Доступность ресурса: бокс должен быть в статусе 'available'.
        """
        if actor_role is not None and actor_role != "admin" and actor_id != tenant_id:
            raise ErrForbidden("access denied: cannot create contract for another user")
        # --- Бизнес-правило 1: Валидация временного интервала относительно текущей даты ---
        if end_date < start_date:
            raise ErrInvalidInput("Дата окончания аренды не может быть раньше даты начала")

        now_date = self._clock()
        if start_date < now_date:
            raise ErrInvalidInput(
                f"Нельзя оформить аренду на прошедшую дату (дата начала {start_date} < текущей {now_date})"
            )

        # --- Бизнес-правило 2: Проверка существования связанных сущностей ---
        if self._user_repo:
            await self._user_repo.get_by_id(tenant_id)

        box = await self._box_repo.get_by_id(box_id)

        # --- Бизнес-правило 3: Доступность ресурса и отсутствие конфликтов ---
        if box.status != "available":
            raise ErrConflict(
                f"Складской бокс №{box.box_number} недоступен для бронирования (текущий статус: '{box.status}')"
            )

        # Генерация уникального номера договора
        contract_number = f"DOG-{int(time.time())}-{uuid.uuid4().hex[:6].upper()}"

        contract = RentContract(
            contract_number=contract_number,
            tenant_id=tenant_id,
            box_id=box_id,
            start_date=start_date,
            end_date=end_date,
            monthly_price=box.monthly_rate,
            status="active",
        )

        created_contract = await self._contract_repo.create(contract)

        # Переводим бокс в статус 'occupied'
        box.status = "occupied"
        await self._box_repo.update(box)

        return created_contract

    async def get(
        self,
        contract_id: str,
        actor_id: Optional[str] = None,
        actor_role: Optional[str] = None,
    ) -> RentContract:
        """Получение данных договора по ID с проверкой владения ресурсом (А7)."""
        contract = await self._contract_repo.get_by_id(contract_id)
        if actor_role is not None and actor_role != "admin" and contract.tenant_id != actor_id:
            raise ErrForbidden("access denied to another user's contract")
        return contract

    async def list(
        self,
        limit: int = 20,
        offset: int = 0,
        actor_id: Optional[str] = None,
        actor_role: Optional[str] = None,
    ) -> List[RentContract]:
        """Постраничная выборка договоров (для user — только собственные записи, для admin — все)."""
        safe_limit = max(1, min(limit, 100))
        safe_offset = max(0, offset)
        contracts = await self._contract_repo.list(limit=safe_limit, offset=safe_offset)
        if actor_role is not None and actor_role != "admin":
            return [c for c in contracts if c.tenant_id == actor_id]
        return contracts

    async def cancel(
        self,
        contract_id: str,
        actor_id: Optional[str] = None,
        actor_role: Optional[str] = None,
    ) -> RentContract:
        """
        Операция изменения состояния: досрочная отмена / расторжение договора (Т2).
        Проверяет владение ресурсом (А7) и допустимость перехода статусов (Т3).
        """
        contract = await self._contract_repo.get_by_id(contract_id)

        # --- Проверка владения ресурсом (Ownership, А7) ---
        if actor_role is not None and actor_role != "admin" and contract.tenant_id != actor_id:
            raise ErrForbidden("access denied to another user's contract")

        # --- Бизнес-правило 4: Проверка статуса при отмене ---
        if contract.status == "cancelled":
            raise ErrConflict("Данный договор аренды уже был отменен ранее")
        if contract.status == "completed":
            raise ErrConflict("Нельзя отменить уже завершенный договор аренды")

        contract.status = "cancelled"
        await self._contract_repo.update_status(contract_id, "cancelled")

        # Освобождаем бокс обратно в статус 'available'
        try:
            box = await self._box_repo.get_by_id(contract.box_id)
            box.status = "available"
            await self._box_repo.update(box)
        except Exception:
            pass

        return contract
