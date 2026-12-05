# v0.37.0-dev — integration audit and targeted remediation

Baseline v0.36.1. Changes recovered from working directory and verified by rerunning four tests.

- Guardian relationship backfill runs only on initial table creation; unlink clears matching legacy pointer.
- Parent invoice scope checks current student unit and guardian link. Payment history checks transaction/invoice/student unit alignment for student and parent.
- GET /admissions requires authentication at middleware boundary; public POST unchanged.
- API version metadata updated. No route additions; inventory carried forward (406 operations).
- Register: 104 FR, 51 with recorded evidence, 53 without. Evidence count is not completion. FR-16 and FR-41 references updated.

## Verification
`python -m pytest -q tests/test_integration_v370.py tests/test_student_portal_v330.py tests/test_notification_center_v350.py tests/test_advanced_analytics_v361.py`

....                                                                     [100%]
4 passed in 13.21s


## Limitations
Targeted development tests only. Remaining routes, full FR verification, legacy data remediation, migration crash recovery, frontend browser tests, UAT and PostgreSQL deployment not completed. No production readiness claim. Existing invalid guardian links are not retroactively removed by this change.
