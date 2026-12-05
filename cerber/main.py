"""
Cerber — внутренний бот WWK Fast (менеджеры / логисты / админы).
"""
from __future__ import annotations

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from shared.config import settings
from shared import db
from shared.crm import crm

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("cerber")

bot = Bot(
    token=settings.cerber_token,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
dp = Dispatcher()


def _is_staff(user_id: int) -> bool:
    return (
        user_id in settings.admin_ids
        or user_id in settings.manager_ids
        or user_id in settings.logist_ids
    )


@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    if not message.from_user or not _is_staff(message.from_user.id):
        await message.answer("Доступ только для сотрудников WWK Fast.")
        return
    await message.answer(
        "🛡 <b>Cerber — внутренний бот</b>\n\n"
        "Команды:\n"
        "/orders — последние заказы\n"
        "/requests — заявки\n"
        "/ping — проверка CRM + БД\n"
        "/help"
    )


@dp.message(Command("ping"))
async def cmd_ping(message: Message) -> None:
    if not message.from_user or message.from_user.id not in settings.admin_ids:
        return
    lines = ["🛡 <b>Cerber health</b>"]
    try:
        user = await crm.get_current_user()
        lines.append(f"✅ CRM: ok")
        lines.append(f"<code>{user}</code>"[:500])
    except Exception as e:
        lines.append(f"❌ CRM: {e}")
    try:
        pool = await db.get_pool()
        async with pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        lines.append("✅ PostgreSQL: ok")
    except Exception as e:
        lines.append(f"❌ PostgreSQL: {e}")
    await message.answer("\n".join(lines))


@dp.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "Cerber управляет заказами и заявками в 4logist.\n"
        "Полный функционал (карточки, этапы, назначение) — в следующих коммитах."
    )


async def on_startup() -> None:
    settings.validate_cerber()
    await db.init_schema()
    logger.info("Cerber started")


async def on_shutdown() -> None:
    await crm.close()
    await db.close_pool()
    logger.info("Cerber stopped")


async def main() -> None:
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
