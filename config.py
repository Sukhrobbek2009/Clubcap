"""Settings read from the .env file (never write secrets in the code)."""
import os

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")

# "Ask a question" feature. If either is missing, the feature says it is not set up.
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()
GEMINI_MODEL = (os.getenv("GEMINI_MODEL") or "").strip()

# Your Telegram numeric ID. If it is missing or not a number, nobody is admin.
_admin_text = (os.getenv("ADMIN_ID") or "").strip()
ADMIN_ID = int(_admin_text) if _admin_text.isdigit() else None


def is_admin(user_id: int | None) -> bool:
    return ADMIN_ID is not None and user_id == ADMIN_ID
