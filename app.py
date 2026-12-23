
from flask import (
    Flask, render_template, jsonify, request,
    redirect, url_for, session, flash
)
import os
import hmac

from backend.auth import (
    register_customer,
    login_customer,
    register_restaurant,
    login_restaurant,
    initialize_auth_tables
)

from backend.database import (
    initialize_database,
    get_db_connection
)

from backend.restaurants import (
    get_all_restaurants,
    get_restaurant_details,
    get_restaurant_menu,
    get_available_restaurant_menu,
    add_menu_item,
    update_menu_item,
    delete_menu_item,
    update_menu_availability,
    initialize_menu_table,
    initialize_reviews_table,
    add_restaurant_review,
    get_restaurant_reviews,
    get_restaurant_rating
)

from backend.orders import (
    place_order,
    get_customer_orders,
    get_restaurant_orders,
    update_order_status,
    update_delivery_partner,
    update_delivery_location,
    has_customer_completed_order,
    initialize_orders_table
)


# ================= APP CONFIGURATION =================

app = Flask(__name__)

app.secret_key = (
    os.environ.get("CRAVORA_SECRET_KEY")
    or os.urandom(32)
)

initialize_database()
initialize_auth_tables()
initialize_menu_table()
initialize_orders_table()
initialize_reviews_table()
# ================= HOME PAGE =================

@app.route("/")
def home():
    return render_template("index.html")


# ================= CUSTOMER REGISTRATION =================

@app.route("/customer/register", methods=["GET", "POST"])
def customer_register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password:
            flash("Please fill in all required fields.")
            return redirect(url_for("customer_register"))

        if len(name) > 80 or len(email) > 254:
            flash("Please enter valid registration details.")
            return redirect(url_for("customer_register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("customer_register"))

        if password != confirm_password:
            flash("Passwords do not match.")
            return redirect(url_for("customer_register"))

        try:
            customer = register_customer(name, email, password)

            if customer is None:
                flash("This email is already registered.")
                return redirect(url_for("customer_register"))

            session.clear()
            session["customer_id"] = customer["customer_id"]
            session["customer_name"] = customer["name"]
            session["user_role"] = "customer"

            flash("Welcome to CRAVORA! Registration successful.")
            return redirect(url_for("home"))

        except Exception:
            app.logger.exception("Customer registration failed")
            flash("Registration is temporarily unavailable.")
            return redirect(url_for("customer_register"))

    return render_template("customer/register.html")


# ================= CUSTOMER LOGIN =================

@app.route("/customer/login", methods=["GET", "POST"])
def customer_login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter your email and password.")
            return redirect(url_for("customer_login"))

        try:
            customer = login_customer(email, password)

            if customer is None:
                flash("Incorrect email or password.")
                return redirect(url_for("customer_login"))

            session.clear()
            session["customer_id"] = customer["customer_id"]
            session["customer_name"] = customer["name"]
            session["user_role"] = "customer"

            flash("Login successful. Welcome back!")
            return redirect(url_for("home"))

        except Exception:
            app.logger.exception("Customer login failed")
            flash("Login is temporarily unavailable.")
            return redirect(url_for("customer_login"))

    return render_template("customer/login.html")


# ================= CUSTOMER CART =================

@app.route("/customer/cart")
def customer_cart():

    if session.get("user_role") != "customer":
        flash("Please log in as a customer to access your cart.")
        return redirect(url_for("customer_login"))

    return render_template("customer/cart.html")


# ================= CUSTOMER CHECKOUT =================

@app.route("/customer/checkout", methods=["GET", "POST"])
def customer_checkout():

    if session.get("user_role") != "customer":

        if request.method == "POST":
            return jsonify({
                "error": "Please log in as a customer."
            }), 401

        flash("Please log in as a customer to checkout.")
        return redirect(url_for("customer_login"))

    if request.method == "GET":
        return render_template("customer/checkout.html")

    try:

        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify({
                "error": "Invalid checkout request."
            }), 400

        address = str(data.get("address", "")).strip()
        requested_items = data.get("items")

        if len(address) < 10 or len(address) > 500:
            return jsonify({
                "error": "Please enter a valid delivery address."
            }), 400

        if (
            not isinstance(requested_items, list)
            or not requested_items
            or len(requested_items) > 30
        ):
            return jsonify({
                "error": "Your cart is empty or invalid."
            }), 400

        restaurants = get_all_restaurants()
        available_items = {}

        for restaurant in restaurants:

            menu_items = get_restaurant_menu(
                restaurant["restaurant_id"]
            )

            for menu_item in menu_items:

                available_items[menu_item["item_id"]] = {
                    **menu_item,
                    "restaurant_name": restaurant["name"]
                }

        order_items = []
        restaurant_id = None
        total_amount = 0

        for requested in requested_items:

            if not isinstance(requested, dict):
                return jsonify({
                    "error": "Invalid food item."
                }), 400

            item_id = requested.get("item_id")
            quantity = requested.get("quantity")

            if (
                not isinstance(item_id, str)
                or not isinstance(quantity, int)
                or isinstance(quantity, bool)
                or quantity < 1
                or quantity > 20
            ):
                return jsonify({
                    "error": "Invalid item or quantity."
                }), 400

            food = available_items.get(item_id)

            if not food or food.get("available") != 1:
                return jsonify({
                    "error": "A selected food item is unavailable."
                }), 400

            if restaurant_id is None:
                restaurant_id = food["restaurant_id"]

            elif restaurant_id != food["restaurant_id"]:
                return jsonify({
                    "error": "Please order from only one restaurant at a time."
                }), 400

            price = float(food["price"])
            item_total = price * quantity
            total_amount += item_total

            order_items.append({
                "item_id": item_id,
                "name": food["name"],
                "price": price,
                "quantity": quantity,
                "subtotal": round(item_total, 2)
            })

        order = place_order(
            session["customer_id"],
            restaurant_id,
            order_items,
            round(total_amount, 2),
            address
        )

        return jsonify({
            "message": "Order placed successfully!",
            "order_id": order["order_id"],
            "total_amount": round(total_amount, 2)
        }), 201

    except Exception:
        app.logger.exception("Customer checkout failed")

        return jsonify({
            "error": "Unable to place your order. Please try again."
        }), 500


# ================= CUSTOMER MY ORDERS =================

@app.route("/customer/orders")
def customer_orders():

    if session.get("user_role") != "customer":
        flash("Please log in as a customer to view your orders.")
        return redirect(url_for("customer_login"))

    try:

        customer_id = session.get("customer_id")
        orders = get_customer_orders(customer_id)

        return render_template(
            "customer/orders.html",
            orders=orders
        )

    except Exception:
        app.logger.exception("Loading customer orders failed")
        flash("Unable to load your orders.")
        return redirect(url_for("home"))


# ================= CUSTOMER TRACKING API =================

@app.route("/customer/orders/<order_id>/tracking")
def customer_order_tracking(order_id):

    if session.get("user_role") != "customer":
        return jsonify({
            "error": "Customer login required."
        }), 401

    try:

        customer_id = session.get("customer_id")

        # Retrieve only this customer's orders.
        customer_orders = get_customer_orders(customer_id)

        # Verify that the requested order belongs to this customer.
        order = next(
            (
                item for item in customer_orders
                if item["order_id"] == order_id
            ),
            None
        )

        if order is None:
            return jsonify({
                "error": "Order not found."
            }), 404

        return jsonify({
            "order_id": order["order_id"],
            "status": order["status"],
            "delivery_partner_name": order["delivery_partner_name"],
            "delivery_partner_phone": order["delivery_partner_phone"],
            "estimated_delivery_time": order["estimated_delivery_time"],
            "delivery_latitude": order["delivery_latitude"],
            "delivery_longitude": order["delivery_longitude"],
            "location_updated_at": order["location_updated_at"]
        }), 200

    except Exception:
        app.logger.exception("Customer order tracking failed")

        return jsonify({
            "error": "Unable to retrieve tracking information."
        }), 500


# ================= CUSTOMER RESTAURANT DETAILS =================

@app.route("/restaurants/<restaurant_id>")
def customer_restaurant_details(restaurant_id):

    restaurant = get_restaurant_details(restaurant_id)

    if restaurant is None:
        flash("Restaurant not found.")
        return redirect(url_for("home"))

    menu_items = get_available_restaurant_menu(restaurant_id)
    reviews = get_restaurant_reviews(restaurant_id)
    rating = get_restaurant_rating(restaurant_id)

    return render_template(
        "customer/restaurant_details.html",
        restaurant=restaurant,
        menu_items=menu_items,
        reviews=reviews,
        rating=rating
    )


# ================= CUSTOMER SUBMIT REVIEW =================

@app.route(
    "/restaurants/<restaurant_id>/review",
    methods=["POST"]
)
def customer_submit_review(restaurant_id):

    if session.get("user_role") != "customer":
        flash("Please log in as a customer to submit a review.")
        return redirect(url_for("customer_login"))

    try:

        customer_id = session.get("customer_id")
        customer_name = session.get("customer_name", "Customer")

        restaurant = get_restaurant_details(restaurant_id)

        if restaurant is None:
            flash("Restaurant not found.")
            return redirect(url_for("home"))

        if not has_customer_completed_order(
            customer_id,
            restaurant_id
        ):
            flash("You can review this restaurant after your order is delivered.")
            return redirect(url_for(
                "customer_restaurant_details",
                restaurant_id=restaurant_id
            ))

        rating = request.form.get("rating", "")
        comment = request.form.get("comment", "")

        if not rating or not comment.strip():
            flash("Please provide a rating and review.")
            return redirect(url_for(
                "customer_restaurant_details",
                restaurant_id=restaurant_id
            ))

        success = add_restaurant_review(
            restaurant_id,
            customer_id,
            customer_name,
            rating,
            comment
        )

        if success:
            flash("Thank you! Your restaurant review has been saved.")
        else:
            flash("Please provide a valid rating and review.")

    except Exception:
        app.logger.exception("Submitting restaurant review failed")
        flash("Unable to submit your review right now.")

    return redirect(url_for(
        "customer_restaurant_details",
        restaurant_id=restaurant_id
    ))


# ================= CUSTOMER LOGOUT =================

@app.route("/customer/logout")
def customer_logout():

    session.clear()
    flash("You have been logged out.")

    return redirect(url_for("home"))


# ================= RESTAURANT REGISTRATION =================

@app.route("/restaurant/register", methods=["GET", "POST"])
def restaurant_register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password:
            flash("Please fill in all required fields.")
            return redirect(url_for("restaurant_register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("restaurant_register"))

        if password != confirm_password:
            flash("Passwords do not match.")
            return redirect(url_for("restaurant_register"))

        try:

            restaurant = register_restaurant(
                name,
                email,
                password
            )

            if restaurant is None:
                flash("This restaurant email is already registered.")
                return redirect(url_for("restaurant_register"))

            flash("Restaurant registration successful! Please log in.")
            return redirect(url_for("restaurant_login"))

        except Exception:
            app.logger.exception("Restaurant registration failed")
            flash("Restaurant registration is temporarily unavailable.")
            return redirect(url_for("restaurant_register"))

    return render_template("restaurant/register.html")


# ================= RESTAURANT LOGIN =================

@app.route("/restaurant/login", methods=["GET", "POST"])
def restaurant_login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter your email and password.")
            return redirect(url_for("restaurant_login"))

        try:

            restaurant = login_restaurant(email, password)

            if restaurant is None:
                flash("Incorrect restaurant email or password.")
                return redirect(url_for("restaurant_login"))

            session.clear()
            session["restaurant_id"] = restaurant["restaurant_id"]
            session["restaurant_name"] = restaurant["name"]
            session["user_role"] = "restaurant"

            return redirect(url_for("restaurant_dashboard"))

        except Exception:
            app.logger.exception("Restaurant login failed")
            flash("Restaurant login is temporarily unavailable.")
            return redirect(url_for("restaurant_login"))

    return render_template("restaurant/login.html")


# ================= RESTAURANT DASHBOARD =================

@app.route("/restaurant/dashboard")
def restaurant_dashboard():

    if session.get("user_role") != "restaurant":
        flash("Please sign in with an authorized restaurant account.")
        return redirect(url_for("restaurant_login"))

    restaurant_id = session.get("restaurant_id")

    restaurant = get_restaurant_details(restaurant_id)
    menu_items = get_restaurant_menu(restaurant_id)

    if restaurant is None:
        session.clear()
        flash("Restaurant account not found. Please log in again.")
        return redirect(url_for("restaurant_login"))

    return render_template(
        "restaurant/dashboard.html",
        restaurant=restaurant,
        menu_items=menu_items
    )


# ================= RESTAURANT ORDERS PAGE =================

@app.route("/restaurant/orders")
def restaurant_orders():

    if session.get("user_role") != "restaurant":
        flash("Please log in as a restaurant.")
        return redirect(url_for("restaurant_login"))

    restaurant_id = session.get("restaurant_id")
    orders = get_restaurant_orders(restaurant_id)

    return render_template(
        "restaurant/orders.html",
        orders=orders
    )


# ================= UPDATE RESTAURANT ORDER STATUS =================

@app.route(
    "/restaurant/orders/update/<order_id>",
    methods=["POST"]
)
def restaurant_update_order(order_id):

    if session.get("user_role") != "restaurant":
        return redirect(url_for("restaurant_login"))

    restaurant_id = session.get("restaurant_id")
    status = request.form.get("status", "")

    try:

        updated = update_order_status(
            order_id,
            restaurant_id,
            status
        )

        if updated:
            flash("Order status updated successfully!")
        else:
            flash("Order could not be updated.")

    except Exception:
        app.logger.exception("Order status update failed")
        flash("Unable to update order status.")

    return redirect(url_for("restaurant_orders"))


# ================= DELIVERY PARTNER DETAILS =================

@app.route(
    "/restaurant/orders/delivery-partner/<order_id>",
    methods=["POST"]
)
def restaurant_update_delivery_partner(order_id):

    if session.get("user_role") != "restaurant":
        return redirect(url_for("restaurant_login"))

    restaurant_id = session.get("restaurant_id")

    partner_name = request.form.get(
        "partner_name", ""
    ).strip()

    partner_phone = request.form.get(
        "partner_phone", ""
    ).strip()

    estimated_time = request.form.get(
        "estimated_delivery_time", ""
    ).strip()

    if not partner_name or len(partner_name) > 80:
        flash("Enter a valid delivery partner name.")
        return redirect(url_for("restaurant_orders"))

    if not partner_phone or len(partner_phone) > 20:
        flash("Enter a valid delivery partner contact number.")
        return redirect(url_for("restaurant_orders"))

    if not estimated_time or len(estimated_time) > 80:
        flash("Enter a valid estimated delivery time.")
        return redirect(url_for("restaurant_orders"))

    try:

        updated = update_delivery_partner(
            order_id,
            restaurant_id,
            partner_name,
            partner_phone,
            estimated_time
        )

        if updated:
            flash("Delivery partner details saved!")
        else:
            flash("Partner details could not be updated. Check the order status.")

    except Exception:
        app.logger.exception("Updating delivery partner failed")
        flash("Unable to save delivery partner details.")

    return redirect(url_for("restaurant_orders"))


# ================= DELIVERY LOCATION UPDATE =================

@app.route(
    "/restaurant/orders/location/<order_id>",
    methods=["POST"]
)
def restaurant_update_delivery_location(order_id):

    if session.get("user_role") != "restaurant":
        return jsonify({
            "error": "Restaurant login required."
        }), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Invalid location data."
        }), 400

    latitude = data.get("latitude")
    longitude = data.get("longitude")

    try:

        updated = update_delivery_location(
            order_id,
            session.get("restaurant_id"),
            latitude,
            longitude
        )

        if not updated:
            return jsonify({
                "error": "Location could not be updated. Check the order status and coordinates."
            }), 400

        return jsonify({
            "message": "Delivery location updated successfully."
        })

    except Exception:
        app.logger.exception("Updating delivery location failed")

        return jsonify({
            "error": "Unable to update delivery location."
        }), 500


# ================= ADD FOOD ITEM =================

@app.route("/restaurant/menu/add", methods=["POST"])
def restaurant_add_menu_item():

    if session.get("user_role") != "restaurant":
        return redirect(url_for("restaurant_login"))

    restaurant_id = session.get("restaurant_id")

    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    image = request.form.get("image", "").strip()

    try:

        price = float(request.form.get("price", 0))

        if price <= 0:
            raise ValueError

    except (ValueError, TypeError):
        flash("Please enter a valid food price.")
        return redirect(url_for("restaurant_dashboard"))

    if not name:
        flash("Food name is required.")
        return redirect(url_for("restaurant_dashboard"))

    try:

        item = add_menu_item(
            restaurant_id,
            name,
            description,
            price,
            image
        )

        if item:
            flash("Food item added successfully!")
        else:
            flash("Could not add food item.")

    except Exception:
        app.logger.exception("Adding menu item failed")
        flash("Food item could not be added.")

    return redirect(url_for("restaurant_dashboard"))


# ================= UPDATE FOOD ITEM =================

@app.route("/restaurant/menu/update/<item_id>", methods=["POST"])
def restaurant_update_menu_item(item_id):

    if session.get("user_role") != "restaurant":
        return redirect(url_for("restaurant_login"))

    restaurant_id = session.get("restaurant_id")

    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    image = request.form.get("image", "").strip()

    try:

        price = float(request.form.get("price", 0))

        if price <= 0:
            raise ValueError

    except (ValueError, TypeError):
        flash("Please enter a valid food price.")
        return redirect(url_for("restaurant_dashboard"))

    if not name:
        flash("Food name is required.")
        return redirect(url_for("restaurant_dashboard"))

    try:

        updated = update_menu_item(
            item_id,
            restaurant_id,
            name,
            description,
            price,
            image
        )

        flash(
            "Food item updated successfully!"
            if updated else
            "Food item could not be found."
        )

    except Exception:
        app.logger.exception("Updating menu item failed")
        flash("Food item could not be updated.")

    return redirect(url_for("restaurant_dashboard"))


# ================= DELETE FOOD ITEM =================

@app.route("/restaurant/menu/delete/<item_id>", methods=["POST"])
def restaurant_delete_menu_item(item_id):

    if session.get("user_role") != "restaurant":
        return redirect(url_for("restaurant_login"))

    restaurant_id = session.get("restaurant_id")

    try:

        deleted = delete_menu_item(
            item_id,
            restaurant_id
        )

        flash(
            "Food item deleted successfully!"
            if deleted else
            "Food item could not be found."
        )

    except Exception:
        app.logger.exception("Deleting menu item failed")
        flash("Food item could not be deleted.")

    return redirect(url_for("restaurant_dashboard"))


# ================= FOOD AVAILABILITY =================

@app.route(
    "/restaurant/menu/availability/<item_id>",
    methods=["POST"]
)
def restaurant_toggle_availability(item_id):

    if session.get("user_role") != "restaurant":
        return redirect(url_for("restaurant_login"))

    restaurant_id = session.get("restaurant_id")
    available = request.form.get("available") == "1"

    try:

        updated = update_menu_availability(
            item_id,
            restaurant_id,
            available
        )

        flash(
            "Food availability updated!"
            if updated else
            "Food item could not be found."
        )

    except Exception:
        app.logger.exception("Changing food availability failed")
        flash("Availability could not be updated.")

    return redirect(url_for("restaurant_dashboard"))


# ================= RESTAURANT LOGOUT =================

@app.route("/restaurant/logout")
def restaurant_logout():

    if session.get("user_role") != "restaurant":
        return redirect(url_for("restaurant_login"))

    session.clear()
    return redirect(url_for("restaurant_login"))


# ================= PUBLIC FOOD MENU API =================

@app.route("/api/menu")
def api_menu():

    try:

        restaurants = get_all_restaurants()
        all_items = []

        for restaurant in restaurants:

            menu_items = get_restaurant_menu(
                restaurant["restaurant_id"]
            )

            for item in menu_items:

                if item.get("available") == 1:
                    item["restaurant_name"] = restaurant["name"]
                    all_items.append(item)

        return jsonify(all_items)

    except Exception:
        app.logger.exception("Loading food menu failed")

        return jsonify({
            "error": "Food menu is temporarily unavailable"
        }), 500


# ================= PUBLIC RESTAURANT API =================

@app.route("/api/restaurants")
def api_restaurants():

    try:

        restaurants = get_all_restaurants()
        return jsonify(restaurants)

    except Exception:
        app.logger.exception("Loading restaurants failed")

        return jsonify({
            "error": "Restaurant information unavailable"
        }), 500


# ================= ADMIN LOGIN =================

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        admin_username = os.environ.get("CRAVORA_ADMIN_USERNAME")
        admin_password = os.environ.get("CRAVORA_ADMIN_PASSWORD")

        if not admin_username or not admin_password:
            flash("Admin login is not configured.")
            return redirect(url_for("admin_login"))

        if (
            hmac.compare_digest(username, admin_username)
            and hmac.compare_digest(password, admin_password)
        ):

            session.clear()
            session["user_role"] = "admin"
            session["admin_username"] = username

            flash("Welcome to CRAVORA Admin Dashboard!")
            return redirect(url_for("admin_dashboard"))

        flash("Incorrect administrator username or password.")
        return redirect(url_for("admin_login"))

    return render_template("admin/login.html")
# ================= ADMIN DASHBOARD ANALYTICS =================

@app.route("/admin/dashboard")
def admin_dashboard():

    if session.get("user_role") != "admin":
        flash("Please sign in as an administrator.")
        return redirect(url_for("admin_login"))

    connection = None

    try:

        initialize_menu_table()
        initialize_orders_table()

        connection = get_db_connection()

        stats = {}

        stats["total_customers"] = connection.execute("""
            SELECT COUNT(*) FROM customers
        """).fetchone()[0]

        stats["total_restaurants"] = connection.execute("""
            SELECT COUNT(*) FROM restaurants
        """).fetchone()[0]

        stats["total_food_items"] = connection.execute("""
            SELECT COUNT(*) FROM menu
        """).fetchone()[0]

        stats["total_orders"] = connection.execute("""
            SELECT COUNT(*) FROM orders
        """).fetchone()[0]

        stats["total_revenue"] = connection.execute("""
            SELECT COALESCE(SUM(total_amount), 0)
            FROM orders
            WHERE status = 'Delivered'
        """).fetchone()[0]

        return render_template(
            "admin/dashboard.html",
            stats=stats
        )

    except Exception:
        app.logger.exception("Admin dashboard analytics failed")
        flash("Unable to load dashboard statistics.")
        return redirect(url_for("admin_login"))

    finally:
        if connection is not None:
            connection.close()


# ================= ADMIN CUSTOMER MANAGEMENT =================

@app.route("/admin/customers")
def admin_customers():

    if session.get("user_role") != "admin":
        flash("Administrator login required.")
        return redirect(url_for("admin_login"))

    connection = None

    try:
        connection = get_db_connection()

        customers = connection.execute("""
            SELECT customer_id, name, email
            FROM customers
            ORDER BY name
        """).fetchall()

        return render_template(
            "admin/customers.html",
            customers=customers
        )

    except Exception:
        app.logger.exception("Loading admin customers failed")
        flash("Unable to load customers.")
        return redirect(url_for("admin_dashboard"))

    finally:
        if connection is not None:
            connection.close()


# ================= ADMIN RESTAURANT MANAGEMENT =================

@app.route("/admin/restaurants")
def admin_restaurants():

    if session.get("user_role") != "admin":
        flash("Administrator login required.")
        return redirect(url_for("admin_login"))

    connection = None

    try:
        connection = get_db_connection()

        restaurants = connection.execute("""
            SELECT restaurant_id, name, email
            FROM restaurants
            ORDER BY name
        """).fetchall()

        return render_template(
            "admin/restaurants.html",
            restaurants=restaurants
        )

    except Exception:
        app.logger.exception("Loading admin restaurants failed")
        flash("Unable to load restaurants.")
        return redirect(url_for("admin_dashboard"))

    finally:
        if connection is not None:
            connection.close()


# ================= ADMIN ORDER MANAGEMENT =================

@app.route("/admin/orders")
def admin_orders():

    if session.get("user_role") != "admin":
        flash("Administrator login required.")
        return redirect(url_for("admin_login"))

    connection = None

    try:
        connection = get_db_connection()

        orders = connection.execute("""
            SELECT
                order_id,
                customer_id,
                restaurant_id,
                items,
                total_amount,
                delivery_address,
                status,
                created_at
            FROM orders
            ORDER BY created_at DESC
        """).fetchall()

        return render_template(
            "admin/orders.html",
            orders=orders
        )

    except Exception:
        app.logger.exception("Loading admin orders failed")
        flash("Unable to load orders.")
        return redirect(url_for("admin_dashboard"))

    finally:
        if connection is not None:
            connection.close()


# ================= ADMIN FOOD MANAGEMENT =================

@app.route("/admin/foods")
def admin_foods():

    if session.get("user_role") != "admin":
        flash("Administrator login required.")
        return redirect(url_for("admin_login"))

    connection = None

    try:
        connection = get_db_connection()

        foods = connection.execute("""
            SELECT
                menu.item_id,
                menu.name,
                menu.description,
                menu.price,
                menu.available,
                restaurants.name AS restaurant_name
            FROM menu
            LEFT JOIN restaurants
            ON menu.restaurant_id = restaurants.restaurant_id
            ORDER BY menu.name
        """).fetchall()

        return render_template(
            "admin/foods.html",
            foods=foods
        )

    except Exception:
        app.logger.exception("Loading admin foods failed")
        flash("Unable to load food items.")
        return redirect(url_for("admin_dashboard"))

    finally:
        if connection is not None:
            connection.close()


# ================= ADMIN REVIEW MANAGEMENT =================

@app.route("/admin/reviews")
def admin_reviews():

    if session.get("user_role") != "admin":
        flash("Administrator login required.")
        return redirect(url_for("admin_login"))

    connection = None

    try:
        connection = get_db_connection()

        reviews = connection.execute("""
            SELECT
                restaurant_reviews.review_id,
                restaurant_reviews.customer_name,
                restaurant_reviews.rating,
                restaurant_reviews.comment,
                restaurant_reviews.created_at,
                restaurants.name AS restaurant_name
            FROM restaurant_reviews
            LEFT JOIN restaurants
            ON restaurant_reviews.restaurant_id =
               restaurants.restaurant_id
            ORDER BY restaurant_reviews.created_at DESC
        """).fetchall()

        return render_template(
            "admin/reviews.html",
            reviews=reviews
        )

    except Exception:
        app.logger.exception("Loading admin reviews failed")
        flash("Unable to load reviews.")
        return redirect(url_for("admin_dashboard"))

    finally:
        if connection is not None:
            connection.close()


# ================= ADMIN LOGOUT =================

@app.route("/admin/logout")
def admin_logout():

    if session.get("user_role") != "admin":
        return redirect(url_for("admin_login"))

    session.clear()
    return redirect(url_for("admin_login"))


# ================= RUN APPLICATION =================

if __name__ == "__main__":
    app.run(
        debug=os.environ.get("FLASK_DEBUG") == "1"
    )