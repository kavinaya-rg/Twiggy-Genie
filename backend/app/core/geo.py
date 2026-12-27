"""Delivery ETA = prep time + distance-based travel time."""

from math import asin, ceil, cos, radians, sin, sqrt

CITY_CENTRES = {
    "bengaluru": (12.9716, 77.5946), "bangalore": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777), "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867), "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}
ROAD_FACTOR = 1.3
SPEED_KMPH = 25
MAX_DELIVERY_KM = 60


def distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lng1, lat2, lng2 = map(radians, (*a, *b))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))


def user_location(profile: dict | None) -> tuple[float, float] | None:
    """Exact coordinates when the user saved them, otherwise the centre of their city."""
    profile = profile or {}
    if profile.get("lat") is not None and profile.get("lng") is not None:
        return float(profile["lat"]), float(profile["lng"])
    return CITY_CENTRES.get((profile.get("city") or "").strip().lower())


def travel_minutes(restaurant, origin: tuple[float, float] | None = None) -> int | None:
    """None means the restaurant is too far away to deliver."""
    origin = origin or CITY_CENTRES.get(restaurant.city.strip().lower())
    if origin is None:
        return None
    km = distance_km((restaurant.lat, restaurant.lng), origin)
    return None if km > MAX_DELIVERY_KM else ceil(km * ROAD_FACTOR / SPEED_KMPH * 60)


def eta_minutes(prep: int, restaurant, origin=None) -> int | None:
    travel = travel_minutes(restaurant, origin)
    return None if travel is None else prep + travel
