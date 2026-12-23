
import sqlite3
import requests

DATABASE = "cravora.db"

IMAGE_MAP = {
    "Mysore Masala Dosa":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Mysore_Masala_Dosa.jpg?width=960",

    "Gulab Jamun":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Gulab_Jamun.jpg?width=960",

    "Onion Uttapam":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Onion_Uthappam.jpg?width=960",

    "Plain Dosa":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Plain_dosa.jpg?width=960",

    "Paneer Tikka":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Paneer_tikka.jpg?width=960",

    "Paneer Chilli":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Paneer_Chilli.jpg?width=960",

    "Margherita Pizza":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Margherita_Pizza.jpg?width=960",

    "Veg Seekh Kebab":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Veg_Seekh_kebab.jpg?width=960",

    "Chicken Biryani":
        "https://commons.wikimedia.org/wiki/Special:FilePath/ChickenBiryani.jpg?width=960",

    "Paneer Biryani":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Paneer_Biriyani_02.jpg?width=960",
            "Paneer Butter Masala":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Paneer_Butter_Masala.jpg?width=960",

    "Shahi Paneer":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Shahi%20Paneer.jpg?width=960",

    "Paneer Kadai":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Kadai%20Paneer.JPG?width=960",
            "Paneer Tikka Pizza":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Paneer_Tikka_Pizza.jpg?width=960",

    "Veg Fried Rice":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Veg_Fried_Rice.jpg?width=960",

    "Paneer Tikka":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Paneer_tikka.jpg?width=960",
            "Tandoori Paneer":
        "https://commons.wikimedia.org/wiki/Special:FilePath/TandooriPaneer.JPG?width=960",

    "Tandoori Roti":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Tandoori_roti.jpg?width=960",

    "Veg Seekh Kebab":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Veg_Seekh_kebab.jpg?width=960",
            "Idli Sambar":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Idli_sambar.JPG?width=960",
            "Masala Dosa":
        "https://commons.wikimedia.org/wiki/Special:FilePath/MasalaDosa.jpg?width=960",
            "Ghee Podi Dosa":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Podi_Dosa.jpg?width=960",

    "Plain Dosa":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Plain_Dosa.jpg?width=960",

    "Onion Uttapam":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Onion_Uthappam.jpg?width=960",

    "Masala Dosa":
        "https://commons.wikimedia.org/wiki/Special:FilePath/MasalaDosa.jpg?width=960",

    "Gulab Jamun":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Gulab_Jamun.jpg?width=960",

    "Margherita Pizza":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Margherita_Pizza.jpg?width=960",

           "Farmhouse Pizza":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Farmhouse_Pizza-Domino's-Ahmedabad-Gujarat-202013-1.jpg?width=960",

    "Butter Naan":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Butter_naan.jpg?width=960",

    "Crispy Veg Burger":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Veggie_burger.jpg?width=960",

    "Ultimate Cheeseburger":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Cheeseburger.jpg?width=960",
    "Veg Hakka Noodles":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Vegetable_Hakka_Noodles.jpg?width=960",

    "Veg Fried Rice":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Veg_Fried_Rice.jpg?width=960",

    "Paneer Chilli":
        "https://commons.wikimedia.org/wiki/Special:FilePath/Paneer_Chilli.jpg?width=960"

}

headers = {
    "User-Agent": "CRAVORA-FoodProject/1.0 (student project)"
}

connection = sqlite3.connect(DATABASE)
updated = 0

for food_name, image_url in IMAGE_MAP.items():

    try:
        response = requests.get(
            image_url,
            headers=headers,
            timeout=20
        )

        content_type = response.headers.get(
            "Content-Type", ""
        )

        if response.status_code == 200 and "image/" in content_type:

            connection.execute(
                "UPDATE menu SET image = ? WHERE name = ?",
                (response.url, food_name)
            )

            updated += 1
            print("VERIFIED:", food_name)

        else:
            print("SKIPPED:", food_name,
                  response.status_code, content_type)

    except requests.RequestException as error:
        print("ERROR:", food_name, error)

connection.commit()
connection.close()

print("\nImage update completed!")
print("Verified and updated:", updated)
