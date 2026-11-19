"""
DTO (Data Transfer Objects) для запросов и ответов API (internal/controller/dto.py).
Изолируют внутренние доменные модели от внешнего контракта HTTP API (Т5).
"""
from datetime import datetime, date
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field
from internal.domain import StorageBox, RentContract


# ==============================================================================
# DTO для StorageBox (Складской бокс)
# ==============================================================================

class BoxCreateRequest(BaseModel):
    """Тело запроса на создание складского бокса."""
    warehouse_id: str = Field(..., description="ID склада, которому принадлежит бокс", example="a1b2c3d4-0000-0000-0000-000000000001")
    box_number: str = Field(..., min_length=1, max_length=50, description="Номер ячейки на складе", example="A-101")
    volume_cbm: Decimal = Field(..., gt=0, description="Объем бокса в кубических метрах", example=12.50)
    floor: int = Field(..., ge=0, description="Этаж размещения", example=1)
    monthly_rate: Decimal = Field(..., ge=0, description="Стоимость аренды в руб/мес", example=4500.00)
    status: str = Field(default="available", description="Статус доступности ячейки", example="available")


class BoxUpdateRequest(BaseModel):
    """Тело запроса на полное обновление параметров бокса (PUT)."""
    box_number: str = Field(..., min_length=1, max_length=50, description="Номер ячейки на складе", example="A-101")
    volume_cbm: Decimal = Field(..., gt=0, description="Объем бокса в кубических метрах", example=14.00)
    floor: int = Field(..., ge=0, description="Этаж размещения", example=1)
    monthly_rate: Decimal = Field(..., ge=0, description="Стоимость аренды в руб/мес", example=4900.00)
    status: str = Field(default="available", description="Статус доступности", example="available")


class BoxResponse(BaseModel):
    """Схема ответа с данными складского бокса."""
    id: str
    warehouse_id: str
    box_number: str
    volume_cbm: float
    floor: int
    monthly_rate: float
    status: str
    created_at: Optional[datetime] = None

    @classmethod
    def from_domain(cls, box: StorageBox) -> "BoxResponse":
        return cls(
            id=str(box.id),
            warehouse_id=str(box.warehouse_id),
            box_number=box.box_number,
            volume_cbm=float(box.volume_cbm),
            floor=box.floor,
            monthly_rate=float(box.monthly_rate),
            status=box.status,
            created_at=box.created_at,
        )


# ==============================================================================
# DTO для RentContract (Договор аренды / Бронирование)
# ==============================================================================

class ContractCreateRequest(BaseModel):
    """Тело запроса на оформление договора аренды / бронирования ячейки."""
    tenant_id: str = Field(..., description="ID пользователя-арендатора", example="u1b2c3d4-0000-0000-0000-000000000001")
    box_id: str = Field(..., description="ID бронируемого складского бокса", example="b1b2c3d4-0000-0000-0000-000000000001")
    start_date: date = Field(..., description="Дата начала срока аренды (ГГГГ-ММ-ДД)", example="2026-12-01")
    end_date: date = Field(..., description="Дата окончания срока аренды (ГГГГ-ММ-ДД)", example="2027-06-01")


class ContractResponse(BaseModel):
    """Схема ответа с данными договора аренды."""
    id: str
    contract_number: str
    tenant_id: str
    box_id: str
    start_date: date
    end_date: date
    monthly_price: float
    status: str
    created_at: Optional[datetime] = None

    @classmethod
    def from_domain(cls, c: RentContract) -> "ContractResponse":
        return cls(
            id=str(c.id),
            contract_number=c.contract_number,
            tenant_id=str(c.tenant_id),
            box_id=str(c.box_id),
            start_date=c.start_date,
            end_date=c.end_date,
            monthly_price=float(c.monthly_price),
            status=c.status,
            created_at=c.created_at,
        )


# ==============================================================================
# Общая схема ошибки API
# ==============================================================================

class ErrorResponse(BaseModel):
    """Стандартный формат ответа при возникновении ошибок."""
    error: str
    detail: Optional[str] = None
