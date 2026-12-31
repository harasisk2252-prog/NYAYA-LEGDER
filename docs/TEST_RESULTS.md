# Test results

## 2026-11-22 Phase 0 repair milestone

- `python -m pytest -q` — **13 passed**, exit 0. Includes existing financial tests, 64-character credit-note hash and legacy retry compatibility, changed-input conflicts, three migration tests (fresh/round-trip schema, existing-payment preservation, PostgreSQL offline DDL).
- `python -m compileall -q backend tests` — passed.
- `npm install --fetch-retries=0 --fetch-timeout=20000` — sandbox DNS failed; authorized network retry succeeded and produced package-lock.json.
- `npm run typecheck` — passed, exit 0.
- `npm run build` — passed, exit 0; Vite reports an 824.42 kB JavaScript chunk (233.08 kB gzip), exceeding its 500 kB warning threshold.
- `npm audit --json` — completed via authorized network retry; exit 1, one high-severity Zod advisory, GHSA-mrhx-c7xc-m3w5 (oversized constrained collection validation). Reported fixed version requires a major upgrade. Deferred compatible Zod/resolver upgrade; do not consider dependency security checks clean.
- Local SQLite inspection — no Alembic revision and missing payment reversal columns; zero schema differences from frozen 0001 baseline. Backed up to backups/nyaya-before-phase0-20261122T120737.db, stamped 0001, upgraded to 0002, and confirmed zero differences from application models. Compared all pre-existing table columns/records against backup after migration.
- Alembic was installed for migration checks. Test run emitted path_separator deprecation warnings; added explicit `path_separator = os` afterward, and subsequent local migration ran without that warning.
- HTTP/browser end-to-end checks and live PostgreSQL were **not run** in this milestone. Offline SQL rendering is not evidence of PostgreSQL runtime or concurrency correctness. CI configuration updated to npm ci but remote CI was not run.

Stopped at the Phase 0 boundary as requested; dashboard aggregation and reversed-receipt presentation remain for Phase 1.

## 2026-11-20 local run

- Command: `python -m pytest -q`
- Result: **10 passed**.
- Command: `python -m compileall -q backend tests`
- Result: **passed**.
- Coverage exercised: customer-scoped invoice creation, receipts, partial allocation, credit-note adjustment and overrun rejection, allocation/credit-note/payment reversals, derived balances, equal debits/credits, retry idempotency, changed-input conflict, over-allocation rejection, session validation, password rejection, tenant isolation, generated OpenAPI route presence, and production config validation.
- Environment: Windows, Python 3.14.0, FastAPI 0.128.0, Pydantic 2.12.5, SQLAlchemy 2.1.5, pytest 9.2.0, SQLite temporary database.
- HTTP transport coverage: not completed. Starlette `TestClient` hangs in this sandbox during Python 3.14 Windows asyncio socket-pair setup. The passing tests invoke the actual route functions and database transactions directly. Run HTTP contract tests on Linux CI before relying on middleware/serialization behavior.
- PostgreSQL and Docker checks: not run; Docker is unavailable here.
- Frontend installation/typecheck/build: not run; `npm install` remained blocked without registry access and was stopped after waiting.

These are local checks, not a claim of production readiness.
