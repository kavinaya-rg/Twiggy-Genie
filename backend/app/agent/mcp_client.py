
import json
import httpx

from contextlib import asynccontextmanager
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


@asynccontextmanager
async def connect_mcp(access_token: str, server_url: str):
    headers = {
        "Authorization": f"Bearer {access_token}"
    }

    async with httpx.AsyncClient(
        headers=headers,
        timeout=60.0,
    ) as http_client:

        async with streamable_http_client(
            server_url,
            http_client=http_client,
        ) as (read_stream, write_stream):

            async with ClientSession(
                read_stream,
                write_stream,
            ) as session:

                await session.initialize()
                yield session


def decode_tool_result(result):
    if result.is_error:
        text = " ".join(getattr(item, "text", "") or "" for item in result.content)
        # The reason (closed, allergen, not found) lets Genie explain and recover.
        return {"error": text.split(": ", 1)[-1] or "The requested operation failed."}

    if result.structured_content:
        return result.structured_content

    for item in result.content:
        if getattr(item, "text", None):
            try:
                return json.loads(item.text)
            except json.JSONDecodeError:
                return item.text

    return {"message": "Tool executed without a response."}
