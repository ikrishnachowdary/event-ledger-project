from __future__ import annotations

import os


SERVICE_NAME = "account-service"
DATABASE_URL = os.getenv("ACCOUNT_DATABASE_URL", "sqlite:///./data/accounts.db")