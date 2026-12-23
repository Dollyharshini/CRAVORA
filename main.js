
// ========================================
// CRAVORA - CUSTOMER FOOD DELIVERY SYSTEM
// ========================================

let allFoods = [];
let allRestaurants = [];
let selectedCategory = "all";
let selectedSort = "default";


// ========================================
// RESTAURANT SECTION
// ========================================

function exploreRestaurants() {

    const section = document.getElementById("restaurants");

    if (section) {
        section.scrollIntoView({ behavior: "smooth" });
    }

}


// ========================================
// LOAD RESTAURANTS
// ========================================

async function loadRestaurants() {

    const restaurantList = document.getElementById("restaurant-list");

    if (!restaurantList) return;

    try {

        const response = await fetch("/api/restaurants");
        const restaurants = await response.json();

        if (!response.ok || !Array.isArray(restaurants)) {
            throw new Error("Could not load restaurants");
        }

        allRestaurants = restaurants;

        displayRestaurants(allRestaurants);

    } catch (error) {

        restaurantList.innerHTML =
            "<p>Restaurant information is temporarily unavailable.</p>";

        console.error("Restaurant loading error:", error);

    }

}


// ========================================
// DISPLAY RESTAURANTS
// ========================================

function displayRestaurants(restaurants) {

    const restaurantList = document.getElementById("restaurant-list");

    if (!restaurantList) return;

    if (restaurants.length === 0) {

        restaurantList.innerHTML =
            '<p class="no-results">No restaurants found.</p>';

        return;

    }

    restaurantList.innerHTML = restaurants.map(restaurant => `

        <a
            href="/restaurants/${encodeURIComponent(restaurant.restaurant_id)}"
            class="restaurant-card"
            style="text-decoration:none;color:inherit;cursor:pointer;"
        >

            <div class="restaurant-card-content">

                <span style="font-size:35px;">🍽️</span>

                <h3>${escapeHTML(restaurant.name || "Restaurant")}</h3>

                <p>Delicious food awaits you!</p>

                <span style="
                    display:inline-block;
                    margin-top:12px;
                    color:#B8FF00;
                    font-weight:700;
                    font-size:13px;
                ">
                    EXPLORE MENU →
                </span>

            </div>

        </a>

    `).join("");

}


// ========================================
// LOAD FOOD MENU
// ========================================

async function loadFoodMenu() {

    const foodList = document.getElementById("food-list");

    if (!foodList) return;

    try {

        const response = await fetch("/api/menu");
        const foods = await response.json();

        if (!response.ok || !Array.isArray(foods)) {
            throw new Error("Could not load food menu");
        }

        allFoods = foods;

        searchCravora();

    } catch (error) {

        foodList.innerHTML = `
            <p class="menu-loading">
                Food menu is temporarily unavailable.
            </p>
        `;

        console.error("Food menu loading error:", error);

    }

}


// ========================================
// SORT FOOD
// ========================================

function sortCravoraFood(sortType) {

    selectedSort = sortType;

    searchCravora();

}


// ========================================
// APPLY SORTING
// ========================================

function applyFoodSorting(foods) {

    const sortedFoods = [...foods];

    if (selectedSort === "price-low") {

        sortedFoods.sort((a, b) =>
            Number(a.price) - Number(b.price)
        );

    } else if (selectedSort === "price-high") {

        sortedFoods.sort((a, b) =>
            Number(b.price) - Number(a.price)
        );

    } else if (selectedSort === "name") {

        sortedFoods.sort((a, b) =>
            String(a.name || "").localeCompare(
                String(b.name || "")
            )
        );

    }

    return sortedFoods;

}


// ========================================
// DISPLAY FOOD MENU
// ========================================

function displayFoodMenu(foods) {

    const foodList = document.getElementById("food-list");

    if (!foodList) return;

    if (foods.length === 0) {

        foodList.innerHTML = `
            <p class="no-results">
                No food items found. Try another search!
            </p>
        `;

        return;

    }

    foodList.innerHTML = foods.map((food, index) => {

        const safeId = `food-${index}`;

        return `

            <article class="food-card">

                <div class="food-image">

                    ${
                        food.image
                        ? `
                            <img
                                src="${escapeHTML(food.image)}"
                                alt="${escapeHTML(food.name)}"
                                loading="lazy"
                                onerror="
                                    this.style.display='none';
                                    this.nextElementSibling.style.display='flex';
                                "
                            >
                        `
                        : ""
                    }

                    <div
                        class="food-placeholder"
                        style="${food.image ? "display:none;" : "display:flex;"}"
                    >
                        <span>🍽️</span>
                        <small>CRAVORA SPECIAL</small>
                    </div>

                </div>

                <div class="food-details">

                    <p class="food-restaurant">
                        ${escapeHTML(food.restaurant_name || "CRAVORA Restaurant")}
                    </p>

                    <h3>${escapeHTML(food.name)}</h3>

                    <p>
                        ${escapeHTML(
                            food.description ||
                            "Freshly prepared and delicious."
                        )}
                    </p>

                    <div class="food-card-bottom">

                        <strong>
                            ₹${Number(food.price).toFixed(2)}
                        </strong>

                        <button
                            type="button"
                            id="${safeId}"
                            ${Number(food.price) <= 0 ? "disabled" : ""}
                        >
                            ADD +
                        </button>

                    </div>

                </div>

            </article>

        `;

    }).join("");


    foods.forEach((food, index) => {

        const button = document.getElementById(`food-${index}`);

        if (!button) return;

        button.addEventListener("click", () => {

            addToCart(
                food.item_id,
                food.restaurant_id,
                food.name,
                food.price,
                food.restaurant_name || "Restaurant"
            );

        });

    });

}


// ========================================
// SEARCH FOOD AND RESTAURANTS
// ========================================

function searchCravora() {

    const searchInput = document.getElementById("cravora-search");

    const searchText = searchInput
        ? searchInput.value.trim().toLowerCase()
        : "";

    const filteredFoods = allFoods.filter(food => {

        const name = String(food.name || "").toLowerCase();

        const description = String(food.description || "").toLowerCase();

        const restaurant = String(food.restaurant_name || "").toLowerCase();

        const matchesSearch =
            name.includes(searchText) ||
            description.includes(searchText) ||
            restaurant.includes(searchText);

        const matchesCategory =
            selectedCategory === "all" ||
            matchesFoodCategory(food, selectedCategory);

        return matchesSearch && matchesCategory;

    });


    const filteredRestaurants = allRestaurants.filter(restaurant => {

        return String(restaurant.name || "")
            .toLowerCase()
            .includes(searchText);

    });

    const sortedFoods = applyFoodSorting(filteredFoods);

    displayFoodMenu(sortedFoods);

    displayRestaurants(filteredRestaurants);

}


// ========================================
// FOOD CATEGORY MATCHING
// ========================================

function matchesFoodCategory(food, category) {

    const text = (
        String(food.name || "") + " " +
        String(food.description || "") + " " +
        String(food.restaurant_name || "")
    ).toLowerCase();

    const categories = {

        burger: [
            "burger",
            "cheeseburger"
        ],

        pizza: [
            "pizza"
        ],

        biryani: [
            "biryani"
        ],

        chinese: [
            "noodles",
            "fried rice",
            "chilli",
            "wok"
        ],

        indian: [
            "dosa",
            "idli",
            "paneer",
            "naan",
            "dal",
            "tandoori",
            "uttapam",
            "kebab",
            "roti"
        ],

        dessert: [
            "brownie",
            "gulab jamun",
            "cake",
            "dessert",
            "sweet"
        ]

    };

    return categories[category].some(keyword =>
        text.includes(keyword)
    );

}


// ========================================
// CATEGORY FILTER BUTTONS
// ========================================

function filterCravoraCategory(category, button) {

    selectedCategory = category;

    document.querySelectorAll(".category-filter button")
        .forEach(item => item.classList.remove("active"));

    if (button) {
        button.classList.add("active");
    }

    searchCravora();

    document.getElementById("food")?.scrollIntoView({
        behavior: "smooth"
    });

}


// ========================================
// CLEAR SEARCH
// ========================================

function clearCravoraSearch() {

    const searchInput = document.getElementById("cravora-search");

    if (searchInput) {
        searchInput.value = "";
    }

    selectedCategory = "all";
    selectedSort = "default";

    const sortDropdown = document.getElementById("food-sort");

    if (sortDropdown) {
        sortDropdown.value = "default";
    }

    document.querySelectorAll(".category-filter button")
        .forEach(button => button.classList.remove("active"));

    const allButton = document.querySelector(
        '.category-filter button[data-category="all"]'
    );

    if (allButton) {
        allButton.classList.add("active");
    }

    searchCravora();

}


// ========================================
// CART MANAGEMENT
// ========================================

function getCart() {

    try {

        const cart = JSON.parse(
            localStorage.getItem("cravora_cart") || "[]"
        );

        return Array.isArray(cart) ? cart : [];

    } catch (error) {

        console.error("Cart loading error:", error);

        return [];

    }

}


function saveCart(cart) {

    localStorage.setItem(
        "cravora_cart",
        JSON.stringify(cart)
    );

    updateCartDisplay();

}


function addToCart(itemId, restaurantId, foodName, price, restaurantName) {

    const numericPrice = Number(price);

    if (
        !itemId ||
        !restaurantId ||
        !foodName ||
        !Number.isFinite(numericPrice) ||
        numericPrice <= 0
    ) {

        alert("Invalid food item.");

        return;

    }

    const cart = getCart();

    if (
        cart.length > 0 &&
        cart[0].restaurant_id !== restaurantId
    ) {

        const replaceCart = confirm(
            "Your cart contains food from another restaurant. Replace your existing cart?"
        );

        if (!replaceCart) return;

        cart.length = 0;

    }

    const existingItem = cart.find(
        item => item.item_id === itemId
    );

    if (existingItem) {

        existingItem.quantity += 1;

    } else {

        cart.push({

            item_id: itemId,
            restaurant_id: restaurantId,
            restaurant_name: restaurantName,
            name: foodName,
            price: numericPrice,
            quantity: 1

        });

    }

    saveCart(cart);

    alert(foodName + " added to your CRAVORA cart!");

}


// ========================================
// UPDATE CART DISPLAY
// ========================================

function updateCartDisplay() {

    const cart = getCart();

    const totalItems = cart.reduce(
        (total, item) =>
            total + Number(item.quantity || 0),
        0
    );

    const totalAmount = cart.reduce(
        (total, item) =>
            total + Number(item.price || 0) *
            Number(item.quantity || 0),
        0
    );

    const countElement = document.getElementById("cart-count");

    if (countElement) {
        countElement.textContent = totalItems;
    }

    const totalElement = document.getElementById("cart-total");

    if (totalElement) {
        totalElement.textContent = "₹" + totalAmount.toFixed(2);
    }

}


// ========================================
// FLOATING CART BUTTON
// ========================================

function createCartButton() {

    if (document.getElementById("cravora-cart-button")) return;

    const cartButton = document.createElement("a");

    cartButton.id = "cravora-cart-button";
    cartButton.href = "/customer/cart";

    cartButton.innerHTML = `
        🛒 CART
        <span id="cart-count">0</span>
    `;

    cartButton.style.cssText = `
        position: fixed;
        right: 25px;
        bottom: 25px;
        z-index: 9999;
        background: #B8FF00;
        color: #080B09;
        padding: 15px 22px;
        border-radius: 12px;
        text-decoration: none;
        font-family: Poppins, sans-serif;
        font-size: 14px;
        font-weight: 700;
        box-shadow: 0 0 22px rgba(184,255,0,0.35);
        transition: 0.3s;
    `;

    cartButton.addEventListener("mouseenter", () => {
        cartButton.style.transform = "translateY(-4px)";
    });

    cartButton.addEventListener("mouseleave", () => {
        cartButton.style.transform = "translateY(0)";
    });

    document.body.appendChild(cartButton);

    updateCartDisplay();

}


// ========================================
// ESCAPE HTML
// ========================================

function escapeHTML(value) {

    return String(value).replace(/[&<>"']/g, character => ({

        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"

    })[character]);

}


// ========================================
// INITIALIZE WEBSITE
// ========================================

document.addEventListener("DOMContentLoaded", () => {

    loadRestaurants();

    loadFoodMenu();

    createCartButton();

    updateCartDisplay();

    const searchInput = document.getElementById("cravora-search");

    if (searchInput) {

        searchInput.addEventListener("input", searchCravora);

    }

});
