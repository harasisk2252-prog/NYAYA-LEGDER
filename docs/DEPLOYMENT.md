# Deployment preparation

## Local container stack

`docker compose up --build` starts PostgreSQL 16 and the API. Configure `POSTGRES_PASSWORD` and `NYAYA_SESSION_SECRET` in the shell first. A local demo secret is supplied only as a development fallback. Docker was unavailable in the build environment, so this stack is not verified here.

## Production preparation checklist

The current checkpoint is not ready for production customer data. Before deployment:

1. Generate and review a frozen PostgreSQL Alembic baseline; stop using the metadata-driven bootstrap revision.
2. Set `NYAYA_ENV=production`, `NYAYA_AUTO_CREATE_SCHEMA=false`, a random `NYAYA_SESSION_SECRET` with at least 32 characters, a PostgreSQL URL, and exact trusted CORS origins.
3. Run `alembic upgrade head` as a separate release step.
4. Configure TLS, managed secret storage, database backups/restore drills, log retention, request limits, alerting, and operational ownership.
5. Replace browser `sessionStorage` bearer tokens with a secure session design, add revocation/MFA/rate limiting, and complete tenant/RBAC security review.
6. Run Linux HTTP tests, browser tests, PostgreSQL concurrency checks, migration checks, and the 10k synthetic-data benchmark.
7. Review applicable privacy, data retention, and regulatory obligations with qualified professionals before accepting real records.

No public deployment is performed by the repository setup.
