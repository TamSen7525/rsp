"""
Слой представления / HTTP (API / Transport Layer / Controller).
Диагностический Health Check эндпоинт (ЛР №5, ЛР №10, Ф1).
"""
from typing import Optional
from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, Field
from internal.service import HealthService

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    """Схема ответа диагностического эндпоинта Health Check."""
    status: str = Field(..., json_schema_extra={"example": "UP"}, description="Статус сервиса (UP / DOWN)")
    db: str = Field(..., json_schema_extra={"example": "UP"}, description="Статус подключения к PostgreSQL (UP / DOWN)")
    name: Optional[str] = Field(None, json_schema_extra={"example": "SelfStorage Hub Platform"}, description="Наименование сервиса")
    version: Optional[str] = Field(None, json_schema_extra={"example": "1.0.0"}, description="Версия приложения")
    environment: Optional[str] = Field(None, json_schema_extra={"example": "development"}, description="Текущее окружение")
    uptime_seconds: Optional[float] = Field(None, json_schema_extra={"example": 12.34}, description="Время непрерывной работы в секундах")
    timestamp: Optional[str] = Field(None, json_schema_extra={"example": "2026-12-03T10:00:00Z"}, description="Время проверки в UTC")


def get_health_service() -> HealthService:
    """Dependency injection провайдер сервиса здоровья."""
    from cmd.app.main import app_state
    return app_state.health_service


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={
        200: {
            "description": "Сервис и база данных полностью работоспособны",
            "content": {"application/json": {"example": {"status": "UP", "db": "UP"}}},
        },
        503: {
            "description": "СУБД PostgreSQL недоступна (Service Unavailable)",
            "content": {"application/json": {"example": {"status": "DOWN", "db": "DOWN"}}},
        },
    },
    summary="Диагностическая проверка работоспособности сервиса (Health Check)",
    description="Выполняет SELECT 1 к PostgreSQL. Возвращает 200 OK (UP) при работающей БД или 503 (DOWN) при сбое.",
)
async def check_health(
    response: Response,
    health_service: HealthService = Depends(get_health_service),
) -> HealthResponse:
    """Диагностический Health Check (Ф1, П2, П3)."""
    data = await health_service.get_health_status()
    if data["db"] != "UP":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    else:
        response.status_code = status.HTTP_200_OK

    return HealthResponse(**data)
