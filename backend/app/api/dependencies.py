"""FastAPI authentication, identity, database, and AI-flow dependencies."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.consultation.report_generator import ReportGenerator
from app.ai.consultation.service import ConsultationFlowService
from app.ai.openai_compatible import OpenAICompatibleLLMClient
from app.core.config import get_settings
from app.core.security import (
    TokenConfigurationError,
    TokenError,
    TokenService,
)
from app.db.session import get_db
from app.services.ai_attachment_service import AIAttachmentService
from app.services.ai_consultation_service import AIConsultationService
from app.services.attachment_upload_session_service import (
    AttachmentUploadSessionService,
)
from app.services.auth_service import (
    AuthService,
    AuthenticatedAccount,
    AuthenticationError,
    AuthorizationError,
)
from app.services.doctor_report_review_service import (
    DoctorReportReviewService,
)
from app.services.medical_report_service import MedicalReportService
from app.services.mdt_collaboration_background import (
    run_mdt_rediscussion_background,
    run_mdt_stage3_background,
)
from app.services.mdt_consultation_service import MdtConsultationService
from app.services.mdt_final_opinion_service import MdtFinalOpinionService
from app.services.mdt_message_service import MdtMessageService
from app.services.mdt_payment_service import MdtPaymentService
from app.services.mdt_report_service import MdtReportService

_bearer = HTTPBearer(auto_error=False)
_UNAUTHORIZED_HEADERS = {"WWW-Authenticate": "Bearer"}


def get_token_service() -> TokenService:
    settings = get_settings()
    secret = (
        settings.auth_token_secret.get_secret_value()
        if settings.auth_token_secret is not None
        else None
    )
    return TokenService(
        secret,
        ttl_seconds=settings.auth_token_ttl_seconds,
        issuer=settings.auth_token_issuer,
    )


def get_current_account(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(_bearer),
    ],
    token_service: Annotated[TokenService, Depends(get_token_service)],
    db: Annotated[Session, Depends(get_db)],
) -> AuthenticatedAccount:
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers=_UNAUTHORIZED_HEADERS,
        )
    try:
        claims = token_service.verify_access_token(credentials.credentials)
    except TokenConfigurationError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is not configured",
        ) from None
    except TokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired credentials",
            headers=_UNAUTHORIZED_HEADERS,
        ) from None
    try:
        return AuthService(db).resolve_account(claims.account_id)
    except AuthenticationError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired credentials",
            headers=_UNAUTHORIZED_HEADERS,
        ) from None
    except AuthorizationError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account has no active role",
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is unavailable",
        ) from None


def get_current_patient_id(
    principal: Annotated[AuthenticatedAccount, Depends(get_current_account)],
) -> int:
    if "patient" not in principal.roles or principal.patient_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient role is required",
        )
    return principal.patient_id


def get_current_doctor_id(
    principal: Annotated[AuthenticatedAccount, Depends(get_current_account)],
    db: Annotated[Session, Depends(get_db)],
) -> int:
    """Resolve the active doctor profile for the authenticated doctor role."""

    if "doctor" not in principal.roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor role is required",
        )
    try:
        row = db.execute(
            text(
                "SELECT id, status FROM doctor "
                "WHERE account_id = :account_id"
            ),
            {"account_id": principal.account_id},
        ).mappings().first()
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Doctor profile service is unavailable",
        ) from None
    if row is None or row["status"] != 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor profile is unavailable",
        )
    return int(row["id"])


def get_llm_client() -> OpenAICompatibleLLMClient:
    settings = get_settings()
    api_key = (
        settings.llm_api_key.get_secret_value()
        if settings.llm_api_key is not None
        else None
    )
    return OpenAICompatibleLLMClient(
        api_key=api_key,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
    )


def get_consultation_flow_service() -> ConsultationFlowService:
    return ConsultationFlowService(get_llm_client())


def get_ai_attachment_service(
    db: Annotated[Session, Depends(get_db)],
) -> AIAttachmentService:
    return AIAttachmentService(db)


def get_attachment_upload_session_service(
    db: Annotated[Session, Depends(get_db)],
    attachment_service: Annotated[
        AIAttachmentService,
        Depends(get_ai_attachment_service),
    ],
) -> AttachmentUploadSessionService:
    return AttachmentUploadSessionService(db, attachment_service)


def get_ai_consultation_service(
    db: Annotated[Session, Depends(get_db)],
    flow_service: Annotated[
        ConsultationFlowService,
        Depends(get_consultation_flow_service),
    ],
    report_service: Annotated[
        MedicalReportService,
        Depends(get_medical_report_service),
    ],
    attachment_service: Annotated[
        AIAttachmentService,
        Depends(get_ai_attachment_service),
    ],
) -> AIConsultationService:
    return AIConsultationService(
        db,
        flow_service,
        report_service,
        attachment_service,
    )


def get_doctor_report_review_service(
    db: Annotated[Session, Depends(get_db)],
) -> DoctorReportReviewService:
    return DoctorReportReviewService(db)


def get_report_generator() -> ReportGenerator:
    return ReportGenerator(get_llm_client())


def get_medical_report_service(
    db: Annotated[Session, Depends(get_db)],
    report_generator: Annotated[
        ReportGenerator,
        Depends(get_report_generator),
    ],
) -> MedicalReportService:
    return MedicalReportService(db, report_generator)


def get_mdt_consultation_service(
    db: Annotated[Session, Depends(get_db)],
) -> MdtConsultationService:
    return MdtConsultationService(db)


def get_mdt_message_service(
    db: Annotated[Session, Depends(get_db)],
) -> MdtMessageService:
    return MdtMessageService(db)


def get_mdt_background_runner() -> Callable[[int, Any], None]:
    return run_mdt_stage3_background


def get_mdt_rediscussion_background_runner() -> Callable[[int, Any], None]:
    return run_mdt_rediscussion_background


def get_mdt_final_opinion_service(
    db: Annotated[Session, Depends(get_db)],
) -> MdtFinalOpinionService:
    return MdtFinalOpinionService(db)


def get_mdt_payment_service(
    db: Annotated[Session, Depends(get_db)],
) -> MdtPaymentService:
    return MdtPaymentService(db)


def get_mdt_report_service(
    db: Annotated[Session, Depends(get_db)],
) -> MdtReportService:
    return MdtReportService(db)
