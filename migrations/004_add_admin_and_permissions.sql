ALTER TABLE users ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0;

INSERT INTO users (name, username, password, role, is_admin)
SELECT 'Администратор', 'admin', 'admin123', 'dispatcher', 1
WHERE EXISTS (SELECT 1 FROM users LIMIT 1)
  AND NOT EXISTS (SELECT 1 FROM users WHERE username = 'admin');
