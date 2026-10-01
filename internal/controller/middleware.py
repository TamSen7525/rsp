"""
Промежуточное ПО (Middleware), логирование с Request ID и JWT-аутентификация (internal/controller/middleware.py).
Обеспечивает:
- Присвоение уникального X-Request-ID каждому запросу и передачу в логи (ЛР8, B7)
- Проверку заголовка Authorization: Bearer <token> и сохранение userId, role в контекст (ЛР9, А4, А5)
- Зависимости FastAPI для извлечения текущего пользователя и проверки роли admin (А6)
"""
import uuid
import time
import logging
from contextvars import ContextVar
from datetime import datetime, timezone
from fastapi import Depends, Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

from internal.domain import ErrUnauthorized, ErrForbidden
from internal.service import JwtClaims

# Контекстная переменная для хранения идентификатора текущего запроса
request_id_ctx: ContextVar[str] = ContextVar("request_id_ctx", default="-")

# Публичные эндпоинты, не требующие JWT-токена (А5)
PUBLIC_PATHS = {
    "/health",
    "/api/v1/health",
    "/api/v1/auth/register",
    "/api/v1/auth/login",
    "/docs",
    "/redoc",
    "/api/v1/openapi.json",
}


class RequestIdFilter(logging.Filter):
    """
    Фильтр логирования, обогащающий записи журнала значением request_id (MDC-аналог).
    Позволяет администратору сопоставить 500 ошибку в ответе клиента с записью в логах.
    """
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get()
        return True


class RequestIdMiddleware(BaseHTTPMiddleware):
    """
    HTTP Middleware для управления идентификатором запроса (X-Request-ID).
    1. Извлекает заголовок X-Request-ID или генерирует новый UUIDv4.
    2. Помещает request_id в контекст запроса (request.state и ContextVar).
    3. Добавляет заголовок X-Request-ID в HTTP-ответ (включая успешные и ошибочные).
    """
    async def dispatch(self, request: Request, call_next) -> Response:
        req_id = request.headers.get("X-Request-ID")
        if not req_id or not req_id.strip():
            req_id = str(uuid.uuid4())

        token = request_id_ctx.set(req_id)
        request.state.request_id = req_id

        try:
            response = await call_next(request)
        finally:
            request_id_ctx.reset(token)

        response.headers["X-Request-ID"] = req_id
        return response


access_logger = logging.getLogger("selfstorage.access")


class AccessLogMiddleware(BaseHTTPMiddleware):
    """
    HTTP Middleware для структурированного журналирования запросов (ЛР №10, Ф2).
    Фиксирует для каждого запроса: requestId, method, path, status, latency_ms, userId.
    Заголовок Authorization, JWT-токены и пароли в журнал НЕ записываются!
    """
    async def dispatch(self, request: Request, call_next) -> Response:
        start_ns = time.perf_counter_ns()
        response = await call_next(request)
        latency_ms = round((time.perf_counter_ns() - start_ns) / 1_000_000, 2)

        req_id = getattr(request.state, "request_id", None) or request_id_ctx.get()
        current_user = getattr(request.state, "current_user", None)
        user_id = current_user.user_id if current_user else "-"

        access_logger.info(
            "requestId=%s method=%s path=%s status=%d latency_ms=%.2f userId=%s",
            req_id,
            request.method,
            request.url.path,
            response.status_code,
            latency_ms,
            user_id,
        )
        return response


class JwtAuthMiddleware(BaseHTTPMiddleware):
    """
    HTTP Middleware для проверки JWT-аутентификации (ЛР №9, А4, А5).
    Проверяет заголовок Authorization: Bearer <token> для всех защищенных маршрутов.
    При успехе помещает JwtClaims (user_id, role) в request.state.current_user.
    При ошибке возвращает 401 UNAUTHORIZED в едином формате ответа API.
    """
    async def dispatch(self, request: Request, call_next) -> Response:
        if request.method == "OPTIONS" or request.url.path in PUBLIC_PATHS:
            return await call_next(request)

        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return self._unauthorized_response(request, "missing or invalid Authorization header")

        token = auth_header[len("Bearer "):].strip()
        if not token:
            return self._unauthorized_response(request, "empty bearer token")

        from cmd.app.main import app_state
        if app_state.jwt_provider is None:
            return self._unauthorized_response(request, "authentication service unavailable")

        try:
            claims = app_state.jwt_provider.parse_and_validate(token)
            request.state.current_user = claims
        except ErrUnauthorized as exc:
            return self._unauthorized_response(request, exc.detail or "invalid or expired token")

        return await call_next(request)

    @staticmethod
    def _unauthorized_response(request: Request, message: str) -> JSONResponse:
        req_id = getattr(request.state, "request_id", None) or request_id_ctx.get()
        if not req_id or req_id == "-":
            req_id = str(uuid.uuid4())
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return JSONResponse(
            status_code=401,
            content={
                "error": {
                    "code": "UNAUTHORIZED",
                    "message": message,
                    "requestId": req_id,
                    "timestamp": timestamp,
                }
            },
            headers={"X-Request-ID": req_id},
        )


def get_current_user(request: Request) -> JwtClaims:
    """FastAPI-зависимость для получения данных текущего пользователя из контекста запроса."""
    user = getattr(request.state, "current_user", None)
    if user is None:
        raise ErrUnauthorized("authentication required")
    return user


def require_admin(current_user: JwtClaims = Depends(get_current_user)) -> JwtClaims:
    """FastAPI-зависимость проверки роли администратора (RBAC, А6 -> 403 FORBIDDEN)."""
    if current_user.role != "admin":
        raise ErrForbidden("admin role required")
    return current_user


def setup_logging(level: int = logging.INFO) -> None:
    """
    Настройка формата журнала сервера с выводом идентификатора запроса:
    [%(asctime)s] [%(levelname)s] [%(request_id)s] %(name)s: %(message)s
    """
    formatter = logging.Formatter(
        fmt="[%(asctime)s] [%(levelname)s] [%(request_id)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    req_filter = RequestIdFilter()

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    if not root_logger.handlers:
        handler = logging.StreamHandler()
        root_logger.addHandler(handler)

    for h in root_logger.handlers:
        h.setFormatter(formatter)
        h.addFilter(req_filter)
