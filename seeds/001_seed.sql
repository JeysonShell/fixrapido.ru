INSERT OR IGNORE INTO users (id, name, username, password, role, is_admin) VALUES
    (1, 'Диспетчер Анна', 'dispatcher', 'dispatcher123', 'dispatcher', 0),
    (2, 'Мастер Иван', 'ivan', 'ivan123', 'master', 0),
    (3, 'Мастер Петр', 'petr', 'petr123', 'master', 0),
    (4, 'Администратор', 'admin', 'admin123', 'dispatcher', 1);

UPDATE users SET username = 'dispatcher', password = 'dispatcher123' WHERE id = 1;
UPDATE users SET username = 'ivan', password = 'ivan123' WHERE id = 2;
UPDATE users SET username = 'petr', password = 'petr123' WHERE id = 3;
UPDATE users SET username = 'admin', password = 'admin123' WHERE id = 4;
UPDATE users SET name = 'Диспетчер Анна' WHERE id = 1;
UPDATE users SET name = 'Мастер Иван' WHERE id = 2;
UPDATE users SET name = 'Мастер Петр' WHERE id = 3;
UPDATE users SET name = 'Администратор' WHERE id = 4;
UPDATE users SET is_admin = 0 WHERE id IN (1, 2, 3);
UPDATE users SET is_admin = 1 WHERE id = 4;

INSERT INTO requests (client_name, phone, address, problem_text, status, assigned_to)
SELECT 'Иван Петров', '+79990001122', 'ул. Ленина, 10', 'Не включается холодильник', 'new', NULL
WHERE NOT EXISTS (SELECT 1 FROM requests WHERE client_name = 'Иван Петров');

INSERT INTO requests (client_name, phone, address, problem_text, status, assigned_to)
SELECT 'Мария Смирнова', '+79995556677', 'пр-т Мира, 5', 'Стиральная машина течет', 'assigned', 2
WHERE NOT EXISTS (SELECT 1 FROM requests WHERE client_name = 'Мария Смирнова');

INSERT INTO requests (client_name, phone, address, problem_text, status, assigned_to)
SELECT 'Олег Сидоров', '+79997778899', 'ул. Гагарина, 22', 'Шумит кондиционер', 'in_progress', 3
WHERE NOT EXISTS (SELECT 1 FROM requests WHERE client_name = 'Олег Сидоров');
