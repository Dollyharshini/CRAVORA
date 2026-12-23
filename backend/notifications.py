import boto3
import os

AWS_REGION = os.environ.get("AWS_REGION", "ap-south-1")
SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN")


def send_order_notification(order_id, customer_id):

    if not SNS_TOPIC_ARN:
        print("SNS is not configured yet.")
        return False

    sns = boto3.client(
        "sns",
        region_name=AWS_REGION
    )

    message = (
        f"New CRAVORA order received!\n"
        f"Order ID: {order_id}\n"
        f"Customer ID: {customer_id}\n"
        f"Status: Placed"
    )

    sns.publish(
        TopicArn=SNS_TOPIC_ARN,
        Subject="CRAVORA - New Order",
        Message=message
    )

    return True