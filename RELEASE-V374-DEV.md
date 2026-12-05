# v0.37.4-dev — LMS & Examination Integration
- Exam proctors may read/write attendance only for allocated room and current roster; administrator historical access remains. No historical snapshot or date-effective roster implemented.
- LMS grade revision validates existence of the grade and its academic assignment link before updating a published grade; invalid link returns 409 and rolls back revision. No automatic repair of existing inconsistent links.
- Six targeted integration/regression tests passed (17.61s); see audit/TEST-V374.txt. No new routes. Browser, full suite, UAT, bank soal/online exam engine and exam score publication remain pending. SQLite development only.
