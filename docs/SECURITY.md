# Security notes (v0.1)

## Implemented

- Standard-library scrypt password hashing with a random salt.
- Expiring HMAC-SHA256 signed bearer sessions; signature comparison uses constant-time comparison.
- Parameterized SQL through SQLAlchemy; request data passes Pydantic validation.
- Organization membership checks on protected APIs and organization-scoped queries for financial records.
- Role checks for ledger writes (`owner`, `finance_manager`, `accountant`).
- Same-transaction audit events for customer and financial write operations.
- Secure response headers and explicit CORS origin configuration.
- Production settings reject SQLite and the built-in development session secret.
- Production settings reject runtime schema creation so migrations remain an explicit deployment step.

## Known gaps

- Browser sessions are held in `sessionStorage`; production should move to secure, HttpOnly, SameSite cookies with CSRF protections.
- No session refresh, revocation, MFA, email verification, password reset, brute-force throttling, or invitation workflow.
- Owner registration currently permits open self-service signup.
- No upload path exists yet; upload MIME sniffing, antivirus scanning, size limits, object-store access controls, and retention workflows remain required before adding documents.
- No PostgreSQL row-level security policies. API membership filtering is the current tenant boundary.
- No DB-level aggregate trigger currently rejects an unbalanced journal entry written outside the API service.
- No structured request correlation IDs or secrets scanning in CI.

Use only fictional data in the current local demo. Do not deploy this v0.1 build for real customer financial data.
