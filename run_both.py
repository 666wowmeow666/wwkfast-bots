"""
Единая точка входа: оба бота в одном процессе.
Для Amvera (один проект) → CMD: python run_both.py

Если нужен только один бот:
  SERVICE=pezdyuk python -m pezdyuk.main
  SERVICE=cerber  python -m cerber.main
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


async def _run_pezdyuk() -> None:
    from pezdyuk.main import main as pezdyuk_main
    logger.info("Starting Pezdyuk…")
    await pezdyuk_main()


async def _run_cerber() -> None:
    from cerber.main import main as cerber_main
    logger.info("Starting Cerber…")
    await cerber_main()


async def main() -> None:
    service = (os.getenv("SERVICE") or "both").strip().lower()

    if service == "pezdyuk":
        await _run_pezdyuk()
        return
    if service == "cerber":
        await _run_cerber()
        return

    # both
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
