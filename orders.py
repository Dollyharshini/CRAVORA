
from backend.database import get_db_connection
from datetime import datetime, timezone
import uuid
import json


# ========================================
# CREATE ORDERS TABLE + UPDATE OLD DATABASE
# ========================================

def initialize_orders_table():

    connection = get_db_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            restaurant_id TEXT NOT NULL,
            items TEXT NOT NULL,
            total_amount REAL NOT NULL,
            delivery_address TEXT NOT NULL,
            status TEXT DEFAULT 'Placed',
            created_at TEXT NOT NULL,
            delivery_partner_name TEXT,
            delivery_partner_phone TEXT,
            estimated_delivery_time TEXT,
            delivery_latitude REAL,
            delivery_longitude REAL,
            location_updated_at TEXT
        )
    """)

    # Add new columns to an existing database safely
    existing_columns = [
        row["name"]
        for row in connection.execute(
            "PRAGMA table_info(orders)"
        ).fetchall()
    ]

    new_columns = {
        "delivery_partner_name": "TEXT",
        "delivery_partner_phone": "TEXT",
        "estimated_delivery_time": "TEXT",
        "delivery_latitude": "REAL",
        "delivery_longitude": "REAL",
        "location_updated_at": "TEXT"
    }

    for column, data_type in new_columns.items():

        if column not in existing_columns:
            connection.execute(
                f"ALTER TABLE orders ADD COLUMN {column} {data_type}"
            )

    connection.commit()
    connection.close()


# ========================================
# PLACE CUSTOMER ORDER
# ========================================

def place_order(customer_id, restaurant_id, items, total_amount, address):

    initialize_orders_table()

    order = {
        "order_id": str(uuid.uuid4()),
        "customer_id": customer_id,
        "restaurant_id": restaurant_id,
        "items": items,
        "total_amount": float(total_amount),
        "delivery_address": address,
        "status": "Placed",
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    connection = get_db_connection()

    connection.execute("""
        INSERT INTO orders (
            order_id,
            customer_id,
            restaurant_id,
            items,
            total_amount,
            delivery_address,
            status,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        order["order_id"],
        order["customer_id"],
        order["restaurant_id"],
        json.dumps(order["items"]),
        order["total_amount"],
        order["delivery_address"],
        order["status"],
        order["created_at"]
    ))

    connection.commit()
    connection.close()

    return order


# ========================================
# GET CUSTOMER ORDERS
# ========================================

def get_customer_orders(customer_id):

    initialize_orders_table()

    connection = get_db_connection()

    rows = connection.execute("""
        SELECT *
        FROM orders
        WHERE customer_id = ?
        ORDER BY created_at DESC
    """, (customer_id,)).fetchall()

    connection.close()

    result = []

    for row in rows:

        order = dict(row)
        order["items"] = json.loads(order["items"])

        result.append(order)

    return result


# ========================================
# GET RESTAURANT ORDERS
# ========================================

def get_restaurant_orders(restaurant_id):

    initialize_orders_table()

    connection = get_db_connection()

    rows = connection.execute("""
        SELECT *
        FROM orders
        WHERE restaurant_id = ?
        ORDER BY created_at DESC
    """, (restaurant_id,)).fetchall()

    connection.close()

    result = []

    for row in rows:

        order = dict(row)
        order["items"] = json.loads(order["items"])

        result.append(order)

    return result


# ========================================
# UPDATE ORDER STATUS
# ========================================

def update_order_status(order_id, restaurant_id, status):

    allowed_statuses = [
        "Accepted",
        "Preparing",
        "Out for Delivery",
        "Delivered",
        "Rejected"
    ]

    if status not in allowed_statuses:
        return False

    initialize_orders_table()

    connection = get_db_connection()

    result = connection.execute("""
        UPDATE orders
        SET status = ?
        WHERE order_id = ?
        AND restaurant_id = ?
    """, (status, order_id, restaurant_id))

    connection.commit()

    updated = result.rowcount > 0

    connection.close()

    return updated


# ========================================
# UPDATE DELIVERY PARTNER DETAILS
# ========================================

def update_delivery_partner(
    order_id,
    restaurant_id,
    partner_name,
    partner_phone,
    estimated_delivery_time
):

    initialize_orders_table()

    connection = get_db_connection()

    result = connection.execute("""
        UPDATE orders
        SET
            delivery_partner_name = ?,
            delivery_partner_phone = ?,
            estimated_delivery_time = ?
        WHERE order_id = ?
        AND restaurant_id = ?
        AND status IN ('Accepted', 'Preparing', 'Out for Delivery')
    """, (
        partner_name,
        partner_phone,
        estimated_delivery_time,
        order_id,
        restaurant_id
    ))

    connection.commit()

    updated = result.rowcount > 0

    connection.close()

    return updated


# ========================================
# UPDATE DELIVERY PARTNER GPS LOCATION
# ========================================

def update_delivery_location(
    order_id,
    restaurant_id,
    latitude,
    longitude
):

    initialize_orders_table()

    # Validate GPS coordinates
    try:
        latitude = float(latitude)
        longitude = float(longitude)
    except (TypeError, ValueError):
        return False

    if not (-90 <= latitude <= 90):
        return False

    if not (-180 <= longitude <= 180):
        return False

    connection = get_db_connection()

    result = connection.execute("""
        UPDATE orders
        SET
            delivery_latitude = ?,
            delivery_longitude = ?,
            location_updated_at = ?
        WHERE order_id = ?
        AND restaurant_id = ?
        AND status = 'Out for Delivery'
    """, (
        latitude,
        longitude,
        datetime.now(timezone.utc).isoformat(),
        order_id,
        restaurant_id
    ))

    connection.commit()

    updated = result.rowcount > 0

    connection.close()

    return updated


# ========================================
# CHECK CUSTOMER COMPLETED ORDER
# ========================================

def has_customer_completed_order(customer_id, restaurant_id):

    initialize_orders_table()

    connection = get_db_connection()

    order = connection.execute("""
        SELECT order_id
        FROM orders
        WHERE customer_id = ?
        AND restaurant_id = ?
        AND status = 'Delivered'
        LIMIT 1
    """, (
        customer_id,
        restaurant_id
    )).fetchone()

    connection.close()

    return order is not None
