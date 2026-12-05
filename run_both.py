"""
Единая точка входа: оба бота в одном процессе.
Amvera → python run_both.py
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("wwkfast")


def _mask(val: str) -> str:
    if not val:
        return "<EMPTY>"
    if val.startswith("postgres"):
        return f"{val.split('@')[-1] if '@' in val else val[:20]}… (len={len(val)})"
    if ":" in val and val.split(":", 1)[0].isdigit():
        left, right = val.split(":", 1)
        return f"{left}:…{right[-4:] if len(right) >= 4 else '????'} (len={len(val)})"
    return f"<set len={len(val)} preview={val[:20]!r}>"


def log_env() -> None:
    keys = [
        "PEZDYUK_BOT_TOKEN",
        "CERBER_BOT_TOKEN",
        "CRM_BASE_URL",
        "CRM_CLIENT_ID",
        "CRM_USERNAME",
        "DATABASE_URL",
        "ADMIN_IDS",
    ]
    logger.info("=== Environment check ===")
    for k in keys:
        v = os.getenv(k, "")
        if "TOKEN" in k or "SECRET" in k or "PASSWORD" in k or "DATABASE" in k:
            logger.info("  %s = %s", k, _mask(v))
        else:
            logger.info("  %s = %s", k, v or "<EMPTY>")
    logger.info("=========================")


async def _run_pezdyuk() -> None:
    from pezdyuk.main import main as pezdyuk_main
    logger.info("Starting Pezdyuk…")
    await pezdyuk_main()


async def _run_cerber() -> None:
    from cerber.main import main as cerber_main
    logger.info("Starting Cerber…")
    await cerber_main()


async def main() -> None:
    log_env()
    service = (os.getenv("SERVICE") or "both").strip().lower()

    if service == "pezdyuk":
        await _run_pezdyuk()
        return
    if service == "cerber":
        await _run_cerber()
        return

    tasks = [
        asyncio.create_task(_run_pezdyuk(), name="pezdyuk"),
        asyncio.create_task(_run_cerber(), name="cerber"),
    ]

    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_EXCEPTION)
    for t in done:
        if t.exception():
            logger.error("Bot crashed: %s — %s", t.get_name(), t.exception())
            for p in pending:
                p.cancel()
            raise t.exception()  # type: ignore[misc]


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Shutdown")
