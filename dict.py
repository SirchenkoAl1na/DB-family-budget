import os

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASS", ""),
    "database": os.getenv("DB_NAME", "family_budget"),
    "port": int(os.getenv("DB_PORT", 3306)),
}

DEFAULT_HOUSEHOLD_ID = 1

DEFAULT_USER_ID = 1

TYPE_UA = {
    "income": "Надходження",
    "expense": "Витрати",
    "transfer": "Переказ",
}

TYPE_EN = {v: k for k, v in TYPE_UA.items()}

CAT_TYPE_UA = {
    "income": "Надходження",
    "expense": "Витрати",
}