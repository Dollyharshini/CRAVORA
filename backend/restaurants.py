from datetime import datetime, timezone
import uuid
from werkzeug.security import generate_password_hash

from backend.dynamodb import get_storage


def initialize_menu_table():
    pass


def initialize_reviews_table():
    pass


def _strip_private(restaurant, include_email=False):
    if not restaurant:
        return None
    data = dict(restaurant)
    data.pop("password", None)
    if not include_email:
        data.pop("email", None)
    return data


def get_all_restaurants(include_email=False, active_only=True):
    rows = get_storage().list_restaurants(active_only=active_only)
    return [_strip_private(r, include_email=include_email) for r in rows]


def search_restaurants(query="", cuisine="", min_rating=0.0, veg_only=False, sort_by="rating"):
    restaurants = get_all_restaurants(include_email=False, active_only=True)
    q = (query or "").strip().lower()
    c = (cuisine or "").strip().lower()

    filtered = []
    for r in restaurants:
        if q:
            haystack = f"{r.get('name', '')} {r.get('cuisine', '')} {r.get('description', '')}".lower()
            if q not in haystack:
                continue
        if c and c != "all":
            if c.replace("-", " ") not in (r.get("cuisine", "").lower().replace("-", " ")):
                continue
        if min_rating and float(r.get("rating", 0)) < float(min_rating):
            continue
        if veg_only and not r.get("is_pure_veg"):
            continue
        filtered.append(r)

    if sort_by == "name":
        filtered.sort(key=lambda x: x.get("name", "").lower())
    elif sort_by == "delivery":
        filtered.sort(key=lambda x: x.get("delivery_time", "99"))
    else:
        filtered.sort(key=lambda x: (-float(x.get("rating", 0)), x.get("name", "").lower()))
    return filtered


def get_cuisine_list():
    restaurants = get_all_restaurants(include_email=False, active_only=True)
    cuisines = sorted({r.get("cuisine", "Indian") for r in restaurants if r.get("cuisine")})
    return cuisines


def get_restaurant_details(restaurant_id, include_email=False):
    rest = get_storage().get_restaurant_by_id(restaurant_id)
    return _strip_private(rest, include_email=include_email)


def create_restaurant_admin(name, email, password, cuisine="Indian", description="", address="", delivery_time="25-35 min", rating=4.5, is_pure_veg=False, image=""):
    storage = get_storage()
    if storage.get_restaurant_by_email(email.strip().lower()):
        return None
    rest = {
        "restaurant_id": str(uuid.uuid4()),
        "name": name.strip(),
        "email": email.strip().lower(),
        "password": generate_password_hash(password),
        "cuisine": cuisine.strip() or "Indian",
        "description": description.strip(),
        "address": address.strip(),
        "delivery_time": delivery_time.strip() or "25-35 min",
        "rating": max(1.0, min(5.0, float(rating))),
        "is_pure_veg": 1 if is_pure_veg else 0,
        "image": image.strip(),
        "is_active": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    storage.create_restaurant(rest)
    return _strip_private(rest, include_email=True)


def update_restaurant_admin(restaurant_id, updates):
    return get_storage().update_restaurant(restaurant_id, updates)


def delete_restaurant_admin(restaurant_id):
    return get_storage().delete_restaurant(restaurant_id)


def get_public_platform_counts():
    storage = get_storage()
    rests = storage.list_restaurants(active_only=True)
    foods = storage.list_menu_items(available_only=True)
    return {
        "total_restaurants": len(rests),
        "total_foods": len(foods),
    }


# ================= REVIEWS =================

def add_restaurant_review(restaurant_id, customer_id, customer_name, rating, comment):
    try:
        rating = int(rating)
    except (ValueError, TypeError):
        return False

    if rating < 1 or rating > 5:
        return False

    comment = (comment or "").strip()
    if not comment or len(comment) > 1000:
        return False

    storage = get_storage()
    if not storage.get_restaurant_by_id(restaurant_id):
        return False

    return storage.upsert_review({
        "review_id": str(uuid.uuid4()),
        "restaurant_id": restaurant_id,
        "customer_id": customer_id,
        "customer_name": (customer_name or "Customer").strip()[:80],
        "rating": rating,
        "comment": comment,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })


def get_restaurant_reviews(restaurant_id):
    return get_storage().list_reviews(restaurant_id=restaurant_id)


def get_restaurant_rating(restaurant_id):
    return get_storage().get_restaurant_rating_stats(restaurant_id)


# Re-export menu helpers for backward compatibility
from backend.menu import (  # noqa: E402, F401
    add_menu_item,
    delete_menu_item,
    get_all_available_menu_items,
    get_available_restaurant_menu,
    get_menu_items_by_ids,
    get_restaurant_menu,
    update_menu_availability,
    update_menu_item,
)
