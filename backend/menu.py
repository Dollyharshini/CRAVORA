import uuid

from backend.dynamodb import get_storage


def get_all_available_menu_items():
    return get_storage().list_menu_items(available_only=True)


def get_all_menu_items():
    return get_storage().list_menu_items(available_only=False)


def get_recommended_dishes(limit=8):
    items = get_storage().list_menu_items(available_only=True)
    recommended = [i for i in items if i.get("is_recommended")]
    if len(recommended) < limit:
        seen = {i["item_id"] for i in recommended}
        for i in items:
            if i["item_id"] not in seen:
                recommended.append(i)
            if len(recommended) >= limit:
                break
    return recommended[:limit]


def get_restaurant_menu(restaurant_id):
    return get_storage().list_menu_items(restaurant_id=restaurant_id, available_only=False)


def get_available_restaurant_menu(restaurant_id):
    return get_storage().list_menu_items(restaurant_id=restaurant_id, available_only=True)


def get_menu_item_by_id(item_id):
    return get_storage().get_menu_item_by_id(item_id)


def get_menu_items_by_ids(item_ids):
    return get_storage().get_menu_items_by_ids(item_ids)


def add_menu_item(
    restaurant_id, name, description, price, image="",
    is_veg=True, category="Main Course", is_recommended=False, available=True
):
    name = (name or "").strip()
    description = (description or "").strip()
    image = (image or "").strip()
    if not name or float(price) <= 0:
        return None

    item = {
        "item_id": str(uuid.uuid4()),
        "restaurant_id": restaurant_id,
        "name": name,
        "description": description,
        "price": round(float(price), 2),
        "image": image,
        "available": 1 if available else 0,
        "is_veg": 1 if is_veg else 0,
        "category": (category or "Main Course").strip()[:50],
        "is_recommended": 1 if is_recommended else 0,
    }
    return get_storage().create_menu_item(item)


def update_menu_item(
    item_id, restaurant_id, name, description, price, image="",
    is_veg=None, category=None, is_recommended=None, available=None
):
    name = (name or "").strip()
    description = (description or "").strip()
    image = (image or "").strip()
    if not name or float(price) <= 0:
        return False

    updates = {
        "name": name,
        "description": description,
        "price": round(float(price), 2),
        "image": image,
    }
    if is_veg is not None:
        updates["is_veg"] = 1 if is_veg else 0
    if category is not None:
        updates["category"] = category.strip()[:50] or "Main Course"
    if is_recommended is not None:
        updates["is_recommended"] = 1 if is_recommended else 0
    if available is not None:
        updates["available"] = 1 if available else 0

    return get_storage().update_menu_item(
        item_id, updates, restaurant_id=restaurant_id
    )


def delete_menu_item(item_id, restaurant_id=None):
    return get_storage().delete_menu_item(item_id, restaurant_id=restaurant_id)


def update_menu_availability(item_id, restaurant_id, available):
    return get_storage().update_menu_item(
        item_id, {"available": 1 if available else 0}, restaurant_id=restaurant_id
    )
