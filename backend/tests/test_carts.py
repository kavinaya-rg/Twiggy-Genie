
def test_add_item_to_cart(
    client,
    auth_headers,
    dish,
):
    response = client.post(
        "/carts/items",
        headers=auth_headers,
        json={
            "dish_id": dish.id,
            "quantity": 3,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["items"]) == 1
    assert data["items"][0]["quantity"] == 3
    assert data["total_amount"] == "342.00"


def test_get_cart(
    client,
    auth_headers,
    populated_cart,
):
    response = client.get(
        "/carts/",
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1


def test_add_nonexistent_dish(
    client,
    auth_headers,
):
    response = client.post(
        "/carts/items",
        headers=auth_headers,
        json={
            "dish_id": "DOES_NOT_EXIST",
            "quantity": 1,
        },
    )

    assert response.status_code == 404


def test_reject_quantity_above_limit(
    client,
    auth_headers,
    dish,
):
    response = client.post(
        "/carts/items",
        headers=auth_headers,
        json={
            "dish_id": dish.id,
            "quantity": 51,
        },
    )

    assert response.status_code == 422


def test_clear_cart(
    client,
    auth_headers,
    populated_cart,
):
    response = client.delete(
        "/carts/",
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total_amount"] == "0.00"


def test_cart_requires_authentication(client):
    response = client.get("/carts/")

    assert response.status_code == 401
