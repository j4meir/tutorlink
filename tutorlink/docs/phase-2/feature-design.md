# Feature Design: Session Booking with Conflict Detection

**Requirement:** FR-003 (Phase 1). **User story:** US-003. **Related:** FR-001 (role checks, not yet wired), NFR-001 (data access).

## 1. Scope

The design covers one feature: a student books an open one-hour slot with a tutor in a room, and the system rejects a booking that overlaps another active booking for the same tutor or room. Cancellation is included because it frees slots. Login, search, check-in, and feedback are outside this prototype.

## 2. Component responsibilities

| Component | Responsibility | Depends on |
| --- | --- | --- |
| `BookingService` | Public interface. Validates input, runs the conflict check inside a write transaction, inserts or updates sessions, and reads sessions. | SQLite, `booking` validators |
| Input validators (`_validate_id`, `_validate_start`) | Reject non-positive or boolean ids, timezone-aware datetimes, and starts that are not on a whole hour. Run before any database access. | None |
| Persistence layer (`sessions` table, partial unique indexes) | Stores sessions. The indexes on active rows for (tutor, start) and (room, start) enforce the rule even if application code is bypassed. | SQLite 3 |
| Error hierarchy (`BookingError`, `InvalidSlotError`, `ConflictError`, `NotFoundError`) | Gives callers a distinct, catchable reason for each failure. | None |

## 3. Data model

```mermaid
classDiagram
    class Session {
        +int id
        +int tutor_id
        +int student_id
        +int room_id
        +str start_time
        +str status
    }
    class BookingService {
        +book(tutor_id, student_id, room_id, start) int
        +cancel(session_id, student_id) None
        +get(session_id) Session
        +count_active() int
    }
    class BookingError
    class InvalidSlotError
    class ConflictError
    class NotFoundError
    BookingError <|-- InvalidSlotError
    BookingError <|-- ConflictError
    BookingError <|-- NotFoundError
    BookingService ..> Session : returns
    BookingService ..> BookingError : raises
```

`status` is `booked` or `cancelled`. `start_time` is a local time string in `YYYY-MM-DDTHH:MM` form. Sessions are stored as rows, not as objects, so the database can enforce uniqueness.

## 4. Interaction sequence: successful booking

```mermaid
sequenceDiagram
    actor Student
    participant API as BookingService.book
    participant V as Validators
    participant DB as SQLite (sessions)
    Student->>API: book(tutor, student, room, start)
    API->>V: validate ids and start
    V-->>API: normalized start key
    API->>DB: BEGIN IMMEDIATE
    API->>DB: SELECT active row for tutor or room at start
    DB-->>API: no row
    API->>DB: INSERT session (status = booked)
    API->>DB: COMMIT
    API-->>Student: session id
```

Steps in words:

1. The caller passes tutor, student, room, and start to `book`.
2. The validators check each id and the start. Invalid input raises `InvalidSlotError` before the database is touched.
3. `book` opens a write transaction with `BEGIN IMMEDIATE`, which blocks other writers until commit.
4. It checks for an active booking with the same start time and either the same tutor or the same room.
5. If none exists, it inserts the row and commits. The new session id is returned.

## 5. Interaction sequence: conflicting booking

If step 4 finds a clash, `book` rolls back and raises `ConflictError`. If two writers race past step 4, the second `INSERT` violates a partial unique index. The `IntegrityError` is caught, the transaction is rolled back, and `ConflictError` is raised. The database, not the check, is the final guard.

## 6. Error handling

| Condition | Raised | Database effect |
| --- | --- | --- |
| Id is zero, negative, boolean, or not an integer | `InvalidSlotError` | None |
| Start is timezone-aware, or not on a whole hour | `InvalidSlotError` | None |
| Tutor or room already booked at the start | `ConflictError` | None, transaction rolled back |
| Race passes the check; unique index rejects insert | `ConflictError` | None, transaction rolled back |
| Cancel by a student who does not own an active session | `NotFoundError` | None |
| Unexpected exception mid-transaction | Original exception | Rolled back, then re-raised |

## 7. Architectural decisions

- **SQLite with the standard library.** No install is needed, so the prototype runs anywhere Python 3.10 or later is installed. PostgreSQL also supports partial unique indexes, so the same schema carries over to a server database.
- **Whole-hour slots.** Every session is one hour and starts on the hour. Under that constraint, overlap reduces to equal start times, so the rule stays simple and fast to index. Non-hour starts are rejected.
- **Two-layer conflict control.** The application check gives a clear error. The unique indexes make the rule hold under concurrency even if the check is skipped by a future code path.
- **Soft cancel.** Cancelled rows keep their history and are excluded by the partial indexes, so their slots become free without deleting data.

## 8. Known limitations

- Rooms and tutors are referenced by id only. There are no room or tutor tables, so the prototype does not check that ids exist.
- Local time is used with no time zone handling. A production build would store UTC and convert for display.
- The prototype does not send confirmation email. That belongs to the Phase 1 sprint backlog (T-09).
