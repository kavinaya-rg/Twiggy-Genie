
def test_missing_token(client):
    response = client.get("/orders/")

    assert response.status_code == 401


def test_invalid_token(client):
    response = client.get(
        "/orders/",
        headers={
            "Authorization": "Bearer invalid.jwt.token"
        },
    )

    assert response.status_code == 401


def test_authenticated_user_can_access_orders(
    client,
    auth_headers,
):
    response = client.get(
        "/orders/",
        headers=auth_headers,
    )

    assert response.status_code == 200


def test_inactive_user_cannot_login(client, db_session):
    from app.models import User
    from app.core.security import hash_password

    user = User(
        email="inactive@example.com",
        name="Inactive User",
        password_hash=hash_password("TestPassword123"),
        is_active=False,
        profile={},
    )

    db_session.add(user)
    db_session.commit()

    response = client.post(
        "/auth/login",
        json={
            "email": "inactive@example.com",
            "password": "TestPassword123",
        },
    )

    assert response.status_code == 403
