"""Admin post + broadcast commands: /newpost, /posts, /broadcast."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from config import settings
from services import (
    SEGMENT_LABELS,
    create_post,
    get_post,
    list_posts,
    resolve_recipients,
)

from ..broadcast import run_broadcast
from ..filters import IsAdmin

router = Router()
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

LANG_LABELS = {"uz": "🇺🇿 O'zbek", "ru": "🇷🇺 Rus", "both": "🌐 Ikkalasi"}


class NewPost(StatesGroup):
    media = State()
    buy_choice = State()
    buy_text = State()
    language = State()


class Broadcast(StatesGroup):
    pick_post = State()
    pick_segment = State()


# ----------------------------------------------------------------------------
# /newpost
# ----------------------------------------------------------------------------
@router.message(Command("newpost"))
async def cmd_newpost(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(NewPost.media)
    await message.answer(
        "🆕 <b>Yangi post</b>\n"
        "Kontentni yuboring: rasm / ovoz / video / yumaloq video yoki matn.\n"
        "(Rasm/video bilan birga izoh matni ham yuborishingiz mumkin.)\n"
        "Bekor qilish: /cancel"
    )


async def _ask_buy_button(message: Message, state: FSMContext) -> None:
    await state.set_state(NewPost.buy_choice)
    await message.answer(
        "🛍 «Buyurtma qilmoqchiman» tugmasi kerakmi?",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="✅ Ha", callback_data="post:buy:yes"),
                    InlineKeyboardButton(text="❌ Yo'q", callback_data="post:buy:no"),
                ]
            ]
        ),
    )


@router.message(NewPost.media, F.photo)
async def newpost_photo(message: Message, state: FSMContext) -> None:
    await state.update_data(
        media_type="photo", file_id=message.photo[-1].file_id, text=message.caption
    )
    await _ask_buy_button(message, state)


@router.message(NewPost.media, F.voice)
async def newpost_voice(message: Message, state: FSMContext) -> None:
    await state.update_data(
        media_type="voice", file_id=message.voice.file_id, text=message.caption
    )
    await _ask_buy_button(message, state)


@router.message(NewPost.media, F.video)
async def newpost_video(message: Message, state: FSMContext) -> None:
    await state.update_data(
        media_type="video", file_id=message.video.file_id, text=message.caption
    )
    await _ask_buy_button(message, state)


@router.message(NewPost.media, F.video_note)
async def newpost_video_note(message: Message, state: FSMContext) -> None:
    await state.update_data(
        media_type="video_note", file_id=message.video_note.file_id, text=None
    )
    await _ask_buy_button(message, state)


@router.message(NewPost.media, F.text, ~F.text.startswith("/"))
async def newpost_text(message: Message, state: FSMContext) -> None:
    await state.update_data(media_type="text", file_id=None, text=message.text)
    await _ask_buy_button(message, state)


@router.message(NewPost.media)
async def newpost_media_invalid(message: Message) -> None:
    await message.answer("❌ Iltimos, rasm / ovoz / video / matn yuboring.")


async def _ask_language(message: Message, state: FSMContext) -> None:
    await state.set_state(NewPost.language)
    await message.answer(
        "🌐 Post tili:",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=LANG_LABELS["uz"], callback_data="post:lang:uz"
                    ),
                    InlineKeyboardButton(
                        text=LANG_LABELS["ru"], callback_data="post:lang:ru"
                    ),
                    InlineKeyboardButton(
                        text=LANG_LABELS["both"], callback_data="post:lang:both"
                    ),
                ]
            ]
        ),
    )


@router.callback_query(NewPost.buy_choice, F.data == "post:buy:yes")
async def newpost_buy_yes(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.update_data(has_buy_button=True)
    await state.set_state(NewPost.buy_text)
    await callback.message.edit_text(
        "✏️ Tugma matnini yozing (standart uchun «-»):"
    )


@router.callback_query(NewPost.buy_choice, F.data == "post:buy:no")
async def newpost_buy_no(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.update_data(has_buy_button=False, buy_button_text=None)
    await callback.message.edit_text("🛍 Tugmasiz post.")
    await _ask_language(callback.message, state)


@router.message(NewPost.buy_text, F.text)
async def newpost_buy_text(message: Message, state: FSMContext) -> None:
    text = message.text.strip()
    await state.update_data(buy_button_text=None if text in ("-", "—") else text)
    await _ask_language(message, state)


@router.callback_query(NewPost.language, F.data.startswith("post:lang:"))
async def newpost_language(callback: CallbackQuery, state: FSMContext) -> None:
    language = callback.data.split(":")[-1]
    data = await state.get_data()
    post = await create_post(
        media_type=data["media_type"],
        file_id=data.get("file_id"),
        text=data.get("text"),
        has_buy_button=data.get("has_buy_button", False),
        buy_button_text=data.get("buy_button_text"),
        language=language,
        created_by=callback.from_user.id,
    )
    await state.clear()
    await callback.answer()
    btn_state = "bor" if post.has_buy_button else "yo'q"
    await callback.message.edit_text(
        f"✅ Post saqlandi: <b>#{post.id}</b>\n"
        f"Tur: {post.media_type} · Til: {LANG_LABELS.get(language, language)} · "
        f"Tugma: {btn_state}\n\n"
        f"Rassilka qilish: /broadcast"
    )


# ----------------------------------------------------------------------------
# /posts
# ----------------------------------------------------------------------------
@router.message(Command("posts"))
async def cmd_posts(message: Message) -> None:
    posts = await list_posts()
    if not posts:
        await message.answer("📭 Hali post yo'q. /newpost bilan yarating.")
        return
    lines = ["📰 <b>Postlar</b>:"]
    for p in posts:
        preview = (p.text or "")[:40].replace("\n", " ")
        btn = " 🛍" if p.has_buy_button else ""
        lines.append(
            f"#{p.id} · {p.media_type} · {LANG_LABELS.get(p.language, p.language)}"
            f"{btn} · {preview}"
        )
    await message.answer("\n".join(lines))


# ----------------------------------------------------------------------------
# /broadcast
# ----------------------------------------------------------------------------
@router.message(Command("broadcast"))
async def cmd_broadcast(message: Message, state: FSMContext) -> None:
    posts = await list_posts()
    if not posts:
        await message.answer("📭 Hali post yo'q. Avval /newpost bilan yarating.")
        return
    await state.clear()
    rows = [
        [
            InlineKeyboardButton(
                text=f"#{p.id} · {p.media_type} · {(p.text or '')[:20]}",
                callback_data=f"bc:post:{p.id}",
            )
        ]
        for p in posts
    ]
    await state.set_state(Broadcast.pick_post)
    await message.answer(
        "📣 Qaysi postni yuboramiz?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@router.callback_query(Broadcast.pick_post, F.data.startswith("bc:post:"))
async def broadcast_pick_post(callback: CallbackQuery, state: FSMContext) -> None:
    post_id = int(callback.data.split(":")[-1])
    await state.update_data(post_id=post_id)
    await callback.answer()
    rows = [
        [InlineKeyboardButton(text=label, callback_data=f"bc:seg:{seg}")]
        for seg, label in SEGMENT_LABELS.items()
    ]
    await state.set_state(Broadcast.pick_segment)
    await callback.message.edit_text(
        f"📣 Post #{post_id}. Segmentni tanlang:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@router.callback_query(Broadcast.pick_segment, F.data.startswith("bc:seg:"))
async def broadcast_pick_segment(callback: CallbackQuery, state: FSMContext) -> None:
    segment = callback.data.split(":")[-1]
    data = await state.get_data()
    post = await get_post(data["post_id"])
    await state.clear()
    await callback.answer()

    if post is None:
        await callback.message.edit_text("❌ Post topilmadi.")
        return

    recipients = await resolve_recipients(segment, post.language)
    await callback.message.edit_text(
        f"📤 Rassilka boshlandi… ({SEGMENT_LABELS.get(segment, segment)}, "
        f"{len(recipients)} mijoz)"
    )
    result = await run_broadcast(callback.message.bot, post, segment)
    await callback.message.answer(
        f"✅ <b>Rassilka tugadi</b> (post #{post.id})\n"
        f"Segment: {SEGMENT_LABELS.get(segment, segment)}\n"
        f"Yuborildi: {result.sent} · Xato: {result.failed} · "
        f"Jami: {result.total}"
    )
