"""
Единый обработчик ошибок предметной области (internal/controller/error_handler.py).
Преобразует доменные ошибки в коды состояния HTTP в одном месте программы (Т6, Таблица 2).
"""
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from internal.domain import (
    DomainError,
    ErrNotFound,
    ErrInvalidInput,
    ErrConflict,
    ErrAlreadyExists,
)


def register_exception_handlers(app: FastAPI) -> None:
    """Регистрация обработчиков исключений доменного слоя."""

    @app.exception_handler(ErrNotFound)
    async def not_found_handler(request: Request, exc: ErrNotFound) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={
                "error": "not found",
                "detail": exc.detail or "Запрошенный ресурс не найден",
            },
        )

    @app.exception_handler(ErrInvalidInput)
    async def invalid_input_handler(request: Request, exc: ErrInvalidInput) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "error": "invalid input",
                "detail": exc.detail or "Входные данные не соответствуют бизнес-правилам",
            },
        )

    @app.exception_handler(ErrConflict)
    async def conflict_handler(request: Request, exc: ErrConflict) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "error": "conflict",
                "detail": exc.detail or "Конфликт состояния ресурса или бизнес-правил",
            },
        )

    @app.exception_handler(ErrAlreadyExists)
    async def already_exists_handler(request: Request, exc: ErrAlreadyExists) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "error": "already exists",
                "detail": exc.detail or "Ресурс с таким уникальным значением уже существует",
            },
        )

    @app.exception_handler(DomainError)
    async def general_domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "domain error",
                "detail": exc.detail or exc.message,
            },
        )
