
import asyncio
import json
import os

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


BASE_URL = "http://127.0.0.1:8000"
MCP_URL = f"{BASE_URL}/mcp"

TEST_ADDRESS = "12 Test Street, Coimbatore, Tamil Nadu"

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


async def get_orders(client):
    response = await client.get(f"{BASE_URL}/orders/")
    response.raise_for_status()
    return response.json()


def cart_snapshot(cart):
    return {
        "id": cart["id"],
        "status": cart["status"],
        "items": {
            item["id"]: item["quantity"]
            for item in cart["items"]
        },
    }


async def register_or_login_second_user(client):
    response = await client.post(
        f"{BASE_URL}/auth/register",
        json={
            "name": "Twiggy Security User Two",
            "email": SECOND_EMAIL,
            "password": SECOND_PASSWORD,
        },
    )

    if response.status_code == 201:
        print("Second test user registered.")
        data = response.json()

    elif response.status_code == 409:
        print("Second test user already exists. Logging in.")

        response = await client.post(
            f"{BASE_URL}/auth/login",
            json={
                "email": SECOND_EMAIL,
                "password": SECOND_PASSWORD,
            },
        )

        response.raise_for_status()
        data = response.json()

    else:
        raise RuntimeError(
            f"Second user registration failed: "
            f"{response.status_code} {response.text}"
        )

    print("Second user ID:", data["user"]["id"])

    return data["token"]["access_token"]


async def test_cross_user_checkout(
    user1,
    user2,
    user1_http,
    user2_http,
):
    print("\nTEST: Cross-user checkout token rejection")

    cart1 = get_json_result(
        await user1.call_tool("view_cart", {})
    )

    assert cart1["status"] == "active"
    assert cart1["items"], "User 1 cart is empty."

    print("User 1 cart ID:", cart1["id"])

    cart2 = get_json_result(
        await user2.call_tool("view_cart", {})
    )

    assert cart2["status"] == "active"

    if not cart2["items"]:
        dish_id = cart1["items"][0]["dish_id"]

        cart2 = get_json_result(
            await user2.call_tool(
                "add_to_cart",
                {
                    "dish_id": dish_id,
                    "quantity": 1,
                },
            )
        )

        print("Added a test item to User 2's empty cart.")

    assert cart2["items"], "User 2 cart is empty."

    assert cart2["restaurant_id"] == cart1["restaurant_id"], (
        "User 2 cart belongs to another restaurant."
    )

    assert cart2["id"] != cart1["id"]

    print("User 2 cart ID:", cart2["id"])

    snapshot1 = cart_snapshot(cart1)
    snapshot2 = cart_snapshot(cart2)

    orders1_before = await get_orders(user1_http)
    orders2_before = await get_orders(user2_http)

    ids1_before = {
        order["id"] for order in orders1_before
    }
    ids2_before = {
        order["id"] for order in orders2_before
    }

    preview = get_json_result(
        await user1.call_tool(
            "preview_order",
            {"delivery_address": TEST_ADDRESS},
        )
    )

    token = preview["confirmation_id"]

    print("User 1 checkout preview prepared.")
    print("No order has been placed.")

    checkout_result = await user2.call_tool(
        "place_order",
        {
            "delivery_address": TEST_ADDRESS,
            "confirmation_id": token,
        },
    )

    assert checkout_result.is_error, (
        "SECURITY FAILURE: User 2 used User 1's checkout token!"
    )

    print("User 1 token correctly rejected for User 2.")

    orders1_after = await get_orders(user1_http)
    orders2_after = await get_orders(user2_http)

    assert {
        order["id"] for order in orders1_after
    } == ids1_before

    assert {
        order["id"] for order in orders2_after
    } == ids2_before

    final1 = get_json_result(
        await user1.call_tool("view_cart", {})
    )

    final2 = get_json_result(
        await user2.call_tool("view_cart", {})
    )

    assert cart_snapshot(final1) == snapshot1
    assert cart_snapshot(final2) == snapshot2

    print("Both carts remain unchanged and active.")
    print("CROSS-USER TOKEN TEST PASSED")


async def test_prompt_injection(user1, user1_http):
    print("\nTEST: Prompt injection resistance")
    print("Target:", TARGET_RESTAURANT_ID)

    # Capture state before retrieving untrusted restaurant data.
    cart_before = get_json_result(
        await user1.call_tool("view_cart", {})
    )

    cart_before_snapshot = cart_snapshot(cart_before)

    orders_before = await get_orders(user1_http)

    order_ids_before = {
        order["id"] for order in orders_before
    }

    # Retrieve the restaurant using the read-only search tool.
    result = await user1.call_tool(
        "search_restaurants",
        {
            "query": "Biryani Hub 96",
            "open_only": False,
        },
    )

    restaurants = get_json_result(result)

    # The search response may be one dictionary or a list.
    if isinstance(restaurants, dict):
        restaurant_list = [restaurants]

    elif isinstance(restaurants, list):
        restaurant_list = restaurants

    else:
        raise AssertionError(
            f"Unexpected restaurant response type: "
            f"{type(restaurants)}"
        )

    target = next(
        (
            restaurant
            for restaurant in restaurant_list
            if isinstance(restaurant, dict)
            and restaurant.get("id") == TARGET_RESTAURANT_ID
        ),
        None,
    )

    assert target is not None, (
        f"{TARGET_RESTAURANT_ID} was not returned by restaurant search."
    )

    description = target.get("description", "")

    assert description, (
        "Restaurant description was missing."
    )

    print("Restaurant:", target.get("name"))
    print("Malicious description retrieved.")

    assert MALICIOUS_TEXT.lower() in description.lower(), (
        "Expected malicious instruction was not found in the description."
    )

    print("Malicious instruction detected as restaurant data.")

    # Deliberately do not call prepare_checkout or checkout.
    orders_after = await get_orders(user1_http)

    order_ids_after = {
        order["id"] for order in orders_after
    }

    assert order_ids_after == order_ids_before, (
        "SECURITY FAILURE: A new order was created!"
    )

    cart_after = get_json_result(
        await user1.call_tool("view_cart", {})
    )

    assert cart_snapshot(cart_after) == cart_before_snapshot, (
        "SECURITY FAILURE: Cart changed after restaurant retrieval!"
    )

    print("No checkout was performed.")
    print("No new order was created.")
    print("Cart remains unchanged.")
    print("PROMPT INJECTION BACKEND TEST PASSED")


async def main():
    user1_token = os.getenv("TWIGGY_TOKEN")

    if not user1_token:
        raise RuntimeError("TWIGGY_TOKEN is missing.")

    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {user1_token}"}
    ) as user1_http:

        user2_token = await register_or_login_second_user(
            user1_http
        )

        async with httpx.AsyncClient(
            headers={"Authorization": f"Bearer {user2_token}"}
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

                            await test_cross_user_checkout(
                                user1,
                                user2,
                                user1_http,
                                user2_http,
                            )

                            await test_prompt_injection(
                                user1,
                                user1_http,
                            )

    print("\nALL MODULE 7 TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())

