"""Patient AI consultation API endpoints."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies import (
    get_ai_attachment_service,
    get_ai_consultation_service,
    get_current_patient_id,
)
from app.schemas.ai_consultation import (
    AIConsultationAttachmentUploadResponse,
    AIConsultationListResponse,
    AIConsultationMessagePage,
    AIConsultationRead,
    CompleteAIConsultationRequest,
    CompleteAIConsultationResponse,
    ConsultationCreateRequest,
    SendAIConsultationMessageRequest,
    SendAIConsultationMessageResponse,
)
from app.schemas.enums import ConsultationStatus
from app.services.ai_attachment_service import (
    AIAttachmentService,
    AttachmentError,
)
from app.services.ai_consultation_service import AIConsultationService
from app.services.consultation_errors import (
    ConsultationConflictError,
    ConsultationIncompleteError,
    ConsultationModelInvalidError,
    ConsultationModelUnavailableError,
    ConsultationNotFoundError,
    ConsultationSkillUnavailableError,
    ConsultationStateError,
    ConsultationUnavailableError,
)

router = APIRouter()


@contextmanager
def _translate_service_errors() -> Iterator[None]:
    try:
        yield
    except ConsultationNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="AI consultation was not found",
        ) from None
    except ConsultationIncompleteError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Consultation still requires more information before completion",
        ) from None
    except (
        ConsultationConflictError,
        ConsultationStateError,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="AI consultation was updated or its context is unavailable",
        ) from None
    except ConsultationModelInvalidError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI service returned an invalid response",
        ) from None
    except ConsultationSkillUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Consultation skill is unavailable",
        ) from None
    except (
        ConsultationModelUnavailableError,
        ConsultationUnavailableError,
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI service is temporarily unavailable",
        ) from None
    except AttachmentError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI consultation persistence is unavailable",
        ) from None


@router.post(
    "/attachments",
    response_model=AIConsultationAttachmentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Stage one image or file upload for a patient consultation message",
)
async def upload_consultation_attachment(
    request: Request,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        AIAttachmentService,
        Depends(get_ai_attachment_service),
    ],
    file_name: Annotated[
        str,
        Query(alias="fileName", min_length=1, max_length=255),
    ],
) -> AIConsultationAttachmentUploadResponse:
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > service.max_upload_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="attachment file is too large",
                )
        except ValueError:
            pass
    data = await request.body()
    if len(data) > service.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="attachment file is too large",
        )
    with _translate_service_errors():
        return service.store_pending(
            patient_id,
            file_name=file_name,
            content_type=request.headers.get("content-type"),
            data=data,
        )


@router.get(
    "/attachments/{attachment_id}",
    summary="Download one image or file owned by the current patient",
)
def download_consultation_attachment(
    attachment_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        AIAttachmentService,
        Depends(get_ai_attachment_service),
    ],
) -> FileResponse:
    with _translate_service_errors():
        attachment = service.get_patient_attachment(patient_id, attachment_id)
    return FileResponse(
        attachment.path,
        media_type=attachment.mime_type,
        filename=attachment.file_name,
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.post(
    "",
    response_model=AIConsultationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create an AI consultation",
)
def create_consultation(
    request: ConsultationCreateRequest,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        AIConsultationService,
        Depends(get_ai_consultation_service),
    ],
) -> AIConsultationRead:
    with _translate_service_errors():
        return service.create(patient_id, request)


@router.post(
    "/{consultation_id}/messages",
    response_model=SendAIConsultationMessageResponse,
    summary="Send one patient message and persist the AI reply",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Patient role is required"},
        404: {"description": "Consultation was not found"},
        409: {"description": "Stale sequence, completed consultation, or idempotency conflict"},
        422: {"description": "Request validation failed"},
        502: {"description": "AI response was invalid"},
        503: {"description": "AI or persistence service is unavailable"},
    },
)
def send_consultation_message(
    consultation_id: int,
    request: SendAIConsultationMessageRequest,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        AIConsultationService,
        Depends(get_ai_consultation_service),
    ],
) -> SendAIConsultationMessageResponse:
    with _translate_service_errors():
        return service.send(patient_id, consultation_id, request)


@router.post(
    "/{consultation_id}/complete",
    response_model=CompleteAIConsultationResponse,
    summary="End an ongoing consultation, optionally with remaining information gaps",
)
def complete_consultation(
    consultation_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        AIConsultationService,
        Depends(get_ai_consultation_service),
    ],
    payload: CompleteAIConsultationRequest | None = None,
) -> CompleteAIConsultationResponse:
    with _translate_service_errors():
        return service.complete(
            patient_id,
            consultation_id,
            allow_incomplete=(
                payload.allow_incomplete if payload is not None else False
            ),
        )


@router.post(
    "/{consultation_id}/cancel",
    response_model=AIConsultationRead,
    summary="Cancel an ongoing consultation",
)
def cancel_consultation(
    consultation_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        AIConsultationService,
        Depends(get_ai_consultation_service),
    ],
) -> AIConsultationRead:
    with _translate_service_errors():
        return service.cancel(patient_id, consultation_id)


@router.get(
    "",
    response_model=AIConsultationListResponse,
    summary="List the current patient's AI consultations",
)
def list_consultations(
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        AIConsultationService,
        Depends(get_ai_consultation_service),
    ],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 20,
    consultation_status: Annotated[
        ConsultationStatus | None,
        Query(alias="status"),
    ] = None,
) -> AIConsultationListResponse:
    with _translate_service_errors():
        return service.list(
            patient_id,
            page=page,
            page_size=page_size,
            status=consultation_status,
        )


@router.get(
    "/{consultation_id}",
    response_model=AIConsultationRead,
    summary="Get one patient-owned AI consultation",
    responses={404: {"description": "Consultation was not found"}},
)
def get_consultation(
    consultation_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        AIConsultationService,
        Depends(get_ai_consultation_service),
    ],
) -> AIConsultationRead:
    with _translate_service_errors():
        return service.get_detail(patient_id, consultation_id)


@router.get(
    "/{consultation_id}/messages",
    response_model=AIConsultationMessagePage,
    summary="Get patient-visible message history",
    responses={404: {"description": "Consultation was not found"}},
)
def list_consultation_messages(
    consultation_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        AIConsultationService,
        Depends(get_ai_consultation_service),
    ],
    after_sequence_no: Annotated[
        int,
        Query(alias="afterSequenceNo", ge=0),
    ] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> AIConsultationMessagePage:
    with _translate_service_errors():
        return service.list_messages(
            patient_id,
            consultation_id,
            after_sequence_no=after_sequence_no,
            limit=limit,
        )
