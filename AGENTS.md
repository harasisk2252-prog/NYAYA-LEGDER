# Project instructions

- Keep authoritative financial calculations deterministic and use `Decimal`; never use binary floating point for money.
- Every tenant-owned query and write must be scoped to an organization membership.
- Financial writes must be transactional, idempotent where clients can retry, and accompanied by audit events.
- Post invoices and payments through balanced journal entries. AI and prediction outputs must never change balances.
- Keep synthetic demo records clearly labelled and separate from user-entered records.
- Run the relevant checks after implementation and document their actual results in `docs/TEST_RESULTS.md`.
- Do not commit, deploy, contact customers, connect bank accounts, or incur paid service costs without explicit authorization.

## Economical milestones

- Work in small, independently testable milestones; preserve completed work and avoid broad rewrites or repeated full-repository analysis.
- Maintain docs/PROGRESS.md with completed work, actual checks, blockers, and the exact next task.
- Stop before each major new phase and report progress, a recommended model, and the next milestone.
- Avoid subagents unless explicitly requested. Prefer economical coding models for routine work; recommend stronger reasoning only for complex financial correctness, migration, or concurrency work.
- Prioritize working functionality, financial correctness, and focused regression tests. Do not build all phases in one run.
- These rules do not enforce a billing limit; the user monitors their usage and credits.
