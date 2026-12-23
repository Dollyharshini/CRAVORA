"""
Create all CRAVORA DynamoDB tables idempotently using PAY_PER_REQUEST billing.

Run with an IAM role (on EC2) or AWS CLI credentials configured locally:
    python scripts/setup_aws_dynamodb.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import boto3
from botocore.exceptions import ClientError

from backend.config import Config

TABLE_DEFINITIONS = {
    "customers": "customer_id",
    "restaurants": "restaurant_id",
    "menu": "item_id",
    "carts": "customer_id",
    "orders": "order_id",
    "notifications": "notification_id",
    "reviews": "review_id",
}


def main():
    kwargs = {"region_name": Config.AWS_REGION}
    if Config.DYNAMODB_ENDPOINT_URL:
        kwargs["endpoint_url"] = Config.DYNAMODB_ENDPOINT_URL
    ddb = boto3.client("dynamodb", **kwargs)

    for short_name, pk in TABLE_DEFINITIONS.items():
        full_name = Config.table_name(short_name)
        try:
            ddb.describe_table(TableName=full_name)
            print(f"EXISTS:  {full_name}")
            continue
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ResourceNotFoundException":
                raise

        ddb.create_table(
            TableName=full_name,
            KeySchema=[{"AttributeName": pk, "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": pk, "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        waiter = ddb.get_waiter("table_exists")
        waiter.wait(TableName=full_name)
        print(f"CREATED: {full_name} (PK={pk})")

    print("\nAll CRAVORA DynamoDB tables are ready!")


if __name__ == "__main__":
    main()
