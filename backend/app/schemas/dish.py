from pydantic import BaseModel, ConfigDict


class DishResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float


class DishSearchResponse(DishResponse):
    restaurant_name: str
    city: str
    cuisine: str
    is_open: bool
    eta_minutes: int | None = None
