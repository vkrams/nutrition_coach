"""
Central configuration for the Nutrition Coach app.

Loads environment variables (from a local .env file if present) and exposes
the paths and settings used across the rest of the app. Nothing in here
talks to the network -- it's just settings.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # picks up a local .env file if one exists

BASE_DIR = Path(__file__).resolve().parent

# --- Mistral settings -------------------------------------------------
MISTRAL_API_KEY = os.environ.get("MISTRAL_API_KEY", "").strip()
MISTRAL_MODEL = os.environ.get("MISTRAL_MODEL", "mistral-medium-latest").strip()

# Whether we have a usable API key. If False, every agent call in this app
# is skipped and the local fallback logic is used instead.
MISTRAL_ENABLED = bool(MISTRAL_API_KEY)

# --- Flask settings -----------------------------------------------------
FLASK_SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "dev-secret-key-change-me")
FLASK_DEBUG = os.environ.get("FLASK_DEBUG", "False").lower() in ("1", "true", "yes")
FLASK_HOST = os.environ.get("FLASK_HOST", "127.0.0.1")
FLASK_PORT = int(os.environ.get("FLASK_PORT", "5000"))

# --- Storage paths --------------------------------------------------------
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

MEAL_LOG_FILE = DATA_DIR / "meal_log.jsonl"
AGENTS_CACHE_FILE = DATA_DIR / "agents_cache.json"

GENERATED_IMAGES_DIR = BASE_DIR / "static" / "generated"
GENERATED_IMAGES_DIR.mkdir(parents=True, exist_ok=True)

# Dropdown choices shown in the web form
DIETARY_PREFERENCES = [
    "No restrictions",
    "Vegetarian",
    "Vegan",
    "Pescatarian",
    "Low-carb",
    "Gluten-free",
]

GOALS = [
    "General health",
    "Maintain weight",
    "Lose weight",
    "Gain muscle",
]
