
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

class CheckoutRequest(BaseModel):
    delivery_address: str = Field(
        min_length=5,
        max_length=500
    )

    confirmation_token: str = Field(
        min_length=20,
        max_length=2000
    )

class CheckoutPreviewRequest(BaseModel):
    delivery_address: str = Field(
        min_length=5,
        max_length=500
    )

class OrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: Decimal

class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    restaurant_id: str
    status: str
    total_amount: Decimal
    delivery_address: str
    created_at: datetime
    items: list[OrderItemResponse]

    @field_validator("status", mode="before")
    @classmethod
    def upper_status(cls, value):
        return str(value).upper()
