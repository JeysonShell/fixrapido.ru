def test_create_request_has_new_status(client, db_conn):
    response = client.post(
        "/requests/new",
        data={
            "clientName": "Тест Клиент",
            "phone": "+70000000000",
            "address": "Тестовый адрес",
            "problemText": "Тестовая проблема",
        },
        follow_redirects=False,
    )

    assert response.status_code == 302
    created = db_conn.execute(
        "SELECT status FROM requests WHERE client_name = ?",
        ("Тест Клиент",),
    ).fetchone()
    assert created is not None
    assert created["status"] == "new"


def test_take_request_conflict(client, db_conn):
    assigned = db_conn.execute(
        "SELECT id FROM requests WHERE status = 'assigned' AND assigned_to = 2 LIMIT 1"
    ).fetchone()
    assert assigned is not None
    request_id = assigned["id"]

    first = client.post(f"/api/requests/{request_id}/take", json={"masterId": 2})
    second = client.post(f"/api/requests/{request_id}/take", json={"masterId": 2})

    assert first.status_code == 200
    assert second.status_code == 409


def test_dispatcher_page_requires_auth(client):
    response = client.get("/dispatcher", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_staff_login_with_username_password(client):
    response = client.post(
        "/login",
        data={"username": "dispatcher", "password": "dispatcher123"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dispatcher")


def test_admin_login_redirects_to_admin_panel(client):
    response = client.post(
        "/login",
        data={"username": "admin", "password": "admin123"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin")

    redirect_response = client.get(response.headers["Location"], follow_redirects=False)
    assert redirect_response.status_code == 200
