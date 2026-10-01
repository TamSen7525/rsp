# Архитектурный отчет: SelfStorage Hub

> **Дисциплина:** Разработка серверных приложений  
> **Лабораторная работа №1:** Проектирование архитектуры серверного приложения и предметной области  
> **Лабораторная работа №2:** Проектирование REST API и составление спецификации OpenAPI 3.0 (Swagger)  

---

## 1. Название и краткое описание проекта

**SelfStorage Hub** — серверное приложение маркетплейс-платформы для аренды персональных ячеек (боксов) и сезонного хранения вещей (комплекты шин, велосипеды, мебель, спортинвентарь).

**Ключевая особенность архитектуры:** платформа выступает в роли **посреднической площадки (маркетплейса)**, а не сдает собственные площади напрямую. 
* Владельцы складских помещений (**Арендодатели**) регистрируют свои объекты, формируют номерной фонд боксов и назначают цены.
* **Клиенты (Арендаторы)** подбирают подходящие боксы в каталоге, заключают договоры аренды, ведут цифровую опись вещей и производят оплату через платформу.
* Платформа обеспечивает прозрачный биллинг, безопасность сделок, контроль доступа и удерживает комиссию за обслуживание.

---

## 2. Ролевая модель и список основных Use Cases

### Роли пользователей:
* **Клиент (Арендатор):**
  * Регистрация и авторизация в системе.
  * Поиск и просмотр доступных боксов на складах арендодателей (фильтрация по городу, объему и цене).
  * Оформление договора бронирования ячейки.
  * Составление и редактирование цифровой описи сданных вещей с фотографиями.
  * Онлайн-оплата ежемесячной аренды.
  * Расторжение договора / отмена бронирования.

* **Арендодатель (Владелец склада / ячеек):**
  * Регистрация склада (адрес, график работы, вместимость).
  * Добавление боксов в номерной фонд (номер, объём в м³, этаж, арендная ставка).
  * Управление статусами своих боксов (*Свободен, Занят, Забронирован, На обслуживании*).
  * Просмотр заключенных договоров по своим складам.
  * Получение арендных выплат за вычетом комиссии платформы.

* **Администратор платформы:**
  * Модерация складских объектов и пользователей.
  * Управление тарифами комиссии платформы.
  * Разрешение конфликтных ситуаций и просмотр общей аналитики сервиса.

---

## 3. Диаграмма C4 Containers (Уровень 2)

![C4 Container Diagram](./docs/diagrams/c4_containers.png)

```mermaid
C4Container
    title C4 Container Diagram — SelfStorage Hub Platform

    Person(client, "Клиент (Арендатор)", "Ищет боксы, арендует, ведет опись, оплачивает")
    Person(landlord, "Арендодатель", "Сдает свои склады/боксы, принимает вещи, получает доход")
    Person(admin, "Администратор платформы", "Модерирует платформу, настраивает комиссию")

    System_Boundary(c1, "SelfStorage Hub Platform") {
        Container(spa, "Web Client (SPA)", "React / TypeScript", "Единый интерфейс маркетплейса")
        Container(backend, "Backend Service", "Python (FastAPI)", "REST API, авторизация JWT, логика маркетплейса, биллинг")
        ContainerDb(db, "Database", "PostgreSQL", "Хранение данных в 3NF (UUID): пользователи, склады арендодателей, боксы, договоры, вещи, платежи")
        ContainerDb(redis, "Cache & Locks", "Redis", "Кэш свободных боксов, блокировка от овербукинга")
        Container(worker, "Background Worker", "Celery", "Фоновый биллинг, проверка сроков и рассылка уведомлений")
    }

    System_Ext(payment, "Платежный шлюз", "Прием платежей, сплитование комиссии платформы и выплат")

    Rel(client, spa, "Использует UI", "HTTPS")
    Rel(landlord, spa, "Использует UI", "HTTPS")
    Rel(admin, spa, "Использует UI", "HTTPS")
    Rel(spa, backend, "API-запросы", "JSON / HTTPS")
    Rel(backend, db, "Чтение / Запись", "SQL / TCP")
    Rel(backend, redis, "Кэш и блокировки брони", "TCP")
    Rel(backend, worker, "Фоновые задачи", "Queue")
    Rel(worker, db, "Обновление статусов договоров", "SQL / TCP")
    Rel(backend, payment, "Создание платежа, сплитование и Webhooks", "HTTPS")
```

---

## 4. ER-диаграмма базы данных (3NF) с описанием полей и связей

Все первичные (`PK`) и внешние (`FK`) ключи спроектированы с использованием формата **UUID**, что исключает уязвимости перебора числовых ID (Insecure Direct Object Reference) и упрощает распределенную генерацию идентификаторов.

### 4.1. Диаграмма сущностей (ERD)

![ERD Database Diagram](./docs/diagrams/erd_database.png)

```mermaid
erDiagram
    users ||--o{ warehouses : "владеет (арендодатель)"
    users ||--o{ rent_contracts : "заключает (арендатор)"
    warehouses ||--|{ storage_boxes : "содержит"
    storage_boxes ||--o{ rent_contracts : "сдается в аренду"
    rent_contracts ||--o{ stored_items : "включает вещи"
    rent_contracts ||--o{ payments : "оплачивается"

    users {
        uuid id PK
        varchar email UK
        varchar password_hash
        varchar full_name
        varchar phone
        varchar role
        timestamp created_at
    }

    warehouses {
        uuid id PK
        uuid owner_id FK
        varchar name
        varchar address
        varchar working_hours
        boolean is_active
    }

    storage_boxes {
        uuid id PK
        uuid warehouse_id FK
        varchar box_number
        decimal volume_cbm
        int floor
        decimal monthly_rate
        varchar status
    }

    rent_contracts {
        uuid id PK
        varchar contract_number UK
        uuid tenant_id FK
        uuid box_id FK
        date start_date
        date end_date
        decimal monthly_price
        varchar status
        timestamp created_at
    }

    stored_items {
        uuid id PK
        uuid contract_id FK
        varchar item_name
        varchar category
        decimal declared_value
        varchar photo_url
    }

    payments {
        uuid id PK
        uuid contract_id FK
        decimal amount
        decimal platform_fee
        varchar payment_method
        varchar status
        timestamp paid_at
    }
```

### 4.2. Описание таблиц, полей и ограничений

1. **`users` (Пользователи платформы):**
   * `id` (`UUID`, `PRIMARY KEY`) — уникальный глобальный идентификатор.
   * `email` (`VARCHAR(255)`, `NOT NULL, UNIQUE`) — электронная почта (логин).
   * `password_hash` (`VARCHAR(255)`, `NOT NULL`) — хэш пароля.
   * `full_name` (`VARCHAR(150)`, `NOT NULL`) — ФИО пользователя / наименование компании.
   * `phone` (`VARCHAR(30)`, `NOT NULL`) — контактный телефон.
   * `role` (`VARCHAR(20)`, `NOT NULL DEFAULT 'client'`) — роль (`'client'`, `'landlord'`, `'admin'`).
   * `created_at` (`TIMESTAMP`, `NOT NULL DEFAULT NOW()`) — дата регистрации.

2. **`warehouses` (Склады арендодателей):**
   * `id` (`UUID`, `PRIMARY KEY`) — идентификатор склада.
   * `owner_id` (`UUID`, `NOT NULL, FK -> users.id`) — ссылка на арендодателя (владельца склада).
   * `name` (`VARCHAR(100)`, `NOT NULL`) — наименование склада.
   * `address` (`VARCHAR(255)`, `NOT NULL`) — фактический адрес.
   * `working_hours` (`VARCHAR(50)`, `NOT NULL`) — график работы.
   * `is_active` (`BOOLEAN`, `NOT NULL DEFAULT TRUE`) — статус активности объекта.

3. **`storage_boxes` (Боксы / Ячейки):**
   * `id` (`UUID`, `PRIMARY KEY`) — идентификатор ячейки.
   * `warehouse_id` (`UUID`, `NOT NULL, FK -> warehouses.id`) — привязка к конкретному складу.
   * `box_number` (`VARCHAR(30)`, `NOT NULL`) — маркировка бокса (например, «B-12»).
   * `volume_cbm` (`NUMERIC(5,2)`, `NOT NULL CHECK (volume_cbm > 0)`) — объём в м³.
   * `floor` (`INTEGER`, `NOT NULL DEFAULT 1`) — этаж размещения.
   * `monthly_rate` (`NUMERIC(10,2)`, `NOT NULL CHECK (monthly_rate >= 0)`) — базовая цена в месяц.
   * `status` (`VARCHAR(20)`, `NOT NULL DEFAULT 'available'`) — `'available'`, `'reserved'`, `'occupied'`, `'maintenance'`.

4. **`rent_contracts` (Договоры аренды):**
   * `id` (`UUID`, `PRIMARY KEY`) — идентификатор договора.
   * `contract_number` (`VARCHAR(50)`, `NOT NULL, UNIQUE`) — номер соглашения.
   * `tenant_id` (`UUID`, `NOT NULL, FK -> users.id`) — клиент (арендатор).
   * `box_id` (`UUID`, `NOT NULL, FK -> storage_boxes.id`) — арендованный бокс.
   * `start_date` (`DATE`, `NOT NULL`) — дата начала аренды.
   * `end_date` (`DATE`, `NOT NULL CHECK (end_date >= start_date)`) — дата окончания аренды.
   * `monthly_price` (`NUMERIC(10,2)`, `NOT NULL`) — зафиксированная ставка аренды в месяц.
   * `status` (`VARCHAR(20)`, `NOT NULL DEFAULT 'active'`) — `'active'`, `'overdue'`, `'terminated'`.
   * `created_at` (`TIMESTAMP`, `NOT NULL DEFAULT NOW()`) — дата заключения сделки.

5. **`stored_items` (Опись имущества арендатора):**
   * `id` (`UUID`, `PRIMARY KEY`) — идентификатор вещи.
   * `contract_id` (`UUID`, `NOT NULL, FK -> rent_contracts.id`) — договор аренды.
   * `item_name` (`VARCHAR(200)`, `NOT NULL`) — описание вещи (например, «Шины Continental R18»).
   * `category` (`VARCHAR(50)`, `NOT NULL`) — категория (`tires`, `sports_gear`, `furniture`, `clothing`, `other`).
   * `declared_value` (`NUMERIC(10,2)`, `NULL CHECK (declared_value >= 0)`) — оценочная стоимость.
   * `photo_url` (`VARCHAR(500)`, `NULL`) — ссылка на фото в хранилище.

6. **`payments` (Платежи и взаиморасчеты):**
   * `id` (`UUID`, `PRIMARY KEY`) — идентификатор платежной операции.
   * `contract_id` (`UUID`, `NOT NULL, FK -> rent_contracts.id`) — оплачиваемый договор.
   * `amount` (`NUMERIC(10,2)`, `NOT NULL CHECK (amount > 0)`) — общая сумма платежа арендатора.
   * `platform_fee` (`NUMERIC(10,2)`, `NOT NULL DEFAULT 0.00`) — комиссия маркетплейса.
   * `payment_method` (`VARCHAR(30)`, `NOT NULL`) — способ оплаты (`'card'`, `'sbp'`).
   * `status` (`VARCHAR(20)`, `NOT NULL DEFAULT 'pending'`) — `'pending'`, `'succeeded'`, `'failed'`.
   * `paid_at` (`TIMESTAMP`, `NULL`) — дата и время подтверждения транзакции.

### 4.3. Связи и нормализация (3NF)
* **Связи:**
  * `users` 1 : N `warehouses` (один арендодатель может владеть несколькими складами).
  * `warehouses` 1 : N `storage_boxes` (один склад объединяет множество боксов).
  * `users` 1 : N `rent_contracts` (клиент может оформлять множество договоров аренды).
  * `storage_boxes` 1 : N `rent_contracts` (бокс сдается в аренду по договорам).
  * `rent_contracts` 1 : N `stored_items` (в договоре фиксируется опись вещей).
  * `rent_contracts` 1 : N `payments` (регулярные платежи по договору).
* **3-я нормальная форма:**
  * 1NF: все поля атомарны, в качестве ключей используются уникальные UUID.
  * 2NF: все атрибуты полностью функционально зависят от суррогатного первичного ключа `id`.
  * 3NF: отсутствуют транзитивные зависимости — данные арендодателя не дублируются в складах или боксах, данные клиента и имущества разделены по соответствующим сущностям.

---
