"""
Приемочные тесты HTTP API (Таблица 5, П1–П9, ЛР №7).
Проверяют соответствие контракту REST API, заголовки Location, статусы 201, 200, 204, 400, 404, 409.
"""
import pytest
from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock
from fastapi.testclient import TestClient

from cmd.app.main import app, app_state
from internal.domain import (
    StorageBox,
    RentContract,
    ErrNotFound,
    ErrInvalidInput,
    ErrConflict,
)
from internal.service import BoxService, ContractService


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture(autouse=True)
def setup_services():
    """Настройка моков для слоя сервисов в app_state."""
    mock_box_repo = AsyncMock()
    mock_contract_repo = AsyncMock()

    app_state.box_service = BoxService(box_repo=mock_box_repo)
    app_state.contract_service = ContractService(
        contract_repo=mock_contract_repo,
        box_repo=mock_box_repo,
        clock=lambda: date(2026, 11, 20),
    )
    return mock_box_repo, mock_contract_repo


def test_p1_create_box_201_location(client, setup_services):
    """П1: Создание ресурса первой сущности -> 201, заголовок Location, в теле id."""
    mock_box_repo, _ = setup_services

    def fake_create(box):
        box.id = "b1b2c3d4-1111-2222-3333-444455556666"
        return box

    mock_box_repo.create.side_effect = fake_create

    payload = {
        "warehouse_id": "wh-001",
        "box_number": "A-101",
        "volume_cbm": 12.5,
        "floor": 1,
        "monthly_rate": 4500.0,
        "status": "available",
    }
    resp = client.post("/api/v1/boxes", json=payload)
    assert resp.status_code == 201
    assert "Location" in resp.headers
    assert resp.headers["Location"] == f"/api/v1/boxes/{resp.json()['id']}"
    assert resp.json()["box_number"] == "A-101"


def test_p2_list_boxes_limit(client, setup_services):
    """П2: Список с limit=2 -> 200, не более двух элементов."""
    mock_box_repo, _ = setup_services
    mock_box_repo.list.return_value = [
        StorageBox(id="b1", warehouse_id="w1", box_number="1", volume_cbm=Decimal("5"), floor=1, monthly_rate=Decimal("1000")),
        StorageBox(id="b2", warehouse_id="w1", box_number="2", volume_cbm=Decimal("5"), floor=1, monthly_rate=Decimal("1000")),
    ]

    resp = client.get("/api/v1/boxes?limit=2&offset=0")
    assert resp.status_code == 200
    assert len(resp.json()) <= 2


def test_p3_update_box_200(client, setup_services):
    """П3: Изменение (PUT) существующего ресурса -> 200, в теле измененные данные."""
    mock_box_repo, _ = setup_services
    existing = StorageBox(
        id="box-123",
        warehouse_id="wh-1",
        box_number="A-101",
        volume_cbm=Decimal("12.5"),
        floor=1,
        monthly_rate=Decimal("4500.0"),
    )
    mock_box_repo.get_by_id.return_value = existing
    mock_box_repo.update.side_effect = lambda b: b

    payload = {
        "box_number": "A-101-MOD",
        "volume_cbm": 15.0,
        "floor": 2,
        "monthly_rate": 5500.0,
        "status": "available",
    }
    resp = client.put("/api/v1/boxes/box-123", json=payload)
    assert resp.status_code == 200
    assert resp.json()["box_number"] == "A-101-MOD"
    assert resp.json()["monthly_rate"] == 5500.0


def test_p4_get_non_existent_box_404(client, setup_services):
    """П4: Чтение ресурса с несуществующим id -> 404 Not Found."""
    mock_box_repo, _ = setup_services
    mock_box_repo.get_by_id.side_effect = ErrNotFound("Бокс не найден")

    resp = client.get("/api/v1/boxes/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404
    assert resp.json()["error"] == "not found"


def test_p5_create_contract_201_location(client, setup_services):
    """П5: Создание второй сущности с корректными данными -> 201, заголовок Location."""
    mock_box_repo, mock_contract_repo = setup_services

    available_box = StorageBox(
        id="box-1",
        warehouse_id="wh-1",
        box_number="A-10",
        volume_cbm=Decimal("10"),
        floor=1,
        monthly_rate=Decimal("3000.0"),
        status="available",
    )
    mock_box_repo.get_by_id.return_value = available_box

    def fake_contract_create(c):
        c.id = "c1c2c3c4-0000-0000-0000-000000000001"
        return c

    mock_contract_repo.create.side_effect = fake_contract_create

    payload = {
        "tenant_id": "user-1",
        "box_id": "box-1",
        "start_date": "2026-12-01",
        "end_date": "2027-06-01",
    }
    resp = client.post("/api/v1/contracts", json=payload)
    assert resp.status_code == 201
    assert "Location" in resp.headers
    assert resp.headers["Location"] == f"/api/v1/contracts/{resp.json()['id']}"
    assert resp.json()["status"] == "active"


def test_p6_create_contract_past_date_400(client, setup_services):
    """П6: Нарушение бизнес-правила (бронирование в прошлом) -> 400 Bad Request."""
    payload = {
        "tenant_id": "user-1",
        "box_id": "box-1",
        "start_date": "2026-11-10",  # До 20 ноября 2026!
        "end_date": "2026-12-10",
    }
    resp = client.post("/api/v1/contracts", json=payload)
    assert resp.status_code == 400
    assert resp.json()["error"] == "invalid input"


def test_p7_create_contract_busy_box_409(client, setup_services):
    """П7: Конфликт (бронирование уже занятого бокса) -> 409 Conflict."""
    mock_box_repo, _ = setup_services
    busy_box = StorageBox(
        id="box-busy",
        warehouse_id="wh-1",
        box_number="A-10",
        volume_cbm=Decimal("10"),
        floor=1,
        monthly_rate=Decimal("3000.0"),
        status="occupied",
    )
    mock_box_repo.get_by_id.return_value = busy_box

    payload = {
        "tenant_id": "user-1",
        "box_id": "box-busy",
        "start_date": "2026-12-01",
        "end_date": "2027-01-01",
    }
    resp = client.post("/api/v1/contracts", json=payload)
    assert resp.status_code == 409
    assert resp.json()["error"] == "conflict"


def test_p8_cancel_contract_and_repeat_200_then_409(client, setup_services):
    """П8: Операция изменения состояния (200), затем ее повтор (409 Conflict)."""
    _, mock_contract_repo = setup_services

    contract = RentContract(
        id="c-123",
        contract_number="DOG-1",
        tenant_id="u-1",
        box_id="b-1",
        start_date=date(2026, 12, 1),
        end_date=date(2027, 1, 1),
        monthly_price=Decimal("3000"),
        status="active",
    )
    mock_contract_repo.get_by_id.return_value = contract

    # Первый вызов: успешная отмена (200)
    resp1 = client.post("/api/v1/contracts/c-123/cancel")
    assert resp1.status_code == 200
    assert resp1.json()["status"] == "cancelled"

    # Второй вызов: повторная отмена того же договора -> 409 Conflict
    resp2 = client.post("/api/v1/contracts/c-123/cancel")
    assert resp2.status_code == 409
    assert resp2.json()["error"] == "conflict"


def test_p9_delete_box_204(client, setup_services):
    """П9: Удаление ресурса первой сущности -> 204 No Content, пустое тело."""
    resp = client.delete("/api/v1/boxes/b-123")
    assert resp.status_code == 204
    assert resp.text == ""
