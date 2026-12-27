
def prepare_checkout(client, auth_headers):
    return client.post(
        "/orders/prepare",
        headers=auth_headers,
        json={
            "delivery_address": "Test Address, Chennai"
        },
    )


def create_test_order(client, auth_headers):
    preview = prepare_checkout(client, auth_headers)

    assert preview.status_code == 200

    confirmation_token = preview.json()["confirmation_token"]

    checkout = client.post(
        "/orders/checkout",
        headers=auth_headers,
        json={
            "delivery_address": "Test Address, Chennai",
            "confirmation_token": confirmation_token,
        },
    )

    assert checkout.status_code == 201

    return checkout.json()


def test_prepare_checkout(
    client,
    auth_headers,
    populated_cart,
):
    response = prepare_checkout(client, auth_headers)

    assert response.status_code == 200

    data = response.json()

    assert data["restaurant_id"] == "T001"
    assert data["total_amount"] == "342.00"
    assert data["currency"] == "INR"
    assert "confirmation_token" in data


def test_checkout_creates_order(
    client,
    auth_headers,
    populated_cart,
):
    order = create_test_order(client, auth_headers)

    assert order["status"] == "PLACED"
    assert order["total_amount"] == "342.00"
    assert order["items"][0]["quantity"] == 3


def test_checkout_with_invalid_token(
    client,
    auth_headers,
    populated_cart,
):
    response = client.post(
        "/orders/checkout",
        headers=auth_headers,
        json={
            "delivery_address": "Test Address, Chennai",
            "confirmation_token": "invalid-token-value-123456",
        },
    )

    assert response.status_code == 400


def test_checkout_with_empty_cart(
    client,
    auth_headers,
):
    response = prepare_checkout(client, auth_headers)

    assert response.status_code == 400
    assert response.json()["detail"] == "Your cart is empty."


def test_complete_order_lifecycle(
    client,
    auth_headers,
    populated_cart,
):
    order = create_test_order(client, auth_headers)

    order_id = order["id"]

    expected_statuses = [
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
    ]

    for expected_status in expected_statuses:
        response = client.post(
            f"/orders/{order_id}/advance",
            headers=auth_headers,
        )

        assert response.status_code == 200
        assert response.json()["status"] == expected_status


def test_cannot_advance_delivered_order(
    client,
    auth_headers,
    populated_cart,
):
    order = create_test_order(client, auth_headers)

    for _ in range(4):
        response = client.post(
            f"/orders/{order['id']}/advance",
            headers=auth_headers,
        )

        assert response.status_code == 200

    response = client.post(
        f"/orders/{order['id']}/advance",
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Order is already delivered."


def test_get_order(
    client,
    auth_headers,
    populated_cart,
):
    order = create_test_order(client, auth_headers)

    response = client.get(
        f"/orders/{order['id']}",
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["id"] == order["id"]


def test_list_orders(
    client,
    auth_headers,
    populated_cart,
):
    create_test_order(client, auth_headers)

    response = client.get(
        "/orders/",
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_nonexistent_order(
    client,
    auth_headers,
):
    response = client.get(
        "/orders/99999",
        headers=auth_headers,
    )

    assert response.status_code == 404


def test_other_user_cannot_access_order(
    client,
    auth_headers,
    populated_cart,
    second_user,
):
    order = create_test_order(client, auth_headers)

    from app.core.security import create_access_token

    other_token = create_access_token(second_user.id)

    response = client.get(
        f"/orders/{order['id']}",
        headers={
            "Authorization": f"Bearer {other_token}"
        },
    )

    assert response.status_code == 404
