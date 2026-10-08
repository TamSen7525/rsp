"""
Слой представления / HTTP (API / Transport Layer / Controller).
Отвечает за прием HTTP-запросов, валидацию схем через Pydantic,
вызов сервисов бизнес-логики и формирование HTTP-ответов.
"""
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from internal.service import HealthService

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    """Схема ответа эндпоинта Health Check."""
    status: str = Field(..., example="ok", description="Статус работоспособности сервиса")
    name: str = Field(..., example="SelfStorage Hub Platform", description="Наименование сервиса")
    version: str = Field(..., example="1.0.0", description="Версия приложения")
    environment: str = Field(..., example="development", description="Текущее окружение")
    uptime_seconds: float = Field(..., example=12.34, description="Время непрерывной работы в секундах")


def get_health_service() -> HealthService:
    """Dependency injection провайдер сервиса здоровья."""
    # Получается из глобального состояния приложения
    from cmd.app.main import app_state
    return app_state.health_service


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Проверка работоспособности сервиса (Health Check)",
    description="Возвращает базовую диагностическую информацию о сервисе: имя, версию, окружение и uptime."
)
async def check_health(
    health_service: HealthService = Depends(get_health_service)
) -> HealthResponse:
    """Обработчик HTTP-запроса проверки статуса здоровья."""
    data = health_service.get_health_status()
    return HealthResponse(**data)
