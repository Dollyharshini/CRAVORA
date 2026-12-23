import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


class Config:
    """Central configuration driven by environment variables (no hardcoded secrets)."""

    APP_NAME = "CRAVORA"
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    DATABASE_PATH = os.environ.get(
        "CRAVORA_SQLITE_PATH",
        os.path.join(BASE_DIR, "cravora.db")
    )

    # Storage backend: "dynamodb" or "local" (SQLite fallback)
    STORAGE_BACKEND = os.environ.get("STORAGE_BACKEND", "local").strip().lower()

    # AWS Configuration (use IAM role on EC2; never hardcode AWS keys)
    AWS_REGION = os.environ.get("AWS_REGION", "ap-south-1")
    DYNAMODB_TABLE_PREFIX = os.environ.get("DYNAMODB_TABLE_PREFIX", "cravora_")
    DYNAMODB_ENDPOINT_URL = os.environ.get("DYNAMODB_ENDPOINT_URL") or None
    SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN") or None

    # Admin credentials (must be provided via environment variables)
    ADMIN_USERNAME = os.environ.get("CRAVORA_ADMIN_USERNAME") or None
    ADMIN_PASSWORD = os.environ.get("CRAVORA_ADMIN_PASSWORD") or None

    # Delivery & pricing rules
    DELIVERY_FEE = 40.0
    FREE_DELIVERY_THRESHOLD = 499.0
    TAX_RATE = 0.05  # 5% GST

    # Active promotional codes
    PROMO_CODES = {
        "CRAVE20": {
            "label": "20% OFF up to ₹120",
            "description": "On orders above ₹249",
            "type": "percent",
            "value": 20,
            "max_discount": 120.0,
            "min_order": 249.0,
        },
        "FREEDEL": {
            "label": "FREE DELIVERY",
            "description": "Zero delivery fee on orders above ₹199",
            "type": "free_delivery",
            "value": 0,
            "max_discount": 40.0,
            "min_order": 199.0,
        },
        "WELCOME50": {
            "label": "FLAT ₹50 OFF",
            "description": "Instant savings on orders above ₹299",
            "type": "flat",
            "value": 50.0,
            "max_discount": 50.0,
            "min_order": 299.0,
        },
    }

    CUISINE_CATEGORIES = [
        {"slug": "indian", "name": "Indian", "emoji": "🥘"},
        {"slug": "biryani", "name": "Biryani", "emoji": "🍛"},
        {"slug": "burgers", "name": "Burgers", "emoji": "🍔"},
        {"slug": "pizza", "name": "Pizza", "emoji": "🍕"},
        {"slug": "chinese", "name": "Chinese", "emoji": "🍜"},
        {"slug": "south-indian", "name": "South Indian", "emoji": "🥞"},
        {"slug": "desserts", "name": "Desserts", "emoji": "🍰"},
        {"slug": "tandoori", "name": "Tandoori", "emoji": "🔥"},
    ]

    @classmethod
    def table_name(cls, short_name):
        return f"{cls.DYNAMODB_TABLE_PREFIX}{short_name}"

    @classmethod
    def aws_status(cls):
        return {
            "storage_backend": (
                "AWS DynamoDB" if cls.STORAGE_BACKEND == "dynamodb"
                else "Local SQLite (Fallback)"
            ),
            "is_dynamodb": cls.STORAGE_BACKEND == "dynamodb",
            "aws_region": cls.AWS_REGION,
            "sns_configured": bool(cls.SNS_TOPIC_ARN),
            "sns_mode": "AWS SNS" if cls.SNS_TOPIC_ARN else "Local Fallback",
            "table_prefix": cls.DYNAMODB_TABLE_PREFIX,
        }
