
from backend.database import get_db_connection
import uuid


# ========================================
# CREATE MENU TABLE
# ========================================

def initialize_menu_table():

    connection = get_db_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS menu (
            item_id TEXT PRIMARY KEY,
            restaurant_id TEXT NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            price REAL NOT NULL,
            image TEXT,
            available INTEGER DEFAULT 1
        )
    """)

    connection.commit()
    connection.close()


# ========================================
# GET ALL RESTAURANTS
# ========================================

def get_all_restaurants():

    connection = get_db_connection()

    restaurants = connection.execute("""
        SELECT restaurant_id, name, email
        FROM restaurants
    """).fetchall()

    connection.close()

    return [dict(restaurant) for restaurant in restaurants]


# ========================================
# GET RESTAURANT DETAILS
# ========================================

def get_restaurant_details(restaurant_id):

    connection = get_db_connection()

    restaurant = connection.execute("""
        SELECT restaurant_id, name, email
        FROM restaurants
        WHERE restaurant_id = ?
    """, (restaurant_id,)).fetchone()

    connection.close()

    return dict(restaurant) if restaurant else None


# ========================================
# GET RESTAURANT MENU
# ========================================

def get_restaurant_menu(restaurant_id):

    initialize_menu_table()

    connection = get_db_connection()

    menu_items = connection.execute("""
        SELECT *
        FROM menu
        WHERE restaurant_id = ?
        ORDER BY name
    """, (restaurant_id,)).fetchall()

    connection.close()

    return [dict(item) for item in menu_items]


# ========================================
# GET AVAILABLE FOOD ITEMS
# ========================================

def get_available_restaurant_menu(restaurant_id):

    initialize_menu_table()

    connection = get_db_connection()

    menu_items = connection.execute("""
        SELECT *
        FROM menu
        WHERE restaurant_id = ?
        AND available = 1
        ORDER BY name
    """, (restaurant_id,)).fetchall()

    connection.close()

    return [dict(item) for item in menu_items]


# ========================================
# ADD FOOD ITEM
# ========================================

def add_menu_item(restaurant_id, name, description, price, image=""):

    if not name.strip() or float(price) <= 0:
        return None

    initialize_menu_table()

    item = {
        "item_id": str(uuid.uuid4()),
        "restaurant_id": restaurant_id,
        "name": name.strip(),
        "description": description.strip(),
        "price": float(price),
        "image": image.strip()
    }

    connection = get_db_connection()

    connection.execute("""
        INSERT INTO menu
        (item_id, restaurant_id, name, description, price, image)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        item["item_id"],
        item["restaurant_id"],
        item["name"],
        item["description"],
        item["price"],
        item["image"]
    ))

    connection.commit()
    connection.close()

    return item


# ========================================
# UPDATE FOOD ITEM
# ========================================

def update_menu_item(
    item_id, restaurant_id, name, description, price, image=""
):

    if not name.strip() or float(price) <= 0:
        return False

    connection = get_db_connection()

    result = connection.execute("""
        UPDATE menu
        SET name = ?,
            description = ?,
            price = ?,
            image = ?
        WHERE item_id = ?
        AND restaurant_id = ?
    """, (
        name.strip(),
        description.strip(),
        float(price),
        image.strip(),
        item_id,
        restaurant_id
    ))

    connection.commit()
    updated = result.rowcount > 0
    connection.close()

    return updated


# ========================================
# DELETE FOOD ITEM
# ========================================

def delete_menu_item(item_id, restaurant_id):

    connection = get_db_connection()

    result = connection.execute("""
        DELETE FROM menu
        WHERE item_id = ?
        AND restaurant_id = ?
    """, (item_id, restaurant_id))

    connection.commit()
    deleted = result.rowcount > 0
    connection.close()

    return deleted


# ========================================
# CHANGE FOOD AVAILABILITY
# ========================================

def update_menu_availability(item_id, restaurant_id, available):

    connection = get_db_connection()

    result = connection.execute("""
        UPDATE menu
        SET available = ?
        WHERE item_id = ?
        AND restaurant_id = ?
    """, (1 if available else 0, item_id, restaurant_id))

    connection.commit()
    updated = result.rowcount > 0
    connection.close()

    return updated


# ========================================
# INITIALIZE RESTAURANT REVIEWS TABLE
# ========================================

def initialize_reviews_table():

    connection = get_db_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS restaurant_reviews (
            review_id TEXT PRIMARY KEY,
            restaurant_id TEXT NOT NULL,
            customer_id TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            rating INTEGER NOT NULL,
            comment TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(restaurant_id, customer_id)
        )
    """)

    connection.commit()
    connection.close()


# ========================================
# ADD OR UPDATE RESTAURANT REVIEW
# ========================================

def add_restaurant_review(
    restaurant_id,
    customer_id,
    customer_name,
    rating,
    comment
):

    initialize_reviews_table()

    try:

        rating = int(rating)

        if rating < 1 or rating > 5:
            return False

        comment = comment.strip()

        if not comment or len(comment) > 1000:
            return False

        connection = get_db_connection()

        restaurant = connection.execute("""
            SELECT restaurant_id
            FROM restaurants
            WHERE restaurant_id = ?
        """, (restaurant_id,)).fetchone()

        if not restaurant:
            connection.close()
            return False

        existing_review = connection.execute("""
            SELECT review_id
            FROM restaurant_reviews
            WHERE restaurant_id = ?
            AND customer_id = ?
        """, (restaurant_id, customer_id)).fetchone()

        if existing_review:

            connection.execute("""
                UPDATE restaurant_reviews
                SET rating = ?,
                    comment = ?,
                    created_at = CURRENT_TIMESTAMP
                WHERE restaurant_id = ?
                AND customer_id = ?
            """, (
                rating,
                comment,
                restaurant_id,
                customer_id
            ))

        else:

            connection.execute("""
                INSERT INTO restaurant_reviews (
                    review_id,
                    restaurant_id,
                    customer_id,
                    customer_name,
                    rating,
                    comment,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (
                str(uuid.uuid4()),
                restaurant_id,
                customer_id,
                customer_name,
                rating,
                comment
            ))

        connection.commit()
        connection.close()

        return True

    except (ValueError, TypeError):

        return False


# ========================================
# GET RESTAURANT REVIEWS
# ========================================

def get_restaurant_reviews(restaurant_id):

    initialize_reviews_table()

    connection = get_db_connection()

    reviews = connection.execute("""
        SELECT
            review_id,
            customer_name,
            rating,
            comment,
            created_at
        FROM restaurant_reviews
        WHERE restaurant_id = ?
        ORDER BY created_at DESC
    """, (restaurant_id,)).fetchall()

    connection.close()

    return [dict(review) for review in reviews]


# ========================================
# GET RESTAURANT AVERAGE RATING
# ========================================

def get_restaurant_rating(restaurant_id):

    initialize_reviews_table()

    connection = get_db_connection()

    result = connection.execute("""
        SELECT
            COUNT(*) AS total_reviews,
            COALESCE(AVG(rating), 0) AS average_rating
        FROM restaurant_reviews
        WHERE restaurant_id = ?
    """, (restaurant_id,)).fetchone()

    connection.close()

    return {
        "total_reviews": result["total_reviews"],
        "average_rating": round(result["average_rating"], 1)
    }
