
import csv
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert

from app.db.database import SessionLocal
from app.models import Restaurant, Dish


DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def read_csv(filename):
    file_path = DATA_DIR / filename

    with open(file_path, "r", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def to_bool(value):
    return value.strip().lower() == "true"


def seed_restaurants(db):
    rows = read_csv("restaurants.csv")

    restaurants = [
        {
            "id": row["id"],
            "name": row["name"],
            "city": row["city"],
            "cuisine": row["cuisine"],
            "description": row["description"],
            "lat": float(row["lat"]),
            "lng": float(row["lng"]),
            "rating": float(row["rating"]),
            "open_hours": row["open_hours"],
            "is_open": to_bool(row["is_open"]),
            "price_band": int(row["price_band"]),
        }
        for row in rows
    ]

    stmt = insert(Restaurant).values(restaurants)

    stmt = stmt.on_conflict_do_update(
        index_elements=["id"],
        set_={
            column: getattr(stmt.excluded, column)
            for column in restaurants[0]
            if column != "id"
        },
    )

    db.execute(stmt)
    print(f"Restaurants processed: {len(restaurants)}")


def seed_dishes(db):
    rows = read_csv("dishes.csv")

    dishes = [
        {
            "id": row["id"],
            "restaurant_id": row["restaurant_id"],
            "name": row["name"],
            "veg_type": row["veg_type"],
            "jain_friendly": to_bool(row["jain_friendly"]),
            "spice_level": int(row["spice_level"]),
            "allergens": [
                item.strip()
                for item in row["allergens"].split(";")
                if item.strip()
            ],
            "price": int(row["price"]),
            "prep_minutes": int(row["prep_minutes"]),
            "rating": float(row["rating"]),
        }
        for row in rows
    ]

    stmt = insert(Dish).values(dishes)

    stmt = stmt.on_conflict_do_update(
        index_elements=["id"],
        set_={
            column: getattr(stmt.excluded, column)
            for column in dishes[0]
            if column != "id"
        },
    )

    db.execute(stmt)
    print(f"Dishes processed: {len(dishes)}")


def main():
    db = SessionLocal()

    try:
        print("Starting Twiggy Genie dataset seeding...")

        seed_restaurants(db)
        seed_dishes(db)

        db.commit()

        print("\nDataset seeded successfully!")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
