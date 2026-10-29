"""
Главная точка входа в серверное приложение (cmd/app/main.py).
Инициализирует веб-сервер FastAPI, связывает слои архитектуры
(Dependency Injection), настраивает пул соединений к СУБД PostgreSQL
и запускает ASGI сервер Uvicorn.
"""
import sys
import time
from contextlib import asynccontextmanager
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
from internal.database import db_pool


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


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Жизненный цикл FastAPI: инициализация пула БД при старте и закрытие при выходе."""
    settings = app_state.settings
    print("[CONFIG] Environment variables loaded successfully")

    # Инициализация пула соединений с СУБД PostgreSQL (с повторными попытками подключения)
    await db_pool.connect(settings)

    print(f"[{settings.APP_NAME}] Сервер запущен в режиме: {settings.APP_ENV}")
    print(f"[{settings.APP_NAME}] Адрес: http://{settings.APP_HOST}:{settings.APP_PORT}")
    print(f"[{settings.APP_NAME}] Документация Swagger UI: http://{settings.APP_HOST}:{settings.APP_PORT}/docs")
    print(f"[HTTP] Server starting on port {settings.APP_PORT}...")

    yield

    # Корректное закрытие пула соединений (Graceful Shutdown)
    await db_pool.disconnect()
    print("[SERVER] Завершение работы приложения...")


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
        lifespan=lifespan,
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
    # 2. Корневой /health для Docker Compose healthcheck и балансировщиков
    app.include_router(health_router, prefix="")

    return app


app = create_app()


if __name__ == "__main__":
    settings = app_state.settings
    uvicorn.run(
        "cmd.app.main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=False,
    )
