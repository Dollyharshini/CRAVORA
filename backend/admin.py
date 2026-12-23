import hmac

from backend.config import Config
from backend.dynamodb import get_storage


def verify_admin_credentials(username, password):
    """Verify admin credentials strictly from environment variables."""
    if not Config.ADMIN_USERNAME or not Config.ADMIN_PASSWORD:
        return None  # Not configured
    ok = (
        hmac.compare_digest(username or "", Config.ADMIN_USERNAME)
        and hmac.compare_digest(password or "", Config.ADMIN_PASSWORD)
    )
    return ok


def get_dashboard_stats():
    storage = get_storage()
    customers = storage.list_customers()
    restaurants = storage.list_restaurants(active_only=False)
    foods = storage.list_menu_items(available_only=False)
    orders = storage.list_orders()
    notifications = storage.list_notifications(customer_id=None)

    delivered_revenue = sum(
        float(o.get("total_amount", 0))
        for o in orders
        if o.get("status") == "Delivered"
    )
    pending_orders = sum(
        1 for o in orders
        if o.get("status") in ("Placed", "Accepted", "Preparing", "Out for Delivery")
    )
    return {
        "total_customers": len(customers),
        "total_restaurants": len(restaurants),
        "total_food_items": len(foods),
        "total_orders": len(orders),
        "pending_orders": pending_orders,
        "total_revenue": round(delivered_revenue, 2),
        "total_notifications": len(notifications),
        "recent_orders": orders[:6],
    }


def list_customers():
    return get_storage().list_customers()


def list_reviews():
    return get_storage().list_reviews(restaurant_id=None)
