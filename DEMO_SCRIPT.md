# 🎬 Club Captain: 3-minute demo script

**Goal:** show that a school club can run its events from Telegram: sign up, get reminded, ask the rules,
and let one admin manage everything.

## Before you start (5 minutes, not part of the 3)

1. Restart the bot (`Ctrl+C`, `python bot.py`) and make sure **only one copy** is running.
2. Open the bot in Telegram, send `/start`. You should see **📅 Events, 🙋 My sign ups, ❓ Ask a question, 🛠 Admin**.
   (No 🛠 Admin? Check `ADMIN_ID` in `.env`, then restart.)
3. Make sure the three sample events exist and you are **not** signed up for any.
4. As admin, add one event for the reminder moment: **Demo Lightning Talk**, starting **40 to 50 minutes after the
   moment you plan to give the demo** (format `YYYY-MM-DD HH:MM`, for example `2026-12-01 18:30`), any place,
   5 spots. Don't join it yet. (A reminder goes out once an event is less than an hour away.)
5. Try **❓ Ask a question** once. If it says "isn't available yet", set the Gemini values in `.env` and restart.
6. Optional: a second phone or account to show a member's view. With one account everything still works.

## The script

| Time | Do (tap / type) | Say |
|---|---|---|
| **0:00–0:20** | Show the chat. Send `/start`. | "Meet **Club Captain**, a Telegram bot for our school club, Circuit & Sky. Instead of paper sign-up sheets, members tap a few buttons. Everything you'll see is a made-up club, so there's no real personal data." |
| **0:20–0:55** | Tap **📅 Events**. Tap **Blink Workshop · 10 Dec 15:30**. Tap **✅ Join**. (The button turns into **❌ Leave**.) | "Here are the upcoming events with the places left. I'll open the Blink Workshop and join. Places are limited, and nobody can join the same event twice. If it's full, the bot says so politely." |
| **0:55–1:15** | Tap **🏠 Main menu**, then **🙋 My sign ups**. Tap **❌ Leave: Blink Workshop…**. | "My sign ups shows everything I joined, and leaving is one tap, which frees the place for someone else." |
| **1:15–1:50** | Tap **❓ Ask a question**. Type: `What should I do if I can't come to an event?` Then type: `How much does it cost to join?` | "Members can ask about the club rules. The first answer comes from rule 4. The second isn't in the rules, so instead of guessing, the bot says so and points to a club leader. That's on purpose: it answers **only** from our rules." |
| **1:50–2:10** | Tap **🏠 Main menu**, **📅 Events**, open **Demo Lightning Talk**, tap **✅ Join**. Keep talking. | "Now something automatic. This event starts in under an hour, so the bot will send me a reminder by itself. It checks every 30 seconds." |
| **2:10–2:35** | Tap **🏠 Main menu**, **🛠 Admin**, **📋 Manage events**, open **Demo Lightning Talk**, tap **✏️ Spots**, type `8`. Point at the reminder message when it arrives. | "Only the admin ever sees this button. I can add, edit and delete events. Here I'm raising the places to 8. The reminder just arrived: 'starts in 40 minutes, see you there'." |
| **2:35–2:50** | Tap **🗑 Delete event**, then **Yes, delete**. Show the cancellation message arriving. | "If an event is cancelled, I delete it, and everyone who signed up gets a cancellation message right away." |
| **2:50–3:00** | Back on **🏠 Main menu**. | "Under the hood it's Python, aiogram, SQLite and Gemini. Secrets stay in a private `.env` file, the code is on GitHub, and we only store anonymous Telegram IDs. Thank you!" |

## If something goes wrong

- **Ask a question says "isn't available yet" or "couldn't get an answer":** say "that needs the Gemini key, which I'll set up next", and skip to the admin part.
- **Reminder hasn't arrived:** it can take up to ~30 seconds after joining. Keep talking and come back to it; if it still doesn't show, check that the event starts within the next 60 minutes.
- **A button seems stuck:** send `/start` to reset.
- **You see the bot answer twice or "Conflict" in the Terminal:** two copies are running. Stop the extra one.

## Things to avoid on screen

- Never show `.env`, your bot token or your Gemini key. Keep the Terminal window out of the screen share, or clear it first.
