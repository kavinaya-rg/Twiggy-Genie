
import traceback

from mcp.server.mcpserver import MCPServer
from sqlalchemy.orm import joinedload

from app.db.database import SessionLocal
from app.models import User, Order
from app.mcp.context import current_user_id

from app.api.restaurants import (
    search_restaurants as api_search_restaurants,
    get_restaurant_menu as api_get_restaurant_menu,
)
from app.api.carts import (
    get_cart as api_get_cart,
    add_to_cart as api_add_to_cart,
)
from app.api.orders import (
    prepare_checkout as api_prepare_checkout,
    checkout as api_checkout,
    get_order as api_get_order,
)
from app.schemas.cart import AddCartItemRequest
from app.schemas.order import (
    CheckoutRequest,
    CheckoutPreviewRequest,
    OrderResponse,
)
from app.schemas.restaurant import RestaurantResponse
from app.schemas.dish import DishResponse

mcp = MCPServer("Twiggy Genie")


def get_authenticated_user(db):
    user_id = current_user_id.get()

    if user_id is None:
        raise ValueError("Authentication required.")

    user = db.get(User, user_id)

    if not user or not user.is_active:
        raise ValueError("Invalid user.")

    return user


@mcp.tool()
def search_restaurants(
    query: str = "",
    city: str = "",
    cuisine: str = "",
    minimum_rating: float = 0,
    open_only: bool = True,
) -> list[dict]:
    """Search restaurants by city, cuisine, rating and availability."""

    db = SessionLocal()
    try:
        results = api_search_restaurants(
            q=query or None,
            city=city or None,
            cuisine=cuisine or None,
            min_rating=minimum_rating or None,
            is_open=True if open_only else None,
            skip=0,
            limit=20,
            db=db,
        )
        return [
            RestaurantResponse.model_validate(
                item, from_attributes=True
            ).model_dump(mode="json")
            for item in results
        ]
    finally:
        db.close()


@mcp.tool()
def get_menu(restaurant_id: str) -> list[dict]:
    """Retrieve a restaurant's menu."""

    db = SessionLocal()
    try:
        results = api_get_restaurant_menu(
            restaurant_id=restaurant_id,
            db=db,
        )
        return [
            DishResponse.model_validate(
                item, from_attributes=True
            ).model_dump(mode="json")
            for item in results
        ]
    finally:
        db.close()


@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1) -> dict:
    """Add a dish to the authenticated user's cart."""

    if quantity < 1 or quantity > 50:
        raise ValueError("Quantity must be between 1 and 50.")

    db = SessionLocal()
    try:
        user = get_authenticated_user(db)

        result = api_add_to_cart(
            request=AddCartItemRequest(
                dish_id=dish_id,
                quantity=quantity,
            ),
            db=db,
            current_user=user,
        )
        return result.model_dump(mode="json")
    finally:
        db.close()


@mcp.tool()
def view_cart() -> dict:
    """View the authenticated user's active cart."""

    db = SessionLocal()
    try:
        user = get_authenticated_user(db)
        result = api_get_cart(db=db, current_user=user)
        return result.model_dump(mode="json")
    finally:
        db.close()


@mcp.tool()
def preview_order(delivery_address: str) -> dict:
    """Preview the complete order and generate a confirmation ID. Does not place an order."""

    db = SessionLocal()
    try:
        user = get_authenticated_user(db)

        result = api_prepare_checkout(
            request=CheckoutPreviewRequest(
                delivery_address=delivery_address,
            ),
            db=db,
            current_user=user,
        )

        # Competition contract calls this a confirmation_id.
        result["confirmation_id"] = result.pop("confirmation_token")
        return result
    finally:
        db.close()


@mcp.tool()
def place_order(
    delivery_address: str,
    confirmation_id: str,
) -> dict:
    """Place an order only with a valid, unexpired preview confirmation ID."""

    db = SessionLocal()
    try:
        user = get_authenticated_user(db)

        result = api_checkout(
            request=CheckoutRequest(
                delivery_address=delivery_address,
                confirmation_token=confirmation_id,
            ),
            db=db,
            current_user=user,
        )

        return OrderResponse.model_validate(
            result, from_attributes=True
        ).model_dump(mode="json")
    finally:
        db.close()


@mcp.tool()
def track_order(order_id: int) -> dict:
    """Track an order belonging to the authenticated user."""

    db = SessionLocal()
    try:
        user = get_authenticated_user(db)

        result = api_get_order(
            order_id=order_id,
            db=db,
            current_user=user,
        )

        return OrderResponse.model_validate(
            result, from_attributes=True
        ).model_dump(mode="json")
    finally:
        db.close()


@mcp.tool()
def cancel_order(order_id: int) -> dict:
    """Cancel the authenticated user's order if it has not entered preparation."""

    db = SessionLocal()
    try:
        user = get_authenticated_user(db)

        order = (
            db.query(Order)
            .filter(
                Order.id == order_id,
                Order.user_id == user.id,
            )
            .with_for_update()
            .first()
        )

        if not order:
            raise ValueError("Order not found.")

        if order.status not in ("placed", "accepted"):
            raise ValueError(
                "This order can no longer be cancelled."
            )

        order.status = "cancelled"
        db.commit()

        return {
            "success": True,
            "order_id": order.id,
            "status": order.status,
            "message": "Order cancelled successfully.",
        }

    except Exception:
        db.rollback()
        traceback.print_exc()
        raise
    finally:
        db.close()
