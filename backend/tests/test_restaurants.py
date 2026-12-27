def test_get_all_restaurants(client, restaurant, second_restaurant):
    response = client.get("/restaurants/")

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_search_restaurant_by_name(client, restaurant):
    response = client.get("/restaurants/?q=Test")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == restaurant.id


def test_filter_restaurants_by_city(
    client, restaurant, second_restaurant
):
    response = client.get("/restaurants/?city=Chennai")

    assert response.status_code == 200
    assert all(
        item["city"] == "Chennai"
        for item in response.json()
    )


def test_filter_restaurants_by_cuisine(
    client, restaurant, second_restaurant
):
    response = client.get("/restaurants/?cuisine=Italian")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == second_restaurant.id


def test_filter_restaurants_by_min_rating(
    client, restaurant, second_restaurant
):
    response = client.get("/restaurants/?min_rating=4")

    assert response.status_code == 200
    assert all(
        item["rating"] >= 4
        for item in response.json()
    )


def test_filter_open_restaurants(
    client, restaurant, second_restaurant
):
    response = client.get("/restaurants/?is_open=true")

    assert response.status_code == 200
    assert all(item["is_open"] is True for item in response.json())


def test_restaurants_pagination(
    client, restaurant, second_restaurant
):
    response = client.get("/restaurants/?skip=0&limit=1")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_reject_invalid_rating(client):
    response = client.get("/restaurants/?min_rating=6")

    assert response.status_code == 422


def test_reject_invalid_limit(client):
    response = client.get("/restaurants/?limit=200")

    assert response.status_code == 422


def test_get_restaurant_menu(
    client, restaurant, dish, another_dish
):
    response = client.get(
        f"/restaurants/{restaurant.id}/menu"
    )

    assert response.status_code == 200

    items = response.json()

    assert len(items) == 2
    assert items[0]["id"] == another_dish.id
    assert items[1]["id"] == dish.id


def test_menu_for_nonexistent_restaurant(client):
    response = client.get("/restaurants/INVALID/menu")

    assert response.status_code == 404