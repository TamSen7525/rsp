"""
Приемочные тесты HTTP API (Таблица 6, П1–П9, ЛР №8).
Проверяют валидацию входных данных (B1-B4), единый формат ошибок (B6),
маппинг кодов (Таблица 3), Request ID во всех ответах и логах (B7), сокрытие деталей 500 ошибок (B7).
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
)
from internal.service import BoxService, ContractService


@pytest.fixture
def client():
    """Тестовый клиент FastAPI с авторизацией администратора для проверки валидации и CRUD."""
    admin_token = app_state.jwt_provider.generate_token(
        "a1b2c3d4-9999-9999-9999-000000000009",
        "admin",
    )
    return TestClient(
        app,
        raise_server_exceptions=False,
        headers={"Authorization": f"Bearer {admin_token}"},
    )


@pytest.fixture(autouse=True)
def setup_services():
    """Настройка моков для слоя сервисов в app_state с фиксированным временем."""
    mock_box_repo = AsyncMock()
    mock_contract_repo = AsyncMock()

    app_state.box_service = BoxService(box_repo=mock_box_repo)
    app_state.contract_service = ContractService(
        contract_repo=mock_contract_repo,
        box_repo=mock_box_repo,
        clock=lambda: date(2026, 11, 20),
    )
    return mock_box_repo, mock_contract_repo


# ==============================================================================
# Успешные сценарии CRUD с проверкой заголовка X-Request-ID
# ==============================================================================

def test_success_create_box_201_location_and_request_id(client, setup_services):
    """Успешное создание бокса -> 201 Created, Location, X-Request-ID."""
    mock_box_repo, _ = setup_services

    def fake_create(box):
        box.id = "b1b2c3d4-1111-2222-3333-444455556666"
        return box

    mock_box_repo.create.side_effect = fake_create

    payload = {
        "warehouse_id": "a1b2c3d4-0000-0000-0000-000000000001",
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
    assert "X-Request-ID" in resp.headers
    assert len(resp.headers["X-Request-ID"]) > 0
    assert resp.json()["box_number"] == "A-101"


def test_success_list_boxes(client, setup_services):
    """Успешное чтение списка боксов с пагинацией -> 200 OK, X-Request-ID."""
    mock_box_repo, _ = setup_services
    mock_box_repo.list.return_value = [
        StorageBox(id="b1", warehouse_id="w1", box_number="1", volume_cbm=Decimal("5"), floor=1, monthly_rate=Decimal("1000")),
        StorageBox(id="b2", warehouse_id="w1", box_number="2", volume_cbm=Decimal("5"), floor=1, monthly_rate=Decimal("1000")),
    ]

    resp = client.get("/api/v1/boxes?limit=2&offset=0")
    assert resp.status_code == 200
    assert len(resp.json()) == 2
    assert "X-Request-ID" in resp.headers


def test_success_update_box(client, setup_services):
    """Успешное обновление бокса (PUT) -> 200 OK."""
    mock_box_repo, _ = setup_services
    existing = StorageBox(
        id="00000000-0000-0000-0000-000000000123",
        warehouse_id="a1b2c3d4-0000-0000-0000-000000000001",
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
    resp = client.put("/api/v1/boxes/00000000-0000-0000-0000-000000000123", json=payload)
    assert resp.status_code == 200
    assert resp.json()["box_number"] == "A-101-MOD"
    assert resp.json()["monthly_rate"] == 5500.0
    assert "X-Request-ID" in resp.headers


def test_success_delete_box(client, setup_services):
    """Успешное удаление бокса -> 204 No Content без тела."""
    resp = client.delete("/api/v1/boxes/00000000-0000-0000-0000-000000000123")
    assert resp.status_code == 204
    assert resp.text == ""
    assert "X-Request-ID" in resp.headers


# ==============================================================================
# Приемочные проверки (Таблица 6, П1–П9, ЛР №8)
# ==============================================================================

def test_p1_create_box_multiple_invalid_fields(client):
    """П1: Создание ресурса с несколькими ошибочными полями -> 400, VALIDATION_ERROR, в details все поля."""
    payload = {
        "warehouse_id": "a1b2c3d4-0000-0000-0000-000000000001",
        "box_number": "",         # Пустая строка (нарушение min_length=1)
        "volume_cbm": -10.0,      # Нарушение gt=0
        "floor": -1,              # Нарушение ge=0
        "monthly_rate": -500.0,   # Нарушение ge=0
        "status": "unknown_val",  # Нарушение pattern
    }
    resp = client.post("/api/v1/boxes", json=payload)
    assert resp.status_code == 400

    data = resp.json()
    assert "error" in data
    err = data["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert err["message"] == "request validation failed"
    assert "details" in err
    assert "requestId" in err
    assert "timestamp" in err
    assert err["requestId"] == resp.headers.get("X-Request-ID")

    # Проверяем, что в details присутствуют все ошибочные поля
    failed_fields = {d["field"] for d in err["details"]}
    assert "box_number" in failed_fields
    assert "volume_cbm" in failed_fields
    assert "floor" in failed_fields
    assert "monthly_rate" in failed_fields
    assert "status" in failed_fields


def test_p2_contract_cross_field_dates_validation(client):
    """П2: Нарушение связи двух полей (end_date раньше start_date) -> 400, VALIDATION_ERROR."""
    payload = {
        "tenant_id": "a1b2c3d4-0000-0000-0000-000000000001",
        "box_id": "b1b2c3d4-0000-0000-0000-000000000001",
        "start_date": "2026-12-10",
        "end_date": "2026-12-05",  # Окончание раньше начала!
    }
    resp = client.post("/api/v1/contracts", json=payload)
    assert resp.status_code == 400

    err = resp.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert err["requestId"] == resp.headers.get("X-Request-ID")
    assert any("end_date must be later than start_date" in d["issue"] for d in err.get("details", []))
    assert any(d["field"] == "end_date" for d in err.get("details", []))


def test_p3_unknown_field_in_json_forbidden(client):
    """П3: Неизвестное поле в теле (role: admin) -> 400, MALFORMED_JSON (B4)."""
    payload = {
        "warehouse_id": "a1b2c3d4-0000-0000-0000-000000000001",
        "box_number": "A-101",
        "volume_cbm": 12.5,
        "floor": 1,
        "monthly_rate": 4500.0,
        "status": "available",
        "role": "admin",  # Лишнее запрещенное поле (extra="forbid")
    }
    resp = client.post("/api/v1/boxes", json=payload)
    assert resp.status_code == 400

    err = resp.json()["error"]
    assert err["code"] == "MALFORMED_JSON"
    assert err["requestId"] == resp.headers.get("X-Request-ID")
    assert any(d["field"] == "role" for d in err.get("details", []))


def test_p4_syntax_invalid_json_body(client):
    """П4: Синтаксически неверный JSON -> 400, MALFORMED_JSON."""
    raw_broken_json = '{"box_number":'
    resp = client.post(
        "/api/v1/boxes",
        content=raw_broken_json,
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 400

    err = resp.json()["error"]
    assert err["code"] == "MALFORMED_JSON"
    assert err["requestId"] == resp.headers.get("X-Request-ID")


def test_p5_list_boxes_limit_out_of_range(client):
    """П5: GET списка с limit=1000 -> 400, VALIDATION_ERROR, поле limit (B3)."""
    resp = client.get("/api/v1/boxes?limit=1000")
    assert resp.status_code == 400

    err = resp.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert err["requestId"] == resp.headers.get("X-Request-ID")
    assert any(d["field"] == "limit" for d in err.get("details", []))


def test_p6_get_box_invalid_uuid_path(client):
    """П6: GET ресурса с id=abc (невалидный UUID пути) -> 400, VALIDATION_ERROR, поле id (B3)."""
    resp = client.get("/api/v1/boxes/abc")
    assert resp.status_code == 400

    err = resp.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert err["requestId"] == resp.headers.get("X-Request-ID")
    assert any(d["field"] == "id" for d in err.get("details", []))


def test_p7_business_rule_violation_service_layer(client, setup_services):
    """П7: Нарушение бизнес-правила из сервиса (бронирование в прошлом) -> 400, INVALID_INPUT."""
    payload = {
        "tenant_id": "a1b2c3d4-0000-0000-0000-000000000001",
        "box_id": "b1b2c3d4-0000-0000-0000-000000000001",
        "start_date": "2026-11-10",  # До фиксированного clock 2026-11-20
        "end_date": "2026-12-10",
    }
    resp = client.post("/api/v1/contracts", json=payload)
    assert resp.status_code == 400

    err = resp.json()["error"]
    assert err["code"] == "INVALID_INPUT"
    assert err["requestId"] == resp.headers.get("X-Request-ID")


def test_p8_resource_not_found(client, setup_services):
    """П8: Запрос несуществующего ресурса -> 404, NOT_FOUND."""
    mock_box_repo, _ = setup_services
    mock_box_repo.get_by_id.side_effect = ErrNotFound("Бокс не найден")

    resp = client.get("/api/v1/boxes/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404

    err = resp.json()["error"]
    assert err["code"] == "NOT_FOUND"
    assert err["requestId"] == resp.headers.get("X-Request-ID")


def test_p9_unhandled_server_error_hidden_details(client, setup_services):
    """П9: Сбой сервера / БД -> 500, INTERNAL_ERROR, общее сообщение без раскрытия внутренних деталей (B7)."""
    mock_box_repo, _ = setup_services
    # Симулируем непредвиденную ошибку базы данных (например, упала связь с PostgreSQL)
    mock_box_repo.get_by_id.side_effect = RuntimeError("FATAL: connection to server on socket failed")

    resp = client.get("/api/v1/boxes/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 500

    err = resp.json()["error"]
    assert err["code"] == "INTERNAL_ERROR"
    assert err["message"] == "internal server error"
    # Проверяем строгое требование безопасности B7: технические подробности исключения скрыты от клиента
    assert "FATAL" not in resp.text
    assert "socket" not in resp.text
    assert "RuntimeError" not in resp.text
    assert err["requestId"] == resp.headers.get("X-Request-ID")


# ==============================================================================
# Дополнительные проверки: Conflict (409) и передача своего X-Request-ID
# ==============================================================================

def test_conflict_busy_box_409(client, setup_services):
    """Конфликт состояния (попытка аренды уже занятого бокса) -> 409, CONFLICT."""
    mock_box_repo, _ = setup_services
    busy_box = StorageBox(
        id="b1b2c3d4-0000-0000-0000-000000000001",
        warehouse_id="a1b2c3d4-0000-0000-0000-000000000001",
        box_number="A-10",
        volume_cbm=Decimal("10"),
        floor=1,
        monthly_rate=Decimal("3000.0"),
        status="occupied",
    )
    mock_box_repo.get_by_id.return_value = busy_box

    payload = {
        "tenant_id": "a1b2c3d4-0000-0000-0000-000000000001",
        "box_id": "b1b2c3d4-0000-0000-0000-000000000001",
        "start_date": "2026-12-01",
        "end_date": "2027-01-01",
    }
    resp = client.post("/api/v1/contracts", json=payload)
    assert resp.status_code == 409

    err = resp.json()["error"]
    assert err["code"] == "CONFLICT"
    assert err["requestId"] == resp.headers.get("X-Request-ID")


def test_cancel_contract_repeat_conflict_409(client, setup_services):
    """Повторная отмена договора -> 409 CONFLICT."""
    _, mock_contract_repo = setup_services

    contract = RentContract(
        id="c1c2c3c4-0000-0000-0000-000000000001",
        contract_number="DOG-1",
        tenant_id="u1b2c3d4-0000-0000-0000-000000000001",
        box_id="b1b2c3d4-0000-0000-0000-000000000001",
        start_date=date(2026, 12, 1),
        end_date=date(2027, 1, 1),
        monthly_price=Decimal("3000"),
        status="active",
    )
    mock_contract_repo.get_by_id.return_value = contract

    resp1 = client.post(f"/api/v1/contracts/{contract.id}/cancel")
    assert resp1.status_code == 200
    assert resp1.json()["status"] == "cancelled"

    # Повторная отмена
    resp2 = client.post(f"/api/v1/contracts/{contract.id}/cancel")
    assert resp2.status_code == 409
    assert resp2.json()["error"]["code"] == "CONFLICT"


def test_custom_client_request_id_preserved(client):
    """Если клиент передает свой X-Request-ID, сервер обязан его сохранить и вернуть."""
    custom_id = "custom-client-trace-id-12345"
    resp = client.get("/api/v1/boxes/abc", headers={"X-Request-ID": custom_id})
    assert resp.status_code == 400
    assert resp.headers.get("X-Request-ID") == custom_id
    assert resp.json()["error"]["requestId"] == custom_id
