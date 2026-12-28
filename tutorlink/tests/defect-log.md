# Defect Log: Session Booking Prototype

| Issue ID | Description | Associated Test Case | Severity | Proposed Resolution | Resolution Status |
| --- | --- | --- | --- | --- | --- |
| DEF-001 | Test code for TC-004 assigned the round's start time twice. The first assignment was overwritten immediately, so it had no effect, but it made the intent unclear. Found during self-review before the first run. | TC-004 | Low | Keep one assignment that gives each round a unique slot (day = 4 + round // 10, hour = 8 + round % 10). | Resolved |

No defects were found in the booking logic during the test runs. Ten repeated full runs were all green.

## Open quality concerns (not defects)

| Concern | Impact | Planned handling |
| --- | --- | --- |
| No time zone handling; local naive times are stored. | Sessions could be shown at the wrong time for users in another zone. | Store UTC in a later sprint (see limitations in the design document). |
| Room and tutor ids are not checked against tables. | Bookings for nonexistent ids are accepted. | Add reference tables with the Phase 1 user management work. |
| Only the conflict check is covered for cross-student access; no role check exists yet. | Any caller with the session id and the owning student id can cancel. | Wire FR-001 role checks before exposing the API. |
