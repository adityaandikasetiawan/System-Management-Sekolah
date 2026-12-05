# Notification Center v0.35.0

All ten authenticated roles have an in-app inbox. Published announcements within their Jakarta date range are resolved from calendar_entries, filtered by current role and unit; students and parents require current active student associations (guardian unit must match student unit). The inbox shares calendar_entry_reads; archived and expired announcements disappear. Admin global scope still respects announcement target. Preferences hide announcements in this inbox only. Read-all affects currently eligible visible notifications, including beyond the current page.

GET /api/v1/notifications?offset=0&limit=50&unread_only=false returns items, total and unread; GET/PUT /preferences; POST /read-all; POST /{notification_id}/read. IDs have a: or e: prefixes. Mutations use existing authentication/CSRF infrastructure. Responses containing notification data use no-store. Frontend badge refreshes on login and inbox actions, not live polling.

Internal enqueue(c,recipient_id,unit_id,event_key,category,title,body,created_at) deduplicates on recipient/event key; callers must validate domain recipient access. No public send API. No domain event producers enabled in this release; stored events restricted to non-student/parent recipients in current unit until object-level revalidation adapters exist. Categories are code-defined. No external delivery, retries, per-category preferences, expiration policy, or scheduler. Inbox currently materializes eligible rows before pagination; optimize for high volume before production. Browser/UAT and full regression remain pending. SQLite development only.

## v0.35.0 test evidence
2 targeted integration tests passed in 6.77s; node syntax and Python compilation passed.
