
import os
import logging

from fastapi import APIRouter, Depends, HTTPException

from app.core.dependencies import get_current_user
from app.core.security import create_access_token
from app.models import User
from app.schemas.genie import (
    GenieChatRequest,
    GenieApprovalRequest,
)
from app.agent.service import run_agent
from app.agent.mcp_client import connect_mcp, decode_tool_result

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/genie", tags=["Genie Agent"])


@router.post("/chat")
async def genie_chat(
    request: GenieChatRequest,
    current_user: User = Depends(get_current_user),
):
    token = create_access_token(current_user.id)

    try:
        return await run_agent(
            message=request.message,
            history=request.history,
            access_token=token,
        )
    except Exception:
        logger.exception("Genie chat failed for user %s", current_user.id)
        raise HTTPException(
            status_code=502,
            detail="Genie is temporarily unavailable. Please try again.",
        )


@router.post("/approve")
async def approve_checkout(
    request: GenieApprovalRequest,
    current_user: User = Depends(get_current_user),
):
    token = create_access_token(current_user.id)
    server_url = os.getenv(
        "MCP_SERVER_URL",
        "http://127.0.0.1:8000/mcp",
    )

    try:
        async with connect_mcp(token, server_url) as session:
            result = await session.call_tool(
                "place_order",
                arguments={
                    "delivery_address": request.delivery_address,
                    "confirmation_id": request.confirmation_token,
                },
            )
            return decode_tool_result(result)

    except Exception:
        logger.exception(
            "Checkout approval failed for user %s",
            current_user.id,
        )
        raise HTTPException(
            status_code=400,
            detail="Checkout could not be completed. Check the confirmation and cart.",
        )
