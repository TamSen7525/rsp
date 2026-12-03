# SelfStorage Hub — Маркетплейс-платформа аренды боксов

Репозиторий сквозного семестрового проекта по дисциплине **«Разработка серверных приложений»**.

## О проекте
**SelfStorage Hub** — серверная маркетплейс-платформа для аренды индивидуальных боксов (складских ячеек) и сезонного хранения вещей (шины, велосипеды, мебель, инвентарь).

Платформа выступает связующей площадкой между:
* **Арендодателями:** владельцами складских комплексов, сдающими свои площади в аренду;
* **Клиентами (Арендаторами):** частными лицами и бизнесом, нуждающимися в сезонном хранении;
* **Администрацией платформы:** обеспечивающей безопасность расчетов, биллинг и модерацию.

## Стек технологий
* **Язык & Фреймворк:** Python 3.11+ / FastAPI
* **Архитектура:** Clean / Layered Architecture (Controller -> Service -> Repository)
* **СУБД:** PostgreSQL (3NF, первичные ключи UUID)
* **Кэширование и распределенные блокировки:** Redis
* **Фоновые воркеры:** Celery
* **Конфигурация:** Pydantic Settings, `.env`

---

## Структура проекта (Clean Architecture)

```text
.
├── cmd/app/main.py                       # Точка запуска ASGI-сервера Uvicorn и DI
├── internal/                             # Внутренний код приложения
│   ├── config/config.py                  # Модель конфигурации Settings (.env)
│   ├── controller/                       # HTTP роутеры, DTO и обработка ошибок (API Layer, ЛР7)
│   │   ├── box_controller.py             # CRUD эндпоинты для складских боксов (/boxes)
│   │   ├── contract_controller.py        # Эндпоинты аренды и отмены договоров (/contracts)
│   │   ├── dto.py                        # Pydantic DTO запросов и ответов
│   │   ├── error_handler.py              # Централизованный маппинг DomainError -> HTTP Status
│   │   └── health.py                     # Health Check эндпоинты
│   ├── database/postgres.py              # Пул соединений asyncpg и retry logic
│   ├── domain/                           # Доменный слой (ЛР6, ЛР7)
│   │   ├── errors.py                     # Доменные ошибки (ErrNotFound, ErrAlreadyExists, ErrConflict, ...)
│   │   └── models.py                     # Доменные сущности (User, Warehouse, StorageBox, RentContract)
│   ├── repository/                       # Слой доступа к данным (DAL / Repository, ЛР6, ЛР7)
│   │   ├── interfaces.py                 # Абстрактные интерфейсы репозиториев
│   │   └── postgres/                     # Реализации для PostgreSQL (asyncpg)
│   │       ├── db.py                     # DBTX интерфейс, map_error и транзакции with_tx
│   │       ├── user_repo.py              # Репозиторий пользователей
│   │       ├── warehouse_repo.py         # Репозиторий складов
│   │       ├── storage_box_repo.py       # Репозиторий складских ячеек
│   │       └── contract_repo.py          # Репозиторий договоров аренды
│   └── service/                          # Бизнес-логика Use Cases (Service Layer, ЛР7)
│       ├── box_service.py                # CRUD бизнес-логика складских боксов
│       ├── contract_service.py           # Бизнес-логика аренды, проверка инвариантов и Clock
│       └── health.py                     # Сервис проверки доступности
├── migrations/                           # SQL-миграции схемы БД (golang-migrate)
│   ├── 000001_init_schema.up.sql         # Создание таблиц 3NF, PK, FK, CHECK, индексы
│   └── 000001_init_schema.down.sql       # Безопасный откат схемы
├── tests/                                # Модульные и интеграционные тесты
│   ├── test_repositories.py              # Интеграционные тесты репозиториев (ЛР6)
│   ├── test_services.py                  # Модульные тесты сервисного слоя с Mock (ЛР7)
│   └── test_api_endpoints.py             # Приемочные тесты REST API эндпоинтов П1-П9 (ЛР7)
├── docs/                                 # Документация и схемы (C4, ERD, Swagger UI)
├── docker-compose.yml                    # Оркестрация сервисов: db, migrate, app
├── Dockerfile                            # Оптимизированный multi-stage манифест сборки
├── .dockerignore                         # Исключения для контекста сборки Docker
├── .env.example                          # Шаблон переменных окружения
├── .gitignore                            # Исключения для Git (скрывает .env)
├── requirements.txt                      # Зависимости Python
├── openapi.yaml                          # Машиночитаемая спецификация REST API (ЛР2)
├── ARCHITECTURE.md                       # Архитектурный отчет (ЛР1, ЛР2, ЛР3, ЛР4, ЛР5, ЛР6)
└── README.md                             # Описание и инструкции по запуску
```

---

## Быстрый старт и запуск

### 1. Установка зависимостей
```bash
pip install -r requirements.txt
```

### 2. Настройка переменных окружения
Создайте файл `.env` на основе шаблона `.env.example`:
```bash
cp .env.example .env
```

### 3. Запуск сервера приложения
```bash
python3 cmd/app/main.py
```
Сервер запустится по адресу: `http://localhost:8000`

### 4. Проверка работоспособности (Health Check)
```bash
curl -i http://localhost:8000/api/v1/health
```
Ожидаемый ответ (`200 OK`):
```json
{
  "status": "ok",
  "name": "SelfStorage Hub Platform",
  "version": "1.0.0",
  "environment": "development",
  "uptime_seconds": 5.12
}
```

### 5. Интерактивная документация Swagger UI
* Встроенная интерактивная документация FastAPI: **`http://localhost:8000/docs`**
* Автономный интерфейс спецификации OpenAPI 3.0: **`http://localhost:8088/docs/swagger.html`**

### 6. Запуск в изолированном Docker-контейнере (ЛР4)
```bash
docker build -t my-backend-app:latest .
docker run --name backend-container -d -p 8080:8080 -e HTTP_PORT=8080 my-backend-app:latest
curl -i http://localhost:8080/api/v1/health
docker stop backend-container && docker rm backend-container
```

### 7. Запуск полного окружения через Docker Compose (ЛР5)
```bash
# Запуск СУБД PostgreSQL, автоматическое применение миграций и запуск приложения
docker compose up --build -d

# Проверка статуса сервисов
docker compose ps -a

# Проверка работоспособности эндпоинта /health (200 OK при работающей СУБД)
curl -i http://localhost:8080/health

# Остановка контейнеров (данные в томе pgdata сохраняются)
docker compose down
```

### 8. Запуск интеграционных тестов слоя репозиториев (ЛР6)
```bash
# Тесты выполняются против запущенного инстанса PostgreSQL (порт 5432)
pytest tests/test_repositories.py -v
```

### 9. Запуск тестов сервисного слоя и REST API CRUD (ЛР7)
```bash
# Модульные тесты с Mock-заглушками и приемочные тесты эндпоинтов (не требуют запущенной СУБД)
python3 -m pytest tests/test_services.py tests/test_api_endpoints.py -v
```

### 10. Лабораторная работа №8: Валидация входных данных и централизованная обработка ошибок (ЛР8)

В рамках ЛР8 реализована строгая декларативная валидация DTO (Pydantic v2), промежуточное ПО сквозной трассировки (`RequestIdMiddleware`) и централизованная обработка ошибок с единым форматом ответа (`register_exception_handlers`):

#### Единый формат ответа об ошибке (JSON)
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "request validation failed",
    "details": [
      {
        "field": "monthly_rate",
        "issue": "must be greater than or equal to 0.00"
      }
    ],
    "requestId": "946e6624-40bc-4e56-abe0-5ddc60f16423",
    "timestamp": "2026-11-26T10:00:00Z"
  }
}
```

* **Коды ошибок (`code`):**
  * `VALIDATION_ERROR` (400) — нарушение правил валидации полей DTO, пути (`id`) или параметров запроса (`limit`, `offset`), либо связи полей (`end_date > start_date`).
  * `MALFORMED_JSON` (400) — синтаксическая ошибка JSON или передача неизвестных полей (`extra="forbid"`).
  * `INVALID_INPUT` (400) — нарушение бизнес-правила предметной области из сервиса.
  * `NOT_FOUND` (404) — ресурс не найден в БД или неизвестный путь.
  * `CONFLICT` (409) — конфликт состояния ресурса (бронирование занятой ячейки, повторная отмена договора).
  * `INTERNAL_ERROR` (500) — непредвиденный сбой сервера (технические детали скрыты, полный стек пишется в журнал с `requestId`).
* **Заголовок `X-Request-ID`:** возвращается в каждом ответе сервера и связывает ответ клиенту с записью в системном журнале.

#### Команда запуска тестов валидации и обработки ошибок (П1–П9):
```bash
python3 -m pytest tests/test_services.py tests/test_api_endpoints.py -v
```

### 11. Лабораторная работа №9: Аутентификация и авторизация (JWT и RBAC)

В рамках ЛР9 внедрена защита REST API на основе подписанных JWT-токенов (HS256), bcrypt-хэширование паролей, ролевой доступ (RBAC) и проверка принадлежности ресурсов (Ownership):

* **Публичные эндпоинты:** `GET /health`, `GET /api/v1/health`, `POST /api/v1/auth/register`, `POST /api/v1/auth/login`.
* **Роли (RBAC):**
  * `user` — чтение боксов (`GET /boxes`), оформление, просмотр и отмена **только своих** договоров аренды (`/contracts`).
  * `admin` — полный доступ, включая создание/изменение/удаление боксов (`POST/PUT/DELETE /boxes`) и управление любыми договорами.
* **Переменные окружения (`.env`):** `JWT_SECRET` (секретный ключ, не хранится в коде), `JWT_TTL=3600`, `JWT_ALGORITHM=HS256`.

#### Пример авторизованного запроса:
```bash
# 1. Вход и получение токена
TOKEN=$(curl -s -X POST http://localhost:8080/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"StrongPassword123!"}' | jq -r .accessToken)

# 2. Обращение к защищенному эндпоинту
curl -i http://localhost:8080/api/v1/contracts \
  -H "Authorization: Bearer $TOKEN"
```

#### Команда запуска тестов безопасности:
```bash
python3 -m pytest tests/test_services.py tests/test_api_endpoints.py tests/test_auth.py -v
```

### 12. Лабораторная работа №10 (Итоговая): Наблюдаемость, сквозное тестирование и сборка

#### Таблица переменных окружения (`.env.example`)
| Переменная | Назначение | Значение по умолчанию |
|---|---|---|
| `HTTP_PORT` | Внешний порт HTTP-сервера | `8080` |
| `DB_HOST`, `DB_PORT` | Хост и порт PostgreSQL | `localhost` / `5432` |
| `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Учетные данные и имя БД | `app_user` / `change_me` / `app_db` |
| `DB_MAX_CONNS` | Максимальный размер пула соединений | `10` |
| `JWT_SECRET` | Секретный ключ подписи JWT (обязателен, не хранится в коде) | — |
| `JWT_ALGORITHM` | Алгоритм подписи JWT | `HS256` |
| `JWT_TTL` | Время жизни JWT в секундах | `3600` |

#### Запуск с чистого листа через Docker Compose (П1–П4):
```bash
cp .env.example .env
docker compose down -v && docker compose up --build -d
curl -i http://localhost:8080/api/v1/health
docker compose logs --tail=20 app
```

#### Запуск полного набора автотестов одной командой (П5):
```bash
python3 -m pytest tests/test_services.py tests/test_api_endpoints.py tests/test_auth.py tests/test_e2e_workflow.py -v
```

---

## Документация лабораторных работ
* 📘 **[ARCHITECTURE.md](./ARCHITECTURE.md)** — архитектурный отчет:
  * **ЛР1:** Use Cases, диаграмма C4 Containers (Level 2), ERD базы данных в 3NF с UUID.
  * **ЛР2:** Сводная таблица REST-эндпоинтов, ответы на 5 контрольных вопросов.
  * **ЛР3:** Описание слоев Clean Architecture, диаграмма потоков данных, ответы на 5 контрольных вопросов.
  * **ЛР4:** Контейнеризация приложения в Docker (Multi-stage build, .dockerignore), ответы на 5 контрольных вопросов.
  * **ЛР5:** Интеграция с PostgreSQL, миграции схемы (golang-migrate), пул соединений и оркестрация в Docker Compose, ответы на 8 контрольных вопросов.
  * **ЛР6:** Реализация слоя доступа к данным (паттерн Repository, asyncpg, 8 сценариев интеграционных тестов), ответы на 7 контрольных вопросов.
  * **ЛР7:** Сервисный слой (Service Layer), CRUD-операции, бизнес-правила аренды, инъекция Clock, DTO, централизованная обработка ошибок и приемочные тесты П1–П9, ответы на 8 контрольных вопросов.
  * **ЛР8:** Валидация входных данных (DTO, запрет неизвестных полей extra="forbid", связь полей), централизованная обработка ошибок, RequestIdMiddleware и RequestIdFilter (MDC), сокрытие 500 ошибок, приемочные проверки П1–П9, ответы на 8 контрольных вопросов.
  * **ЛР9:** Аутентификация и авторизация JWT (bcrypt, PyJWT, JwtAuthMiddleware, RBAC `user`/`admin`, проверка владения ресурсом, тесты безопасности), ответы на 7 контрольных вопросов.
  * **ЛР10 (Итоговая):** Диагностический `/api/v1/health` (UP/DOWN), `AccessLogMiddleware`, сквозной E2E-тест, `docker-compose` healthchecks, ответы на 7 контрольных вопросов.
* 📄 **[openapi.yaml](./openapi.yaml)** — спецификация REST API по стандарту OpenAPI 3.0.3 (схемами ErrorResponse, ApiError, FieldIssue).


