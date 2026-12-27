
import hashlib
import json
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.core.dependencies import get_current_user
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

ORDER_STATUSES = [
    "placed",
    "accepted",
    "preparing",
    "out_for_delivery",
    "delivered",
]

def get_order_query(db: Session):
    return db.query(Order).options(
        joinedload(Order.items)
    )

def validate_diet(diet: str, dish: Dish):
    diet = (diet or "").strip().lower()
    veg_type = (dish.veg_type or "").strip().lower()

    if diet == "veg" and veg_type != "veg":
        raise HTTPException(
            status_code=400,
            detail=f"{dish.name} does not meet your vegetarian preference."
        )

    if diet == "jain" and not dish.jain_friendly:
        raise HTTPException(
            status_code=400,
            detail=f"{dish.name} is not Jain-friendly."
        )

    if diet == "eggetarian" and veg_type not in ("veg", "egg"):
        raise HTTPException(
            status_code=400,
            detail=f"{dish.name} does not meet your eggetarian preference."
        )

def validate_allergens(allergens: list, dish: Dish):
    user_allergens = {
        str(a).strip().lower()
        for a in (allergens or [])
    }

    dish_allergens = {
        str(a).strip().lower()
        for a in (dish.allergens or [])
    }

    conflicts = user_allergens.intersection(dish_allergens)

    if conflicts:
        raise HTTPException(
            status_code=400,
            detail=(
                f"{dish.name} contains an excluded allergen: "
                f"{', '.join(sorted(conflicts))}"
            )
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

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found."
        )

    if not restaurant.is_open:
        raise HTTPException(
            status_code=400,
            detail="This restaurant is currently closed."
        )

    profile = current_user.profile or {}

    diet = profile.get("diet", "")
    allergens = profile.get("allergens", [])

    try:
        budget = min(
            Decimal(str(profile.get("budget", 2000))),
            Decimal("2000"),
        )

        if not budget.is_finite() or budget < 0:
            raise ValueError("Invalid budget")

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Invalid budget in user profile."
        )

    total = Decimal("0.00")
    preview_items = []
    fingerprint_items = []

    for cart_item in cart_items:
        dish = cart_item.dish

        validate_diet(diet, dish)
        validate_allergens(allergens, dish)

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

    if total > budget:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Order total ₹{total} exceeds "
                f"your budget of ₹{budget}."
            )
        )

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
        "budget": budget,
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
        )

        db.rollback()

        return {
            "message": "Checkout preview prepared. No order has been placed.",
            "restaurant_id": checkout_data["restaurant_id"],
            "restaurant_name": checkout_data["restaurant_name"],
            "delivery_address": request.delivery_address.strip(),
            "items": checkout_data["items"],
            "total_amount": str(checkout_data["total_amount"]),
            "budget": str(checkout_data["budget"]),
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
    return (
        get_order_query(db)
        .filter(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
        .all()
    )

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

    return order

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