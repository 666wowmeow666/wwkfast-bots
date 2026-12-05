"""
Cerber — внутренний бот WWK Fast (менеджеры / логисты / админы).
"""
from __future__ import annotations

import asyncio
import logging
import sys
from typing import Optional

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup

from shared.config import settings
from shared import db
from shared.crm import crm

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("cerber")

dp = Dispatcher()
bot: Optional[Bot] = None


def _is_staff(user_id: int) -> bool:
    return (
        user_id in settings.admin_ids
        or user_id in settings.manager_ids
        or user_id in settings.logist_ids
    )


def main_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📦 Заказы"), KeyboardButton(text="📋 Заявки")],
            [KeyboardButton(text="🔍 Поиск"), KeyboardButton(text="🏓 Ping")],
            [KeyboardButton(text="ℹ️ Помощь")],
        ],
        resize_keyboard=True,
    )


@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    if not message.from_user or not _is_staff(message.from_user.id):
        await message.answer("Доступ только для сотрудников WWK Fast.")
        return
    await message.answer(
        "🛡 <b>Cerber — внутренний бот</b>\n\n"
        "Выберите действие на клавиатуре или команду.",
        reply_markup=main_kb(),
    )


@dp.message(lambda m: m.text in {"📦 Заказы", "📋 Заявки", "🔍 Поиск", "🏓 Ping", "ℹ️ Помощь"})
async def on_menu(message: Message) -> None:
    if not message.from_user or not _is_staff(message.from_user.id):
        return
    t = message.text or ""
    if t == "🏓 Ping":
        await cmd_ping(message)
        return
    if t == "ℹ️ Помощь":
        await cmd_help(message)
        return
    if t == "📦 Заказы":
        await message.answer(
            "Раздел <b>Заказы</b> — полный список и карточки будут в следующем обновлении.\n"
            "Пока: напишите номер заказа текстом."
        )
        return
    if t == "📋 Заявки":
        await message.answer(
            "Раздел <b>Заявки</b> — pipeline появится в следующем обновлении."
        )
        return
    if t == "🔍 Поиск":
        await message.answer("Введите номер заказа или часть названия клиента:")
        return


@dp.message(Command("ping"))
async def cmd_ping(message: Message) -> None:
    if not message.from_user or message.from_user.id not in settings.admin_ids:
        return
    lines = ["🛡 <b>Cerber health</b>"]
    try:
        user = await crm.get_current_user()
        lines.append("✅ CRM: ok")
        lines.append(f"<code>{str(user)[:400]}</code>")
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
    try:
        await db.init_schema()
        logger.info("PostgreSQL OK")
    except Exception as e:
        logger.error("PostgreSQL unavailable (bot still runs): %s", e)
    logger.info("Cerber started")


async def on_shutdown() -> None:
    await crm.close()
    await db.close_pool()
    logger.info("Cerber stopped")


async def main() -> None:
    global bot
    token = (settings.cerber_token or "").strip()
    if not token or ":" not in token:
        raise RuntimeError(
            "CERBER_BOT_TOKEN is missing or invalid. "
            f"Got length={len(token)}. Set it in Amvera Environment exactly as CERBER_BOT_TOKEN"
        )
    logger.info("Cerber token loaded (len=%s, prefix=%s…)", len(token), token.split(":")[0])
    bot = Bot(token=token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
