"""
Pezdyuk — клиентский бот WWK Fast.
Статус заказа, документы, запрос менеджеру, подписки.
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
logger = logging.getLogger("pezdyuk")

bot = Bot(
    token=settings.pezdyuk_token,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
dp = Dispatcher()


@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(
        "👋 <b>WWK FAST — клиентский сервис</b>\n\n"
        "Я помогу проверить статус заказа и получить документы.\n\n"
        "Команды:\n"
        "/status <code>номер_заказа</code> — статус\n"
        "/docs <code>номер_заказа</code> — документы\n"
        "/help — справка\n\n"
        "Или просто отправьте номер заказа."
    )


@dp.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "<b>Как пользоваться</b>\n\n"
        "1. Отправьте <b>номер заказа</b>\n"
        "2. Подтвердите последние 4 цифры ИНН компании\n"
        "3. Получите статус и доступные документы\n\n"
        "Если нужно что-то ещё — оставьте запрос менеджеру прямо в боте."
    )


@dp.message(Command("ping"))
async def cmd_ping(message: Message) -> None:
    if message.from_user and message.from_user.id not in settings.admin_ids:
        return
    lines = ["🏓 <b>Pezdyuk health</b>"]
    try:
        user = await crm.get_current_user()
        lines.append(f"✅ CRM: ok ({user.get('email') or user.get('username') or 'user'})")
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


@dp.message()
async def fallback(message: Message) -> None:
    text = (message.text or "").strip()
    if not text:
        return
    if text.isdigit() or (len(text) >= 4 and any(c.isdigit() for c in text)):
        await message.answer(
            f"Заказ <code>{text}</code> принят.\n"
            "Сейчас идёт проверка в CRM…\n\n"
            "<i>Полный сценарий (ИНН + статус + документы) будет подключен в следующем коммите.</i>"
        )
    else:
        await message.answer("Отправьте номер заказа или /help")


async def on_startup() -> None:
    settings.validate_pezdyuk()
    await db.init_schema()
    logger.info("Pezdyuk started (env=%s)", settings.environment)


async def on_shutdown() -> None:
    await crm.close()
    await db.close_pool()
    logger.info("Pezdyuk stopped")


async def main() -> None:
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
