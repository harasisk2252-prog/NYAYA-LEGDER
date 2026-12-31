# Troubleshooting

## API cannot connect to the database

- Local default: SQLite file `nyaya.db` in the current working directory.
- Docker Compose: use host `db` from the API container; use `localhost:5432` from host tools.
- Check `NYAYA_DATABASE_URL` and `docker compose ps`; the API waits for PostgreSQL health before starting.

## Browser reports a network or CORS error

- Start the API on port 8000 and Vite on port 5173; the Vite dev server proxies `/api` and `/health`.
- If using `VITE_API_URL`, set `NYAYA_CORS_ORIGINS` to that browser origin and restart the API.

## `401 Invalid or expired session`

Sign in again. Sessions expire after `NYAYA_SESSION_TTL_SECONDS` (one hour by default) and there is no refresh route yet.

## `409` on a retried write

Reuse the same idempotency key only with the original body. A reused key with changed input is rejected. An invoice number or credit-note number is also unique within its organization.

## Allocation or credit note returns `422`

The request may exceed the unapplied receipt or invoice outstanding balance, may use a different customer, or may have a currency different from the organization. Read `/api/v1/invoices` and `/api/v1/payments` for current derived balances.

## Frontend dependency installation cannot reach npm

`npm install` needs access to the configured npm registry. The frontend build was not verified in the restricted development environment; CI installs dependencies on Ubuntu and runs typecheck/build.
