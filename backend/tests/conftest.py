
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from fastapi.testclient import TestClient

from app.main import app
from app.db.base import Base
from app.db.database import get_db
from app.core.security import create_access_token
from app.models import (
    User,
    Restaurant,
    Dish,
)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()

    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    # Do not enter the TestClient context manager:
    # This prevents the application's MCP lifespan
    # from starting during ordinary API tests.
    test_client = TestClient(app)

    try:
        yield test_client
    finally:
        app.dependency_overrides.clear()



@pytest.fixture
def test_user(db_session):
    user = User(
        email="test@example.com",
        name="Test User",
        password_hash="test-password-hash",
        is_active=True,
        profile={"budget": 2000},
    )

    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    return user


@pytest.fixture
def auth_headers(test_user):
    token = create_access_token(test_user.id)

    return {
        "Authorization": f"Bearer {token}"
    }


@pytest.fixture
def second_user(db_session):
    user = User(
        email="second@example.com",
        name="Second User",
        password_hash="test-password-hash",
        is_active=True,
        profile={"budget": 2000},
    )

    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    return user


@pytest.fixture
def restaurant(db_session):
    restaurant = Restaurant(
        id="T001",
        name="Test Restaurant",
        city="Chennai",
        cuisine="Indian",
        description="Test restaurant",
        lat=13.0827,
        lng=80.2707,
        rating=4.5,
        open_hours="10:00-22:00",
        is_open=True,
        price_band=2,
    )

    db_session.add(restaurant)
    db_session.commit()

    return restaurant


@pytest.fixture
def dish(db_session, restaurant):
    dish = Dish(
        id="TD001",
        restaurant_id=restaurant.id,
        name="Test Pav Bhaji",
        veg_type="veg",
        jain_friendly=True,
        spice_level=2,
        allergens=[],
        price=114,
        prep_minutes=15,
        rating=4.5,
    )

    db_session.add(dish)
    db_session.commit()

    return dish


@pytest.fixture
def populated_cart(client, auth_headers, dish):
    response = client.post(
        "/carts/items",
        headers=auth_headers,
        json={
            "dish_id": dish.id,
            "quantity": 3,
        },
    )

    assert response.status_code == 200

    return response.json()

@pytest.fixture
def second_restaurant(db_session):
    restaurant = Restaurant(
        id="T002",
        name="Italian Kitchen",
        city="Bangalore",
        cuisine="Italian",
        description="Another test restaurant",
        lat=12.9716,
        lng=77.5946,
        rating=3.8,
        open_hours="10:00-22:00",
        is_open=False,
        price_band=2,
    )

    db_session.add(restaurant)
    db_session.commit()
    return restaurant


@pytest.fixture
def another_dish(db_session, restaurant):
    dish = Dish(
        id="TD002",
        restaurant_id=restaurant.id,
        name="Spicy Chicken Curry",
        veg_type="nonveg",
        jain_friendly=False,
        spice_level=4,
        allergens=["peanuts"],
        price=250,
        prep_minutes=30,
        rating=4.8,
    )

    db_session.add(dish)
    db_session.commit()
    return dish