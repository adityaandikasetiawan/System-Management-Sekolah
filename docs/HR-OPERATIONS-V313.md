# HR Operations & Reporting v0.31.3-dev

## Usage
Admin/admin_unit creates a unit category; active linked employees or administrators submit requests. A different administrator approves or rejects pending requests. An administrator assigns an active same-unit employee and a future or current Jakarta deadline. The assigned active employee or administrator completes the request; administrators can cancel pending, approved or assigned requests. Reasons and state transitions are recorded. No reassign/reopen or automatic notification yet. The workspace uses IDs and lists; pagination is available in API only. No automatic procurement or accounting postings.

## Reporting
Administrators select unit and inclusive date range (maximum 366-day difference). JSON and Excel contain Employees (current unit roster regardless of period), Attendance (recorded days in period), Summary (employee-level recorded days and late minutes, not inferred absences), Leaves and Contracts (overlapping periods, full original duration/status; not prorated). Select a calendar month for monthly aggregates. Up to 10,000 rows per sheet; excessive reports rejected. Historical employee identity snapshots and point-in-time consistency across queries are not guaranteed. Text Excel cells are explicitly typed. No sensitive leave reason or private document contents included.

## Scope and limits
Three SQLite tables, eight API operations, unit and request-object RBAC. Existing HR legacy untouched. No PostgreSQL execution, full regression, browser/UAT, automated notification, file attachments, procurement integration, or independently reviewed completion. Category editing/archival and reassignment remain pending. HR features are extension requirements outside original 104 FR.
