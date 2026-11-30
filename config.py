"""
config.py - Configuration for Kite Orderflow Terminal

Credentials are read from a `.env` file in this folder (see `.env.example`)
or from real environment variables (which take precedence over `.env`).
Get your API key and secret from https://developers.kite.trade/

Never commit `.env`: it holds your API secret and daily access token.
"""

import os

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
except ImportError:
    pass  # python-dotenv missing: only real environment variables are used

# ==============================================================================
# 1. KITE CONNECT CREDENTIALS
# ==============================================================================
KITE_API_KEY = os.getenv("KITE_API_KEY", "")
KITE_API_SECRET = os.getenv("KITE_API_SECRET", "")

# Daily access token: paste it into .env, or generate it with `python update_token.py`
KITE_ACCESS_TOKEN = os.getenv("KITE_ACCESS_TOKEN", "")

# (Optional) Credentials for Automated Zero-Click Headless Login with TOTP
# If provided, update_token.py can automatically log in without opening a browser.
KITE_USER_ID = os.getenv("KITE_USER_ID", "")
KITE_PASSWORD = os.getenv("KITE_PASSWORD", "")
KITE_TOTP_SECRET = os.getenv("KITE_TOTP_SECRET", "")  # e.g. base32 secret from Zerodha 2FA

# ==============================================================================
# 2. SERVER & NETWORK SETTINGS
# ==============================================================================
WS_HOST = "localhost"
WS_PORT = 8765        # WebSocket broadcast port for live tick streaming
HTTP_HOST = "0.0.0.0"
HTTP_PORT = 8050      # Flask backend server port for TradingView charting terminal

# ==============================================================================
# 3. DIRECTORIES & PATHS
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
CACHE_DIR = os.path.join(DATA_DIR, "cache")
LOGS_DIR = os.path.join(BASE_DIR, "logs")

# Optional: Path to external historical tick database (if any)
HISTORICAL_DATA_DIR = os.getenv("HISTORICAL_DATA_DIR", "")

# Ensure directories exist
for d in [DATA_DIR, CACHE_DIR, LOGS_DIR]:
    os.makedirs(d, exist_ok=True)

# ==============================================================================
# 4. TOKEN LOADER HELPER
# ==============================================================================
def get_access_token():
    """Returns the active Kite access token (KITE_ACCESS_TOKEN from .env or the environment)."""
    return os.getenv("KITE_ACCESS_TOKEN", "").strip()
