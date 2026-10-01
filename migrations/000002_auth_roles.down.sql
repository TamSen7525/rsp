-- Откат расширения ролей пользователей
UPDATE users SET role = 'client' WHERE role = 'user';
ALTER TABLE users DROP CONSTRAINT IF EXISTS users_role_check;
ALTER TABLE users ADD CONSTRAINT users_role_check
    CHECK (role IN ('client', 'landlord', 'admin'));
ALTER TABLE users ALTER COLUMN role SET DEFAULT 'client';
