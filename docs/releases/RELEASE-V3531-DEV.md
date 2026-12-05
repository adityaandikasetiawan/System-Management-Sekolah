# v0.35.3.1 Development release

# WhatsApp delivery v0.35.3.1 (development)
Independent opt-in generic daily digest using operator-verified E.164 contacts keyed by `user_id:username`. No private notification content is sent. Separate WA outbox/attempts/receipts; daily deduplication, opt-out cancellation, pre-send eligibility, maximum three tries for known safe failures, uncertain failures are not replayed. The `sent` outbox state means provider acceptance, not delivery; receipts record signed sent/delivered/read/failed statuses independently. Only matched provider IDs are retained; early callbacks arriving before the provider ID is saved may be dropped. Uncertain/stuck jobs need manual investigation; reconciliation is pending. No inbound chat handling.

## Configuration (disabled by default)
```env
NOTIFY_WA_ENABLED=0
NOTIFY_WA_GRAPH_VERSION=
NOTIFY_WA_PHONE_ID=
NOTIFY_WA_TOKEN=
NOTIFY_WA_TEMPLATE=
NOTIFY_WA_LANGUAGE=id
NOTIFY_VERIFIED_PHONES={}
NOTIFY_WA_VERIFY_TOKEN=
NOTIFY_WA_APP_SECRET=
```
Set a supported Graph API version, configured business phone ID, token and approved generic template with no parameters. Independently verify phone ownership and consent before setting mapping. Do not commit secrets. Enable worker only after validation. Run `cd backend && python whatsapp_worker.py` via an operator-configured scheduler (not installed by this release). Webhook callback: `/api/v1/whatsapp-delivery/webhook` over HTTPS; GET challenge token and POST HMAC-SHA256 over raw body. Only configured phone ID and known provider message IDs are accepted. Receipts are deduplicated by provider ID/status; raw payload is not retained. Configure reverse proxy size/rate limits and redact verification-token query strings from access logs.

## API
GET/PUT `/api/v1/whatsapp-delivery/preferences` (own user); GET `/summary` and `/log` (admin only; latest 100 rows without contacts or message content); GET/POST `/webhook` (provider authentication, not user JWT). Workspace inbox includes WA preference toggle. Email APIs remain unchanged.

## Evidence and limitations
Four pytest tests passed; WhatsApp transport mocked, no external message sent. Live Meta credentials, approved template, contact verification workflow, production webhook setup, scheduler deployment, admin UI, HTML email, retry reconciliation, stale sending recovery, load/browser/UAT pending. No guarantee of live compatibility until tested with provider. SQLite development only. Email/WA can both send a daily digest if opted into both.

Test evidence: audit/TEST-V3531.txt. API inventory: 403 operations.
