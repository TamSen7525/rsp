from .health import router as health_router
from .box_controller import router as box_router
from .contract_controller import router as contract_router
from .auth_controller import router as auth_router
from .error_handler import register_exception_handlers
from .middleware import (
    RequestIdMiddleware,
    AccessLogMiddleware,
    JwtAuthMiddleware,
    get_current_user,
    require_admin,
    setup_logging,
)
from .dto import (
    BoxCreateRequest,
    BoxUpdateRequest,
    BoxResponse,
    ContractCreateRequest,
    ContractResponse,
    RegisterRequest,
    LoginRequest,
    UserResponse,
    AuthResponse,
    ErrorResponse,
    FieldIssue,
    ApiErrorBody,
)

__all__ = [
    "health_router",
    "box_router",
    "contract_router",
    "auth_router",
    "register_exception_handlers",
    "RequestIdMiddleware",
    "AccessLogMiddleware",
    "JwtAuthMiddleware",
    "get_current_user",
    "require_admin",
    "setup_logging",
    "BoxCreateRequest",
    "BoxUpdateRequest",
    "BoxResponse",
    "ContractCreateRequest",
    "ContractResponse",
    "RegisterRequest",
    "LoginRequest",
    "UserResponse",
    "AuthResponse",
    "ErrorResponse",
    "FieldIssue",
    "ApiErrorBody",
]
