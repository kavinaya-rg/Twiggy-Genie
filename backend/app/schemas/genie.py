
from typing import Literal

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["user", "model"]
    text: str = Field(min_length=1, max_length=5000)


class GenieChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)
    history: list[ChatMessage] = Field(
        default_factory=list,
        max_length=20,
    )


class GenieApprovalRequest(BaseModel):
    delivery_address: str = Field(
        min_length=5,
        max_length=500,
    )
    confirmation_token: str = Field(
        min_length=1,
    )
