
import asyncio
import os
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

    headers = {"Authorization": f"Bearer {token}"}

    async with streamable_http_client(
        "http://127.0.0.1:8000/mcp",
        http_client=None,
    ) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.list_tools()

            actual = {tool.name for tool in result.tools}

            print("\nEXPOSED MCP TOOLS:")
            for name in sorted(actual):
                print(" +", name)

            missing = EXPECTED - actual
            extra = actual - EXPECTED

            print("\nMISSING:", sorted(missing))
            print("EXTRA:", sorted(extra))

            if missing:
                raise RuntimeError("Competition MCP contract is incomplete.")

            print("\nREQUIRED EIGHT MCP TOOLS VERIFIED.")

asyncio.run(main())
