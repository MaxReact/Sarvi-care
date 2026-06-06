"""Admin order commands: /neworder, /sold, /cancelorder, /pending, /myorders."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from services import (
    cancel_order,
    create_order,
    find_or_create_for_order,
    get_customer_by_phone,
    get_order,
    list_passports,
    mark_sold,
    normalize_phone,
    passport_remaining,
    pending_orders,
)

from ..filters import IsAdmin
from ..utils import fmt_uzs, parse_amount, parse_qty

router = Router()
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

PLATFORMS = ("yandex", "ozon", "wb")
PLATFORM_LABELS = {"yandex": "Yandex", "ozon": "Ozon", "wb": "Wildberries"}


class NewOrder(StatesGroup):
    phone = State()
    new_customer_name = State()
    platform = State()
    passport = State()
    item_name = State()
    item_qty = State()
    item_cost = State()
    item_more = State()


class Sold(StatesGroup):
    mode = State()
    total = State()
    item = State()


# ----------------------------------------------------------------------------
# Shared helpers
# ----------------------------------------------------------------------------
def _platform_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=PLATFORM_LABELS[p], callback_data=f"ord:platform:{p}"
                )
                for p in PLATFORMS
            ]
        ]
    )


async def _passport_kb() -> InlineKeyboardMarkup | None:
    passports = await list_passports(active_only=True)
    if not passports:
        return None
    rows = []
    for p in passports:
        remaining = await passport_remaining(p.id)
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{p.holder_name} · qoldi {fmt_uzs(remaining)}",
                    callback_data=f"ord:passport:{p.id}",
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _item_more_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="➕ Yana mahsulot", callback_data="ord:item:more"
                ),
                InlineKeyboardButton(
                    text="✅ Tugatish", callback_data="ord:item:done"
                ),
            ]
        ]
    )


def _items_summary(items: list[dict]) -> str:
    lines = []
    total = 0
    for i, it in enumerate(items, 1):
        line_sum = it["qty"] * it["unit_cost_uzs"]
        total += line_sum
        lines.append(
            f"{i}. {it['product_name']} × {it['qty']} = {fmt_uzs(line_sum)}"
        )
    lines.append(f"\n<b>Jami tan narx: {fmt_uzs(total)}</b>")
    return "\n".join(lines)


# ----------------------------------------------------------------------------
# /cancel — abort any active flow
# ----------------------------------------------------------------------------
@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    if await state.get_state() is None:
        await message.answer("Bekor qilinadigan amal yo'q.")
        return
    await state.clear()
    await message.answer("❌ Amal bekor qilindi.")


# ----------------------------------------------------------------------------
# /neworder
# ----------------------------------------------------------------------------
@router.message(Command("neworder"))
async def cmd_neworder(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(NewOrder.phone)
    await message.answer(
        "🆕 <b>Yangi buyurtma</b>\n"
        "Mijoz telefon raqamini yuboring (998XXXXXXXXX).\n"
        "Bekor qilish: /cancel"
    )


@router.message(NewOrder.phone, F.text, ~F.text.startswith("/"))
async def neworder_phone(message: Message, state: FSMContext) -> None:
    phone = normalize_phone(message.text)
    if not phone:
        await message.answer("❌ Raqam noto'g'ri. Masalan: 998901234567")
        return
    customer = await get_customer_by_phone(phone)
    if customer:
        await state.update_data(
            customer_id=customer.telegram_id,
            customer_name=customer.full_name or phone,
        )
        await message.answer(
            f"✅ Mijoz topildi: <b>{customer.full_name or phone}</b>"
        )
        await state.set_state(NewOrder.platform)
        await message.answer("🛒 Platformani tanlang:", reply_markup=_platform_kb())
    else:
        await state.update_data(phone=phone)
        await state.set_state(NewOrder.new_customer_name)
        await message.answer(
            "🔎 Mijoz topilmadi. Yangi mijoz ismini yozing:"
        )


@router.message(NewOrder.new_customer_name, F.text, ~F.text.startswith("/"))
async def neworder_new_customer(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    customer, _ = await find_or_create_for_order(
        phone=data["phone"], full_name=message.text.strip()
    )
    await state.update_data(
        customer_id=customer.telegram_id, customer_name=customer.full_name
    )
    await message.answer(f"✅ Mijoz yaratildi: <b>{customer.full_name}</b>")
    await state.set_state(NewOrder.platform)
    await message.answer("🛒 Platformani tanlang:", reply_markup=_platform_kb())


@router.callback_query(NewOrder.platform, F.data.startswith("ord:platform:"))
async def neworder_platform(callback: CallbackQuery, state: FSMContext) -> None:
    platform = callback.data.split(":")[-1]
    await state.update_data(platform=platform)
    await callback.answer()
    await callback.message.edit_text(
        f"🛒 Platforma: <b>{PLATFORM_LABELS.get(platform, platform)}</b>"
    )

    kb = await _passport_kb()
    if kb is None:
        await state.clear()
        await callback.message.answer(
            "⚠️ Hali passport yo'q. Avval /addpassport bilan qo'shing."
        )
        return
    await state.set_state(NewOrder.passport)
    await callback.message.answer("🛂 Passportni tanlang:", reply_markup=kb)


@router.callback_query(NewOrder.passport, F.data.startswith("ord:passport:"))
async def neworder_passport(callback: CallbackQuery, state: FSMContext) -> None:
    passport_id = int(callback.data.split(":")[-1])
    await state.update_data(passport_id=passport_id, items=[])
    await callback.answer()
    await callback.message.edit_text("🛂 Passport tanlandi.")
    await state.set_state(NewOrder.item_name)
    await callback.message.answer("📦 Mahsulot nomini yozing:")


@router.message(NewOrder.item_name, F.text, ~F.text.startswith("/"))
async def neworder_item_name(message: Message, state: FSMContext) -> None:
    await state.update_data(cur_name=message.text.strip())
    await state.set_state(NewOrder.item_qty)
    await message.answer("🔢 Nechta dona?")


@router.message(NewOrder.item_qty, F.text, ~F.text.startswith("/"))
async def neworder_item_qty(message: Message, state: FSMContext) -> None:
    qty = parse_qty(message.text)
    if qty is None:
        await message.answer("❌ Son noto'g'ri. Butun son kiriting:")
        return
    await state.update_data(cur_qty=qty)
    await state.set_state(NewOrder.item_cost)
    await message.answer("💵 1 dona tan narxi (so'm)?")


@router.message(NewOrder.item_cost, F.text, ~F.text.startswith("/"))
async def neworder_item_cost(message: Message, state: FSMContext) -> None:
    cost = parse_amount(message.text)
    if cost is None:
        await message.answer("❌ Summa noto'g'ri. Masalan: 150000")
        return
    data = await state.get_data()
    items = data.get("items", [])
    items.append(
        {
            "product_name": data["cur_name"],
            "qty": data["cur_qty"],
            "unit_cost_uzs": cost,
        }
    )
    await state.update_data(items=items)
    await state.set_state(NewOrder.item_more)
    await message.answer(
        "Qo'shildi ✅\n\n" + _items_summary(items),
        reply_markup=_item_more_kb(),
    )


@router.callback_query(NewOrder.item_more, F.data == "ord:item:more")
async def neworder_item_more(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.set_state(NewOrder.item_name)
    await callback.message.answer("📦 Keyingi mahsulot nomini yozing:")


@router.callback_query(NewOrder.item_more, F.data == "ord:item:done")
async def neworder_item_done(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    data = await state.get_data()
    items = data.get("items", [])
    if not items:
        await callback.message.answer("❌ Hech qanday mahsulot qo'shilmadi.")
        return

    total_cost = sum(it["qty"] * it["unit_cost_uzs"] for it in items)
    remaining_before = await passport_remaining(data["passport_id"])

    order = await create_order(
        customer_id=data["customer_id"],
        passport_id=data["passport_id"],
        platform=data["platform"],
        items=items,
    )
    await state.clear()

    warn = ""
    if total_cost > remaining_before:
        over = total_cost - remaining_before
        warn = (
            f"\n\n⚠️ <b>OGOHLANTIRISH:</b> passport limiti oshib ketdi!\n"
            f"Qolgan edi: {fmt_uzs(remaining_before)} · Oshdi: {fmt_uzs(over)}\n"
            f"(Buyurtma baribir saqlandi.)"
        )

    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        f"✅ <b>Buyurtma #{order.id}</b> saqlandi (status: ordered)\n"
        f"Mijoz: {data['customer_name']}\n"
        f"Platforma: {PLATFORM_LABELS.get(data['platform'], data['platform'])}\n\n"
        f"{_items_summary(items)}"
        f"{warn}\n\n"
        f"Sotilganda: <code>/sold {order.id}</code>"
    )


# ----------------------------------------------------------------------------
# /sold <order_id>
# ----------------------------------------------------------------------------
@router.message(Command("sold"))
async def cmd_sold(message: Message, command: CommandObject, state: FSMContext) -> None:
    if not command.args or not command.args.strip().isdigit():
        await message.answer("Foydalanish: <code>/sold &lt;order_id&gt;</code>")
        return
    order = await get_order(int(command.args.strip()))
    if order is None:
        await message.answer("❌ Buyurtma topilmadi.")
        return
    if order.status == "cancelled":
        await message.answer("❌ Bu buyurtma bekor qilingan.")
        return

    await state.clear()
    await state.update_data(order_id=order.id)
    await state.set_state(Sold.mode)
    note = " (qayta kiritilmoqda)" if order.status == "sold" else ""
    await message.answer(
        f"💰 <b>Buyurtma #{order.id}</b> sotuvi{note}\n"
        f"Tan narx: {fmt_uzs(order.total_cost_uzs)}\n\n"
        "Sotuv narxini qanday kiritamiz?",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="💵 Umumiy summa", callback_data="sold:total"
                    ),
                    InlineKeyboardButton(
                        text="📦 Har mahsulot", callback_data="sold:items"
                    ),
                ]
            ]
        ),
    )


@router.callback_query(Sold.mode, F.data == "sold:total")
async def sold_mode_total(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await callback.message.edit_text("💵 Umumiy sotuv summasi tanlandi.")
    await state.set_state(Sold.total)
    await callback.message.answer("Umumiy sotuv narxini yozing (so'm):")


@router.message(Sold.total, F.text, ~F.text.startswith("/"))
async def sold_total(message: Message, state: FSMContext) -> None:
    amount = parse_amount(message.text)
    if amount is None:
        await message.answer("❌ Summa noto'g'ri. Masalan: 300000")
        return
    data = await state.get_data()
    order = await mark_sold(data["order_id"], total_sale_uzs=amount)
    await state.clear()
    await _send_sold_summary(message, order)


@router.callback_query(Sold.mode, F.data == "sold:items")
async def sold_mode_items(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    data = await state.get_data()
    order = await get_order(data["order_id"])
    items = [
        {"id": it.id, "product_name": it.product_name, "qty": it.qty}
        for it in order.items
    ]
    await state.update_data(items=items, idx=0, item_sales={})
    await callback.message.edit_text("📦 Har mahsulot bo'yicha sotuv narxi.")
    first = items[0]
    await state.set_state(Sold.item)
    await callback.message.answer(
        f"«{first['product_name']}» (× {first['qty']}) — 1 dona sotuv narxi (so'm):"
    )


@router.message(Sold.item, F.text, ~F.text.startswith("/"))
async def sold_item(message: Message, state: FSMContext) -> None:
    amount = parse_amount(message.text)
    if amount is None:
        await message.answer("❌ Summa noto'g'ri. Qaytadan kiriting:")
        return
    data = await state.get_data()
    items = data["items"]
    idx = data["idx"]
    item_sales = data["item_sales"]
    item_sales[items[idx]["id"]] = amount
    idx += 1

    if idx < len(items):
        await state.update_data(idx=idx, item_sales=item_sales)
        nxt = items[idx]
        await message.answer(
            f"«{nxt['product_name']}» (× {nxt['qty']}) — 1 dona sotuv narxi (so'm):"
        )
        return

    order = await mark_sold(data["order_id"], item_sales=item_sales)
    await state.clear()
    await _send_sold_summary(message, order)


async def _send_sold_summary(message: Message, order) -> None:
    profit = (order.total_sale_uzs or 0) - order.total_cost_uzs
    sign = "📈" if profit >= 0 else "📉"
    await message.answer(
        f"✅ <b>Buyurtma #{order.id}</b> sotildi!\n"
        f"Sotuv: {fmt_uzs(order.total_sale_uzs)}\n"
        f"Tan narx: {fmt_uzs(order.total_cost_uzs)}\n"
        f"{sign} Foyda: <b>{fmt_uzs(profit)}</b>"
    )


# ----------------------------------------------------------------------------
# /cancelorder <order_id>
# ----------------------------------------------------------------------------
@router.message(Command("cancelorder"))
async def cmd_cancelorder(message: Message, command: CommandObject) -> None:
    if not command.args or not command.args.strip().isdigit():
        await message.answer("Foydalanish: <code>/cancelorder &lt;order_id&gt;</code>")
        return
    order = await get_order(int(command.args.strip()))
    if order is None:
        await message.answer("❌ Buyurtma topilmadi.")
        return
    if order.status == "cancelled":
        await message.answer("ℹ️ Bu buyurtma allaqachon bekor qilingan.")
        return
    await cancel_order(order.id)
    await message.answer(
        f"🚫 <b>Buyurtma #{order.id}</b> bekor qilindi.\n"
        f"Passport limiti avtomat tiklandi (limitga hisoblanmaydi)."
    )


# ----------------------------------------------------------------------------
# /pending  /myorders
# ----------------------------------------------------------------------------
@router.message(Command("pending", "myorders"))
async def cmd_pending(message: Message) -> None:
    orders = await pending_orders()
    if not orders:
        await message.answer("✅ Sotuv kutilayotgan buyurtma yo'q.")
        return
    lines = ["⏳ <b>Sotuv narxi kiritilmagan buyurtmalar:</b>\n"]
    for o in orders:
        name = o.customer.full_name if o.customer else "—"
        date = o.order_date.strftime("%d.%m.%Y") if o.order_date else "—"
        lines.append(
            f"#{o.id} · {name} · {PLATFORM_LABELS.get(o.platform, o.platform)} · "
            f"{fmt_uzs(o.total_cost_uzs)} · {date}\n"
            f"   → <code>/sold {o.id}</code>"
        )
    await message.answer("\n".join(lines))


# --- prompts when a button step receives plain text ---
@router.message(NewOrder.platform)
@router.message(NewOrder.passport)
async def neworder_use_buttons(message: Message) -> None:
    await message.answer("👆 Iltimos, yuqoridagi tugmalardan birini tanlang.")


@router.message(NewOrder.item_more)
async def neworder_item_more_buttons(message: Message) -> None:
    await message.answer("👆 «Yana mahsulot» yoki «Tugatish» tugmasini bosing.")
