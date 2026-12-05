"""Конфиг для оригинальных pezdyuk/cerber — переменные окружения Amvera."""
from __future__ import annotations
import os
from pathlib import Path

def _ids(name: str, *aliases: str) -> list[int]:
    raw = ""
    for n in (name, *aliases):
        raw = os.getenv(n) or raw
    out = []
    for p in raw.replace(";", ",").split(","):
        p = p.strip()
        if p.isdigit():
            out.append(int(p))
    return out

PEZDYUK_BOT_TOKEN = (os.getenv("PEZDYUK_BOT_TOKEN") or "").strip()
CERBER_BOT_TOKEN = (os.getenv("CERBER_BOT_TOKEN") or "").strip()

CRM_BASE_URL = (os.getenv("CRM_BASE_URL") or "https://wwkfast.4logist.com").rstrip("/")
CRM_CLIENT_ID = (os.getenv("CRM_CLIENT_ID") or "").strip()
CRM_CLIENT_SECRET = (os.getenv("CRM_CLIENT_SECRET") or "").strip()
CRM_USERNAME = (os.getenv("CRM_USERNAME") or "").strip()
CRM_PASSWORD = (os.getenv("CRM_PASSWORD") or "").strip()
_raw_company = (os.getenv("CRM_COMPANY_ID") or "").strip()
CRM_COMPANY_ID = int(_raw_company) if _raw_company.isdigit() else None

ADMIN_IDS = _ids("ADMIN_IDS", "ADMIN_ID")
MANAGER_IDS = _ids("MANAGER_IDS") or list(ADMIN_IDS)
LOGISTICIAN_IDS = _ids("LOGISTICIAN_IDS", "LOGIST_IDS")
NOTIFY_MANAGER_IDS = _ids("NOTIFY_MANAGER_IDS") or list(ADMIN_IDS)

_data = Path(os.getenv("DATA_DIR") or "/data")
try:
    _data.mkdir(parents=True, exist_ok=True)
except Exception:
    _data = Path("/tmp")
    _data.mkdir(parents=True, exist_ok=True)

PEZDYUK_DB_PATH = os.getenv("PEZDYUK_DB_PATH") or str(_data / "pezdyuk.db")
CERBER_DB_PATH = os.getenv("CERBER_DB_PATH") or str(_data / "cerber.db")

POLL_INTERVAL = int(os.getenv("POLL_INTERVAL") or "60")
DIGEST_HOUR = int(os.getenv("DIGEST_HOUR") or "9")
DIGEST_MINUTE = int(os.getenv("DIGEST_MINUTE") or "0")

COMPANY_NAME = os.getenv("COMPANY_NAME") or "WWK FAST"
COMPANY_ADDRESS = os.getenv("COMPANY_ADDRESS") or "Warsaw, Poland"
COMPANY_NIP = os.getenv("COMPANY_NIP") or "—"
COMPANY_KRS = os.getenv("COMPANY_KRS") or "—"

GROQ_API_KEY = os.getenv("GROQ_API_KEY") or None
GROQ_CHAT_MODEL = os.getenv("GROQ_CHAT_MODEL") or "llama-3.3-70b-versatile"
