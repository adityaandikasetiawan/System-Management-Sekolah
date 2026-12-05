# v0.37.3 — PPDB & CMS integration hardening
Legacy POST /admissions validates published unit, normalized name (2–150 characters), phone, and potential duplicate active application by unit, normalized name and phone within BEGIN IMMEDIATE. Legacy PATCH restricts acceptance/rejection to administrators and blocks changes to enrolled applications. Managed PPDB remains unchanged; legacy admin acceptance without verification remains supported for compatibility. CMS source unchanged; publication and media regression tests passed. Duplicate detection is heuristic, not identity verification, and legacy flow has no period or consent validation. Cross-flow duplicate checking from managed endpoint, public form integration, notification identity, enrollment after transfer, full browser/UAT and all-route security audit remain pending. No new API operations.

....                                                                     [100%]
4 passed in 7.68s
