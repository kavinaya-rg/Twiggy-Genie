from pydantic import BaseModel, Field

from app.schemas.profile import Diet


class EvalProfile(BaseModel):
    diet: Diet
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=2, max_length=100)
    budget: int | None = Field(default=None, ge=1, le=100000)
