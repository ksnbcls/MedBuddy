"""Short-lived upload sessions for terminal QR-to-phone attachments."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.schemas.ai_consultation import AIConsultationAttachmentUploadResponse
from app.schemas.attachment_upload_session import (
    AttachmentUploadSessionCreated,
    AttachmentUploadSessionInfo,
    AttachmentUploadSessionItem,
    PublicAttachmentUploadSessionInfo,
)
from app.services.ai_attachment_service import (
    MAX_ATTACHMENTS_PER_MESSAGE,
    MAX_FILE_BYTES,
    MAX_IMAGE_BYTES,
    AIAttachmentService,
    AttachmentError,
)

_SESSION_STATUS_ACTIVE = 0
_SESSION_STATUS_REVOKED = 1
_SESSION_SELECT = """
SELECT id, session_no, patient_id, consultation_id, token_hash, status,
       expires_at, revoked_at, created_at
FROM attachment_upload_session
"""


class AttachmentUploadSessionError(Exception):
    """Base QR attachment upload session error."""

    status_code = 400


class AttachmentUploadSessionNotFoundError(AttachmentUploadSessionError):
    status_code = 404


class AttachmentUploadSessionExpiredError(AttachmentUploadSessionError):
    status_code = 410


class AttachmentUploadSessionRevokedError(AttachmentUploadSessionError):
    status_code = 410


class AttachmentUploadSessionFullError(AttachmentUploadSessionError):
    status_code = 409


class AttachmentUploadSessionConsultationError(AttachmentUploadSessionError):
    status_code = 404


def _local_now() -> datetime:
    """Return a naive local timestamp matching the project's DATETIME fields."""

    return datetime.now().replace(tzinfo=None)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _kind_for_mime(mime_type: str) -> str:
    return "image" if mime_type.startswith("image/") else "file"


class AttachmentUploadSessionService:
    """Create, query, revoke, and upload through short-lived QR sessions."""

    def __init__(
        self,
        session: Session,
        attachment_service: AIAttachmentService,
        *,
        ttl_seconds: int | None = None,
    ) -> None:
        self._session = session
        self._attachments = attachment_service
        self._ttl_seconds = (
            ttl_seconds
            if ttl_seconds is not None
            else get_settings().attachment_upload_session_ttl_seconds
        )

    @property
    def max_upload_bytes(self) -> int:
        return self._attachments.max_upload_bytes

    def create(
        self,
        patient_id: int,
        *,
        consultation_id: int | None = None,
    ) -> AttachmentUploadSessionCreated:
        now = _local_now()
        if consultation_id is not None:
            exists = self._session.execute(
                text(
                    "SELECT id FROM ai_consultation "
                    "WHERE id = :consultation_id AND patient_id = :patient_id"
                ),
                {
                    "consultation_id": consultation_id,
                    "patient_id": patient_id,
                },
            ).first()
            if exists is None:
                raise AttachmentUploadSessionConsultationError(
                    "consultation was not found"
                )

        self._session.execute(
            text(
                "UPDATE attachment_upload_session "
                "SET status = :revoked, revoked_at = :now "
                "WHERE patient_id = :patient_id AND status = :active"
            ),
            {
                "revoked": _SESSION_STATUS_REVOKED,
                "now": now,
                "patient_id": patient_id,
                "active": _SESSION_STATUS_ACTIVE,
            },
        )

        token = secrets.token_urlsafe(32)
        session_no = (
            f"AUS-{now:%Y%m%d}-{secrets.token_hex(3).upper()}"
        )
        expires_at = now + timedelta(seconds=self._ttl_seconds)
        result = self._session.execute(
            text(
                "INSERT INTO attachment_upload_session "
                "(session_no, patient_id, consultation_id, token_hash, status, "
                "expires_at, created_at) "
                "VALUES (:session_no, :patient_id, :consultation_id, "
                ":token_hash, :status, :expires_at, :created_at)"
            ),
            {
                "session_no": session_no,
                "patient_id": patient_id,
                "consultation_id": consultation_id,
                "token_hash": _token_hash(token),
                "status": _SESSION_STATUS_ACTIVE,
                "expires_at": expires_at,
                "created_at": now,
            },
        )
        self._session.commit()
        return AttachmentUploadSessionCreated(
            id=int(result.lastrowid),
            session_no=session_no,
            token=token,
            expires_at=expires_at,
            expires_in_seconds=self._ttl_seconds,
        )

    def get_for_patient(
        self,
        patient_id: int,
        session_id: int,
    ) -> AttachmentUploadSessionInfo:
        row = self._session.execute(
            text(
                f"{_SESSION_SELECT} "
                "WHERE id = :session_id AND patient_id = :patient_id"
            ),
            {
                "session_id": session_id,
                "patient_id": patient_id,
            },
        ).mappings().first()
        if row is None:
            raise AttachmentUploadSessionNotFoundError(
                "attachment upload session was not found"
            )
        self._ensure_active(row, _local_now())
        return self._session_info(row)

    def get_public(self, token: str) -> PublicAttachmentUploadSessionInfo:
        row = self._session.execute(
            text(f"{_SESSION_SELECT} WHERE token_hash = :token_hash"),
            {"token_hash": _token_hash(token)},
        ).mappings().first()
        if row is None:
            raise AttachmentUploadSessionNotFoundError(
                "attachment upload session was not found"
            )
        self._ensure_active(row, _local_now())
        items = self._session_items(int(row["id"]))
        return PublicAttachmentUploadSessionInfo(
            expires_at=row["expires_at"],
            attachments=items,
            remaining=max(0, MAX_ATTACHMENTS_PER_MESSAGE - len(items)),
            max_files=MAX_ATTACHMENTS_PER_MESSAGE,
            max_image_bytes=MAX_IMAGE_BYTES,
            max_file_bytes=MAX_FILE_BYTES,
        )

    def revoke(self, patient_id: int, session_id: int) -> None:
        row = self._session.execute(
            text(
                "SELECT id, status FROM attachment_upload_session "
                "WHERE id = :session_id AND patient_id = :patient_id"
            ),
            {
                "session_id": session_id,
                "patient_id": patient_id,
            },
        ).mappings().first()
        if row is None:
            raise AttachmentUploadSessionNotFoundError(
                "attachment upload session was not found"
            )
        if int(row["status"]) == _SESSION_STATUS_ACTIVE:
            self._session.execute(
                text(
                    "UPDATE attachment_upload_session "
                    "SET status = :revoked, revoked_at = :now "
                    "WHERE id = :session_id"
                ),
                {
                    "revoked": _SESSION_STATUS_REVOKED,
                    "now": _local_now(),
                    "session_id": session_id,
                },
            )
            self._session.commit()

    def upload(
        self,
        token: str,
        *,
        file_name: str,
        content_type: str | None,
        data: bytes,
    ) -> AIConsultationAttachmentUploadResponse:
        now = _local_now()
        row = self._session.execute(
            text(f"{_SESSION_SELECT} WHERE token_hash = :token_hash FOR UPDATE"),
            {"token_hash": _token_hash(token)},
        ).mappings().first()
        if row is None:
            raise AttachmentUploadSessionNotFoundError(
                "attachment upload session was not found"
            )
        self._ensure_active(row, now)

        session_id = int(row["id"])
        patient_id = int(row["patient_id"])
        count = int(
            self._session.execute(
                text(
                    "SELECT COUNT(*) FROM attachment_upload_item "
                    "WHERE session_id = :session_id"
                ),
                {"session_id": session_id},
            ).scalar_one()
        )
        if count >= MAX_ATTACHMENTS_PER_MESSAGE:
            raise AttachmentUploadSessionFullError(
                "attachment upload session has reached its file limit"
            )

        stored: AIConsultationAttachmentUploadResponse | None = None
        try:
            stored = self._attachments.store_pending(
                patient_id,
                file_name=file_name,
                content_type=content_type,
                data=data,
            )
            self._session.execute(
                text(
                    "INSERT INTO attachment_upload_item "
                    "(session_id, upload_id, file_name, mime_type, file_size_bytes) "
                    "VALUES (:session_id, :upload_id, :file_name, :mime_type, "
                    ":file_size_bytes)"
                ),
                {
                    "session_id": session_id,
                    "upload_id": str(stored.upload_id),
                    "file_name": stored.file_name,
                    "mime_type": stored.mime_type,
                    "file_size_bytes": stored.size_bytes,
                },
            )
            self._session.commit()
        except Exception as exc:
            self._session.rollback()
            if stored is not None:
                self._discard_pending(patient_id, stored.upload_id)
            if isinstance(exc, (AttachmentError, AttachmentUploadSessionError)):
                raise
            raise

        return stored

    def _ensure_active(self, row: Any, now: datetime) -> None:
        if int(row["status"]) == _SESSION_STATUS_REVOKED:
            raise AttachmentUploadSessionRevokedError(
                "attachment upload session has been closed"
            )
        if row["revoked_at"] is not None:
            raise AttachmentUploadSessionRevokedError(
                "attachment upload session has been closed"
            )
        if row["expires_at"] <= now:
            raise AttachmentUploadSessionExpiredError(
                "attachment upload session has expired"
            )

    def _session_items(self, session_id: int) -> list[AttachmentUploadSessionItem]:
        rows = self._session.execute(
            text(
                "SELECT upload_id, mime_type, file_name, file_size_bytes "
                "FROM attachment_upload_item "
                "WHERE session_id = :session_id ORDER BY id ASC"
            ),
            {"session_id": session_id},
        ).mappings().all()
        return [
            AttachmentUploadSessionItem(
                upload_id=UUID(row["upload_id"]),
                kind=_kind_for_mime(row["mime_type"]),
                file_name=row["file_name"],
                mime_type=row["mime_type"],
                size_bytes=int(row["file_size_bytes"]),
            )
            for row in rows
        ]

    def _session_info(self, row: Any) -> AttachmentUploadSessionInfo:
        items = self._session_items(int(row["id"]))
        return AttachmentUploadSessionInfo(
            id=int(row["id"]),
            session_no=row["session_no"],
            consultation_id=(
                int(row["consultation_id"])
                if row["consultation_id"] is not None
                else None
            ),
            expires_at=row["expires_at"],
            attachments=items,
            remaining=max(0, MAX_ATTACHMENTS_PER_MESSAGE - len(items)),
            max_files=MAX_ATTACHMENTS_PER_MESSAGE,
            max_image_bytes=MAX_IMAGE_BYTES,
            max_file_bytes=MAX_FILE_BYTES,
        )

    def _discard_pending(self, patient_id: int, upload_id: UUID) -> None:
        try:
            staged = self._attachments.prepare(patient_id, [upload_id])
            self._attachments.cleanup_pending(staged)
        except Exception:
            # The database operation failed; cleanup must not mask the original error.
            pass
