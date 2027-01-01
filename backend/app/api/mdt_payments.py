"""Patient APIs for querying and simulated payment of MDT consultation fees."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies import (
    get_current_patient_id,
    get_mdt_payment_service,
)
from app.schemas.mdt_payment import MdtFeeOrderRead, MdtPaymentOrderRead
from app.services.mdt_errors import (
    MdtConsultationConflictError,
    MdtConsultationNotFoundError,
    MdtConsultationStateError,
    MdtConsultationUnavailableError,
)
from app.services.mdt_payment_service import MdtPaymentService

router = APIRouter()


@contextmanager
def _translate_payment_errors() -> Iterator[None]:
    try:
        yield
    except MdtConsultationNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="MDT consultation was not found",
        ) from None
    except (MdtConsultationConflictError, MdtConsultationStateError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="MDT consultation fee cannot be paid in its current state",
        ) from None
    except MdtConsultationUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MDT payment service is temporarily unavailable",
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MDT payment persistence is unavailable",
        ) from None


@router.get(
    "/mdt-consultations/{consultation_id}/fee-order",
    response_model=MdtFeeOrderRead,
    summary="Get the current patient's MDT fee requirement and order",
)
def get_mdt_fee_order(
    consultation_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        MdtPaymentService,
        Depends(get_mdt_payment_service),
    ],
) -> MdtFeeOrderRead:
    with _translate_payment_errors():
        return service.get_fee_order(patient_id, consultation_id)


@router.post(
    "/mdt-consultations/{consultation_id}/fee-order/pay",
    response_model=MdtPaymentOrderRead,
    summary="Simulate patient payment for the server-confirmed MDT fee",
)
def pay_mdt_fee_order(
    consultation_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        MdtPaymentService,
        Depends(get_mdt_payment_service),
    ],
) -> MdtPaymentOrderRead:
    with _translate_payment_errors():
        return service.pay_fee(patient_id, consultation_id)
