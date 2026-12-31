"""Authenticated terminal and public phone endpoints for QR attachment uploads."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies import (
    get_attachment_upload_session_service,
    get_current_patient_id,
)
from app.schemas.ai_consultation import AIConsultationAttachmentUploadResponse
from app.schemas.attachment_upload_session import (
    AttachmentUploadSessionCreateRequest,
    AttachmentUploadSessionCreated,
    AttachmentUploadSessionInfo,
    PublicAttachmentUploadSessionInfo,
)
from app.services.ai_attachment_service import AttachmentError
from app.services.attachment_upload_session_service import (
    AttachmentUploadSessionConsultationError,
    AttachmentUploadSessionError,
    AttachmentUploadSessionFullError,
    AttachmentUploadSessionNotFoundError,
    AttachmentUploadSessionService,
)

router = APIRouter()


@contextmanager
def _translate_session_errors() -> Iterator[None]:
    try:
        yield
    except AttachmentUploadSessionConsultationError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="AI consultation was not found",
        ) from None
    except AttachmentUploadSessionNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment upload session was not found",
        ) from None
    except AttachmentUploadSessionFullError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Attachment upload session has reached its file limit",
        ) from None
    except AttachmentUploadSessionError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
        ) from None
    except AttachmentError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Attachment upload session service is unavailable",
        ) from None


@router.post(
    "",
    response_model=AttachmentUploadSessionCreated,
    status_code=status.HTTP_201_CREATED,
    summary="Create a short-lived QR attachment upload session",
)
def create_upload_session(
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        AttachmentUploadSessionService,
        Depends(get_attachment_upload_session_service),
    ],
    payload: AttachmentUploadSessionCreateRequest | None = None,
) -> AttachmentUploadSessionCreated:
    with _translate_session_errors():
        return service.create(
            patient_id,
            consultation_id=(
                payload.consultation_id if payload is not None else None
            ),
        )


@router.get(
    "/public/{token}",
    response_model=PublicAttachmentUploadSessionInfo,
    summary="Get a QR upload session using its one-time token",
)
def get_public_upload_session(
    token: str,
    service: Annotated[
        AttachmentUploadSessionService,
        Depends(get_attachment_upload_session_service),
    ],
) -> PublicAttachmentUploadSessionInfo:
    with _translate_session_errors():
        return service.get_public(token)


@router.post(
    "/public/{token}/attachments",
    response_model=AIConsultationAttachmentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload one phone image or file into a QR upload session",
)
async def upload_public_session_attachment(
    token: str,
    request: Request,
    service: Annotated[
        AttachmentUploadSessionService,
        Depends(get_attachment_upload_session_service),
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
    with _translate_session_errors():
        return service.upload(
            token,
            file_name=file_name,
            content_type=request.headers.get("content-type"),
            data=data,
        )


@router.get(
    "/{session_id}",
    response_model=AttachmentUploadSessionInfo,
    summary="Poll one patient-owned QR attachment upload session",
)
def get_upload_session(
    session_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        AttachmentUploadSessionService,
        Depends(get_attachment_upload_session_service),
    ],
) -> AttachmentUploadSessionInfo:
    with _translate_session_errors():
        return service.get_for_patient(patient_id, session_id)


@router.delete(
    "/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke one patient-owned QR attachment upload session",
)
def revoke_upload_session(
    session_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        AttachmentUploadSessionService,
        Depends(get_attachment_upload_session_service),
    ],
) -> None:
    with _translate_session_errors():
        service.revoke(patient_id, session_id)
