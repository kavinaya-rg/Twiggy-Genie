from typing import Literal

from pydantic import BaseModel, Field

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]


class Profile(BaseModel):
    address: str = Field(default="", max_length=500)
    city: str = Field(default="", max_length=100)
    diet: Diet | None = None
    allergens: list[str] = Field(default_factory=list, max_length=30)
    budget: int | None = Field(default=None, ge=1, le=100000)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
