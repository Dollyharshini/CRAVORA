
from backend.database import get_db_connection
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
import uuid


def initialize_auth_tables():
    connection = get_db_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS restaurants (
            restaurant_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    connection.commit()
    connection.close()


initialize_auth_tables()


# CUSTOMER REGISTRATION

def register_customer(name, email, password):

    connection = get_db_connection()

    existing = connection.execute(
        "SELECT email FROM customers WHERE email = ?",
        (email,)
    ).fetchone()

    if existing:
        connection.close()
        return None

    customer = {
        "customer_id": str(uuid.uuid4()),
        "name": name,
        "email": email,
        "password": generate_password_hash(password)
    }

    connection.execute("""
        INSERT INTO customers
        (customer_id, name, email, password)
        VALUES (?, ?, ?, ?)
    """, (
        customer["customer_id"],
        customer["name"],
        customer["email"],
        customer["password"]
    ))

    connection.commit()
    connection.close()

    return customer


# CUSTOMER LOGIN

def login_customer(email, password):

    connection = get_db_connection()

    customer = connection.execute(
        "SELECT * FROM customers WHERE email = ?",
        (email,)
    ).fetchone()

    connection.close()

    if customer and check_password_hash(
        customer["password"], password
    ):
        return dict(customer)

    return None


# RESTAURANT LOGIN

def login_restaurant(email, password):

    connection = get_db_connection()

    restaurant = connection.execute(
        "SELECT * FROM restaurants WHERE email = ?",
        (email,)
    ).fetchone()

    connection.close()

    if restaurant and check_password_hash(
        restaurant["password"], password
    ):
        return dict(restaurant)

    return None

# RESTAURANT REGISTRATION

def register_restaurant(name, email, password):

    connection = get_db_connection()

    existing = connection.execute(
        "SELECT email FROM restaurants WHERE email = ?",
        (email,)
    ).fetchone()

    if existing:
        connection.close()
        return None

    restaurant = {
        "restaurant_id": str(uuid.uuid4()),
        "name": name,
        "email": email,
        "password": generate_password_hash(password)
    }

    connection.execute("""
        INSERT INTO restaurants
        (restaurant_id, name, email, password)
        VALUES (?, ?, ?, ?)
    """, (
        restaurant["restaurant_id"],
        restaurant["name"],
        restaurant["email"],
        restaurant["password"]
    ))

    connection.commit()
    connection.close()

    return restaurant
