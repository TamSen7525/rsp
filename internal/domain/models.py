"""
Доменные сущности (internal/domain/models.py).
Отражают ключевые сущности предметной области SelfStorage Hub.
Денежные и точные числовые поля представлены типом Decimal.
Конфиденциальные поля (password_hash) защищены от сериализации в JSON.
"""
from dataclasses import dataclass, field, asdict
from datetime import datetime, date
from decimal import Decimal
from typing import Optional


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
    status: str = "available"  # 'available', 'reserved', 'occupied', 'maintenance'
    id: Optional[str] = None
    created_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["volume_cbm"] = str(self.volume_cbm)
        d["monthly_rate"] = str(self.monthly_rate)
        return d


@dataclass
class RentContract:
    """Сущность договора аренды / бронирования ячейки (ЛР №7)."""
    contract_number: str
    tenant_id: str
    box_id: str
    start_date: date
    end_date: date
    monthly_price: Decimal
    status: str = "active"  # 'payment_pending', 'active', 'completed', 'cancelled'
    id: Optional[str] = None
    created_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["monthly_price"] = str(self.monthly_price)
        d["start_date"] = self.start_date.isoformat()
        d["end_date"] = self.end_date.isoformat()
        return d
