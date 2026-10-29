"""
Слой представления / HTTP (API / Transport Layer / Controller).
Отвечает за прием HTTP-запросов, валидацию схем через Pydantic,
вызов сервисов бизнес-логики и формирование HTTP-ответов.
"""
from typing import Optional
from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, Field
from internal.service import HealthService

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    """Схема ответа эндпоинта Health Check."""
    status: str = Field(..., example="ok", description="Статус работоспособности сервиса (ok / unavailable)")
    db: str = Field(..., example="up", description="Статус подключения к СУБД PostgreSQL (up / down)")
    name: Optional[str] = Field(None, example="SelfStorage Hub Platform", description="Наименование сервиса")
    version: Optional[str] = Field(None, example="1.0.0", description="Версия приложения")
    environment: Optional[str] = Field(None, example="development", description="Текущее окружение")
    uptime_seconds: Optional[float] = Field(None, example=12.34, description="Время непрерывной работы в секундах")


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
            "content": {"application/json": {"example": {"status": "ok", "db": "up"}}},
        },
        503: {
            "description": "СУБД PostgreSQL недоступна (Service Unavailable)",
            "content": {"application/json": {"example": {"status": "unavailable", "db": "down"}}},
        },
    },
    summary="Проверка работоспособности сервиса (Health Check)",
    description="Возвращает состояние приложения и статус подключения к СУБД PostgreSQL. Если БД недоступна, возвращает статус 503."
)
async def check_health(
    response: Response,
    health_service: HealthService = Depends(get_health_service)
) -> HealthResponse:
    """
    Обработчик HTTP-запроса проверки статуса здоровья.
    При недоступной СУБД возвращает статус 503 Service Unavailable согласно требованиям ЛР №5.
    """
    data = await health_service.get_health_status()
    if data["db"] != "up":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    else:
        response.status_code = status.HTTP_200_OK

    return HealthResponse(**data)
