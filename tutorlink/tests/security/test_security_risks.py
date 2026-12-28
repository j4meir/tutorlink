"""Security verification for the risks in docs/phase-3/security-assessment.md.

Each test asserts the SECURE behavior. Where the prototype does not yet provide
it, the test is marked @expectedFailure: the failure confirms the risk is real,
and the decorator keeps the suite green. When a mitigation lands, the test starts
passing, unittest reports an "unexpected success", and the decorator must be removed.

Run from the project root:
    PYTHONPATH=src python3 -m unittest discover -s tests/security -v
"""

import os
import stat
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from tutorlink import BookingError, BookingService, InvalidSlotError, NotFoundError

VICTIM, ATTACKER = 101, 102
TUTOR, ROOM = 1, 11
SLOT = datetime(2027, 1, 4, 10, 0)


class SecurityTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.db_path = Path(self._tmp.name) / "security.db"
        self.service = BookingService(self.db_path)


class SEC001_CancelWithoutIdentity(SecurityTestCase):
    """RISK-001: cancel() trusts a caller-supplied student id, so anyone who knows it can cancel."""

    @unittest.expectedFailure
    def test_cancel_with_only_the_victims_id_is_refused(self):
        # The attacker has no session and no login, only the victim's student id.
        session_id = self.service.book(TUTOR, VICTIM, ROOM, SLOT)
        with self.assertRaises(NotFoundError):
            self.service.cancel(session_id, student_id=VICTIM)
        self.assertEqual(self.service.get(session_id).status, "booked")


class SEC002_UnknownReferenceIds(SecurityTestCase):
    """RISK-002: tutor and room ids are not checked against reference data."""

    @unittest.expectedFailure
    def test_booking_nonexistent_tutor_and_room_is_refused(self):
        with self.assertRaises(InvalidSlotError):
            self.service.book(tutor_id=9999, student_id=VICTIM, room_id=9999, start=SLOT)
        self.assertEqual(self.service.count_active(), 0)


class SEC003_DatabaseFilePermissions(SecurityTestCase):
    """RISK-003: the database file should not be readable or writable by other local users."""

    @unittest.expectedFailure
    def test_database_file_is_private_to_owner(self):
        self.service.book(TUTOR, VICTIM, ROOM, SLOT)
        mode = stat.S_IMODE(os.stat(self.db_path).st_mode)
        self.assertEqual(mode & 0o077, 0, f"group/other bits set: {oct(mode)}")


class SEC004_BookingRateLimit(SecurityTestCase):
    """RISK-005: one student can hold an unlimited number of active slots (slot hoarding)."""

    @unittest.expectedFailure
    def test_student_cannot_hold_unlimited_active_bookings(self):
        with self.assertRaises(BookingError):
            for hour in range(8, 18):
                for day in range(4, 9):
                    self.service.book(TUTOR, VICTIM, ROOM + day, datetime(2027, 1, day, hour, 0))
            # 50 bookings should be refused by a per-student limit.


class SEC005_ValidInputStillWorks(SecurityTestCase):
    """Control test: a legitimate booking and owner cancellation still work after any mitigation."""

    def test_owner_can_book_and_cancel(self):
        session_id = self.service.book(TUTOR, VICTIM, ROOM, SLOT)
        self.service.cancel(session_id, student_id=VICTIM)
        self.assertEqual(self.service.get(session_id).status, "cancelled")


if __name__ == "__main__":
    unittest.main()
