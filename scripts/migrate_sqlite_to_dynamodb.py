"""
Migrate existing local SQLite data (cravora.db) into AWS DynamoDB tables.

Usage:
    $env:STORAGE_BACKEND = "dynamodb"
    python scripts/setup_aws_dynamodb.py
    python scripts/migrate_sqlite_to_dynamodb.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.database import initialize_database
from backend.dynamodb import DynamoDBStorage, LocalSQLiteStorage


def main():
    initialize_database()
    src = LocalSQLiteStorage()
    dst = DynamoDBStorage()

    for c in src.list_customers():
        full = src.get_customer_by_id(c["customer_id"])
        if full:
            dst.create_customer(full)
    print("Migrated customers.")

    for r in src.list_restaurants(active_only=False):
        dst.create_restaurant(r)
    print("Migrated restaurants.")

    for m in src.list_menu_items(available_only=False):
        m.pop("restaurant_name", None)
        m.pop("restaurant_cuisine", None)
        m.pop("restaurant_rating", None)
        m.pop("delivery_time", None)
        dst.create_menu_item(m)
    print("Migrated menu items.")

    for o in src.list_orders():
        o.pop("restaurant_name", None)
        o.pop("customer_name", None)
        dst.create_order(o)
    print("Migrated orders.")

    for n in src.list_notifications():
        n.pop("customer_name", None)
        dst.create_notification(n)
    print("Migrated notifications.")

    for rv in src.list_reviews():
        rv.pop("restaurant_name", None)
        dst.upsert_review(rv)
    print("Migrated reviews.")

    print("\nMigration to DynamoDB complete!")


if __name__ == "__main__":
    main()
