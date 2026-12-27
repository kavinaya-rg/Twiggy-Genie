
import asyncio
import hashlib
import json
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app.db.database import SessionLocal, get_db
from app.core.dependencies import get_current_user
from app.core.geo import eta_minutes, user_location
from app.core.guardrails import (
    ensure_dish_allowed,
    ensure_restaurant_open,
    spending_warnings,
)
from app.core.simulator import ORDER_STATUSES, sync_status
from app.core.security import (
    create_checkout_confirmation_token,
    verify_checkout_confirmation_token,
)
from app.models import (
    Cart,
    CartItem,
    Dish,
    Restaurant,
    Order,
    OrderItem,
    User,
)
from app.schemas.order import (
    CheckoutRequest,
    CheckoutPreviewRequest,
    OrderResponse,
)

router = APIRouter(prefix="/orders", tags=["Orders"])

def get_order_query(db: Session):
    return db.query(Order).options(
        joinedload(Order.items)
    )

def get_active_cart(db: Session, user_id: int, lock: bool = False):
    query = db.query(Cart).filter(
        Cart.user_id == user_id,
        Cart.status == "active",
    )

    if lock:
        query = query.with_for_update()

    cart = query.first()

    if not cart:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty."
        )

    return cart

def get_cart_items(db: Session, cart_id: int):
    items = (
        db.query(CartItem)
        .options(joinedload(CartItem.dish))
        .filter(CartItem.cart_id == cart_id)
        .order_by(CartItem.id)
        .all()
    )

    if not items:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty."
        )

    return items

def build_checkout_data(
    db: Session,
    current_user: User,
    cart,
    cart_items,
    delivery_address: str,
):
    restaurant_ids = {
        item.dish.restaurant_id
        for item in cart_items
        if item.dish is not None
    }

    if any(item.dish is None for item in cart_items):
        raise HTTPException(
            status_code=400,
            detail="One or more dishes no longer exist."
        )

    if len(restaurant_ids) != 1:
        raise HTTPException(
            status_code=400,
            detail="All cart items must belong to one restaurant."
        )

    restaurant_id = next(iter(restaurant_ids))
    restaurant = db.get(Restaurant, restaurant_id)

    ensure_restaurant_open(restaurant)
    profile = current_user.profile or {}

    total = Decimal("0.00")
    preview_items = []
    fingerprint_items = []

    for cart_item in cart_items:
        dish = cart_item.dish

        ensure_dish_allowed(profile, dish)

        if cart_item.quantity <= 0:
            raise HTTPException(
                status_code=400,
                detail="Invalid cart item quantity."
            )

        unit_price = Decimal(str(dish.price))

        if not unit_price.is_finite() or unit_price < 0:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid price for {dish.name}."
            )

        subtotal = unit_price * cart_item.quantity
        total += subtotal

        preview_items.append({
            "cart_item_id": cart_item.id,
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": cart_item.quantity,
            "unit_price": str(unit_price),
            "subtotal": str(subtotal),
        })

        fingerprint_items.append({
            "cart_item_id": cart_item.id,
            "dish_id": dish.id,
            "quantity": cart_item.quantity,
            "unit_price": str(unit_price),
        })

    fingerprint_data = {
        "cart_id": cart.id,
        "restaurant_id": restaurant_id,
        "delivery_address": delivery_address.strip(),
        "items": fingerprint_items,
    }

    fingerprint = hashlib.sha256(
        json.dumps(
            fingerprint_data,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()

    return {
        "restaurant_id": restaurant_id,
        "restaurant_name": restaurant.name,
        "items": preview_items,
        "total_amount": total,
        "budget": profile.get("budget"),
        "warnings": spending_warnings(profile, total),
        "eta_minutes": eta_minutes(
            max(item.dish.prep_minutes for item in cart_items),
            restaurant,
            user_location(profile),
        ),
        "fingerprint": fingerprint,
    }

@router.post("/prepare")
def prepare_checkout(
    request: CheckoutPreviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        cart = get_active_cart(db, current_user.id)

        cart_items = get_cart_items(db, cart.id)

        checkout_data = build_checkout_data(
            db=db,
            current_user=current_user,
            cart=cart,
            cart_items=cart_items,
            delivery_address=request.delivery_address,
        )

        confirmation_token = create_checkout_confirmation_token(
            user_id=current_user.id,
            cart_id=cart.id,
            fingerprint=checkout_data["fingerprint"],
            address=request.delivery_address.strip(),
        )

        db.rollback()

        return {
            "message": "Checkout preview prepared. No order has been placed.",
            "restaurant_id": checkout_data["restaurant_id"],
            "restaurant_name": checkout_data["restaurant_name"],
            "delivery_address": request.delivery_address.strip(),
            "items": checkout_data["items"],
            "total_amount": str(checkout_data["total_amount"]),
            "budget": checkout_data["budget"],
            "eta_minutes": checkout_data["eta_minutes"],
            "warnings": checkout_data["warnings"],
            "needs_second_confirmation": bool(checkout_data["warnings"]),
            "currency": "INR",
            "confirmation_expires_in_minutes": 5,
            "confirmation_token": confirmation_token,
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise

@router.post(
    "/checkout",
    response_model=OrderResponse,
    status_code=201,
)
def checkout(
    request: CheckoutRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        cart = get_active_cart(
            db,
            current_user.id,
            lock=True,
        )

        cart_items = get_cart_items(db, cart.id)

        checkout_data = build_checkout_data(
            db=db,
            current_user=current_user,
            cart=cart,
            cart_items=cart_items,
            delivery_address=request.delivery_address,
        )

        valid_token = verify_checkout_confirmation_token(
            token=request.confirmation_token,
            user_id=current_user.id,
            cart_id=cart.id,
            fingerprint=checkout_data["fingerprint"],
        )

        if not valid_token:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Checkout confirmation is invalid, expired, "
                    "or the cart has changed. Prepare checkout again."
                )
            )

        # Above ₹2,000 or the user's budget, the first yes is not enough.
        if checkout_data["warnings"] and valid_token.get("level", 1) < 2:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "second_confirmation_required",
                    "message": " ".join(checkout_data["warnings"])
                    + " Ask the user to confirm again. No order has been placed.",
                    "confirmation_token": create_checkout_confirmation_token(
                        user_id=current_user.id,
                        cart_id=cart.id,
                        fingerprint=checkout_data["fingerprint"],
                        address=request.delivery_address.strip(),
                        level=2,
                    ),
                },
            )

        order_items = [
            OrderItem(
                dish_id=item["dish_id"],
                dish_name=item["dish_name"],
                quantity=item["quantity"],
                unit_price=Decimal(item["unit_price"]),
            )
            for item in checkout_data["items"]
        ]

        order = Order(
            user_id=current_user.id,
            restaurant_id=checkout_data["restaurant_id"],
            status="placed",
            total_amount=checkout_data["total_amount"],
            delivery_address=request.delivery_address.strip(),
            items=order_items,
        )

        db.add(order)
        cart.status = "checked_out"

        db.flush()
        db.commit()

        return (
            get_order_query(db)
            .filter(Order.id == order.id)
            .first()
        )

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise

@router.get("/", response_model=list[OrderResponse])
def list_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    orders = (
        get_order_query(db)
        .filter(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    if any([sync_status(order) for order in orders]):
        db.commit()
    return orders

@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = (
        get_order_query(db)
        .filter(
            Order.id == order_id,
            Order.user_id == current_user.id,
        )
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    if sync_status(order):
        db.commit()

    return order

@router.get("/{order_id}/events")
async def order_events(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Server-sent events with the order each time its status changes."""
    user_id = current_user.id
    get_order(order_id, db, current_user)
    db.close()

    def read() -> OrderResponse:
        with SessionLocal() as session:
            return OrderResponse.model_validate(
                get_order(order_id, session, session.get(User, user_id))
            )

    async def events():
        last = None
        while last not in ("DELIVERED", "CANCELLED"):
            order = await run_in_threadpool(read)
            if order.status != last:
                last = order.status
                yield f"data: {order.model_dump_json()}\n\n"
            else:
                yield ": waiting\n\n"
            await asyncio.sleep(3)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

@router.post(
    "/{order_id}/advance",
    response_model=OrderResponse,
)
def advance_order_status(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        order = (
            db.query(Order)
            .filter(
                Order.id == order_id,
                Order.user_id == current_user.id,
            )
            .with_for_update()
            .first()
        )

        if not order:
            raise HTTPException(
                status_code=404,
                detail="Order not found."
            )

        if order.status not in ORDER_STATUSES:
            raise HTTPException(
                status_code=400,
                detail="Invalid current order status."
            )

        current_index = ORDER_STATUSES.index(order.status)

        if current_index == len(ORDER_STATUSES) - 1:
            raise HTTPException(
                status_code=400,
                detail="Order is already delivered."
            )

        order.status = ORDER_STATUSES[current_index + 1]

        db.commit()

        return (
            get_order_query(db)
            .filter(Order.id == order.id)
            .first()
        )

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise