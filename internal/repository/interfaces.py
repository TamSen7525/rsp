"""
Абстрактные интерфейсы репозиториев (internal/repository/interfaces.py).
Определяют контракт взаимодействия сервисного слоя с хранилищем данных (D в SOLID).
"""
from typing import Protocol, List, Optional
from internal.domain import User, Warehouse, StorageBox, RentContract


class UserRepository(Protocol):
    """Интерфейс репозитория пользователей."""

    async def create(self, user: User) -> User:
        """Создание пользователя с возвратом сгенерированных ID и created_at."""
        ...

    async def get_by_id(self, user_id: str) -> User:
        """Поиск пользователя по идентификатору."""
        ...

    async def get_by_email(self, email: str) -> User:
        """Поиск пользователя по уникальному email."""
        ...

    async def list(self, limit: int = 20, offset: int = 0) -> List[User]:
        """Постраничная выборка пользователей с ограничением limit."""
        ...

    async def delete(self, user_id: str) -> None:
        """Удаление пользователя по идентификатору."""
        ...


class WarehouseRepository(Protocol):
    """Интерфейс репозитория складских комплексов."""

    async def create(self, warehouse: Warehouse) -> Warehouse:
        """Создание склада с возвратом сгенерированных ID и created_at."""
        ...

    async def get_by_id(self, warehouse_id: str) -> Warehouse:
        """Поиск склада по идентификатору."""
        ...

    async def list(self, limit: int = 20, offset: int = 0) -> List[Warehouse]:
        """Постраничная выборка складов."""
        ...

    async def update(self, warehouse: Warehouse) -> Warehouse:
        """Обновление информации о складе."""
        ...

    async def delete(self, warehouse_id: str) -> None:
        """Удаление склада по идентификатору."""
        ...


class StorageBoxRepository(Protocol):
    """Интерфейс репозитория индивидуальных складских боксов."""

    async def create(self, box: StorageBox) -> StorageBox:
        """Создание бокса с возвратом сгенерированных ID и created_at."""
        ...

    async def get_by_id(self, box_id: str) -> StorageBox:
        """Поиск бокса по идентификатору."""
        ...

    async def list(self, limit: int = 20, offset: int = 0) -> List[StorageBox]:
        """Постраничная выборка боксов."""
        ...

    async def update(self, box: StorageBox) -> StorageBox:
        """Обновление параметров бокса (номер, ставка, статус и т.д.)."""
        ...

    async def delete(self, box_id: str) -> None:
        """Удаление бокса по идентификатору."""
        ...


class RentContractRepository(Protocol):
    """Интерфейс репозитория договоров аренды / бронирований (ЛР №7)."""

    async def create(self, contract: RentContract) -> RentContract:
        """Создание договора с возвратом сгенерированных ID и created_at."""
        ...

    async def get_by_id(self, contract_id: str) -> RentContract:
        """Поиск договора по идентификатору."""
        ...

    async def list(self, limit: int = 20, offset: int = 0) -> List[RentContract]:
        """Постраничная выборка договоров."""
        ...

    async def update_status(self, contract_id: str, status: str) -> None:
        """Обновление статуса договора (active -> cancelled / completed)."""
        ...

    async def delete(self, contract_id: str) -> None:
        """Удаление договора по идентификатору."""
        ...
