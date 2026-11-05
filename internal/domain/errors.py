"""
Доменные ошибки приложения (internal/domain/errors.py).
Изолируют бизнес-логику от конкретных ошибок драйверов СУБД (asyncpg, psycopg, sqlite).
"""


class DomainError(Exception):
    """Базовое доменное исключение."""
    def __init__(self, message: str = "Domain error", detail: str = "") -> None:
        self.message = message
        self.detail = detail
        super().__init__(f"{message}: {detail}" if detail else message)


class ErrNotFound(DomainError):
    """Сущность не найдена в хранилище (HTTP 404)."""
    def __init__(self, detail: str = "") -> None:
        super().__init__("not found", detail)


class ErrAlreadyExists(DomainError):
    """Нарушение уникальности: сущность уже существует (HTTP 409)."""
    def __init__(self, detail: str = "") -> None:
        super().__init__("already exists", detail)


class ErrConflict(DomainError):
    """Конфликт связей или состояния: например, нарушение внешнего ключа (HTTP 409)."""
    def __init__(self, detail: str = "") -> None:
        super().__init__("conflict", detail)


class ErrInvalidInput(DomainError):
    """Неверный формат входных данных или нарушение CHECK-ограничения (HTTP 400)."""
    def __init__(self, detail: str = "") -> None:
        super().__init__("invalid input", detail)
