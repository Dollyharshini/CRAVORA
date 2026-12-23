"""Compatibility wrapper exposing AWS SNS notification helpers."""

from backend.sns import (
    create_notification,
    get_all_notifications,
    get_customer_notifications,
    get_unread_count,
    mark_all_notifications_read,
    mark_notification_read,
    send_order_placed_notification,
    send_order_status_notification,
)


def send_order_notification(order_id, customer_id, restaurant_name="", total_amount=0.0):
    return send_order_placed_notification(
        order_id, customer_id, restaurant_name or "CRAVORA", float(total_amount)
    )


__all__ = [
    "create_notification",
    "get_all_notifications",
    "get_customer_notifications",
    "get_unread_count",
    "mark_all_notifications_read",
    "mark_notification_read",
    "send_order_notification",
    "send_order_placed_notification",
    "send_order_status_notification",
]
