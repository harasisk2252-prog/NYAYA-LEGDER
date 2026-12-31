from __future__ import annotations

import hashlib
import json
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import Settings
from .db import get_session
from .ledger import (
    CENT,
    ZERO,
    account_id,
    invoice_allocated,
    invoice_credited,
    invoice_balance,
    payment_allocated,
    post_entry,
    write_audit,
)
from .models import (
    AuditEvent,
    CreditNote,
    Customer,
    Invoice,
    JournalEntry,
    JournalLine,
    LedgerAccount,
    Membership,
    Organization,
    Payment,
    PaymentAllocation,
    User,
    utcnow,
)
from .schemas import (
    AllocationCreate,
    CreditNoteCreate,
    CustomerCreate,
    InvoiceCreate,
    LoginRequest,
    PaymentCreate,
    RegisterRequest,
)
from .security import hash_password, issue_session, read_session, verify_password


router = APIRouter(prefix="/api/v1")
bearer = HTTPBearer(auto_error=False)
SessionDep = Annotated[Session, Depends(get_session)]


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _digest(model) -> str:
    canonical = json.dumps(model.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _idempotency_key(value: str | None) -> str:
    if value is None or not 8 <= len(value.strip()) <= 128:
        raise HTTPException(400, "Idempotency-Key header must contain 8 to 128 characters")
    return value.strip()


def _record_idempotency(existing, request_hash: str) -> None:
    if existing.request_hash != request_hash:
        raise HTTPException(409, "Idempotency key was already used with different input")


def current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    session: SessionDep,
) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentication required")
    user_id = read_session(credentials.credentials, _settings(request).session_secret)
    user = session.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or inactive account")
    return user


def current_scope(
    user: Annotated[User, Depends(current_user)],
    session: SessionDep,
    organization_id: Annotated[str | None, Header(alias="X-Organization-ID")] = None,
) -> tuple[Organization, Membership]:
    query = select(Membership).where(Membership.user_id == user.id)
    if organization_id:
        query = query.where(Membership.organization_id == organization_id)
    membership = session.scalar(query.order_by(Membership.created_at).limit(1))
    if membership is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No membership for the requested organization")
    organization = session.get(Organization, membership.organization_id)
    if organization is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Organization is unavailable")
    return organization, membership


def _write_allowed(membership: Membership) -> None:
    if membership.role not in {"owner", "finance_manager", "accountant"}:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This role cannot change financial records")


def _customer_in_scope(session: Session, organization_id: str, customer_id: str) -> Customer:
    customer = session.scalar(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.organization_id == organization_id,
        )
    )
    if customer is None:
        raise HTTPException(404, "Customer not found")
    return customer


def _invoice_view(session: Session, organization: Organization, invoice: Invoice) -> dict:
    customer = session.get(Customer, invoice.customer_id)
    balance = invoice_balance(session, organization.id, invoice)
    paid = invoice_allocated(session, organization.id, invoice.id)
    credited = invoice_credited(session, organization.id, invoice.id)
    state = (
        "settled" if credited > ZERO else "paid"
    ) if balance == ZERO else "partially_settled" if paid > ZERO or credited > ZERO else "open"
    if balance > ZERO and invoice.due_date < date.today():
        state = "overdue"
    return {
        "id": invoice.id,
        "organization_id": organization.id,
        "customer_id": invoice.customer_id,
        "customer_name": customer.name if customer else None,
        "invoice_number": invoice.invoice_number,
        "issue_date": invoice.issue_date,
        "due_date": invoice.due_date,
        "total_amount": str(invoice.total_amount.quantize(CENT)),
        "paid_amount": str(paid),
        "credited_amount": str(credited),
        "outstanding_amount": str(balance),
        "currency": invoice.currency,
        "status": state,
        "created_at": invoice.created_at,
    }


def _payment_view(session: Session, organization_id: str, payment: Payment) -> dict:
    customer = session.get(Customer, payment.customer_id)
    allocated = payment_allocated(session, organization_id, payment.id)
    unapplied = ZERO if payment.reversed_at is not None else (payment.amount - allocated).quantize(CENT)
    return {
        "id": payment.id,
        "organization_id": organization_id,
        "customer_id": payment.customer_id,
        "customer_name": customer.name if customer else None,
        "received_date": payment.received_date,
        "amount": str(payment.amount.quantize(CENT)),
        "allocated_amount": str(allocated),
        "unapplied_amount": str(unapplied),
        "reference": payment.reference,
        "currency": payment.currency,
        "status": "reversed" if payment.reversed_at is not None else "active",
        "created_at": payment.created_at,
    }


def _credit_note_view(credit_note: CreditNote) -> dict:
    return {
        "id": credit_note.id,
        "organization_id": credit_note.organization_id,
        "invoice_id": credit_note.invoice_id,
        "credit_note_number": credit_note.credit_note_number,
        "issue_date": credit_note.issue_date,
        "amount": str(credit_note.amount.quantize(CENT)),
        "currency": credit_note.currency,
        "status": "reversed" if credit_note.reversed_at is not None else "active",
        "created_at": credit_note.created_at,
    }


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, request: Request, session: SessionDep):
    if session.scalar(select(User.id).where(User.email == body.email)):
        raise HTTPException(409, "An account with this email already exists")
    user = User(email=body.email, full_name=body.full_name, password_hash=hash_password(body.password))
    organization = Organization(name=body.organization_name, currency="INR")
    session.add_all([user, organization])
    session.flush()
    membership = Membership(organization_id=organization.id, user_id=user.id, role="owner")
    session.add(membership)
    for code, name, normal_balance in (
        ("1000", "Cash and bank", "debit"),
        ("1100", "Accounts receivable", "debit"),
        ("2000", "Unapplied customer receipts", "credit"),
        ("4000", "Sales revenue", "credit"),
        ("4100", "Sales returns and allowances", "debit"),
    ):
        session.add(
            LedgerAccount(
                organization_id=organization.id,
                code=code,
                name=name,
                normal_balance=normal_balance,
            )
        )
    write_audit(
        session,
        organization_id=organization.id,
        actor_id=user.id,
        action="organization.created",
        entity_type="organization",
        entity_id=organization.id,
        details={"currency": "INR"},
    )
    session.commit()
    return {
        "access_token": issue_session(user.id, _settings(request).session_secret, _settings(request).session_ttl_seconds),
        "token_type": "bearer",
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name},
        "organization": {"id": organization.id, "name": organization.name, "currency": organization.currency},
    }


@router.post("/auth/login")
def login(body: LoginRequest, request: Request, session: SessionDep):
    user = session.scalar(select(User).where(User.email == body.email))
    if user is None or not user.is_active or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    membership = session.scalar(
        select(Membership).where(Membership.user_id == user.id).order_by(Membership.created_at).limit(1)
    )
    organization = session.get(Organization, membership.organization_id) if membership else None
    return {
        "access_token": issue_session(user.id, _settings(request).session_secret, _settings(request).session_ttl_seconds),
        "token_type": "bearer",
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name},
        "organization": (
            {"id": organization.id, "name": organization.name, "currency": organization.currency}
            if organization else None
        ),
    }


@router.get("/organizations/current")
def read_current_organization(
    scope: Annotated[tuple[Organization, Membership], Depends(current_scope)],
    user: Annotated[User, Depends(current_user)],
):
    organization, membership = scope
    return {
        "id": organization.id,
        "name": organization.name,
        "currency": organization.currency,
        "role": membership.role,
        "user_id": user.id,
    }


@router.post("/customers", status_code=status.HTTP_201_CREATED)
def create_customer(
    body: CustomerCreate,
    session: SessionDep,
    user: Annotated[User, Depends(current_user)],
    scope: Annotated[tuple[Organization, Membership], Depends(current_scope)],
):
    organization, membership = scope
    _write_allowed(membership)
    customer = Customer(organization_id=organization.id, name=body.name, gstin=body.gstin)
    session.add(customer)
    session.flush()
    write_audit(
        session,
        organization_id=organization.id,
        actor_id=user.id,
        action="customer.created",
        entity_type="customer",
        entity_id=customer.id,
        details={"name": customer.name},
    )
    session.commit()
    return {"id": customer.id, "name": customer.name, "gstin": customer.gstin, "created_at": customer.created_at}


@router.get("/customers")
def list_customers(
    session: SessionDep,
    scope: Annotated[tuple[Organization, Membership], Depends(current_scope)],
):
    organization, _ = scope
    rows = session.scalars(
        select(Customer).where(Customer.organization_id == organization.id).order_by(Customer.name).limit(500)
    ).all()
    return [{"id": row.id, "name": row.name, "gstin": row.gstin, "created_at": row.created_at} for row in rows]


@router.post("/invoices", status_code=status.HTTP_201_CREATED)
def create_invoice(
    body: InvoiceCreate,
    request: Request,
    session: SessionDep,
    user: Annotated[User, Depends(current_user)],
    scope: Annotated[tuple[Organization, Membership], Depends(current_scope)],
    idempotency_header: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    organization, membership = scope
    _write_allowed(membership)
    key = _idempotency_key(idempotency_header)
    request_hash = _digest(body)
    existing = session.scalar(
        select(Invoice).where(Invoice.organization_id == organization.id, Invoice.idempotency_key == key)
    )
    if existing:
        _record_idempotency(existing, request_hash)
        return _invoice_view(session, organization, existing)
    _customer_in_scope(session, organization.id, body.customer_id)
    if body.currency != organization.currency:
        raise HTTPException(422, "Invoice currency must match organization currency")
    if session.scalar(
        select(Invoice.id).where(
            Invoice.organization_id == organization.id,
            Invoice.invoice_number == body.invoice_number,
        )
    ):
        raise HTTPException(409, "Invoice number already exists in this organization")
    invoice = Invoice(
        organization_id=organization.id,
        customer_id=body.customer_id,
        invoice_number=body.invoice_number,
        issue_date=body.issue_date,
        due_date=body.due_date,
        total_amount=body.total_amount,
        currency=body.currency,
        idempotency_key=key,
        request_hash=request_hash,
        created_by=user.id,
    )
    session.add(invoice)
    session.flush()
    post_entry(
        session,
        organization_id=organization.id,
        entry_date=invoice.issue_date,
        description=f"Invoice {invoice.invoice_number} issued",
        source_type="invoice",
        source_id=invoice.id,
        actor_id=user.id,
        lines=[
            (account_id(session, organization.id, "1100"), invoice.total_amount, ZERO),
            (account_id(session, organization.id, "4000"), ZERO, invoice.total_amount),
        ],
    )
    write_audit(
        session,
        organization_id=organization.id,
        actor_id=user.id,
        action="invoice.created",
        entity_type="invoice",
        entity_id=invoice.id,
        details={"invoice_number": invoice.invoice_number, "amount": str(invoice.total_amount), "currency": invoice.currency},
    )
    session.commit()
    return _invoice_view(session, organization, invoice)


@router.get("/invoices")
def list_invoices(
    session: SessionDep,
    scope: Annotated[tuple[Organization, Membership], Depends(current_scope)],
):
    organization, _ = scope
    rows = session.scalars(
        select(Invoice).where(Invoice.organization_id == organization.id).order_by(Invoice.due_date).limit(500)
    ).all()
    return [_invoice_view(session, organization, row) for row in rows]


@router.post("/invoices/{invoice_id}/credit-notes", status_code=status.HTTP_201_CREATED)
def create_credit_note(
    invoice_id: str,
    body: CreditNoteCreate,
    session: SessionDep,
    user: Annotated[User, Depends(current_user)],
    scope: Annotated[tuple[Organization, Membership], Depends(current_scope)],
    idempotency_header: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    organization, membership = scope
    _write_allowed(membership)
    key = _idempotency_key(idempotency_header)
    # Include the invoice identity inside the digest, keeping VARCHAR(64) valid.
    legacy_request_hash = _digest(body) + ":" + invoice_id
    request_hash = hashlib.sha256(legacy_request_hash.encode("utf-8")).hexdigest()
    existing = session.scalar(
        select(CreditNote).where(
            CreditNote.organization_id == organization.id,
            CreditNote.idempotency_key == key,
        )
    )
    if existing:
        if existing.request_hash not in (request_hash, legacy_request_hash):
            raise HTTPException(409, "Idempotency key was already used with different input")
        return _credit_note_view(existing)
    invoice = session.scalar(
        select(Invoice)
        .where(Invoice.id == invoice_id, Invoice.organization_id == organization.id)
        .with_for_update()
    )
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    existing = session.scalar(
        select(CreditNote).where(
            CreditNote.organization_id == organization.id,
            CreditNote.idempotency_key == key,
        )
    )
    if existing:
        if existing.request_hash not in (request_hash, legacy_request_hash):
            raise HTTPException(409, "Idempotency key was already used with different input")
        return _credit_note_view(existing)
    if body.currency != organization.currency:
        raise HTTPException(422, "Credit note currency must match organization currency")
    if body.amount > invoice_balance(session, organization.id, invoice):
        raise HTTPException(422, "Credit note exceeds the invoice's outstanding balance")
    if session.scalar(
        select(CreditNote.id).where(
            CreditNote.organization_id == organization.id,
            CreditNote.credit_note_number == body.credit_note_number,
        )
    ):
        raise HTTPException(409, "Credit note number already exists in this organization")
    credit_note = CreditNote(
        organization_id=organization.id,
        invoice_id=invoice.id,
        credit_note_number=body.credit_note_number,
        issue_date=body.issue_date,
        amount=body.amount,
        currency=body.currency,
        idempotency_key=key,
        request_hash=request_hash,
        created_by=user.id,
    )
    session.add(credit_note)
    session.flush()
    post_entry(
        session,
        organization_id=organization.id,
        entry_date=credit_note.issue_date,
        description=f"Credit note {credit_note.credit_note_number} applied",
        source_type="credit_note",
        source_id=credit_note.id,
        actor_id=user.id,
        lines=[
            (account_id(session, organization.id, "4100"), credit_note.amount, ZERO),
            (account_id(session, organization.id, "1100"), ZERO, credit_note.amount),
        ],
    )
    write_audit(
        session,
        organization_id=organization.id,
        actor_id=user.id,
        action="credit_note.created",
        entity_type="credit_note",
        entity_id=credit_note.id,
        details={"invoice_id": invoice.id, "amount": str(credit_note.amount), "number": credit_note.credit_note_number},
    )
    session.commit()
    return _credit_note_view(credit_note)


@router.post("/credit-notes/{credit_note_id}/reverse")
def reverse_credit_note(
    credit_note_id: str,
    session: SessionDep,
    user: Annotated[User, Depends(current_user)],
    scope: Annotated[tuple[Organization, Membership], Depends(current_scope)],
    idempotency_header: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    organization, membership = scope
    _write_allowed(membership)
    key = _idempotency_key(idempotency_header)
    credit_note = session.scalar(
        select(CreditNote).where(
            CreditNote.id == credit_note_id,
            CreditNote.organization_id == organization.id,
        )
    )
    if credit_note is None:
        raise HTTPException(404, "Credit note not found")
    if credit_note.reversed_at is not None:
        if credit_note.reversal_key != key:
            raise HTTPException(409, "Credit note has already been reversed")
        return {**_credit_note_view(credit_note), "status": "reversed"}
    invoice = session.scalar(
        select(Invoice)
        .where(Invoice.id == credit_note.invoice_id, Invoice.organization_id == organization.id)
        .with_for_update()
    )
    credit_note = session.scalar(
        select(CreditNote)
        .where(CreditNote.id == credit_note_id, CreditNote.organization_id == organization.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if invoice is None or credit_note is None:
        raise HTTPException(404, "Invoice or credit note not found")
    if credit_note.reversed_at is not None:
        if credit_note.reversal_key != key:
            raise HTTPException(409, "Credit note has already been reversed")
        return {**_credit_note_view(credit_note), "status": "reversed"}
    credit_note.reversed_at = utcnow()
    credit_note.reversal_key = key
    post_entry(
        session,
        organization_id=organization.id,
        entry_date=date.today(),
        description=f"Reverse credit note {credit_note.credit_note_number}",
        source_type="credit_note_reversal",
        source_id=credit_note.id,
        actor_id=user.id,
        lines=[
            (account_id(session, organization.id, "1100"), credit_note.amount, ZERO),
            (account_id(session, organization.id, "4100"), ZERO, credit_note.amount),
        ],
    )
    write_audit(
        session,
        organization_id=organization.id,
        actor_id=user.id,
        action="credit_note.reversed",
        entity_type="credit_note",
        entity_id=credit_note.id,
        details={"amount": str(credit_note.amount)},
    )
    session.commit()
    return {**_credit_note_view(credit_note), "status": "reversed"}


@router.post("/payments", status_code=status.HTTP_201_CREATED)
def create_payment(
    body: PaymentCreate,
    session: SessionDep,
    user: Annotated[User, Depends(current_user)],
    scope: Annotated[tuple[Organization, Membership], Depends(current_scope)],
    idempotency_header: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    organization, membership = scope
    _write_allowed(membership)
    key = _idempotency_key(idempotency_header)
    request_hash = _digest(body)
    existing = session.scalar(
        select(Payment).where(Payment.organization_id == organization.id, Payment.idempotency_key == key)
    )
    if existing:
        _record_idempotency(existing, request_hash)
        return _payment_view(session, organization.id, existing)
    _customer_in_scope(session, organization.id, body.customer_id)
    if body.currency != organization.currency:
        raise HTTPException(422, "Payment currency must match organization currency")
    payment = Payment(
        organization_id=organization.id,
        customer_id=body.customer_id,
        received_date=body.received_date,
        amount=body.amount,
        reference=body.reference,
        currency=body.currency,
        idempotency_key=key,
        request_hash=request_hash,
        created_by=user.id,
    )
    session.add(payment)
    session.flush()
    post_entry(
        session,
        organization_id=organization.id,
        entry_date=payment.received_date,
        description=f"Customer receipt {payment.reference or payment.id[:8]}",
        source_type="payment",
        source_id=payment.id,
        actor_id=user.id,
        lines=[
            (account_id(session, organization.id, "1000"), payment.amount, ZERO),
            (account_id(session, organization.id, "2000"), ZERO, payment.amount),
        ],
    )
    write_audit(
        session,
        organization_id=organization.id,
        actor_id=user.id,
        action="payment.created",
        entity_type="payment",
        entity_id=payment.id,
        details={"amount": str(payment.amount), "currency": payment.currency, "reference": payment.reference},
    )
    session.commit()
    return _payment_view(session, organization.id, payment)


@router.get("/payments")
def list_payments(
    session: SessionDep,
    scope: Annotated[tuple[Organization, Membership], Depends(current_scope)],
):
    organization, _ = scope
    rows = session.scalars(
        select(Payment).where(Payment.organization_id == organization.id).order_by(Payment.received_date.desc()).limit(500)
    ).all()
    return [_payment_view(session, organization.id, row) for row in rows]


@router.post("/payments/{payment_id}/reverse")
def reverse_payment(
    payment_id: str,
    session: SessionDep,
    user: Annotated[User, Depends(current_user)],
    scope: Annotated[tuple[Organization, Membership], Depends(current_scope)],
    idempotency_header: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    organization, membership = scope
    _write_allowed(membership)
    key = _idempotency_key(idempotency_header)
    payment = session.scalar(
        select(Payment).where(Payment.id == payment_id, Payment.organization_id == organization.id)
    )
    if payment is None:
        raise HTTPException(404, "Payment not found")
    payment = session.scalar(
        select(Payment)
        .where(Payment.id == payment_id, Payment.organization_id == organization.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if payment is None:
        raise HTTPException(404, "Payment not found")
    if payment.reversed_at is not None:
        if payment.reversal_key != key:
            raise HTTPException(409, "Payment has already been reversed")
        return _payment_view(session, organization.id, payment)
    if payment_allocated(session, organization.id, payment.id) > ZERO:
        raise HTTPException(409, "Reverse all payment allocations before reversing the receipt")
    if session.scalar(
        select(Payment.id).where(
            Payment.organization_id == organization.id,
            Payment.reversal_key == key,
            Payment.id != payment.id,
        )
    ):
        raise HTTPException(409, "Idempotency key was already used for another payment reversal")
    payment.reversal_key = key
    payment.reversed_at = utcnow()
    post_entry(
        session,
        organization_id=organization.id,
        entry_date=date.today(),
        description=f"Reverse customer receipt {payment.reference or payment.id[:8]}",
        source_type="payment_reversal",
        source_id=payment.id,
        actor_id=user.id,
        lines=[
            (account_id(session, organization.id, "2000"), payment.amount, ZERO),
            (account_id(session, organization.id, "1000"), ZERO, payment.amount),
        ],
    )
    write_audit(
        session,
        organization_id=organization.id,
        actor_id=user.id,
        action="payment.reversed",
        entity_type="payment",
        entity_id=payment.id,
        details={"amount": str(payment.amount), "reference": payment.reference},
    )
    session.commit()
    return _payment_view(session, organization.id, payment)


@router.post("/payments/{payment_id}/allocations", status_code=status.HTTP_201_CREATED)
def allocate_payment(
    payment_id: str,
    body: AllocationCreate,
    session: SessionDep,
    user: Annotated[User, Depends(current_user)],
    scope: Annotated[tuple[Organization, Membership], Depends(current_scope)],
    idempotency_header: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    organization, membership = scope
    _write_allowed(membership)
    key = _idempotency_key(idempotency_header)
    request_hash = _digest(body) + ":" + payment_id
    existing = session.scalar(
        select(PaymentAllocation).where(
            PaymentAllocation.organization_id == organization.id,
            PaymentAllocation.idempotency_key == key,
        )
    )
    if existing:
        if existing.payment_id != payment_id or existing.invoice_id != body.invoice_id or existing.amount != body.amount:
            raise HTTPException(409, "Idempotency key was already used with different input")
        return {
            "id": existing.id,
            "payment_id": existing.payment_id,
            "invoice_id": existing.invoice_id,
            "amount": str(existing.amount.quantize(CENT)),
            "created_at": existing.created_at,
        }
    # Lock both balances in a stable order so concurrent allocations cannot spend the
    # same unapplied cash or pay the same invoice balance twice on PostgreSQL.
    payment = session.scalar(
        select(Payment)
        .where(Payment.id == payment_id, Payment.organization_id == organization.id)
        .with_for_update()
    )
    invoice = session.scalar(
        select(Invoice)
        .where(Invoice.id == body.invoice_id, Invoice.organization_id == organization.id)
        .with_for_update()
    )
    if payment is None or invoice is None:
        raise HTTPException(404, "Payment or invoice not found")
    if payment.reversed_at is not None:
        raise HTTPException(409, "A reversed receipt cannot be allocated")
    if payment.customer_id != invoice.customer_id:
        raise HTTPException(422, "Payment and invoice must belong to the same customer")
    # A concurrent retry can create the same key while this request waits on the row lock.
    existing = session.scalar(
        select(PaymentAllocation).where(
            PaymentAllocation.organization_id == organization.id,
            PaymentAllocation.idempotency_key == key,
        )
    )
    if existing:
        if existing.payment_id != payment_id or existing.invoice_id != body.invoice_id or existing.amount != body.amount:
            raise HTTPException(409, "Idempotency key was already used with different input")
        return {
            "id": existing.id,
            "payment_id": existing.payment_id,
            "invoice_id": existing.invoice_id,
            "amount": existing.amount,
            "created_at": existing.created_at,
        }
    if body.amount > payment.amount - payment_allocated(session, organization.id, payment.id):
        raise HTTPException(422, "Allocation exceeds the payment's unapplied amount")
    if body.amount > invoice_balance(session, organization.id, invoice):
        raise HTTPException(422, "Allocation exceeds the invoice's outstanding balance")
    allocation = PaymentAllocation(
        organization_id=organization.id,
        payment_id=payment.id,
        invoice_id=invoice.id,
        amount=body.amount,
        idempotency_key=key,
        created_by=user.id,
    )
    session.add(allocation)
    session.flush()
    post_entry(
        session,
        organization_id=organization.id,
        entry_date=date.today(),
        description=f"Payment allocation to invoice {invoice.invoice_number}",
        source_type="payment_allocation",
        source_id=allocation.id,
        actor_id=user.id,
        lines=[
            (account_id(session, organization.id, "2000"), body.amount, ZERO),
            (account_id(session, organization.id, "1100"), ZERO, body.amount),
        ],
    )
    write_audit(
        session,
        organization_id=organization.id,
        actor_id=user.id,
        action="payment.allocation_created",
        entity_type="payment_allocation",
        entity_id=allocation.id,
        details={"payment_id": payment.id, "invoice_id": invoice.id, "amount": str(body.amount)},
    )
    session.commit()
    return {
        "id": allocation.id,
        "payment_id": allocation.payment_id,
        "invoice_id": allocation.invoice_id,
        "amount": str(allocation.amount.quantize(CENT)),
        "created_at": allocation.created_at,
        "invoice_outstanding_amount": str(invoice_balance(session, organization.id, invoice)),
    }


@router.post("/allocations/{allocation_id}/reverse")
def reverse_allocation(
    allocation_id: str,
    session: SessionDep,
    user: Annotated[User, Depends(current_user)],
    scope: Annotated[tuple[Organization, Membership], Depends(current_scope)],
    idempotency_header: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    organization, membership = scope
    _write_allowed(membership)
    key = _idempotency_key(idempotency_header)
    allocation = session.scalar(
        select(PaymentAllocation).where(
            PaymentAllocation.id == allocation_id,
            PaymentAllocation.organization_id == organization.id,
        )
    )
    if allocation is None:
        raise HTTPException(404, "Allocation not found")
    payment = session.scalar(
        select(Payment)
        .where(Payment.id == allocation.payment_id, Payment.organization_id == organization.id)
        .with_for_update()
    )
    invoice = session.scalar(
        select(Invoice)
        .where(Invoice.id == allocation.invoice_id, Invoice.organization_id == organization.id)
        .with_for_update()
    )
    allocation = session.scalar(
        select(PaymentAllocation)
        .where(
            PaymentAllocation.id == allocation_id,
            PaymentAllocation.organization_id == organization.id,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if allocation is None or payment is None or invoice is None:
        raise HTTPException(404, "Allocation, payment, or invoice not found")
    if allocation.reversal_key:
        if allocation.reversal_key != key:
            raise HTTPException(409, "Allocation has already been reversed")
        return {"id": allocation.id, "reversed_amount": str(allocation.reversed_amount), "status": "reversed"}
    if allocation.reversal_key:
        if allocation.reversal_key != key:
            raise HTTPException(409, "Allocation has already been reversed")
        return {"id": allocation.id, "reversed_amount": allocation.reversed_amount, "status": "reversed"}
    remaining = allocation.amount - allocation.reversed_amount
    if remaining <= ZERO:
        raise HTTPException(409, "Allocation has no remaining amount to reverse")
    allocation.reversed_amount = allocation.amount
    allocation.reversal_key = key
    post_entry(
        session,
        organization_id=organization.id,
        entry_date=date.today(),
        description=f"Reverse allocation for invoice {invoice.invoice_number}",
        source_type="allocation_reversal",
        source_id=allocation.id,
        actor_id=user.id,
        lines=[
            (account_id(session, organization.id, "1100"), remaining, ZERO),
            (account_id(session, organization.id, "2000"), ZERO, remaining),
        ],
    )
    write_audit(
        session,
        organization_id=organization.id,
        actor_id=user.id,
        action="payment.allocation_reversed",
        entity_type="payment_allocation",
        entity_id=allocation.id,
        details={"amount": str(remaining)},
    )
    session.commit()
    return {"id": allocation.id, "reversed_amount": str(allocation.reversed_amount), "status": "reversed"}


@router.get("/ledger/trial-balance")
def trial_balance(
    session: SessionDep,
    scope: Annotated[tuple[Organization, Membership], Depends(current_scope)],
):
    organization, _ = scope
    rows = session.execute(
        select(
            LedgerAccount.code,
            LedgerAccount.name,
            func.coalesce(func.sum(JournalLine.debit), 0).label("debits"),
            func.coalesce(func.sum(JournalLine.credit), 0).label("credits"),
        )
        .join(JournalLine, JournalLine.account_id == LedgerAccount.id, isouter=True)
        .join(JournalEntry, JournalEntry.id == JournalLine.entry_id, isouter=True)
        .where(LedgerAccount.organization_id == organization.id)
        .group_by(LedgerAccount.id)
        .order_by(LedgerAccount.code)
    ).all()
    accounts = [
        {"code": code, "name": name, "debits": str(Decimal(debits or 0).quantize(CENT)), "credits": str(Decimal(credits or 0).quantize(CENT))}
        for code, name, debits, credits in rows
    ]
    debits = sum((Decimal(row["debits"]) for row in accounts), ZERO).quantize(CENT)
    credits = sum((Decimal(row["credits"]) for row in accounts), ZERO).quantize(CENT)
    return {"currency": organization.currency, "accounts": accounts, "total_debits": str(debits), "total_credits": str(credits), "balanced": debits == credits}


@router.get("/audit-events")
def list_audit_events(
    session: SessionDep,
    scope: Annotated[tuple[Organization, Membership], Depends(current_scope)],
):
    organization, _ = scope
    rows = session.scalars(
        select(AuditEvent).where(AuditEvent.organization_id == organization.id).order_by(AuditEvent.created_at.desc()).limit(500)
    ).all()
    return [
        {
            "id": row.id,
            "actor_user_id": row.actor_user_id,
            "action": row.action,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "details": row.details,
            "created_at": row.created_at,
        }
        for row in rows
    ]
