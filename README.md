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
│   ├── controller/health.py              # HTTP роутеры и DTO-схемы ответа (API Layer)
│   ├── database/postgres.py              # Пул соединений asyncpg и retry logic
│   ├── domain/                           # Доменный слой (ЛР6)
│   │   ├── errors.py                     # Доменные ошибки (ErrNotFound, ErrAlreadyExists, ...)
│   │   └── models.py                     # Доменные модели (User, Warehouse, StorageBox)
│   ├── repository/                       # Слой доступа к данным (DAL / Repository, ЛР6)
│   │   ├── interfaces.py                 # Абстрактные интерфейсы репозиториев
│   │   └── postgres/                     # Реализации для PostgreSQL (asyncpg)
│   │       ├── db.py                     # DBTX интерфейс, map_error и транзакции with_tx
│   │       ├── user_repo.py              # Репозиторий пользователей
│   │       ├── warehouse_repo.py         # Репозиторий складов
│   │       └── storage_box_repo.py       # Репозиторий складских ячеек
│   └── service/health.py                 # Бизнес-логика Use Cases (Service Layer)
├── migrations/                           # SQL-миграции схемы БД (golang-migrate)
│   ├── 000001_init_schema.up.sql         # Создание таблиц 3NF, PK, FK, CHECK, индексы
│   └── 000001_init_schema.down.sql       # Безопасный откат схемы
├── tests/                                # Интеграционные тесты слоя репозиториев (ЛР6)
│   └── test_repositories.py              # 8 сценариев тестирования репозиториев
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

---

## Документация лабораторных работ
* 📘 **[ARCHITECTURE.md](./ARCHITECTURE.md)** — архитектурный отчет:
  * **ЛР1:** Use Cases, диаграмма C4 Containers (Level 2), ERD базы данных в 3NF с UUID.
  * **ЛР2:** Сводная таблица REST-эндпоинтов, ответы на 5 контрольных вопросов.
  * **ЛР3:** Описание слоев Clean Architecture, диаграмма потоков данных, ответы на 5 контрольных вопросов.
  * **ЛР4:** Контейнеризация приложения в Docker (Multi-stage build, .dockerignore), ответы на 5 контрольных вопросов.
  * **ЛР5:** Интеграция с PostgreSQL, миграции схемы (golang-migrate), пул соединений и оркестрация в Docker Compose, ответы на 8 контрольных вопросов.
  * **ЛР6:** Реализация слоя доступа к данным (паттерн Repository, asyncpg, 8 сценариев интеграционных тестов), ответы на 7 контрольных вопросов.
* 📄 **[openapi.yaml](./openapi.yaml)** — спецификация REST API по стандарту OpenAPI 3.0.3.


