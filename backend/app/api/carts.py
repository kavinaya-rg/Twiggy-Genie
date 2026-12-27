
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.models import Cart, CartItem, Dish, Restaurant, User
from app.schemas.cart import (
    AddCartItemRequest,
    UpdateCartItemRequest,
    CartResponse,
    CartItemResponse,
)
from app.core.dependencies import get_current_user
from app.core.guardrails import ensure_dish_allowed, ensure_restaurant_open

router = APIRouter(prefix="/carts", tags=["Shopping Cart"])


def get_active_cart(db: Session, user_id: int):
    return (
        db.query(Cart)
        .options(joinedload(Cart.items).joinedload(CartItem.dish))
        .filter(Cart.user_id == user_id, Cart.status == "active")
        .first()
    )


def get_or_create_cart(db: Session, user_id: int):
    cart = get_active_cart(db, user_id)

    if not cart:
        cart = Cart(user_id=user_id)
        db.add(cart)
        db.commit()
        cart = get_active_cart(db, user_id)

    return cart


def build_cart_response(cart: Cart) -> CartResponse:
    items = []
    total = Decimal("0.00")
    restaurant_id = None

    for item in cart.items:
        subtotal = item.unit_price * item.quantity
        total += subtotal
        restaurant_id = item.dish.restaurant_id

        items.append(
            CartItemResponse(
                id=item.id,
                dish_id=item.dish_id,
                dish_name=item.dish.name,
                quantity=item.quantity,
                unit_price=item.unit_price,
                subtotal=subtotal,
            )
        )

    return CartResponse(
        id=cart.id,
        user_id=cart.user_id,
        status=cart.status,
        restaurant_id=restaurant_id,
        items=items,
        total_amount=total,
    )


@router.get("/", response_model=CartResponse)
def get_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return build_cart_response(
        get_or_create_cart(db, current_user.id)
    )


@router.post("/items", response_model=CartResponse)
def add_to_cart(
    request: AddCartItemRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cart = get_or_create_cart(db, current_user.id)
    dish = db.get(Dish, request.dish_id)

    if not dish:
        raise HTTPException(404, "Dish not found")

    ensure_restaurant_open(db.get(Restaurant, dish.restaurant_id))
    ensure_dish_allowed(current_user.profile, dish)

    if cart.items:
        restaurant_ids = {
            item.dish.restaurant_id for item in cart.items
        }

        if dish.restaurant_id not in restaurant_ids:
            raise HTTPException(
                409,
                "Cart contains dishes from another restaurant. Clear it first.",
            )

    item = (
        db.query(CartItem)
        .filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish.id,
        )
        .first()
    )

    if item:
        if item.quantity + request.quantity > 50:
            raise HTTPException(400, "Maximum quantity is 50")

        item.quantity += request.quantity
    else:
        db.add(
            CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=request.quantity,
                unit_price=Decimal(str(dish.price)),
            )
        )

    db.commit()

    return build_cart_response(
        get_active_cart(db, current_user.id)
    )


@router.patch("/items/{item_id}", response_model=CartResponse)
def update_cart_item(
    item_id: int,
    request: UpdateCartItemRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cart = get_or_create_cart(db, current_user.id)

    item = (
        db.query(CartItem)
        .filter(
            CartItem.id == item_id,
            CartItem.cart_id == cart.id,
        )
        .first()
    )

    if not item:
        raise HTTPException(404, "Cart item not found")

    item.quantity = request.quantity
    db.commit()

    return build_cart_response(
        get_active_cart(db, current_user.id)
    )


@router.delete("/items/{item_id}", response_model=CartResponse)
def remove_cart_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cart = get_or_create_cart(db, current_user.id)

    item = (
        db.query(CartItem)
        .filter(
            CartItem.id == item_id,
            CartItem.cart_id == cart.id,
        )
        .first()
    )

    if not item:
        raise HTTPException(404, "Cart item not found")

    db.delete(item)
    db.commit()

    return build_cart_response(
        get_active_cart(db, current_user.id)
    )


@router.delete("/", response_model=CartResponse)
def clear_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cart = get_or_create_cart(db, current_user.id)

    for item in list(cart.items):
        db.delete(item)

    db.commit()

    return build_cart_response(
        get_active_cart(db, current_user.id)
    )
