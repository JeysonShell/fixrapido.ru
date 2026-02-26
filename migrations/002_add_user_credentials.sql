ALTER TABLE users ADD COLUMN username TEXT;
ALTER TABLE users ADD COLUMN password TEXT;

UPDATE users
SET username = 'dispatcher', password = 'dispatcher123'
WHERE name = 'Dispatcher Anna' AND role = 'dispatcher';

UPDATE users
SET username = 'ivan', password = 'ivan123'
WHERE name = 'Master Ivan' AND role = 'master';

UPDATE users
SET username = 'petr', password = 'petr123'
WHERE name = 'Master Petr' AND role = 'master';

CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(username);
