"""Patient AI medical report generation and query endpoints."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies import (
    get_current_patient_id,
    get_medical_report_service,
)
from app.schemas.report import (
    MedicalReportDetail,
    MedicalReportListResponse,
)
from app.services.medical_report_errors import (
    MedicalReportConflictError,
    MedicalReportModelInvalidError,
    MedicalReportModelUnavailableError,
    MedicalReportNotFoundError,
    MedicalReportStateError,
    MedicalReportUnavailableError,
)
from app.services.medical_report_service import MedicalReportService

router = APIRouter()


@contextmanager
def _translate_report_errors() -> Iterator[None]:
    try:
        yield
    except MedicalReportNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="AI consultation or medical report was not found",
        ) from None
    except (MedicalReportConflictError, MedicalReportStateError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Medical report is not available for this consultation",
        ) from None
    except MedicalReportModelInvalidError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI report content was invalid",
        ) from None
    except (
        MedicalReportModelUnavailableError,
        MedicalReportUnavailableError,
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI report service is temporarily unavailable",
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Medical report persistence is unavailable",
        ) from None


@router.post(
    "/ai-consultations/{consultation_id}/report",
    response_model=MedicalReportDetail,
    summary="Generate and persist an AI consultation report",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Patient role is required"},
        404: {"description": "Consultation was not found"},
        409: {"description": "Consultation is not ready or report state is invalid"},
        502: {"description": "AI report content was invalid"},
        503: {"description": "AI report service is unavailable"},
    },
)
def generate_ai_consultation_report(
    consultation_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        MedicalReportService,
        Depends(get_medical_report_service),
    ],
) -> MedicalReportDetail:
    with _translate_report_errors():
        return service.generate_report(patient_id, consultation_id)


@router.get(
    "/medical-reports",
    response_model=MedicalReportListResponse,
    summary="List the current patient's AI medical reports",
)
def list_medical_reports(
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        MedicalReportService,
        Depends(get_medical_report_service),
    ],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 20,
) -> MedicalReportListResponse:
    with _translate_report_errors():
        return service.list_reports(
            patient_id,
            page=page,
            page_size=page_size,
        )


@router.get(
    "/medical-reports/{report_id}",
    response_model=MedicalReportDetail,
    summary="Get one patient-owned AI medical report",
    responses={404: {"description": "Medical report was not found"}},
)
def get_medical_report(
    report_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        MedicalReportService,
        Depends(get_medical_report_service),
    ],
) -> MedicalReportDetail:
    with _translate_report_errors():
        return service.get_report(patient_id, report_id)
