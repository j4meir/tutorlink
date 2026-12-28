"""TutorLink: peer tutoring scheduler (Phase 2 prototype)."""

# Public API for the prototype. Only names listed in __all__ are part of the
# supported interface; anything else in booking.py may change without notice.
from tutorlink.booking import (
    BookingError,
    BookingService,
    ConflictError,
    InvalidSlotError,
    NotFoundError,
    Session,
)

__all__ = [
    "BookingError",
    "BookingService",
    "ConflictError",
    "InvalidSlotError",
    "NotFoundError",
    "Session",
]
