from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

import re

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from typing_extensions import Annotated


Money = Annotated[Decimal, Field(gt=Decimal("0"), max_digits=18, decimal_places=2)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180)]
IdempotencyKey = Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=128)]


class RegisterRequest(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=320)]
    full_name: Name
    password: Annotated[str, Field(min_length=12, max_length=128)]
    organization_name: Name

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address")
        return value


class LoginRequest(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=320)]
    password: Annotated[str, Field(min_length=1, max_length=128)]

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address")
        return value


class CustomerCreate(BaseModel):
    name: Name
    gstin: Annotated[str | None, Field(pattern=r"^[0-9A-Z]{15}$", max_length=15)] = None


class InvoiceCreate(BaseModel):
    customer_id: str
    invoice_number: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    issue_date: date
    due_date: date
    total_amount: Money
    currency: Literal["INR"] = "INR"

    @field_validator("invoice_number")
    @classmethod
    def invoice_number_must_have_text(cls, value: str) -> str:
        if not value:
            raise ValueError("Invoice number cannot be blank")
        return value


class PaymentCreate(BaseModel):
    customer_id: str
    received_date: date
    amount: Money
    reference: Annotated[str | None, StringConstraints(strip_whitespace=True, max_length=120)] = None
    currency: Literal["INR"] = "INR"


class CreditNoteCreate(BaseModel):
    credit_note_number: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    issue_date: date
    amount: Money
    currency: Literal["INR"] = "INR"


class AllocationCreate(BaseModel):
    invoice_id: str
    amount: Money


class AllocationView(BaseModel):
    id: str
    invoice_id: str
    amount: Decimal
    reversed_amount: Decimal
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HealthView(BaseModel):
    status: str
    database: str
