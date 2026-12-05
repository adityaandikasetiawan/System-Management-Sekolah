# Offline migration preparation — not an automatic PostgreSQL migration

The application runtime in this release still uses SQLite. The included `backend/postgresql_schema.sql` is an **incomplete historical target schema**, not a complete schema for all current tables. **Do not run it against a live database or claim the runtime has been migrated.**

## Prepare a consistent offline snapshot

1. Stop the backend and any writers. Back up the SQLite database file and retain an untouched copy.
2. Run `python migration/export_sqlite.py --sqlite backend/edusphere.db --out private-export` from the project root, using the actual configured `SMS_DB` path.
3. Run `python migration/verify_export.py private-export`. Compare row counts and SHA-256 hashes with the manifest.
4. Store the exported files offline in an encrypted location. **They contain sensitive personal information, including password hashes and session hashes.** Do not upload them to public repositories.
5. On the offline migration machine, design and apply the **complete** PostgreSQL schema, including `academic_classes`, `notices`, all unit/CMS tables, constraints, foreign keys, sequences, and indexes. Import tables in dependency order. Reconcile every table count and financial total; test all role-scoped endpoints.
6. Invalidate all old sessions after migration. Run UAT and security checks against the PostgreSQL-backed application before cutover.

**Blocker:** A PostgreSQL adapter and full transactional data-access layer are not implemented in this release. The export is a preparation and integrity check, **not** a one-command cutover. Offline migration without verification is unsafe, particularly for payments, user accounts and student records.
