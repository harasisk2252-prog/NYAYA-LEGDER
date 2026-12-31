# API reference (v0.1)

Interactive OpenAPI documentation is served at `/docs` when the API is running. Protected routes require `Authorization: Bearer <access_token>`. Requests can select a membership with `X-Organization-ID`; without it, the first membership is used. Financial writes require an `Idempotency-Key` header of 8–128 characters.

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/auth/register` | Create a user, owner membership, organization, and chart of accounts |
| POST | `/api/v1/auth/login` | Verify credentials and issue a signed bearer session |
| GET | `/api/v1/organizations/current` | Read selected organization and role |
| GET, POST | `/api/v1/customers` | List or create customers |
| GET, POST | `/api/v1/invoices` | List invoices with derived balances, or post a new invoice |
| POST | `/api/v1/invoices/{invoice_id}/credit-notes` | Apply a credit note within remaining receivable balance |
| POST | `/api/v1/credit-notes/{credit_note_id}/reverse` | Reverse a credit note with a journal posting |
| GET, POST | `/api/v1/payments` | List receipts with allocated/unapplied values, or record a receipt |
| POST | `/api/v1/payments/{payment_id}/reverse` | Reverse a receipt after every allocation has been reversed |
| POST | `/api/v1/payments/{payment_id}/allocations` | Allocate a receipt to a same-customer invoice |
| POST | `/api/v1/allocations/{allocation_id}/reverse` | Reverse a full payment allocation with a journal posting |
| GET | `/api/v1/ledger/trial-balance` | Read journal debits and credits by account |
| GET | `/api/v1/audit-events` | Read recent tenant audit events |
| GET | `/health/live`, `/health/ready` | Process liveness and database readiness |

All money values are returned as decimal strings with two fractional digits to avoid JSON number precision loss in consumers. The invoice and payment lists currently return at most 500 records; pagination, filtering, and sorting are not implemented yet. Error responses use FastAPI's standard `detail` shape, with 401 authentication failures, 403 membership/role failures, 404 tenant-scoped missing records, 409 idempotency/uniqueness conflicts, and 422 validation or balance-constraint failures.
