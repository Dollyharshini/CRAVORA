from datetime import datetime, timezone
import logging
import uuid

from backend.config import Config
from backend.dynamodb import get_storage

logger = logging.getLogger(__name__)


def _publish_to_sns(subject, message):
    """Publish a message to AWS SNS if configured; otherwise fall back cleanly."""
    if not Config.SNS_TOPIC_ARN:
        logger.info("[SNS Local Fallback] %s | %s", subject, message.replace("\n", " "))
        return False, "", "Local Fallback"

    try:
        import boto3
    except ImportError:
        logger.warning("boto3 is not installed; falling back to local notification log.")
        return False, "", "Local Fallback"

    try:
        kwargs = {"region_name": Config.AWS_REGION}
        sns = boto3.client("sns", **kwargs)
        resp = sns.publish(
            TopicArn=Config.SNS_TOPIC_ARN,
            Subject=subject[:100],
            Message=message,
        )
        message_id = resp.get("MessageId", "")
        logger.info("Published SNS notification %s for '%s'", message_id, subject)
        return True, message_id, "AWS SNS"
    except Exception:
        logger.exception("AWS SNS publish failed; stored locally instead.")
        return False, "", "Local Fallback (SNS Error)"


def create_notification(customer_id, title, message, order_id="", publish_sns=True):
    """Persist a customer notification and dispatch via AWS SNS when configured."""
    channel = "In-App"
    sns_message_id = ""

    if publish_sns:
        sns_body = (
            f"{title}\n"
            f"{message}\n"
            f"Order ID: {order_id or 'N/A'}\n"
            f"Customer ID: {customer_id}"
        )
        _, sns_message_id, channel = _publish_to_sns(
            f"CRAVORA - {title}", sns_body
        )

    record = {
        "notification_id": str(uuid.uuid4()),
        "customer_id": customer_id,
        "order_id": order_id or "",
        "title": title,
        "message": message,
        "channel": channel,
        "sns_message_id": sns_message_id,
        "is_read": 0,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    return get_storage().create_notification(record)


def send_order_placed_notification(order_id, customer_id, restaurant_name, total_amount):
    return create_notification(
        customer_id=customer_id,
        order_id=order_id,
        title="Order Confirmed!",
        message=(
            f"Your order {order_id} from {restaurant_name} "
            f"(₹{total_amount:.2f}) has been placed successfully."
        ),
        publish_sns=True,
    )


def send_order_status_notification(order_id, customer_id, new_status, restaurant_name=""):
    status_messages = {
        "Accepted": f"Great news! {restaurant_name or 'The restaurant'} accepted your order {order_id}.",
        "Preparing": f"Chef is preparing your delicious order {order_id}!",
        "Out for Delivery": f"Your order {order_id} is out for delivery and on its way to you.",
        "Delivered": f"Order {order_id} has been delivered. Enjoy your meal & leave a review!",
        "Rejected": f"Sorry, your order {order_id} could not be fulfilled by {restaurant_name or 'the restaurant'}.",
    }
    title = f"Order {new_status}"
    message = status_messages.get(
        new_status, f"Order {order_id} status updated to {new_status}."
    )
    return create_notification(
        customer_id=customer_id,
        order_id=order_id,
        title=title,
        message=message,
        publish_sns=True,
    )


def get_customer_notifications(customer_id):
    return get_storage().list_notifications(customer_id=customer_id)


def get_unread_count(customer_id):
    return get_storage().count_unread_notifications(customer_id)


def mark_notification_read(notification_id, customer_id):
    return get_storage().mark_notification_read(notification_id, customer_id)


def mark_all_notifications_read(customer_id):
    return get_storage().mark_all_notifications_read(customer_id)


def get_all_notifications():
    return get_storage().list_notifications(customer_id=None)
