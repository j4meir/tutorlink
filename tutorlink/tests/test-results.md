# Test Results: Session Booking with Conflict Detection

**Run date:** 26 December 2026. **Environment:** Python 3.13.18, Linux, SQLite (bundled).
**Command:** `PYTHONPATH=src python3 -m unittest discover -s tests -v`

## Summary

| Measure | Result |
| --- | --- |
| Test cases | 7 (TC-001 to TC-007) |
| Test methods | 9 |
| Passed | 9 of 9 |
| Failed | 0 |
| Blocked | 0 |
| Full-suite repeat runs | 10 of 10 passed |

## Console output (verbose run)

```
test_valid_booking_is_stored_as_booked (test_booking.TC001_ValidBooking.test_valid_booking_is_stored_as_booked) ... ok
test_second_booking_for_same_tutor_is_rejected (test_booking.TC002_TutorDoubleBooking.test_second_booking_for_same_tutor_is_rejected) ... ok
test_second_booking_in_same_room_is_rejected (test_booking.TC003_RoomDoubleBooking.test_second_booking_in_same_room_is_rejected) ... ok
test_simultaneous_requests_for_one_slot_book_exactly_once (test_booking.TC004_ConcurrentBooking.test_simultaneous_requests_for_one_slot_book_exactly_once) ... ok
test_rebooking_succeeds_after_cancellation (test_booking.TC005_CancellationFreesSlot.test_rebooking_succeeds_after_cancellation) ... ok
test_non_positive_or_boolean_ids_are_rejected (test_booking.TC006_InputValidation.test_non_positive_or_boolean_ids_are_rejected) ... ok
test_start_not_on_whole_hour_is_rejected (test_booking.TC006_InputValidation.test_start_not_on_whole_hour_is_rejected) ... ok
test_timezone_aware_start_is_rejected (test_booking.TC006_InputValidation.test_timezone_aware_start_is_rejected) ... ok
test_cancelling_someone_elses_session_is_refused (test_booking.TC007_UnauthorizedCancellation.test_cancelling_someone_elses_session_is_refused) ... ok

----------------------------------------------------------------------
Ran 9 tests in 0.097s

OK
```

## Per-case status

| Test Case ID | Status | Notes |
| --- | --- | --- |
| TC-001 | Pass | |
| TC-002 | Pass | |
| TC-003 | Pass | |
| TC-004 | Pass | 20 of 20 rounds: exactly one booking per slot |
| TC-005 | Pass | |
| TC-006 | Pass | Three sub-cases |
| TC-007 | Pass | |
