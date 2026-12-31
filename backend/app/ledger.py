from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import (
    AuditEvent,
    CreditNote,
    Invoice,
    JournalEntry,
    JournalLine,
    LedgerAccount,
    Payment,
    PaymentAllocation,
)

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def account_id(session: Session, organization_id: str, code: str) -> str:
    account = session.scalar(
        select(LedgerAccount).where(
            LedgerAccount.organization_id == organization_id,
            LedgerAccount.code == code,
        )
    )
    if account is None:
        raise RuntimeError(f"Required chart-of-accounts entry {code} is missing")
    return account.id


def post_entry(
    session: Session,
    *,
    organization_id: str,
    entry_date,
    description: str,
    source_type: str,
    source_id: str,
    actor_id: str,
    lines: list[tuple[str, Decimal, Decimal]],
) -> JournalEntry:
    debit_total = sum((debit for _, debit, _ in lines), ZERO)
    credit_total = sum((credit for _, _, credit in lines), ZERO)
    if debit_total <= ZERO or debit_total != credit_total:
        raise ValueError("Journal entry must have equal positive debits and credits")
    if any((debit < ZERO or credit < ZERO or (debit > ZERO) == (credit > ZERO)) for _, debit, credit in lines):
        raise ValueError("Each journal line must contain either a debit or a credit")
    entry = JournalEntry(
        organization_id=organization_id,
        entry_date=entry_date,
        description=description,
        source_type=source_type,
        source_id=source_id,
        created_by=actor_id,
        lines=[JournalLine(account_id=code, debit=debit, credit=credit) for code, debit, credit in lines],
    )
    session.add(entry)
    return entry


def invoice_allocated(session: Session, organization_id: str, invoice_id: str) -> Decimal:
    amount = session.scalar(
        select(func.coalesce(func.sum(PaymentAllocation.amount - PaymentAllocation.reversed_amount), 0)).where(
            PaymentAllocation.organization_id == organization_id,
            PaymentAllocation.invoice_id == invoice_id,
        )
    )
    return Decimal(amount or 0).quantize(CENT)


def payment_allocated(session: Session, organization_id: str, payment_id: str) -> Decimal:
    amount = session.scalar(
        select(func.coalesce(func.sum(PaymentAllocation.amount - PaymentAllocation.reversed_amount), 0)).where(
            PaymentAllocation.organization_id == organization_id,
            PaymentAllocation.payment_id == payment_id,
        )
    )
    return Decimal(amount or 0).quantize(CENT)


def invoice_balance(session: Session, organization_id: str, invoice: Invoice) -> Decimal:
    credits = session.scalar(
        select(func.coalesce(func.sum(CreditNote.amount), 0)).where(
            CreditNote.organization_id == organization_id,
            CreditNote.invoice_id == invoice.id,
            CreditNote.reversed_at.is_(None),
        )
    )
    return (
        invoice.total_amount
        - invoice_allocated(session, organization_id, invoice.id)
        - Decimal(credits or 0)
    ).quantize(CENT)


def invoice_credited(session: Session, organization_id: str, invoice_id: str) -> Decimal:
    amount = session.scalar(
        select(func.coalesce(func.sum(CreditNote.amount), 0)).where(
            CreditNote.organization_id == organization_id,
            CreditNote.invoice_id == invoice_id,
            CreditNote.reversed_at.is_(None),
        )
    )
    return Decimal(amount or 0).quantize(CENT)


def write_audit(
    session: Session,
    *,
    organization_id: str,
    actor_id: str,
    action: str,
    entity_type: str,
    entity_id: str,
    details: dict,
) -> None:
    session.add(
        AuditEvent(
            organization_id=organization_id,
            actor_user_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
        )
    )
