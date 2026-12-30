# 🦉 Club Captain

A friendly Telegram bot for **Circuit & Sky Club**, a made-up school club for people who like
building small electronics and looking at the night sky.

Members can browse events, join and leave them, get a reminder one hour before, and ask questions
about the club rules. One admin can add, edit and delete events. Built with **Python**, **aiogram 3**,
**SQLite** and **Google Gemini**.

> The club, its rules and its events are invented for learning. No real personal data is used.

## Features

| For members | For the admin (only the Telegram ID in `ADMIN_ID`) |
|---|---|
| 📅 See upcoming events with places left | ➕ Add an event (guided, step by step) |
| ✅ Join / ❌ Leave. Places are limited and nobody can join twice | ✏️ Edit title, description, date/time, place or spots |
| 🙋 "My sign ups" list | 🗑 Delete an event (asks "are you sure?") |
| ⏰ Reminder 1 hour before an event | 📣 Everyone signed up gets a cancellation message |
| ❓ "Ask a question": answers **only** from the club rules, and says so when the answer isn't there | The admin button is invisible to everyone else |

All buttons are reply keyboards (the buttons at the bottom of the chat) that change as you move around.

## Quick start

You need **Python 3.10 or newer** and a Telegram account.

1. **Create the bot.** In Telegram, open **@BotFather**, send `/newbot` and copy the token it gives you.
2. **Get your Telegram ID.** Message **@userinfobot** and copy the number it replies with.
3. **(Optional) Get a Gemini key** for "Ask a question": <https://aistudio.google.com/apikey>.
4. **Download and set up:**
   ```bash
   git clone https://github.com/YOUR-USERNAME/club-captain.git
   cd club-captain
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env
   ```
5. **Open `.env`** (not `.env.example`) and fill in your values (see below).
6. **Run it:**
   ```bash
   python bot.py
   ```
   Send `/start` to your bot in Telegram. Stop it with `Ctrl+C`. Run only **one** copy at a time.

### Settings (`.env`)

| Setting | What it is | Required? |
|---|---|---|
| `BOT_TOKEN` | The token from @BotFather | Yes |
| `ADMIN_ID` | Your Telegram numeric ID. Only this person gets the admin panel | For the admin panel |
| `GEMINI_API_KEY` | Your Google Gemini key | For "Ask a question" |
| `GEMINI_MODEL` | Gemini model name, for example `gemini-3.5-flash-lite` | For "Ask a question" |

`.env` holds your secrets, so it is listed in `.gitignore` and is **never** uploaded.
`.env.example` is a template with placeholders only; the bot never reads it.
If "Ask a question" isn't configured, the bot simply says it isn't available yet.

## How the code is organized

| File | What it does |
|---|---|
| `bot.py` | Starts the bot and handles members: menu, events, join/leave, My sign ups, Ask a question |
| `admin.py` | The admin panel. It ignores everyone except `ADMIN_ID` |
| `keyboards.py` | Every button and its label |
| `db.py` | The SQLite database `club.db`: events, sign ups, the place limit, reminders |
| `notifications.py` | Messages the bot sends by itself: reminders and cancellations |
| `assistant.py` | The club rules and the Gemini call |
| `config.py` | Reads `.env` and answers "is this person the admin?" |

**How a tap is handled:** a reply-keyboard button just sends its own text as a message. The bot checks
that it's a private chat, lets the admin code look first (it reacts only for the admin), then the member
code finds the matching handler. If nothing matches, the bot says it didn't understand. If anything
crashes, a safety net replies kindly and keeps the bot running.

**Database (`club.db`, created automatically):** `events`, `signups` (a database rule makes joining twice
impossible) and `reminders` (so nobody gets two). Only Telegram's numeric user ID is stored: no names,
usernames or phone numbers.

### Where do I change things?

| I want to… | Edit |
|---|---|
| Change the club rules the bot answers from | `RULES` in `assistant.py` |
| Change friendly wording | The texts in `bot.py`, `admin.py`, `notifications.py`, `assistant.py` |
| Rename a button | Its label at the top of `keyboards.py` |
| Change the sample events (used only for a brand-new database) | `SAMPLE_EVENTS` in `db.py` |
| Change how early the reminder comes | `REMIND_BEFORE_MINUTES` in `notifications.py` |
| Show more or fewer events in a list | `MAX_SHOWN` in `bot.py` |

## Privacy and safety

- Secrets live only in `.env` (ignored by git). Never paste a token or key into code, issues or chat.
  If one leaks, revoke it (BotFather `/revoke`, or delete the key in Google AI Studio) and make a new one.
- Questions typed into "Ask a question" are sent to Google's Gemini to get an answer. Members are told not
  to include personal details, and nothing else about them is sent.
- Gemini is instructed to answer only from the club rules and to say so when it can't. Questions are limited
  in length and frequency to protect your quota.

## Troubleshooting

| Problem | Fix |
|---|---|
| `BOT_TOKEN is missing` | You filled in `.env.example` instead of `.env`, or the file is missing. Copy it with `cp .env.example .env` and edit `.env` |
| No 🛠 Admin button | `ADMIN_ID` in `.env` must be your numeric ID. Restart the bot, then send `/start` |
| "Ask a question isn't available yet" | Set `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env`, then restart |
| `Conflict: terminated by other getUpdates request` | Two copies of the bot are running. Stop the extra one |
| Old buttons or old behaviour | Restart the bot (`Ctrl+C`, `python bot.py`), then send `/start` |

## Good to know

- Event times use the clock and time zone of the computer running the bot.
- Reminders only go out while the bot is running.
- The bot forgets half-finished steps (like "typing a new title") if it restarts.

## Demo

A 3-minute walkthrough is in [DEMO_SCRIPT.md](DEMO_SCRIPT.md).
