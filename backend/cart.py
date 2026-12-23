from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from backend.config import Config
from backend.dynamodb import get_storage


def _money(val):
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_totals(items, promo_code=""):
    subtotal = sum(
        (_money(i["price"]) * int(i["quantity"]) for i in items),
        Decimal("0.00"),
    )
    subtotal = _money(subtotal)

    delivery_fee = (
        Decimal("0.00")
        if subtotal == 0 or subtotal >= _money(Config.FREE_DELIVERY_THRESHOLD)
        else _money(Config.DELIVERY_FEE)
    )

    code = (promo_code or "").strip().upper()
    discount = Decimal("0.00")
    promo_applied = ""
    promo_error = ""

    if code:
        promo = Config.PROMO_CODES.get(code)
        if not promo:
            promo_error = "Invalid promo code."
        elif subtotal < _money(promo["min_order"]):
            promo_error = f"{code} requires a minimum order of ₹{promo['min_order']:.0f}."
        else:
            promo_applied = code
            if promo["type"] == "percent":
                raw = subtotal * Decimal(str(promo["value"])) / Decimal("100")
                discount = min(_money(raw), _money(promo["max_discount"]))
            elif promo["type"] == "flat":
                discount = min(_money(promo["value"]), subtotal)
            elif promo["type"] == "free_delivery":
                discount = delivery_fee

    taxable = max(Decimal("0.00"), subtotal - discount)
    tax = _money(taxable * _money(Config.TAX_RATE))
    total = _money(max(Decimal("0.00"), subtotal - discount + delivery_fee + tax))

    return {
        "subtotal": float(subtotal),
        "delivery_fee": float(delivery_fee),
        "tax_amount": float(tax),
        "discount_amount": float(discount),
        "promo_code": promo_applied,
        "promo_error": promo_error,
        "total_amount": float(total),
        "free_delivery_gap": float(
            max(Decimal("0.00"), _money(Config.FREE_DELIVERY_THRESHOLD) - subtotal)
        ),
    }


def get_customer_cart(customer_id, promo_code=""):
    cart = get_storage().get_cart(customer_id)
    raw_items = cart.get("items") or []

    # Refresh prices & availability against live menu
    item_ids = [i.get("item_id") for i in raw_items if i.get("item_id")]
    live_menu = get_storage().get_menu_items_by_ids(item_ids)

    enriched = []
    for entry in raw_items:
        item = live_menu.get(entry.get("item_id"))
        if not item:
            continue
        qty = max(1, min(20, int(entry.get("quantity", 1))))
        price = float(item["price"])
        enriched.append({
            "item_id": item["item_id"],
            "restaurant_id": item["restaurant_id"],
            "restaurant_name": item.get("restaurant_name", ""),
            "name": item["name"],
            "price": price,
            "quantity": qty,
            "subtotal": round(price * qty, 2),
            "image": item.get("image", ""),
            "is_veg": int(item.get("is_veg", 1)),
            "available": int(item.get("available", 1)),
        })

    totals = calculate_totals(enriched, promo_code=promo_code)
    total_qty = sum(i["quantity"] for i in enriched)

    return {
        "customer_id": customer_id,
        "restaurant_id": enriched[0]["restaurant_id"] if enriched else None,
        "restaurant_name": enriched[0]["restaurant_name"] if enriched else "",
        "items": enriched,
        "item_count": total_qty,
        **totals,
    }


def get_cart_count(customer_id):
    if not customer_id:
        return 0
    cart = get_storage().get_cart(customer_id)
    return sum(int(i.get("quantity", 0)) for i in (cart.get("items") or []))


def add_item_to_cart(customer_id, item_id, quantity=1, replace=False):
    storage = get_storage()
    item = storage.get_menu_item_by_id(item_id)
    if not item or item.get("available") != 1:
        return False, "This food item is currently unavailable.", None

    quantity = max(1, min(20, int(quantity)))
    cart = storage.get_cart(customer_id)
    items = list(cart.get("items") or [])

    if (
        items
        and cart.get("restaurant_id")
        and cart.get("restaurant_id") != item["restaurant_id"]
    ):
        if not replace:
            return (
                False,
                f"Your cart has items from {cart.get('restaurant_name', 'another restaurant')}. Replace cart?",
                "conflict",
            )
        items = []

    found = False
    for entry in items:
        if entry.get("item_id") == item_id:
            new_qty = entry.get("quantity", 0) + quantity
            if new_qty > 20:
                return False, "Maximum quantity per item is 20.", None
            entry["quantity"] = new_qty
            found = True
            break

    if not found:
        items.append({
            "item_id": item_id,
            "name": item["name"],
            "price": float(item["price"]),
            "quantity": quantity,
        })

    storage.save_cart({
        "customer_id": customer_id,
        "restaurant_id": item["restaurant_id"],
        "restaurant_name": item.get("restaurant_name", ""),
        "items": items,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    })
    return True, f"{item['name']} added to your cart!", get_customer_cart(customer_id)


def update_cart_item_quantity(customer_id, item_id, quantity):
    storage = get_storage()
    cart = storage.get_cart(customer_id)
    items = list(cart.get("items") or [])
    quantity = int(quantity)

    if quantity <= 0:
        items = [i for i in items if i.get("item_id") != item_id]
    else:
        quantity = min(20, quantity)
        for entry in items:
            if entry.get("item_id") == item_id:
                entry["quantity"] = quantity
                break

    if not items:
        storage.clear_cart(customer_id)
    else:
        storage.save_cart({
            "customer_id": customer_id,
            "restaurant_id": cart.get("restaurant_id"),
            "restaurant_name": cart.get("restaurant_name", ""),
            "items": items,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
    return get_customer_cart(customer_id)


def remove_item_from_cart(customer_id, item_id):
    return update_cart_item_quantity(customer_id, item_id, 0)


def clear_customer_cart(customer_id):
    return get_storage().clear_cart(customer_id)
