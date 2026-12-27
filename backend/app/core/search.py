"""Dish search shared by the REST API and the MCP server."""

from sqlalchemy import and_
from sqlalchemy.orm import Session

from app.core.geo import eta_minutes
from app.core.guardrails import allergen_set, unsuitable_reason
from app.models import Dish, Restaurant
from app.schemas.dish import DishSearchResponse


# Words that describe a filter or a craving, never part of a dish name.
FILLER = {"spicy", "food", "dish", "dishes", "meal", "something", "vegetarian", "cheap", "best", "a"}


def _words(text: str) -> list[str]:
    # "paneer biryanis" should find "Paneer Biryani".
    return [
        w[:-1] if len(w) > 4 and w.endswith("s") else w
        for w in text.lower().split()
        if w not in FILLER
    ]


def find_dishes(
    db: Session,
    q: str | None = None,
    restaurant_id: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    veg_type: str | None = None,
    jain_only: bool = False,
    max_price: int | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    max_prep_minutes: int | None = None,
    max_eta_minutes: int | None = None,
    min_rating: float | None = None,
    open_only: bool = False,
    exclude_allergens: list[str] | None = None,
    profile: dict | None = None,
    origin: tuple[float, float] | None = None,
    skip: int = 0,
    limit: int = 100,
) -> list[DishSearchResponse]:
    """With a profile, dishes that break its diet or allergens are never returned."""
    query = db.query(Dish, Restaurant).join(Restaurant, Dish.restaurant_id == Restaurant.id)

    filters = [
        (restaurant_id, lambda v: Dish.restaurant_id == v),
        (city, lambda v: Restaurant.city.ilike(f"%{v}%")),
        (cuisine, lambda v: Restaurant.cuisine.ilike(f"%{v}%")),
        (veg_type, lambda v: Dish.veg_type == v),
        (jain_only or None, lambda v: Dish.jain_friendly.is_(True)),
        (open_only or None, lambda v: Restaurant.is_open.is_(True)),
        (max_price, lambda v: Dish.price <= v),
        (min_spice, lambda v: Dish.spice_level >= v),
        (max_spice, lambda v: Dish.spice_level <= v),
        (max_prep_minutes, lambda v: Dish.prep_minutes <= v),
        (min_rating, lambda v: Dish.rating >= v),
    ]
    for value, condition in filters:
        if value is not None and value != "":
            query = query.filter(condition(value))

    query = query.order_by(Dish.rating.desc(), Dish.id.asc())
    excluded = allergen_set(exclude_allergens)

    def collect(candidates):
        results, matched = [], 0
        for dish, restaurant in candidates.yield_per(200):
            if excluded & allergen_set(dish.allergens):
                continue
            if profile is not None and unsuitable_reason(profile, dish):
                continue
            eta = eta_minutes(dish.prep_minutes, restaurant, origin)
            if max_eta_minutes is not None and (eta is None or eta > max_eta_minutes):
                continue
            matched += 1
            if matched <= skip:
                continue
            results.append(
                DishSearchResponse(
                    **{c.name: getattr(dish, c.name) for c in Dish.__table__.columns},
                    restaurant_name=restaurant.name,
                    city=restaurant.city,
                    cuisine=restaurant.cuisine,
                    is_open=restaurant.is_open,
                    eta_minutes=eta,
                )
            )
            if len(results) >= limit:
                break
        return results

    words = _words(q or "")
    if not words:
        return collect(query)

    by_name = collect(query.filter(and_(*[Dish.name.ilike(f"%{w}%") for w in words])))
    if by_name or skip:
        return by_name
    # "chinese" or "dessert" is a cuisine, not a dish name.
    return collect(query.filter(and_(*[Restaurant.cuisine.ilike(f"%{w}%") for w in words])))
