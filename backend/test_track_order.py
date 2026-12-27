
import asyncio
import os
import httpx

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main():
    token = os.environ.get("TWIGGY_TOKEN")

    if not token:
        raise RuntimeError("TWIGGY_TOKEN is not set.")

    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {token}"}
    ) as http_client:

        async with streamable_http_client(
            "http://127.0.0.1:8000/mcp",
            http_client=http_client,
        ) as (read_stream, write_stream):

            async with ClientSession(
                read_stream,
                write_stream,
            ) as session:

                await session.initialize()

                result = await session.call_tool(
                    "track_order",
                    {"order_id": 2},
                )

                for item in result.content:
                    print(item.text)


if __name__ == "__main__":
    asyncio.run(main())
