"""Session booking with conflict detection for TutorLink (FR-003, US-003).

A session is a one-hour slot that starts on a whole hour. Because every slot
has the same length and is aligned to the hour, two sessions overlap exactly
when they share a start time. The conflict rule is enforced in two layers:

1. An application check inside a write transaction (BEGIN IMMEDIATE). It
   serializes competing bookings and returns a clear ConflictError.
2. Partial unique indexes on (tutor, start) and (room, start) for active
   bookings. They reject any write that slips past the first layer.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

# Values stored in sessions.status. Only ACTIVE rows are checked for clashes
# and covered by the unique indexes. CANCELLED rows are kept as history.
ACTIVE = "booked"
CANCELLED = "cancelled"

# Created on first open. IF NOT EXISTS makes it safe to run on every startup.
SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    tutor_id    INTEGER NOT NULL CHECK (tutor_id > 0),
    student_id  INTEGER NOT NULL CHECK (student_id > 0),
    room_id     INTEGER NOT NULL CHECK (room_id > 0),
    start_time  TEXT    NOT NULL,
    status      TEXT    NOT NULL CHECK (status IN ('booked', 'cancelled'))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_active_tutor_slot
    ON sessions (tutor_id, start_time) WHERE status = 'booked';
CREATE UNIQUE INDEX IF NOT EXISTS uq_active_room_slot
    ON sessions (room_id, start_time) WHERE status = 'booked';
"""


class BookingError(Exception):
    """Base class for booking failures."""


class InvalidSlotError(BookingError):
    """Input failed validation. Nothing is written."""


class ConflictError(BookingError):
    """The tutor or the room already has an active booking at that start time."""


class NotFoundError(BookingError):
    """The session does not exist, or the caller may not change it."""


@dataclass(frozen=True)
class Session:
    """One row of the sessions table. Fields are in SELECT order."""

    id: int
    tutor_id: int
    student_id: int
    room_id: int
    start_time: str
    status: str


def _validate_id(name: str, value: object) -> int:
    # bool is a subclass of int, so True would pass the int check.
    # Refuse it explicitly so that True is never stored as id 1.
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise InvalidSlotError(f"{name} must be a positive integer")
    return value


def _validate_start(start: object) -> str:
    # Only naive local datetimes are accepted. Aware datetimes are refused, not
    # converted, because conversion would silently change which slot is booked.
    if not isinstance(start, datetime) or start.tzinfo is not None:
        raise InvalidSlotError("start must be a naive local datetime")
    # The equal-start overlap rule depends on every slot starting on the hour.
    # If half-hour sessions are ever allowed, book() must compare time ranges.
    if start.minute or start.second or start.microsecond:
        raise InvalidSlotError("sessions must start on a whole hour")
    # Fixed-width text, so equal slots compare equal in SQL.
    return start.strftime("%Y-%m-%dT%H:%M")


class BookingService:
    """Creates, cancels and reads sessions stored in a SQLite file."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = str(db_path)
        with closing(self._connect()) as conn:
            conn.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        # isolation_level=None disables the module's implicit transactions, so
        # only the explicit BEGIN/COMMIT in book() define transaction boundaries.
        # timeout=10 lets a writer wait up to 10 s for the lock instead of failing.
        conn = sqlite3.connect(self.db_path, timeout=10, isolation_level=None)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def book(self, tutor_id: int, student_id: int, room_id: int, start: datetime) -> int:
        """Book a one-hour session and return its id.

        Raises InvalidSlotError for bad input, and ConflictError when the tutor
        or the room is already booked at that start time.
        """
        # Validate before connecting, so bad input never touches the database.
        tutor_id = _validate_id("tutor_id", tutor_id)
        student_id = _validate_id("student_id", student_id)
        room_id = _validate_id("room_id", room_id)
        key = _validate_start(start)

        with closing(self._connect()) as conn:
            try:
                # BEGIN IMMEDIATE takes the write lock before the check. A competing
                # booking waits here, so it cannot pass the check on the same stale state.
                conn.execute("BEGIN IMMEDIATE")
                clash = conn.execute(
                    "SELECT 1 FROM sessions WHERE status = ? AND start_time = ? "
                    "AND (tutor_id = ? OR room_id = ?) LIMIT 1",
                    (ACTIVE, key, tutor_id, room_id),
                ).fetchone()
                if clash:
                    raise ConflictError(f"tutor or room is already booked at {key}")
                cur = conn.execute(
                    "INSERT INTO sessions (tutor_id, student_id, room_id, start_time, status) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (tutor_id, student_id, room_id, key, ACTIVE),
                )
                conn.execute("COMMIT")
                return int(cur.lastrowid)
            except BaseException as exc:
                # Any failure leaves no open transaction. A unique-index violation is
                # the backstop for a clash the check missed, so report it as a ConflictError.
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                if isinstance(exc, sqlite3.IntegrityError):
                    raise ConflictError(f"tutor or room is already booked at {key}") from exc
                raise

    def cancel(self, session_id: int, student_id: int) -> None:
        """Cancel an active session owned by student_id, freeing its slot.

        Raises NotFoundError if the session is missing, belongs to another
        student, or is already cancelled. All three give the same error.
        No role check exists yet (FR-001), so the owner check is the only guard.
        """
        with closing(self._connect()) as conn:
            cur = conn.execute(
                "UPDATE sessions SET status = ? WHERE id = ? AND student_id = ? AND status = ?",
                (CANCELLED, session_id, student_id, ACTIVE),
            )
            if cur.rowcount != 1:
                raise NotFoundError("no active session with that id for this student")

    def get(self, session_id: int) -> Session | None:
        """Return the session with this id, or None if it does not exist."""
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT id, tutor_id, student_id, room_id, start_time, status "
                "FROM sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
        return Session(*row) if row else None

    def count_active(self) -> int:
        """Return how many sessions currently have status 'booked'."""
        with closing(self._connect()) as conn:
            return conn.execute(
                "SELECT COUNT(*) FROM sessions WHERE status = ?", (ACTIVE,)
            ).fetchone()[0]
