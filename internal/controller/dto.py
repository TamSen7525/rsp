"""
DTO (Data Transfer Objects) для запросов и ответов API (internal/controller/dto.py).
Реализует строгую декларативную валидацию (ЛР8, B1), запрет неизвестных полей (B4),
проверку связи полей дат (B2) и единый формат ответа об ошибке (B6, Таблица 2).
"""
from datetime import datetime, date
from decimal import Decimal
from typing import Optional, List
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict, model_validator

from internal.domain import StorageBox, RentContract


# ==============================================================================
# Единый формат ответа об ошибке (ЛР8, Таблица 2, Таблица 3)
# ==============================================================================

class FieldIssue(BaseModel):
    """Описание ошибки валидации конкретного поля."""
    model_config = ConfigDict(extra="forbid")
    field: str = Field(..., description="Имя ошибочного поля в JSON", json_schema_extra={"example": "monthly_rate"})
    issue: str = Field(..., description="Описание сути ошибки", json_schema_extra={"example": "must be greater than or equal to 0.00"})


class ApiErrorBody(BaseModel):
    """Тело структуры ошибки."""
    model_config = ConfigDict(extra="forbid")
    code: str = Field(..., description="Машиночитаемый код ошибки (VALIDATION_ERROR, MALFORMED_JSON, ...)", json_schema_extra={"example": "VALIDATION_ERROR"})
    message: str = Field(..., description="Понятное человеку сообщение об ошибке", json_schema_extra={"example": "request validation failed"})
    details: Optional[List[FieldIssue]] = Field(default=None, description="Список ошибочных полей (при наличии)")
    requestId: str = Field(..., description="Идентификатор запроса, совпадающий с заголовком X-Request-ID", json_schema_extra={"example": "946e6624-40bc-4e56-abe0-5ddc60f16423"})
    timestamp: str = Field(..., description="Время ошибки в UTC (ISO 8601)", json_schema_extra={"example": "2026-11-26T10:00:00Z"})


class ErrorResponse(BaseModel):
    """Единая схема ответа при любых ошибках API (Таблица 2)."""
    model_config = ConfigDict(extra="forbid")
    error: ApiErrorBody


# ==============================================================================
# DTO для StorageBox (Складской бокс)
# ==============================================================================

class BoxCreateRequest(BaseModel):
    """
    Тело запроса на создание складского бокса.
    Запрещены неизвестные поля (B4), правила валидации соответствуют ограничениям БД (B1).
    """
    model_config = ConfigDict(extra="forbid")

    warehouse_id: UUID = Field(
        ...,
        description="UUID складского комплекса, которому принадлежит бокс",
        json_schema_extra={"example": "a1b2c3d4-0000-0000-0000-000000000001"},
    )
    box_number: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Уникальный номер ячейки на складе",
        json_schema_extra={"example": "A-101"},
    )
    volume_cbm: Decimal = Field(
        ...,
        gt=0,
        le=1000,
        description="Объем бокса в кубических метрах (CHECK volume_cbm > 0)",
        json_schema_extra={"example": 12.50},
    )
    floor: int = Field(
        ...,
        ge=0,
        le=100,
        description="Этаж размещения (CHECK floor >= 0)",
        json_schema_extra={"example": 1},
    )
    monthly_rate: Decimal = Field(
        ...,
        ge=0,
        le=10000000,
        description="Стоимость аренды в руб/мес (CHECK monthly_rate >= 0)",
        json_schema_extra={"example": 4500.00},
    )
    status: str = Field(
        default="available",
        pattern=r"^(available|reserved|occupied|maintenance)$",
        description="Статус доступности ячейки",
        json_schema_extra={"example": "available"},
    )


class BoxUpdateRequest(BaseModel):
    """Тело запроса на полное обновление параметров бокса (PUT)."""
    model_config = ConfigDict(extra="forbid")

    box_number: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Номер ячейки на складе",
        json_schema_extra={"example": "A-101"},
    )
    volume_cbm: Decimal = Field(
        ...,
        gt=0,
        le=1000,
        description="Объем бокса в кубических метрах (CHECK volume_cbm > 0)",
        json_schema_extra={"example": 14.00},
    )
    floor: int = Field(
        ...,
        ge=0,
        le=100,
        description="Этаж размещения (CHECK floor >= 0)",
        json_schema_extra={"example": 1},
    )
    monthly_rate: Decimal = Field(
        ...,
        ge=0,
        le=10000000,
        description="Стоимость аренды в руб/мес (CHECK monthly_rate >= 0)",
        json_schema_extra={"example": 4900.00},
    )
    status: str = Field(
        default="available",
        pattern=r"^(available|reserved|occupied|maintenance)$",
        description="Статус доступности (CHECK status IN ...)",
        json_schema_extra={"example": "available"},
    )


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
    """
    Тело запроса на оформление договора аренды / бронирования ячейки.
    Содержит декларативную валидацию связи полей (B2: end_date > start_date).
    """
    model_config = ConfigDict(extra="forbid")

    tenant_id: UUID = Field(
        ...,
        description="UUID пользователя-арендатора",
        json_schema_extra={"example": "u1b2c3d4-0000-0000-0000-000000000001"},
    )
    box_id: UUID = Field(
        ...,
        description="UUID бронируемого складского бокса",
        json_schema_extra={"example": "b1b2c3d4-0000-0000-0000-000000000001"},
    )
    start_date: date = Field(
        ...,
        description="Дата начала срока аренды (ГГГГ-ММ-ДД)",
        json_schema_extra={"example": "2026-12-01"},
    )
    end_date: date = Field(
        ...,
        description="Дата окончания срока аренды (ГГГГ-ММ-ДД)",
        json_schema_extra={"example": "2027-06-01"},
    )

    @model_validator(mode="after")
    def validate_date_range(self) -> "ContractCreateRequest":
        """Проверка связи двух полей: дата окончания должна быть позже даты начала (B2)."""
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be later than start_date")
        return self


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
