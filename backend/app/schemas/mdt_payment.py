"""Schemas for the simulated MDT consultation fee payment flow."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import Field

from app.schemas.base import CamelModel
from app.schemas.enums import MdtFeeType


class MdtPaymentOrderStatus(StrEnum):
    """payment_order.status: 0 pending, 1 paid, 2 closed, 3 refunded."""

    pending = "pending"
    paid = "paid"
    closed = "closed"
    refunded = "refunded"


class MdtPaymentOrderRead(CamelModel):
    """Patient-visible MDT fee order metadata."""

    id: int = Field(ge=1)
    order_no: str = Field(min_length=1, max_length=40)
    mdt_consultation_id: int = Field(ge=1)
    amount: Decimal = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)
    status: MdtPaymentOrderStatus
    price_source: int = Field(ge=1, le=2)
    payment_channel: str | None = Field(default=None, max_length=50)
    payment_trade_no: str | None = Field(default=None, max_length=100)
    created_at: datetime
    paid_at: datetime | None = None
    closed_at: datetime | None = None
    refunded_at: datetime | None = None


class MdtFeeOrderRead(CamelModel):
    """Current fee requirement and active MDT fee order, if any."""

    payment_required: bool
    fee_type: MdtFeeType
    fee_amount: Decimal = Field(ge=0)
    fee_confirmed_amount: Decimal | None = Field(default=None, ge=0)
    fee_confirmed_at: datetime | None = None
    order: MdtPaymentOrderRead | None = None
