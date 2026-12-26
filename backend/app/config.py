"""All settings in one place.

WHY: numbers like the Bank Rate change. If they are scattered around the code
you will miss one. Secrets (API keys) are read from environment variables so
they never get committed to GitHub.
"""
import os
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent          # the backend/ folder
STORAGE = Path(os.getenv("DUES45_STORAGE", BASE / "storage"))
STORAGE.mkdir(parents=True, exist_ok=True)

# --- Database -------------------------------------------------------------
# SQLite needs no installation. For PostgreSQL set, for example:
# DATABASE_URL=postgresql+psycopg://dues45:dues45@localhost:5432/dues45
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(STORAGE / 'dues45.db').as_posix()}")

# --- Demo mode --------------------------------------------------------------
# The demo world has its own calendar, so you can press "advance 7 days".
DEMO_MODE = os.getenv("DEMO_MODE", "1") == "1"
DEMO_START = date(2026, 12, 26)

# --- Law and tax (see docs/5-THE-LAW.md) ------------------------------------
# RBI Bank Rate history: (effective from, % per year). ADD A ROW when RBI changes it.
BANK_RATES = [
    (date(2023, 2, 8), 6.75),
    (date(2025, 2, 7), 6.50),
    (date(2025, 4, 9), 6.25),
    (date(2025, 6, 6), 5.75),
    (date(2025, 12, 5), 5.50),
    (date(2026, 10, 7), 5.75),
    (date(2026, 12, 4), 6.25),
]
BUYER_TAX_RATE = 0.25      # assumption; the real rate depends on the buyer
GST_RATE = 0.18            # only used when the import file has no taxable value
BORROWING_COST = 0.12      # the supplier's own loan interest, for "interest saved"

# --- Collections policy -------------------------------------------------------
LOW_RISK_BELOW = 0.30
HIGH_RISK_FROM = 0.60
EARLY_PAY_DISCOUNT = 0.01  # 1% off, offered only to medium-risk invoices
EARLY_PAY_DAYS = 10
UPI_LIMIT = 100_000        # standard UPI cap; larger bills get bank transfer details

# --- Outside services ------------------------------------------------------------
PUBLIC_URL = os.getenv("PUBLIC_URL", "http://localhost:8000")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "demo-secret-change-me")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
WHATSAPP_PHONE_ID = os.getenv("WHATSAPP_PHONE_ID", "")
WHATSAPP_API_VERSION = os.getenv("WHATSAPP_API_VERSION", "v23.0")
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")

if not DEMO_MODE and WEBHOOK_SECRET == "demo-secret-change-me":
    raise RuntimeError("Set WEBHOOK_SECRET before running with DEMO_MODE=0")
