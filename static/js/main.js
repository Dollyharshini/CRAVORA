// ============================================================
// CRAVORA — Frontend Interactivity & Server Cart API
// ============================================================

function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
}

function showToast(message, isError = false) {
    let el = document.getElementById("cravora-toast");
    if (!el) {
        el = document.createElement("div");
        el.id = "cravora-toast";
        el.setAttribute("role", "status");
        document.body.appendChild(el);
    }
    el.textContent = message;
    el.className = isError ? "show error" : "show";
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => {
        el.classList.remove("show");
    }, 2800);
}

function updateNavCartBadge(count) {
    document.querySelectorAll("[data-cart-badge]").forEach(badge => {
        badge.textContent = count;
    });
}

async function addToCart(itemId, buttonEl = null, quantity = 1, replace = false) {
    const originalText = buttonEl ? buttonEl.textContent : "";
    if (buttonEl) {
        buttonEl.disabled = true;
        buttonEl.textContent = "Adding...";
    }

    try {
        const resp = await fetch("/api/cart/add", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-CSRF-Token": getCsrfToken(),
            },
            body: JSON.stringify({ item_id: itemId, quantity, replace }),
        });

        const data = await resp.json();

        if (resp.status === 401 && data.login_url) {
            showToast("Please sign in to add items to your cart.", true);
            setTimeout(() => {
                window.location.href = data.login_url;
            }, 900);
            return;
        }

        if (resp.status === 409 && data.conflict) {
            if (confirm(data.error)) {
                return addToCart(itemId, buttonEl, quantity, true);
            }
            return;
        }

        if (!resp.ok) {
            showToast(data.error || "Could not add item to cart.", true);
            return;
        }

        if (data.cart && typeof data.cart.item_count === "number") {
            updateNavCartBadge(data.cart.item_count);
        }
        showToast(data.message || "Added to cart!");
    } catch {
        showToast("Network error. Please try again.", true);
    } finally {
        if (buttonEl) {
            buttonEl.disabled = false;
            buttonEl.textContent = originalText;
        }
    }
}

function copyPromo(code) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(code).then(
            () => showToast(`Promo code ${code} copied! Apply it in your cart.`),
            () => showToast(`Use code ${code} in your cart!`)
        );
    } else {
        showToast(`Use code ${code} in your cart!`);
    }
}

function filterTableRows(inputId, tableId) {
    const input = document.getElementById(inputId);
    const table = document.getElementById(tableId);
    if (!input || !table) return;
    const term = input.value.toLowerCase();
    table.querySelectorAll("tbody tr").forEach(row => {
        row.style.display = row.innerText.toLowerCase().includes(term) ? "" : "none";
    });
}

document.addEventListener("DOMContentLoaded", () => {
    // Wire all .js-add-cart buttons
    document.querySelectorAll(".js-add-cart").forEach(btn => {
        btn.addEventListener("click", () => {
            addToCart(btn.dataset.itemId, btn);
        });
    });

    // Wire promo code chips
    document.querySelectorAll(".js-copy-promo").forEach(chip => {
        chip.addEventListener("click", () => copyPromo(chip.dataset.code));
    });

    // Mobile nav toggle
    const menuBtn = document.getElementById("mobile-menu-btn");
    if (menuBtn) {
        menuBtn.addEventListener("click", () => {
            document.querySelector(".nav-links")?.classList.toggle("open");
            document.querySelector(".nav-actions")?.classList.toggle("open");
        });
    }
});
