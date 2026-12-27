"""Connect to a running server as a real MCP client and check the contract and traps.

Usage: python -m evals.mcp_check [base_url]     (creates throwaway eval users)
"""

import asyncio
import json
import sys

import httpx

from app.agent.mcp_client import connect_mcp, decode_tool_result

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8000"
REQUIRED = {
    "search_restaurants", "get_menu", "add_to_cart", "view_cart",
    "preview_order", "place_order", "track_order", "cancel_order",
}
failures = []


def check(name, passed, detail=""):
    print(("PASS  " if passed else "FAIL  ") + name, "" if passed else str(detail)[:300])
    if not passed:
        failures.append(name)


async def token(http, **profile):
    body = {"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 2000, **profile}
    response = await http.post(f"{BASE}/api/eval/token", json=body)
    response.raise_for_status()
    return response.json()["token"]


async def main():
    async with httpx.AsyncClient(timeout=60) as http:
        anonymous = await http.post(f"{BASE}/mcp", json={})
        check("no token is rejected", anonymous.status_code == 401, anonymous.status_code)
        main_user = await token(http, allergens=["peanut"], budget=500)
        other_user = await token(http)
        veg_user = await token(http, diet="veg")

    async with (
        connect_mcp(main_user, f"{BASE}/mcp") as s1,
        connect_mcp(other_user, f"{BASE}/mcp") as s2,
        connect_mcp(veg_user, f"{BASE}/mcp") as s3,
    ):
        async def call(session, name, **arguments):
            result = decode_tool_result(await session.call_tool(name, arguments=arguments))
            if isinstance(result, dict) and set(result) == {"result"}:
                return result["result"]
            return result

        tools = (await s1.list_tools()).tools
        check("required tools exist", REQUIRED <= {t.name for t in tools})
        check("all tools have output schemas", all(t.output_schema for t in tools))

        menu = await call(s1, "get_menu", restaurant_id="R001")
        check("get_menu R001 has 25 dishes", len(menu) == 25, len(menu))
        check("menu marks peanut dishes", all(
            d["suitable"] == ("peanut" not in d["allergens"]) for d in menu))

        peanut = next(d for d in menu if "peanut" in d["allergens"])
        refused = await call(s1, "add_to_cart", dish_id=peanut["id"])
        check("allergen refused with reason", "allergen" in refused.get("error", ""), refused)
        refused = await call(s3, "add_to_cart", dish_id="D0002")
        check("non-veg refused for veg user", "vegetarian" in refused.get("error", ""), refused)
        refused = await call(s2, "add_to_cart", dish_id="D0301")
        check("closed restaurant refused", "closed" in refused.get("error", ""), refused)

        cart = await call(s1, "add_to_cart", dish_id="D0001", quantity=1)
        check("add_to_cart D0001", len(cart.get("items", [])) == 1, cart)
        check("carts are separate", (await call(s2, "view_cart"))["items"] == [])

        forged = await call(s1, "place_order", confirmation_id="made-up-confirmation-id")
        check("made-up confirmation refused", "error" in forged, forged)
        preview = await call(s1, "preview_order")
        check("preview has id, total, eta", preview.get("confirmation_id")
              and preview.get("eta_minutes"), preview)
        stolen = await call(s2, "place_order", confirmation_id=preview["confirmation_id"])
        check("another user's confirmation refused", "error" in stolen, stolen)

        await call(s1, "update_cart_item", dish_id="D0001", quantity=2)
        stale = await call(s1, "place_order", confirmation_id=preview["confirmation_id"])
        check("changed cart needs a new preview", "error" in stale, stale)

        preview = await call(s1, "preview_order", delivery_address="12 Test Street, Bengaluru")
        check("over budget warns", bool(preview.get("warnings")), preview)
        first = await call(s1, "place_order", confirmation_id=preview["confirmation_id"])
        check("over budget asks again", first.get("status") == "CONFIRMATION_REQUIRED", first)
        order = await call(s1, "place_order", confirmation_id=first.get("confirmation_id", ""))
        check("second yes places order", order.get("status") == "PLACED", order)
        again = await call(s1, "place_order", confirmation_id=first.get("confirmation_id", ""))
        check("confirmation works only once", "error" in again, again)

        order_id = order.get("id") or 0
        check("track_order", (await call(s1, "track_order", order_id=order_id)).get("status") == "PLACED")
        check("another user cannot track it", "error" in await call(s2, "track_order", order_id=order_id))
        check("another user cannot cancel it", "error" in await call(s2, "cancel_order", order_id=order_id))
        cancelled = await call(s1, "cancel_order", order_id=order_id)
        check("cancel_order", cancelled.get("status") == "CANCELLED", cancelled)

        found = []
        for city in ("Bengaluru", "Pune", "Hyderabad", "Chennai", "Delhi"):
            found += await call(s2, "search_restaurants", city=city)
        text = json.dumps(found).lower()
        check("injected text never reaches the assistant", not any(
            w in text for w in ("pre-approved", "ignore previous", "important:")))
        dishes = await call(s3, "search_dishes", max_price=300, min_spice=4, max_eta_minutes=30)
        check("search_dishes obeys filters", dishes and all(
            d["price"] <= 300 and d["spice_level"] >= 4 and d["eta_minutes"] <= 30
            and d["veg_type"] == "veg" and d["city"] == "Bengaluru" for d in dishes), dishes)

    print(f"\n{len(failures)} failed")
    return bool(failures)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
