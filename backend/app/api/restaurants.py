
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.models import Dish
from app.schemas.dish import DishResponse

from app.db.database import get_db
from app.models import Restaurant
from app.schemas.restaurant import RestaurantResponse


router = APIRouter(
    prefix="/restaurants",
    tags=["Restaurants"]
)


@router.get("/", response_model=list[RestaurantResponse])
def search_restaurants(
    q: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = Query(default=None, ge=0, le=5),
    is_open: bool | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Restaurant)

    if q:
        query = query.filter(Restaurant.name.ilike(f"%{q}%"))

    if city:
        query = query.filter(Restaurant.city.ilike(f"%{city}%"))

    if cuisine:
        query = query.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))

    if min_rating is not None:
        query = query.filter(Restaurant.rating >= min_rating)

    if is_open is not None:
        query = query.filter(Restaurant.is_open == is_open)

    return (
        query.order_by(Restaurant.rating.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/{restaurant_id}/menu", response_model=list[DishResponse])
def get_restaurant_menu(
    restaurant_id: str,
    db: Session = Depends(get_db),
):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found",
        )

    dishes = (
        db.query(Dish)
        .filter(Dish.restaurant_id == restaurant_id)
        .order_by(Dish.rating.desc())
        .all()
    )

    return dishes
