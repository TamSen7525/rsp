# ==============================================================================
# Этап 1: Сборка зависимостей (Builder stage)
# ==============================================================================
FROM python:3.11-slim AS builder

WORKDIR /build

# Установка базовых утилит компиляции при необходимости сборки C-расширений
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Создаем изолированное виртуальное окружение
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Кэширование слоев: сначала копируем только файл зависимостей
COPY requirements.txt .

# Устанавливаем зависимости без сохранения кэша wheel-пакетов
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt


# ==============================================================================
# Этап 2: Финальный легковесный runtime-образ (Runner stage)
# ==============================================================================
FROM python:3.11-slim AS runner

# Метаданные образа
LABEL maintainer="SelfStorage Hub Team" \
      version="1.0.0" \
      description="REST API маркетплейс-платформы SelfStorage Hub"

WORKDIR /app

# Настройка переменных окружения для Python
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH="/app" \
    PATH="/opt/venv/bin:$PATH" \
    APP_HOST="0.0.0.0" \
    APP_PORT=8000

# Установка curl для выполнения healthcheck и сетевой диагностики
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Создание непривилегированного пользователя для безопасного запуска (non-root)
RUN groupadd -g 10001 appgroup && \
    useradd -u 10001 -g appgroup -s /bin/bash -m appuser

# Копируем скомпилированные зависимости (virtualenv) из этапа сборки
COPY --from=builder /opt/venv /opt/venv

# Копируем исходный код приложения с назначением прав владельца
COPY --chown=appuser:appgroup cmd/ ./cmd/
COPY --chown=appuser:appgroup internal/ ./internal/

# Переключаемся на непривилегированного пользователя
USER appuser

# Декларируем рабочий сетевой порт приложения
EXPOSE 8000

# Проверка работоспособности сервиса внутри контейнера
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:${APP_PORT}/api/v1/health || exit 1

# Команда запуска серверного приложения
CMD ["python", "cmd/app/main.py"]
