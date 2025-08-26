import psycopg2


def create_db(conn):
    """
    Создаёт таблицы clients и phones.
    """
    with conn.cursor() as cur:
        # Таблица клиентов
        cur.execute("""
            CREATE TABLE IF NOT EXISTS clients (
                client_id SERIAL PRIMARY KEY,
                first_name VARCHAR(50) NOT NULL,
                last_name VARCHAR(50) NOT NULL,
                email VARCHAR(100) UNIQUE NOT NULL
            );
        """)
        # Таблица телефонов (связь один-ко-многим с клиентами)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS phones (
                phone_id SERIAL PRIMARY KEY,
                client_id INTEGER NOT NULL REFERENCES clients(client_id) ON DELETE CASCADE,
                phone VARCHAR(20) UNIQUE,
                CONSTRAINT unique_phone_per_client UNIQUE (client_id, phone)
            );
        """)
        conn.commit()
    print("База данных и таблицы созданы.")


def add_client(conn, first_name, last_name, email, phones=None):
    """
    Добавляет нового клиента. Телефоны могут быть списком.
    """
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO clients (first_name, last_name, email)
            VALUES (%s, %s, %s) RETURNING client_id;
        """, (first_name, last_name, email))
        client_id = cur.fetchone()[0]

        if phones:
            for phone in phones:
                if phone:  # Игнорируем пустые номера
                    cur.execute("""
                        INSERT INTO phones (client_id, phone)
                        VALUES (%s, %s);
                    """, (client_id, phone))
        conn.commit()
    print(f"Клиент {first_name} {last_name} добавлен с ID {client_id}.")
    return client_id


def add_phone(conn, client_id, phone):
    """
    Добавляет телефон существующему клиенту.
    """
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO phones (client_id, phone)
            VALUES (%s, %s)
            ON CONFLICT (phone) DO NOTHING;
        """, (client_id, phone))
        conn.commit()
    print(f"Телефон {phone} добавлен клиенту ID {client_id}.")


def change_client(conn, client_id, first_name=None, last_name=None, email=None, phones=None):
    """
    Изменяет данные клиента. Если переданы телефоны — заменяет все старые.
    """
    with conn.cursor() as cur:
        # Обновляем основные данные
        if first_name:
            cur.execute("UPDATE clients SET first_name=%s WHERE client_id=%s;", (first_name, client_id))
        if last_name:
            cur.execute("UPDATE clients SET last_name=%s WHERE client_id=%s;", (last_name, client_id))
        if email:
            cur.execute("UPDATE clients SET email=%s WHERE client_id=%s;", (email, client_id))

        # Если передан список телефонов — удаляем старые и добавляем новые
        if phones is not None:
            cur.execute("DELETE FROM phones WHERE client_id=%s;", (client_id,))
            for phone in phones:
                if phone:
                    cur.execute("""
                        INSERT INTO phones (client_id, phone)
                        VALUES (%s, %s);
                    """, (client_id, phone))

        conn.commit()
    print(f"Данные клиента ID {client_id} обновлены.")


def delete_phone(conn, client_id, phone):
    """
    Удаляет указанный телефон у клиента.
    """
    with conn.cursor() as cur:
        cur.execute("""
            DELETE FROM phones WHERE client_id=%s AND phone=%s;
        """, (client_id, phone))
        conn.commit()
        if cur.rowcount > 0:
            print(f"Телефон {phone} удалён у клиента ID {client_id}.")
        else:
            print(f"Телефон {phone} не найден у клиента ID {client_id}.")


def delete_client(conn, client_id):
    """
    Удаляет клиента и все его телефоны (каскадное удаление).
    """
    with conn.cursor() as cur:
        cur.execute("DELETE FROM clients WHERE client_id=%s;", (client_id,))
        conn.commit()
        print(f"Клиент с ID {client_id} удалён.")


def find_client(conn, first_name=None, last_name=None, email=None, phone=None):
    """
    Ищет клиента по одному или нескольким параметрам.
    Возвращает список клиентов с их телефонами.
    """
    with conn.cursor() as cur:
        query = """
            SELECT DISTINCT c.client_id, c.first_name, c.last_name, c.email, array_agg(p.phone) FILTER (WHERE p.phone IS NOT NULL) as phones
            FROM clients c
            LEFT JOIN phones p ON c.client_id = p.client_id
            WHERE 1=1
        """
        params = []

        if first_name:
            query += " AND c.first_name ILIKE %s"
            params.append(f"%{first_name}%")
        if last_name:
            query += " AND c.last_name ILIKE %s"
            params.append(f"%{last_name}%")
        if email:
            query += " AND c.email ILIKE %s"
            params.append(f"%{email}%")
        if phone:
            query += " AND p.phone = %s"
            params.append(phone)

        query += " GROUP BY c.client_id, c.first_name, c.last_name, c.email;"

        cur.execute(query, params)
        results = cur.fetchall()

        clients = []
        for row in results:
            client = {
                'id': row[0],
                'first_name': row[1],
                'last_name': row[2],
                'email': row[3],
                'phones': row[4] if row[4] is not None else []
            }
            clients.append(client)

        return clients


# === Демонстрация работы ===
if __name__ == "__main__":
    # Подключение к базе данных
    # Убедитесь, что БД 'clients_db' создана: CREATE DATABASE clients_db;
    with psycopg2.connect(database="clients_db", user="postgres", password="postgres") as conn:
        create_db(conn)

        # 1. Добавим клиентов
        id1 = add_client(conn, "Иван", "Иванов", "ivan@example.com", ["+79001112233", "+79001112244"])
        id2 = add_client(conn, "Мария", "Петрова", "maria@example.com", ["+79005556677"])
        id3 = add_client(conn, "Анна", "Сидорова", "anna@example.com")

        # 2. Добавим ещё один телефон клиенту
        add_phone(conn, id3, "+79009998877")

        # 3. Изменим данные клиента
        change_client(conn, id3, first_name="Анна-Мария", phones=["+79009998800", "+79009998811"])

        # 4. Удалим один телефон
        delete_phone(conn, id2, "+79005556677")

        # 5. Поиск клиента по имени
        print("\n🔍 Поиск по имени 'Иван':")
        result = find_client(conn, first_name="Иван")
        for c in result:
            print(c)

        print("\n🔍 Поиск по телефону '+79009998800':")
        result = find_client(conn, phone="+79009998800")
        for c in result:
            print(c)

        # 6. Удалим клиента
        delete_client(conn, id1)

        # Проверим, что осталось
        print("\n📋 Оставшиеся клиенты:")
        remaining = find_client(conn)
        for c in remaining:
            print(c)

    print("\n Программа завершена.")