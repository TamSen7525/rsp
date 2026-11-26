"""
Промежуточное ПО (Middleware) и логирование с Request ID (internal/controller/middleware.py).
Обеспечивает присвоение уникального X-Request-ID каждому входящему запросу,
проброс его в контекст логирования и возврат в заголовках ответа (ЛР8, B7).
"""
import uuid
import logging
from contextvars import ContextVar
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

# Контекстная переменная для хранения идентификатора текущего запроса
request_id_ctx: ContextVar[str] = ContextVar("request_id_ctx", default="-")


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
        # Извлекаем переданный клиентом идентификатор либо генерируем новый
        req_id = request.headers.get("X-Request-ID")
        if not req_id or not req_id.strip():
            req_id = str(uuid.uuid4())

        # Сохраняем в contextvar для логгера и в state для контроллеров/обработчиков ошибок
        token = request_id_ctx.set(req_id)
        request.state.request_id = req_id

        try:
            response = await call_next(request)
        finally:
            request_id_ctx.reset(token)

        # Гарантируем наличие заголовка X-Request-ID в ответе
        response.headers["X-Request-ID"] = req_id
        return response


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

    # Настраиваем корневой логгер
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # Проверяем существующие обработчики или добавляем StreamHandler
    if not root_logger.handlers:
        handler = logging.StreamHandler()
        root_logger.addHandler(handler)

    for h in root_logger.handlers:
        h.setFormatter(formatter)
        h.addFilter(req_filter)
