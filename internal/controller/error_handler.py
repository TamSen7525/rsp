"""
Централизованный обработчик ошибок API (internal/controller/error_handler.py).
Реализует требования ЛР8 (B5, B6, B7, Таблицы 2 и 3):
- Единый формат ответа об ошибке: code, message, details, requestId, timestamp
- Перехват ошибок валидации Pydantic (RequestValidationError) -> 400 VALIDATION_ERROR / MALFORMED_JSON
- Перехват доменных исключений -> 400 INVALID_INPUT, 404 NOT_FOUND, 409 CONFLICT
- Перехват непредвиденных ошибок -> 500 INTERNAL_ERROR с сокрытием деталей и записью полного стека в лог
"""
import logging
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from internal.domain import (
    DomainError,
    ErrNotFound,
    ErrInvalidInput,
    ErrConflict,
    ErrAlreadyExists,
    ErrUnauthorized,
    ErrForbidden,
)
from .middleware import request_id_ctx

logger = logging.getLogger("selfstorage.api")


def get_current_request_id(request: Request) -> str:
    """Извлечение идентификатора текущего запроса из state, contextvar или заголовка."""
    if hasattr(request, "state") and getattr(request.state, "request_id", None):
        return request.state.request_id
    ctx_id = request_id_ctx.get()
    if ctx_id and ctx_id != "-":
        return ctx_id
    header_id = request.headers.get("X-Request-ID")
    if header_id:
        return header_id
    return "unknown-request-id"


def make_error_response(
    status_code: int,
    code: str,
    message: str,
    request: Request,
    details: Optional[List[dict]] = None,
) -> JSONResponse:
    """
    Формирование единого JSON-ответа об ошибке согласно Таблице 2 (ЛР8).
    Добавляет заголовок X-Request-ID в HTTP-ответ.
    """
    req_id = get_current_request_id(request)
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    error_body: dict = {
        "code": code,
        "message": message,
        "requestId": req_id,
        "timestamp": timestamp,
    }
    if details is not None:
        error_body["details"] = details

    return JSONResponse(
        status_code=status_code,
        content={"error": error_body},
        headers={"X-Request-ID": req_id},
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Регистрация всех централизованных обработчиков ошибок (B5)."""

    # --------------------------------------------------------------------------
    # 1. Ошибки валидации входных данных (DTO, параметры query, path) (B1, B2, B3, B4)
    # --------------------------------------------------------------------------
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()

        # Проверяем, вызвана ли ошибка неизвестными полями (extra_forbidden) или битым JSON (json_invalid)
        is_malformed = any(
            err.get("type") in ("extra_forbidden", "json_invalid")
            for err in errors
        )

        code = "MALFORMED_JSON" if is_malformed else "VALIDATION_ERROR"
        message = (
            "request body is not valid JSON for this operation"
            if is_malformed
            else "request validation failed"
        )

        details: List[dict] = []
        for err in errors:
            loc = err.get("loc", ())
            # Отфильтровываем служебные уровни вложенности ('body', '__root__')
            clean_parts = [str(part) for part in loc if str(part) not in ("body", "__root__")]
            raw_msg = err.get("msg", "invalid value")

            if clean_parts:
                field = clean_parts[-1]
            elif "end_date" in raw_msg:
                field = "end_date"
            elif "start_date" in raw_msg:
                field = "start_date"
            else:
                field = "request"

            err_type = err.get("type", "")

            if err_type == "extra_forbidden":
                issue = "unknown field"
            elif err_type == "json_invalid":
                issue = "syntax error in JSON"
            elif raw_msg.startswith("Value error, "):
                issue = raw_msg[len("Value error, "):]
            else:
                issue = raw_msg

            details.append({"field": field, "issue": issue})

        return make_error_response(
            status_code=status.HTTP_400_BAD_REQUEST,
            code=code,
            message=message,
            request=request,
            details=details,
        )

    # --------------------------------------------------------------------------
    # 2. Исключения предметной области (из Service Layer) (ЛР7, ЛР8)
    # --------------------------------------------------------------------------
    @app.exception_handler(ErrNotFound)
    async def not_found_domain_handler(request: Request, exc: ErrNotFound) -> JSONResponse:
        """Ресурс не найден (404 NOT_FOUND)."""
        return make_error_response(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=exc.detail or "resource not found",
            request=request,
        )

    @app.exception_handler(ErrInvalidInput)
    async def invalid_input_domain_handler(request: Request, exc: ErrInvalidInput) -> JSONResponse:
        """Нарушено бизнес-правило из сервиса (400 INVALID_INPUT)."""
        return make_error_response(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_INPUT",
            message=exc.detail or "invalid input",
            request=request,
        )

    @app.exception_handler(ErrConflict)
    async def conflict_domain_handler(request: Request, exc: ErrConflict) -> JSONResponse:
        """Конфликт состояния ресурса (409 CONFLICT)."""
        return make_error_response(
            status_code=status.HTTP_409_CONFLICT,
            code="CONFLICT",
            message=exc.detail or "conflict",
            request=request,
        )

    @app.exception_handler(ErrAlreadyExists)
    async def already_exists_domain_handler(request: Request, exc: ErrAlreadyExists) -> JSONResponse:
        """Дубликат уникального значения (409 CONFLICT)."""
        return make_error_response(
            status_code=status.HTTP_409_CONFLICT,
            code="CONFLICT",
            message=exc.detail or "resource already exists",
            request=request,
        )

    @app.exception_handler(ErrUnauthorized)
    async def unauthorized_domain_handler(request: Request, exc: ErrUnauthorized) -> JSONResponse:
        """Ошибка аутентификации (401 UNAUTHORIZED)."""
        return make_error_response(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="UNAUTHORIZED",
            message=exc.detail or "unauthorized",
            request=request,
        )

    @app.exception_handler(ErrForbidden)
    async def forbidden_domain_handler(request: Request, exc: ErrForbidden) -> JSONResponse:
        """Ошибка авторизации / недостаточно прав (403 FORBIDDEN)."""
        return make_error_response(
            status_code=status.HTTP_403_FORBIDDEN,
            code="FORBIDDEN",
            message=exc.detail or "forbidden",
            request=request,
        )

    @app.exception_handler(DomainError)
    async def general_domain_handler(request: Request, exc: DomainError) -> JSONResponse:
        """Общая непредвиденная доменная ошибка (500 INTERNAL_ERROR)."""
        req_id = get_current_request_id(request)
        logger.error("Domain exception [requestId=%s]: %s", req_id, str(exc), exc_info=True)
        return make_error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="INTERNAL_ERROR",
            message="internal server error",
            request=request,
        )

    # --------------------------------------------------------------------------
    # 3. Стандартные ошибки маршрутизации Starlette (404 неизвестный путь, 405)
    # --------------------------------------------------------------------------
    @app.exception_handler(StarletteHTTPException)
    async def starlette_http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        if exc.status_code == status.HTTP_404_NOT_FOUND:
            code = "NOT_FOUND"
            message = exc.detail or "endpoint not found"
        elif exc.status_code == status.HTTP_405_METHOD_NOT_ALLOWED:
            code = "METHOD_NOT_ALLOWED"
            message = exc.detail or "method not allowed"
        elif exc.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE:
            code = "UNSUPPORTED_MEDIA_TYPE"
            message = exc.detail or "unsupported media type"
        elif exc.status_code >= 500:
            code = "INTERNAL_ERROR"
            message = "internal server error"
        else:
            code = "BAD_REQUEST"
            message = str(exc.detail)

        return make_error_response(
            status_code=exc.status_code,
            code=code,
            message=message,
            request=request,
        )

    # --------------------------------------------------------------------------
    # 4. Перехват любых необработанных исключений (500 INTERNAL_ERROR) (B7)
    # --------------------------------------------------------------------------
    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """
        Перехватывает любые непредвиденные системные исключения.
        Записывает полный стек и текст ошибки в журнал с requestId (B7).
        Клиенту возвращает только общее сообщение без раскрытия внутренних деталей.
        """
        req_id = get_current_request_id(request)
        logger.error(
            "Unhandled server exception [requestId=%s]: %s",
            req_id,
            str(exc),
            exc_info=True,
        )
        return make_error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="INTERNAL_ERROR",
            message="internal server error",
            request=request,
        )
