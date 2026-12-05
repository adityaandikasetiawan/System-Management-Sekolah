# HR documents and contracts v0.31.2-dev
Admin and admin_unit manage records via Dokumen & Kontrak Pegawai. Select employee ID to list contracts and documents. Add non-overlapping dated contracts using a unique reference per employee. Days until end are calculated using Jakarta date. Upload PDF up to 2 MiB, maximum 100 documents per employee; categories contract, identity, certificate, other. Downloads are authenticated attachments and audited. Historical unit ownership is preserved; unit admins need both current employee scope and historical record scope. No public access. Contract records are append-only; correction/termination workflow, notification, encryption at rest, malware scanning, retention, operational requests and aggregate HR reporting remain pending. PDF checks are signature/EOF only, not safe-content verification. Do not upload real confidential documents to this development environment. No production migration performed.

## Verification
..                                                                       [100%]
2 passed in 5.78s
