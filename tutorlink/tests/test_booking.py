"""Test cases TC-001 to TC-007 for FR-003 (session booking with conflict detection).

Run from the project root:
    PYTHONPATH=src python -m unittest discover -s tests -v
"""

import tempfile
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path

from tutorlink import BookingService, ConflictError, InvalidSlotError, NotFoundError

# Fixed ids used across tests. Tutor and room ids are not checked against
# reference tables yet (see README, Known limitations), so any positive int works.
TUTOR_A, TUTOR_B = 1, 2
STUDENT_1, STUDENT_2 = 101, 102
ROOM_1, ROOM_2 = 11, 12
MONDAY_10AM = datetime(2027, 1, 4, 10, 0)


class BookingTestCase(unittest.TestCase):
    # Base class: each test gets its own temporary database file, so tests do not
    # share state and the order they run in does not matter.
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.service = BookingService(Path(self._tmp.name) / "test.db")


class TC001_ValidBooking(BookingTestCase):
    """TC-001 (FR-003, functional): a valid slot is booked and stored as active."""

    def test_valid_booking_is_stored_as_booked(self):
        session_id = self.service.book(TUTOR_A, STUDENT_1, ROOM_1, MONDAY_10AM)
        stored = self.service.get(session_id)
        self.assertIsNotNone(stored)
        self.assertEqual(stored.status, "booked")
        self.assertEqual(stored.tutor_id, TUTOR_A)
        self.assertEqual(stored.start_time, "2027-01-04T10:00")
        self.assertEqual(self.service.count_active(), 1)


class TC002_TutorDoubleBooking(BookingTestCase):
    """TC-002 (FR-003, functional): the same tutor cannot be booked twice at one time."""

    def test_second_booking_for_same_tutor_is_rejected(self):
        self.service.book(TUTOR_A, STUDENT_1, ROOM_1, MONDAY_10AM)
        with self.assertRaises(ConflictError):
            self.service.book(TUTOR_A, STUDENT_2, ROOM_2, MONDAY_10AM)
        self.assertEqual(self.service.count_active(), 1)


class TC003_RoomDoubleBooking(BookingTestCase):
    """TC-003 (FR-003, functional): the same room cannot host two sessions at one time."""

    def test_second_booking_in_same_room_is_rejected(self):
        self.service.book(TUTOR_A, STUDENT_1, ROOM_1, MONDAY_10AM)
        with self.assertRaises(ConflictError):
            self.service.book(TUTOR_B, STUDENT_2, ROOM_1, MONDAY_10AM)
        self.assertEqual(self.service.count_active(), 1)


class TC004_ConcurrentBooking(BookingTestCase):
    """TC-004 (FR-003, reliability): simultaneous requests for one slot yield exactly one booking."""

    # Repeat the race 20 times. A single pass could succeed by chance, so the
    # test runs many rounds and each round uses a different slot.
    ROUNDS = 20

    def test_simultaneous_requests_for_one_slot_book_exactly_once(self):
        for round_no in range(self.ROUNDS):
            # Each round uses its own slot, so earlier rounds do not interfere.
            start = datetime(2027, 1, 4 + round_no // 10, 8 + round_no % 10, 0)
            # The barrier releases both threads together, so they race for the
            # same slot instead of running one after the other.
            barrier = threading.Barrier(2)
            outcomes = []
            lock = threading.Lock()

            def attempt(student_id, room_id):
                barrier.wait()
                try:
                    self.service.book(TUTOR_A, student_id, room_id, start)
                    result = "booked"
                except ConflictError:
                    result = "conflict"
                with lock:
                    outcomes.append(result)

            threads = [
                threading.Thread(target=attempt, args=(STUDENT_1, ROOM_1)),
                threading.Thread(target=attempt, args=(STUDENT_2, ROOM_2)),
            ]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            # Exactly one "booked" and one "conflict" per round. Anything else
            # (two bookings, or an unexpected exception) fails the test.
            with self.subTest(round=round_no):
                self.assertEqual(sorted(outcomes), ["booked", "conflict"])


class TC005_CancellationFreesSlot(BookingTestCase):
    """TC-005 (FR-003, functional): cancelling a session frees its slot for rebooking."""

    def test_rebooking_succeeds_after_cancellation(self):
        session_id = self.service.book(TUTOR_A, STUDENT_1, ROOM_1, MONDAY_10AM)
        # Cancelling frees the slot, so the same tutor, room and start can be
        # booked again by a different student.
        self.service.cancel(session_id, STUDENT_1)
        self.assertEqual(self.service.get(session_id).status, "cancelled")
        new_id = self.service.book(TUTOR_A, STUDENT_2, ROOM_1, MONDAY_10AM)
        self.assertNotEqual(new_id, session_id)
        self.assertEqual(self.service.count_active(), 1)


class TC006_InputValidation(BookingTestCase):
    """TC-006 (FR-003, input validation): malformed input is rejected and nothing is written."""

    def test_start_not_on_whole_hour_is_rejected(self):
        with self.assertRaises(InvalidSlotError):
            self.service.book(TUTOR_A, STUDENT_1, ROOM_1, datetime(2027, 1, 4, 10, 30))
        self.assertEqual(self.service.count_active(), 0)

    def test_timezone_aware_start_is_rejected(self):
        with self.assertRaises(InvalidSlotError):
            self.service.book(TUTOR_A, STUDENT_1, ROOM_1, MONDAY_10AM.replace(tzinfo=timezone.utc))
        self.assertEqual(self.service.count_active(), 0)

    def test_non_positive_or_boolean_ids_are_rejected(self):
        # Covers zero, negative, bool (a subclass of int), string and None ids.
        for bad in (0, -1, True, "1", None):
            with self.subTest(value=bad):
                with self.assertRaises(InvalidSlotError):
                    self.service.book(bad, STUDENT_1, ROOM_1, MONDAY_10AM)
        self.assertEqual(self.service.count_active(), 0)


class TC007_UnauthorizedCancellation(BookingTestCase):
    """TC-007 (FR-003, unexpected user behavior): a student cannot cancel another student's session."""

    def test_cancelling_someone_elses_session_is_refused(self):
        session_id = self.service.book(TUTOR_A, STUDENT_1, ROOM_1, MONDAY_10AM)
        with self.assertRaises(NotFoundError):
            self.service.cancel(session_id, STUDENT_2)
        self.assertEqual(self.service.get(session_id).status, "booked")


if __name__ == "__main__":
    unittest.main()
