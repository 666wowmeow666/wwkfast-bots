"""
Pezdyuk — клиентский бот WWK Fast.
Статус заказа, документы, проверка ИНН, подписки.
"""
from __future__ import annotations

import asyncio
import html
import logging
import re
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)

from shared.config import settings
from shared import db
from shared.crm import crm

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("pezdyuk")

dp = Dispatcher()
bot: Optional[Bot] = None


class Form(StatesGroup):
    order_number = State()
    inn_digits = State()
    manager_message = State()


def main_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📦 Статус заказа"), KeyboardButton(text="📄 Документы")],
            [KeyboardButton(text="✍️ Написать менеджеру"), KeyboardButton(text="ℹ️ Помощь")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Номер заказа или кнопка…",
    )


def _extract_client_id(order: Dict) -> Optional[str]:
    for key in ("clientId", "client_id", "customerId"):
        v = order.get(key)
        if v:
            return str(v)
    client = order.get("client") or order.get("customer")
    if isinstance(client, dict):
        for key in ("id", "clientId", "client_id"):
            v = client.get(key)
            if v:
                return str(v)
    return None


def _collect_inns(order: Dict, client: Optional[Dict]) -> List[str]:
    fields = ("inn_code", "company_code", "companyCode", "inn", "taxId", "tax_id", "unp")
    raw: List[str] = []
    for source in (order.get("client"), order.get("customer"), client, order):
        if not isinstance(source, dict):
            continue
        for f in fields:
            v = source.get(f)
            if v:
                raw.append(str(v))
    cleaned = []
    for i in raw:
        digits = re.sub(r"\D", "", i)
        if digits:
            cleaned.append(digits)
    return cleaned


def _status_name(order: Dict) -> str:
    st = order.get("status")
    if isinstance(st, dict):
        return str(st.get("name") or st.get("title") or "В обработке")
    if isinstance(st, str) and st:
        return st
    return "В обработке"


def _cargo_info(order: Dict) -> tuple:
    cons = order.get("consignments") or order.get("cargo") or []
    if isinstance(cons, list) and cons:
        c0 = cons[0] if isinstance(cons[0], dict) else {}
        name = str(c0.get("name") or c0.get("title") or "Сборный груз")
        weight = str(c0.get("weight") or c0.get("totalWeight") or "—")
        return name, weight
    return "Сборный груз", "—"


def _route_line(order: Dict) -> str:
    parts = []
    for key in ("loadingAddress", "loading_address", "from", "departureCity", "origin"):
        v = order.get(key)
        if isinstance(v, dict):
            v = v.get("city") or v.get("name") or v.get("address")
        if v:
            parts.append(str(v))
            break
    for key in ("unloadingAddress", "unloading_address", "to", "destinationCity", "destination"):
        v = order.get(key)
        if isinstance(v, dict):
            v = v.get("city") or v.get("name") or v.get("address")
        if v:
            parts.append(str(v))
            break
    if len(parts) == 2:
        return f"{parts[0]} → {parts[1]}"
    return " → ".join(parts) if parts else ""


def _kb_after_track(code: str, subscribed: bool) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(text="📄 Документы", callback_data=f"docs:{code}"),
            InlineKeyboardButton(
                text="🔕 Отписаться" if subscribed else "🔔 Подписаться",
                callback_data=f"{'unsub' if subscribed else 'sub'}:{code}",
            ),
        ],
        [InlineKeyboardButton(text="✍️ Написать менеджеру", callback_data=f"mgr:{code}")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "👋 <b>WWK FAST — клиентский сервис</b>\n\n"
        "Я покажу статус вашего груза и документы.\n\n"
        "Отправьте <b>номер заказа</b> или нажмите кнопку ниже.",
        reply_markup=main_kb(),
    )


@dp.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "<b>Как пользоваться</b>\n\n"
        "1. Отправьте <b>номер заказа</b>\n"
        "2. Введите <b>последние 4 цифры ИНН / УНП</b> компании\n"
        "3. Получите статус и документы\n\n"
        "Можно подписаться на изменения статуса — бот сам напишет, когда груз сдвинется.",
        reply_markup=main_kb(),
    )


@dp.message(Command("ping"))
async def cmd_ping(message: Message) -> None:
    if not message.from_user or message.from_user.id not in settings.admin_ids:
        return
    lines = ["🏓 <b>Pezdyuk health</b>"]
    try:
        user = await crm.get_current_user()
        label = ""
        if isinstance(user, dict):
            label = user.get("email") or user.get("username") or user.get("name") or ""
        lines.append(f"✅ CRM: ok {html.escape(str(label))}")
    except Exception as e:
        lines.append(f"❌ CRM: {html.escape(str(e)[:200])}")
    try:
        pool = await db.get_pool()
        async with pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        lines.append("✅ PostgreSQL: ok")
    except Exception as e:
        lines.append(f"❌ PostgreSQL: {html.escape(str(e)[:200])}")
    await message.answer("\n".join(lines))


@dp.message(Command("status"))
async def cmd_status(message: Message, state: FSMContext) -> None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /status <code>номер_заказа</code>")
        return
    await _start_order_flow(message, state, parts[1].strip(), action="do_track")


@dp.message(Command("docs"))
async def cmd_docs(message: Message, state: FSMContext) -> None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /docs <code>номер_заказа</code>")
        return
    await _start_order_flow(message, state, parts[1].strip(), action="do_docs")


@dp.message(F.text)
async def on_text(message: Message, state: FSMContext) -> None:
    current = await state.get_state()
    text = (message.text or "").strip()
    if not text:
        return

    if current is None:
        if text == "ℹ️ Помощь":
            await cmd_help(message)
            return
        if text == "📦 Статус заказа":
            await message.answer(
                "Отправьте <b>номер заказа</b> (как в договоре / счёте):",
                reply_markup=main_kb(),
            )
            return
        if text == "📄 Документы":
            await message.answer(
                "Отправьте <b>номер заказа</b>, по которому нужны документы:",
                reply_markup=main_kb(),
            )
            await state.update_data(action="do_docs")
            return
        if text == "✍️ Написать менеджеру":
            await state.set_state(Form.manager_message)
            await state.update_data(order_code="")
            await message.answer("Напишите сообщение менеджеру:")
            return

    if current == Form.inn_digits.state:
        digits = re.sub(r"\D", "", text)
        if len(digits) != 4:
            await message.answer("Нужны ровно <b>4 цифры</b> (последние цифры ИНН/УНП).")
            return
        await verify_inn(message, state, digits)
        return

    if current == Form.manager_message.state:
        data = await state.get_data()
        code = data.get("order_code", "")
        await state.clear()
        assert bot is not None
        for admin_id in settings.admin_ids:
            try:
                await bot.send_message(
                    admin_id,
                    f"📩 <b>Сообщение от клиента</b>\n"
                    f"Заказ: <code>{html.escape(code)}</code>\n"
                    f"От: <code>{message.from_user.id if message.from_user else '?'}</code>\n\n"
                    f"{html.escape(text)}",
                )
            except Exception as e:
                logger.warning("notify admin %s: %s", admin_id, e)
        await message.answer("✅ Сообщение отправлено менеджеру. Ответим в ближайшее время.", reply_markup=main_kb())
        return

    if re.search(r"\d", text) and len(text) >= 3:
        data = await state.get_data()
        action = data.get("action") or "do_track"
        await state.update_data(action=None)
        await _start_order_flow(message, state, text, action=action)
    else:
        await message.answer("Отправьте номер заказа или нажмите кнопку меню.", reply_markup=main_kb())


async def _start_order_flow(message: Message, state: FSMContext, code: str, action: str) -> None:
    code = code.strip()
    await state.set_state(Form.inn_digits)
    await state.update_data(order_code=code, action=action)
    await message.answer(
        f"Заказ <code>{html.escape(code)}</code>\n\n"
        "Для доступа введите <b>последние 4 цифры ИНН / УНП</b> вашей компании:"
    )


async def verify_inn(message: Message, state: FSMContext, user_inn: str) -> None:
    data = await state.get_data()
    code = data.get("order_code", "")
    action = data.get("action", "do_track")
    await state.clear()

    wait = await message.answer("🔍 <i>Достаю данные из CRM…</i>")
    try:
        order = await crm.fetch_order(code)
    except Exception as e:
        logger.exception("fetch_order")
        await wait.delete()
        await message.answer("💥 Не удалось связаться с системой. Попробуйте через минуту.")
        return

    try:
        await wait.delete()
    except Exception:
        pass

    if not order or order.get("error"):
        err = order.get("error") if isinstance(order, dict) else None
        if err == "auth":
            await message.answer("⚠️ Проблема авторизации в CRM. Админ уже в курсе.")
            assert bot is not None
            for admin_id in settings.admin_ids:
                try:
                    await bot.send_message(admin_id, f"⚠️ Pezdyuk CRM auth failed on order {code}")
                except Exception:
                    pass
        else:
            await message.answer(
                f"❌ Заказ <b>№{html.escape(code)}</b> не найден.\n"
                "Проверьте номер в договоре/счёте или напишите менеджеру."
            )
        return

    cid = _extract_client_id(order)
    client = None
    if cid:
        try:
            client = await crm.fetch_client(cid)
        except Exception as e:
            logger.warning("fetch_client %s: %s", cid, e)

    inns = _collect_inns(order, client)
    ok = any(i.endswith(user_inn) for i in inns if i)
    logger.info("Order %s | INNs %s | entered %s | ok %s", code, inns, user_inn, ok)

    if not ok:
        await message.answer(
            "🛑 <b>Не получилось подтвердить доступ.</b>\n"
            "Последние 4 цифры ИНН/УНП не совпадают с данными заказа.\n"
            "Если реквизиты ещё не заполнены — напишите менеджеру."
        )
        return

    if message.from_user:
        try:
            await db.upsert_client(message.from_user.id, inn=user_inn, crm_client_id=cid)
        except Exception as e:
            logger.warning("upsert_client: %s", e)

    if action == "do_docs":
        await render_docs(message, order, code)
    else:
        await render_tracking(message, order, code)


async def render_tracking(message: Message, order: Dict, code: str) -> None:
    st = _status_name(order)
    cargo, weight = _cargo_info(order)
    route = _route_line(order)
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")

    subscribed = False
    if message.from_user:
        try:
            subs = await db.list_subscriptions(message.from_user.id)
            subscribed = any(s.get("order_id") == code or s.get("order_number") == code for s in subs)
        except Exception:
            pass

    text = (
        f"📦 <b>Заказ №{html.escape(code)}</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"🏷 <b>Груз:</b> {html.escape(cargo)}\n"
        f"⚖️ <b>Вес:</b> {html.escape(weight)} кг\n"
    )
    if route:
        text += f"🚛 <b>Маршрут:</b> {html.escape(route)}\n"
    text += (
        f"━━━━━━━━━━━━━━━━━━\n"
        f"⚡ <b>Статус:</b> 🟢 <b>{html.escape(st)}</b>\n\n"
        f"🕒 <i>Актуально на {now_str}</i>"
    )
    await message.answer(text, reply_markup=_kb_after_track(code, subscribed))

    if message.from_user:
        try:
            await db.add_subscription(message.from_user.id, order_id=str(order.get("id") or code), order_number=code)
        except Exception as e:
            logger.warning("add_subscription: %s", e)


async def render_docs(message: Message, order: Dict, code: str) -> None:
    oid = str(order.get("id") or "")
    docs: List[Dict] = []
    if oid:
        try:
            docs = await crm.list_order_documents(oid)
        except Exception as e:
            logger.error("list_order_documents: %s", e)

    if not docs:
        await message.answer(
            f"📄 По заказу <b>№{html.escape(code)}</b> документов пока нет в системе.\n"
            "Они появятся, когда менеджер загрузит файлы."
        )
        return

    lines = [f"📄 <b>Документы по заказу №{html.escape(code)}</b>\n"]
    for i, d in enumerate(docs[:15], 1):
        name = d.get("name") or d.get("title") or d.get("fileName") or f"Документ {i}"
        lines.append(f"{i}. {html.escape(str(name))}")
    lines.append("\n<i>Скачивание файлов подключим в следующем обновлении.</i>")
    await message.answer("\n".join(lines))


@dp.callback_query(F.data.startswith("docs:"))
async def cb_docs(cb: CallbackQuery, state: FSMContext) -> None:
    code = (cb.data or "").split(":", 1)[-1]
    await cb.answer()
    if cb.message:
        await _start_order_flow(cb.message, state, code, action="do_docs")


@dp.callback_query(F.data.startswith("sub:"))
async def cb_sub(cb: CallbackQuery) -> None:
    code = (cb.data or "").split(":", 1)[-1]
    if cb.from_user:
        try:
            await db.add_subscription(cb.from_user.id, order_id=code, order_number=code)
        except Exception:
            pass
    await cb.answer("Подписка включена")
    if cb.message:
        await cb.message.edit_reply_markup(reply_markup=_kb_after_track(code, True))


@dp.callback_query(F.data.startswith("unsub:"))
async def cb_unsub(cb: CallbackQuery) -> None:
    code = (cb.data or "").split(":", 1)[-1]
    if cb.from_user:
        try:
            await db.remove_subscription(cb.from_user.id, code)
        except Exception:
            pass
    await cb.answer("Подписка отключена")
    if cb.message:
        await cb.message.edit_reply_markup(reply_markup=_kb_after_track(code, False))


@dp.callback_query(F.data.startswith("mgr:"))
async def cb_mgr(cb: CallbackQuery, state: FSMContext) -> None:
    code = (cb.data or "").split(":", 1)[-1]
    await state.set_state(Form.manager_message)
    await state.update_data(order_code=code)
    await cb.answer()
    if cb.message:
        await cb.message.answer(
            f"Напишите сообщение менеджеру по заказу <code>{html.escape(code)}</code>:"
        )


async def on_startup() -> None:
    try:
        await db.init_schema()
        for aid in settings.admin_ids:
            await db.upsert_staff(aid, role="admin")
        logger.info("PostgreSQL OK")
    except Exception as e:
        logger.error("PostgreSQL unavailable (bot still runs): %s", e)
    logger.info("Pezdyuk started (env=%s, admins=%s)", settings.environment, settings.admin_ids)


async def on_shutdown() -> None:
    await crm.close()
    await db.close_pool()
    logger.info("Pezdyuk stopped")


async def main() -> None:
    global bot
    token = (settings.pezdyuk_token or "").strip()
    if not token or ":" not in token:
        raise RuntimeError(
            "PEZDYUK_BOT_TOKEN is missing or invalid. "
            f"Got length={len(token)}. Set it in Amvera Environment exactly as PEZDYUK_BOT_TOKEN"
        )
    logger.info("Pezdyuk token loaded (len=%s, prefix=%s…)", len(token), token.split(":")[0])
    bot = Bot(token=token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
