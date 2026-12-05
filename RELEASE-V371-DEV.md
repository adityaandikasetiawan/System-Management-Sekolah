# v0.37.1-dev — Academic integration hardening (partial)

Legacy individual attendance and grade creation now check active student status inside a BEGIN IMMEDIATE transaction. Legacy grade correction rejects inactive students. Batch attendance already enforced active roster. Existing historical reads remain unchanged. Tests verify active writes, inactive rejection, teacher class/unit restrictions, monthly attendance, average grade, and preservation of records. Academic reports and batch/correction regression passed.

Known baseline regression: test_academic_unit_transfer_v2417 fails on finance/payments historical receipt visibility after transfer. Reproduced independently on v0.37.0 working tree. Do not relax cross-unit authorization; a verified transfer-history authorization design is needed in finance phase. Full academic lifecycle, linked grade pathways, historical correction workflow, browser/UAT and all other backlog remain open. This is a development release, not completion of academic FRs.

Test result: 3 passed, 1 failed in 11.50s. See audit/TEST-V371.txt. No new routes; inventory retained at 406.
