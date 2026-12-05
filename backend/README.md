# EduSphere SMS backend development foundation

Run from `backend/`: `pip install -r requirements.txt && uvicorn main:app --reload`.
Open `http://127.0.0.1:8000/docs` for interactive API documentation.
Create first admin with `POST /setup?username=admin&password=YOUR_LONG_PASSWORD` exactly once; then log in using `/auth/login` and use returned Bearer token.
Database is SQLite for local development; production target remains PostgreSQL. UI starter is not yet connected to this API.

Implemented backend endpoints: initial admin setup, login/session, student listing/creation, attendance upsert/list, grade creation/list, invoices and partial payments, PPDB submission/decision, audit log, health.

NOT IMPLEMENTED / NOT PRODUCTION READY: full FR-01..FR-104 coverage, server-side teacher class ownership, parent account provisioning, user CRUD, account lockout, reset password, production authentication controls, CSRF/CORS policy, rate limiting, PostgreSQL migrations, online payment signature verification, file uploads, reporting PDF/Excel, scheduling, WhatsApp, SMS/email, real e-learning, exams, library, BK, deployment, backup, load testing, and completed UAT. Do not put real student data into this development service.
