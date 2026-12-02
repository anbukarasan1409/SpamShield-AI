"""Central configuration and security constants for SpamShield AI."""

from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATASET_DIR = BASE_DIR / "dataset"
MODELS_DIR = BASE_DIR / "models"
DATABASE_DIR = BASE_DIR / "database"

DB_PATH = DATABASE_DIR / "spamshield.db"
MODEL_PATH = MODELS_DIR / "spamshield_model.joblib"
SMS_DATASET_CSV = DATASET_DIR / "sms_spam_collection.csv"
DEMO_DATASET_CSV = DATASET_DIR / "demo_sms_spam.csv"

UCI_SMS_ZIP_URL = "https://archive.ics.uci.edu/static/public/228/sms+spam+collection.zip"

APP_NAME = "SpamShield AI"
APP_TAGLINE = "Intelligent Spam Detection & Threat Analytics Platform"
APP_VERSION = "1.0.0"

# Machine Learning Configuration
RANDOM_STATE = 42
TEST_SIZE = 0.2
CV_FOLDS = 5
MAX_TFIDF_FEATURES = 6000
NGRAM_RANGE = (1, 2)
MAX_MESSAGE_LENGTH = 20000

# Supported Dataset Column Aliases
MESSAGE_COLUMN_ALIASES = (
    "message",
    "text",
    "sms",
    "email",
    "content",
    "body",
    "v2",
    "msg",
)

LABEL_COLUMN_ALIASES = (
    "label",
    "category",
    "class",
    "target",
    "spam",
    "is_spam",
    "v1",
    "status",
)

# Heuristic Security Indicators (kept distinct from ML predictions)
URGENCY_KEYWORDS = (
    "urgent",
    "immediately",
    "act now",
    "action required",
    "final warning",
    "expires today",
    "limited time",
    "within 24 hours",
    "account suspended",
    "suspended",
    "verify now",
    "verify your account",
    "unauthorized login",
    "security alert",
    "locked",
    "respond asap",
    "last chance",
    "click immediately",
)

FINANCIAL_SCAM_KEYWORDS = (
    "bank",
    "wire transfer",
    "lottery",
    "prize",
    "winner",
    "won",
    "claim now",
    "free cash",
    "gift card",
    "bitcoin",
    "crypto",
    "investment",
    "guaranteed return",
    "refund",
    "tax rebate",
    "invoice",
    "otp",
    "pin",
    "cvv",
    "credit card",
    "loan approved",
    "processing fee",
    "inheritance",
    "million dollars",
)

SUSPICIOUS_ACTION_KEYWORDS = (
    "click here",
    "tap link",
    "login here",
    "confirm identity",
    "update payment",
    "reset password",
    "reply stop",
    "call now",
    "claim reward",
    "redeem",
    "download attachment",
)

URL_SHORTENER_DOMAINS = frozenset(
    {
        "bit.ly",
        "tinyurl.com",
        "t.co",
        "goo.gl",
        "ow.ly",
        "is.gd",
        "buff.ly",
        "rb.gy",
        "cutt.ly",
        "shorturl.at",
        "tiny.cc",
    }
)

SUSPICIOUS_TLDS = frozenset(
    {
        ".xyz",
        ".top",
        ".click",
        ".tk",
        ".ml",
        ".ga",
        ".cf",
        ".gq",
        ".buzz",
        ".work",
        ".support",
        ".zip",
        ".mov",
        ".rest",
        ".icu",
    }
)

BRAND_IMPERSONATION_TOKENS = (
    "paypal",
    "amazon",
    "apple",
    "microsoft",
    "netflix",
    "chase",
    "wellsfargo",
    "citibank",
    "irs",
    "fedex",
    "dhl",
    "usps",
    "binance",
    "coinbase",
)
