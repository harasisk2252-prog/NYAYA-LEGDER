# Progress checkpoint

**Checkpoint:** 2026-11-22 — Phase 0 repair milestone complete; stopped before the next Phase 1 milestone.

## Latest milestone

- Added economical milestone rules to AGENTS.md. Preserve existing implementation; no subagents or broad rewrites.
- Credit-note request identity now fits VARCHAR(64), includes the invoice identity, and still recognizes legacy SQLite retry hashes. Regression coverage rejects changed invoice/body inputs.
- Replaced mutable metadata bootstrap with explicit frozen baseline DDL and additive 0002_payment_reversals migration.
- Inspected unversioned local nyaya.db: schema matched the frozen baseline exactly. Created backups/nyaya-before-phase0-20261122T120737.db, stamped baseline, and upgraded to head. Schema now matches application models; existing data was checked against the backup.
- Installed frontend dependencies, added package-lock.json, and switched CI to npm ci. Typecheck and production build pass.
- Added migration tests for fresh schema, upgrade/downgrade round trip, existing payment preservation, and PostgreSQL offline SQL generation.
- No deployment, commit, bank connection, or paid service use.

## Implemented

- FastAPI application with `/api/v1` routes, health checks, CORS configuration, security headers, and OpenAPI metadata.
- React + TypeScript + Vite workspace with organization-authenticated financial overview, real API queries, create customer/invoice/payment forms, and receipt allocation.
- GitHub Actions workflow for backend checks plus frontend dependency install, typecheck, and production build.
- INR amounts are returned as decimal strings; frontend aggregations use `BigInt` paise to avoid floating-point balance math. Chart coordinates use numeric values for plotting only.
- Owner registration, organization creation, scrypt password hashing, and expiring signed bearer sessions.
- Organization membership scope checks and write-role enforcement.
- Customer, INR invoice, receipt, payment allocation/reversal and payment reversal, and credit-note create/reversal APIs.
- Credit adjustments remain separate from cash-paid amounts and post to a contra-revenue account.
- Derived invoice/unapplied balances, idempotency checks, audit events, and double-entry posting.
- Development SQLite and PostgreSQL deployment wiring with Docker Compose and frozen Alembic migrations.
- Architecture, project plan, decisions, research, and test-result documents.
- Thirteen checks covering financial conservation, over-allocation, idempotency, reversals, authentication, tenant isolation, OpenAPI, production configuration, and migrations.

## Not implemented yet

Invoice line items, general adjustments, bank-statement import, documents, OCR, extraction review, reconciliation suggestions, evidence graph, forecast/model pipeline, simulation, dispute workspace, PDF reports, copilot, notifications, background jobs, and 10k benchmark are not implemented. Do not claim those features exist.

## Verification performed

- `python -m pytest -q` — 13 passed on 2026-11-22.
- `python -m compileall -q backend tests` — passed.
- Frontend dependency installation, `npm run typecheck`, and `npm run build` — passed after authorized network retry. Build warns about an 824.42 kB JavaScript chunk.
- `npm audit --json` — one high-severity Zod advisory (GHSA-mrhx-c7xc-m3w5). Fix requires a Zod major-version upgrade and compatible resolver verification; no force upgrade performed. Recharts 2 also reports upstream deprecation.
- PostgreSQL migrations render successfully offline; live PostgreSQL migration/concurrency tests have not run.
- Docker is not available in the current environment, so Compose was not started.
- HTTP `TestClient` was attempted but the local Windows Python 3.14 asyncio runtime blocked while creating a socket pair. Tests exercise the actual route handlers against temporary SQLite databases directly; HTTP serialization, middleware, and browser integration still need CI verification on Linux.

## Resume next

1. Next bounded Phase 1 milestone: verify register → customer → INR 1,000 invoice → INR 600 receipt → allocation → INR 400 outstanding through HTTP and browser. Preserve completed work.
2. Add tenant-scoped aggregate totals independent of the 500-record list limit, with >500-record coverage, and label reversed receipts in the UI.
3. Follow-up dependency maintenance: resolve the Zod advisory with compatible form-resolver versions and regression checks. Do not run npm audit fix --force blindly.
4. Later: live PostgreSQL migration/concurrency tests and bundle-size refinement. Disputes, ingestion, AI, forecasts, and deployment remain deferred.

Recommended next model: an available economical coding model for the bounded UI/API integration work; stronger reasoning only if migration or accounting concurrency problems arise. These instructions are not a billing limit.

Migration caution: fresh databases use `python -m alembic upgrade head`. Do not blindly stamp other existing databases. Compare their schema with the relevant frozen revision, back up records, and plan a specific upgrade. A database created by the former mutable bootstrap may already contain reversal columns even if stamped 0001; inspect it before applying 0002. Development create_all does not migrate existing tables.
