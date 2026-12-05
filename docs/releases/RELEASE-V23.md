# Baituljannah v0.23 — UI Design System and Connected Entry Points

## Implemented
- Shared `design-system.css` across public portal, CMS, authenticated workspace, and unit pages.
- CMS inline live preview with safe DOM text rendering, existing backend save/publish workflow unchanged.
- Accessible skip-to-content links and keyboard focus treatments; reduced-motion preference.
- Root `index.html` routes to authenticated `workspace-v09.html` instead of disconnected illustrative demo.
- Public portal Workspace link routes to authenticated workspace.
- Workspace header includes CMS link; CMS still enforces admin/admin_unit authentication.

## Validation
- `node --check cms.js` and `node --check workspace-v09.js` passed.
- `python -m pytest -q`: 18 passed.

## Remaining blockers
- This is not a complete Magic Patterns integration or generated export: no Magic Patterns account/API was connected.
- Full 104-FR end-to-end coverage, CMS media security, complete role/endpoint test matrix, production integrations, real-device QA, payment gateway, notifications, backups, and deployment remain outstanding.
- The old `app.js` demo is retained as legacy source but is no longer the default landing page.
