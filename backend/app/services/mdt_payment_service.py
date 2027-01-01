"""Simulated MDT consultation fee order and payment service."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.mdt import MdtConsultation
from app.models.payment import PaymentOrder
from app.schemas.enums import MdtFeeType
from app.schemas.mdt_payment import (
    MdtFeeOrderRead,
    MdtPaymentOrderRead,
    MdtPaymentOrderStatus,
)
from app.services.mdt_errors import (
    MdtConsultationConflictError,
    MdtConsultationNotFoundError,
    MdtConsultationStateError,
    MdtConsultationUnavailableError,
)

_FEE_TYPE_FROM_INT = {
    0: MdtFeeType.free,
    1: MdtFeeType.paid,
}
_ORDER_STATUS_FROM_INT = {
    0: MdtPaymentOrderStatus.pending,
    1: MdtPaymentOrderStatus.paid,
    2: MdtPaymentOrderStatus.closed,
    3: MdtPaymentOrderStatus.refunded,
}


class MdtPaymentService:
    """Own patient-scoped, idempotent MDT consultation fee orders."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_fee_order(
        self,
        patient_id: int,
        consultation_id: int,
    ) -> MdtFeeOrderRead:
        """Return the current fee requirement and active order, creating one
        for a confirmed paid consultation if necessary.
        """

        try:
            consultation = self._lock_owned_consultation(
                patient_id,
                consultation_id,
            )
            fee_type = _FEE_TYPE_FROM_INT.get(consultation.fee_type)
            if fee_type is None:
                raise MdtConsultationStateError(
                    "MDT consultation fee type is invalid"
                )
            if fee_type == MdtFeeType.free:
                return self._fee_order_read(consultation, fee_type, None)
            order = self._ensure_order_locked(consultation)
            self._session.commit()
            return self._fee_order_read(
                consultation,
                fee_type,
                self._read_order(order),
            )
        except MdtConsultationNotFoundError:
            self._session.rollback()
            raise
        except MdtConsultationConflictError:
            self._session.rollback()
            raise
        except MdtConsultationStateError:
            self._session.rollback()
            raise
        except Exception as exc:
            self._session.rollback()
            raise MdtConsultationUnavailableError(
                "MDT fee order is unavailable"
            ) from exc

    def pay_fee(
        self,
        patient_id: int,
        consultation_id: int,
    ) -> MdtPaymentOrderRead:
        """Simulate one patient payment for the server-confirmed MDT fee."""

        try:
            consultation = self._lock_owned_consultation(
                patient_id,
                consultation_id,
            )
            if consultation.fee_type != 1:
                raise MdtConsultationConflictError(
                    "free MDT consultation does not require payment"
                )
            order = self._ensure_order_locked(consultation)
            if order.status == 1:
                self._session.commit()
                return self._read_order(order)
            if order.status != 0:
                raise MdtConsultationConflictError(
                    "MDT fee order can no longer be paid"
                )
            now = _now()
            order.status = 1
            order.paid_at = now
            order.payment_channel = "mock"
            order.payment_trade_no = f"MOCK-MDT-{uuid4().hex[:24].upper()}"
            self._session.commit()
            return self._read_order(order)
        except MdtConsultationNotFoundError:
            self._session.rollback()
            raise
        except MdtConsultationConflictError:
            self._session.rollback()
            raise
        except MdtConsultationStateError:
            self._session.rollback()
            raise
        except Exception as exc:
            self._session.rollback()
            raise MdtConsultationUnavailableError(
                "MDT fee payment is unavailable"
            ) from exc

    def _lock_owned_consultation(
        self,
        patient_id: int,
        consultation_id: int,
    ) -> MdtConsultation:
        consultation = self._session.scalars(
            select(MdtConsultation)
            .where(
                MdtConsultation.id == consultation_id,
                MdtConsultation.patient_id == patient_id,
            )
            .with_for_update()
        ).first()
        if consultation is None:
            raise MdtConsultationNotFoundError(
                "MDT consultation was not found"
            )
        return consultation

    def _ensure_order_locked(
        self,
        consultation: MdtConsultation,
    ) -> PaymentOrder:
        if (
            consultation.fee_confirmed_at is None
            or consultation.fee_confirmed_amount is None
            or consultation.fee_confirmed_amount != consultation.fee_amount
        ):
            raise MdtConsultationConflictError(
                "MDT fee scheme must be confirmed before payment"
            )
        order = self._session.scalars(
            select(PaymentOrder)
            .where(
                PaymentOrder.mdt_consultation_id == consultation.id,
                PaymentOrder.status.in_((0, 1)),
            )
            .with_for_update()
        ).first()
        if order is not None:
            return order
        order = PaymentOrder(
            order_no=f"PAY-MDT-{uuid4().hex[:20].upper()}",
            mdt_consultation_id=consultation.id,
            amount=Decimal(consultation.fee_confirmed_amount),
            currency="CNY",
            status=0,
            price_source=2,
        )
        self._session.add(order)
        try:
            self._session.flush()
        except IntegrityError:
            # Two concurrent first-payment requests: the generated active
            # consultation unique key is authoritative.
            self._session.rollback()
            locked = self._session.scalars(
                select(MdtConsultation)
                .where(
                    MdtConsultation.id == consultation.id,
                    MdtConsultation.patient_id == consultation.patient_id,
                )
                .with_for_update()
            ).first()
            if locked is None:
                raise MdtConsultationNotFoundError(
                    "MDT consultation was not found"
                )
            order = self._session.scalars(
                select(PaymentOrder)
                .where(
                    PaymentOrder.mdt_consultation_id == consultation.id,
                    PaymentOrder.status.in_((0, 1)),
                )
                .with_for_update()
            ).first()
            if order is None:
                raise MdtConsultationConflictError(
                    "MDT fee order could not be created"
                )
            return order
        self._session.refresh(order)
        return order

    def _read_order(self, order: PaymentOrder) -> MdtPaymentOrderRead:
        status = _ORDER_STATUS_FROM_INT.get(order.status)
        if status is None:
            raise MdtConsultationStateError(
                "MDT fee order status is invalid"
            )
        return MdtPaymentOrderRead(
            id=order.id,
            order_no=order.order_no,
            mdt_consultation_id=order.mdt_consultation_id,
            amount=order.amount,
            currency=order.currency,
            status=status,
            price_source=order.price_source,
            payment_channel=order.payment_channel,
            payment_trade_no=order.payment_trade_no,
            created_at=order.created_at,
            paid_at=order.paid_at,
            closed_at=order.closed_at,
            refunded_at=order.refunded_at,
        )

    def _fee_order_read(
        self,
        consultation: MdtConsultation,
        fee_type: MdtFeeType,
        order: MdtPaymentOrderRead | None,
    ) -> MdtFeeOrderRead:
        return MdtFeeOrderRead(
            payment_required=fee_type == MdtFeeType.paid,
            fee_type=fee_type,
            fee_amount=consultation.fee_amount,
            fee_confirmed_amount=consultation.fee_confirmed_amount,
            fee_confirmed_at=consultation.fee_confirmed_at,
            order=order,
        )


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)
