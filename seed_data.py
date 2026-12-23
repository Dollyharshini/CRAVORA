
from backend.database import get_db_connection
from backend.auth import initialize_auth_tables
from backend.restaurants import initialize_menu_table
from werkzeug.security import generate_password_hash
import uuid

restaurants = [
    {
        "name": "Spice Kingdom",
        "email": "spice@cravora.demo",
        "foods": [
            ("Masala Dosa", "Crispy dosa with potato masala and chutney", 120),
            ("Idli Sambar", "Soft idlis served with hot sambar", 80),
            ("Ghee Podi Dosa", "Golden dosa with ghee and spicy podi", 150)
        ]
    },
    {
        "name": "Royal Biryani House",
        "email": "royal@cravora.demo",
        "foods": [
            ("Chicken Biryani", "Traditional aromatic chicken biryani", 220),
            ("Veg Biryani", "Fragrant basmati rice with vegetables", 160),
            ("Paneer Biryani", "Basmati rice cooked with paneer and spices", 190)
        ]
    },
    {
        "name": "The Burger Lab",
        "email": "burger@cravora.demo",
        "foods": [
            ("Ultimate Cheeseburger", "Juicy burger with cheese and special sauce", 199),
            ("Crispy Veg Burger", "Crispy vegetable patty with fresh lettuce", 129),
            ("Double Cheese Burger", "Double cheese with a soft toasted bun", 229)
        ]
    },
    {
        "name": "Pizza Avenue",
        "email": "pizza@cravora.demo",
        "foods": [
            ("Margherita Pizza", "Classic pizza with cheese and tomato", 199),
            ("Farmhouse Pizza", "Pizza topped with fresh vegetables", 279),
            ("Paneer Tikka Pizza", "Pizza with paneer tikka and cheese", 299)
        ]
    },
    {
        "name": "Wok & Roll",
        "email": "wok@cravora.demo",
        "foods": [
            ("Veg Hakka Noodles", "Stir-fried noodles with vegetables", 150),
            ("Veg Fried Rice", "Chinese-style fried rice", 140),
            ("Paneer Chilli", "Paneer tossed in a spicy Chinese sauce", 190)
        ]
    },
    {
        "name": "Punjabi Zaika",
        "email": "punjabi@cravora.demo",
        "foods": [
            ("Paneer Butter Masala", "Paneer in rich buttery tomato gravy", 220),
            ("Dal Makhani", "Slow-cooked black lentils", 180),
            ("Butter Naan", "Soft naan brushed with butter", 55)
        ]
    },
    {
        "name": "Dosa District",
        "email": "dosa@cravora.demo",
        "foods": [
            ("Mysore Masala Dosa", "Spicy Mysore-style masala dosa", 150),
            ("Onion Uttapam", "Thick uttapam topped with onion", 130),
            ("Plain Dosa", "Classic crispy South Indian dosa", 90)
        ]
    },
    {
        "name": "The Paneer Palace",
        "email": "paneer@cravora.demo",
        "foods": [
            ("Shahi Paneer", "Paneer in creamy royal gravy", 230),
            ("Paneer Kadai", "Paneer cooked with kadai spices", 210),
            ("Paneer Tikka", "Grilled paneer with Indian spices", 200)
        ]
    },
    {
        "name": "Tandoori Treats",
        "email": "tandoori@cravora.demo",
        "foods": [
            ("Tandoori Roti", "Freshly baked whole wheat roti", 35),
            ("Tandoori Paneer", "Paneer marinated with tandoori spices", 220),
            ("Veg Seekh Kebab", "Vegetable kebabs with Indian spices", 170)
        ]
    },
    {
        "name": "Sweet Cravings",
        "email": "sweet@cravora.demo",
        "foods": [
            ("Chocolate Brownie", "Rich chocolate brownie", 120),
            ("Gulab Jamun", "Soft traditional sweet dumplings", 80),
            ("Chocolate Lava Cake", "Warm chocolate cake with a soft centre", 150)
        ]
    }
]


def seed_catalogue():
    initialize_auth_tables()
    initialize_menu_table()

    connection = get_db_connection()

    for restaurant_data in restaurants:

        existing = connection.execute(
            "SELECT restaurant_id FROM restaurants WHERE email = ?",
            (restaurant_data["email"],)
        ).fetchone()

        if existing:
            restaurant_id = existing["restaurant_id"]
        else:
            restaurant_id = str(uuid.uuid4())

            connection.execute("""
                INSERT INTO restaurants
                (restaurant_id, name, email, password)
                VALUES (?, ?, ?, ?)
            """, (
                restaurant_id,
                restaurant_data["name"],
                restaurant_data["email"],
                generate_password_hash(uuid.uuid4().hex)
            ))

        for food_name, description, price in restaurant_data["foods"]:

            existing_food = connection.execute("""
                SELECT item_id FROM menu
                WHERE restaurant_id = ? AND name = ?
            """, (restaurant_id, food_name)).fetchone()

            if not existing_food:
                connection.execute("""
                    INSERT INTO menu
                    (item_id, restaurant_id, name, description, price, image, available)
                    VALUES (?, ?, ?, ?, ?, ?, 1)
                """, (
                    str(uuid.uuid4()),
                    restaurant_id,
                    food_name,
                    description,
                    price,
                    ""
                ))

    connection.commit()
    connection.close()

    print("CRAVORA catalogue created successfully!")
    print("10 restaurants and 30 food items are ready.")


if __name__ == "__main__":
    seed_catalogue()
