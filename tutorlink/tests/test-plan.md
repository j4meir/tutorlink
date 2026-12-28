# Test Plan: Session Booking with Conflict Detection

## Objective

Verify that the prototype meets FR-003 (functional correctness) and that it is reliable under concurrent booking and rejects invalid input (quality attributes).

## Scope

In scope: `BookingService.book`, `cancel`, `get`, `count_active`, and the input validators. Out of scope: user interface, login, performance under load, and email.

## Approach

| Process | Purpose | Key question |
| --- | --- | --- |
| Verification | Confirm the code matches the design in `docs/phase-2/feature-design.md`. | Are we building the product correctly? |
| Validation | Confirm a student can book, be refused on conflicts, and cancel. | Are we building the correct product? |

## Tools

Python 3.13 with the standard-library `unittest` framework and `sqlite3`. No third-party packages are used. Each test writes to its own temporary SQLite file, so tests do not share state.

## Coverage

| Area | Test cases |
| --- | --- |
| Functional correctness (FR-003) | TC-001, TC-002, TC-003, TC-005 |
| Reliability under concurrency | TC-004 |
| Input validation | TC-006 |
| Unexpected user behavior | TC-007 |

## Entry and exit criteria

- Entry: the prototype and tests are in the repository, and Python 3.10 or later is installed.
- Exit: all seven test cases pass on three consecutive full runs, and every failure has a logged defect with a status.

## Environment

Linux workspace, Python 3.13.18, SQLite bundled with Python. Tests run with `PYTHONPATH=src python3 -m unittest discover -s tests -v`.

## Risks to testing

- Concurrency tests can pass by chance. TC-004 therefore runs 20 rounds, and the full suite was run 10 additional times.
- SQLite locking differs from a server database. Results apply to the prototype, not to a PostgreSQL deployment.
