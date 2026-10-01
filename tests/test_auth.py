"""
Тесты аутентификации, JWT, ролевого доступа (RBAC) и владения ресурсами (ЛР №9, А8, П1–П9).
Выполняются без подключения к реальной БД с использованием заглушек.
"""
import pytest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import AsyncMock
import jwt
from fastapi.testclient import TestClient

from cmd.app.main import app, app_state
from internal.domain import User, StorageBox, RentContract, ErrNotFound
from internal.service import AuthService, BoxService, ContractService, JwtProvider


USER_ID = "a1b2c3d4-1111-1111-1111-000000000001"
OTHER_USER_ID = "a1b2c3d4-2222-2222-2222-000000000002"
ADMIN_ID = "a1b2c3d4-9999-9999-9999-000000000009"
BOX_ID = "b1b2c3d4-0000-0000-0000-000000000001"
CONTRACT_ID = "c1c2c3c4-0000-0000-0000-000000000001"


@pytest.fixture
def client():
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def setup_auth_and_services():
    """Инициализация моков и провайдера JWT перед каждым тестом."""
    mock_user_repo = AsyncMock()
    mock_box_repo = AsyncMock()
    mock_contract_repo = AsyncMock()

    jwt_provider = JwtProvider(
        secret="test-secret-key-for-unit-tests-min-32-bytes",
        algorithm="HS256",
        ttl_seconds=3600,
    )
    app_state.jwt_provider = jwt_provider
    app_state.auth_service = AuthService(user_repo=mock_user_repo, jwt_provider=jwt_provider)
    app_state.box_service = BoxService(box_repo=mock_box_repo)
    app_state.contract_service = ContractService(
        contract_repo=mock_contract_repo,
        box_repo=mock_box_repo,
        clock=lambda: date(2026, 11, 20),
    )
    return mock_user_repo, mock_box_repo, mock_contract_repo, jwt_provider


def test_p1_register_user_success_no_password_leak(client, setup_auth_and_services):
    """П1: Успешная регистрация -> 201 Created, пароль хэширован, password/password_hash не возвращаются."""
    mock_user_repo, _, _, _ = setup_auth_and_services
    mock_user_repo.get_by_email.side_effect = ErrNotFound("not found")

    saved_users = []

    def fake_create(u: User) -> User:
        u.id = USER_ID
        u.created_at = datetime.now(timezone.utc)
        saved_users.append(u)
        return u

    mock_user_repo.create.side_effect = fake_create

    payload = {
        "email": "User@Example.com",
        "password": "StrongPassword123!",
        "full_name": "Иванов Иван",
        "phone": "+79990001122",
    }
    resp = client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 201
    assert "Location" in resp.headers

    body = resp.json()
    assert body["id"] == USER_ID
    assert body["email"] == "user@example.com"
    assert body["role"] == "user"
    assert "password" not in body
    assert "password_hash" not in body
    assert "StrongPassword123!" not in resp.text

    # Проверяем, что в репозиторий попал bcrypt-хэш, а не открытый пароль
    assert len(saved_users) == 1
    assert saved_users[0].password_hash != "StrongPassword123!"
    assert saved_users[0].password_hash.startswith("$2b$")


def test_p2_register_duplicate_email_409(client, setup_auth_and_services):
    """П2: Повторная регистрация с тем же email -> 409 CONFLICT."""
    mock_user_repo, _, _, _ = setup_auth_and_services
    mock_user_repo.get_by_email.return_value = User(
        id=USER_ID,
        email="user@example.com",
        password_hash="hash",
        full_name="Test",
        phone="+79990001122",
        role="user",
    )

    payload = {
        "email": "user@example.com",
        "password": "StrongPassword123!",
        "full_name": "Иванов Иван",
        "phone": "+79990001122",
    }
    resp = client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "CONFLICT"


def test_p3_login_wrong_password_401_generic_message(client, setup_auth_and_services):
    """П3: Вход с неверным паролем -> 401 UNAUTHORIZED с общим сообщением."""
    mock_user_repo, _, _, _ = setup_auth_and_services
    mock_user_repo.get_by_email.return_value = User(
        id=USER_ID,
        email="user@example.com",
        password_hash=AuthService.hash_password("CorrectPassword123!"),
        full_name="Test",
        phone="+79990001122",
        role="user",
    )

    resp = client.post("/api/v1/auth/login", json={
        "email": "user@example.com",
        "password": "WrongPassword!",
    })
    assert resp.status_code == 401
    err = resp.json()["error"]
    assert err["code"] == "UNAUTHORIZED"
    assert err["message"] == "invalid email or password"


def test_p4_login_success_returns_jwt(client, setup_auth_and_services):
    """П4: Вход с корректными данными -> 200 OK, возвращен JWT с userId и role."""
    mock_user_repo, _, _, jwt_provider = setup_auth_and_services
    mock_user_repo.get_by_email.return_value = User(
        id=USER_ID,
        email="user@example.com",
        password_hash=AuthService.hash_password("CorrectPassword123!"),
        full_name="Test",
        phone="+79990001122",
        role="user",
    )

    resp = client.post("/api/v1/auth/login", json={
        "email": "user@example.com",
        "password": "CorrectPassword123!",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["tokenType"] == "Bearer"
    assert body["expiresIn"] == 3600
    assert "accessToken" in body

    claims = jwt_provider.parse_and_validate(body["accessToken"])
    assert claims.user_id == USER_ID
    assert claims.role == "user"


def test_p5_protected_endpoint_without_token_401(client):
    """П5: Обращение к защищенному эндпоинту без заголовка Authorization -> 401 UNAUTHORIZED."""
    resp = client.get("/api/v1/contracts")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "UNAUTHORIZED"
    assert "X-Request-ID" in resp.headers


def test_p6_protected_endpoint_invalid_or_expired_token_401(client, setup_auth_and_services):
    """П6: Обращение с поврежденным или просроченным токеном -> 401 UNAUTHORIZED."""
    resp1 = client.get("/api/v1/boxes", headers={"Authorization": "Bearer invalid.token.here"})
    assert resp1.status_code == 401
    assert resp1.json()["error"]["code"] == "UNAUTHORIZED"

    # Просроченный токен
    expired_payload = {
        "sub": USER_ID,
        "userId": USER_ID,
        "role": "user",
        "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
    }
    expired_token = jwt.encode(
        expired_payload,
        "test-secret-key-for-unit-tests-min-32-bytes",
        algorithm="HS256",
    )
    resp2 = client.get("/api/v1/boxes", headers={"Authorization": f"Bearer {expired_token}"})
    assert resp2.status_code == 401
    assert resp2.json()["error"]["code"] == "UNAUTHORIZED"


def test_p7_user_role_cannot_create_box_403(client, setup_auth_and_services):
    """П7: Вызов административного эндпоинта (POST /boxes) с токеном роли user -> 403 FORBIDDEN."""
    _, _, _, jwt_provider = setup_auth_and_services
    user_token = jwt_provider.generate_token(USER_ID, "user")

    payload = {
        "warehouse_id": "a1b2c3d4-0000-0000-0000-000000000001",
        "box_number": "A-101",
        "volume_cbm": 12.5,
        "floor": 1,
        "monthly_rate": 4500.0,
        "status": "available",
    }
    resp = client.post(
        "/api/v1/boxes",
        json=payload,
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "FORBIDDEN"


def test_p8_admin_role_can_create_box_201(client, setup_auth_and_services):
    """П8: Вызов административного эндпоинта (POST /boxes) с токеном роли admin -> 201 Created."""
    _, mock_box_repo, _, jwt_provider = setup_auth_and_services

    def fake_create(box: StorageBox) -> StorageBox:
        box.id = BOX_ID
        return box

    mock_box_repo.create.side_effect = fake_create
    admin_token = jwt_provider.generate_token(ADMIN_ID, "admin")

    payload = {
        "warehouse_id": "a1b2c3d4-0000-0000-0000-000000000001",
        "box_number": "A-101",
        "volume_cbm": 12.5,
        "floor": 1,
        "monthly_rate": 4500.0,
        "status": "available",
    }
    resp = client.post(
        "/api/v1/boxes",
        json=payload,
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 201
    assert resp.json()["id"] == BOX_ID


def test_p9_user_cannot_access_or_cancel_another_users_contract_403(client, setup_auth_and_services):
    """П9: Попытка пользователя user получить или отменить чужой договор -> 403 FORBIDDEN."""
    _, _, mock_contract_repo, jwt_provider = setup_auth_and_services

    # Договор принадлежит OTHER_USER_ID
    foreign_contract = RentContract(
        id=CONTRACT_ID,
        contract_number="DOG-999",
        tenant_id=OTHER_USER_ID,
        box_id=BOX_ID,
        start_date=date(2026, 12, 1),
        end_date=date(2027, 1, 1),
        monthly_price=Decimal("3000.0"),
        status="active",
    )
    mock_contract_repo.get_by_id.return_value = foreign_contract

    user_token = jwt_provider.generate_token(USER_ID, "user")
    admin_token = jwt_provider.generate_token(ADMIN_ID, "admin")

    # Чужой пользователь пытается прочитать договор -> 403 FORBIDDEN
    resp_get = client.get(
        f"/api/v1/contracts/{CONTRACT_ID}",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp_get.status_code == 403
    assert resp_get.json()["error"]["code"] == "FORBIDDEN"

    # Чужой пользователь пытается отменить договор -> 403 FORBIDDEN
    resp_cancel = client.post(
        f"/api/v1/contracts/{CONTRACT_ID}/cancel",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp_cancel.status_code == 403
    assert resp_cancel.json()["error"]["code"] == "FORBIDDEN"

    # Администратор может просмотреть чужой договор -> 200 OK
    resp_admin = client.get(
        f"/api/v1/contracts/{CONTRACT_ID}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp_admin.status_code == 200
    assert resp_admin.json()["id"] == CONTRACT_ID


def test_public_health_accessible_without_token(client):
    """Публичный эндпоинт /api/v1/health доступен без токена (А5) — не возвращает 401."""
    resp = client.get("/api/v1/health")
    assert resp.status_code in (200, 503)
    assert resp.status_code != 401
