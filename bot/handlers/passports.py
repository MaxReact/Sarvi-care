"""Admin passport commands: /passports, /addpassport, /limit, /setlimit."""
from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from config import settings
from services import (
    create_passport,
    get_passport,
    list_passports,
    passport_remaining,
    passport_used,
    set_limit,
)

from ..filters import IsAdmin
from ..utils import fmt_uzs, parse_amount

router = Router()
router.message.filter(IsAdmin())


class AddPassport(StatesGroup):
    holder_name = State()
    passport_number = State()
    limit = State()


@router.message(Command("passports"))
async def cmd_passports(message: Message) -> None:
    passports = await list_passports(active_only=False)
    if not passports:
        await message.answer(
            "📭 Hali passport qo'shilmagan. /addpassport bilan qo'shing."
        )
        return
    lines = ["📒 <b>Passportlar</b>:"]
    for p in passports:
        used = await passport_used(p.id)
        remaining = p.limit_uzs - used
        flag = "" if p.is_active else " ⛔️"
        lines.append(
            f"\n#{p.id} · {p.holder_name} ({p.passport_number}){flag}\n"
            f"   Limit: {fmt_uzs(p.limit_uzs)}\n"
            f"   Ishlatilgan: {fmt_uzs(used)}\n"
            f"   Qolgan: {fmt_uzs(remaining)}"
        )
    await message.answer("\n".join(lines))


@router.message(Command("limit"))
async def cmd_limit(message: Message, command: CommandObject) -> None:
    if not command.args:
        await message.answer(
            "Foydalanish: <code>/limit &lt;passport_id yoki raqam&gt;</code>"
        )
        return
    passport = await get_passport(command.args.strip())
    if passport is None:
        await message.answer("❌ Passport topilmadi.")
        return
    used = await passport_used(passport.id)
    remaining = passport.limit_uzs - used
    mode = (
        "kalendar oy" if settings.limit_mode == "calendar_month" else "oxirgi 30 kun"
    )
    await message.answer(
        f"📊 <b>{passport.holder_name}</b> ({passport.passport_number})\n"
        f"Rejim: {mode}\n"
        f"Limit: {fmt_uzs(passport.limit_uzs)}\n"
        f"Ishlatilgan: {fmt_uzs(used)}\n"
        f"Qolgan: <b>{fmt_uzs(remaining)}</b>"
    )


@router.message(Command("setlimit"))
async def cmd_setlimit(message: Message, command: CommandObject) -> None:
    parts = (command.args or "").split()
    if len(parts) < 2 or not parts[0].isdigit():
        await message.answer(
            "Foydalanish: <code>/setlimit &lt;passport_id&gt; &lt;summa&gt;</code>"
        )
        return
    amount = parse_amount(parts[1])
    if amount is None:
        await message.answer("❌ Summa noto'g'ri.")
        return
    passport = await set_limit(int(parts[0]), amount)
    if passport is None:
        await message.answer("❌ Passport topilmadi.")
        return
    await message.answer(
        f"✅ #{passport.id} {passport.holder_name} limiti: {fmt_uzs(passport.limit_uzs)}"
    )


# --- /addpassport guided flow ---
@router.message(Command("addpassport"))
async def cmd_addpassport(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(AddPassport.holder_name)
    await message.answer("👤 Passport egasining ism-familiyasi:")


@router.message(AddPassport.holder_name)
async def addpassport_name(message: Message, state: FSMContext) -> None:
    await state.update_data(holder_name=message.text.strip())
    await state.set_state(AddPassport.passport_number)
    await message.answer("🔢 Passport raqami (masalan AA1234567):")


@router.message(AddPassport.passport_number)
async def addpassport_number(message: Message, state: FSMContext) -> None:
    await state.update_data(passport_number=message.text.strip())
    await state.set_state(AddPassport.limit)
    await message.answer(
        "💳 Oylik limit (so'm). Standart uchun «-» yuboring:\n"
        f"(standart: {fmt_uzs(settings.default_passport_limit_uzs)})"
    )


@router.message(AddPassport.limit)
async def addpassport_limit(message: Message, state: FSMContext) -> None:
    text = message.text.strip()
    limit = None if text in ("-", "—") else parse_amount(text)
    if text not in ("-", "—") and limit is None:
        await message.answer("❌ Summa noto'g'ri. Qaytadan kiriting yoki «-»:")
        return
    data = await state.get_data()
    passport = await create_passport(
        holder_name=data["holder_name"],
        passport_number=data["passport_number"],
        limit_uzs=limit,
    )
    await state.clear()
    await message.answer(
        f"✅ Passport qo'shildi: #{passport.id} {passport.holder_name} "
        f"({passport.passport_number})\nLimit: {fmt_uzs(passport.limit_uzs)}"
    )
