# Project plan and acceptance gates

## Phase 0 — foundation

- [x] Establish repository guidance, architecture notes, threat assumptions, setup, and work plan.
- [x] Define an initial ER model and local/production configuration boundary.
- [x] Add initial Alembic wiring and a bootstrap revision.
- [ ] Freeze an explicit Alembic baseline generated from reviewed DDL.
- [x] Add GitHub Actions CI for backend checks and frontend typecheck/build.
- [ ] Add structured request logging.

## Phase 1 — identity and financial core

- [x] Register an owner, organization, membership, and chart of accounts.
- [x] Hash passwords with scrypt and issue expiring HMAC-signed bearer sessions.
- [x] Enforce organization membership and write-role checks in the API.
- [x] Create customers, invoices, customer receipts, allocations, and allocation reversals.
- [x] Post balanced double-entry journal lines for invoice, receipt, allocation, and reversal.
- [x] Apply and reverse invoice credit notes without conflating credits with cash paid.
- [x] Calculate invoice and unapplied-cash balances from source allocations.
- [x] Add audit events and write idempotency for financial create operations.
- [x] Add focused database-backed tests for balances, retries, reversals, auth, and tenant isolation.
- [x] Build the initial React transaction workspace against the real API for sign-in, customer/invoice/payment entry, and allocation.
- [ ] Add request-level API integration tests in a supported Linux/CI runtime.
- [ ] Add invoice items, general adjustments, member administration, and PostgreSQL concurrency tests.
- [ ] Install frontend dependencies and verify browser-to-API flows end to end.
- **Exit gate:** all domain and HTTP integration tests pass; ledger conservation and isolation tests include PostgreSQL.

## Phase 2 — document evidence

- [ ] Upload protection, object-storage abstraction, content hash, exact duplicate detection.
- [ ] Deterministic PDF/CSV extraction, field validation, page/source provenance, review and correction history.
- [ ] Extraction evaluation set with field-level precision, recall, and exact match.

## Phase 3 — reconciliation and graph

- [ ] Deterministic candidate generation and matching; exception workflow and decisions.
- [ ] Rules-only, ML-assisted, and hybrid benchmark with cost-sensitive false-match measures.
- [ ] PostgreSQL-backed evidence relationships and NetworkX query layer.

## Phase 4 — forecasting and simulation

- [ ] Baseline delay probabilities and cash-flow simulation with time-safe evaluation.
- [ ] Model cards, calibration, MAE/precision/recall, error analysis, and uncertainty displays.
- [ ] Editable scenario assumptions and comparisons.

## Phase 5 — disputes and recovery support

- [ ] Case events, assignments, notes, approvals, missing-evidence checks.
- [ ] Deterministic PDF packet generation and audit manifest.
- [ ] Recovery strategy comparison with explicit assumptions and approval boundaries.

## Phase 6 — copilot and administration

- [ ] Tenant-safe, read-only financial tools with citations and abstention.
- [ ] Provider routing, budgets, timeouts, retries, and cost tracking only when configured.
- [ ] Role administration, approvals, exports, retention, and session lifecycle.

## Phase 7 — operational readiness

- [ ] Security and reliability tests, 10,000-record benchmark, CI, deployment guide, and runbooks.
- [ ] Verify frontend integration, accessibility, responsive states, performance, and demo evidence.
- **Completion gate:** only measured, tested functionality is presented as complete; limitations and actual run results remain current.
