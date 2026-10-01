"""
HTTP-контроллер аутентификации и регистрации (internal/controller/auth_controller.py).
Реализует эндпоинты (ЛР №9, А2, А3):
- POST /api/v1/auth/register -> 201 Created, UserResponse (без пароля)
- POST /api/v1/auth/login -> 200 OK, AuthResponse (accessToken, tokenType, expiresIn)
"""
from fastapi import APIRouter, Depends, Response, status
from internal.service import AuthService
from .dto import RegisterRequest, LoginRequest, UserResponse, AuthResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


def get_auth_service() -> AuthService:
    """Провайдер внедрения зависимости AuthService."""
    from cmd.app.main import app_state
    if app_state.auth_service is None:
        raise RuntimeError("AuthService не инициализирован")
    return app_state.auth_service


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация нового пользователя",
    description="Создает учетную запись с ролью 'user' и bcrypt-хэшированием пароля.",
)
async def register(
    req: RegisterRequest,
    response: Response,
    service: AuthService = Depends(get_auth_service),
) -> UserResponse:
    """Регистрация пользователя (А2, П1, П2)."""
    user = await service.register(
        email=req.email,
        password=req.password,
        full_name=req.full_name,
        phone=req.phone,
    )
    response.status_code = status.HTTP_201_CREATED
    response.headers["Location"] = f"/api/v1/users/{user.id}"
    return UserResponse.from_domain(user)


@router.post(
    "/login",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Вход в систему (получение JWT)",
    description="Проверяет email и пароль, возвращает подписанный JWT-токен (Bearer).",
)
async def login(
    req: LoginRequest,
    service: AuthService = Depends(get_auth_service),
) -> AuthResponse:
    """Аутентификация пользователя (А3, П3, П4)."""
    token, expires_in = await service.login(email=req.email, password=req.password)
    return AuthResponse(
        accessToken=token,
        tokenType="Bearer",
        expiresIn=expires_in,
    )
