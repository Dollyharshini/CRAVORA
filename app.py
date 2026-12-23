from collections import defaultdict
from datetime import timedelta
from functools import wraps
import hmac
import os
import re
import secrets
import time
from urllib.parse import urlparse

from flask import (
    Flask, flash, jsonify, redirect, render_template,
    request, session, url_for
)

from backend import admin as admin_service
from backend import auth as auth_service
from backend import cart as cart_service
from backend import menu as menu_service
from backend import orders as orders_service
from backend import profile as profile_service
from backend import restaurants as restaurant_service
from backend import sns as notification_service
from backend.config import Config
from backend.database import initialize_database


# ================= APP INITIALIZATION =================

def create_app():
    application = Flask(__name__)

    configured_secret = os.environ.get("CRAVORA_SECRET_KEY")
    if configured_secret:
        application.secret_key = configured_secret
    else:
        application.secret_key = secrets.token_hex(32)
        application.logger.warning(
            "CRAVORA_SECRET_KEY not set; using an ephemeral dev secret key."
        )

    application.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("CRAVORA_COOKIE_SECURE") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
    )

    if Config.STORAGE_BACKEND != "dynamodb":
        initialize_database()

    _register_security(application)
    _register_routes(application)
    _register_error_handlers(application)
    return application


# ================= VALIDATION & RATE LIMIT =================

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_LOGIN_ATTEMPTS = defaultdict(list)
LOGIN_WINDOW_SECONDS = 300
LOGIN_MAX_ATTEMPTS = 12


def _is_valid_email(email):
    return bool(email) and len(email) <= 254 and bool(EMAIL_RE.match(email))


def _is_safe_image_url(url):
    if not url:
        return True
    if url.startswith("/static/"):
        return True
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _rate_limited(scope):
    now = time.time()
    key = f"{scope}:{request.remote_addr or 'unknown'}"
    recent = [t for t in _LOGIN_ATTEMPTS[key] if now - t < LOGIN_WINDOW_SECONDS]
    _LOGIN_ATTEMPTS[key] = recent
    return len(recent) >= LOGIN_MAX_ATTEMPTS


def _record_failure(scope):
    _LOGIN_ATTEMPTS[f"{scope}:{request.remote_addr or 'unknown'}"].append(time.time())


def _clear_failures(scope):
    _LOGIN_ATTEMPTS.pop(f"{scope}:{request.remote_addr or 'unknown'}", None)


def get_csrf_token():
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def role_required(role, login_endpoint, api=False):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if session.get("user_role") != role:
                if api:
                    return jsonify({"error": f"{role.title()} login required."}), 401
                flash(f"Please sign in as a {role} to continue.", "warning")
                return redirect(url_for(login_endpoint))
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def _register_security(application):
    @application.context_processor
    def inject_globals():
        cart_count = 0
        unread_notifications = 0
        if session.get("user_role") == "customer" and session.get("customer_id"):
            try:
                cid = session["customer_id"]
                cart_count = cart_service.get_cart_count(cid)
                unread_notifications = notification_service.get_unread_count(cid)
            except Exception:
                pass
        return {
            "csrf_token": get_csrf_token,
            "nav_cart_count": cart_count,
            "nav_unread_notifications": unread_notifications,
            "aws_status": Config.aws_status(),
            "promo_codes": Config.PROMO_CODES,
            "cuisine_categories": Config.CUISINE_CATEGORIES,
            "free_delivery_threshold": Config.FREE_DELIVERY_THRESHOLD,
        }

    @application.before_request
    def check_csrf():
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            expected = session.get("csrf_token")
            provided = (
                request.headers.get("X-CSRF-Token")
                or request.form.get("csrf_token")
            )
            if not provided and request.is_json:
                body = request.get_json(silent=True)
                if isinstance(body, dict):
                    provided = body.get("csrf_token")

            if not expected or not provided or not hmac.compare_digest(
                str(expected), str(provided)
            ):
                if request.is_json or "application/json" in request.headers.get("Accept", ""):
                    return jsonify({"error": "Invalid or missing CSRF token."}), 400
                flash("Your session expired. Please try again.", "error")
                return redirect(request.referrer or url_for("home"))

    @application.after_request
    def set_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        return response


def _register_error_handlers(application):
    @application.errorhandler(404)
    def not_found(_):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Resource not found."}), 404
        return render_template(
            "error.html",
            code=404,
            title="Page Not Found",
            message="The dish or page you're craving isn't on our menu.",
        ), 404

    @application.errorhandler(500)
    def server_error(err):
        application.logger.exception("Unhandled error: %s", err)
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error."}), 500
        return render_template(
            "error.html",
            code=500,
            title="Something Went Wrong",
            message="Our kitchen hit a snag. Please try again in a moment.",
        ), 500


def _parse_menu_form(require_restaurant_id=False):
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    image = request.form.get("image", "").strip()
    category = request.form.get("category", "Main Course").strip()[:50]
    is_veg = request.form.get("is_veg") in ("1", "true", "on", "veg")
    is_recommended = request.form.get("is_recommended") in ("1", "true", "on")
    available = request.form.get("available", "1") in ("1", "true", "on")
    restaurant_id = request.form.get("restaurant_id", "").strip()

    if require_restaurant_id and not restaurant_id:
        return None, "Please select a restaurant."
    if not name or len(name) > 100:
        return None, "Please enter a valid food name (1-100 characters)."
    if len(description) > 500:
        return None, "Description must be 500 characters or fewer."
    if not _is_safe_image_url(image):
        return None, "Image URL must start with http://, https://, or /static/."
    try:
        price = float(request.form.get("price", 0))
        if price <= 0 or price > 100000:
            raise ValueError
    except (ValueError, TypeError):
        return None, "Please enter a valid food price."

    return {
        "restaurant_id": restaurant_id,
        "name": name,
        "description": description,
        "price": round(price, 2),
        "image": image,
        "category": category or "Main Course",
        "is_veg": is_veg,
        "is_recommended": is_recommended,
        "available": available,
    }, None


def _register_routes(application):

    # ================= HOME =================

    @application.route("/")
    def home():
        counts = restaurant_service.get_public_platform_counts()
        popular_restaurants = restaurant_service.search_restaurants(sort_by="rating")[:6]
        recommended_dishes = menu_service.get_recommended_dishes(limit=8)
        return render_template(
            "index.html",
            counts=counts,
            popular_restaurants=popular_restaurants,
            recommended_dishes=recommended_dishes,
        )

    @application.route("/health")
    def health():
        return jsonify({"status": "ok", "app": Config.APP_NAME, **Config.aws_status()})

    # ================= CUSTOMER AUTH =================

    @application.route("/customer/register", methods=["GET", "POST"])
    def customer_register():
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            phone = request.form.get("phone", "").strip()
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")

            if not name or not email or not password:
                flash("Please fill in all required fields.", "error")
                return redirect(url_for("customer_register"))
            if len(name) > 80 or not _is_valid_email(email):
                flash("Please enter a valid name and email address.", "error")
                return redirect(url_for("customer_register"))
            if len(phone) > 20:
                flash("Please enter a valid phone number.", "error")
                return redirect(url_for("customer_register"))
            if len(password) < 8:
                flash("Password must contain at least 8 characters.", "error")
                return redirect(url_for("customer_register"))
            if password != confirm_password:
                flash("Passwords do not match.", "error")
                return redirect(url_for("customer_register"))

            try:
                customer = auth_service.register_customer(name, email, password, phone=phone)
                if customer is None:
                    flash("This email is already registered.", "warning")
                    return redirect(url_for("customer_register"))

                session.clear()
                session["customer_id"] = customer["customer_id"]
                session["customer_name"] = customer["name"]
                session["user_role"] = "customer"
                get_csrf_token()

                flash("Welcome to CRAVORA! Your account is ready.", "success")
                return redirect(url_for("home"))
            except Exception:
                application.logger.exception("Customer registration failed")
                flash("Registration is temporarily unavailable.", "error")
                return redirect(url_for("customer_register"))

        return render_template("customer/register.html")

    @application.route("/customer/login", methods=["GET", "POST"])
    def customer_login():
        if request.method == "POST":
            if _rate_limited("customer_login"):
                flash("Too many login attempts. Please wait a few minutes.", "error")
                return redirect(url_for("customer_login"))

            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            remember = request.form.get("remember") == "on"

            if not email or not password:
                flash("Please enter your email and password.", "error")
                return redirect(url_for("customer_login"))

            try:
                customer = auth_service.login_customer(email, password)
                if customer is None:
                    _record_failure("customer_login")
                    flash("Incorrect email or password.", "error")
                    return redirect(url_for("customer_login"))

                _clear_failures("customer_login")
                session.clear()
                session.permanent = remember
                session["customer_id"] = customer["customer_id"]
                session["customer_name"] = customer["name"]
                session["user_role"] = "customer"
                get_csrf_token()

                flash(f"Welcome back, {customer['name']}!", "success")
                return redirect(url_for("home"))
            except Exception:
                application.logger.exception("Customer login failed")
                flash("Login is temporarily unavailable.", "error")
                return redirect(url_for("customer_login"))

        return render_template("customer/login.html")

    @application.route("/customer/logout")
    def customer_logout():
        session.clear()
        flash("You have been logged out.", "info")
        return redirect(url_for("home"))

    # ================= RESTAURANTS & MENU =================

    @application.route("/restaurants")
    def restaurants_list():
        query = request.args.get("q", "").strip()
        cuisine = request.args.get("cuisine", "all").strip()
        sort_by = request.args.get("sort", "rating").strip()
        veg_only = request.args.get("veg") == "1"
        try:
            min_rating = float(request.args.get("rating", "0") or 0)
        except ValueError:
            min_rating = 0.0

        results = restaurant_service.search_restaurants(
            query=query,
            cuisine=cuisine,
            min_rating=min_rating,
            veg_only=veg_only,
            sort_by=sort_by,
        )
        cuisines = restaurant_service.get_cuisine_list()
        return render_template(
            "customer/restaurants.html",
            restaurants=results,
            cuisines=cuisines,
            filters={
                "q": query,
                "cuisine": cuisine,
                "rating": min_rating,
                "veg": veg_only,
                "sort": sort_by,
            },
        )

    @application.route("/restaurants/<restaurant_id>")
    def customer_restaurant_details(restaurant_id):
        restaurant = restaurant_service.get_restaurant_details(
            restaurant_id, include_email=False
        )
        if restaurant is None:
            flash("Restaurant not found.", "error")
            return redirect(url_for("restaurants_list"))

        all_items = menu_service.get_restaurant_menu(restaurant_id)
        reviews = restaurant_service.get_restaurant_reviews(restaurant_id)
        rating = restaurant_service.get_restaurant_rating(restaurant_id)

        can_review = False
        if session.get("user_role") == "customer":
            can_review = orders_service.has_customer_completed_order(
                session["customer_id"], restaurant_id
            )

        return render_template(
            "customer/restaurant_details.html",
            restaurant=restaurant,
            menu_items=all_items,
            reviews=reviews,
            rating=rating,
            can_review=can_review,
        )

    @application.route("/restaurants/<restaurant_id>/review", methods=["POST"])
    @role_required("customer", "customer_login")
    def customer_submit_review(restaurant_id):
        customer_id = session["customer_id"]
        customer_name = session.get("customer_name", "Customer")

        if not restaurant_service.get_restaurant_details(restaurant_id):
            flash("Restaurant not found.", "error")
            return redirect(url_for("restaurants_list"))

        if not orders_service.has_customer_completed_order(customer_id, restaurant_id):
            flash("You can review this restaurant after an order is delivered.", "warning")
            return redirect(url_for("customer_restaurant_details", restaurant_id=restaurant_id))

        ok = restaurant_service.add_restaurant_review(
            restaurant_id,
            customer_id,
            customer_name,
            request.form.get("rating", ""),
            request.form.get("comment", ""),
        )
        flash(
            "Thank you! Your review has been published." if ok
            else "Please provide a rating (1-5) and a review comment.",
            "success" if ok else "error",
        )
        return redirect(url_for("customer_restaurant_details", restaurant_id=restaurant_id))

    # ================= SERVER-PERSISTED CART =================

    @application.route("/customer/cart")
    @role_required("customer", "customer_login")
    def customer_cart():
        promo_code = session.get("promo_code", "")
        cart_data = cart_service.get_customer_cart(
            session["customer_id"], promo_code=promo_code
        )
        return render_template("customer/cart.html", cart=cart_data)

    @application.route("/api/cart", methods=["GET"])
    @role_required("customer", "customer_login", api=True)
    def api_get_cart():
        promo = request.args.get("promo", session.get("promo_code", ""))
        return jsonify(cart_service.get_customer_cart(session["customer_id"], promo_code=promo))

    @application.route("/api/cart/add", methods=["POST"])
    def api_cart_add():
        if session.get("user_role") != "customer":
            return jsonify({
                "error": "Please sign in as a customer to add items to your cart.",
                "login_url": url_for("customer_login"),
            }), 401

        data = request.get_json(silent=True) or {}
        item_id = str(data.get("item_id", "")).strip()
        try:
            quantity = int(data.get("quantity", 1))
        except (TypeError, ValueError):
            quantity = 1
        replace = bool(data.get("replace", False))

        if not item_id:
            return jsonify({"error": "Invalid food item."}), 400

        ok, message, payload = cart_service.add_item_to_cart(
            session["customer_id"], item_id, quantity=quantity, replace=replace
        )
        if not ok:
            if payload == "conflict":
                return jsonify({"error": message, "conflict": True}), 409
            return jsonify({"error": message}), 400

        return jsonify({"message": message, "cart": payload})

    @application.route("/api/cart/update", methods=["POST"])
    @role_required("customer", "customer_login", api=True)
    def api_cart_update():
        data = request.get_json(silent=True) or {}
        item_id = str(data.get("item_id", "")).strip()
        try:
            quantity = int(data.get("quantity", 0))
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid quantity."}), 400

        updated = cart_service.update_cart_item_quantity(
            session["customer_id"], item_id, quantity
        )
        if not updated["items"]:
            session.pop("promo_code", None)
        return jsonify({"cart": updated})

    @application.route("/api/cart/remove", methods=["POST"])
    @role_required("customer", "customer_login", api=True)
    def api_cart_remove():
        data = request.get_json(silent=True) or {}
        item_id = str(data.get("item_id", "")).strip()
        updated = cart_service.remove_item_from_cart(session["customer_id"], item_id)
        if not updated["items"]:
            session.pop("promo_code", None)
        return jsonify({"cart": updated})

    @application.route("/api/cart/promo", methods=["POST"])
    @role_required("customer", "customer_login", api=True)
    def api_cart_promo():
        data = request.get_json(silent=True) or {}
        code = str(data.get("promo_code", "")).strip().upper()
        if not code:
            session.pop("promo_code", None)
            cart_data = cart_service.get_customer_cart(session["customer_id"])
            return jsonify({"message": "Promo code removed.", "cart": cart_data})

        cart_data = cart_service.get_customer_cart(session["customer_id"], promo_code=code)
        if cart_data.get("promo_error"):
            return jsonify({"error": cart_data["promo_error"], "cart": cart_data}), 400

        session["promo_code"] = code
        return jsonify({"message": f"Promo code {code} applied!", "cart": cart_data})

    # ================= CHECKOUT & ORDERS =================

    @application.route("/customer/checkout", methods=["GET", "POST"])
    def customer_checkout():
        if session.get("user_role") != "customer":
            if request.method == "POST":
                return jsonify({"error": "Please log in as a customer."}), 401
            flash("Please log in as a customer to checkout.", "warning")
            return redirect(url_for("customer_login"))

        customer_id = session["customer_id"]
        promo_code = session.get("promo_code", "")

        if request.method == "GET":
            cart_data = cart_service.get_customer_cart(customer_id, promo_code=promo_code)
            if not cart_data["items"]:
                flash("Your cart is empty. Add some delicious dishes first!", "info")
                return redirect(url_for("restaurants_list"))
            profile_data = profile_service.get_customer_profile(customer_id) or {}
            return render_template(
                "customer/checkout.html",
                cart=cart_data,
                addresses=profile_data.get("addresses", []),
            )

        # POST: place order from server-persisted cart (or JSON fallback)
        try:
            data = request.get_json(silent=True) or {}
            address = str(data.get("address", "")).strip()
            submitted_promo = str(data.get("promo_code", promo_code) or "").strip().upper()
            save_address = bool(data.get("save_address", False))

            if len(address) < 10 or len(address) > 500:
                return jsonify({"error": "Please enter a complete delivery address (10-500 chars)."}), 400

            cart_data = cart_service.get_customer_cart(customer_id, promo_code=submitted_promo)
            order_items = [i for i in cart_data["items"] if i.get("available") == 1]

            if not order_items:
                return jsonify({"error": "Your cart is empty or items are no longer available."}), 400

            if len(order_items) != len(cart_data["items"]):
                return jsonify({"error": "Some items in your cart are unavailable. Please update your cart."}), 400

            order = orders_service.place_order(
                customer_id=customer_id,
                restaurant_id=cart_data["restaurant_id"],
                items=[
                    {
                        "item_id": i["item_id"],
                        "name": i["name"],
                        "price": i["price"],
                        "quantity": i["quantity"],
                        "subtotal": i["subtotal"],
                    }
                    for i in order_items
                ],
                subtotal=cart_data["subtotal"],
                delivery_fee=cart_data["delivery_fee"],
                tax_amount=cart_data["tax_amount"],
                discount_amount=cart_data["discount_amount"],
                promo_code=cart_data["promo_code"],
                total_amount=cart_data["total_amount"],
                address=address,
                restaurant_name=cart_data["restaurant_name"],
            )

            if save_address:
                profile_service.add_delivery_address(customer_id, "Saved", address)

            cart_service.clear_customer_cart(customer_id)
            session.pop("promo_code", None)

            return jsonify({
                "message": "Order placed successfully!",
                "order_id": order["order_id"],
                "total_amount": order["total_amount"],
                "redirect_url": url_for("customer_order_detail", order_id=order["order_id"]),
            }), 201
        except Exception:
            application.logger.exception("Customer checkout failed")
            return jsonify({"error": "Unable to place your order. Please try again."}), 500

    @application.route("/customer/orders")
    @role_required("customer", "customer_login")
    def customer_orders():
        orders = orders_service.get_customer_orders(session["customer_id"])
        return render_template("customer/orders.html", orders=orders)

    @application.route("/orders/<order_id>")
    @role_required("customer", "customer_login")
    def customer_order_detail(order_id):
        order = orders_service.get_customer_order_by_id(order_id, session["customer_id"])
        if order is None:
            flash("Order not found.", "error")
            return redirect(url_for("customer_orders"))
        return render_template(
            "customer/order_detail.html",
            order=order,
            status_flow=orders_service.STATUS_FLOW,
        )

    @application.route("/customer/orders/<order_id>/tracking")
    @role_required("customer", "customer_login", api=True)
    def customer_order_tracking(order_id):
        order = orders_service.get_customer_order_by_id(order_id, session["customer_id"])
        if order is None:
            return jsonify({"error": "Order not found."}), 404
        return jsonify({
            "order_id": order["order_id"],
            "status": order["status"],
            "delivery_partner_name": order.get("delivery_partner_name"),
            "delivery_partner_phone": order.get("delivery_partner_phone"),
            "estimated_delivery_time": order.get("estimated_delivery_time"),
            "delivery_latitude": order.get("delivery_latitude"),
            "delivery_longitude": order.get("delivery_longitude"),
            "location_updated_at": order.get("location_updated_at"),
        })

    # ================= CUSTOMER NOTIFICATIONS =================

    @application.route("/notifications")
    @role_required("customer", "customer_login")
    def customer_notifications():
        items = notification_service.get_customer_notifications(session["customer_id"])
        return render_template("customer/notifications.html", notifications=items)

    @application.route("/notifications/<notification_id>/read", methods=["POST"])
    @role_required("customer", "customer_login")
    def customer_mark_notification_read(notification_id):
        notification_service.mark_notification_read(notification_id, session["customer_id"])
        return redirect(url_for("customer_notifications"))

    @application.route("/notifications/read-all", methods=["POST"])
    @role_required("customer", "customer_login")
    def customer_mark_all_notifications_read():
        notification_service.mark_all_notifications_read(session["customer_id"])
        flash("All notifications marked as read.", "success")
        return redirect(url_for("customer_notifications"))

    # ================= CUSTOMER PROFILE =================

    @application.route("/profile", methods=["GET", "POST"])
    @role_required("customer", "customer_login")
    def customer_profile():
        customer_id = session["customer_id"]
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            phone = request.form.get("phone", "").strip()
            if profile_service.update_customer_profile(customer_id, name, phone):
                session["customer_name"] = name
                flash("Profile updated successfully.", "success")
            else:
                flash("Please enter valid profile details.", "error")
            return redirect(url_for("customer_profile"))

        profile_data = profile_service.get_customer_profile(customer_id)
        orders = orders_service.get_customer_orders(customer_id)
        return render_template(
            "customer/profile.html",
            profile=profile_data,
            order_count=len(orders),
        )

    @application.route("/profile/addresses/add", methods=["POST"])
    @role_required("customer", "customer_login")
    def customer_add_address():
        ok, msg = profile_service.add_delivery_address(
            session["customer_id"],
            request.form.get("label", "Home"),
            request.form.get("full_address", ""),
            is_default=request.form.get("is_default") == "1",
        )
        flash(msg, "success" if ok else "error")
        return redirect(url_for("customer_profile"))

    @application.route("/profile/addresses/<address_id>/default", methods=["POST"])
    @role_required("customer", "customer_login")
    def customer_set_default_address(address_id):
        if profile_service.set_default_address(session["customer_id"], address_id):
            flash("Default delivery address updated.", "success")
        return redirect(url_for("customer_profile"))

    @application.route("/profile/addresses/<address_id>/delete", methods=["POST"])
    @role_required("customer", "customer_login")
    def customer_delete_address(address_id):
        if profile_service.delete_delivery_address(session["customer_id"], address_id):
            flash("Address removed.", "info")
        return redirect(url_for("customer_profile"))

    # ================= PUBLIC APIs =================

    @application.route("/api/menu")
    def api_menu():
        try:
            q = request.args.get("q", "").strip().lower()
            veg_only = request.args.get("veg") == "1"
            items = menu_service.get_all_available_menu_items()
            if q:
                items = [
                    i for i in items
                    if q in f"{i.get('name', '')} {i.get('description', '')} {i.get('restaurant_name', '')}".lower()
                ]
            if veg_only:
                items = [i for i in items if i.get("is_veg") == 1]
            return jsonify(items)
        except Exception:
            application.logger.exception("Loading food menu failed")
            return jsonify({"error": "Food menu is temporarily unavailable"}), 500

    @application.route("/api/restaurants")
    def api_restaurants():
        try:
            return jsonify(
                restaurant_service.search_restaurants(
                    query=request.args.get("q", ""),
                    cuisine=request.args.get("cuisine", "all"),
                    veg_only=request.args.get("veg") == "1",
                    sort_by=request.args.get("sort", "rating"),
                )
            )
        except Exception:
            application.logger.exception("Loading restaurants failed")
            return jsonify({"error": "Restaurant information unavailable"}), 500

    # ================= RESTAURANT PARTNER PORTAL =================

    @application.route("/restaurant/register", methods=["GET", "POST"])
    def restaurant_register():
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            cuisine = request.form.get("cuisine", "Indian").strip()
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")

            if not name or not email or not password:
                flash("Please fill in all required fields.", "error")
                return redirect(url_for("restaurant_register"))
            if len(name) > 80 or not _is_valid_email(email):
                flash("Please enter valid restaurant details.", "error")
                return redirect(url_for("restaurant_register"))
            if len(password) < 8 or password != confirm_password:
                flash("Passwords must match and be at least 8 characters.", "error")
                return redirect(url_for("restaurant_register"))

            rest = auth_service.register_restaurant(
                name, email, password, cuisine=cuisine
            )
            if rest is None:
                flash("This restaurant email is already registered.", "warning")
                return redirect(url_for("restaurant_register"))

            flash("Restaurant registration successful! Please sign in.", "success")
            return redirect(url_for("restaurant_login"))

        return render_template("restaurant/register.html")

    @application.route("/restaurant/login", methods=["GET", "POST"])
    def restaurant_login():
        if request.method == "POST":
            if _rate_limited("restaurant_login"):
                flash("Too many login attempts. Please try again shortly.", "error")
                return redirect(url_for("restaurant_login"))

            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            rest = auth_service.login_restaurant(email, password)
            if rest is None:
                _record_failure("restaurant_login")
                flash("Incorrect restaurant email or password.", "error")
                return redirect(url_for("restaurant_login"))

            _clear_failures("restaurant_login")
            session.clear()
            session["restaurant_id"] = rest["restaurant_id"]
            session["restaurant_name"] = rest["name"]
            session["user_role"] = "restaurant"
            get_csrf_token()
            return redirect(url_for("restaurant_dashboard"))

        return render_template("restaurant/login.html")

    @application.route("/restaurant/dashboard")
    @role_required("restaurant", "restaurant_login")
    def restaurant_dashboard():
        restaurant_id = session["restaurant_id"]
        rest = restaurant_service.get_restaurant_details(restaurant_id, include_email=True)
        if rest is None:
            session.clear()
            flash("Restaurant account not found.", "error")
            return redirect(url_for("restaurant_login"))
        items = menu_service.get_restaurant_menu(restaurant_id)
        orders = orders_service.get_restaurant_orders(restaurant_id)
        return render_template(
            "restaurant/dashboard.html",
            restaurant=rest,
            menu_items=items,
            order_count=len(orders),
        )

    @application.route("/restaurant/orders")
    @role_required("restaurant", "restaurant_login")
    def restaurant_orders():
        orders = orders_service.get_restaurant_orders(session["restaurant_id"])
        for o in orders:
            o["allowed_next_statuses"] = orders_service.get_next_allowed_statuses(o["status"])
        return render_template("restaurant/orders.html", orders=orders)

    @application.route("/restaurant/orders/update/<order_id>", methods=["POST"])
    @role_required("restaurant", "restaurant_login")
    def restaurant_update_order(order_id):
        status = request.form.get("status", "")
        ok = orders_service.update_order_status(
            order_id, session["restaurant_id"], status
        )
        flash(
            f"Order {order_id} updated to {status}." if ok
            else "Invalid status transition for this order.",
            "success" if ok else "error",
        )
        return redirect(url_for("restaurant_orders"))

    @application.route("/restaurant/orders/delivery-partner/<order_id>", methods=["POST"])
    @role_required("restaurant", "restaurant_login")
    def restaurant_update_delivery_partner(order_id):
        name = request.form.get("partner_name", "").strip()
        phone = request.form.get("partner_phone", "").strip()
        eta = request.form.get("estimated_delivery_time", "").strip()
        if not name or not phone or not eta:
            flash("All delivery partner fields are required.", "error")
            return redirect(url_for("restaurant_orders"))
        ok = orders_service.update_delivery_partner(
            order_id, session["restaurant_id"], name[:80], phone[:20], eta[:80]
        )
        flash(
            "Delivery partner details saved." if ok
            else "Could not update partner details for this order status.",
            "success" if ok else "error",
        )
        return redirect(url_for("restaurant_orders"))

    @application.route("/restaurant/orders/location/<order_id>", methods=["POST"])
    @role_required("restaurant", "restaurant_login", api=True)
    def restaurant_update_delivery_location(order_id):
        data = request.get_json(silent=True) or {}
        ok = orders_service.update_delivery_location(
            order_id,
            session["restaurant_id"],
            data.get("latitude"),
            data.get("longitude"),
        )
        if not ok:
            return jsonify({"error": "Check order status ('Out for Delivery') and coordinates."}), 400
        return jsonify({"message": "Delivery location updated."})

    @application.route("/restaurant/menu/add", methods=["POST"])
    @role_required("restaurant", "restaurant_login")
    def restaurant_add_menu_item():
        parsed, error = _parse_menu_form()
        if error:
            flash(error, "error")
            return redirect(url_for("restaurant_dashboard"))
        menu_service.add_menu_item(
            session["restaurant_id"],
            parsed["name"], parsed["description"], parsed["price"],
            parsed["image"], is_veg=parsed["is_veg"],
            category=parsed["category"],
            is_recommended=parsed["is_recommended"],
            available=parsed["available"],
        )
        flash("Food item added to your menu.", "success")
        return redirect(url_for("restaurant_dashboard"))

    @application.route("/restaurant/menu/update/<item_id>", methods=["POST"])
    @role_required("restaurant", "restaurant_login")
    def restaurant_update_menu_item(item_id):
        parsed, error = _parse_menu_form()
        if error:
            flash(error, "error")
            return redirect(url_for("restaurant_dashboard"))
        ok = menu_service.update_menu_item(
            item_id, session["restaurant_id"],
            parsed["name"], parsed["description"], parsed["price"],
            parsed["image"], is_veg=parsed["is_veg"],
            category=parsed["category"],
            is_recommended=parsed["is_recommended"],
        )
        flash("Menu item updated." if ok else "Item not found.", "success" if ok else "error")
        return redirect(url_for("restaurant_dashboard"))

    @application.route("/restaurant/menu/delete/<item_id>", methods=["POST"])
    @role_required("restaurant", "restaurant_login")
    def restaurant_delete_menu_item(item_id):
        ok = menu_service.delete_menu_item(item_id, session["restaurant_id"])
        flash("Menu item deleted." if ok else "Item not found.", "info" if ok else "error")
        return redirect(url_for("restaurant_dashboard"))

    @application.route("/restaurant/menu/availability/<item_id>", methods=["POST"])
    @role_required("restaurant", "restaurant_login")
    def restaurant_toggle_availability(item_id):
        available = request.form.get("available") == "1"
        ok = menu_service.update_menu_availability(item_id, session["restaurant_id"], available)
        flash("Availability updated." if ok else "Item not found.", "success" if ok else "error")
        return redirect(url_for("restaurant_dashboard"))

    @application.route("/restaurant/logout")
    def restaurant_logout():
        session.clear()
        return redirect(url_for("restaurant_login"))

    # ================= ADMIN DASHBOARD & MANAGEMENT =================

    @application.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        if request.method == "POST":
            if _rate_limited("admin_login"):
                flash("Too many login attempts. Please wait a few minutes.", "error")
                return redirect(url_for("admin_login"))

            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            result = admin_service.verify_admin_credentials(username, password)
            if result is None:
                flash(
                    "Admin credentials are not configured. Set CRAVORA_ADMIN_USERNAME and CRAVORA_ADMIN_PASSWORD.",
                    "warning",
                )
                return redirect(url_for("admin_login"))
            if not result:
                _record_failure("admin_login")
                flash("Incorrect administrator username or password.", "error")
                return redirect(url_for("admin_login"))

            _clear_failures("admin_login")
            session.clear()
            session["user_role"] = "admin"
            session["admin_username"] = username
            get_csrf_token()
            flash("Welcome to the CRAVORA Admin Console.", "success")
            return redirect(url_for("admin_dashboard"))

        return render_template("admin/login.html")

    @application.route("/admin/dashboard")
    @role_required("admin", "admin_login")
    def admin_dashboard():
        stats = admin_service.get_dashboard_stats()
        return render_template("admin/dashboard.html", stats=stats)

    @application.route("/admin/customers")
    @role_required("admin", "admin_login")
    def admin_customers():
        return render_template(
            "admin/customers.html",
            customers=admin_service.list_customers(),
        )

    @application.route("/admin/restaurants")
    @role_required("admin", "admin_login")
    def admin_restaurants():
        rests = restaurant_service.get_all_restaurants(include_email=True, active_only=False)
        return render_template("admin/restaurants.html", restaurants=rests)

    @application.route("/admin/restaurants/add", methods=["GET", "POST"])
    @role_required("admin", "admin_login")
    def admin_add_restaurant():
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            cuisine = request.form.get("cuisine", "Indian").strip()
            description = request.form.get("description", "").strip()
            address = request.form.get("address", "").strip()
            delivery_time = request.form.get("delivery_time", "25-35 min").strip()
            image = request.form.get("image", "").strip()
            is_pure_veg = request.form.get("is_pure_veg") == "1"
            try:
                rating = float(request.form.get("rating", 4.5))
            except ValueError:
                rating = 4.5

            if not name or not _is_valid_email(email) or len(password) < 8:
                flash("Provide a name, valid email, and password (8+ characters).", "error")
                return redirect(url_for("admin_add_restaurant"))
            if not _is_safe_image_url(image):
                flash("Image URL must use http://, https://, or /static/.", "error")
                return redirect(url_for("admin_add_restaurant"))

            created = restaurant_service.create_restaurant_admin(
                name=name, email=email, password=password, cuisine=cuisine,
                description=description, address=address,
                delivery_time=delivery_time, rating=rating,
                is_pure_veg=is_pure_veg, image=image,
            )
            if not created:
                flash("A restaurant with that email already exists.", "warning")
                return redirect(url_for("admin_add_restaurant"))

            flash(f"Restaurant '{name}' added successfully.", "success")
            return redirect(url_for("admin_restaurants"))

        return render_template("admin/restaurant_form.html", restaurant=None)

    @application.route("/admin/restaurants/<restaurant_id>/edit", methods=["GET", "POST"])
    @role_required("admin", "admin_login")
    def admin_edit_restaurant(restaurant_id):
        rest = restaurant_service.get_restaurant_details(restaurant_id, include_email=True)
        if not rest:
            flash("Restaurant not found.", "error")
            return redirect(url_for("admin_restaurants"))

        if request.method == "POST":
            image = request.form.get("image", "").strip()
            if not _is_safe_image_url(image):
                flash("Image URL must use http://, https://, or /static/.", "error")
                return redirect(url_for("admin_edit_restaurant", restaurant_id=restaurant_id))
            try:
                rating = max(1.0, min(5.0, float(request.form.get("rating", rest.get("rating", 4.5)))))
            except ValueError:
                rating = 4.5

            restaurant_service.update_restaurant_admin(restaurant_id, {
                "name": request.form.get("name", rest["name"]).strip()[:80],
                "cuisine": request.form.get("cuisine", rest.get("cuisine", "Indian")).strip()[:50],
                "description": request.form.get("description", "").strip()[:500],
                "address": request.form.get("address", "").strip()[:200],
                "delivery_time": request.form.get("delivery_time", "25-35 min").strip()[:40],
                "rating": rating,
                "is_pure_veg": request.form.get("is_pure_veg") == "1",
                "is_active": request.form.get("is_active", "1") == "1",
                "image": image,
            })
            flash("Restaurant details updated.", "success")
            return redirect(url_for("admin_restaurants"))

        return render_template("admin/restaurant_form.html", restaurant=rest)

    @application.route("/admin/restaurants/<restaurant_id>/delete", methods=["POST"])
    @role_required("admin", "admin_login")
    def admin_delete_restaurant(restaurant_id):
        ok, action = restaurant_service.delete_restaurant_admin(restaurant_id)
        if ok and action == "deactivated":
            flash("Restaurant has order history, so it was deactivated instead of deleted.", "info")
        elif ok:
            flash("Restaurant deleted successfully.", "success")
        else:
            flash("Restaurant not found.", "error")
        return redirect(url_for("admin_restaurants"))

    @application.route("/admin/foods")
    @role_required("admin", "admin_login")
    def admin_foods():
        rest_filter = request.args.get("restaurant_id", "").strip()
        all_rests = restaurant_service.get_all_restaurants(include_email=False, active_only=False)
        foods = (
            menu_service.get_restaurant_menu(rest_filter)
            if rest_filter else menu_service.get_all_menu_items()
        )
        return render_template(
            "admin/foods.html",
            foods=foods,
            restaurants=all_rests,
            selected_restaurant_id=rest_filter,
        )

    @application.route("/admin/foods/add", methods=["POST"])
    @role_required("admin", "admin_login")
    def admin_add_food():
        parsed, error = _parse_menu_form(require_restaurant_id=True)
        if error:
            flash(error, "error")
            return redirect(url_for("admin_foods"))
        menu_service.add_menu_item(
            parsed["restaurant_id"], parsed["name"], parsed["description"],
            parsed["price"], parsed["image"], is_veg=parsed["is_veg"],
            category=parsed["category"], is_recommended=parsed["is_recommended"],
            available=parsed["available"],
        )
        flash(f"Added '{parsed['name']}' to the menu.", "success")
        return redirect(url_for("admin_foods", restaurant_id=parsed["restaurant_id"]))

    @application.route("/admin/foods/<item_id>/edit", methods=["POST"])
    @role_required("admin", "admin_login")
    def admin_edit_food(item_id):
        parsed, error = _parse_menu_form()
        if error:
            flash(error, "error")
            return redirect(url_for("admin_foods"))
        ok = menu_service.update_menu_item(
            item_id, None, parsed["name"], parsed["description"],
            parsed["price"], parsed["image"], is_veg=parsed["is_veg"],
            category=parsed["category"], is_recommended=parsed["is_recommended"],
            available=parsed["available"],
        )
        flash("Food item updated." if ok else "Food item not found.", "success" if ok else "error")
        return redirect(request.referrer or url_for("admin_foods"))

    @application.route("/admin/foods/<item_id>/delete", methods=["POST"])
    @role_required("admin", "admin_login")
    def admin_delete_food(item_id):
        ok = menu_service.delete_menu_item(item_id, restaurant_id=None)
        flash("Food item deleted." if ok else "Food item not found.", "info" if ok else "error")
        return redirect(request.referrer or url_for("admin_foods"))

    @application.route("/admin/orders")
    @role_required("admin", "admin_login")
    def admin_orders():
        status_filter = request.args.get("status", "all").strip()
        all_orders = orders_service.get_all_orders()
        if status_filter and status_filter != "all":
            all_orders = [o for o in all_orders if o.get("status") == status_filter]
        for o in all_orders:
            o["allowed_next_statuses"] = orders_service.get_next_allowed_statuses(o["status"])
        return render_template(
            "admin/orders.html",
            orders=all_orders,
            status_filter=status_filter,
        )

    @application.route("/admin/orders/<order_id>/status", methods=["POST"])
    @role_required("admin", "admin_login")
    def admin_update_order_status(order_id):
        new_status = request.form.get("status", "").strip()
        ok = orders_service.update_order_status(
            order_id, None, new_status, is_admin=True
        )
        flash(
            f"Order {order_id} updated to {new_status} and customer notified." if ok
            else "Invalid status transition.",
            "success" if ok else "error",
        )
        return redirect(request.referrer or url_for("admin_orders"))

    @application.route("/admin/notifications")
    @role_required("admin", "admin_login")
    def admin_notifications():
        return render_template(
            "admin/notifications.html",
            notifications=notification_service.get_all_notifications(),
        )

    @application.route("/admin/reviews")
    @role_required("admin", "admin_login")
    def admin_reviews():
        return render_template(
            "admin/reviews.html",
            reviews=admin_service.list_reviews(),
        )

    @application.route("/admin/logout")
    def admin_logout():
        session.clear()
        return redirect(url_for("admin_login"))


app = create_app()


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=os.environ.get("CRAVORA_DEBUG") == "1",
    )
