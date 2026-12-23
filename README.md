# CRAVORA — Next-Gen Online Food Delivery Platform

**Powered by Python Flask, AWS EC2, DynamoDB, IAM, and SNS.**

A full-stack online food delivery web application featuring a warm **cream, dark charcoal, and orange** design with **Poppins** typography, responsive layouts, server-persisted carts, promo codes, real-time order tracking, verified reviews, customer notifications, a Restaurant Partner portal, and a role-protected Admin Console.

---

## Architecture & Modules

| Module | File | Highlights |
| --- | --- | --- |
| App & Routes | `app.py` | Flask factory, RBAC, CSRF protection, rate limiting, security headers |
| Configuration | `backend/config.py` | Environment-driven config, promo codes, cuisine categories, delivery fees |
| Storage Layer | `backend/dynamodb.py` | Unified repository: **AWS DynamoDB** (`STORAGE_BACKEND=dynamodb`) with graceful **SQLite fallback** (`local`) |
| Local DB | `backend/database.py` | Schema creation, safe migrations, metadata enrichment |
| Notifications | `backend/sns.py` | **AWS SNS** (`boto3`) order & status alerts with persistent local fallback |
| Auth | `backend/auth.py` | Customer & restaurant registration/login with `scrypt` password hashing |
| Profile | `backend/profile.py` | Customer profile editing & saved delivery addresses (add/default/delete) |
| Restaurants | `backend/restaurants.py` | Search, cuisine/rating/veg filters, details, verified reviews, admin CRUD |
| Menu | `backend/menu.py` | Restaurant menus, Veg/Non-Veg labels, availability, recommended dishes |
| Cart | `backend/cart.py` | Server-persisted cart, subtotal/fee/tax/promo math, single-restaurant guard |
| Orders | `backend/orders.py` | Unique `CRV-*` IDs, status state machine, live GPS tracking, SNS triggers |
| Admin | `backend/admin.py` | Role-protected analytics, restaurant/menu/order/customer/notification management |

---

## Quick Start (Local Development)

Local mode uses SQLite automatically when AWS isn't configured, preserving all existing restaurants and menu items in `cravora.db`.

```powershell
# 1. Create / activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment variables
Copy-Item .env.example .env
# Edit .env to set CRAVORA_SECRET_KEY, CRAVORA_ADMIN_USERNAME, CRAVORA_ADMIN_PASSWORD

# 4. Run CRAVORA
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

### Key URLs
- **Home:** `/`
- **All Restaurants (search & filters):** `/restaurants`
- **Customer Cart / Checkout:** `/customer/cart`, `/customer/checkout`
- **My Orders & Tracking:** `/customer/orders`, `/orders/<order_id>`
- **Notifications:** `/notifications`
- **Profile & Addresses:** `/profile`
- **Restaurant Partner Portal:** `/restaurant/login`
- **Admin Console:** `/admin/login`
- **Health Check:** `/health`

### Active Promo Codes
- `CRAVE20` — 20% off up to ₹120 (min order ₹249)
- `WELCOME50` — Flat ₹50 off (min order ₹299)
- `FREEDEL` — Free delivery (min order ₹199)

---

## AWS Deployment Guide (EC2 + DynamoDB + IAM + SNS)

### 1. Create DynamoDB Tables
With AWS credentials configured (or an IAM role attached on EC2):
```bash
python scripts/setup_aws_dynamodb.py
# Optional: migrate existing local SQLite data
python scripts/migrate_sqlite_to_dynamodb.py
```
Tables created (`PAY_PER_REQUEST` billing, prefix `cravora_`):
`cravora_customers`, `cravora_restaurants`, `cravora_menu`, `cravora_carts`, `cravora_orders`, `cravora_notifications`, `cravora_reviews`.

### 2. Create an SNS Topic
1. Open **AWS SNS → Topics → Create topic** (Standard).
2. Name it `cravora-order-notifications`.
3. Add an email/SMS subscription and confirm it.
4. Copy the Topic ARN into `SNS_TOPIC_ARN` in `.env`.

### 3. Attach Least-Privilege IAM Role to EC2
1. Open **AWS IAM → Policies → Create policy** using `deploy/iam-policy.json` (replace `<AWS_REGION>` and `<AWS_ACCOUNT_ID>`).
2. Create an **IAM Role** for **EC2**, attach the policy, and attach the role to your EC2 instance.
3. **Never hardcode AWS access keys** in code or `.env` on EC2 — `boto3` automatically uses the instance IAM role.

### 4. Deploy on Ubuntu EC2 with Gunicorn & Nginx
```bash
sudo apt update && sudo apt install -y python3-venv nginx
sudo mkdir -p /var/www/cravora
# Copy/clone project files into /var/www/cravora
cd /var/www/cravora
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Set STORAGE_BACKEND=dynamodb, AWS_REGION, SNS_TOPIC_ARN,
# CRAVORA_SECRET_KEY, CRAVORA_ADMIN_USERNAME, CRAVORA_ADMIN_PASSWORD

sudo cp deploy/cravora.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now cravora

sudo cp deploy/nginx.conf /etc/nginx/sites-available/cravora
sudo ln -sf /etc/nginx/sites-available/cravora /etc/nginx/sites-enabled/cravora
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
```

Verify deployment with `curl http://<EC2-PUBLIC-IP>/health`.

---

## Security Features
- `scrypt` password hashing via Werkzeug
- CSRF token validation on every POST/JSON mutation
- Environment-only secrets & admin credentials (no hardcoded passwords or AWS keys)
- Per-IP login rate limiting
- Strict server-side order pricing (`Decimal`), cart deduplication, and order status state machine
- Security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`)
- Safe image URL scheme validation (`http://`, `https://`, `/static/`)
