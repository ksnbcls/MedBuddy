"""Staging, storage, and metadata for AI consultation attachments.

Binary content is held outside MySQL. ``file_resource`` stores only metadata
and the final storage key after an attachment is linked to a message.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.schemas.ai_consultation import (
    AIConsultationAttachmentUploadResponse,
    MessageAttachment,
)
from app.schemas.enums import MessageContentType

MAX_ATTACHMENTS_PER_MESSAGE = 5
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_FILE_BYTES = 20 * 1024 * 1024

_EXTENSION_MIME: dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".txt": "text/plain",
    ".csv": "text/csv",
}
_KIND_BY_MIME = {
    mime: ("image" if mime.startswith("image/") else "file")
    for mime in _EXTENSION_MIME.values()
}


class AttachmentError(Exception):
    """Base attachment error with a safe HTTP status mapping."""

    status_code = 400


class AttachmentValidationError(AttachmentError):
    status_code = 422


class AttachmentUnsupportedError(AttachmentError):
    status_code = 415


class AttachmentTooLargeError(AttachmentError):
    status_code = 413


class AttachmentNotFoundError(AttachmentError):
    status_code = 404


class AttachmentStorageError(AttachmentError):
    status_code = 503


@dataclass(frozen=True)
class StagedAttachment:
    upload_id: UUID
    patient_id: int
    kind: str
    file_name: str
    mime_type: str
    size_bytes: int
    pending_path: Path
    sidecar_path: Path


@dataclass(frozen=True)
class FinalizedAttachments:
    attachments: tuple[MessageAttachment, ...]
    final_paths: tuple[Path, ...]


@dataclass(frozen=True)
class StoredAttachment:
    id: int
    file_name: str
    mime_type: str
    size_bytes: int
    storage_key: str
    path: Path


def _kind_for_mime(mime_type: str) -> str:
    return "image" if mime_type.startswith("image/") else "file"


def _sanitize_file_name(value: str) -> str:
    name = str(value or "").replace("\\", "/").split("/")[-1].strip()
    name = "".join(character for character in name if character >= " " and character != "\x7f")
    if not name:
        raise AttachmentValidationError("attachment file name is required")
    if len(name) > 255:
        raise AttachmentValidationError("attachment file name is too long")
    return name


def _file_extension(file_name: str) -> str:
    return PurePosixPath(file_name).suffix.lower()


def _max_bytes_for(extension: str) -> int:
    if _kind_for_mime(_EXTENSION_MIME.get(extension, "file")) == "image":
        return MAX_IMAGE_BYTES
    return MAX_FILE_BYTES


def _check_signature(data: bytes, extension: str) -> bool:
    if extension in {".jpg", ".jpeg"}:
        return data.startswith(b"\xff\xd8\xff")
    if extension == ".png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if extension == ".gif":
        return data.startswith(b"GIF87a") or data.startswith(b"GIF89a")
    if extension == ".webp":
        return (
            len(data) >= 12
            and data[:4] == b"RIFF"
            and data[8:12] == b"WEBP"
        )
    if extension == ".pdf":
        return data.startswith(b"%PDF-")
    if extension in {".docx", ".xlsx"}:
        return data.startswith(b"PK\x03\x04")
    if extension in {".doc", ".xls"}:
        return data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")
    if extension in {".txt", ".csv"}:
        return b"\x00" not in data
    return False


def _validate_upload(
    file_name: str,
    data: bytes,
) -> tuple[str, str, str]:
    if not data:
        raise AttachmentValidationError("attachment file is empty")
    name = _sanitize_file_name(file_name)
    extension = _file_extension(name)
    mime_type = _EXTENSION_MIME.get(extension)
    if mime_type is None:
        raise AttachmentUnsupportedError(
            "unsupported attachment type"
        )
    if len(data) > _max_bytes_for(extension):
        raise AttachmentTooLargeError("attachment file is too large")
    if not _check_signature(data, extension):
        raise AttachmentValidationError(
            "attachment content does not match its file type"
        )
    return name, mime_type, _kind_for_mime(mime_type)


class AIAttachmentService:
    """Manage staged uploads and their final message attachment records."""

    def __init__(self, session: Session, *, storage_root: Path | None = None) -> None:
        self._session = session
        self._root = (storage_root or get_settings().file_storage_dir).resolve()

    @property
    def max_upload_bytes(self) -> int:
        return MAX_FILE_BYTES

    def _pending_dir(self, patient_id: int) -> Path:
        return self._root / "ai-consultations" / "pending" / str(patient_id)

    def _message_dir(self, message_id: int) -> Path:
        return self._root / "ai-consultations" / "messages" / str(message_id)

    def _storage_key(self, path: Path) -> str:
        return path.relative_to(self._root).as_posix()

    def _resolve(self, storage_key: str) -> Path:
        root = self._root.resolve()
        candidate = (root / storage_key).resolve()
        if not candidate.is_relative_to(root):
            raise AttachmentStorageError("attachment storage key is invalid")
        return candidate

    def store_pending(
        self,
        patient_id: int,
        *,
        file_name: str,
        content_type: str | None,
        data: bytes,
    ) -> AIConsultationAttachmentUploadResponse:
        del content_type  # The extension and signature decide the safe MIME.
        name, mime_type, kind = _validate_upload(file_name, data)
        upload_id = uuid4()
        pending_dir = self._pending_dir(patient_id)
        pending_path = pending_dir / str(upload_id)
        sidecar_path = pending_dir / f"{upload_id}.json"
        try:
            pending_dir.mkdir(parents=True, exist_ok=True)
            temp_path = pending_path.with_name(f"{pending_path.name}.tmp")
            temp_path.write_bytes(data)
            os.replace(temp_path, pending_path)
            sidecar = {
                "uploadId": str(upload_id),
                "patientId": patient_id,
                "kind": kind,
                "fileName": name,
                "mimeType": mime_type,
                "sizeBytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
            sidecar_path.write_text(
                json.dumps(sidecar, ensure_ascii=False),
                encoding="utf-8",
            )
        except OSError as exc:
            pending_path.unlink(missing_ok=True)
            sidecar_path.unlink(missing_ok=True)
            raise AttachmentStorageError(
                "attachment could not be stored"
            ) from exc
        return AIConsultationAttachmentUploadResponse(
            upload_id=upload_id,
            kind=kind,
            file_name=name,
            mime_type=mime_type,
            size_bytes=len(data),
        )

    def _load_pending(self, patient_id: int, upload_id: UUID) -> StagedAttachment:
        pending_dir = self._pending_dir(patient_id)
        pending_path = pending_dir / str(upload_id)
        sidecar_path = pending_dir / f"{upload_id}.json"
        try:
            sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise AttachmentValidationError(
                "attachment upload was not found or expired"
            ) from None
        if (
            not isinstance(sidecar, dict)
            or sidecar.get("uploadId") != str(upload_id)
            or sidecar.get("patientId") != patient_id
            or not pending_path.is_file()
        ):
            raise AttachmentValidationError(
                "attachment upload was not found or expired"
            )
        file_name = _sanitize_file_name(str(sidecar.get("fileName", "")))
        mime_type = str(sidecar.get("mimeType", ""))
        if mime_type not in _KIND_BY_MIME:
            raise AttachmentValidationError(
                "attachment upload was not found or expired"
            )
        size_bytes = sidecar.get("sizeBytes")
        if not isinstance(size_bytes, int) or not pending_path.is_file():
            raise AttachmentValidationError(
                "attachment upload was not found or expired"
            )
        if pending_path.stat().st_size != size_bytes:
            raise AttachmentValidationError(
                "attachment upload was not found or expired"
            )
        return StagedAttachment(
            upload_id=upload_id,
            patient_id=patient_id,
            kind=_kind_for_mime(mime_type),
            file_name=file_name,
            mime_type=mime_type,
            size_bytes=size_bytes,
            pending_path=pending_path,
            sidecar_path=sidecar_path,
        )

    def prepare(
        self,
        patient_id: int,
        upload_ids: list[UUID],
    ) -> list[StagedAttachment]:
        if not upload_ids:
            return []
        if len(upload_ids) > MAX_ATTACHMENTS_PER_MESSAGE:
            raise AttachmentValidationError(
                "too many attachments for one message"
            )
        if len(upload_ids) != len(set(upload_ids)):
            raise AttachmentValidationError("attachment upload ids must be unique")
        return [
            self._load_pending(patient_id, upload_id)
            for upload_id in upload_ids
        ]

    @staticmethod
    def message_content_type(
        uploads: list[StagedAttachment],
    ) -> MessageContentType:
        if not uploads:
            return MessageContentType.text
        if all(upload.kind == "image" for upload in uploads):
            return MessageContentType.image
        return MessageContentType.file

    def finalize(
        self,
        message_id: int,
        uploads: list[StagedAttachment],
    ) -> FinalizedAttachments:
        final_paths: list[Path] = []
        attachments: list[MessageAttachment] = []
        try:
            for upload in uploads:
                final_dir = self._message_dir(message_id)
                final_path = final_dir / str(upload.upload_id)
                final_dir.mkdir(parents=True, exist_ok=True)
                if final_path.exists():
                    raise AttachmentStorageError(
                        "attachment is already linked to a message"
                    )
                shutil.copyfile(upload.pending_path, final_path)
                final_paths.append(final_path)
                storage_key = self._storage_key(final_path)
                result = self._session.execute(
                    text(
                        "INSERT INTO file_resource "
                        "(original_filename, storage_key, mime_type, "
                        "file_size_bytes, ai_consultation_message_id) "
                        "VALUES (:original_filename, :storage_key, :mime_type, "
                        ":file_size_bytes, :message_id)"
                    ),
                    {
                        "original_filename": upload.file_name,
                        "storage_key": storage_key,
                        "mime_type": upload.mime_type,
                        "file_size_bytes": upload.size_bytes,
                        "message_id": message_id,
                    },
                )
                attachment_id = int(result.lastrowid)
                attachments.append(
                    MessageAttachment(
                        id=attachment_id,
                        kind=upload.kind,
                        file_name=upload.file_name,
                        mime_type=upload.mime_type,
                        size_bytes=upload.size_bytes,
                    )
                )
        except Exception as exc:
            self.cleanup_finalized(final_paths)
            if isinstance(exc, AttachmentError):
                raise
            raise AttachmentStorageError(
                "attachment could not be stored"
            ) from exc
        return FinalizedAttachments(
            attachments=tuple(attachments),
            final_paths=tuple(final_paths),
        )

    def cleanup_pending(self, uploads: list[StagedAttachment]) -> None:
        for upload in uploads:
            try:
                upload.pending_path.unlink(missing_ok=True)
                upload.sidecar_path.unlink(missing_ok=True)
            except OSError:
                pass

    def cleanup_finalized(
        self,
        final_paths: list[Path] | tuple[Path, ...],
    ) -> None:
        for path in final_paths:
            try:
                path.unlink(missing_ok=True)
                path.parent.rmdir()
            except OSError:
                pass

    def _stored_attachment(
        self,
        row: Any,
    ) -> StoredAttachment:
        path = self._resolve(row["storage_key"])
        if not path.is_file():
            raise AttachmentNotFoundError("attachment was not found")
        return StoredAttachment(
            id=int(row["id"]),
            file_name=row["original_filename"],
            mime_type=row["mime_type"],
            size_bytes=int(row["file_size_bytes"]),
            storage_key=row["storage_key"],
            path=path,
        )

    def get_patient_attachment(
        self,
        patient_id: int,
        attachment_id: int,
    ) -> StoredAttachment:
        row = self._session.execute(
            text(
                "SELECT fr.id, fr.original_filename, fr.storage_key, "
                "fr.mime_type, fr.file_size_bytes "
                "FROM file_resource AS fr "
                "INNER JOIN ai_consultation_message AS msg "
                "ON msg.id = fr.ai_consultation_message_id "
                "INNER JOIN ai_consultation AS consultation "
                "ON consultation.id = msg.consultation_id "
                "WHERE fr.id = :attachment_id "
                "AND consultation.patient_id = :patient_id"
            ),
            {
                "attachment_id": attachment_id,
                "patient_id": patient_id,
            },
        ).mappings().first()
        if row is None:
            raise AttachmentNotFoundError("attachment was not found")
        return self._stored_attachment(row)

    def get_consultation_attachment(
        self,
        consultation_id: int,
        attachment_id: int,
    ) -> StoredAttachment:
        row = self._session.execute(
            text(
                "SELECT fr.id, fr.original_filename, fr.storage_key, "
                "fr.mime_type, fr.file_size_bytes "
                "FROM file_resource AS fr "
                "INNER JOIN ai_consultation_message AS msg "
                "ON msg.id = fr.ai_consultation_message_id "
                "WHERE fr.id = :attachment_id "
                "AND msg.consultation_id = :consultation_id"
            ),
            {
                "attachment_id": attachment_id,
                "consultation_id": consultation_id,
            },
        ).mappings().first()
        if row is None:
            raise AttachmentNotFoundError("attachment was not found")
        return self._stored_attachment(row)

    @staticmethod
    def load_message_attachments(
        session: Session,
        message_ids: list[int] | set[int] | tuple[int, ...],
    ) -> dict[int, list[MessageAttachment]]:
        ids = sorted({int(message_id) for message_id in message_ids})
        if not ids:
            return {}
        rows = session.execute(
            text(
                "SELECT id, original_filename, mime_type, file_size_bytes, "
                "ai_consultation_message_id "
                "FROM file_resource "
                "WHERE ai_consultation_message_id IN :message_ids "
                "AND ai_consultation_message_id IS NOT NULL "
                "ORDER BY id ASC"
            ).bindparams(bindparam("message_ids", expanding=True)),
            {"message_ids": ids},
        ).mappings().all()
        result: dict[int, list[MessageAttachment]] = {
            message_id: [] for message_id in ids
        }
        for row in rows:
            message_id = int(row["ai_consultation_message_id"])
            result.setdefault(message_id, []).append(
                MessageAttachment(
                    id=int(row["id"]),
                    kind=_kind_for_mime(row["mime_type"]),
                    file_name=row["original_filename"],
                    mime_type=row["mime_type"],
                    size_bytes=int(row["file_size_bytes"]),
                )
            )
        return result
