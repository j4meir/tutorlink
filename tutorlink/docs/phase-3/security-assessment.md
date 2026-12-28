# Security Assessment: Session Booking with Conflict Detection

**Feature under assessment:** the Phase 2 prototype, `src/tutorlink/booking.py` (FR-003, US-003).
**Method:** code review against the design, static analysis with Bandit 1.x on Python 3.13, and security tests in `tests/security/test_security_risks.py`.
**Scoring:** Risk score = Likelihood x Impact, each on a 1 to 5 scale. Bands: Low 1 to 4, Moderate 5 to 11, High 12 to 19, Critical 20 to 25.

## Scan and test evidence

| Check | Scope | Result |
| --- | --- | --- |
| Bandit static analysis | `src/` and `tests/`, 261 lines | 0 issues (Low, Medium, High all 0) |
| Phase 2 unit tests | `tests/` | 9 of 9 pass |
| Security tests | `tests/security/` | 1 pass (control), 4 expected failures that confirm RISK-001, -002, -003, -005 |
| Default database file mode | Created by `BookingService` in a temp folder | `0644`: readable by group and other users |
| Software composition analysis | Runtime dependencies | None; only the Python standard library is used. No advisory scan run yet. |

## Risk register

| Risk ID | Risk name | Affected component | SDLC phase | Requirement | Vulnerability | Threat | Likelihood | Impact | Score | Severity | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| RISK-001 | Cancellation without identity | `BookingService.cancel` | Design | FR-001, NFR-001 | `cancel` trusts a caller-supplied `student_id`. No authentication binds the caller to the id. | Anyone who knows a student id cancels that student's sessions, freeing slots and disrupting attendance. | 4 | 4 | 16 | High | Confirmed (SEC-001) |
| RISK-002 | Unchecked reference ids | `BookingService.book` | Implementation | FR-003 | Ids are checked for type and sign, not existence. No tutor or room tables exist. | Bookings reference nonexistent rooms or tutors, which corrupts usage counts and confuses students. | 4 | 2 | 8 | Moderate | Confirmed (SEC-002) |
| RISK-003 | Database file readable by others | SQLite file created at runtime | Deployment | NFR-001 | File created with mode 0644 by default. Session records link students, tutors, and times. | Other local accounts read help-seeking records. | 3 | 4 | 12 | High | Confirmed (SEC-003) |
| RISK-004 | Unmanaged runtime and library updates | Python 3.13 interpreter, bundled SQLite | Operations and maintenance | NFR-001 | No process tracks advisories for the interpreter or SQLite. | A known vulnerability in SQLite or Python is exploited before the project updates. | 2 | 3 | 6 | Moderate | Potential |
| RISK-005 | Slot hoarding and writer contention | `BookingService.book`, transaction | Design | FR-003, NFR-002 | No limit on active bookings per student. Each booking holds SQLite's single write lock. | One student holds many slots, blocking others and slowing booking for everyone. | 3 | 3 | 9 | Moderate | Confirmed (SEC-004) |
| RISK-006 | Database detail in error chains | `BookingService.book` exception handling | Implementation | NFR-001 | `ConflictError` chains the raw `sqlite3` exception with `from exc`. | A future web layer that returns exception text exposes schema or driver details. | 2 | 2 | 4 | Low | Potential (not yet tested) |

## SDLC classification

| SDLC phase | Risks | Reason |
| --- | --- | --- |
| Requirements | None directly | FR-001 (authentication) was specified in Phase 1 but not designed, so RISK-001 is traced to design. |
| Design | RISK-001, RISK-005 | Identity and rate limits are absent from the design. |
| Implementation | RISK-002, RISK-006 | Validation and error handling are incomplete in code. |
| Testing | Contributes to all | Phase 2 tests did not include misuse cases, which is why these risks were not caught earlier. |
| Deployment | RISK-003 | File permissions depend on the host and the default umask. |
| Operations and maintenance | RISK-004 | Updates and advisory monitoring are not yet defined. |

## Mitigation register

| Mitigation ID | Associated risk | Mitigation | Implementation approach | SDLC phase | QA integration | Emerging technology | Supporting evidence | Expected risk reduction | Residual risk | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MIT-001 | RISK-001 | Bind the acting student to the authenticated session | Remove `student_id` from `cancel`. Read identity from the SSO session and check ownership in the `UPDATE` query. Express the rule as policy. | Design and implementation | SEC-001 becomes a passing test. TC-007 remains as a regression test. | Policy as Code | OWASP (2021), A01 Broken Access Control | Likelihood 4 to 1 | Low (depends on SSO correctness) | Proposed |
| MIT-002 | RISK-002 | Enforce reference integrity | Add `tutors` and `rooms` tables. Foreign keys are already enabled by `PRAGMA foreign_keys = ON`. Check existence in `book`. | Implementation | SEC-002 passes. Add a foreign-key test. | None | MITRE (n.d.), CWE-20 Improper Input Validation | Likelihood 4 to 1 | Low | Proposed |
| MIT-003 | RISK-003 | Restrict and encrypt the database | Create the file with mode 0600 in a private data directory, and enable encryption at rest. Store student ids, not names. | Deployment | SEC-003 passes. A deployment check verifies file mode and volume encryption. | Infrastructure as Code | NIST (2007), SP 800-111 storage encryption | Likelihood 3 to 1 | Low to moderate | Proposed |
| MIT-004 | RISK-004 | Track dependencies and patch on a schedule | Generate a software bill of materials in CI. Run an advisory scanner on each build. Set a patch deadline by severity. | Operations and maintenance | CI fails on known high-severity advisories. | SBOM | NIST (2022), SP 800-218 Secure Software Development Framework | Likelihood 2 to 1 | Low | Proposed |
| MIT-005 | RISK-005 | Limit active bookings and record audit events | Cap active future bookings per student (for example, 3) inside the booking transaction. Write an audit row for each book and cancel. | Design and implementation | SEC-004 passes. A load test checks lock wait time. | AI-assisted security monitoring | OWASP Foundation (n.d.), Automated Threats to Web Applications | Likelihood 3 to 2 | Low to moderate | Proposed |
| MIT-006 | RISK-006 | Hide database detail from callers | Convert database errors to domain errors at the service boundary. Log details server-side. Use `raise ... from None` on the public path. | Implementation | A unit test confirms that public error text contains no `sqlite` text. | Automated security testing | OWASP (2021), A05 Security Misconfiguration | Impact 2 to 1 | Low | Proposed |

## Verification matrix

| Risk ID | Mitigation ID | Verification method | Expected outcome | Verification status |
| --- | --- | --- | --- | --- |
| RISK-001 | MIT-001 | SEC-001 and TC-007 | Cancel with only the victim's id is refused | Planned (test in place as expected failure) |
| RISK-002 | MIT-002 | SEC-002 | Nonexistent tutor and room are refused | Planned (test in place as expected failure) |
| RISK-003 | MIT-003 | SEC-003 and deployment check | Database file mode is 0600 | Planned (test in place as expected failure) |
| RISK-004 | MIT-004 | Advisory scan in CI | No unresolved high-severity advisories | Planned |
| RISK-005 | MIT-005 | SEC-004 and load test | Limit enforced; lock wait within target | Planned (test in place as expected failure) |
| RISK-006 | MIT-006 | Unit test on public error text | No `sqlite` text in public errors | Planned |

Bandit (0 issues) supports the code-level review. It is not a mitigation.

## Security traceability

| Requirement ID | User story ID | Affected component | Risk ID | Mitigation ID | Verification method | Status |
| --- | --- | --- | --- | --- | --- | --- |
| FR-001 | US-001 | `BookingService.cancel` | RISK-001 | MIT-001 | SEC-001, TC-007 | Confirmed gap; planned |
| NFR-001 | US-001 | Database file and error path | RISK-003, RISK-006 | MIT-003, MIT-006 | SEC-003, unit test | Confirmed and potential; planned |
| FR-003 | US-003 | `BookingService.book` | RISK-002, RISK-005 | MIT-002, MIT-005 | SEC-002, SEC-004 | Confirmed gaps; planned |
| NFR-002 | US-003 | Booking transaction | RISK-005 | MIT-005 | Load test | Planned |

## Emerging technology

Policy as Code, using Open Policy Agent and Rego, is the emerging technology selected for MIT-001 and MIT-002. See the technology impact analysis in the technical security report.
