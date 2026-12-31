# NYAYA Ledger

**Every Rupee Accounted For. Every Claim Backed by Evidence.**

NYAYA Ledger is an early-stage financial intelligence platform for Indian MSMEs. This repository contains a working backend slice for organization registration, customers, INR receivables, receipts, allocations, reversals, balanced journal postings, and audit events, plus a React workspace connected to those APIs. Document intelligence, matching, forecasting, disputes, and copilot are still planned; see [the progress checkpoint](docs/PROGRESS.md).

## Run locally

Requirements: Python 3.11 or newer. Docker is optional for local SQLite; the current development environment uses Python 3.14.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
uvicorn backend.app.main:app --reload --env-file .env
```

Open the generated API docs at `http://127.0.0.1:8000/docs`. Local startup uses SQLite at `./nyaya.db` by default. Set `NYAYA_SESSION_SECRET` to a random secret before using the service outside a local demo.

### Run the browser workspace

In a second terminal, with the API running:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies API requests to `http://localhost:8000`. Frontend dependencies and build are not verified in the current network-restricted environment.

### PostgreSQL with Docker Compose

Set `POSTGRES_PASSWORD` and `NYAYA_SESSION_SECRET` in your shell, then run:

```powershell
docker compose up --build
```

The compose configuration is provided but was not run in the current environment because Docker is unavailable. Before production, disable runtime table creation and run Alembic migrations as a deployment step.

## First API flow

1. `POST /api/v1/auth/register` with email, full name, a 12+ character password, and organization name.
2. Use the returned bearer token for protected calls.
3. `POST /api/v1/customers` to add a buyer.
4. `POST /api/v1/invoices` with an `Idempotency-Key` header and customer ID.
5. `POST /api/v1/payments` with an `Idempotency-Key` header.
6. `POST /api/v1/payments/{payment_id}/allocations` with another idempotency key to apply cash to an invoice.
7. Read `/api/v1/invoices`, `/api/v1/payments`, and `/api/v1/ledger/trial-balance` to see derived balances and journal totals.

Use fictional/synthetic information only. The service does not connect to banks or initiate payments.

## Architecture and development

- [Architecture and ER diagram](docs/ARCHITECTURE.md)
- [Phased project plan](docs/PROJECT_PLAN.md)
- [API routes and money serialization](docs/API.md)
- [Security notes and known gaps](docs/SECURITY.md)
- [Model card policy](docs/MODEL_CARDS.md)
- [Interview-focused architecture guide](docs/INTERVIEW_GUIDE.md)
- [Deployment preparation](docs/DEPLOYMENT.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Progress checkpoint and exact resume tasks](docs/PROGRESS.md)
- [Engineering decisions](docs/DECISIONS.md)
- [Research method and verified starting papers](docs/RESEARCH.md)
- [Actual local checks and limitations](docs/TEST_RESULTS.md)
- [Synthetic demo walkthrough status](docs/DEMO_SCRIPT.md)

Install development requirements using `python -m pip install -e ".[dev]"`, then run `python -m pytest -q`. The recorded local result is ten checks passed. Tests currently exercise route handlers and temporary SQLite transactions directly; HTTP transport and browser-to-API integration still require CI verification.

## Security and financial limits

- Tenant records are filtered through organization memberships.
- Monetary values use `Decimal` and `NUMERIC(18,2)`; v0.1 only enables INR.
- Invoice and cash balances are derived from posted records and allocations.
- AI or probabilistic matching does not modify ledger balances.
- No bank credentials, payment initiation, legal determinations, or actual customer communications are supported.
- The initial authentication implementation still needs session revocation, MFA, login throttling, email verification, and expanded security testing.
- Read [known limitations and current test evidence](docs/PROGRESS.md) before relying on the software.
