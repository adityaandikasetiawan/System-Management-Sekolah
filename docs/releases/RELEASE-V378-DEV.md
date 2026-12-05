# v0.37.8-dev — targeted authentication gap remediation


## v0.37.8-dev — Password recovery and audit workspace
FR-63 email recovery and FR-64 administrator reset implemented and targeted backend tested using mock delivery. FR-81 audit filters wired to workspace. 409 live API operations; 102/104 FR have related evidence references, not full acceptance. FR-49 and FR-76 remain unmapped. Two additive SQLite tables; PostgreSQL and live SMTP/browser/UAT pending. See `docs/PASSWORD-RECOVERY-V378.md`, `audit/BACKLOG-V378.csv` and `audit/TEST-V378.txt`.

Nine selected pytest tests passed in 15.17 s. Historical V377 route inventory retained; exact live V378 inventory verified. Source-level workspace checks and Node syntax passed. Live delivery and browser UAT not tested. Full release scope remains partial; next patch should address FR-49 and FR-76 before QA.
