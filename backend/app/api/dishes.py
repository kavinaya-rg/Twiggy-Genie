
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models import Dish
from app.schemas.dish import DishResponse


router = APIRouter(
    prefix="/dishes",
    tags=["Dishes"]
)


@router.get("/", response_model=list[DishResponse])
def search_dishes(
    q: str | None = None,
    restaurant_id: str | None = None,
    veg_type: str | None = None,
    max_price: int | None = Query(default=None, ge=0),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_prep_minutes: int | None = Query(default=None, ge=0),
    exclude_allergens: list[str] | None = Query(default=None),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Dish)

    if q:
        query = query.filter(Dish.name.ilike(f"%{q}%"))

    if restaurant_id:
        query = query.filter(Dish.restaurant_id == restaurant_id)

    if veg_type:
        normalized_veg = veg_type.strip().lower()

        if normalized_veg not in ("veg", "nonveg"):
            raise HTTPException(
                status_code=400,
                detail="veg_type must be 'veg' or 'nonveg'",
            )

        query = query.filter(Dish.veg_type == normalized_veg)

    if max_price is not None:
        query = query.filter(Dish.price <= max_price)

    if min_spice is not None:
        query = query.filter(Dish.spice_level >= min_spice)

    if max_prep_minutes is not None:
        query = query.filter(Dish.prep_minutes <= max_prep_minutes)

    if min_rating is not None:
        query = query.filter(Dish.rating >= min_rating)

    query = query.order_by(Dish.rating.desc(), Dish.id.asc())

    allergens_to_exclude = {
        allergen.strip().casefold()
        for allergen in (exclude_allergens or [])
        if allergen.strip()
    }

    # Without allergen filtering, let the database handle pagination.
    if not allergens_to_exclude:
        return query.offset(skip).limit(limit).all()

    # With allergen filtering, filter before applying pagination.
    # yield_per avoids loading the entire result set into memory.
    results = []
    matched_count = 0

    for dish in query.yield_per(200):
        dish_allergens = {
            str(allergen).strip().casefold()
            for allergen in (dish.allergens or [])
        }

        if allergens_to_exclude.intersection(dish_allergens):
            continue

        if matched_count < skip:
            matched_count += 1
            continue

        results.append(dish)
        matched_count += 1

        if len(results) >= limit:
            break

    return results
