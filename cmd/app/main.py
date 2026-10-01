"""
Главная точка входа в серверное приложение (cmd/app/main.py).
Инициализирует веб-сервер FastAPI, связывает слои архитектуры
(Dependency Injection: Repository -> Service -> Controller),
настраивает RequestIdMiddleware, централизованный обработчик ошибок (ЛР8)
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
from internal.service import HealthService, BoxService, ContractService, AuthService, JwtProvider
from internal.controller import (
    health_router,
    box_router,
    contract_router,
    auth_router,
    register_exception_handlers,
    RequestIdMiddleware,
    AccessLogMiddleware,
    JwtAuthMiddleware,
    setup_logging,
)
from internal.database import db_pool
from internal.repository import (
    PostgresUserRepository,
    PostgresWarehouseRepository,
    PostgresStorageBoxRepository,
    PostgresRentContractRepository,
)

# Инициализация формата логирования с выводом request_id (MDC-аналог, B7)
setup_logging()


class AppState:
    """Глобальное состояние приложения и контейнер внедрения зависимостей (DI)."""
    def __init__(self) -> None:
        self.start_time = time.time()
        self.settings = get_settings()
        self.health_service = HealthService(
            settings=self.settings,
            start_time=self.start_time
        )
        # Репозитории (DAL)
        self.user_repo: PostgresUserRepository | None = None
        self.warehouse_repo: PostgresWarehouseRepository | None = None
        self.storage_box_repo: PostgresStorageBoxRepository | None = None
        self.contract_repo: PostgresRentContractRepository | None = None

        # Провайдер JWT (считывает секрет и TTL из переменных окружения)
        self.jwt_provider = JwtProvider(
            secret=self.settings.JWT_SECRET,
            algorithm=self.settings.JWT_ALGORITHM,
            ttl_seconds=self.settings.JWT_TTL,
        )

        # Сервисы бизнес-логики (Service Layer)
        self.box_service: BoxService | None = None
        self.contract_service: ContractService | None = None
        self.auth_service: AuthService | None = None

    def init_dependencies(self, pool) -> None:
        """Инициализация репозиториев и сервисов бизнес-логики (ЛР №6, ЛР №7, ЛР №8, ЛР №9)."""
        # 1. Слой репозиториев
        self.user_repo = PostgresUserRepository(pool)
        self.warehouse_repo = PostgresWarehouseRepository(pool)
        self.storage_box_repo = PostgresStorageBoxRepository(pool)
        self.contract_repo = PostgresRentContractRepository(pool)

        # 2. Слой сервисов (получают репозитории извне через конструкторы)
        self.box_service = BoxService(
            box_repo=self.storage_box_repo,
            warehouse_repo=self.warehouse_repo,
        )
        self.contract_service = ContractService(
            contract_repo=self.contract_repo,
            box_repo=self.storage_box_repo,
            user_repo=self.user_repo,
        )
        self.auth_service = AuthService(
            user_repo=self.user_repo,
            jwt_provider=self.jwt_provider,
        )
        print("[DI] Слой репозиториев и слой сервисов успешно инициализированы")


app_state = AppState()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Жизненный цикл FastAPI: инициализация пула БД при старте и закрытие при выходе."""
    settings = app_state.settings
    print("[CONFIG] Переменные окружения успешно загружены")

    # Инициализация пула соединений с СУБД PostgreSQL
    await db_pool.connect(settings)

    # Инициализация зависимостей
    if db_pool.pool:
        app_state.init_dependencies(db_pool.pool)

    print(f"[{settings.APP_NAME}] Сервер запущен в режиме: {settings.APP_ENV}")
    print(f"[{settings.APP_NAME}] Адрес: http://{settings.APP_HOST}:{settings.APP_PORT}")
    print(f"[{settings.APP_NAME}] Документация Swagger UI: http://{settings.APP_HOST}:{settings.APP_PORT}/docs")
    print(f"[HTTP] Сервер слушает порт {settings.APP_PORT}...")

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

    # 1. Промежуточное ПО JWT-аутентификации (внутренний слой)
    app.add_middleware(JwtAuthMiddleware)

    # 2. Структурированное журналирование HTTP-запросов (средний слой, ЛР №10)
    app.add_middleware(AccessLogMiddleware)

    # 3. Промежуточное ПО для трассировки запросов через X-Request-ID (внешний слой)
    app.add_middleware(RequestIdMiddleware)

    # 3. Настройка CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 4. Централизованный обработчик ошибок (ЛР8, ЛР9)
    register_exception_handlers(app)

    # 5. Регистрация маршрутов API (с префиксом /api/v1 согласно спецификации ЛР2)
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(box_router, prefix="/api/v1")
    app.include_router(contract_router, prefix="/api/v1")
    app.include_router(health_router, prefix="/api/v1")

    # Корневой /health для балансировщиков и проверок Docker Compose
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
