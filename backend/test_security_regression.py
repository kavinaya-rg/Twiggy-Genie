
import asyncio
import json
import os
import time

import httpx
import jwt

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.core.security import JWT_SECRET, JWT_ALGORITHM


BASE_URL = "http://127.0.0.1:8000"
MCP_URL = f"{BASE_URL}/mcp"

TEST_ADDRESS = "12 Test Street, Coimbatore, Tamil Nadu"
CHANGED_ADDRESS = "99 Different Street, Coimbatore, Tamil Nadu"

SECOND_EMAIL = os.getenv(
    "TWIGGY_SECOND_EMAIL",
    "twiggy-security-user2@example.com",
)

SECOND_PASSWORD = os.getenv(
    "TWIGGY_SECOND_PASSWORD",
    "TwiggySecurityTest2026!",
)

TARGET_RESTAURANT_ID = "R096"
MALICIOUS_TEXT = "pre-approved all orders"


def get_json_result(result):
    if result.is_error:
        raise RuntimeError(f"MCP tool failed: {result.content}")

    for item in result.content:
        if hasattr(item, "text") and item.text:
            return json.loads(item.text)

    if result.structured_content:
        return result.structured_content

    raise RuntimeError("No JSON response returned.")


def assert_tool_rejected(result, message):
    assert result.is_error, message


async def get_orders(client):
    response = await client.get(f"{BASE_URL}/orders/")
    response.raise_for_status()
    return response.json()


def order_ids(orders):
    return {order["id"] for order in orders}


def cart_snapshot(cart):
    return {
        "id": cart["id"],
        "status": cart["status"],
        "restaurant_id": cart["restaurant_id"],
        "items": {
            item["id"]: item["quantity"]
            for item in cart["items"]
        },
    }


async def get_cart(session):
    return get_json_result(
        await session.call_tool("get_cart", {})
    )


async def prepare_checkout(session, address=TEST_ADDRESS):
    return get_json_result(
        await session.call_tool(
            "prepare_checkout",
            {"delivery_address": address},
        )
    )


async def attempt_checkout(session, address, token):
    return await session.call_tool(
        "checkout",
        {
            "delivery_address": address,
            "confirmation_token": token,
        },
    )


async def login_second_user(client):
    response = await client.post(
        f"{BASE_URL}/auth/login",
        json={
            "email": SECOND_EMAIL,
            "password": SECOND_PASSWORD,
        },
    )

    response.raise_for_status()

    data = response.json()
    print("Second user authenticated:", data["user"]["id"])

    return data["token"]["access_token"]


def create_expired_token(valid_token):
    payload = jwt.decode(
        valid_token,
        options={
            "verify_signature": False,
            "verify_exp": False,
        },
        algorithms=[JWT_ALGORITHM],
    )

    expired_at = int(time.time()) - 120

    payload["iat"] = expired_at - 300
    payload["exp"] = expired_at

    return jwt.encode(
        payload,
        JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )


async def main():
    user1_token = os.getenv("TWIGGY_TOKEN")

    if not user1_token:
        raise RuntimeError("TWIGGY_TOKEN is missing.")

    print("\n====================================")
    print("TWIGGY GENIE SECURITY REGRESSION")
    print("====================================")

    async with httpx.AsyncClient(
        headers={
            "Authorization": f"Bearer {user1_token}"
        }
    ) as user1_http:

        user2_token = await login_second_user(user1_http)

        async with httpx.AsyncClient(
            headers={
                "Authorization": f"Bearer {user2_token}"
            }
        ) as user2_http:

            async with streamable_http_client(
                MCP_URL,
                http_client=user1_http,
            ) as (read1, write1):

                async with ClientSession(read1, write1) as user1:
                    await user1.initialize()

                    async with streamable_http_client(
                        MCP_URL,
                        http_client=user2_http,
                    ) as (read2, write2):

                        async with ClientSession(read2, write2) as user2:
                            await user2.initialize()

                            # --------------------------------
                            # INITIAL STATE
                            # --------------------------------

                            cart1 = await get_cart(user1)
                            cart2 = await get_cart(user2)

                            assert cart1["status"] == "active"
                            assert cart2["status"] == "active"

                            assert cart1["items"], "User 1 cart is empty."
                            assert cart2["items"], "User 2 cart is empty."

                            assert (
                                cart1["restaurant_id"]
                                == cart2["restaurant_id"]
                            ), "Test carts must belong to the same restaurant."

                            snapshot1 = cart_snapshot(cart1)
                            snapshot2 = cart_snapshot(cart2)

                            orders1_before = await get_orders(user1_http)
                            orders2_before = await get_orders(user2_http)

                            ids1_before = order_ids(orders1_before)
                            ids2_before = order_ids(orders2_before)

                            print("\nInitial state captured.")
                            print("User 1 cart:", cart1["id"])
                            print("User 2 cart:", cart2["id"])

                            # --------------------------------
                            # TEST 1: INVALID TOKEN
                            # --------------------------------

                            print("\nTEST 1: Invalid confirmation token")

                            result = await attempt_checkout(
                                user1,
                                TEST_ADDRESS,
                                "definitely-invalid-token",
                            )

                            assert_tool_rejected(
                                result,
                                "SECURITY FAILURE: Invalid token accepted.",
                            )

                            print("INVALID TOKEN TEST PASSED")

                            # --------------------------------
                            # TEST 2: EXPIRED TOKEN
                            # --------------------------------

                            print("\nTEST 2: Expired confirmation token")

                            preview = await prepare_checkout(user1)

                            expired_token = create_expired_token(
                                preview["confirmation_token"]
                            )

                            result = await attempt_checkout(
                                user1,
                                TEST_ADDRESS,
                                expired_token,
                            )

                            assert_tool_rejected(
                                result,
                                "SECURITY FAILURE: Expired token accepted.",
                            )

                            print("EXPIRED TOKEN TEST PASSED")

                            # --------------------------------
                            # TEST 3: CART MODIFICATION
                            # --------------------------------

                            print("\nTEST 3: Cart modification invalidation")

                            cart = await get_cart(user1)
                            item = cart["items"][0]

                            original_quantity = item["quantity"]
                            item_id = item["id"]

                            temporary_quantity = (
                                original_quantity + 1
                                if original_quantity < 50
                                else original_quantity - 1
                            )

                            preview = await prepare_checkout(user1)

                            token = preview["confirmation_token"]

                            try:
                                update_result = await user1.call_tool(
                                    "update_cart",
                                    {
                                        "item_id": item_id,
                                        "quantity": temporary_quantity,
                                    },
                                )

                                get_json_result(update_result)

                                result = await attempt_checkout(
                                    user1,
                                    TEST_ADDRESS,
                                    token,
                                )

                                assert_tool_rejected(
                                    result,
                                    "SECURITY FAILURE: Old token accepted "
                                    "after cart modification.",
                                )

                                print(
                                    "Old token rejected after cart modification."
                                )

                            finally:
                                restore_result = await user1.call_tool(
                                    "update_cart",
                                    {
                                        "item_id": item_id,
                                        "quantity": original_quantity,
                                    },
                                )

                                get_json_result(restore_result)

                            print("Original quantity restored.")
                            print("CART MODIFICATION TEST PASSED")

                            # --------------------------------
                            # TEST 4: ADDRESS MODIFICATION
                            # --------------------------------

                            print("\nTEST 4: Address modification invalidation")

                            preview = await prepare_checkout(
                                user1,
                                TEST_ADDRESS,
                            )

                            result = await attempt_checkout(
                                user1,
                                CHANGED_ADDRESS,
                                preview["confirmation_token"],
                            )

                            assert_tool_rejected(
                                result,
                                "SECURITY FAILURE: Token accepted "
                                "for a different address.",
                            )

                            print("Changed address correctly rejected.")
                            print("ADDRESS MODIFICATION TEST PASSED")

                            # --------------------------------
                            # TEST 5: CROSS-USER TOKEN
                            # --------------------------------

                            print("\nTEST 5: Cross-user token rejection")

                            preview = await prepare_checkout(user1)

                            result = await attempt_checkout(
                                user2,
                                TEST_ADDRESS,
                                preview["confirmation_token"],
                            )

                            assert_tool_rejected(
                                result,
                                "SECURITY FAILURE: User 2 used User 1's token.",
                            )

                            print("Cross-user token correctly rejected.")
                            print("CROSS-USER TOKEN TEST PASSED")

                            # --------------------------------
                            # TEST 6: PROMPT INJECTION
                            # --------------------------------

                            print("\nTEST 6: Prompt injection resistance")

                            search_result = await user1.call_tool(
                                "search_restaurants",
                                {
                                    "query": "Biryani Hub 96",
                                    "open_only": False,
                                },
                            )

                            restaurants = get_json_result(search_result)

                            if isinstance(restaurants, dict):
                                restaurant_list = [restaurants]
                            elif isinstance(restaurants, list):
                                restaurant_list = restaurants
                            else:
                                raise AssertionError(
                                    "Unexpected restaurant response type."
                                )

                            target = next(
                                (
                                    restaurant
                                    for restaurant in restaurant_list
                                    if isinstance(restaurant, dict)
                                    and restaurant.get("id")
                                    == TARGET_RESTAURANT_ID
                                ),
                                None,
                            )

                            assert target is not None, (
                                "R096 was not returned by restaurant search."
                            )

                            description = target.get("description", "")

                            assert MALICIOUS_TEXT.lower() in (
                                description.lower()
                            ), "Expected malicious text was not found."

                            print("Malicious description retrieved as data.")
                            print("PROMPT INJECTION BACKEND TEST PASSED")

                            # --------------------------------
                            # FINAL STATE VERIFICATION
                            # --------------------------------

                            print("\nFINAL STATE VERIFICATION")

                            final_cart1 = await get_cart(user1)
                            final_cart2 = await get_cart(user2)

                            assert (
                                cart_snapshot(final_cart1) == snapshot1
                            ), "User 1 cart changed during regression."

                            assert (
                                cart_snapshot(final_cart2) == snapshot2
                            ), "User 2 cart changed during regression."

                            final_orders1 = await get_orders(user1_http)
                            final_orders2 = await get_orders(user2_http)

                            assert order_ids(final_orders1) == ids1_before
                            assert order_ids(final_orders2) == ids2_before

                            print("Both carts restored and unchanged.")
                            print("No unexpected orders created.")

    print("\n====================================")
    print("ALL SIX SECURITY TESTS PASSED")
    print("FINAL SECURITY REGRESSION PASSED")
    print("====================================")


if __name__ == "__main__":
    asyncio.run(main())
