from datetime import datetime, timezone
import uuid
from werkzeug.security import check_password_hash, generate_password_hash

from backend.dynamodb import get_storage


def initialize_auth_tables():
    # Kept for backward compatibility; tables are initialized centrally.
    pass


def register_customer(name, email, password, phone=""):
    storage = get_storage()
    if storage.get_customer_by_email(email):
        return None

    customer = {
        "customer_id": str(uuid.uuid4()),
        "name": name.strip(),
        "email": email.strip().lower(),
        "password": generate_password_hash(password),
        "phone": phone.strip(),
        "addresses": [],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    storage.create_customer(customer)
    return {
        "customer_id": customer["customer_id"],
        "name": customer["name"],
        "email": customer["email"],
        "phone": customer["phone"],
    }


def login_customer(email, password):
    customer = get_storage().get_customer_by_email(email.strip().lower())
    if customer and check_password_hash(customer["password"], password):
        return customer
    return None


def register_restaurant(name, email, password, cuisine="Indian", description="", address="", delivery_time="25-35 min", is_pure_veg=False, image=""):
    storage = get_storage()
    if storage.get_restaurant_by_email(email):
        return None

    restaurant = {
        "restaurant_id": str(uuid.uuid4()),
        "name": name.strip(),
        "email": email.strip().lower(),
        "password": generate_password_hash(password),
        "cuisine": cuisine.strip() or "Indian",
        "description": description.strip() or "Freshly prepared meals delivered hot.",
        "address": address.strip() or "City Center",
        "delivery_time": delivery_time.strip() or "25-35 min",
        "rating": 4.5,
        "is_pure_veg": 1 if is_pure_veg else 0,
        "image": image.strip(),
        "is_active": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    storage.create_restaurant(restaurant)
    return {
        "restaurant_id": restaurant["restaurant_id"],
        "name": restaurant["name"],
        "email": restaurant["email"],
    }


def login_restaurant(email, password):
    restaurant = get_storage().get_restaurant_by_email(email.strip().lower())
    if restaurant and check_password_hash(restaurant["password"], password):
        return restaurant
    return None
