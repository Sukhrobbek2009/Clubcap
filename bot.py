"""Club Captain: events, Join / Leave with a place limit, My sign ups, admin panel.
All buttons are reply keyboards (the buttons at the bottom of the chat)."""
import asyncio
import logging
import sqlite3
from datetime import datetime

from aiogram import BaseMiddleware, Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import ErrorEvent, Message, ReplyKeyboardMarkup

import admin
import assistant
import config
import db
import keyboards as kb
import notifications

BOT_TOKEN = config.BOT_TOKEN  # read from .env by config.py

class PrivateChatsOnly(BaseMiddleware):
    """Ignore everything that is not a normal private chat with a real sender.
    (Group chats, channel posts and anonymous senders have no usable user id.)"""

    async def __call__(self, handler, event, data):
        if event.chat.type != "private" or event.from_user is None:
            return None
        return await handler(event, data)


dp = Dispatcher()
dp.message.outer_middleware(PrivateChatsOnly())
router = Router()  # member features
# Order matters: the admin router goes first so its typed answers are not swallowed
# by the member "fallback" handler at the end of this file.
dp.include_router(admin.router)
dp.include_router(router)

MENU_TEXT = (
    "🦉 Hi, I'm Club Captain!\n"
    "I help with Circuit & Sky Club events.\n\n"
    "What would you like to do?"
)

JOIN_MESSAGES = {
    "joined": "🎉 You're in! See you there.",
    "already": "You're already on the list 😊 Nothing more to do!",
    "full": "😕 Sorry, this event is full. Check back later, because someone may leave.",
    "started": "⏰ This event has already started, so it's too late to join.",
    "missing": "Hmm, I can't find that event. It may have been removed.",
}

OOPS_MESSAGE = (
    "😕 Oops, something went wrong on my side. Please try again in a moment. "
    "If it keeps happening, tell a club leader."
)


def pretty_time(event: sqlite3.Row) -> str:
    return datetime.strptime(event["starts_at"], "%Y-%m-%d %H:%M").strftime("%a %d %b, %H:%M")


def spots_left(event: sqlite3.Row) -> int:
    return event["spots"] - event["taken"]


# ---------- Screens (each returns text + keyboard) ----------

MAX_SHOWN = 8  # Telegram messages and keyboards have size limits, so lists stay short


def events_screen() -> tuple[str, ReplyKeyboardMarkup]:
    events = db.get_upcoming_events(limit=MAX_SHOWN + 1)
    if not events:
        return "📅 No upcoming events yet. Check back soon!", kb.events_kb([])
    more = len(events) > MAX_SHOWN
    events = events[:MAX_SHOWN]
    header = "📅 Upcoming events (tap one below to open it)"
    if more:
        header += f"\nShowing the next {MAX_SHOWN}."
    lines = [header + "\n"]
    for e in events:
        lines.append(
            f"• {e['title']}\n  {e['description']}\n"
            f"  🗓 {pretty_time(e)}  📍 {e['place']}  🪑 {spots_left(e)} of {e['spots']} spots left\n"
        )
    return "\n".join(lines), kb.events_kb(events)


def event_screen(event_id: int, user_id: int) -> tuple[str, ReplyKeyboardMarkup]:
    e = db.get_event(event_id)
    if e is None:
        return "Hmm, I can't find that event. It may have been removed.", kb.events_kb(db.get_upcoming_events())
    joined = db.is_signed_up(event_id, user_id)
    started = e["starts_at"] < datetime.now().strftime("%Y-%m-%d %H:%M")
    full = spots_left(e) <= 0
    text = (
        f"{e['title']}\n{e['description']}\n\n"
        f"🗓 {pretty_time(e)}\n📍 {e['place']}\n"
        f"🪑 {spots_left(e)} of {e['spots']} spots left"
    )
    if joined:
        text += "\n\n✅ You are signed up."
    elif started:
        text += "\n\n⏰ This event has already started."
    elif full:
        text += "\n\n😕 This event is full."
    return text, kb.event_kb(joined=joined, can_join=not started and not full)


def mine_screen(user_id: int) -> tuple[str, ReplyKeyboardMarkup]:
    events = db.get_user_signups(user_id, limit=MAX_SHOWN + 1)
    if not events:
        return "🙋 You haven't signed up for anything yet.\nTap 📅 Events to find something fun!", kb.mine_kb([])
    more = len(events) > MAX_SHOWN
    events = events[:MAX_SHOWN]
    header = "🙋 My sign ups (tap a button to leave)"
    if more:
        header += f"\nShowing your next {MAX_SHOWN}."
    lines = [header + "\n"]
    for e in events:
        lines.append(f"• {e['title']}\n  🗓 {pretty_time(e)}  📍 {e['place']}\n")
    return "\n".join(lines), kb.mine_kb(events)


# ---------- Menu and lists ----------

@router.message(CommandStart())
@router.message(Command("menu"))
@router.message(F.text == kb.BTN_MENU)
async def show_menu(message: Message, state: FSMContext) -> None:
    await state.clear()  # forget any half-finished action
    await message.answer(MENU_TEXT, reply_markup=kb.main_menu(message.from_user.id))


@router.message(Command("events"))
@router.message(F.text.in_({kb.BTN_EVENTS, kb.BTN_BACK_EVENTS}))
async def show_events(message: Message, state: FSMContext) -> None:
    await state.clear()
    text, markup = events_screen()
    await message.answer(text, reply_markup=markup)


@router.message(Command("mine"))
@router.message(F.text == kb.BTN_MINE)
async def show_mine(message: Message, state: FSMContext) -> None:
    await state.clear()
    text, markup = mine_screen(message.from_user.id)
    await message.answer(text, reply_markup=markup)


# ---------- Ask a question (answers come only from the club rules) ----------

class AskState(StatesGroup):
    waiting = State()  # the member is in "ask" mode: every text they send is a question


ASK_INTRO = (
    "❓ Ask me about the club rules!\n\n"
    "I answer only from the rules. If the answer isn't there, I'll say so.\n"
    f"Type your question (up to {assistant.MAX_QUESTION_CHARS} characters).\n\n"
    "🔒 Your question is sent to Google's Gemini to get an answer, "
    "so please don't include personal details."
)


@router.message(F.text == kb.BTN_ASK)
async def ask_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    if not assistant.is_configured():
        note = "❓ Ask a question isn't available yet. The club leaders are still setting it up."
        if config.is_admin(message.from_user.id):  # only the admin sees how to fix it
            note += "\n\n(Admin: add GEMINI_API_KEY and GEMINI_MODEL to .env and restart the bot.)"
        await message.answer(note, reply_markup=kb.main_menu(message.from_user.id))
        return
    await state.set_state(AskState.waiting)
    await message.answer(ASK_INTRO, reply_markup=kb.ask_kb())


@router.message(StateFilter(AskState.waiting), F.text, ~F.text.startswith("/"), ~F.text.in_(kb.FIXED_BUTTONS))
async def ask_answer(message: Message) -> None:
    question = message.text.strip()
    if len(question) > assistant.MAX_QUESTION_CHARS:
        await message.answer(
            f"✂️ That's too long ({len(question)} characters). "
            f"Could you shorten it to {assistant.MAX_QUESTION_CHARS} or fewer?",
            reply_markup=kb.ask_kb())
        return
    wait_message = assistant.rate_limit_message(message.from_user.id)
    if wait_message:
        await message.answer(wait_message, reply_markup=kb.ask_kb())
        return
    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        answer = await assistant.ask(question)
    except assistant.AssistantError:
        answer = "😕 Oops, I couldn't get an answer right now. Please try again in a minute."
    await message.answer(answer, reply_markup=kb.ask_kb())


# ---------- Join and Leave (on an opened event) ----------

async def show_current_event(message: Message, state: FSMContext, note: str | None = None) -> None:
    event_id = (await state.get_data()).get("event_id")
    if event_id is None:  # e.g. the bot was restarted since the event was opened
        text, markup = events_screen()
        await message.answer("Please open an event first. Tap one below 😊\n\n" + text, reply_markup=markup)
        return
    text, markup = event_screen(event_id, message.from_user.id)
    await message.answer(f"{note}\n\n{text}" if note else text, reply_markup=markup)


@router.message(F.text == kb.BTN_JOIN)
async def join_button(message: Message, state: FSMContext) -> None:
    event_id = (await state.get_data()).get("event_id")
    if event_id is None:
        await show_current_event(message, state)
        return
    result = db.join_event(event_id, message.from_user.id)
    await show_current_event(message, state, JOIN_MESSAGES[result])


@router.message(F.text == kb.BTN_LEAVE)
async def leave_button(message: Message, state: FSMContext) -> None:
    event_id = (await state.get_data()).get("event_id")
    if event_id is None:
        await show_current_event(message, state)
        return
    left = db.leave_event(event_id, message.from_user.id)
    await show_current_event(
        message, state,
        "Done! You left the event. You can join again any time if there's room." if left
        else "You weren't signed up for this one, so nothing changed.",
    )


# ---------- Leave from "My sign ups" ----------

@router.message(F.text.startswith(kb.LEAVE_PREFIX))
async def leave_from_mine(message: Message) -> None:
    user_id = message.from_user.id
    note = "Hmm, I couldn't find that sign up. Here's your current list."
    for e in db.get_user_signups(user_id):
        if kb.LEAVE_PREFIX + kb.user_label(e) == message.text:
            db.leave_event(e["id"], user_id)
            note = f"Done! You left {e['title']}. Thanks for letting us know 👍"
            break
    text, markup = mine_screen(user_id)
    await message.answer(f"{note}\n\n{text}", reply_markup=markup)


# ---------- Everything else: open an event, or explain ----------

@router.message(F.text)
async def other_text(message: Message, state: FSMContext) -> None:
    for e in db.get_upcoming_events():
        if kb.user_label(e) == message.text:  # the text is an event button
            await state.clear()
            await state.update_data(event_id=e["id"])  # remember which event is open
            text, markup = event_screen(e["id"], message.from_user.id)
            await message.answer(text, reply_markup=markup)
            return
    await message.answer(
        "Hmm, I didn't understand that 🤔 Please tap one of the buttons below.",
        reply_markup=kb.main_menu(message.from_user.id),
    )


@router.message()
async def other_content(message: Message) -> None:
    """Photos, stickers, voice messages... The keyboard is left as it is."""
    await message.answer("I only understand text 😊 Please type a message or tap a button.")


@dp.errors()
async def on_error(event: ErrorEvent) -> bool:
    """Safety net: if anything unexpected breaks, log it and say sorry kindly."""
    logging.error("Unexpected error while handling an update", exc_info=event.exception)
    message = event.update.message
    if message is not None:
        try:
            await message.answer(OOPS_MESSAGE)
        except Exception:  # even the apology can fail (for example, no internet)
            pass
    return True  # we handled it, so the bot keeps running


async def main() -> None:
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN is missing. Copy .env.example to .env and add your token.")
    logging.basicConfig(level=logging.INFO)
    db.init_db()
    bot = Bot(token=BOT_TOKEN)
    reminders = asyncio.create_task(notifications.reminder_loop(bot))  # runs beside the bot
    try:
        await dp.start_polling(bot)
    finally:
        reminders.cancel()


if __name__ == "__main__":
    asyncio.run(main())
