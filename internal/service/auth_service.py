"""
Сервис аутентификации и управления JWT (internal/service/auth_service.py).
Реализует:
- Одностороннее хэширование паролей с солью (bcrypt) (А2)
- Выпуск и валидацию JWT-токенов (PyJWT, HS256, claims: userId, role, exp) (А1, А3, А4)
- Регистрацию (409 при дубликате email) и вход (401 при неверных данных) (А2, А3)
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional
import bcrypt
import jwt

from internal.domain import (
    User,
    ErrNotFound,
    ErrAlreadyExists,
    ErrUnauthorized,
)
from internal.repository import UserRepository


@dataclass(frozen=True)
class JwtClaims:
    """Данные аутентифицированного пользователя, извлеченные из JWT."""
    user_id: str
    role: str


class JwtProvider:
    """Провайдер выпуска и проверки подписанных JWT-токенов (RFC 7519)."""

    def __init__(
        self,
        secret: str,
        algorithm: str = "HS256",
        ttl_seconds: int = 3600,
    ) -> None:
        self._secret = secret
        self._algorithm = algorithm
        self._ttl_seconds = ttl_seconds

    @property
    def ttl_seconds(self) -> int:
        return self._ttl_seconds

    def generate_token(self, user_id: str, role: str) -> str:
        """Генерация подписанного JWT с userId, role, iat и exp."""
        now = datetime.now(timezone.utc)
        payload = {
            "sub": user_id,
            "userId": user_id,
            "role": role,
            "iat": now,
            "exp": now + timedelta(seconds=self._ttl_seconds),
        }
        return jwt.encode(payload, self._secret, algorithm=self._algorithm)

    def parse_and_validate(self, token: str) -> JwtClaims:
        """Проверка подписи и срока действия токена; при ошибке -> ErrUnauthorized."""
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=[self._algorithm],
                options={"require": ["exp", "userId", "role"]},
            )
            user_id = str(payload["userId"])
            role = str(payload["role"])
            if not user_id or not role:
                raise ErrUnauthorized("invalid token claims")
            return JwtClaims(user_id=user_id, role=role)
        except jwt.ExpiredSignatureError as err:
            raise ErrUnauthorized("token has expired") from err
        except jwt.InvalidTokenError as err:
            raise ErrUnauthorized("invalid or malformed token") from err


class AuthService:
    """Сервис регистрации и входа пользователей (ЛР №9)."""

    def __init__(
        self,
        user_repo: UserRepository,
        jwt_provider: JwtProvider,
    ) -> None:
        self._user_repo = user_repo
        self._jwt = jwt_provider

    @staticmethod
    def hash_password(raw_password: str) -> str:
        """Хэширование пароля с криптографической солью (bcrypt)."""
        salt = bcrypt.gensalt(rounds=12)
        hashed = bcrypt.hashpw(raw_password.encode("utf-8"), salt)
        return hashed.decode("utf-8")

    @staticmethod
    def verify_password(raw_password: str, password_hash: str) -> bool:
        """Проверка соответствия введенного пароля эталонному bcrypt-хэшу."""
        try:
            return bcrypt.checkpw(
                raw_password.encode("utf-8"),
                password_hash.encode("utf-8"),
            )
        except Exception:
            return False

    async def register(
        self,
        email: str,
        password: str,
        full_name: str,
        phone: str,
    ) -> User:
        """
        Регистрация нового пользователя с ролью 'user' (А2).
        При дубликате email выбрасывает ErrAlreadyExists (409 CONFLICT).
        """
        normalized_email = email.strip().lower()

        # Проверяем уникальность email
        try:
            await self._user_repo.get_by_email(normalized_email)
            raise ErrAlreadyExists("email is already registered")
        except ErrNotFound:
            pass

        password_hash = self.hash_password(password)
        user = User(
            email=normalized_email,
            password_hash=password_hash,
            full_name=full_name.strip(),
            phone=phone.strip(),
            role="user",
        )
        return await self._user_repo.create(user)

    async def login(self, email: str, password: str) -> tuple[str, int]:
        """
        Аутентификация пользователя по email и паролю (А3).
        При любой ошибке (не найден email или неверный пароль) возвращает единое
        сообщение 'invalid email or password' (401 UNAUTHORIZED).
        """
        normalized_email = email.strip().lower()
        try:
            user = await self._user_repo.get_by_email(normalized_email)
        except ErrNotFound as err:
            raise ErrUnauthorized("invalid email or password") from err

        if not self.verify_password(password, user.password_hash):
            raise ErrUnauthorized("invalid email or password")

        if not user.id:
            raise ErrUnauthorized("invalid user state")

        token = self._jwt.generate_token(user_id=str(user.id), role=user.role)
        return token, self._jwt.ttl_seconds
