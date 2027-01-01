"""Doctor APIs for MDT 3C final-opinion review and MDT report generation."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_doctor_id,
    get_mdt_final_opinion_service,
    get_mdt_rediscussion_background_runner,
    get_mdt_report_service,
)
from app.db.session import get_db
from app.schemas.mdt_final_opinion import (
    MdtFinalOpinionConfirmRequest,
    MdtFinalOpinionRead,
    MdtFinalOpinionReturnRead,
    MdtFinalOpinionReturnRequest,
    MdtFinalOpinionUpdateRequest,
)
from app.schemas.mdt_report import MdtReportGenerationRead
from app.services.mdt_errors import (
    MdtConsultationConflictError,
    MdtConsultationForbiddenError,
    MdtConsultationNotFoundError,
    MdtConsultationStateError,
    MdtConsultationUnavailableError,
)
from app.services.mdt_final_opinion_service import MdtFinalOpinionService
from app.services.mdt_report_service import MdtReportService

router = APIRouter()


@contextmanager
def _translate_3c_errors() -> Iterator[None]:
    try:
        yield
    except MdtConsultationNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="MDT consultation was not found",
        ) from None
    except MdtConsultationForbiddenError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the initiating doctor can review the MDT final opinion",
        ) from None
    except (MdtConsultationConflictError, MdtConsultationStateError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="MDT final opinion cannot be used in its current state",
        ) from None
    except MdtConsultationUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MDT final opinion service is temporarily unavailable",
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MDT final opinion persistence is unavailable",
        ) from None


@router.get(
    "/doctor/mdt-consultations/{consultation_id}/final-opinion",
    response_model=MdtFinalOpinionRead,
    summary="Read the current MDT final-opinion draft",
)
def get_mdt_final_opinion(
    consultation_id: int,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        MdtFinalOpinionService,
        Depends(get_mdt_final_opinion_service),
    ],
) -> MdtFinalOpinionRead:
    with _translate_3c_errors():
        return service.get_or_create_draft(doctor_id, consultation_id)


@router.put(
    "/doctor/mdt-consultations/{consultation_id}/final-opinion",
    response_model=MdtFinalOpinionRead,
    summary="Save the doctor's edited MDT final-opinion draft",
)
def update_mdt_final_opinion(
    consultation_id: int,
    request: MdtFinalOpinionUpdateRequest,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        MdtFinalOpinionService,
        Depends(get_mdt_final_opinion_service),
    ],
) -> MdtFinalOpinionRead:
    with _translate_3c_errors():
        return service.save_review(doctor_id, consultation_id, request)


@router.post(
    "/doctor/mdt-consultations/{consultation_id}/final-opinion/confirm",
    response_model=MdtFinalOpinionRead,
    summary="Explicitly confirm the MDT final opinion",
)
def confirm_mdt_final_opinion(
    consultation_id: int,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        MdtFinalOpinionService,
        Depends(get_mdt_final_opinion_service),
    ],
    request: MdtFinalOpinionConfirmRequest | None = None,
) -> MdtFinalOpinionRead:
    with _translate_3c_errors():
        return service.confirm(doctor_id, consultation_id, request)


@router.post(
    "/doctor/mdt-consultations/{consultation_id}/final-opinion/return",
    response_model=MdtFinalOpinionReturnRead,
    summary="Return the final opinion and append a new 3B discussion round",
)
def return_mdt_final_opinion(
    consultation_id: int,
    request: MdtFinalOpinionReturnRequest,
    background_tasks: BackgroundTasks,
    db: Annotated[Session, Depends(get_db)],
    background_runner: Annotated[
        Callable[[int, Any], None],
        Depends(get_mdt_rediscussion_background_runner),
    ],
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        MdtFinalOpinionService,
        Depends(get_mdt_final_opinion_service),
    ],
) -> MdtFinalOpinionReturnRead:
    with _translate_3c_errors():
        result = service.return_for_rediscussion(
            doctor_id,
            consultation_id,
            request,
        )
    background_tasks.add_task(
        background_runner,
        consultation_id,
        db.get_bind(),
    )
    return result


@router.post(
    "/doctor/mdt-consultations/{consultation_id}/report",
    response_model=MdtReportGenerationRead,
    summary="Generate the MDT report from the confirmed final opinion",
)
def generate_mdt_report(
    consultation_id: int,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        MdtReportService,
        Depends(get_mdt_report_service),
    ],
) -> MdtReportGenerationRead:
    with _translate_3c_errors():
        return service.generate_report(doctor_id, consultation_id)
