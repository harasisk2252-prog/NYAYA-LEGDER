# Engineering decisions

## 2026-11-20 — modular monolith

Keep API, domain rules, and persistence in one FastAPI service until measured load or ownership boundaries justify extracting a service. This keeps money-changing operations transactional and reviewable.

## 2026-11-20 — Decimal API and NUMERIC storage

Use `Decimal` and `NUMERIC(18,2)` for INR. Floats are never used in ledger formulas. Currency is explicit on every invoice/payment and constrained to the organization's configured currency. This first release enables INR only.

## 2026-11-20 — derived balances

Calculate outstanding invoice and unapplied receipt amounts from allocations and reversals. This avoids multiple user-editable balance fields diverging. A later high-volume implementation can add a transactionally maintained balance projection with invariant checks.

## 2026-11-20 — double entry from day one

Every posted invoice/receipt/allocation/reversal/credit note creates a balanced pair of journal lines. Allocation is recorded as a debit to unapplied receipts and a credit to receivables. Receipt reversal is allowed only after allocations are reversed. Credit notes debit Sales Returns and Allowances and credit Accounts Receivable; their reversal posts the opposite pair. Opening balances are not implemented yet.

## 2026-11-20 — application-level posting invariant

`post_entry` rejects unequal debit and credit totals before flush, with database checks for non-negative and one-sided lines. PostgreSQL cross-row enforcement via triggers is deferred; a privileged direct SQL writer could bypass the application invariant.

## 2026-11-20 — local and deployment databases

SQLite keeps developer setup simple. PostgreSQL is the intended deployment database and supports row locks used to prevent allocation races. SQLite does not exercise that concurrency guarantee.

## 2026-11-20 — signed sessions without extra auth dependency

Password hashes use standard-library scrypt. Bearer sessions are signed with HMAC-SHA256 and expire after a configurable hour. There is no refresh, revocation, MFA, email verification, or brute-force throttling yet. Production must configure a random secret and PostgreSQL.

## 2026-11-20 — idempotency on ledger writes

Financial create routes require client-generated `Idempotency-Key` values scoped to tenant and resource kind; reusing a key with changed input is a conflict. Database uniqueness handles racing inserts. Customer creation and account/auth operations are not yet idempotent.
