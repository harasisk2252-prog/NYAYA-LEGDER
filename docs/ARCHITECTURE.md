# NYAYA Ledger architecture (v0.1)

NYAYA Ledger starts as a modular monolith: one FastAPI process, PostgreSQL as the deployment database, SQLAlchemy for transactions, and an organization-scoped REST API. SQLite is supported for local development and tests. There are no bank integrations, payment execution paths, external AI calls, or background workers in this slice.

## Current vertical slice

```mermaid
flowchart LR
  UI[React app: planned] --> API[FastAPI /api/v1]
  API --> AUTH[HMAC signed session + membership checks]
  API --> DOMAIN[Invoice, payment, allocation routes]
  DOMAIN --> DB[(PostgreSQL / local SQLite)]
  DOMAIN --> JE[Balanced journal entries]
  DOMAIN --> AUDIT[Append-only audit events]
```

## Data model

```mermaid
erDiagram
  ORGANIZATIONS ||--o{ MEMBERSHIPS : has
  USERS ||--o{ MEMBERSHIPS : joins
  ORGANIZATIONS ||--o{ CUSTOMERS : owns
  ORGANIZATIONS ||--o{ INVOICES : owns
  CUSTOMERS ||--o{ INVOICES : billed
  ORGANIZATIONS ||--o{ PAYMENTS : owns
  CUSTOMERS ||--o{ PAYMENTS : pays
  INVOICES ||--o{ CREDIT_NOTES : adjusted_by
  PAYMENTS ||--o{ PAYMENT_ALLOCATIONS : allocated
  INVOICES ||--o{ PAYMENT_ALLOCATIONS : settled_by
  ORGANIZATIONS ||--o{ LEDGER_ACCOUNTS : defines
  ORGANIZATIONS ||--o{ JOURNAL_ENTRIES : posts
  JOURNAL_ENTRIES ||--|{ JOURNAL_LINES : contains
  LEDGER_ACCOUNTS ||--o{ JOURNAL_LINES : accounts
  ORGANIZATIONS ||--o{ AUDIT_EVENTS : records
  USERS ||--o{ AUDIT_EVENTS : acts
```

Current SQL tables are `organizations`, `users`, `memberships`, `customers`, `invoices`, `payments`, `credit_notes`, `payment_allocations`, `ledger_accounts`, `journal_entries`, `journal_lines`, and `audit_events`. The prompt's remaining tables are added as their corresponding product slices are implemented.

## Ledger rules

- Amounts are `Decimal` in the API and `NUMERIC(18,2)` in the database. Only INR is enabled in v0.1.
- Issuing an invoice posts debit Accounts Receivable / credit Sales Revenue.
- Recording cash posts debit Cash and Bank / credit Unapplied Customer Receipts.
- Allocating cash posts debit Unapplied Customer Receipts / credit Accounts Receivable.
- Reversing a fully unapplied receipt posts debit Unapplied Customer Receipts / credit Cash and Bank. Receipt reversal is rejected until allocations have been reversed first.
- Applying a credit note posts debit Sales Returns and Allowances / credit Accounts Receivable; reversing it posts the exact opposite pair.
- Reversing an allocation restores the receivable and unapplied-cash balances with an explicit reversal posting.
- Outstanding and unapplied amounts are derived from source records, allocations, active credit notes, and reversals; the API does not store a second editable balance. Cash-paid and credited amounts remain separate.
- The posting function checks equal positive debit and credit totals before adding journal rows. Database checks enforce non-negative, one-sided journal lines. The initial version does not yet use DB triggers to enforce journal-entry aggregate balance.
- Writes and their audit events share a database transaction. Client retries use scoped idempotency keys for invoice, payment, allocation, and reversal writes.
- PostgreSQL row locks serialize competing allocations. SQLite's development driver does not provide equivalent `FOR UPDATE` semantics.

## Tenant boundary

The session token identifies a user only. Each protected request resolves an active user membership for the organization in `X-Organization-ID`, or the user's first membership when no header is supplied. Tenant-owned reads and writes filter by that organization ID. Foreign customer, invoice, payment, and organization IDs are treated as not found or forbidden. Production authorization still needs role administration, auditor access, session revocation, and broader adversarial testing.

## Schema and migration notes

The v0.1 Alembic revision creates the initial metadata as one bootstrap. Future revisions must be explicit, immutable Alembic operations. The API creates missing tables on startup in development; production settings default `NYAYA_AUTO_CREATE_SCHEMA` to false and reject enabling it. Run `alembic upgrade head` as a deployment step.

## Planned domain boundaries

1. Identity and tenant access.
2. Financial ledger and reconciliation.
3. Document intake, extraction, review, and provenance.
4. Evidence graph and case workspace.
5. Risk models, forecast runs, and simulations.
6. Copilot tools with deterministic read-only financial functions.
7. Reports, approvals, exports, and operational jobs.
