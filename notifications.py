"""Messages the bot sends by itself: reminders (1 hour before) and cancellations."""
import asyncio
import logging
import sqlite3
from datetime import datetime

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError

import db

REMIND_BEFORE_MINUTES = 60   # how long before the start the reminder goes out
CHECK_EVERY_SECONDS = 30     # how often the bot looks for reminders to send

log = logging.getLogger(__name__)


def _pretty_time(starts_at: str) -> str:
    return datetime.strptime(starts_at, "%Y-%m-%d %H:%M").strftime("%a %d %b, %H:%M")


async def send_safe(bot: Bot, user_id: int, text: str) -> str:
    """Send one message. Never raises. Returns 'sent', 'blocked' or 'failed'."""
    try:
        await bot.send_message(user_id, text)
        return "sent"
    except TelegramForbiddenError:  # the person blocked the bot: retrying is pointless
        return "blocked"
    except TelegramAPIError as error:  # temporary problem: we can try again later
        log.warning("Could not send a message: %s", error)
        return "failed"


# ---------- Reminders ----------

def reminder_text(event: sqlite3.Row, now: datetime) -> str:
    start = datetime.strptime(event["starts_at"], "%Y-%m-%d %H:%M")
    minutes = max(1, round((start - now).total_seconds() / 60))
    when = "about 1 hour" if minutes >= 55 else f"{minutes} minutes"
    return (
        f"⏰ Reminder: {event['title']} starts in {when}!\n\n"
        f"🗓 {_pretty_time(event['starts_at'])}\n📍 {event['place']}\n\n"
        "See you there! If you can't come, please leave your spot so someone else can join."
    )


async def send_due_reminders(bot: Bot) -> int:
    """Send every reminder that is due and not sent yet. Returns how many were sent."""
    sent = 0
    for row in db.get_due_reminders(REMIND_BEFORE_MINUTES):
        result = await send_safe(bot, row["user_id"], reminder_text(row, datetime.now()))
        if result in ("sent", "blocked"):  # 'failed' stays unmarked, so the next check retries
            db.mark_reminded(row["id"], row["user_id"])
        if result == "sent":
            sent += 1
        await asyncio.sleep(0.05)  # be gentle with Telegram's rate limits
    return sent


async def reminder_loop(bot: Bot) -> None:
    """Runs forever in the background next to the bot."""
    while True:
        try:
            await send_due_reminders(bot)
        except Exception:  # a problem here must never stop the loop
            log.exception("Reminder check failed")
        await asyncio.sleep(CHECK_EVERY_SECONDS)


# ---------- Cancellations ----------

def cancellation_text(event: sqlite3.Row) -> str:
    return (
        f"❌ Event cancelled\n\n"
        f"{event['title']} ({_pretty_time(event['starts_at'])}, {event['place']}) "
        "has been cancelled. Sorry about that! Open 📅 Events to see what else is coming."
    )


async def notify_cancelled(bot: Bot, event: sqlite3.Row, user_ids: list[int]) -> int:
    """Tell everyone who was signed up. Returns how many people got the message."""
    sent = 0
    for user_id in user_ids:
        if await send_safe(bot, user_id, cancellation_text(event)) == "sent":
            sent += 1
        await asyncio.sleep(0.05)
    return sent
