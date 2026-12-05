# Baituljannah v0.11 — Unit CMS Page Builder

## Implemented in this package
- Rebranded public-facing UI, page titles and API title to **Baituljannah**. Historical documents and legacy internal identifiers may still reference EduSphere; database compatibility is retained.
- Responsive unit CMS at `/site/cms.html` with login, page creation, draft editing, ordered sections (hero, text, features, gallery, CTA, FAQ), theme color, preview, publication and unpublication.
- Unit-scoped CMS API. Only `admin` and the assigned `admin_unit` can edit pages. Public endpoints serve only published pages of published units. Editing a published page moves it back to draft (no public preview of unpublished changes).
- Public page renderer at `/site/unit-page.html?unit=unit-slug&page=page-slug` and linked unit pages in the existing portal.
- HTML escaping on public renderer, limited block schemas and URL validation. Audit events for create/edit/publish/unpublish.
- Added unit isolation and publish regression test. Existing tests preserved.
- Existing audit and FR trackers copied into `audit/` unchanged as historical baseline; they are **not** evidence that 104 FR are complete.

## Run
`cd backend && SMS_COOKIE_SECURE=0 uvicorn main:app --reload` (local HTTP only). Visit `http://127.0.0.1:8000/site/cms.html`. An administrator must first create and publish units and provision admin_unit users via existing APIs. For production, HTTPS and secure cookies are mandatory.

## Still NOT production-ready (release blockers)
- SQLite remains the runtime. PostgreSQL offline export exists, but full import/rollback/runtime adapter not complete.
- 104 FR are NOT all implemented or validated. The v0.10 FR tracker is an old baseline, not a fresh completion count.
- Payment gateway integration, webhook signature validation and settlement/reconciliation remain unfinished.
- End-to-end RBAC audit, SAST/dependency scanning, penetration testing, real-device accessibility testing, disaster recovery drill and load testing remain unverified.
- The public portal still includes demonstration content for its default unit cards; replace it with full API-driven unit discovery before go-live.
- CMS uses HTTPS image URLs; production requires an approved media upload pipeline, moderation, storage and antivirus scanning.
- User-facing page builder is a structured block editor, not a drag-and-drop WYSIWYG editor.

**Production gate: BLOCKED.** Do not deploy this version with real student or financial data.
