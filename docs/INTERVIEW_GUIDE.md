# Interview-focused architecture guide

## Why a ledger sits underneath the product

An invoice balance must not be an editable number. NYAYA records the invoice, every receipt, every allocation, and every reversal, then derives the outstanding value from those records. Each event also creates balanced debit and credit journal lines. That makes it possible to explain where a balance came from and to restore it after an incorrect allocation.

## Main code paths

- `backend/app/main.py` builds the FastAPI app, database engine, OpenAPI routes, security headers, CORS, and health endpoints.
- `backend/app/security.py` hashes passwords and signs expiring user sessions.
- `backend/app/api.py` authenticates a request, resolves an organization membership, checks write roles, validates record ownership, and coordinates each transaction.
- `backend/app/ledger.py` calculates allocated and credited values, validates journal balance, writes journal entries, and records audit events.
- `backend/app/models.py` defines tenant-scoped persistence, uniqueness and amount checks, and financial source records.
- `frontend/src/App.tsx` reads the financial APIs, aggregates displayed totals in integer paise, and sends customer/invoice/payment/allocation form submissions.

## Design questions to discuss

**Why does the API return money as strings?** JSON numbers are often converted to binary floating point by clients. The API emits decimal strings, and the browser turns them into `BigInt` paise before summing.

**Why do both invoice and payment row locks matter?** Two concurrent receipts cannot spend the same unapplied amount, and two different receipts cannot both consume the same invoice remainder. PostgreSQL locks the payment then invoice in a stable order during allocation.

**What does a credit note do?** It decreases the receivable and increases Sales Returns and Allowances, while a payment allocation decreases receivables and unapplied cash. The response keeps paid and credited amounts separate.

**What is still unsafe to claim?** This is an early backend slice. PostgreSQL concurrency is not tested here; HTTP transport and frontend builds were blocked by the execution environment. There are no document, reconciliation, ML, or recovery modules yet.

## Trade-offs and next improvements

- The first migration uses a bootstrap from model metadata; freeze reviewed DDL before production schema evolution.
- Application code enforces aggregate journal equality. A PostgreSQL trigger could enforce it for privileged direct writers too.
- Sessions are bearer tokens in browser `sessionStorage`; use secure HttpOnly cookies, revocation, MFA, and throttling before production.
- Balances are derived with indexed aggregate queries. Profile large datasets before adding transactionally maintained balance projections.
