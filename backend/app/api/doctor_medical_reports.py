"""Doctor-facing AI report review endpoints."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies import (
    get_ai_attachment_service,
    get_current_account,
    get_current_doctor_id,
    get_doctor_report_review_service,
)
from app.services.ai_attachment_service import (
    AIAttachmentService,
    AttachmentError,
)
from app.schemas.doctor_report import (
    ApproveMedicalReportRequest,
    DoctorReportDetail,
    DoctorReportListResponse,
    ReturnMedicalReportRequest,
)
from app.services.auth_service import AuthenticatedAccount
from app.services.doctor_report_errors import (
    DoctorReportConflictError,
    DoctorReportNotFoundError,
    DoctorReportStateError,
    DoctorReportUnavailableError,
)
from app.services.doctor_report_review_service import (
    DoctorReportReviewService,
)

router = APIRouter()


@contextmanager
def _translate_doctor_report_errors() -> Iterator[None]:
    try:
        yield
    except DoctorReportNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="AI medical report was not found",
        ) from None
    except (DoctorReportConflictError, DoctorReportStateError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="AI medical report cannot be reviewed in its current state",
        ) from None
    except DoctorReportUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI medical report review is temporarily unavailable",
        ) from None
    except AttachmentError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI medical report review persistence is unavailable",
        ) from None


@router.get(
    "/pending",
    response_model=DoctorReportListResponse,
    summary="List AI reports pending doctor review",
)
def list_pending_doctor_reports(
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        DoctorReportReviewService,
        Depends(get_doctor_report_review_service),
    ],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 20,
) -> DoctorReportListResponse:
    with _translate_doctor_report_errors():
        return service.list_pending(
            doctor_id,
            page=page,
            page_size=page_size,
        )


@router.get(
    "/{report_id}",
    response_model=DoctorReportDetail,
    summary="Get one AI report for doctor review",
)
def get_doctor_report(
    report_id: int,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        DoctorReportReviewService,
        Depends(get_doctor_report_review_service),
    ],
) -> DoctorReportDetail:
    with _translate_doctor_report_errors():
        return service.get_detail(doctor_id, report_id)


@router.get(
    "/{report_id}/attachments/{attachment_id}",
    summary="Download an attachment visible in one authorized report detail",
)
def get_doctor_report_attachment(
    report_id: int,
    attachment_id: int,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        DoctorReportReviewService,
        Depends(get_doctor_report_review_service),
    ],
    attachment_service: Annotated[
        AIAttachmentService,
        Depends(get_ai_attachment_service),
    ],
) -> FileResponse:
    with _translate_doctor_report_errors():
        detail = service.get_detail(doctor_id, report_id)
        attachment = attachment_service.get_consultation_attachment(
            detail.consultation.id,
            attachment_id,
        )
    return FileResponse(
        attachment.path,
        media_type=attachment.mime_type,
        filename=attachment.file_name,
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.post(
    "/{report_id}/approve",
    response_model=DoctorReportDetail,
    summary="Approve and automatically publish an AI report",
)
def approve_doctor_report(
    report_id: int,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    principal: Annotated[AuthenticatedAccount, Depends(get_current_account)],
    service: Annotated[
        DoctorReportReviewService,
        Depends(get_doctor_report_review_service),
    ],
    payload: ApproveMedicalReportRequest | None = None,
) -> DoctorReportDetail:
    with _translate_doctor_report_errors():
        return service.approve(
            doctor_id,
            principal.account_id,
            report_id,
            comment=payload.comment if payload is not None else None,
        )


@router.post(
    "/{report_id}/return",
    response_model=DoctorReportDetail,
    summary="Return an AI report with a required reason",
)
def return_doctor_report(
    report_id: int,
    payload: ReturnMedicalReportRequest,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    principal: Annotated[AuthenticatedAccount, Depends(get_current_account)],
    service: Annotated[
        DoctorReportReviewService,
        Depends(get_doctor_report_review_service),
    ],
) -> DoctorReportDetail:
    with _translate_doctor_report_errors():
        return service.return_report(
            doctor_id,
            principal.account_id,
            report_id,
            reason=payload.reason,
        )
