"""Admin panel: add, edit and delete events. Only works for ADMIN_ID from .env.

Everyone else gets no admin button, and the bot treats the admin buttons as
ordinary unknown text for them, so the panel is invisible.
"""
from datetime import datetime

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, ReplyKeyboardMarkup

import config
import db
import keyboards as kb
import notifications

router = Router()

# Every handler in this file is skipped unless the sender is the admin.
router.message.filter(lambda message: config.is_admin(message.from_user.id if message.from_user else None))


class AddEvent(StatesGroup):
    title = State()
    description = State()
    starts_at = State()
    place = State()
    spots = State()


class EditEvent(StatesGroup):
    value = State()


class DeleteEvent(StatesGroup):
    confirm = State()


ADD_ORDER = ["title", "description", "starts_at", "place", "spots"]

LABELS = {
    "title": "Title",
    "description": "Description",
    "starts_at": "Date and time",
    "place": "Place",
    "spots": "Spots",
}

PROMPTS = {
    "title": "Type the event title (max 60 characters).",
    "description": "Type a short description (max 200 characters).",
    "starts_at": "Type the date and time like this:\n2027-02-05 15:30\n(it must be in the future)",
    "place": "Type the place (max 60 characters).",
    "spots": "Type the number of spots (a number from 1 to 500).",
}

DUPLICATE_MESSAGE = "There is already an event with this title at that exact time. Please choose another."

FIELD_BY_BUTTON = {label: field for field, label in kb.EDIT_BUTTONS.items()}


def pretty_time(starts_at: str) -> str:
    return datetime.strptime(starts_at, "%Y-%m-%d %H:%M").strftime("%a %d %b %Y, %H:%M")


def check_value(field: str, text: str) -> tuple[object, str | None]:
    """Check what the admin typed. Returns (clean value, error message or None)."""
    text = text.strip()
    if field in ("title", "place", "description"):
        limit = 200 if field == "description" else 60
        if not text:
            return None, "That can't be empty."
        if len(text) > limit:
            return None, f"That's a bit long ({len(text)} characters). The limit is {limit}."
        return text, None
    if field == "starts_at":
        try:
            when = datetime.strptime(text, "%Y-%m-%d %H:%M")
        except ValueError:
            return None, "I couldn't read that date. Use this format: 2027-02-05 15:30"
        if when <= datetime.now():
            return None, "That time is in the past. Please type a future date."
        return when.strftime("%Y-%m-%d %H:%M"), None
    if field == "spots":
        if not text.isdigit() or not 1 <= int(text) <= 500:
            return None, "Please type a whole number from 1 to 500."
        return int(text), None
    return None, "Unknown field."


# ---------- Screens (each returns text + keyboard) ----------

def panel_screen() -> tuple[str, ReplyKeyboardMarkup]:
    return "🛠 Admin panel", kb.admin_panel_kb()


def list_screen() -> tuple[str, ReplyKeyboardMarkup]:
    events = db.get_admin_events()  # upcoming + the last 14 days, max 40 (keyboard size limit)
    text = (
        "📋 Events (⏰ = already started; older than 14 days are hidden).\nTap one to manage it."
        if events else "📋 There are no events yet."
    )
    return text, kb.admin_list_kb(events)


def event_screen(event_id: int) -> tuple[str, ReplyKeyboardMarkup]:
    e = db.get_event(event_id)
    if e is None:
        return "That event no longer exists.", kb.admin_list_kb(db.get_admin_events())
    text = (
        f"🛠 {e['title']}\n{e['description']}\n\n"
        f"🗓 {pretty_time(e['starts_at'])}\n📍 {e['place']}\n"
        f"🪑 {e['taken']} of {e['spots']} spots taken"
    )
    return text, kb.admin_event_kb()


async def open_event(message: Message, state: FSMContext, event_id: int, note: str | None = None) -> None:
    """Show the admin screen for one event and remember it as the open one."""
    await state.clear()
    await state.update_data(admin_event_id=event_id)
    text, markup = event_screen(event_id)
    await message.answer(f"{note}\n\n{text}" if note else text, reply_markup=markup)


async def need_open_event(message: Message, state: FSMContext) -> int | None:
    """Return the open event's id, or send the list and return None."""
    event_id = (await state.get_data()).get("admin_event_id")
    if event_id is None:
        text, markup = list_screen()
        await message.answer("Please open an event first.\n\n" + text, reply_markup=markup)
    return event_id


# ---------- Panel, list, cancel ----------

@router.message(Command("admin"))
@router.message(F.text.in_({kb.BTN_ADMIN, kb.BTN_PANEL, kb.BTN_CANCEL}))
async def admin_home(message: Message, state: FSMContext) -> None:
    await state.clear()
    text, markup = panel_screen()
    await message.answer(text, reply_markup=markup)


@router.message(F.text.in_({kb.BTN_MANAGE, kb.BTN_BACK_LIST}))
async def admin_list(message: Message, state: FSMContext) -> None:
    await state.clear()
    text, markup = list_screen()
    await message.answer(text, reply_markup=markup)


# ---------- Add an event (asks 5 questions, one by one) ----------

@router.message(F.text == kb.BTN_ADD)
async def add_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(AddEvent.title)
    await message.answer(f"➕ New event (step 1 of 5)\n\n{PROMPTS['title']}", reply_markup=kb.cancel_kb())


# ---------- Edit one field of the open event ----------

@router.message(F.text.in_(set(FIELD_BY_BUTTON)))
async def edit_start(message: Message, state: FSMContext) -> None:
    event_id = await need_open_event(message, state)
    if event_id is None:
        return
    event = db.get_event(event_id)
    if event is None:
        await state.clear()
        text, markup = list_screen()
        await message.answer("That event no longer exists.\n\n" + text, reply_markup=markup)
        return
    field = FIELD_BY_BUTTON[message.text]
    await state.set_state(EditEvent.value)
    await state.update_data(field=field)
    current = pretty_time(event["starts_at"]) if field == "starts_at" else event[field]
    await message.answer(
        f"✏️ Edit {LABELS[field].lower()}\nCurrent: {current}\n\n{PROMPTS[field]}",
        reply_markup=kb.cancel_kb(),
    )


# ---------- Delete the open event (asks "are you sure?") ----------

@router.message(F.text == kb.BTN_DELETE)
async def delete_ask(message: Message, state: FSMContext) -> None:
    event_id = await need_open_event(message, state)
    if event_id is None:
        return
    event = db.get_event(event_id)
    if event is None:
        await state.clear()
        text, markup = list_screen()
        await message.answer("That event no longer exists.\n\n" + text, reply_markup=markup)
        return
    await state.set_state(DeleteEvent.confirm)
    upcoming = event["starts_at"] >= datetime.now().strftime("%Y-%m-%d %H:%M")
    consequence = (
        f"{event['taken']} sign up(s) will be removed and those people will get a cancellation message."
        if upcoming else f"{event['taken']} sign up(s) will be removed. (It already started, so nobody is messaged.)"
    )
    await message.answer(
        f"🗑 Delete \"{event['title']}\"?\n{consequence}\nThis cannot be undone.",
        reply_markup=kb.confirm_delete_kb(),
    )


# "Yes" only works while the confirm question is open, so a stale button can't delete anything.
@router.message(StateFilter(DeleteEvent.confirm), F.text == kb.BTN_YES)
async def delete_yes(message: Message, state: FSMContext) -> None:
    event_id = (await state.get_data()).get("admin_event_id")
    event = db.get_event(event_id) if event_id is not None else None
    # Collect who to tell BEFORE deleting (deleting removes the sign ups).
    user_ids = db.get_signup_user_ids(event_id) if event else []
    deleted = event is not None and db.delete_event(event_id)
    await state.clear()
    note = "✅ Event deleted." if deleted else "It was already deleted."
    if deleted and user_ids and event["starts_at"] >= datetime.now().strftime("%Y-%m-%d %H:%M"):
        told = await notifications.notify_cancelled(message.bot, event, user_ids)
        note += f" Cancellation message sent to {told} of {len(user_ids)} people."
    text, markup = list_screen()
    await message.answer(note + "\n\n" + text, reply_markup=markup)


@router.message(StateFilter(DeleteEvent.confirm), F.text == kb.BTN_NO)
async def delete_no(message: Message, state: FSMContext) -> None:
    event_id = (await state.get_data()).get("admin_event_id")
    await open_event(message, state, event_id, "Okay, nothing was deleted.")


# ---------- Typed answers (registered after the buttons above) ----------

@router.message(StateFilter(AddEvent), F.text, ~F.text.startswith("/"), ~F.text.in_(kb.FIXED_BUTTONS))
async def add_answer(message: Message, state: FSMContext) -> None:
    field = (await state.get_state()).split(":")[1]  # e.g. "AddEvent:title" -> "title"
    value, error = check_value(field, message.text)
    if not error and field == "starts_at" and db.event_exists((await state.get_data())["title"], value):
        error = DUPLICATE_MESSAGE
    if error:
        await message.answer(f"⚠️ {error}\n\n{PROMPTS[field]}", reply_markup=kb.cancel_kb())
        return
    await state.update_data({field: value})
    step = ADD_ORDER.index(field) + 1
    if step < len(ADD_ORDER):
        next_field = ADD_ORDER[step]
        await state.set_state(getattr(AddEvent, next_field))
        await message.answer(
            f"➕ New event (step {step + 1} of 5)\n\n{PROMPTS[next_field]}",
            reply_markup=kb.cancel_kb(),
        )
        return
    data = await state.get_data()
    event_id = db.add_event(data["title"], data["description"], data["starts_at"], data["place"], data["spots"])
    await open_event(message, state, event_id, "✅ Event added!")


@router.message(StateFilter(EditEvent.value), F.text, ~F.text.startswith("/"), ~F.text.in_(kb.FIXED_BUTTONS))
async def edit_answer(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    field, event_id = data["field"], data["admin_event_id"]
    value, error = check_value(field, message.text)
    if not error and field in ("title", "starts_at"):
        event = db.get_event(event_id)
        if event is not None:
            new_title = value if field == "title" else event["title"]
            new_start = value if field == "starts_at" else event["starts_at"]
            if db.event_exists(new_title, new_start, exclude_id=event_id):
                error = DUPLICATE_MESSAGE
    if not error:
        try:
            if not db.update_event(event_id, field, value):
                error = "That event no longer exists."
        except ValueError as problem:  # e.g. fewer spots than people signed up
            error = str(problem)
    if error:
        await message.answer(f"⚠️ {error}\n\n{PROMPTS[field]}", reply_markup=kb.cancel_kb())
        return
    await open_event(message, state, event_id, "✅ Saved!")


# ---------- Open an event from the list (its button is the event's label) ----------

def _list_button_event(message: Message):
    """The event whose list button was tapped, or None if the text is not one."""
    for e in db.get_admin_events():
        if kb.admin_label(e) == message.text:
            return e
    return None


@router.message(F.text, lambda message: _list_button_event(message) is not None)
async def open_from_list(message: Message, state: FSMContext) -> None:
    await open_event(message, state, _list_button_event(message)["id"])
