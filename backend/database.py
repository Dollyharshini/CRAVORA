from contextlib import contextmanager
import json
import sqlite3

from backend.config import Config

DATABASE_PATH = Config.DATABASE_PATH

# Enrichment defaults for the existing seeded restaurants (preserves IDs & images)
RESTAURANT_DEFAULTS = {
    "Green Leaf Kitchen": {
        "cuisine": "Healthy & Indian",
        "description": "Wholesome, farm-fresh meals crafted with organic greens and aromatic Indian herbs.",
        "address": "12 Park Avenue, Indiranagar",
        "delivery_time": "25-30 min",
        "rating": 4.6,
        "is_pure_veg": 1,
        "image": "https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=900&auto=format&fit=crop&q=80",
    },
    "Spice Kingdom": {
        "cuisine": "South Indian",
        "description": "Crispy dosas, fluffy idlis, and fiery chutneys straight from traditional griddles.",
        "address": "44 Temple Road, Koramangala",
        "delivery_time": "20-25 min",
        "rating": 4.7,
        "is_pure_veg": 1,
        "image": "https://images.unsplash.com/photo-1668236543090-82eba5ee5976?w=900&auto=format&fit=crop&q=80",
    },
    "Royal Biryani House": {
        "cuisine": "Biryani",
        "description": "Slow-cooked dum biryanis layered with saffron, aged basmati, and royal spices.",
        "address": "8 Nizam Lane, MG Road",
        "delivery_time": "30-35 min",
        "rating": 4.8,
        "is_pure_veg": 0,
        "image": "https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=900&auto=format&fit=crop&q=80",
    },
    "The Burger Lab": {
        "cuisine": "Burgers",
        "description": "Hand-pressed gourmet burgers, melted cheddar, and signature house sauces.",
        "address": "21 High Street, HSR Layout",
        "delivery_time": "20-30 min",
        "rating": 4.5,
        "is_pure_veg": 0,
        "image": "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=900&auto=format&fit=crop&q=80",
    },
    "Pizza Avenue": {
        "cuisine": "Pizza",
        "description": "Wood-fired sourdough pizzas topped with creamy mozzarella and crisp garden veggies.",
        "address": "77 Brigade Plaza, Central",
        "delivery_time": "25-35 min",
        "rating": 4.6,
        "is_pure_veg": 1,
        "image": "https://images.unsplash.com/photo-1513104890138-7c749659a591?w=900&auto=format&fit=crop&q=80",
    },
    "Wok & Roll": {
        "cuisine": "Chinese",
        "description": "Smoky wok-tossed noodles, crisp Indo-Chinese starters, and bold chili sauces.",
        "address": "15 Lotus Market, Whitefield",
        "delivery_time": "25-30 min",
        "rating": 4.4,
        "is_pure_veg": 1,
        "image": "https://images.unsplash.com/photo-1585032226651-759b368d7246?w=900&auto=format&fit=crop&q=80",
    },
    "Punjabi Zaika": {
        "cuisine": "Indian",
        "description": "Rich butter gravies, slow-simmered dal makhani, and pillowy tandoor breads.",
        "address": "56 Heritage Street, Jayanagar",
        "delivery_time": "30-40 min",
        "rating": 4.7,
        "is_pure_veg": 1,
        "image": "https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=900&auto=format&fit=crop&q=80",
    },
    "Dosa District": {
        "cuisine": "South Indian",
        "description": "Authentic Mysore-style dosas, hearty uttapams, and steaming filter coffee combos.",
        "address": "9 South End Circle, Basavanagudi",
        "delivery_time": "18-25 min",
        "rating": 4.5,
        "is_pure_veg": 1,
        "image": "https://images.unsplash.com/photo-1589301760014-d929f3979dbc?w=900&auto=format&fit=crop&q=80",
    },
    "The Paneer Palace": {
        "cuisine": "Indian",
        "description": "Royal paneer curries and char-grilled tikka specialties crafted with fresh cottage cheese.",
        "address": "33 Royal Arcade, Bandra West",
        "delivery_time": "28-35 min",
        "rating": 4.6,
        "is_pure_veg": 1,
        "image": "https://images.unsplash.com/photo-1631452180519-c014fe946bc7?w=900&auto=format&fit=crop&q=80",
    },
    "Tandoori Treats": {
        "cuisine": "Tandoori",
        "description": "Clay-oven kebabs, smoky marinated platters, and crisp whole wheat tandoori rotis.",
        "address": "61 Ember Road, Jubilee Hills",
        "delivery_time": "25-35 min",
        "rating": 4.5,
        "is_pure_veg": 1,
        "image": "https://images.unsplash.com/photo-1599487488170-d11ec9c172f0?w=900&auto=format&fit=crop&q=80",
    },
    "Sweet Cravings": {
        "cuisine": "Desserts",
        "description": "Warm chocolate lava cakes, fudgy brownies, and melt-in-the-mouth Indian sweets.",
        "address": "10 Sugar Lane, Anna Nagar",
        "delivery_time": "15-22 min",
        "rating": 4.9,
        "is_pure_veg": 1,
        "image": "https://images.unsplash.com/photo-1578985545062-69928b1d9587?w=900&auto=format&fit=crop&q=80",
    },
}

NON_VEG_KEYWORDS = ("chicken", "mutton", "fish", "prawn", "egg", "meat", "beef", "pork", "bacon", "pepperoni")


def infer_is_veg(name, description=""):
    text = f"{name} {description}".lower()
    return 0 if any(k in text for k in NON_VEG_KEYWORDS) else 1


def get_db_connection():
    connection = sqlite3.connect(Config.DATABASE_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def db_session():
    """Provide a transactional SQLite connection that always closes cleanly."""
    connection = get_db_connection()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _ensure_columns(connection, table, columns_map):
    existing = {
        row["name"]
        for row in connection.execute(f"PRAGMA table_info({table})").fetchall()
    }
    for col, col_def in columns_map.items():
        if col not in existing:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")


def initialize_database():
    """Create and safely migrate all local SQLite tables (fallback for DynamoDB)."""
    with db_session() as conn:
        conn.execute("PRAGMA journal_mode = WAL")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS customers (
                customer_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                phone TEXT DEFAULT '',
                addresses TEXT DEFAULT '[]',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        _ensure_columns(conn, "customers", {
            "phone": "TEXT DEFAULT ''",
            "addresses": "TEXT DEFAULT '[]'",
            "created_at": "TEXT DEFAULT ''",
        })

        conn.execute("""
            CREATE TABLE IF NOT EXISTS restaurants (
                restaurant_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                cuisine TEXT DEFAULT 'Indian',
                description TEXT DEFAULT 'Freshly prepared flavours delivered hot.',
                address TEXT DEFAULT 'City Center',
                delivery_time TEXT DEFAULT '25-35 min',
                rating REAL DEFAULT 4.5,
                is_pure_veg INTEGER DEFAULT 1,
                image TEXT DEFAULT '',
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        _ensure_columns(conn, "restaurants", {
            "cuisine": "TEXT DEFAULT 'Indian'",
            "description": "TEXT DEFAULT 'Freshly prepared flavours delivered hot.'",
            "address": "TEXT DEFAULT 'City Center'",
            "delivery_time": "TEXT DEFAULT '25-35 min'",
            "rating": "REAL DEFAULT 4.5",
            "is_pure_veg": "INTEGER DEFAULT 1",
            "image": "TEXT DEFAULT ''",
            "is_active": "INTEGER DEFAULT 1",
            "created_at": "TEXT DEFAULT ''",
        })

        conn.execute("""
            CREATE TABLE IF NOT EXISTS menu (
                item_id TEXT PRIMARY KEY,
                restaurant_id TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                price REAL NOT NULL,
                image TEXT DEFAULT '',
                available INTEGER DEFAULT 1,
                is_veg INTEGER DEFAULT 1,
                category TEXT DEFAULT 'Main Course',
                is_recommended INTEGER DEFAULT 0,
                FOREIGN KEY (restaurant_id)
                    REFERENCES restaurants(restaurant_id)
                    ON DELETE CASCADE
            )
        """)
        _ensure_columns(conn, "menu", {
            "is_veg": "INTEGER DEFAULT 1",
            "category": "TEXT DEFAULT 'Main Course'",
            "is_recommended": "INTEGER DEFAULT 0",
        })

        conn.execute("""
            CREATE TABLE IF NOT EXISTS carts (
                customer_id TEXT PRIMARY KEY,
                restaurant_id TEXT,
                restaurant_name TEXT,
                items TEXT DEFAULT '[]',
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id)
                    REFERENCES customers(customer_id)
                    ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                restaurant_id TEXT NOT NULL,
                items TEXT NOT NULL,
                subtotal REAL DEFAULT 0,
                delivery_fee REAL DEFAULT 0,
                tax_amount REAL DEFAULT 0,
                discount_amount REAL DEFAULT 0,
                promo_code TEXT DEFAULT '',
                total_amount REAL NOT NULL,
                delivery_address TEXT NOT NULL,
                status TEXT DEFAULT 'Placed',
                created_at TEXT NOT NULL,
                delivery_partner_name TEXT,
                delivery_partner_phone TEXT,
                estimated_delivery_time TEXT,
                delivery_latitude REAL,
                delivery_longitude REAL,
                location_updated_at TEXT,
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
                FOREIGN KEY (restaurant_id) REFERENCES restaurants(restaurant_id)
            )
        """)
        _ensure_columns(conn, "orders", {
            "subtotal": "REAL DEFAULT 0",
            "delivery_fee": "REAL DEFAULT 0",
            "tax_amount": "REAL DEFAULT 0",
            "discount_amount": "REAL DEFAULT 0",
            "promo_code": "TEXT DEFAULT ''",
            "delivery_partner_name": "TEXT",
            "delivery_partner_phone": "TEXT",
            "estimated_delivery_time": "TEXT",
            "delivery_latitude": "REAL",
            "delivery_longitude": "REAL",
            "location_updated_at": "TEXT",
        })

        conn.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                notification_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                order_id TEXT DEFAULT '',
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                channel TEXT DEFAULT 'Local Fallback',
                sns_message_id TEXT DEFAULT '',
                is_read INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS restaurant_reviews (
                review_id TEXT PRIMARY KEY,
                restaurant_id TEXT NOT NULL,
                customer_id TEXT NOT NULL,
                customer_name TEXT NOT NULL,
                rating INTEGER NOT NULL,
                comment TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(restaurant_id, customer_id),
                FOREIGN KEY (restaurant_id)
                    REFERENCES restaurants(restaurant_id)
                    ON DELETE CASCADE,
                FOREIGN KEY (customer_id)
                    REFERENCES customers(customer_id)
                    ON DELETE CASCADE
            )
        """)

        # Backfill rich metadata for existing restaurants missing cover images
        rows = conn.execute(
            "SELECT restaurant_id, name, image FROM restaurants"
        ).fetchall()
        for row in rows:
            defaults = RESTAURANT_DEFAULTS.get(row["name"])
            if defaults and not (row["image"] or "").strip():
                conn.execute("""
                    UPDATE restaurants
                    SET cuisine = ?, description = ?, address = ?,
                        delivery_time = ?, rating = ?, is_pure_veg = ?, image = ?
                    WHERE restaurant_id = ?
                """, (
                    defaults["cuisine"],
                    defaults["description"],
                    defaults["address"],
                    defaults["delivery_time"],
                    defaults["rating"],
                    defaults["is_pure_veg"],
                    defaults["image"],
                    row["restaurant_id"],
                ))

        # Backfill veg/non-veg and recommended flags for existing menu items
        menu_rows = conn.execute(
            "SELECT item_id, name, description, price FROM menu"
        ).fetchall()
        recommended_names = {
            "Chicken Biryani", "Margherita Pizza", "Ultimate Cheeseburger",
            "Masala Dosa", "Paneer Butter Masala", "Chocolate Lava Cake",
            "Veg Hakka Noodles", "Tandoori Paneer",
        }
        for m in menu_rows:
            is_veg = infer_is_veg(m["name"], m["description"] or "")
            is_rec = 1 if m["name"] in recommended_names else 0
            conn.execute(
                "UPDATE menu SET is_veg = ?, is_recommended = ? WHERE item_id = ?",
                (is_veg, is_rec, m["item_id"])
            )

        # Backfill order subtotal for legacy orders
        legacy_orders = conn.execute(
            "SELECT order_id, total_amount FROM orders WHERE subtotal = 0"
        ).fetchall()
        for o in legacy_orders:
            conn.execute(
                "UPDATE orders SET subtotal = ? WHERE order_id = ?",
                (o["total_amount"], o["order_id"])
            )
