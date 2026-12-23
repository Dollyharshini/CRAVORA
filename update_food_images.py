<<<<<<< HEAD

import json
import urllib.request
import urllib.parse

from backend.database import get_db_connection


FOOD_SEARCHES = {
    "Masala Dosa": "Masala dosa Indian food",
    "Idli Sambar": "Idli sambar Indian food",
    "Ghee Podi Dosa": "Podi dosa",
    "Chicken Biryani": "Chicken biryani",
    "Veg Biryani": "Vegetable biryani",
    "Paneer Biryani": "Paneer biryani",
    "Ultimate Cheeseburger": "Cheeseburger",
    "Crispy Veg Burger": "Vegetable burger",
    "Double Cheese Burger": "Double cheeseburger",
    "Margherita Pizza": "Margherita pizza",
    "Farmhouse Pizza": "Vegetable pizza",
    "Paneer Tikka Pizza": "Paneer pizza",
    "Veg Hakka Noodles": "Hakka noodles",
    "Veg Fried Rice": "Vegetable fried rice",
    "Paneer Chilli": "Chilli paneer",
    "Paneer Butter Masala": "Paneer butter masala",
    "Dal Makhani": "Dal makhani",
    "Butter Naan": "Butter naan",
    "Mysore Masala Dosa": "Mysore masala dosa",
    "Onion Uttapam": "Onion uttapam",
    "Plain Dosa": "Plain dosa",
    "Shahi Paneer": "Shahi paneer",
    "Paneer Kadai": "Kadai paneer",
    "Paneer Tikka": "Paneer tikka",
    "Tandoori Roti": "Tandoori roti",
    "Tandoori Paneer": "Tandoori paneer",
    "Veg Seekh Kebab": "Vegetable seekh kebab",
    "Chocolate Brownie": "Chocolate brownie",
    "Gulab Jamun": "Gulab jamun",
    "Chocolate Lava Cake": "Chocolate lava cake"
}


def find_food_image(search_term):

    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": "filetype:bitmap " + search_term,
        "gsrnamespace": 6,
        "gsrlimit": 5,
        "prop": "imageinfo",
        "iiprop": "url",
        "iiurlwidth": 800,
        "format": "json"
    }

    url = (
        "https://commons.wikimedia.org/w/api.php?"
        + urllib.parse.urlencode(params)
    )

    try:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "CRAVORAStudentProject/1.0"
            }
        )

        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.loads(response.read().decode("utf-8"))

        pages = data.get("query", {}).get("pages", {})

        for page in pages.values():
            image_info = page.get("imageinfo", [])

            if image_info:
                image_url = image_info[0].get("thumburl")

                if image_url:
                    return image_url

    except Exception as error:
        print("Search error:", error)

    return None


def update_images():

    connection = get_db_connection()

    updated = 0
    missing = []

    for food_name, search_term in FOOD_SEARCHES.items():

        print("\nSearching:", food_name)

        image_url = find_food_image(search_term)

        if image_url:

            connection.execute("""
                UPDATE menu
                SET image = ?
                WHERE name = ?
            """, (image_url, food_name))

            updated += 1
            print("Image found:", image_url)

        else:
            missing.append(food_name)
            print("No image found.")

    connection.commit()
    connection.close()

    print("\n========== IMAGE REPORT ==========")
    print("Images found:", updated)
    print("Images missing:", len(missing))

    if missing:
        print("\nItems needing images:")
        for name in missing:
            print("-", name)


if __name__ == "__main__":
    update_images()
=======

import json
import urllib.request
import urllib.parse

from backend.database import get_db_connection


FOOD_SEARCHES = {
    "Masala Dosa": "Masala dosa Indian food",
    "Idli Sambar": "Idli sambar Indian food",
    "Ghee Podi Dosa": "Podi dosa",
    "Chicken Biryani": "Chicken biryani",
    "Veg Biryani": "Vegetable biryani",
    "Paneer Biryani": "Paneer biryani",
    "Ultimate Cheeseburger": "Cheeseburger",
    "Crispy Veg Burger": "Vegetable burger",
    "Double Cheese Burger": "Double cheeseburger",
    "Margherita Pizza": "Margherita pizza",
    "Farmhouse Pizza": "Vegetable pizza",
    "Paneer Tikka Pizza": "Paneer pizza",
    "Veg Hakka Noodles": "Hakka noodles",
    "Veg Fried Rice": "Vegetable fried rice",
    "Paneer Chilli": "Chilli paneer",
    "Paneer Butter Masala": "Paneer butter masala",
    "Dal Makhani": "Dal makhani",
    "Butter Naan": "Butter naan",
    "Mysore Masala Dosa": "Mysore masala dosa",
    "Onion Uttapam": "Onion uttapam",
    "Plain Dosa": "Plain dosa",
    "Shahi Paneer": "Shahi paneer",
    "Paneer Kadai": "Kadai paneer",
    "Paneer Tikka": "Paneer tikka",
    "Tandoori Roti": "Tandoori roti",
    "Tandoori Paneer": "Tandoori paneer",
    "Veg Seekh Kebab": "Vegetable seekh kebab",
    "Chocolate Brownie": "Chocolate brownie",
    "Gulab Jamun": "Gulab jamun",
    "Chocolate Lava Cake": "Chocolate lava cake"
}


def find_food_image(search_term):

    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": "filetype:bitmap " + search_term,
        "gsrnamespace": 6,
        "gsrlimit": 5,
        "prop": "imageinfo",
        "iiprop": "url",
        "iiurlwidth": 800,
        "format": "json"
    }

    url = (
        "https://commons.wikimedia.org/w/api.php?"
        + urllib.parse.urlencode(params)
    )

    try:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "CRAVORAStudentProject/1.0"
            }
        )

        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.loads(response.read().decode("utf-8"))

        pages = data.get("query", {}).get("pages", {})

        for page in pages.values():
            image_info = page.get("imageinfo", [])

            if image_info:
                image_url = image_info[0].get("thumburl")

                if image_url:
                    return image_url

    except Exception as error:
        print("Search error:", error)

    return None


def update_images():

    connection = get_db_connection()

    updated = 0
    missing = []

    for food_name, search_term in FOOD_SEARCHES.items():

        print("\nSearching:", food_name)

        image_url = find_food_image(search_term)

        if image_url:

            connection.execute("""
                UPDATE menu
                SET image = ?
                WHERE name = ?
            """, (image_url, food_name))

            updated += 1
            print("Image found:", image_url)

        else:
            missing.append(food_name)
            print("No image found.")

    connection.commit()
    connection.close()

    print("\n========== IMAGE REPORT ==========")
    print("Images found:", updated)
    print("Images missing:", len(missing))

    if missing:
        print("\nItems needing images:")
        for name in missing:
            print("-", name)


if __name__ == "__main__":
    update_images()
>>>>>>> 32537899a07012276e701166729eb8b7f5a75b79
