# TutorLink: Session Booking Prototype

TutorLink is a scheduler that connects students with peer tutors at a university learning center. This repository holds the Phase 2 prototype: the session booking feature with conflict detection (FR-003, user story US-003).

## Implemented feature

A student books an open one-hour slot with a tutor in a room. The system rejects any booking that overlaps an active booking for the same tutor or the same room. A student can cancel their own session, which frees the slot. Cancelling another student's session is refused.

## Technologies used

- Python 3.10 or later (developed on 3.13)
- SQLite through the standard-library `sqlite3` module
- `unittest` for tests

No third-party packages are required.

## System prerequisites

- Python 3.10 or later
- Any operating system that runs Python

## Installation

```bash
git clone <repository-url> tutorlink
cd tutorlink
```

No dependencies to install.

## Configuration

The database is a SQLite file that you pass to `BookingService`. Use a path in a writable folder, for example `data/tutorlink.db`. The schema is created the first time the service opens the file.

## Execution

```python
from datetime import datetime
from tutorlink import BookingService

service = BookingService("data/tutorlink.db")
session_id = service.book(tutor_id=1, student_id=101, room_id=11,
                          start=datetime(2027, 1, 4, 10, 0))
service.cancel(session_id, student_id=101)
```

Run from the project root, with `src` on the module path:

```bash
PYTHONPATH=src python3 -c "from tutorlink import BookingService; print('import ok')"
```

## Testing

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Test cases are documented in `tests/test-cases.md`, the plan in `tests/test-plan.md`, and the latest results in `tests/test-results.md`. Defects are logged in `tests/defect-log.md`.

Security tests for the risks in `docs/phase-3/security-assessment.md` run separately:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests/security -v
```

Tests marked as expected failures confirm known gaps. When a mitigation lands, its test reports an unexpected success, and the decorator must be removed.

## Project layout

```
tutorlink/
├── README.md
├── docs/phase-2/feature-design.md   Design: components, data model, sequences
├── src/tutorlink/                    Prototype source
│   ├── __init__.py
│   └── booking.py
└── tests/
    ├── test_booking.py               Automated tests (TC-001 to TC-007)
    ├── test-plan.md
    ├── test-cases.md
    ├── test-results.md
    └── defect-log.md
```

## Known limitations

- Times are local and naive. A production build should store UTC.
- Tutor and room ids are not checked against reference tables, because none exist yet.
- No role check: any caller that knows a session id and the owner's student id can cancel it. Phase 1 requirement FR-001 must be wired in before exposure.
- Sessions must start on a whole hour. Half-hour sessions would need a different overlap rule.
- No email confirmation, search, or check-in in this prototype.
