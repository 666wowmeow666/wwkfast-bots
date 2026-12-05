"""Amvera entrypoint: both original bots in one process."""
from __future__ import annotations
import asyncio, logging, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("wwkfast")

def _mask_token(v: str) -> str:
    if not v: return "<EMPTY>"
    if ":" in v:
        a,b = v.split(":",1)
        return f"{a}:…{b[-4:]} (len={len(v)})"
    return f"<set len={len(v)}>"

def log_env():
    log.info("=== Environment ===")
    for k in ("PEZDYUK_BOT_TOKEN","CERBER_BOT_TOKEN","CRM_BASE_URL","CRM_USERNAME","ADMIN_IDS","MANAGER_IDS","DATA_DIR"):
        v = os.getenv(k,"")
        log.info("  %s = %s", k, _mask_token(v) if "TOKEN" in k else (v or "<EMPTY>"))
    log.info("===================")

async def main():
    log_env()
    import config
    log.info("Pezdyuk DB: %s", config.PEZDYUK_DB_PATH)
    log.info("Cerber DB:  %s", config.CERBER_DB_PATH)
    svc = (os.getenv("SERVICE") or "both").lower().strip()
    if svc == "pezdyuk":
        from pezdyuk.main import main as m
        await m(); return
    if svc == "cerber":
        from cerber.main import main as m
        await m(); return
    from pezdyuk.main import main as pm
    from cerber.main import main as cm
    tasks = [asyncio.create_task(pm(), name="pezdyuk"), asyncio.create_task(cm(), name="cerber")]
    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_EXCEPTION)
    for t in done:
        if t.exception():
            log.error("Crash %s: %s", t.get_name(), t.exception())
            for p in pending: p.cancel()
            raise t.exception()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("bye")
