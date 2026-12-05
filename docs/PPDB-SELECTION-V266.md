# PPDB selection workflow
1. Open workspace > PPDB as admin. Create period and quota; add requirements (required 1 or optional 0) and criteria with weights totaling 100. Configuration is add-only in this release.
2. Open public portal #/ppdb. Register using synthetic test data and save application ID and tracking secret privately. Use the document form to list requirements and upload JPEG/PNG (2 MiB max). Rejected images may be resubmitted (5 versions maximum).
3. Staff opens checklist in workspace, opens image via authenticated session and approves/rejects each pending image. Complete application verification after all mandatory items approved.
4. Enter each criterion score (integer 0–100). Ranking is weighted sum / 100; ties display in application-ID order. Administrator decides acceptance or rejection; ranking is advisory, quota and completed scores are enforced. Enroll using the existing active-year workflow.
5. See API-INVENTORY-V266.csv for routes. Upload uses raw bytes and X-Tracking-Code header; public checklist POST accepts tracking_code JSON. Never log tracking secrets or use real applicant data in dev.
