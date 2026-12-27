from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.search import find_dishes
from app.db.database import get_db
from app.schemas.dish import DishSearchResponse

router = APIRouter(prefix="/dishes", tags=["Dishes"])


@router.get("/", response_model=list[DishSearchResponse])
def search_dishes(
    q: str | None = None,
    restaurant_id: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    veg_type: str | None = None,
    jain_only: bool = False,
    max_price: int | None = Query(default=None, ge=0),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    max_prep_minutes: int | None = Query(default=None, ge=0),
    max_eta_minutes: int | None = Query(default=None, ge=0),
    exclude_allergens: list[str] | None = Query(default=None),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    open_only: bool = False,
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """ETA is measured from lat/lng when given, otherwise from the restaurant's city centre."""
    veg_type = veg_type.strip().lower() if veg_type else None
    if veg_type and veg_type not in ("veg", "egg", "nonveg"):
        raise HTTPException(
            status_code=400,
            detail="veg_type must be 'veg', 'egg' or 'nonveg'",
        )

    return find_dishes(
        db,
        q=q,
        restaurant_id=restaurant_id,
        city=city,
        cuisine=cuisine,
        veg_type=veg_type,
        jain_only=jain_only,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
        max_prep_minutes=max_prep_minutes,
        max_eta_minutes=max_eta_minutes,
        exclude_allergens=exclude_allergens,
        min_rating=min_rating,
        open_only=open_only,
        origin=(lat, lng) if lat is not None and lng is not None else None,
        skip=skip,
        limit=limit,
    )
