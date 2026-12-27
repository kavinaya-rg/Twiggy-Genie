import asyncio
import os
import httpx

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

EXPECTED = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}

async def main():
    token = os.getenv("TWIGGY_TOKEN")

    if not token:
        raise RuntimeError("TWIGGY_TOKEN is missing.")

    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {token}"}
    ) as client:
        async with streamable_http_client(
            "http://127.0.0.1:8000/mcp",
            http_client=client,
        ) as (read, write):

            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.list_tools()

                actual = {tool.name for tool in result.tools}

                print("\nEXPOSED MCP TOOLS:")
                for name in sorted(actual):
                    print(" +", name)

                print("\nMISSING:", sorted(EXPECTED - actual))
                print("EXTRA:", sorted(actual - EXPECTED))

                if EXPECTED - actual:
                    raise RuntimeError("Required MCP tools are missing.")

                print("\nALL EIGHT REQUIRED TOOLS VERIFIED.")

asyncio.run(main())
