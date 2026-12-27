
import json
import os
import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.security import create_access_token
from app.db.database import get_db
from app.models import User
from app.schemas.genie import (
    GenieChatRequest,
    GenieApprovalRequest,
)
from app.agent.service import run_agent, stream_agent
from app.agent.mcp_client import connect_mcp, decode_tool_result

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/genie", tags=["Genie Agent"])


@router.post("/chat")
async def genie_chat(
    request: GenieChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user_id, profile = current_user.id, current_user.profile
    token = create_access_token(user_id)
    db.close()  # Do not hold a database connection while the model thinks.

    try:
        return await run_agent(
            message=request.message,
            history=request.history,
            access_token=token,
            profile=profile,
        )
    except Exception:
        logger.exception("Genie chat failed for user %s", user_id)
        raise HTTPException(
            status_code=502,
            detail="Genie is temporarily unavailable. Please try again.",
        )


@router.post("/chat/stream")
async def genie_chat_stream(
    request: GenieChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Server-sent events: text, tool_call, tool_result, then done or error."""
    token = create_access_token(current_user.id)
    profile = current_user.profile
    db.close()

    async def events():
        async for event in stream_agent(request.message, request.history, token, profile):
            yield f"data: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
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
            outcome = decode_tool_result(result)

    except Exception:
        logger.exception("Checkout approval failed for user %s", current_user.id)
        raise HTTPException(
            status_code=502,
            detail="Checkout could not be completed. Please try again.",
        )

    if "error" in outcome:
        raise HTTPException(status_code=400, detail=outcome["error"])
    return outcome
