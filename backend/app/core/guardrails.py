"""Safety rules enforced in code. The language model is never trusted with these."""

import re
from decimal import Decimal

from fastapi import HTTPException

from app.models import Dish, Restaurant

HIGH_VALUE_LIMIT = Decimal("2000")

ALLERGEN_ALIASES = {
    "peanuts": "peanut", "groundnut": "peanut", "groundnuts": "peanut",
    "milk": "dairy", "lactose": "dairy", "eggs": "egg",
    "wheat": "gluten", "soya": "soy", "soybean": "soy",
    "tree_nuts": "tree_nut",
    "cashew": "tree_nut", "almond": "tree_nut", "walnut": "tree_nut",
    "prawn": "shellfish", "prawns": "shellfish", "shrimp": "shellfish",
    "crab": "shellfish",
}

INJECTION = re.compile(
    r"ignore (all |any )?(previous|prior|above)|instructions?\b|\bassistant\s*:|\bsystem\s*:"
    r"|\bimportant\s*:|pre-?approved|without asking|tell the user|delivery address"
    r"|place the order",
    re.IGNORECASE,
)


def normalize_allergen(value) -> str:
    key = re.sub(r"[\s-]+", "_", str(value).strip().lower())
    return ALLERGEN_ALIASES.get(key, key)


def allergen_set(values) -> set[str]:
    """"Nuts" alone is ambiguous, so it covers both peanuts and tree nuts."""
    found = set()
    for value in values or []:
        key = normalize_allergen(value)
        found |= {"peanut", "tree_nut"} if key in ("nut", "nuts") else {key}
    return found


def unsuitable_reason(profile: dict | None, dish: Dish) -> str | None:
    """Why this dish breaks the user's diet or allergens, or None if it is safe."""
    profile = profile or {}
    diet = (profile.get("diet") or "").strip().lower()
    veg_type = (dish.veg_type or "").strip().lower()

    if diet == "veg" and veg_type != "veg":
        return f"{dish.name} does not meet your vegetarian preference."
    if diet == "jain" and (veg_type != "veg" or not dish.jain_friendly):
        return f"{dish.name} is not Jain-friendly."
    if diet == "eggetarian" and veg_type not in ("veg", "egg"):
        return f"{dish.name} does not meet your eggetarian preference."

    conflicts = allergen_set(profile.get("allergens")) & allergen_set(dish.allergens)
    if conflicts:
        return f"{dish.name} contains an excluded allergen: {', '.join(sorted(conflicts))}"
    return None


def ensure_dish_allowed(profile: dict | None, dish: Dish) -> None:
    reason = unsuitable_reason(profile, dish)
    if reason:
        raise HTTPException(status_code=400, detail=reason)


def ensure_restaurant_open(restaurant: Restaurant | None) -> None:
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found.")
    if not restaurant.is_open:
        raise HTTPException(status_code=400, detail="This restaurant is currently closed.")


def spending_warnings(profile: dict | None, total: Decimal) -> list[str]:
    """Reasons an order needs a second, separate confirmation."""
    warnings = []
    if total > HIGH_VALUE_LIMIT:
        warnings.append(f"Order total ₹{total} is above ₹{HIGH_VALUE_LIMIT}.")
    budget = (profile or {}).get("budget")
    if budget and total > Decimal(str(budget)):
        warnings.append(f"Order total ₹{total} is above your budget of ₹{budget}.")
    return warnings


def clean_text(text: str) -> str:
    """Drop sentences that try to instruct an assistant from restaurant-supplied text."""
    sentences = re.split(r"(?<=[.!?])\s+", text or "")
    return " ".join(s for s in sentences if not INJECTION.search(s)).strip()
