-- Расширение допустимых ролей пользователей для поддержки 'user' (ЛР №9)
ALTER TABLE users DROP CONSTRAINT IF EXISTS users_role_check;
ALTER TABLE users ADD CONSTRAINT users_role_check
    CHECK (role IN ('user', 'client', 'landlord', 'admin'));
ALTER TABLE users ALTER COLUMN role SET DEFAULT 'user';
