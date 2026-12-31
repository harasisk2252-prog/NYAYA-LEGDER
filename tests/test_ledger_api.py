from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from starlette.requests import Request

from backend.app import api
from backend.app.config import Settings
from backend.app.main import create_app
from backend.app.models import CreditNote, Membership, Organization, User
from backend.app.schemas import (
    AllocationCreate,
    CreditNoteCreate,
    CustomerCreate,
    InvoiceCreate,
    LoginRequest,
    PaymentCreate,
    RegisterRequest,
)


def request_for(app):
    return Request(
        {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/",
            "raw_path": b"/",
            "query_string": b"",
            "headers": [],
            "server": ("testserver", 80),
            "client": ("testclient", 50000),
            "app": app,
        }
    )


@pytest.fixture
def workspace(tmp_path):
    db_path = (tmp_path / "test.db").as_posix()
    settings = Settings(session_secret="test-secret-with-more-than-32-characters", cors_origins=())
    app = create_app(settings, database_url=f"sqlite:///{db_path}")
    session = app.state.session_factory()
    request = request_for(app)
    registration = api.register(
        RegisterRequest(
            email="finance@example.in",
            full_name="Aarav Mehta",
            password="long-enough-demo-passphrase",
            organization_name="Kaveri Components (Synthetic)",
        ),
        request,
        session,
    )
    user = session.get(User, registration["user"]["id"])
    organization = session.get(Organization, registration["organization"]["id"])
    membership = session.scalar(
        select(Membership).where(
            Membership.user_id == user.id, Membership.organization_id == organization.id
        )
    )
    customer = api.create_customer(CustomerCreate(name="Bharat Industrial Supply (Synthetic)"), session, user, (organization, membership))
    yield {
        "app": app,
        "request": request,
        "session": session,
        "user": user,
        "organization": organization,
        "membership": membership,
        "scope": (organization, membership),
        "customer": customer,
        "token": registration["access_token"],
    }
    session.close()
    app.state.engine.dispose()


def create_invoice(workspace, *, number="INV-1001", amount="125000.00", key="invoice-key-001"):
    return api.create_invoice(
        InvoiceCreate(
            customer_id=workspace["customer"]["id"],
            invoice_number=number,
            issue_date="2026-01-10",
            due_date="2027-02-09",
            total_amount=amount,
        ),
        workspace["request"],
        workspace["session"],
        workspace["user"],
        workspace["scope"],
        key,
    )


def create_payment(workspace, *, amount="45000.00", key="payment-key-001"):
    return api.create_payment(
        PaymentCreate(
            customer_id=workspace["customer"]["id"],
            received_date="2026-01-22",
            amount=amount,
            reference="NEFT-REF-7331",
        ),
        workspace["session"],
        workspace["user"],
        workspace["scope"],
        key,
    )


def test_invoice_payment_allocation_and_double_entry_balance(workspace):
    invoice = create_invoice(workspace)
    assert Decimal(invoice["outstanding_amount"]) == Decimal("125000.00")
    payment = create_payment(workspace)
    assert Decimal(payment["unapplied_amount"]) == Decimal("45000.00")

    allocation = api.allocate_payment(
        payment["id"],
        AllocationCreate(invoice_id=invoice["id"], amount="30000.00"),
        workspace["session"],
        workspace["user"],
        workspace["scope"],
        "alloc-key-001",
    )
    assert Decimal(allocation["invoice_outstanding_amount"]) == Decimal("95000.00")
    invoice_after = api.list_invoices(workspace["session"], workspace["scope"])[0]
    payment_after = api.list_payments(workspace["session"], workspace["scope"])[0]
    assert Decimal(invoice_after["paid_amount"]) == Decimal("30000.00")
    assert Decimal(invoice_after["outstanding_amount"]) == Decimal("95000.00")
    assert Decimal(payment_after["unapplied_amount"]) == Decimal("15000.00")

    balance = api.trial_balance(workspace["session"], workspace["scope"])
    assert balance["balanced"] is True
    assert Decimal(balance["total_debits"]) == Decimal(balance["total_credits"]) == Decimal("200000.00")


def test_idempotent_invoice_retry_returns_original_and_rejects_changed_input(workspace):
    first = create_invoice(workspace)
    retry = create_invoice(workspace)
    assert first["id"] == retry["id"]
    with pytest.raises(HTTPException) as error:
        create_invoice(workspace, amount="126000.00")
    assert error.value.status_code == 409


def test_allocations_cannot_exceed_payment_or_invoice(workspace):
    invoice = create_invoice(workspace)
    payment = create_payment(workspace)
    with pytest.raises(HTTPException) as error:
        api.allocate_payment(
            payment["id"],
            AllocationCreate(invoice_id=invoice["id"], amount="45000.01"),
            workspace["session"],
            workspace["user"],
            workspace["scope"],
            "alloc-too-much",
        )
    assert error.value.status_code == 422
    assert api.trial_balance(workspace["session"], workspace["scope"])["balanced"]


def test_reversing_allocation_restores_outstanding_and_posts_reversal(workspace):
    invoice = create_invoice(workspace)
    payment = create_payment(workspace)
    allocation = api.allocate_payment(
        payment["id"],
        AllocationCreate(invoice_id=invoice["id"], amount="45000.00"),
        workspace["session"],
        workspace["user"],
        workspace["scope"],
        "alloc-reverse-001",
    )
    reverse = lambda: api.reverse_allocation(
        allocation["id"],
        workspace["session"],
        workspace["user"],
        workspace["scope"],
        "reverse-key-001",
    )
    first, retry = reverse(), reverse()
    assert first["status"] == retry["status"] == "reversed"
    invoice_after = api.list_invoices(workspace["session"], workspace["scope"])[0]
    assert Decimal(invoice_after["outstanding_amount"]) == Decimal("125000.00")
    assert api.trial_balance(workspace["session"], workspace["scope"])["balanced"]


def test_payment_reversal_requires_allocations_reversed_first(workspace):
    invoice = create_invoice(workspace)
    payment = create_payment(workspace)
    allocation = api.allocate_payment(
        payment["id"],
        AllocationCreate(invoice_id=invoice["id"], amount="20000.00"),
        workspace["session"],
        workspace["user"],
        workspace["scope"],
        "alloc-before-pay-rev",
    )
    with pytest.raises(HTTPException) as error:
        api.reverse_payment(
            payment["id"], workspace["session"], workspace["user"], workspace["scope"], "payment-rev-key-1"
        )
    assert error.value.status_code == 409
    api.reverse_allocation(
        allocation["id"],
        workspace["session"],
        workspace["user"],
        workspace["scope"],
        "allocation-reverse-key",
    )
    reversed_payment = api.reverse_payment(
        payment["id"], workspace["session"], workspace["user"], workspace["scope"], "payment-rev-key-1"
    )
    retry = api.reverse_payment(
        payment["id"], workspace["session"], workspace["user"], workspace["scope"], "payment-rev-key-1"
    )
    assert reversed_payment["status"] == "reversed"
    assert retry["id"] == payment["id"]
    assert Decimal(retry["unapplied_amount"]) == Decimal("0.00")
    assert api.trial_balance(workspace["session"], workspace["scope"])["balanced"]


def test_credit_note_adjusts_receivable_and_reversal_restores_it(workspace):
    invoice = create_invoice(workspace)
    note = api.create_credit_note(
        invoice["id"],
        CreditNoteCreate(credit_note_number="CN-1001", issue_date="2026-01-25", amount="25000.00"),
        workspace["session"],
        workspace["user"],
        workspace["scope"],
        "credit-note-key-01",
    )
    assert note["status"] == "active"
    stored_note = workspace["session"].get(CreditNote, note["id"])
    assert len(stored_note.request_hash) == 64
    int(stored_note.request_hash, 16)
    adjusted = api.list_invoices(workspace["session"], workspace["scope"])[0]
    assert Decimal(adjusted["paid_amount"]) == Decimal("0.00")
    assert Decimal(adjusted["credited_amount"]) == Decimal("25000.00")
    assert Decimal(adjusted["outstanding_amount"]) == Decimal("100000.00")
    retry = api.create_credit_note(
        invoice["id"],
        CreditNoteCreate(credit_note_number="CN-1001", issue_date="2026-01-25", amount="25000.00"),
        workspace["session"],
        workspace["user"],
        workspace["scope"],
        "credit-note-key-01",
    )
    assert retry["id"] == note["id"]
    # Historical SQLite records stored the digest and invoice ID concatenated.
    original_body = CreditNoteCreate(credit_note_number="CN-1001", issue_date="2026-01-25", amount="25000.00")
    stored_note.request_hash = api._digest(original_body) + ":" + invoice["id"]
    workspace["session"].commit()
    assert api.create_credit_note(invoice["id"], original_body, workspace["session"], workspace["user"], workspace["scope"], "credit-note-key-01")["id"] == note["id"]
    other_invoice = create_invoice(workspace, number="INV-OTHER", key="invoice-other-001")
    with pytest.raises(HTTPException) as conflict:
        api.create_credit_note(other_invoice["id"], original_body, workspace["session"], workspace["user"], workspace["scope"], "credit-note-key-01")
    assert conflict.value.status_code == 409
    with pytest.raises(HTTPException) as conflict:
        api.create_credit_note(invoice["id"], original_body.model_copy(update={"amount": Decimal("1.00")}), workspace["session"], workspace["user"], workspace["scope"], "credit-note-key-01")
    assert conflict.value.status_code == 409
    with pytest.raises(HTTPException) as error:
        api.create_credit_note(
            invoice["id"],
            CreditNoteCreate(credit_note_number="CN-1002", issue_date="2026-01-25", amount="100001.00"),
            workspace["session"],
            workspace["user"],
            workspace["scope"],
            "credit-note-key-02",
        )
    assert error.value.status_code == 422
    reversed_note = api.reverse_credit_note(
        note["id"],
        workspace["session"],
        workspace["user"],
        workspace["scope"],
        "credit-reverse-key-1",
    )
    assert reversed_note["status"] == "reversed"
    restored = api.list_invoices(workspace["session"], workspace["scope"])[0]
    assert Decimal(restored["credited_amount"]) == Decimal("0.00")
    assert Decimal(restored["outstanding_amount"]) == Decimal("125000.00")
    assert api.trial_balance(workspace["session"], workspace["scope"])["balanced"]


def test_cross_tenant_identifiers_are_not_visible(workspace):
    session = workspace["session"]
    other = api.register(
        RegisterRequest(
            email="other@example.in",
            full_name="Other User",
            password="another-long-demo-passphrase",
            organization_name="Other Organization (Synthetic)",
        ),
        workspace["request"],
        session,
    )
    other_user = session.get(User, other["user"]["id"])
    other_org = session.get(Organization, other["organization"]["id"])
    other_membership = session.scalar(select(Membership).where(Membership.user_id == other_user.id))
    with pytest.raises(HTTPException) as error:
        api.current_scope(workspace["user"], session, other_org.id)
    assert error.value.status_code == 403
    with pytest.raises(HTTPException) as error:
        api.create_invoice(
            InvoiceCreate(
                customer_id=workspace["customer"]["id"],
                invoice_number="FOREIGN-1",
                issue_date="2026-01-10",
                due_date="2027-02-09",
                total_amount="1.00",
            ),
            workspace["request"],
            session,
            other_user,
            (other_org, other_membership),
            "tenant-invoice-001",
        )
    assert error.value.status_code == 404


def test_password_auth_and_session_validation(workspace):
    with pytest.raises(HTTPException) as error:
        api.login(
            LoginRequest(email="finance@example.in", password="wrong-password"),
            workspace["request"],
            workspace["session"],
        )
    assert error.value.status_code == 401
    authenticated = api.current_user(
        workspace["request"],
        HTTPAuthorizationCredentials(scheme="Bearer", credentials=workspace["token"]),
        workspace["session"],
    )
    assert authenticated.id == workspace["user"].id
    with pytest.raises(HTTPException):
        api.current_user(
            workspace["request"],
            HTTPAuthorizationCredentials(scheme="Bearer", credentials="invalid.token"),
            workspace["session"],
        )


def test_openapi_contract_contains_financial_endpoints(workspace):
    paths = workspace["app"].openapi()["paths"]
    assert "/api/v1/invoices" in paths
    assert "/api/v1/invoices/{invoice_id}/credit-notes" in paths
    assert "/api/v1/credit-notes/{credit_note_id}/reverse" in paths
    assert "/api/v1/payments/{payment_id}/reverse" in paths
    assert "/api/v1/payments/{payment_id}/allocations" in paths
    assert "/api/v1/ledger/trial-balance" in paths


def test_production_settings_require_postgres_secret_and_migrations():
    with pytest.raises(ValueError):
        Settings(environment="production").validate()
    Settings(
        environment="production",
        database_url="postgresql+psycopg://user:password@db/nyaya",
        session_secret="a-random-production-session-secret-with-more-than-32-chars",
        auto_create_schema=False,
    ).validate()
