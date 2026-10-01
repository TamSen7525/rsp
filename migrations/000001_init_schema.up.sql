-- ==============================================================================
-- Миграция: 000001_init_schema.up.sql
-- Предметная область: SelfStorage Hub (Маркетплейс аренды складских боксов)
-- Таблицы в 3NF: users, warehouses, storage_boxes, rent_contracts, payments
-- ==============================================================================

-- 1. Таблица пользователей (Арендаторы, Арендодатели, Администраторы)
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'client'
        CHECK (role IN ('client', 'landlord', 'admin')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 2. Таблица складов (принадлежат арендодателям)
CREATE TABLE IF NOT EXISTS warehouses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id UUID NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name VARCHAR(150) NOT NULL,
    address VARCHAR(255) NOT NULL,
    working_hours VARCHAR(100) NOT NULL DEFAULT '08:00 - 22:00',
    is_active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 3. Таблица индивидуальных складских боксов (ячеек)
CREATE TABLE IF NOT EXISTS storage_boxes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    warehouse_id UUID NOT NULL REFERENCES warehouses (id) ON DELETE CASCADE,
    box_number VARCHAR(50) NOT NULL,
    volume_cbm NUMERIC(6, 2) NOT NULL CHECK (volume_cbm > 0),
    floor INT NOT NULL CHECK (floor >= 0),
    monthly_rate NUMERIC(10, 2) NOT NULL CHECK (monthly_rate >= 0),
    status VARCHAR(20) NOT NULL DEFAULT 'available'
        CHECK (status IN ('available', 'reserved', 'occupied', 'maintenance')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_warehouse_box_number UNIQUE (warehouse_id, box_number)
);

-- 4. Таблица договоров аренды ячеек
CREATE TABLE IF NOT EXISTS rent_contracts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    contract_number VARCHAR(50) NOT NULL UNIQUE,
    tenant_id UUID NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
    box_id UUID NOT NULL REFERENCES storage_boxes (id) ON DELETE RESTRICT,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    monthly_price NUMERIC(10, 2) NOT NULL CHECK (monthly_price >= 0),
    status VARCHAR(20) NOT NULL DEFAULT 'payment_pending'
        CHECK (status IN ('payment_pending', 'active', 'completed', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chk_contract_dates CHECK (end_date >= start_date)
);

-- 5. Таблица платежей по договорам аренды
CREATE TABLE IF NOT EXISTS payments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    contract_id UUID NOT NULL REFERENCES rent_contracts (id) ON DELETE CASCADE,
    amount NUMERIC(10, 2) NOT NULL CHECK (amount > 0),
    status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'succeeded', 'failed', 'refunded')),
    payment_method VARCHAR(50) NOT NULL DEFAULT 'bank_card',
    transaction_id VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ==============================================================================
-- Индексы на внешних ключах (PostgreSQL не создает их автоматически)
-- ==============================================================================
CREATE INDEX IF NOT EXISTS idx_warehouses_owner_id ON warehouses (owner_id);
CREATE INDEX IF NOT EXISTS idx_storage_boxes_warehouse_id ON storage_boxes (warehouse_id);
CREATE INDEX IF NOT EXISTS idx_rent_contracts_tenant_id ON rent_contracts (tenant_id);
CREATE INDEX IF NOT EXISTS idx_rent_contracts_box_id ON rent_contracts (box_id);
CREATE INDEX IF NOT EXISTS idx_payments_contract_id ON payments (contract_id);
