"""
Доменные сущности (internal/domain/models.py).
Отражают ключевые сущности предметной области SelfStorage Hub.
Денежные и точные числовые поля представлены типом Decimal.
Конфиденциальные поля (password_hash) защищены от сериализации в JSON.
"""
from dataclasses import dataclass, field, asdict
from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID


@dataclass
class User:
    """Сущность пользователя системы (Арендатор, Арендодатель, Администратор)."""
    email: str
    password_hash: str = field(repr=False)  # Скрыто в repr и исключается при сериализации
    full_name: str
    phone: str
    role: str = "client"
    id: Optional[str] = None
    created_at: Optional[datetime] = None

    def to_dict(self, include_sensitive: bool = False) -> dict:
        """Сериализация в словарь без конфиденциальных полей по умолчанию."""
        d = asdict(self)
        if not include_sensitive:
            d.pop("password_hash", None)
        return d


@dataclass
class Warehouse:
    """Сущность складского комплекса (принадлежит арендодателю)."""
    owner_id: str
    name: str
    address: str
    working_hours: str = "08:00 - 22:00"
    is_active: bool = True
    id: Optional[str] = None
    created_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class StorageBox:
    """Сущность индивидуальной складской ячейки (бокса)."""
    warehouse_id: str
    box_number: str
    volume_cbm: Decimal
    floor: int
    monthly_rate: Decimal
    status: str = "available"
    id: Optional[str] = None
    created_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        # Преобразуем Decimal в float/str для безопасной сериализации при необходимости
        d["volume_cbm"] = str(self.volume_cbm)
        d["monthly_rate"] = str(self.monthly_rate)
        return d
