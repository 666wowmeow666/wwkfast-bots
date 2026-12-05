"""
PostgreSQL layer (asyncpg).
Replaces old SQLite usage from both bots.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import asyncpg

from shared.config import settings

logger = logging.getLogger(__name__)

_pool: Optional[asyncpg.Pool] = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        if not settings.database_url:
            raise RuntimeError("DATABASE_URL is not set")
        _pool = await asyncpg.create_pool(
            dsn=settings.database_url,
            min_size=1,
            max_size=10,
            command_timeout=30,
        )
        logger.info("PostgreSQL pool created")
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
        logger.info("PostgreSQL pool closed")


async def init_schema() -> None:
    """Create tables if they do not exist."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("""
        CREATE TABLE IF NOT EXISTS clients (
            telegram_id   BIGINT PRIMARY KEY,
            phone         TEXT,
            company_name  TEXT,
            contact_name  TEXT,
            inn           TEXT,
            crm_client_id TEXT,
            created_at    TIMESTAMPTZ DEFAULT NOW(),
            updated_at    TIMESTAMPTZ DEFAULT NOW()
        );

        CREATE TABLE IF NOT EXISTS subscriptions (
            id            BIGSERIAL PRIMARY KEY,
            telegram_id   BIGINT NOT NULL,
            order_id      TEXT NOT NULL,
            order_number  TEXT,
            active        BOOLEAN DEFAULT TRUE,
            created_at    TIMESTAMPTZ DEFAULT NOW(),
            UNIQUE (telegram_id, order_id)
        );

        CREATE TABLE IF NOT EXISTS staff (
            telegram_id   BIGINT PRIMARY KEY,
            role          TEXT NOT NULL CHECK (role IN ('admin', 'manager', 'logist')),
            name          TEXT,
            crm_user_id   TEXT,
            active        BOOLEAN DEFAULT TRUE,
            created_at    TIMESTAMPTZ DEFAULT NOW()
        );

        CREATE TABLE IF NOT EXISTS document_requests (
            id            BIGSERIAL PRIMARY KEY,
            order_id      TEXT NOT NULL,
            telegram_id   BIGINT NOT NULL,
            requested_by  BIGINT,
            status        TEXT DEFAULT 'pending',
            note          TEXT,
            created_at    TIMESTAMPTZ DEFAULT NOW(),
            resolved_at   TIMESTAMPTZ
        );

        CREATE TABLE IF NOT EXISTS audit_log (
            id            BIGSERIAL PRIMARY KEY,
            actor_id      BIGINT,
            action        TEXT NOT NULL,
            entity_type   TEXT,
            entity_id     TEXT,
            payload       JSONB,
            created_at    TIMESTAMPTZ DEFAULT NOW()
        );

        CREATE INDEX IF NOT EXISTS idx_subscriptions_telegram ON subscriptions(telegram_id);
        CREATE INDEX IF NOT EXISTS idx_subscriptions_order ON subscriptions(order_id);
        CREATE INDEX IF NOT EXISTS idx_document_requests_order ON document_requests(order_id);
        """)
    logger.info("DB schema ready")


async def upsert_client(
    telegram_id: int,
    *,
    phone: Optional[str] = None,
    company_name: Optional[str] = None,
    contact_name: Optional[str] = None,
    inn: Optional[str] = None,
    crm_client_id: Optional[str] = None,
) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO clients (telegram_id, phone, company_name, contact_name, inn, crm_client_id)
            VALUES ($1, $2, $3, $4, $5, $6)
            ON CONFLICT (telegram_id) DO UPDATE SET
                phone = COALESCE(EXCLUDED.phone, clients.phone),
                company_name = COALESCE(EXCLUDED.company_name, clients.company_name),
                contact_name = COALESCE(EXCLUDED.contact_name, clients.contact_name),
                inn = COALESCE(EXCLUDED.inn, clients.inn),
                crm_client_id = COALESCE(EXCLUDED.crm_client_id, clients.crm_client_id),
                updated_at = NOW()
            """,
            telegram_id, phone, company_name, contact_name, inn, crm_client_id,
        )


async def get_client(telegram_id: int) -> Optional[Dict[str, Any]]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM clients WHERE telegram_id = $1", telegram_id)
        return dict(row) if row else None


async def add_subscription(telegram_id: int, order_id: str, order_number: Optional[str] = None) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO subscriptions (telegram_id, order_id, order_number)
            VALUES ($1, $2, $3)
            ON CONFLICT (telegram_id, order_id) DO UPDATE SET active = TRUE
            """,
            telegram_id, order_id, order_number,
        )


async def remove_subscription(telegram_id: int, order_id: str) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE subscriptions SET active = FALSE WHERE telegram_id = $1 AND order_id = $2",
            telegram_id, order_id,
        )


async def list_subscriptions(telegram_id: int) -> List[Dict[str, Any]]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT * FROM subscriptions WHERE telegram_id = $1 AND active = TRUE ORDER BY created_at DESC",
            telegram_id,
        )
        return [dict(r) for r in rows]


async def list_subscribers_for_order(order_id: str) -> List[int]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT telegram_id FROM subscriptions WHERE order_id = $1 AND active = TRUE",
            order_id,
        )
        return [r["telegram_id"] for r in rows]


async def upsert_staff(telegram_id: int, role: str, name: Optional[str] = None, crm_user_id: Optional[str] = None) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO staff (telegram_id, role, name, crm_user_id)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT (telegram_id) DO UPDATE SET
                role = EXCLUDED.role,
                name = COALESCE(EXCLUDED.name, staff.name),
                crm_user_id = COALESCE(EXCLUDED.crm_user_id, staff.crm_user_id),
                active = TRUE
            """,
            telegram_id, role, name, crm_user_id,
        )


async def get_staff(telegram_id: int) -> Optional[Dict[str, Any]]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM staff WHERE telegram_id = $1 AND active = TRUE", telegram_id)
        return dict(row) if row else None


async def list_staff_by_role(role: str) -> List[Dict[str, Any]]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM staff WHERE role = $1 AND active = TRUE", role)
        return [dict(r) for r in rows]


async def log_action(
    actor_id: Optional[int],
    action: str,
    *,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    payload: Optional[Dict] = None,
) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO audit_log (actor_id, action, entity_type, entity_id, payload)
            VALUES ($1, $2, $3, $4, $5::jsonb)
            """,
            actor_id, action, entity_type, entity_id,
            asyncpg.types.Json(payload) if payload else None,
        )
