"""
Интеграционные тесты слоя доступа к данным (Repository Layer).
Проверяют работу репозиториев с реальной СУБД PostgreSQL:
1. Создание и чтение записи (заполнение ID и created_at СУБД).
2. Чтение несуществующей записи (ErrNotFound).
3. Повторная вставка уникального значения (ErrAlreadyExists).
4. Постраничная выборка (List) с ограничением limit.
5. Удаление записи (Delete) и последующая проверка (ErrNotFound).
6. Защита от SQL-инъекции в GetByEmail (ErrNotFound).
7. Дополнительно: транзакционная операция с блокировкой SELECT ... FOR UPDATE.
"""
import os
import time
import pytest
import asyncpg
from decimal import Decimal
from typing import AsyncGenerator

from internal.config import get_settings
from internal.domain import (
    User,
    Warehouse,
    StorageBox,
    ErrNotFound,
    ErrAlreadyExists,
    ErrConflict,
    ErrInvalidInput,
)
from internal.repository.postgres import (
    PostgresUserRepository,
    PostgresWarehouseRepository,
    PostgresStorageBoxRepository,
    with_tx,
)

# Маркировка всех тестов как асинхронных
pytestmark = pytest.mark.asyncio


def get_test_dsn() -> str:
    """Получение строки подключения к тестовой БД."""
    if "TEST_DATABASE_URL" in os.environ:
        return os.environ["TEST_DATABASE_URL"]
    settings = get_settings()
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_HOST_PORT", str(settings.DB_PORT))
    return f"postgres://{settings.DB_USER}:{settings.DB_PASSWORD}@{host}:{port}/{settings.DB_NAME}?sslmode=disable"


@pytest.fixture(scope="session")
async def db_pool() -> AsyncGenerator[asyncpg.Pool, None]:
    """Фикстура подключения пула соединений к PostgreSQL."""
    dsn = get_test_dsn()
    try:
        pool = await asyncpg.create_pool(
            dsn,
            min_size=2,
            max_size=5,
            command_timeout=10.0,
        )
    except Exception as e:
        pytest.skip(f"Тестовая СУБД PostgreSQL недоступна ({dsn}): {e}")
        return

    # Проверяем реальное соединение
    try:
        async with pool.acquire() as conn:
            await conn.execute("SELECT 1;")
    except Exception as e:
        await pool.close()
        pytest.skip(f"Не удалось выполнить проверку связи с PostgreSQL: {e}")
        return

    yield pool
    await pool.close()


def uniq(prefix: str) -> str:
    """Генерация уникального идентификатора для изоляции данных в тестах."""
    return f"{prefix}_{int(time.time() * 1000000)}"


async def test_create_and_get_warehouse(db_pool: asyncpg.Pool):
    """Сценарий 1: Создание и чтение записи (ID и created_at заполняются СУБД)."""
    user_repo = PostgresUserRepository(db_pool)
    wh_repo = PostgresWarehouseRepository(db_pool)

    # 1. Создаем пользователя-арендодателя
    user = User(
        email=f"{uniq('landlord')}@example.com",
        password_hash="secret_hash_123",
        full_name="Иван Тестовый",
        phone="+79990001122",
        role="landlord",
    )
    user = await user_repo.create(user)
    assert user.id is not None
    assert user.created_at is not None

    # 2. Создаем склад для этого пользователя
    wh = Warehouse(
        owner_id=user.id,
        name=uniq("Склад Север"),
        address="г. Москва, Северный проезд, д. 10",
        working_hours="09:00 - 21:00",
        is_active=True,
    )
    wh = await wh_repo.create(wh)
    assert wh.id is not None
    assert wh.created_at is not None

    # 3. Читаем созданную запись
    fetched = await wh_repo.get_by_id(wh.id)
    assert fetched.id == wh.id
    assert fetched.name == wh.name
    assert fetched.owner_id == user.id
    assert fetched.address == wh.address

    # Очистка
    await wh_repo.delete(wh.id)
    await user_repo.delete(user.id)


async def test_get_non_existent_record_raises_not_found(db_pool: asyncpg.Pool):
    """Сценарий 2: Чтение несуществующей записи возвращает ErrNotFound."""
    user_repo = PostgresUserRepository(db_pool)
    random_uuid = "00000000-0000-0000-0000-000000000000"

    with pytest.raises(ErrNotFound):
        await user_repo.get_by_id(random_uuid)


async def test_duplicate_unique_record_raises_already_exists(db_pool: asyncpg.Pool):
    """Сценарий 3: Повторное создание записи с тем же уникальным значением возвращает ErrAlreadyExists."""
    user_repo = PostgresUserRepository(db_pool)
    duplicate_email = f"{uniq('dup_user')}@example.com"

    first_user = User(
        email=duplicate_email,
        password_hash="hash_1",
        full_name="Первый",
        phone="+79991112233",
        role="client",
    )
    await user_repo.create(first_user)

    second_user = User(
        email=duplicate_email,  # Тот же самый email!
        password_hash="hash_2",
        full_name="Второй",
        phone="+79994445566",
        role="client",
    )

    with pytest.raises(ErrAlreadyExists):
        await user_repo.create(second_user)

    # Очистка
    await user_repo.delete(first_user.id)


async def test_pagination_limit(db_pool: asyncpg.Pool):
    """Сценарий 4: Постраничная выборка возвращает не больше limit записей."""
    user_repo = PostgresUserRepository(db_pool)
    created_ids = []

    # Создаем 3 тестовых пользователей
    for i in range(3):
        u = User(
            email=f"{uniq(f'page_user_{i}')}@example.com",
            password_hash="hash",
            full_name=f"User {i}",
            phone="+79990000000",
            role="client",
        )
        u = await user_repo.create(u)
        created_ids.append(u.id)

    # Запрашиваем ровно 2 записи
    items = await user_repo.list(limit=2, offset=0)
    assert len(items) <= 2

    # Очистка
    for uid in created_ids:
        await user_repo.delete(uid)


async def test_delete_and_subsequent_read(db_pool: asyncpg.Pool):
    """Сценарий 5: Удаление записи и последующее чтение возвращает ErrNotFound."""
    user_repo = PostgresUserRepository(db_pool)

    user = User(
        email=f"{uniq('to_delete')}@example.com",
        password_hash="hash",
        full_name="Удаляемый",
        phone="+79998887766",
        role="client",
    )
    user = await user_repo.create(user)

    # Удаляем
    await user_repo.delete(user.id)

    # Проверяем, что больше не существует
    with pytest.raises(ErrNotFound):
        await user_repo.get_by_id(user.id)


async def test_sql_injection_defense(db_pool: asyncpg.Pool):
    """Сценарий 6: Попытка SQL-инъекции в GetByEmail возвращает ErrNotFound и не раскрывает данные."""
    user_repo = PostgresUserRepository(db_pool)

    # Создаем хотя бы одного реального пользователя
    real_user = User(
        email=f"{uniq('target')}@example.com",
        password_hash="secret_pwd",
        full_name="Целевой Пользователь",
        phone="+79993332211",
        role="client",
    )
    real_user = await user_repo.create(real_user)

    # Атакующий пытается передать классический пейлоад SQL-инъекции
    sql_injection_payload = "' OR '1'='1"

    with pytest.raises(ErrNotFound):
        # Параметризованный запрос ищет строковый литерал "' OR '1'='1" и не выполняет инъекцию
        await user_repo.get_by_email(sql_injection_payload)

    # Очистка
    await user_repo.delete(real_user.id)


async def test_update_and_check_constraints(db_pool: asyncpg.Pool):
    """Сценарий 7: Проверка Update и ограничений CHECK (ErrInvalidInput)."""
    user_repo = PostgresUserRepository(db_pool)
    wh_repo = PostgresWarehouseRepository(db_pool)
    box_repo = PostgresStorageBoxRepository(db_pool)

    # Создаем владельца и склад
    owner = await user_repo.create(User(
        email=f"{uniq('owner')}@example.com",
        password_hash="pwd",
        full_name="Владелец",
        phone="+79991112244",
        role="landlord",
    ))
    wh = await wh_repo.create(Warehouse(
        owner_id=owner.id,
        name=uniq("Склад Боксов"),
        address="ул. Складская, 5",
    ))

    # Создаем бокс
    box = StorageBox(
        warehouse_id=wh.id,
        box_number="A-101",
        volume_cbm=Decimal("12.50"),
        floor=1,
        monthly_rate=Decimal("4500.00"),
        status="available",
    )
    box = await box_repo.create(box)

    # Обновляем параметры бокса
    box.monthly_rate = Decimal("4900.00")
    box.status = "reserved"
    updated = await box_repo.update(box)
    assert updated.monthly_rate == Decimal("4900.00")
    assert updated.status == "reserved"

    # Попытка нарушить CHECK: отрицательная ставка monthly_rate < 0
    box.monthly_rate = Decimal("-100.00")
    with pytest.raises(ErrInvalidInput):
        await box_repo.update(box)

    # Очистка
    await box_repo.delete(box.id)
    await wh_repo.delete(wh.id)
    await user_repo.delete(owner.id)


async def test_transactional_pessimistic_lock(db_pool: asyncpg.Pool):
    """Сценарий 8 (Повышенная сложность): Транзакция с SELECT ... FOR UPDATE."""
    user_repo = PostgresUserRepository(db_pool)
    wh_repo = PostgresWarehouseRepository(db_pool)
    box_repo = PostgresStorageBoxRepository(db_pool)

    owner = await user_repo.create(User(
        email=f"{uniq('tx_owner')}@example.com",
        password_hash="pwd",
        full_name="Владелец ТХ",
        phone="+79998881100",
        role="landlord",
    ))
    wh = await wh_repo.create(Warehouse(
        owner_id=owner.id,
        name=uniq("Склад ТХ"),
        address="ул. Транзакционная, 1",
    ))
    box = await box_repo.create(StorageBox(
        warehouse_id=wh.id,
        box_number="TX-999",
        volume_cbm=Decimal("10.00"),
        floor=2,
        monthly_rate=Decimal("3000.00"),
        status="available",
    ))

    # Выполняем транзакционную операцию бронирования с блокировкой
    async def book_box_tx(conn: asyncpg.Connection):
        tx_box_repo = PostgresStorageBoxRepository(conn)
        locked_box = await tx_box_repo.get_by_id_for_update(box.id)
        if locked_box.status != "available":
            raise ErrConflict("Ячейка уже занята другим клиентом")
        locked_box.status = "occupied"
        return await tx_box_repo.update(locked_box)

    booked = await with_tx(db_pool, book_box_tx)
    assert booked.status == "occupied"

    # Очистка
    await box_repo.delete(box.id)
    await wh_repo.delete(wh.id)
    await user_repo.delete(owner.id)
