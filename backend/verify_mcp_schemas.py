import asyncio
import os
import httpx

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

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

                for tool in result.tools:
                    print(f"\n{'=' * 55}")
                    print("TOOL:", tool.name)
                    print("DESCRIPTION:", tool.description)
                    print("INPUT SCHEMA:", tool.input_schema)

                print("\nALL TOOL SCHEMAS RETRIEVED.")

asyncio.run(main())
