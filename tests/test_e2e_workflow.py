"""
Сквозной интеграционный (End-to-End API) тест главного бизнес-сценария и наблюдаемости (ЛР №10, Ф1, Ф2, Ф4).
Тестирует полную связку:
HTTP Controller -> RequestIdMiddleware -> AccessLogMiddleware -> JwtAuthMiddleware -> Service Layer -> InMemory Repositories.
"""
import logging
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Dict, List
from unittest.mock import AsyncMock, patch
import pytest
from fastapi.testclient import TestClient

from cmd.app.main import app, app_state
from internal.domain import User, StorageBox, RentContract, ErrNotFound
from internal.service import AuthService, BoxService, ContractService, JwtProvider


# ==============================================================================
# In-Memory репозитории для сквозного E2E тестирования без внешней СУБД
# ==============================================================================

class InMemoryUserRepo:
    def __init__(self) -> None:
        self._items: Dict[str, User] = {}

    async def create(self, user: User) -> User:
        user.id = user.id or str(uuid.uuid4())
        user.created_at = datetime.now(timezone.utc)
        self._items[user.id] = user
        return user

    async def get_by_id(self, user_id: str) -> User:
        if user_id not in self._items:
            raise ErrNotFound(f"User {user_id} not found")
        return self._items[user_id]

    async def get_by_email(self, email: str) -> User:
        for u in self._items.values():
            if u.email == email:
                return u
        raise ErrNotFound(f"User {email} not found")

    async def list(self, limit: int = 20, offset: int = 0) -> List[User]:
        return list(self._items.values())[offset:offset + limit]

    async def delete(self, user_id: str) -> None:
        self._items.pop(user_id, None)


class InMemoryBoxRepo:
    def __init__(self) -> None:
        self._items: Dict[str, StorageBox] = {}

    async def create(self, box: StorageBox) -> StorageBox:
        box.id = box.id or str(uuid.uuid4())
        box.created_at = datetime.now(timezone.utc)
        self._items[box.id] = box
        return box

    async def get_by_id(self, box_id: str) -> StorageBox:
        if box_id not in self._items:
            raise ErrNotFound(f"StorageBox {box_id} not found")
        return self._items[box_id]

    async def list(self, limit: int = 20, offset: int = 0) -> List[StorageBox]:
        return list(self._items.values())[offset:offset + limit]

    async def update(self, box: StorageBox) -> StorageBox:
        if box.id not in self._items:
            raise ErrNotFound(f"StorageBox {box.id} not found")
        self._items[box.id] = box
        return box

    async def delete(self, box_id: str) -> None:
        if box_id not in self._items:
            raise ErrNotFound(f"StorageBox {box_id} not found")
        del self._items[box_id]


class InMemoryContractRepo:
    def __init__(self) -> None:
        self._items: Dict[str, RentContract] = {}

    async def create(self, contract: RentContract) -> RentContract:
        contract.id = contract.id or str(uuid.uuid4())
        contract.created_at = datetime.now(timezone.utc)
        self._items[contract.id] = contract
        return contract

    async def get_by_id(self, contract_id: str) -> RentContract:
        if contract_id not in self._items:
            raise ErrNotFound(f"RentContract {contract_id} not found")
        return self._items[contract_id]

    async def list(self, limit: int = 20, offset: int = 0) -> List[RentContract]:
        return list(self._items.values())[offset:offset + limit]

    async def update_status(self, contract_id: str, status: str) -> None:
        if contract_id not in self._items:
            raise ErrNotFound(f"RentContract {contract_id} not found")
        self._items[contract_id].status = status

    async def delete(self, contract_id: str) -> None:
        self._items.pop(contract_id, None)


@pytest.fixture
def e2e_env():
    user_repo = InMemoryUserRepo()
    box_repo = InMemoryBoxRepo()
    contract_repo = InMemoryContractRepo()
    jwt_provider = JwtProvider(
        secret="e2e-integration-test-secret-key-32-bytes",
        algorithm="HS256",
        ttl_seconds=3600,
    )

    app_state.jwt_provider = jwt_provider
    app_state.auth_service = AuthService(user_repo=user_repo, jwt_provider=jwt_provider)
    app_state.box_service = BoxService(box_repo=box_repo)
    app_state.contract_service = ContractService(
        contract_repo=contract_repo,
        box_repo=box_repo,
        user_repo=user_repo,
        clock=lambda: date(2026, 11, 20),
    )

    client = TestClient(app, raise_server_exceptions=False)
    return client, jwt_provider


# ==============================================================================
# Сквозной E2E сценарий + диагностика Health Check + Access Logs (Ф1, Ф2, Ф4)
# ==============================================================================

def test_e2e_full_rental_lifecycle_and_access_logs(e2e_env, caplog):
    """
    Ф4 & Ф2: Полный сквозной сценарий через HTTP:
    Регистрация -> Вход -> Создание бокса (admin) -> Список боксов (user) ->
    Бронирование бокса (user) -> Повторное бронирование (409 CONFLICT) ->
    Отмена договора (user) -> Удаление бокса (admin) + проверка access logs без секретов.
    """
    client, jwt_provider = e2e_env
    caplog.set_level(logging.INFO, logger="selfstorage.access")

    raw_password = "SuperSecretE2EPassword!"
    admin_id = str(uuid.uuid4())
    admin_token = jwt_provider.generate_token(admin_id, "admin")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Регистрация обычного пользователя (user)
    reg_resp = client.post("/api/v1/auth/register", json={
        "email": "e2e_client@example.com",
        "password": raw_password,
        "full_name": "Петров Петр",
        "phone": "+79991112233",
    })
    assert reg_resp.status_code == 201
    user_id = reg_resp.json()["id"]

    # 2. Вход пользователя и получение JWT
    login_resp = client.post("/api/v1/auth/login", json={
        "email": "e2e_client@example.com",
        "password": raw_password,
    })
    assert login_resp.status_code == 200
    user_token = login_resp.json()["accessToken"]
    user_headers = {"Authorization": f"Bearer {user_token}"}

    # 3. Администратор создает складской бокс
    warehouse_id = str(uuid.uuid4())
    box_resp = client.post("/api/v1/boxes", json={
        "warehouse_id": warehouse_id,
        "box_number": "E2E-101",
        "volume_cbm": 15.0,
        "floor": 1,
        "monthly_rate": 5000.0,
        "status": "available",
    }, headers=admin_headers)
    assert box_resp.status_code == 201
    box_id = box_resp.json()["id"]

    # 4. Пользователь просматривает список боксов
    list_resp = client.get("/api/v1/boxes?limit=10&offset=0", headers=user_headers)
    assert list_resp.status_code == 200
    assert any(b["id"] == box_id for b in list_resp.json())

    # 5. Пользователь оформляет договор аренды на этот бокс
    contract_payload = {
        "tenant_id": user_id,
        "box_id": box_id,
        "start_date": "2026-12-01",
        "end_date": "2027-03-01",
    }
    contract_resp = client.post("/api/v1/contracts", json=contract_payload, headers=user_headers)
    assert contract_resp.status_code == 201
    contract_id = contract_resp.json()["id"]
    assert contract_resp.json()["status"] == "active"

    # 6. Пользователь читает свой договор по ID
    get_contract_resp = client.get(f"/api/v1/contracts/{contract_id}", headers=user_headers)
    assert get_contract_resp.status_code == 200
    assert get_contract_resp.json()["id"] == contract_id

    # 7. Попытка повторно арендовать уже занятый бокс -> 409 CONFLICT
    conflict_resp = client.post("/api/v1/contracts", json=contract_payload, headers=user_headers)
    assert conflict_resp.status_code == 409
    assert conflict_resp.json()["error"]["code"] == "CONFLICT"

    # 8. Пользователь отменяет договор -> бокс освобождается
    cancel_resp = client.post(f"/api/v1/contracts/{contract_id}/cancel", headers=user_headers)
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"

    # 9. Администратор удаляет бокс -> 204 No Content
    del_resp = client.delete(f"/api/v1/boxes/{box_id}", headers=admin_headers)
    assert del_resp.status_code == 204

    # 10. Проверяем структурированные access-логи (Ф2, П4)
    access_records = [r for r in caplog.records if r.name == "selfstorage.access"]
    assert len(access_records) >= 8

    full_log_text = "\n".join(r.getMessage() for r in access_records)
    # Обязательные поля в логе
    assert "requestId=" in full_log_text
    assert "method=POST path=/api/v1/contracts status=201" in full_log_text
    assert "latency_ms=" in full_log_text
    assert f"userId={user_id}" in full_log_text

    # Строгая проверка безопасности логов: пароли и JWT-токены НЕ должны попадать в логи!
    assert raw_password not in full_log_text
    assert user_token not in full_log_text
    assert admin_token not in full_log_text
    assert "Bearer" not in full_log_text


def test_health_check_up_and_down(e2e_env):
    """Ф1, П2, П3: Диагностический /api/v1/health возвращает 200 (UP) при живой БД и 503 (DOWN) при сбое."""
    client, _ = e2e_env

    # П2: БД доступна
    with patch("internal.service.health.db_pool.ping", new=AsyncMock(return_value=True)):
        resp_up = client.get("/api/v1/health")
        assert resp_up.status_code == 200
        body_up = resp_up.json()
        assert body_up["status"] == "UP"
        assert body_up["db"] == "UP"

    # П3: БД остановлена / недоступна
    with patch("internal.service.health.db_pool.ping", new=AsyncMock(return_value=False)):
        resp_down = client.get("/api/v1/health")
        assert resp_down.status_code == 503
        body_down = resp_down.json()
        assert body_down["status"] == "DOWN"
        assert body_down["db"] == "DOWN"
