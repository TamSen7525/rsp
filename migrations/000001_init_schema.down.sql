-- ==============================================================================
-- Миграция: 000001_init_schema.down.sql
-- Откат схемы в порядке, строго обратном созданию (сначала дочерние таблицы)
-- ==============================================================================

DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS rent_contracts;
DROP TABLE IF EXISTS storage_boxes;
DROP TABLE IF EXISTS warehouses;
DROP TABLE IF EXISTS users;
