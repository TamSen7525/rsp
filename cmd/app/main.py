"""
Главная точка входа в серверное приложение (cmd/app/main.py).
Инициализирует веб-сервер FastAPI, связывает слои архитектуры
(Dependency Injection) и запускает ASGI сервер Uvicorn.
"""
import sys
import time
from pathlib import Path

# Обеспечиваем доступность корневого каталога проекта в sys.path
root_dir = Path(__file__).resolve().parent.parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from internal.config import get_settings
from internal.service import HealthService
from internal.controller import health_router


class AppState:
    """Глобальное состояние приложения и внедрение зависимостей."""
    def __init__(self) -> None:
        self.start_time = time.time()
        self.settings = get_settings()
        self.health_service = HealthService(
            settings=self.settings,
            start_time=self.start_time
        )


app_state = AppState()


def create_app() -> FastAPI:
    """Фабрика создания экземпляра приложения FastAPI."""
    settings = app_state.settings

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="REST API маркетплейс-платформы SelfStorage Hub",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/api/v1/openapi.json",
    )

    # Настройка CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Регистрация маршрутов API
    # 1. С префиксом /api/v1 (согласно спецификации OpenAPI ЛР2)
    app.include_router(health_router, prefix="/api/v1")
    # 2. Корневой /health для балансировщиков и проверок (Liveness / Readiness)
    app.include_router(health_router, prefix="")

    @app.on_event("startup")
    async def on_startup() -> None:
        print(f"[{settings.APP_NAME}] Сервер запущен в режиме: {settings.APP_ENV}")
        print(f"[{settings.APP_NAME}] Адрес: http://{settings.APP_HOST}:{settings.APP_PORT}")
        print(f"[{settings.APP_NAME}] Документация Swagger UI: http://{settings.APP_HOST}:{settings.APP_PORT}/docs")

    return app


app = create_app()


if __name__ == "__main__":
    settings = app_state.settings
    uvicorn.run(
        app,
        host=settings.APP_HOST,
        port=settings.APP_PORT,
    )
