"""
Unified storage layer for CRAVORA.

Uses AWS DynamoDB (via boto3 + IAM role/env vars) when STORAGE_BACKEND=dynamodb,
and automatically falls back to local SQLite for frictionless local development.
"""

from decimal import Decimal
import json
import logging

from backend.config import Config
from backend.database import db_session

logger = logging.getLogger(__name__)


def _to_dynamo(value):
    """Recursively convert floats to Decimal for DynamoDB compatibility."""
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        return Decimal(str(round(value, 4)))
    if isinstance(value, dict):
        return {k: _to_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_to_dynamo(v) for v in value]
    return value


def _from_dynamo(value):
    """Recursively convert Decimal back to int/float for JSON & templates."""
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, dict):
        return {k: _from_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_dynamo(v) for v in value]
    return value


def _safe_json_loads(raw, default):
    if isinstance(raw, (list, dict)):
        return raw
    try:
        return json.loads(raw) if raw else default
    except (TypeError, ValueError):
        return default


# ============================================================
# LOCAL SQLITE STORAGE (GRACEFUL DEVELOPMENT FALLBACK)
# ============================================================

class LocalSQLiteStorage:
    """SQLite implementation matching the DynamoDB repository interface."""

    # --- Customers ---
    def get_customer_by_id(self, customer_id):
        with db_session() as conn:
            row = conn.execute(
                "SELECT * FROM customers WHERE customer_id = ?", (customer_id,)
            ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["addresses"] = _safe_json_loads(d.get("addresses"), [])
        return d

    def get_customer_by_email(self, email):
        with db_session() as conn:
            row = conn.execute(
                "SELECT * FROM customers WHERE email = ?", (email,)
            ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["addresses"] = _safe_json_loads(d.get("addresses"), [])
        return d

    def create_customer(self, customer):
        with db_session() as conn:
            conn.execute("""
                INSERT INTO customers
                (customer_id, name, email, password, phone, addresses, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                customer["customer_id"],
                customer["name"],
                customer["email"],
                customer["password"],
                customer.get("phone", ""),
                json.dumps(customer.get("addresses", [])),
                customer.get("created_at", ""),
            ))
        return customer

    def update_customer(self, customer_id, updates):
        allowed = {"name", "phone", "addresses"}
        fields = {k: v for k, v in updates.items() if k in allowed}
        if not fields:
            return False
        if "addresses" in fields:
            fields["addresses"] = json.dumps(fields["addresses"])
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        params = list(fields.values()) + [customer_id]
        with db_session() as conn:
            res = conn.execute(
                f"UPDATE customers SET {set_clause} WHERE customer_id = ?",
                params
            )
            return res.rowcount > 0

    def list_customers(self):
        with db_session() as conn:
            rows = conn.execute("""
                SELECT customer_id, name, email, phone, addresses, created_at
                FROM customers ORDER BY name
            """).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["addresses"] = _safe_json_loads(d.get("addresses"), [])
            result.append(d)
        return result

    # --- Restaurants ---
    def list_restaurants(self, active_only=False):
        sql = "SELECT * FROM restaurants"
        if active_only:
            sql += " WHERE is_active = 1"
        sql += " ORDER BY rating DESC, name ASC"
        with db_session() as conn:
            rows = conn.execute(sql).fetchall()
        return [dict(r) for r in rows]

    def get_restaurant_by_id(self, restaurant_id):
        with db_session() as conn:
            row = conn.execute(
                "SELECT * FROM restaurants WHERE restaurant_id = ?",
                (restaurant_id,)
            ).fetchone()
        return dict(row) if row else None

    def get_restaurant_by_email(self, email):
        with db_session() as conn:
            row = conn.execute(
                "SELECT * FROM restaurants WHERE email = ?", (email,)
            ).fetchone()
        return dict(row) if row else None

    def create_restaurant(self, restaurant):
        with db_session() as conn:
            conn.execute("""
                INSERT INTO restaurants (
                    restaurant_id, name, email, password, cuisine,
                    description, address, delivery_time, rating,
                    is_pure_veg, image, is_active, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                restaurant["restaurant_id"],
                restaurant["name"],
                restaurant["email"],
                restaurant["password"],
                restaurant.get("cuisine", "Indian"),
                restaurant.get("description", ""),
                restaurant.get("address", ""),
                restaurant.get("delivery_time", "25-35 min"),
                float(restaurant.get("rating", 4.5)),
                1 if restaurant.get("is_pure_veg") else 0,
                restaurant.get("image", ""),
                1 if restaurant.get("is_active", 1) else 0,
                restaurant.get("created_at", ""),
            ))
        return restaurant

    def update_restaurant(self, restaurant_id, updates):
        allowed = {
            "name", "email", "cuisine", "description", "address",
            "delivery_time", "rating", "is_pure_veg", "image", "is_active"
        }
        fields = {k: v for k, v in updates.items() if k in allowed}
        if not fields:
            return False
        if "is_pure_veg" in fields:
            fields["is_pure_veg"] = 1 if fields["is_pure_veg"] else 0
        if "is_active" in fields:
            fields["is_active"] = 1 if fields["is_active"] else 0
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        params = list(fields.values()) + [restaurant_id]
        with db_session() as conn:
            res = conn.execute(
                f"UPDATE restaurants SET {set_clause} WHERE restaurant_id = ?",
                params
            )
            return res.rowcount > 0

    def delete_restaurant(self, restaurant_id):
        with db_session() as conn:
            # Clean up related orders check or delete cascade on menu/reviews
            has_orders = conn.execute(
                "SELECT 1 FROM orders WHERE restaurant_id = ? LIMIT 1",
                (restaurant_id,)
            ).fetchone()
            if has_orders:
                res = conn.execute(
                    "UPDATE restaurants SET is_active = 0 WHERE restaurant_id = ?",
                    (restaurant_id,)
                )
                return res.rowcount > 0, "deactivated"
            conn.execute("DELETE FROM menu WHERE restaurant_id = ?", (restaurant_id,))
            conn.execute("DELETE FROM restaurant_reviews WHERE restaurant_id = ?", (restaurant_id,))
            res = conn.execute(
                "DELETE FROM restaurants WHERE restaurant_id = ?",
                (restaurant_id,)
            )
            return res.rowcount > 0, "deleted"

    # --- Menu ---
    def list_menu_items(self, restaurant_id=None, available_only=False):
        clauses = []
        params = []
        if restaurant_id:
            clauses.append("menu.restaurant_id = ?")
            params.append(restaurant_id)
        if available_only:
            clauses.append("menu.available = 1")
            clauses.append("restaurants.is_active = 1")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with db_session() as conn:
            rows = conn.execute(f"""
                SELECT menu.*, restaurants.name AS restaurant_name,
                       restaurants.cuisine AS restaurant_cuisine,
                       restaurants.rating AS restaurant_rating,
                       restaurants.delivery_time AS delivery_time
                FROM menu
                INNER JOIN restaurants
                    ON menu.restaurant_id = restaurants.restaurant_id
                {where}
                ORDER BY menu.is_recommended DESC, menu.name ASC
            """, params).fetchall()
        return [dict(r) for r in rows]

    def get_menu_item_by_id(self, item_id):
        with db_session() as conn:
            row = conn.execute("""
                SELECT menu.*, restaurants.name AS restaurant_name
                FROM menu
                INNER JOIN restaurants
                    ON menu.restaurant_id = restaurants.restaurant_id
                WHERE menu.item_id = ?
            """, (item_id,)).fetchone()
        return dict(row) if row else None

    def get_menu_items_by_ids(self, item_ids):
        if not item_ids:
            return {}
        unique_ids = list(dict.fromkeys(item_ids))
        placeholders = ",".join("?" for _ in unique_ids)
        with db_session() as conn:
            rows = conn.execute(f"""
                SELECT menu.*, restaurants.name AS restaurant_name
                FROM menu
                INNER JOIN restaurants
                    ON menu.restaurant_id = restaurants.restaurant_id
                WHERE menu.item_id IN ({placeholders})
            """, unique_ids).fetchall()
        return {r["item_id"]: dict(r) for r in rows}

    def create_menu_item(self, item):
        with db_session() as conn:
            conn.execute("""
                INSERT INTO menu (
                    item_id, restaurant_id, name, description, price,
                    image, available, is_veg, category, is_recommended
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                item["item_id"],
                item["restaurant_id"],
                item["name"],
                item.get("description", ""),
                float(item["price"]),
                item.get("image", ""),
                1 if item.get("available", 1) else 0,
                1 if item.get("is_veg", 1) else 0,
                item.get("category", "Main Course"),
                1 if item.get("is_recommended", 0) else 0,
            ))
        return item

    def update_menu_item(self, item_id, updates, restaurant_id=None):
        allowed = {
            "name", "description", "price", "image", "available",
            "is_veg", "category", "is_recommended", "restaurant_id"
        }
        fields = {k: v for k, v in updates.items() if k in allowed}
        if not fields:
            return False
        for flag in ("available", "is_veg", "is_recommended"):
            if flag in fields:
                fields[flag] = 1 if fields[flag] else 0
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        params = list(fields.values()) + [item_id]
        where = "WHERE item_id = ?"
        if restaurant_id:
            where += " AND restaurant_id = ?"
            params.append(restaurant_id)
        with db_session() as conn:
            res = conn.execute(f"UPDATE menu SET {set_clause} {where}", params)
            return res.rowcount > 0

    def delete_menu_item(self, item_id, restaurant_id=None):
        params = [item_id]
        where = "WHERE item_id = ?"
        if restaurant_id:
            where += " AND restaurant_id = ?"
            params.append(restaurant_id)
        with db_session() as conn:
            res = conn.execute(f"DELETE FROM menu {where}", params)
            return res.rowcount > 0

    # --- Cart ---
    def get_cart(self, customer_id):
        with db_session() as conn:
            row = conn.execute(
                "SELECT * FROM carts WHERE customer_id = ?", (customer_id,)
            ).fetchone()
        if not row:
            return {
                "customer_id": customer_id,
                "restaurant_id": None,
                "restaurant_name": "",
                "items": [],
                "updated_at": "",
            }
        d = dict(row)
        d["items"] = _safe_json_loads(d.get("items"), [])
        return d

    def save_cart(self, cart):
        with db_session() as conn:
            conn.execute("""
                INSERT INTO carts (customer_id, restaurant_id, restaurant_name, items, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(customer_id) DO UPDATE SET
                    restaurant_id = excluded.restaurant_id,
                    restaurant_name = excluded.restaurant_name,
                    items = excluded.items,
                    updated_at = excluded.updated_at
            """, (
                cart["customer_id"],
                cart.get("restaurant_id"),
                cart.get("restaurant_name", ""),
                json.dumps(cart.get("items", [])),
                cart.get("updated_at", ""),
            ))
        return cart

    def clear_cart(self, customer_id):
        with db_session() as conn:
            conn.execute("DELETE FROM carts WHERE customer_id = ?", (customer_id,))
        return True

    # --- Orders ---
    def create_order(self, order):
        with db_session() as conn:
            conn.execute("""
                INSERT INTO orders (
                    order_id, customer_id, restaurant_id, items,
                    subtotal, delivery_fee, tax_amount, discount_amount,
                    promo_code, total_amount, delivery_address, status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                order["order_id"],
                order["customer_id"],
                order["restaurant_id"],
                json.dumps(order.get("items", [])),
                float(order.get("subtotal", order["total_amount"])),
                float(order.get("delivery_fee", 0)),
                float(order.get("tax_amount", 0)),
                float(order.get("discount_amount", 0)),
                order.get("promo_code", ""),
                float(order["total_amount"]),
                order["delivery_address"],
                order.get("status", "Placed"),
                order["created_at"],
            ))
        return order

    def get_order_by_id(self, order_id):
        with db_session() as conn:
            row = conn.execute("""
                SELECT orders.*,
                       customers.name AS customer_name,
                       restaurants.name AS restaurant_name,
                       restaurants.image AS restaurant_image
                FROM orders
                LEFT JOIN customers ON orders.customer_id = customers.customer_id
                LEFT JOIN restaurants ON orders.restaurant_id = restaurants.restaurant_id
                WHERE orders.order_id = ?
            """, (order_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["items"] = _safe_json_loads(d.get("items"), [])
        return d

    def list_orders(self, customer_id=None, restaurant_id=None):
        clauses = []
        params = []
        if customer_id:
            clauses.append("orders.customer_id = ?")
            params.append(customer_id)
        if restaurant_id:
            clauses.append("orders.restaurant_id = ?")
            params.append(restaurant_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with db_session() as conn:
            rows = conn.execute(f"""
                SELECT orders.*,
                       customers.name AS customer_name,
                       restaurants.name AS restaurant_name
                FROM orders
                LEFT JOIN customers ON orders.customer_id = customers.customer_id
                LEFT JOIN restaurants ON orders.restaurant_id = restaurants.restaurant_id
                {where}
                ORDER BY orders.created_at DESC
            """, params).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["items"] = _safe_json_loads(d.get("items"), [])
            result.append(d)
        return result

    def update_order(self, order_id, updates, restaurant_id=None):
        allowed = {
            "status", "delivery_partner_name", "delivery_partner_phone",
            "estimated_delivery_time", "delivery_latitude",
            "delivery_longitude", "location_updated_at"
        }
        fields = {k: v for k, v in updates.items() if k in allowed}
        if not fields:
            return False
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        params = list(fields.values()) + [order_id]
        where = "WHERE order_id = ?"
        if restaurant_id:
            where += " AND restaurant_id = ?"
            params.append(restaurant_id)
        with db_session() as conn:
            res = conn.execute(f"UPDATE orders SET {set_clause} {where}", params)
            return res.rowcount > 0

    def has_delivered_order(self, customer_id, restaurant_id):
        with db_session() as conn:
            row = conn.execute("""
                SELECT order_id FROM orders
                WHERE customer_id = ? AND restaurant_id = ? AND status = 'Delivered'
                LIMIT 1
            """, (customer_id, restaurant_id)).fetchone()
        return row is not None

    # --- Notifications ---
    def create_notification(self, notification):
        with db_session() as conn:
            conn.execute("""
                INSERT INTO notifications (
                    notification_id, customer_id, order_id, title, message,
                    channel, sns_message_id, is_read, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                notification["notification_id"],
                notification["customer_id"],
                notification.get("order_id", ""),
                notification["title"],
                notification["message"],
                notification.get("channel", "Local Fallback"),
                notification.get("sns_message_id", ""),
                1 if notification.get("is_read") else 0,
                notification["created_at"],
            ))
        return notification

    def list_notifications(self, customer_id=None):
        if customer_id:
            sql = """
                SELECT * FROM notifications
                WHERE customer_id = ?
                ORDER BY created_at DESC
            """
            params = (customer_id,)
        else:
            sql = """
                SELECT notifications.*, customers.name AS customer_name
                FROM notifications
                LEFT JOIN customers
                    ON notifications.customer_id = customers.customer_id
                ORDER BY notifications.created_at DESC
            """
            params = ()
        with db_session() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def count_unread_notifications(self, customer_id):
        with db_session() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM notifications WHERE customer_id = ? AND is_read = 0",
                (customer_id,)
            ).fetchone()
        return row[0] if row else 0

    def mark_notification_read(self, notification_id, customer_id):
        with db_session() as conn:
            res = conn.execute("""
                UPDATE notifications SET is_read = 1
                WHERE notification_id = ? AND customer_id = ?
            """, (notification_id, customer_id))
            return res.rowcount > 0

    def mark_all_notifications_read(self, customer_id):
        with db_session() as conn:
            res = conn.execute(
                "UPDATE notifications SET is_read = 1 WHERE customer_id = ?",
                (customer_id,)
            )
            return res.rowcount

    # --- Reviews ---
    def upsert_review(self, review):
        with db_session() as conn:
            existing = conn.execute("""
                SELECT review_id FROM restaurant_reviews
                WHERE restaurant_id = ? AND customer_id = ?
            """, (review["restaurant_id"], review["customer_id"])).fetchone()
            if existing:
                conn.execute("""
                    UPDATE restaurant_reviews
                    SET customer_name = ?, rating = ?, comment = ?, created_at = CURRENT_TIMESTAMP
                    WHERE restaurant_id = ? AND customer_id = ?
                """, (
                    review["customer_name"],
                    int(review["rating"]),
                    review["comment"],
                    review["restaurant_id"],
                    review["customer_id"],
                ))
            else:
                conn.execute("""
                    INSERT INTO restaurant_reviews (
                        review_id, restaurant_id, customer_id,
                        customer_name, rating, comment, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """, (
                    review["review_id"],
                    review["restaurant_id"],
                    review["customer_id"],
                    review["customer_name"],
                    int(review["rating"]),
                    review["comment"],
                ))
        return True

    def list_reviews(self, restaurant_id=None):
        if restaurant_id:
            sql = """
                SELECT * FROM restaurant_reviews
                WHERE restaurant_id = ?
                ORDER BY created_at DESC
            """
            params = (restaurant_id,)
        else:
            sql = """
                SELECT restaurant_reviews.*, restaurants.name AS restaurant_name
                FROM restaurant_reviews
                LEFT JOIN restaurants
                    ON restaurant_reviews.restaurant_id = restaurants.restaurant_id
                ORDER BY restaurant_reviews.created_at DESC
            """
            params = ()
        with db_session() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def get_restaurant_rating_stats(self, restaurant_id):
        with db_session() as conn:
            row = conn.execute("""
                SELECT COUNT(*) AS total_reviews,
                       COALESCE(AVG(rating), 0) AS average_rating
                FROM restaurant_reviews
                WHERE restaurant_id = ?
            """, (restaurant_id,)).fetchone()
        return {
            "total_reviews": row["total_reviews"],
            "average_rating": round(float(row["average_rating"]), 1),
        }


# ============================================================
# AWS DYNAMODB STORAGE (PRODUCTION)
# ============================================================

class DynamoDBStorage:
    """AWS DynamoDB implementation using IAM role credentials on EC2."""

    def __init__(self):
        import boto3
        from boto3.dynamodb.conditions import Attr

        self._Attr = Attr
        kwargs = {"region_name": Config.AWS_REGION}
        if Config.DYNAMODB_ENDPOINT_URL:
            kwargs["endpoint_url"] = Config.DYNAMODB_ENDPOINT_URL
        self._ddb = boto3.resource("dynamodb", **kwargs)

        self.customers = self._ddb.Table(Config.table_name("customers"))
        self.restaurants = self._ddb.Table(Config.table_name("restaurants"))
        self.menu = self._ddb.Table(Config.table_name("menu"))
        self.carts = self._ddb.Table(Config.table_name("carts"))
        self.orders = self._ddb.Table(Config.table_name("orders"))
        self.notifications = self._ddb.Table(Config.table_name("notifications"))
        self.reviews = self._ddb.Table(Config.table_name("reviews"))

    def _scan_all(self, table, filter_expr=None):
        kwargs = {}
        if filter_expr is not None:
            kwargs["FilterExpression"] = filter_expr
        items = []
        resp = table.scan(**kwargs)
        items.extend(resp.get("Items", []))
        while "LastEvaluatedKey" in resp:
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
            resp = table.scan(**kwargs)
            items.extend(resp.get("Items", []))
        return [_from_dynamo(i) for i in items]

    def _update_item(self, table, key, updates):
        if not updates:
            return False
        expr_names = {}
        expr_values = {}
        parts = []
        for idx, (k, v) in enumerate(updates.items()):
            nk = f"#k{idx}"
            vk = f":v{idx}"
            expr_names[nk] = k
            expr_values[vk] = _to_dynamo(v)
            parts.append(f"{nk} = {vk}")
        table.update_item(
            Key=key,
            UpdateExpression="SET " + ", ".join(parts),
            ExpressionAttributeNames=expr_names,
            ExpressionAttributeValues=expr_values,
        )
        return True

    # --- Customers ---
    def get_customer_by_id(self, customer_id):
        resp = self.customers.get_item(Key={"customer_id": customer_id})
        item = resp.get("Item")
        return _from_dynamo(item) if item else None

    def get_customer_by_email(self, email):
        items = self._scan_all(self.customers, self._Attr("email").eq(email))
        return items[0] if items else None

    def create_customer(self, customer):
        self.customers.put_item(Item=_to_dynamo(customer))
        return customer

    def update_customer(self, customer_id, updates):
        allowed = {"name", "phone", "addresses"}
        return self._update_item(
            self.customers,
            {"customer_id": customer_id},
            {k: v for k, v in updates.items() if k in allowed},
        )

    def list_customers(self):
        items = self._scan_all(self.customers)
        for i in items:
            i.pop("password", None)
        return sorted(items, key=lambda x: x.get("name", "").lower())

    # --- Restaurants ---
    def list_restaurants(self, active_only=False):
        fe = self._Attr("is_active").eq(1) if active_only else None
        items = self._scan_all(self.restaurants, fe)
        return sorted(
            items,
            key=lambda x: (-float(x.get("rating", 0)), x.get("name", "").lower()),
        )

    def get_restaurant_by_id(self, restaurant_id):
        resp = self.restaurants.get_item(Key={"restaurant_id": restaurant_id})
        item = resp.get("Item")
        return _from_dynamo(item) if item else None

    def get_restaurant_by_email(self, email):
        items = self._scan_all(self.restaurants, self._Attr("email").eq(email))
        return items[0] if items else None

    def create_restaurant(self, restaurant):
        self.restaurants.put_item(Item=_to_dynamo(restaurant))
        return restaurant

    def update_restaurant(self, restaurant_id, updates):
        allowed = {
            "name", "email", "cuisine", "description", "address",
            "delivery_time", "rating", "is_pure_veg", "image", "is_active"
        }
        return self._update_item(
            self.restaurants,
            {"restaurant_id": restaurant_id},
            {k: v for k, v in updates.items() if k in allowed},
        )

    def delete_restaurant(self, restaurant_id):
        existing_orders = self._scan_all(
            self.orders, self._Attr("restaurant_id").eq(restaurant_id)
        )
        if existing_orders:
            self.update_restaurant(restaurant_id, {"is_active": 0})
            return True, "deactivated"
        for m in self._scan_all(self.menu, self._Attr("restaurant_id").eq(restaurant_id)):
            self.menu.delete_item(Key={"item_id": m["item_id"]})
        self.restaurants.delete_item(Key={"restaurant_id": restaurant_id})
        return True, "deleted"

    # --- Menu ---
    def list_menu_items(self, restaurant_id=None, available_only=False):
        fe = None
        if restaurant_id:
            fe = self._Attr("restaurant_id").eq(restaurant_id)
        if available_only:
            cond = self._Attr("available").eq(1)
            fe = cond if fe is None else (fe & cond)
        items = self._scan_all(self.menu, fe)
        rest_map = {r["restaurant_id"]: r for r in self.list_restaurants()}
        result = []
        for item in items:
            rest = rest_map.get(item.get("restaurant_id"), {})
            if available_only and rest and rest.get("is_active", 1) != 1:
                continue
            item["restaurant_name"] = rest.get("name", "Restaurant")
            item["restaurant_cuisine"] = rest.get("cuisine", "")
            item["restaurant_rating"] = rest.get("rating", 4.5)
            item["delivery_time"] = rest.get("delivery_time", "25-35 min")
            result.append(item)
        return sorted(
            result,
            key=lambda x: (-int(x.get("is_recommended", 0)), x.get("name", "").lower()),
        )

    def get_menu_item_by_id(self, item_id):
        resp = self.menu.get_item(Key={"item_id": item_id})
        item = resp.get("Item")
        if not item:
            return None
        item = _from_dynamo(item)
        rest = self.get_restaurant_by_id(item["restaurant_id"])
        item["restaurant_name"] = rest.get("name", "Restaurant") if rest else "Restaurant"
        return item

    def get_menu_items_by_ids(self, item_ids):
        out = {}
        for iid in dict.fromkeys(item_ids):
            item = self.get_menu_item_by_id(iid)
            if item:
                out[iid] = item
        return out

    def create_menu_item(self, item):
        self.menu.put_item(Item=_to_dynamo(item))
        return item

    def update_menu_item(self, item_id, updates, restaurant_id=None):
        if restaurant_id:
            existing = self.get_menu_item_by_id(item_id)
            if not existing or existing.get("restaurant_id") != restaurant_id:
                return False
        allowed = {
            "name", "description", "price", "image", "available",
            "is_veg", "category", "is_recommended", "restaurant_id"
        }
        return self._update_item(
            self.menu,
            {"item_id": item_id},
            {k: v for k, v in updates.items() if k in allowed},
        )

    def delete_menu_item(self, item_id, restaurant_id=None):
        if restaurant_id:
            existing = self.get_menu_item_by_id(item_id)
            if not existing or existing.get("restaurant_id") != restaurant_id:
                return False
        self.menu.delete_item(Key={"item_id": item_id})
        return True

    # --- Cart ---
    def get_cart(self, customer_id):
        resp = self.carts.get_item(Key={"customer_id": customer_id})
        item = resp.get("Item")
        if not item:
            return {
                "customer_id": customer_id,
                "restaurant_id": None,
                "restaurant_name": "",
                "items": [],
                "updated_at": "",
            }
        return _from_dynamo(item)

    def save_cart(self, cart):
        self.carts.put_item(Item=_to_dynamo(cart))
        return cart

    def clear_cart(self, customer_id):
        self.carts.delete_item(Key={"customer_id": customer_id})
        return True

    # --- Orders ---
    def create_order(self, order):
        self.orders.put_item(Item=_to_dynamo(order))
        return order

    def get_order_by_id(self, order_id):
        resp = self.orders.get_item(Key={"order_id": order_id})
        item = resp.get("Item")
        if not item:
            return None
        order = _from_dynamo(item)
        rest = self.get_restaurant_by_id(order["restaurant_id"])
        cust = self.get_customer_by_id(order["customer_id"])
        order["restaurant_name"] = rest.get("name", "") if rest else ""
        order["restaurant_image"] = rest.get("image", "") if rest else ""
        order["customer_name"] = cust.get("name", "") if cust else ""
        return order

    def list_orders(self, customer_id=None, restaurant_id=None):
        fe = None
        if customer_id:
            fe = self._Attr("customer_id").eq(customer_id)
        if restaurant_id:
            c = self._Attr("restaurant_id").eq(restaurant_id)
            fe = c if fe is None else (fe & c)
        items = self._scan_all(self.orders, fe)
        rest_map = {r["restaurant_id"]: r["name"] for r in self.list_restaurants()}
        cust_map = {c["customer_id"]: c["name"] for c in self.list_customers()}
        for o in items:
            o["restaurant_name"] = rest_map.get(o.get("restaurant_id"), "")
            o["customer_name"] = cust_map.get(o.get("customer_id"), "")
        return sorted(items, key=lambda x: x.get("created_at", ""), reverse=True)

    def update_order(self, order_id, updates, restaurant_id=None):
        if restaurant_id:
            existing = self.get_order_by_id(order_id)
            if not existing or existing.get("restaurant_id") != restaurant_id:
                return False
        allowed = {
            "status", "delivery_partner_name", "delivery_partner_phone",
            "estimated_delivery_time", "delivery_latitude",
            "delivery_longitude", "location_updated_at"
        }
        return self._update_item(
            self.orders,
            {"order_id": order_id},
            {k: v for k, v in updates.items() if k in allowed},
        )

    def has_delivered_order(self, customer_id, restaurant_id):
        orders = self.list_orders(customer_id=customer_id, restaurant_id=restaurant_id)
        return any(o.get("status") == "Delivered" for o in orders)

    # --- Notifications ---
    def create_notification(self, notification):
        self.notifications.put_item(Item=_to_dynamo(notification))
        return notification

    def list_notifications(self, customer_id=None):
        fe = self._Attr("customer_id").eq(customer_id) if customer_id else None
        items = self._scan_all(self.notifications, fe)
        if not customer_id:
            cust_map = {c["customer_id"]: c["name"] for c in self.list_customers()}
            for n in items:
                n["customer_name"] = cust_map.get(n.get("customer_id"), "")
        return sorted(items, key=lambda x: x.get("created_at", ""), reverse=True)

    def count_unread_notifications(self, customer_id):
        items = self._scan_all(
            self.notifications,
            self._Attr("customer_id").eq(customer_id) & self._Attr("is_read").eq(0),
        )
        return len(items)

    def mark_notification_read(self, notification_id, customer_id):
        resp = self.notifications.get_item(Key={"notification_id": notification_id})
        item = resp.get("Item")
        if not item or item.get("customer_id") != customer_id:
            return False
        return self._update_item(
            self.notifications,
            {"notification_id": notification_id},
            {"is_read": 1},
        )

    def mark_all_notifications_read(self, customer_id):
        items = self._scan_all(
            self.notifications,
            self._Attr("customer_id").eq(customer_id) & self._Attr("is_read").eq(0),
        )
        for n in items:
            self._update_item(
                self.notifications,
                {"notification_id": n["notification_id"]},
                {"is_read": 1},
            )
        return len(items)

    # --- Reviews ---
    def upsert_review(self, review):
        existing = self._scan_all(
            self.reviews,
            self._Attr("restaurant_id").eq(review["restaurant_id"])
            & self._Attr("customer_id").eq(review["customer_id"]),
        )
        if existing:
            self._update_item(
                self.reviews,
                {"review_id": existing[0]["review_id"]},
                {
                    "customer_name": review["customer_name"],
                    "rating": int(review["rating"]),
                    "comment": review["comment"],
                    "created_at": review["created_at"],
                },
            )
        else:
            self.reviews.put_item(Item=_to_dynamo(review))
        return True

    def list_reviews(self, restaurant_id=None):
        fe = self._Attr("restaurant_id").eq(restaurant_id) if restaurant_id else None
        items = self._scan_all(self.reviews, fe)
        if not restaurant_id:
            rest_map = {r["restaurant_id"]: r["name"] for r in self.list_restaurants()}
            for rv in items:
                rv["restaurant_name"] = rest_map.get(rv.get("restaurant_id"), "")
        return sorted(items, key=lambda x: x.get("created_at", ""), reverse=True)

    def get_restaurant_rating_stats(self, restaurant_id):
        reviews = self.list_reviews(restaurant_id=restaurant_id)
        if not reviews:
            return {"total_reviews": 0, "average_rating": 0.0}
        avg = sum(int(r["rating"]) for r in reviews) / len(reviews)
        return {"total_reviews": len(reviews), "average_rating": round(avg, 1)}


# ============================================================
# STORAGE FACTORY
# ============================================================

_STORAGE_INSTANCE = None


def get_storage():
    """Return the configured storage backend (DynamoDB or local SQLite)."""
    global _STORAGE_INSTANCE
    if _STORAGE_INSTANCE is None:
        if Config.STORAGE_BACKEND == "dynamodb":
            logger.info(
                "Initializing AWS DynamoDB storage (region=%s, prefix=%s)",
                Config.AWS_REGION,
                Config.DYNAMODB_TABLE_PREFIX,
            )
            _STORAGE_INSTANCE = DynamoDBStorage()
        else:
            logger.info("Initializing local SQLite fallback storage.")
            _STORAGE_INSTANCE = LocalSQLiteStorage()
    return _STORAGE_INSTANCE


def reset_storage():
    """Reset cached storage instance (useful for tests)."""
    global _STORAGE_INSTANCE
    _STORAGE_INSTANCE = None
