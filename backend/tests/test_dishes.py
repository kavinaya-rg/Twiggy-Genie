def test_get_all_dishes(client, dish, another_dish):
    response = client.get("/dishes/")

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_search_dish_by_name(client, dish, another_dish):
    response = client.get("/dishes/?q=Chicken")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == another_dish.id


def test_filter_dishes_by_restaurant(
    client, dish, another_dish, second_restaurant
):
    response = client.get(
        f"/dishes/?restaurant_id={dish.restaurant_id}"
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_filter_vegetarian_dishes(
    client, dish, another_dish
):
    response = client.get("/dishes/?veg_type=veg")

    assert response.status_code == 200
    assert all(
        item["veg_type"] == "veg"
        for item in response.json()
    )


def test_filter_nonvegetarian_dishes(
    client, dish, another_dish
):
    response = client.get("/dishes/?veg_type=nonveg")

    assert response.status_code == 200
    assert all(
        item["veg_type"] == "nonveg"
        for item in response.json()
    )


def test_reject_invalid_veg_type(client):
    response = client.get("/dishes/?veg_type=vegan")

    assert response.status_code == 400


def test_filter_dishes_by_max_price(
    client, dish, another_dish
):
    response = client.get("/dishes/?max_price=150")

    assert response.status_code == 200
    assert all(
        item["price"] <= 150
        for item in response.json()
    )


def test_filter_dishes_by_min_spice(
    client, dish, another_dish
):
    response = client.get("/dishes/?min_spice=3")

    assert response.status_code == 200
    assert all(
        item["spice_level"] >= 3
        for item in response.json()
    )


def test_filter_dishes_by_prep_time(
    client, dish, another_dish
):
    response = client.get("/dishes/?max_prep_minutes=20")

    assert response.status_code == 200
    assert all(
        item["prep_minutes"] <= 20
        for item in response.json()
    )


def test_filter_dishes_by_rating(
    client, dish, another_dish
):
    response = client.get("/dishes/?min_rating=4.7")

    assert response.status_code == 200
    assert all(
        item["rating"] >= 4.7
        for item in response.json()
    )


def test_reject_negative_price(client):
    response = client.get("/dishes/?max_price=-10")

    assert response.status_code == 422


def test_reject_invalid_spice_level(client):
    response = client.get("/dishes/?min_spice=6")

    assert response.status_code == 422


def test_dishes_are_sorted_by_rating(
    client, dish, another_dish
):
    response = client.get("/dishes/")

    assert response.status_code == 200

    items = response.json()

    assert items[0]["id"] == another_dish.id
    assert items[1]["id"] == dish.id
    

def test_exclude_single_allergen(client, dish, another_dish):
    response = client.get(
        "/dishes/?exclude_allergens=peanuts"
    )

    assert response.status_code == 200

    items = response.json()

    assert len(items) == 1
    assert items[0]["id"] == dish.id


def test_exclude_multiple_allergens(
    client, db_session, dish, another_dish
):
    from app.models import Dish

    almond_dish = Dish(
        id="TD003",
        restaurant_id=dish.restaurant_id,
        name="Almond Dessert",
        veg_type="veg",
        jain_friendly=False,
        spice_level=0,
        allergens=["almonds"],
        price=100,
        prep_minutes=10,
        rating=4.0,
    )

    db_session.add(almond_dish)
    db_session.commit()

    response = client.get(
        "/dishes/?exclude_allergens=peanuts"
        "&exclude_allergens=almonds"
    )

    assert response.status_code == 200

    ids = [item["id"] for item in response.json()]

    assert dish.id in ids
    assert another_dish.id not in ids
    assert almond_dish.id not in ids


def test_allergen_matching_is_case_insensitive(
    client, dish, another_dish
):
    response = client.get(
        "/dishes/?exclude_allergens=PEANUTS"
    )

    assert response.status_code == 200

    ids = [item["id"] for item in response.json()]

    assert another_dish.id not in ids
    assert dish.id in ids


def test_dishes_without_allergens_are_kept(
    client, dish, another_dish
):
    response = client.get(
        "/dishes/?exclude_allergens=peanuts"
    )

    assert response.status_code == 200

    ids = [item["id"] for item in response.json()]

    assert dish.id in ids


def test_empty_allergen_filter_returns_dishes(
    client, dish, another_dish
):
    response = client.get("/dishes/")

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_dish_pagination_limit(client, dish, another_dish):
    response = client.get("/dishes/?limit=1")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_dish_pagination_skip(client, dish, another_dish):
    response = client.get("/dishes/?skip=1")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_dish_pagination_with_allergen_filter(
    client, dish, another_dish
):
    response = client.get(
        "/dishes/?exclude_allergens=peanuts&limit=1"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == dish.id


def test_reject_invalid_dish_limit(client):
    response = client.get("/dishes/?limit=101")

    assert response.status_code == 422


def test_reject_negative_dish_skip(client):
    response = client.get("/dishes/?skip=-1")

    assert response.status_code == 422
