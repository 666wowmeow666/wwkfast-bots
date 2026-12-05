"""
Shared configuration. All secrets come from environment variables.
Never hardcode tokens or passwords.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Optional

from dotenv import load_dotenv

load_dotenv()


def _split_ids(value: str) -> List[int]:
    if not value:
        return []
    result = []
    for part in value.replace(" ", "").split(","):
        if part.isdigit():
            result.append(int(part))
    return result


@dataclass
class Settings:
    # Telegram
    pezdyuk_token: str = field(default_factory=lambda: os.getenv("PEZDYUK_BOT_TOKEN", ""))
    cerber_token: str = field(default_factory=lambda: os.getenv("CERBER_BOT_TOKEN", ""))
    admin_ids: List[int] = field(default_factory=lambda: _split_ids(os.getenv("ADMIN_IDS", "")))
    manager_ids: List[int] = field(default_factory=lambda: _split_ids(os.getenv("MANAGER_IDS", "")))
    logist_ids: List[int] = field(default_factory=lambda: _split_ids(os.getenv("LOGIST_IDS", "")))

    # CRM 4logist
    crm_base_url: str = field(default_factory=lambda: os.getenv("CRM_BASE_URL", "https://wwkfast.4logist.com").rstrip("/"))
    crm_client_id: str = field(default_factory=lambda: os.getenv("CRM_CLIENT_ID", ""))
    crm_client_secret: str = field(default_factory=lambda: os.getenv("CRM_CLIENT_SECRET", ""))
    crm_username: str = field(default_factory=lambda: os.getenv("CRM_USERNAME", ""))
    crm_password: str = field(default_factory=lambda: os.getenv("CRM_PASSWORD", ""))

    # Database
    database_url: str = field(default_factory=lambda: os.getenv("DATABASE_URL", ""))

    # App
    environment: str = field(default_factory=lambda: os.getenv("ENVIRONMENT", "development"))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    tz: str = field(default_factory=lambda: os.getenv("TZ", "Europe/Warsaw"))

    def validate_pezdyuk(self) -> None:
        missing = []
        if not self.pezdyuk_token:
            missing.append("PEZDYUK_BOT_TOKEN")
        if not self.crm_client_id:
            missing.append("CRM_CLIENT_ID")
        if not self.crm_client_secret:
            missing.append("CRM_CLIENT_SECRET")
        if not self.crm_username:
            missing.append("CRM_USERNAME")
        if not self.crm_password:
            missing.append("CRM_PASSWORD")
        if not self.database_url:
            missing.append("DATABASE_URL")
        if missing:
            raise RuntimeError(f"Missing required env vars for Pezdyuk: {', '.join(missing)}")

    def validate_cerber(self) -> None:
        missing = []
        if not self.cerber_token:
            missing.append("CERBER_BOT_TOKEN")
        if not self.crm_client_id:
            missing.append("CRM_CLIENT_ID")
        if not self.crm_client_secret:
            missing.append("CRM_CLIENT_SECRET")
        if not self.crm_username:
            missing.append("CRM_USERNAME")
        if not self.crm_password:
            missing.append("CRM_PASSWORD")
        if not self.database_url:
            missing.append("DATABASE_URL")
        if missing:
            raise RuntimeError(f"Missing required env vars for Cerber: {', '.join(missing)}")


settings = Settings()
