"""
Модульные тесты слоя бизнес-логики (Service Layer, ЛР №7).
Тестируют сценарии сервисов без запуска веб-сервера и СУБД с использованием Mock-объектов (Т7).
"""
import pytest
from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

from internal.domain import (
    StorageBox,
    RentContract,
    Warehouse,
    User,
    ErrInvalidInput,
    ErrNotFound,
    ErrConflict,
)
from internal.service import BoxService, ContractService


# ==============================================================================
# Модульные тесты ContractService (Бизнес-правила Т3, Т7)
# ==============================================================================

@pytest.fixture
def mock_clock():
    """Фиксированный источник времени: 20 ноября 2026 года."""
    return lambda: date(2026, 11, 20)


@pytest.fixture
def mock_box_repo():
    return AsyncMock()


@pytest.fixture
def mock_contract_repo():
    return AsyncMock()


@pytest.fixture
def mock_user_repo():
    return AsyncMock()


@pytest.mark.asyncio
async def test_reject_booking_in_the_past(mock_contract_repo, mock_box_repo, mock_user_repo, mock_clock):
    """
    Бизнес-правило 1: Запрет бронирования на прошедшую дату (П6).
    При start_date < clock() сервис обязан выбросить ErrInvalidInput (HTTP 400).
    """
    service = ContractService(
        contract_repo=mock_contract_repo,
        box_repo=mock_box_repo,
        user_repo=mock_user_repo,
        clock=mock_clock,
    )

    past_start = date(2026, 11, 15)  # Прошедшая дата относительно 20 ноября
    end = date(2026, 12, 15)

    with pytest.raises(ErrInvalidInput) as exc_info:
        await service.create(
            tenant_id="user-123",
            box_id="box-456",
            start_date=past_start,
            end_date=end,
        )

    assert "прошедшую дату" in str(exc_info.value).lower()
    # Репозиторий не должен был вызываться для сохранения
    mock_contract_repo.create.assert_not_called()


@pytest.mark.asyncio
async def test_reject_invalid_date_interval(mock_contract_repo, mock_box_repo, mock_user_repo, mock_clock):
    """
    Бизнес-правило 1: Дата окончания не может быть раньше даты начала.
    """
    service = ContractService(
        contract_repo=mock_contract_repo,
        box_repo=mock_box_repo,
        user_repo=mock_user_repo,
        clock=mock_clock,
    )

    start = date(2026, 12, 10)
    invalid_end = date(2026, 12, 5)

    with pytest.raises(ErrInvalidInput) as exc_info:
        await service.create(
            tenant_id="user-123",
            box_id="box-456",
            start_date=start,
            end_date=invalid_end,
        )

    assert "раньше даты начала" in str(exc_info.value).lower()
    mock_contract_repo.create.assert_not_called()


@pytest.mark.asyncio
async def test_reject_booking_busy_box(mock_contract_repo, mock_box_repo, mock_user_repo, mock_clock):
    """
    Бизнес-правило 3: Попытка забронировать уже занятый бокс возвращает ErrConflict (П7, HTTP 409).
    """
    # Заглушка: бокс уже занят ('occupied')
    mock_box = StorageBox(
        id="box-occupied-1",
        warehouse_id="wh-1",
        box_number="B-205",
        volume_cbm=Decimal("10.0"),
        floor=2,
        monthly_rate=Decimal("3500.00"),
        status="occupied",
    )
    mock_box_repo.get_by_id.return_value = mock_box
    mock_user_repo.get_by_id.return_value = User(
        id="user-1", email="test@mail.ru", password_hash="h", full_name="Иван", phone="1"
    )

    service = ContractService(
        contract_repo=mock_contract_repo,
        box_repo=mock_box_repo,
        user_repo=mock_user_repo,
        clock=mock_clock,
    )

    with pytest.raises(ErrConflict) as exc_info:
        await service.create(
            tenant_id="user-1",
            box_id="box-occupied-1",
            start_date=date(2026, 12, 1),
            end_date=date(2027, 1, 1),
        )

    assert "недоступен" in str(exc_info.value).lower()
    mock_contract_repo.create.assert_not_called()


@pytest.mark.asyncio
async def test_successful_booking(mock_contract_repo, mock_box_repo, mock_user_repo, mock_clock):
    """
    Успешное создание договора аренды:
    - Проверяет корректность расчета стоимости (копируется ставка бокса)
    - Бокс переводится в статус 'occupied'
    """
    available_box = StorageBox(
        id="box-free-1",
        warehouse_id="wh-1",
        box_number="A-101",
        volume_cbm=Decimal("15.0"),
        floor=1,
        monthly_rate=Decimal("5000.00"),
        status="available",
    )
    mock_box_repo.get_by_id.return_value = available_box
    mock_user_repo.get_by_id.return_value = User(
        id="user-1", email="u@mail.ru", password_hash="h", full_name="Иван", phone="1"
    )

    # Имитируем возврат сохраненного договора с сгенерированным ID
    def fake_create(contract):
        contract.id = "contract-uuid-1"
        return contract

    mock_contract_repo.create.side_effect = fake_create

    service = ContractService(
        contract_repo=mock_contract_repo,
        box_repo=mock_box_repo,
        user_repo=mock_user_repo,
        clock=mock_clock,
    )

    created = await service.create(
        tenant_id="user-1",
        box_id="box-free-1",
        start_date=date(2026, 12, 1),
        end_date=date(2027, 5, 1),
    )

    assert created.id == "contract-uuid-1"
    assert created.monthly_price == Decimal("5000.00")
    assert created.status == "active"

    # Проверяем, что бокс был обновлен в статус 'occupied'
    assert available_box.status == "occupied"
    mock_box_repo.update.assert_called_once_with(available_box)


@pytest.mark.asyncio
async def test_cancel_contract_and_free_box(mock_contract_repo, mock_box_repo):
    """
    Операция изменения состояния: отмена договора (П8).
    Статус договора меняется на 'cancelled', а бокс возвращается в статус 'available'.
    """
    active_contract = RentContract(
        id="c-1",
        contract_number="DOG-123",
        tenant_id="u-1",
        box_id="b-1",
        start_date=date(2026, 12, 1),
        end_date=date(2027, 1, 1),
        monthly_price=Decimal("4000.00"),
        status="active",
    )
    mock_contract_repo.get_by_id.return_value = active_contract

    occupied_box = StorageBox(
        id="b-1",
        warehouse_id="wh-1",
        box_number="A-10",
        volume_cbm=Decimal("10"),
        floor=1,
        monthly_rate=Decimal("4000.00"),
        status="occupied",
    )
    mock_box_repo.get_by_id.return_value = occupied_box

    service = ContractService(
        contract_repo=mock_contract_repo,
        box_repo=mock_box_repo,
    )

    cancelled = await service.cancel("c-1")
    assert cancelled.status == "cancelled"
    mock_contract_repo.update_status.assert_called_once_with("c-1", "cancelled")

    # Проверяем освобождение бокса
    assert occupied_box.status == "available"
    mock_box_repo.update.assert_called_once_with(occupied_box)


@pytest.mark.asyncio
async def test_reject_duplicate_cancel(mock_contract_repo, mock_box_repo):
    """
    Бизнес-правило 4: Повторная отмена уже отмененного договора возвращает ErrConflict (П8, HTTP 409).
    """
    already_cancelled = RentContract(
        id="c-2",
        contract_number="DOG-456",
        tenant_id="u-1",
        box_id="b-1",
        start_date=date(2026, 12, 1),
        end_date=date(2027, 1, 1),
        monthly_price=Decimal("4000.00"),
        status="cancelled",
    )
    mock_contract_repo.get_by_id.return_value = already_cancelled

    service = ContractService(
        contract_repo=mock_contract_repo,
        box_repo=mock_box_repo,
    )

    with pytest.raises(ErrConflict) as exc_info:
        await service.cancel("c-2")

    assert "уже был отменен" in str(exc_info.value).lower()
    mock_contract_repo.update_status.assert_not_called()


# ==============================================================================
# Модульные тесты BoxService (CRUD Т1)
# ==============================================================================

@pytest.mark.asyncio
async def test_box_service_validation():
    """Проверка валидации параметров бокса (отрицательный объем или ставка)."""
    mock_box_repo = AsyncMock()
    service = BoxService(box_repo=mock_box_repo)

    # Отрицательный объем
    with pytest.raises(ErrInvalidInput):
        await service.create("wh-1", "A-1", Decimal("-5.0"), 1, Decimal("1000"))

    # Отрицательная ставка
    with pytest.raises(ErrInvalidInput):
        await service.create("wh-1", "A-1", Decimal("10.0"), 1, Decimal("-100"))

    # Пустой номер
    with pytest.raises(ErrInvalidInput):
        await service.create("wh-1", "   ", Decimal("10.0"), 1, Decimal("1000"))
