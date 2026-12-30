"""All reply keyboards (the buttons at the bottom of the chat) and their labels.

A reply keyboard button just sends its own text as a message, so the bot
recognises a button by comparing the message text with the label here.
"""
import sqlite3
from datetime import datetime

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

import config

# ---------- Button labels ----------
BTN_EVENTS = "📅 Events"
BTN_MINE = "🙋 My sign ups"
BTN_ASK = "❓ Ask a question"
BTN_ADMIN = "🛠 Admin"
BTN_MENU = "🏠 Main menu"
BTN_BACK_EVENTS = "⬅️ Back to events"
BTN_JOIN = "✅ Join"
BTN_LEAVE = "❌ Leave"
LEAVE_PREFIX = "❌ Leave: "  # buttons in "My sign ups": "❌ Leave: <event label>"

# Admin buttons
BTN_ADD = "➕ Add event"
BTN_MANAGE = "📋 Manage events"
BTN_PANEL = "⬅️ Admin panel"
BTN_BACK_LIST = "⬅️ Back to list"
BTN_CANCEL = "✖ Cancel"
BTN_DELETE = "🗑 Delete event"
BTN_YES = "Yes, delete"
BTN_NO = "No, keep it"
EDIT_BUTTONS = {
    "title": "✏️ Title",
    "description": "✏️ Description",
    "starts_at": "✏️ Date/time",
    "place": "✏️ Place",
    "spots": "✏️ Spots",
}

# Every fixed label. While the admin types an answer, these are NOT treated as answers.
FIXED_BUTTONS = {
    BTN_EVENTS, BTN_MINE, BTN_ASK, BTN_ADMIN, BTN_MENU, BTN_BACK_EVENTS, BTN_JOIN, BTN_LEAVE,
    BTN_ADD, BTN_MANAGE, BTN_PANEL, BTN_BACK_LIST, BTN_CANCEL, BTN_DELETE, BTN_YES, BTN_NO,
    *EDIT_BUTTONS.values(),
}


def make(rows: list[list[str]]) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=text) for text in row] for row in rows],
        resize_keyboard=True,
    )


# ---------- Labels for buttons that stand for one event ----------

def user_label(event: sqlite3.Row) -> str:
    # Title + day + time, so two events on the same day still get different buttons.
    when = datetime.strptime(event["starts_at"], "%Y-%m-%d %H:%M").strftime("%d %b %H:%M")
    return f"{event['title']} · {when}"


def admin_label(event: sqlite3.Row) -> str:
    past = "⏰ " if event["starts_at"] < datetime.now().strftime("%Y-%m-%d %H:%M") else ""
    return f"{past}{event['title']} · {event['starts_at']}"


# ---------- Member keyboards ----------

def main_menu(user_id: int) -> ReplyKeyboardMarkup:
    rows = [[BTN_EVENTS, BTN_MINE], [BTN_ASK]]
    if config.is_admin(user_id):  # only the admin ever gets this button
        rows.append([BTN_ADMIN])
    return make(rows)


def ask_kb() -> ReplyKeyboardMarkup:
    return make([[BTN_MENU]])


def events_kb(events: list[sqlite3.Row]) -> ReplyKeyboardMarkup:
    rows = [[user_label(e)] for e in events]
    rows.append([BTN_MENU])
    return make(rows)


def event_kb(joined: bool, can_join: bool) -> ReplyKeyboardMarkup:
    rows = []
    if joined:
        rows.append([BTN_LEAVE])
    elif can_join:
        rows.append([BTN_JOIN])
    rows.append([BTN_BACK_EVENTS, BTN_MENU])
    return make(rows)


def mine_kb(events: list[sqlite3.Row]) -> ReplyKeyboardMarkup:
    rows = [[LEAVE_PREFIX + user_label(e)] for e in events]
    rows.append([BTN_EVENTS, BTN_MENU] if events else [BTN_EVENTS])
    if not events:
        rows.append([BTN_MENU])
    return make(rows)


# ---------- Admin keyboards ----------

def admin_panel_kb() -> ReplyKeyboardMarkup:
    return make([[BTN_ADD], [BTN_MANAGE], [BTN_MENU]])


def admin_list_kb(events: list[sqlite3.Row]) -> ReplyKeyboardMarkup:
    rows = [[admin_label(e)] for e in events]
    rows.append([BTN_ADD, BTN_PANEL])
    return make(rows)


def admin_event_kb() -> ReplyKeyboardMarkup:
    e = EDIT_BUTTONS
    return make([
        [e["title"], e["description"]],
        [e["starts_at"], e["place"]],
        [e["spots"], BTN_DELETE],
        [BTN_BACK_LIST, BTN_PANEL],
    ])


def cancel_kb() -> ReplyKeyboardMarkup:
    return make([[BTN_CANCEL]])


def confirm_delete_kb() -> ReplyKeyboardMarkup:
    return make([[BTN_YES], [BTN_NO]])
