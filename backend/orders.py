from datetime import datetime, timezone
import secrets

from backend.dynamodb import get_storage
from backend.sns import (
    send_order_placed_notification,
    send_order_status_notification,
)

STATUS_FLOW = ("Placed", "Accepted", "Preparing", "Out for Delivery", "Delivered")

ALLOWED_STATUS_TRANSITIONS = {
    "Placed": ("Accepted", "Rejected"),
    "Accepted": ("Preparing", "Rejected"),
    "Preparing": ("Out for Delivery",),
    "Out for Delivery": ("Delivered",),
    "Delivered": (),
    "Rejected": (),
}


def initialize_orders_table():
    pass


def generate_order_id():
    return f"CRV-{secrets.token_hex(4).upper()}"


def place_order(
    customer_id,
    restaurant_id,
    items,
    total_amount,
    address,
    subtotal=None,
    delivery_fee=0.0,
    tax_amount=0.0,
    discount_amount=0.0,
    promo_code="",
    restaurant_name="",
):
    order = {
        "order_id": generate_order_id(),
        "customer_id": customer_id,
        "restaurant_id": restaurant_id,
        "items": items,
        "subtotal": round(float(subtotal if subtotal is not None else total_amount), 2),
        "delivery_fee": round(float(delivery_fee), 2),
        "tax_amount": round(float(tax_amount), 2),
        "discount_amount": round(float(discount_amount), 2),
        "promo_code": promo_code or "",
        "total_amount": round(float(total_amount), 2),
        "delivery_address": address,
        "status": "Placed",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    get_storage().create_order(order)

    try:
        send_order_placed_notification(
            order["order_id"],
            customer_id,
            restaurant_name or "CRAVORA",
            order["total_amount"],
        )
    except Exception:
        pass

    return order


def get_order_by_id(order_id):
    return get_storage().get_order_by_id(order_id)


def get_customer_orders(customer_id):
    return get_storage().list_orders(customer_id=customer_id)


def get_customer_order_by_id(order_id, customer_id):
    order = get_storage().get_order_by_id(order_id)
    if not order or order.get("customer_id") != customer_id:
        return None
    return order


def get_restaurant_orders(restaurant_id):
    return get_storage().list_orders(restaurant_id=restaurant_id)


def get_all_orders():
    return get_storage().list_orders()


def get_next_allowed_statuses(current_status):
    return ALLOWED_STATUS_TRANSITIONS.get(current_status, ())


def update_order_status(order_id, restaurant_id, new_status, is_admin=False):
    storage = get_storage()
    order = storage.get_order_by_id(order_id)
    if not order:
        return False
    if not is_admin and order.get("restaurant_id") != restaurant_id:
        return False

    allowed_next = ALLOWED_STATUS_TRANSITIONS.get(order.get("status"), ())
    if new_status not in allowed_next:
        return False

    updated = storage.update_order(
        order_id,
        {"status": new_status},
        restaurant_id=None if is_admin else restaurant_id,
    )
    if updated:
        try:
            send_order_status_notification(
                order_id,
                order["customer_id"],
                new_status,
                order.get("restaurant_name", ""),
            )
        except Exception:
            pass
    return updated


def update_delivery_partner(
    order_id, restaurant_id, partner_name, partner_phone,
    estimated_delivery_time, is_admin=False
):
    order = get_storage().get_order_by_id(order_id)
    if not order:
        return False
    if not is_admin and order.get("restaurant_id") != restaurant_id:
        return False
    if order.get("status") not in ("Accepted", "Preparing", "Out for Delivery"):
        return False

    return get_storage().update_order(
        order_id,
        {
            "delivery_partner_name": partner_name,
            "delivery_partner_phone": partner_phone,
            "estimated_delivery_time": estimated_delivery_time,
        },
        restaurant_id=None if is_admin else restaurant_id,
    )


def update_delivery_location(order_id, restaurant_id, latitude, longitude):
    try:
        latitude = float(latitude)
        longitude = float(longitude)
    except (TypeError, ValueError):
        return False

    if not (-90 <= latitude <= 90) or not (-180 <= longitude <= 180):
        return False

    order = get_storage().get_order_by_id(order_id)
    if not order or order.get("restaurant_id") != restaurant_id:
        return False
    if order.get("status") != "Out for Delivery":
        return False

    return get_storage().update_order(
        order_id,
        {
            "delivery_latitude": latitude,
            "delivery_longitude": longitude,
            "location_updated_at": datetime.now(timezone.utc).isoformat(),
        },
        restaurant_id=restaurant_id,
    )


def has_customer_completed_order(customer_id, restaurant_id):
    return get_storage().has_delivered_order(customer_id, restaurant_id)
