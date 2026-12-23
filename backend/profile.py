import uuid

from backend.dynamodb import get_storage


def get_customer_profile(customer_id):
    customer = get_storage().get_customer_by_id(customer_id)
    if not customer:
        return None
    customer.pop("password", None)
    if not isinstance(customer.get("addresses"), list):
        customer["addresses"] = []
    return customer


def update_customer_profile(customer_id, name, phone=""):
    name = (name or "").strip()
    phone = (phone or "").strip()
    if not name or len(name) > 80 or len(phone) > 20:
        return False
    return get_storage().update_customer(customer_id, {
        "name": name,
        "phone": phone,
    })


def add_delivery_address(customer_id, label, full_address, is_default=False):
    label = (label or "Home").strip()[:40]
    full_address = (full_address or "").strip()
    if len(full_address) < 10 or len(full_address) > 500:
        return False, "Address must be between 10 and 500 characters."

    customer = get_storage().get_customer_by_id(customer_id)
    if not customer:
        return False, "Customer not found."

    addresses = list(customer.get("addresses") or [])
    if len(addresses) >= 10:
        return False, "You can save up to 10 delivery addresses."

    make_default = bool(is_default) or len(addresses) == 0
    if make_default:
        for addr in addresses:
            addr["is_default"] = False

    addresses.append({
        "address_id": str(uuid.uuid4())[:8],
        "label": label,
        "full_address": full_address,
        "is_default": make_default,
    })

    get_storage().update_customer(customer_id, {"addresses": addresses})
    return True, "Delivery address saved."


def set_default_address(customer_id, address_id):
    customer = get_storage().get_customer_by_id(customer_id)
    if not customer:
        return False
    addresses = list(customer.get("addresses") or [])
    found = False
    for addr in addresses:
        if addr.get("address_id") == address_id:
            addr["is_default"] = True
            found = True
        else:
            addr["is_default"] = False
    if not found:
        return False
    return get_storage().update_customer(customer_id, {"addresses": addresses})


def delete_delivery_address(customer_id, address_id):
    customer = get_storage().get_customer_by_id(customer_id)
    if not customer:
        return False
    addresses = [
        a for a in (customer.get("addresses") or [])
        if a.get("address_id") != address_id
    ]
    if addresses and not any(a.get("is_default") for a in addresses):
        addresses[0]["is_default"] = True
    return get_storage().update_customer(customer_id, {"addresses": addresses})
