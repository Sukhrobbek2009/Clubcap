"""Tiny SQLite helper: events, sign ups, and the place limit."""
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

# The database always lives next to this file, no matter which folder you run the bot from.
DB_PATH = str(Path(__file__).resolve().parent / "club.db")

# Sample events (all in the future). Format: YYYY-MM-DD HH:MM
SAMPLE_EVENTS = [
    ("Blink Workshop", "Build an LED light circuit", "2026-12-10 15:30", "Room 12", 12),
    ("Moon Watch Night", "Telescope viewing", "2026-12-18 18:00", "School field", 20),
    ("Robot Race Day", "Race your mini robots", "2027-01-14 15:30", "Gym", 10),
]


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the tables, and add the 3 sample events if there are none."""
    with closing(_connect()) as conn, conn:
        # Only a brand-new database gets the sample events. Otherwise events you
        # deleted on purpose would come back every time the bot restarts.
        is_new_database = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'events'"
        ).fetchone() is None
        conn.execute(
            """CREATE TABLE IF NOT EXISTS events (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   title TEXT NOT NULL,
                   description TEXT NOT NULL,
                   starts_at TEXT NOT NULL,
                   place TEXT NOT NULL,
                   spots INTEGER NOT NULL
               )"""
        )
        # One row per person per event. UNIQUE stops anyone joining twice.
        # We store only Telegram's numeric user id - no name, no username.
        conn.execute(
            """CREATE TABLE IF NOT EXISTS signups (
                   event_id INTEGER NOT NULL REFERENCES events(id),
                   user_id INTEGER NOT NULL,
                   UNIQUE (event_id, user_id)
               )"""
        )
        # Remembers which reminders were already sent, so nobody gets one twice.
        conn.execute(
            """CREATE TABLE IF NOT EXISTS reminders (
                   event_id INTEGER NOT NULL,
                   user_id INTEGER NOT NULL,
                   UNIQUE (event_id, user_id)
               )"""
        )
        if is_new_database:
            conn.executemany(
                "INSERT INTO events (title, description, starts_at, place, spots) "
                "VALUES (?, ?, ?, ?, ?)",
                SAMPLE_EVENTS,
            )


# An event row plus "taken" = how many places are already used.
_EVENT_SELECT = (
    "SELECT e.*, (SELECT COUNT(*) FROM signups s WHERE s.event_id = e.id) AS taken "
    "FROM events e"
)


def get_upcoming_events(limit: int | None = None) -> list[sqlite3.Row]:
    """Events that start from now on, soonest first (at most `limit`, if given)."""
    with closing(_connect()) as conn:
        return conn.execute(
            _EVENT_SELECT + " WHERE e.starts_at >= ? ORDER BY e.starts_at LIMIT ?",
            (_now(), -1 if limit is None else limit),  # SQLite: LIMIT -1 means "no limit"
        ).fetchall()


def get_event(event_id: int) -> sqlite3.Row | None:
    with closing(_connect()) as conn:
        return conn.execute(_EVENT_SELECT + " WHERE e.id = ?", (event_id,)).fetchone()


def is_signed_up(event_id: int, user_id: int) -> bool:
    with closing(_connect()) as conn:
        row = conn.execute(
            "SELECT 1 FROM signups WHERE event_id = ? AND user_id = ?", (event_id, user_id)
        ).fetchone()
        return row is not None


def join_event(event_id: int, user_id: int) -> str:
    """Try to sign a person up. Returns: joined, already, full, started or missing."""
    with closing(_connect()) as conn:
        conn.isolation_level = None  # we control the transaction ourselves
        conn.execute("BEGIN IMMEDIATE")  # lock so two people can't take the last place
        try:
            event = conn.execute(_EVENT_SELECT + " WHERE e.id = ?", (event_id,)).fetchone()
            if event is None:
                result = "missing"
            elif event["starts_at"] < _now():
                result = "started"
            elif conn.execute(
                "SELECT 1 FROM signups WHERE event_id = ? AND user_id = ?",
                (event_id, user_id),
            ).fetchone():
                result = "already"
            elif event["taken"] >= event["spots"]:
                result = "full"
            else:
                conn.execute(
                    "INSERT INTO signups (event_id, user_id) VALUES (?, ?)",
                    (event_id, user_id),
                )
                result = "joined"
            conn.execute("COMMIT")
            return result
        except Exception:
            conn.execute("ROLLBACK")
            raise


def leave_event(event_id: int, user_id: int) -> bool:
    """Remove a sign up. Returns True if the person had one."""
    with closing(_connect()) as conn, conn:
        cur = conn.execute(
            "DELETE FROM signups WHERE event_id = ? AND user_id = ?", (event_id, user_id)
        )
        return cur.rowcount > 0


def get_user_signups(user_id: int, limit: int | None = None) -> list[sqlite3.Row]:
    """Upcoming events this person joined, soonest first (at most `limit`, if given)."""
    with closing(_connect()) as conn:
        return conn.execute(
            _EVENT_SELECT
            + " WHERE e.starts_at >= ? AND e.id IN "
            "(SELECT event_id FROM signups WHERE user_id = ?) ORDER BY e.starts_at LIMIT ?",
            (_now(), user_id, -1 if limit is None else limit),
        ).fetchall()


# ---------- Admin functions ----------

EDITABLE_FIELDS = {"title", "description", "starts_at", "place", "spots"}


def get_all_events() -> list[sqlite3.Row]:
    """Every event, past and future, soonest first (for the admin)."""
    with closing(_connect()) as conn:
        return conn.execute(_EVENT_SELECT + " ORDER BY e.starts_at").fetchall()


def add_event(title: str, description: str, starts_at: str, place: str, spots: int) -> int:
    """Add an event and return its new id."""
    with closing(_connect()) as conn, conn:
        cur = conn.execute(
            "INSERT INTO events (title, description, starts_at, place, spots) "
            "VALUES (?, ?, ?, ?, ?)",
            (title, description, starts_at, place, spots),
        )
        return cur.lastrowid


def update_event(event_id: int, field: str, value) -> bool:
    """Change one field. Returns False if the event doesn't exist.
    Raises ValueError if the new spots number is lower than the people already signed up."""
    if field not in EDITABLE_FIELDS:  # only these names are ever put into the SQL
        raise ValueError("Unknown field.")
    with closing(_connect()) as conn, conn:
        if field == "spots":
            taken = conn.execute(
                "SELECT COUNT(*) FROM signups WHERE event_id = ?", (event_id,)
            ).fetchone()[0]
            if value < taken:
                raise ValueError(
                    f"{taken} people have already signed up, so spots can't be lower than {taken}."
                )
        cur = conn.execute(f"UPDATE events SET {field} = ? WHERE id = ?", (value, event_id))
        if field == "starts_at":  # new time -> reminders must be sent again for the new time
            conn.execute("DELETE FROM reminders WHERE event_id = ?", (event_id,))
        return cur.rowcount > 0


def delete_event(event_id: int) -> bool:
    """Delete an event and all its sign ups. Returns False if it didn't exist."""
    with closing(_connect()) as conn, conn:
        conn.execute("DELETE FROM signups WHERE event_id = ?", (event_id,))
        conn.execute("DELETE FROM reminders WHERE event_id = ?", (event_id,))
        cur = conn.execute("DELETE FROM events WHERE id = ?", (event_id,))
        return cur.rowcount > 0


# ---------- Reminders and cancellations ----------

def get_signup_user_ids(event_id: int) -> list[int]:
    """Telegram ids of everyone signed up for an event."""
    with closing(_connect()) as conn:
        rows = conn.execute("SELECT user_id FROM signups WHERE event_id = ?", (event_id,)).fetchall()
        return [row["user_id"] for row in rows]


def get_due_reminders(minutes_before: int) -> list[sqlite3.Row]:
    """One row (event columns + user_id) for every signed-up person whose event starts
    within the next `minutes_before` minutes and who has not been reminded yet."""
    now = datetime.now()
    limit = (now + timedelta(minutes=minutes_before)).strftime("%Y-%m-%d %H:%M")
    with closing(_connect()) as conn:
        return conn.execute(
            "SELECT e.*, s.user_id FROM events e "
            "JOIN signups s ON s.event_id = e.id "
            "WHERE e.starts_at >= ? AND e.starts_at <= ? "
            "AND NOT EXISTS (SELECT 1 FROM reminders r "
            "                WHERE r.event_id = e.id AND r.user_id = s.user_id) "
            "ORDER BY e.starts_at",
            (now.strftime("%Y-%m-%d %H:%M"), limit),
        ).fetchall()


def mark_reminded(event_id: int, user_id: int) -> None:
    with closing(_connect()) as conn, conn:
        conn.execute(
            "INSERT OR IGNORE INTO reminders (event_id, user_id) VALUES (?, ?)", (event_id, user_id)
        )


def event_exists(title: str, starts_at: str, exclude_id: int | None = None) -> bool:
    """Is there already an event with this exact title and start time?
    (Two such events would get the same button, so the admin is not allowed to make them.)"""
    with closing(_connect()) as conn:
        row = conn.execute(
            "SELECT 1 FROM events WHERE title = ? AND starts_at = ? AND id IS NOT ?",
            (title, starts_at, exclude_id),
        ).fetchone()
        return row is not None


def get_admin_events(days_back: int = 14, limit: int = 40) -> list[sqlite3.Row]:
    """Events for the admin list: those that started in the last `days_back` days or are
    still to come, soonest first. Older ones are left out so the list stays short."""
    since = (datetime.now() - timedelta(days=days_back)).strftime("%Y-%m-%d %H:%M")
    with closing(_connect()) as conn:
        return conn.execute(
            _EVENT_SELECT + " WHERE e.starts_at >= ? ORDER BY e.starts_at LIMIT ?", (since, limit)
        ).fetchall()
