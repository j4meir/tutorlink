"""Session booking with conflict detection for TutorLink (FR-003, US-003).

A session is a one-hour slot that starts on a whole hour. Because every slot
has the same length and is aligned to the hour, two sessions overlap exactly
when they share a start time. The conflict rule is therefore enforced in two
layers:

1. An application check inside a write transaction (BEGIN IMMEDIATE), which
   serializes competing bookings and returns a clear error.
2. Partial unique indexes on (tutor, start) and (room, start) for active
   bookings, which reject any write that would slip past the first layer.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

ACTIVE = "booked"
CANCELLED = "cancelled"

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
    """Raised when input fails validation. Nothing is written."""


class ConflictError(BookingError):
    """Raised when the tutor or the room already has an active booking at that time."""


class NotFoundError(BookingError):
    """Raised when a session does not exist or the caller may not change it."""


@dataclass(frozen=True)
class Session:
    id: int
    tutor_id: int
    student_id: int
    room_id: int
    start_time: str
    status: str


def _validate_id(name: str, value: object) -> int:
    # bool is a subclass of int, so reject it explicitly.
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise InvalidSlotError(f"{name} must be a positive integer")
    return value


def _validate_start(start: object) -> str:
    if not isinstance(start, datetime) or start.tzinfo is not None:
        raise InvalidSlotError("start must be a naive local datetime")
    if start.minute or start.second or start.microsecond:
        raise InvalidSlotError("sessions must start on a whole hour")
    return start.strftime("%Y-%m-%dT%H:%M")


class BookingService:
    """Creates, cancels, and reads sessions backed by a SQLite file."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = str(db_path)
        conn = self._connect()
        try:
            conn.executescript(SCHEMA)
        finally:
            conn.close()

    def _connect(self) -> sqlite3.Connection:
        # isolation_level=None gives manual control of transactions.
        conn = sqlite3.connect(self.db_path, timeout=10, isolation_level=None)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def book(self, tutor_id: int, student_id: int, room_id: int, start: datetime) -> int:
        """Book a one-hour session and return its id.

        Raises InvalidSlotError for bad input and ConflictError when the tutor
        or the room is already booked at that start time.
        """
        tutor_id = _validate_id("tutor_id", tutor_id)
        student_id = _validate_id("student_id", student_id)
        room_id = _validate_id("room_id", room_id)
        key = _validate_start(start)

        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            clash = conn.execute(
                "SELECT 1 FROM sessions WHERE status = ? AND start_time = ? "
                "AND (tutor_id = ? OR room_id = ?) LIMIT 1",
                (ACTIVE, key, tutor_id, room_id),
            ).fetchone()
            if clash:
                conn.execute("ROLLBACK")
                raise ConflictError(f"tutor or room is already booked at {key}")
            cur = conn.execute(
                "INSERT INTO sessions (tutor_id, student_id, room_id, start_time, status) "
                "VALUES (?, ?, ?, ?, ?)",
                (tutor_id, student_id, room_id, key, ACTIVE),
            )
            conn.execute("COMMIT")
            return int(cur.lastrowid)
        except sqlite3.IntegrityError as exc:
            # Backstop: the partial unique indexes caught a write the check missed.
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise ConflictError(f"tutor or room is already booked at {key}") from exc
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def cancel(self, session_id: int, student_id: int) -> None:
        """Cancel an active session owned by student_id, freeing its slot."""
        conn = self._connect()
        try:
            cur = conn.execute(
                "UPDATE sessions SET status = ? WHERE id = ? AND student_id = ? AND status = ?",
                (CANCELLED, session_id, student_id, ACTIVE),
            )
            if cur.rowcount != 1:
                raise NotFoundError("no active session with that id for this student")
        finally:
            conn.close()

    def get(self, session_id: int) -> Session | None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT id, tutor_id, student_id, room_id, start_time, status "
                "FROM sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
        finally:
            conn.close()
        return Session(*row) if row else None

    def count_active(self) -> int:
        conn = self._connect()
        try:
            return int(
                conn.execute("SELECT COUNT(*) FROM sessions WHERE status = ?", (ACTIVE,)).fetchone()[0]
            )
        finally:
            conn.close()
