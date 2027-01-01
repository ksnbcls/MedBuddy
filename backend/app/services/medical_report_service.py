"""Application service for AI consultation report persistence and queries."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.consultation.report_generator import ReportGenerator
from app.ai.context import RunContext
from app.ai.llm import LLMError
from app.ai.medical_safety import UnsafeMedicalClaimError
from app.models.consultation import AIConsultation
from app.models.mdt import MdtConsultation
from app.models.report import MedicalReport
from app.schemas.enums import (
    ReportReviewStatus,
    ReportType,
    RiskLevel,
)
from app.schemas.report import (
    MedicalReportDetail,
    MedicalReportListItem,
    MedicalReportListResponse,
    ReportContent,
)
from app.services.ai_consultation_context import restore_report_context
from app.services.consultation_errors import (
    ConsultationNotFoundError,
    ConsultationStateError,
)
from app.services.medical_report_errors import (
    MedicalReportConflictError,
    MedicalReportModelInvalidError,
    MedicalReportModelUnavailableError,
    MedicalReportNotFoundError,
    MedicalReportStateError,
    MedicalReportUnavailableError,
)

_REPORT_TYPE_AI = 1
_REPORT_TYPE_MDT = 2
_CONSULTATION_STATUS_COMPLETED = 1
_REVIEW_STATUS_PENDING = 0
_REVIEW_STATUS_APPROVED = 1
_PAYMENT_STATUS_PAID = 1
_AI_PRICE_SOURCE = 1
_MDT_PRICE_SOURCE = 2
_REPORT_TITLE_PREFIX = "AI 问诊报告 · "
_REPORT_TITLE_MAX_LENGTH = 200
_REVIEW_STATUS_FROM_INT = {
    0: ReportReviewStatus.pending_review,
    1: ReportReviewStatus.approved,
    2: ReportReviewStatus.returned,
    3: ReportReviewStatus.reviewing,
}


class MedicalReportService:
    """Generate, persist, and query patient-owned AI medical reports."""

    def __init__(
        self,
        session: Session,
        report_generator: ReportGenerator,
    ) -> None:
        self._session = session
        self._report_generator = report_generator

    def generate_report(
        self,
        patient_id: int,
        consultation_id: int,
        *,
        allow_incomplete: bool = False,
    ) -> MedicalReportDetail:
        """Generate one report if absent, otherwise return the existing row.

        The explicit ``allow_incomplete`` path is used when a patient ends a
        consultation early; unresolved information gaps stay visible in the
        generated report.
        """

        consultation = self._owned_consultation(patient_id, consultation_id)
        if consultation is None:
            raise MedicalReportNotFoundError("consultation was not found")
        if consultation.status != _CONSULTATION_STATUS_COMPLETED:
            raise MedicalReportConflictError(
                "consultation is not ready for report generation"
            )

        existing = self._find_report_by_consultation(consultation_id)
        if existing is not None:
            return self._existing_report_detail(existing, patient_id)

        context = self._restore_context(patient_id, consultation_id)
        validate_report_context(context, allow_incomplete=allow_incomplete)

        # Do not hold a database transaction while the report model runs.
        self._session.rollback()
        report_content = self._generate_content(context)

        current = self._owned_consultation(patient_id, consultation_id)
        if current is None:
            raise MedicalReportNotFoundError("consultation was not found")
        if current.status != _CONSULTATION_STATUS_COMPLETED:
            raise MedicalReportConflictError(
                "consultation is not ready for report generation"
            )

        existing = self._find_report_by_consultation(consultation_id)
        if existing is not None:
            return self._existing_report_detail(existing, patient_id)

        report = MedicalReport(
            report_no=_new_report_no(),
            report_type=_REPORT_TYPE_AI,
            patient_id=patient_id,
            ai_consultation_id=consultation_id,
            title=_report_title(current.title),
            summary=report_content.summary,
            report_content=report_content.model_dump(
                by_alias=True,
                mode="json",
            ),
            review_status=_REVIEW_STATUS_PENDING,
            version=1,
        )
        self._session.add(report)
        try:
            self._session.commit()
        except IntegrityError as exc:
            # The unique source key is authoritative under concurrent requests.
            self._session.rollback()
            existing = self._find_report_by_consultation(consultation_id)
            if existing is not None:
                return self._existing_report_detail(existing, patient_id)
            raise MedicalReportConflictError(
                "medical report could not be created"
            ) from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise MedicalReportUnavailableError(
                "medical report persistence is unavailable"
            ) from exc

        return self.get_report(patient_id, int(report.id))

    def list_reports(
        self,
        patient_id: int,
        *,
        page: int,
        page_size: int,
    ) -> MedicalReportListResponse:
        """Return the patient's AI reports and published MDT reports."""

        filters = or_(
            and_(
                MedicalReport.patient_id == patient_id,
                MedicalReport.report_type == _REPORT_TYPE_AI,
            ),
            and_(
                MedicalReport.patient_id == patient_id,
                MedicalReport.report_type == _REPORT_TYPE_MDT,
                MedicalReport.review_status == _REVIEW_STATUS_APPROVED,
                MedicalReport.published_at.is_not(None),
            ),
        )
        total = int(
            self._session.scalar(
                select(func.count())
                .select_from(MedicalReport)
                .where(filters)
            )
            or 0
        )
        reports = self._session.scalars(
            select(MedicalReport)
            .where(filters)
            .order_by(
                MedicalReport.created_at.desc(),
                MedicalReport.id.desc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return MedicalReportListResponse(
            items=[self._to_list_item(report) for report in reports],
            page=page,
            page_size=page_size,
            total=total,
        )

    def get_report(
        self,
        patient_id: int,
        report_id: int,
    ) -> MedicalReportDetail:
        """Return one owned AI or published MDT report."""

        report = self._session.get(MedicalReport, report_id)
        if report is None or report.patient_id != patient_id:
            raise MedicalReportNotFoundError("medical report was not found")
        if report.report_type == _REPORT_TYPE_AI:
            return self._to_detail(report)
        if report.report_type == _REPORT_TYPE_MDT:
            if (
                report.review_status != _REVIEW_STATUS_APPROVED
                or report.published_at is None
            ):
                raise MedicalReportNotFoundError(
                    "medical report was not found"
                )
            return self._to_detail(report)
        raise MedicalReportNotFoundError("medical report was not found")

    def _owned_consultation(
        self,
        patient_id: int,
        consultation_id: int,
    ) -> AIConsultation | None:
        return self._session.scalar(
            select(AIConsultation).where(
                AIConsultation.id == consultation_id,
                AIConsultation.patient_id == patient_id,
            )
        )

    def _find_report_by_consultation(
        self,
        consultation_id: int,
    ) -> MedicalReport | None:
        return self._session.scalar(
            select(MedicalReport).where(
                MedicalReport.ai_consultation_id == consultation_id
            )
        )

    def _restore_context(
        self,
        patient_id: int,
        consultation_id: int,
    ) -> RunContext:
        try:
            return restore_report_context(
                self._session,
                consultation_id,
                patient_id=patient_id,
            )
        except ConsultationNotFoundError as exc:
            raise MedicalReportNotFoundError(
                "consultation was not found"
            ) from exc
        except ConsultationStateError as exc:
            raise MedicalReportStateError(
                "consultation state is unavailable"
            ) from exc

    def _generate_content(self, context: RunContext) -> ReportContent:
        try:
            return self._report_generator.generate(context)
        except LLMError as exc:
            raise MedicalReportModelUnavailableError(
                "report model is unavailable"
            ) from exc
        except (PydanticValidationError, UnsafeMedicalClaimError) as exc:
            raise MedicalReportModelInvalidError(
                "report model returned an invalid response"
            ) from exc
        except ValueError as exc:
            raise MedicalReportConflictError(
                "consultation cannot produce a report"
            ) from exc

    def _existing_report_detail(
        self,
        report: MedicalReport,
        patient_id: int,
    ) -> MedicalReportDetail:
        if report.patient_id != patient_id:
            raise MedicalReportConflictError(
                "medical report ownership is inconsistent"
            )
        return self._to_detail(report)

    def _to_list_item(self, report: MedicalReport) -> MedicalReportListItem:
        review_status = _REVIEW_STATUS_FROM_INT.get(report.review_status)
        if review_status is None:
            raise MedicalReportStateError(
                "medical report state is invalid"
            )
        if report.report_type == _REPORT_TYPE_AI:
            if report.ai_consultation_id is None:
                raise MedicalReportStateError(
                    "medical report state is invalid"
                )
            content_available = False
            if (
                report.review_status == _REVIEW_STATUS_APPROVED
                and report.published_at is not None
            ):
                content_available = self._has_paid_ai_order(report.id)
            return MedicalReportListItem(
                id=report.id,
                report_no=report.report_no,
                report_type=ReportType.ai_consultation,
                ai_consultation_id=report.ai_consultation_id,
                mdt_consultation_id=None,
                title=report.title,
                review_status=review_status,
                content_available=content_available,
                created_at=report.created_at,
                updated_at=report.updated_at,
            )
        if report.report_type == _REPORT_TYPE_MDT:
            if report.mdt_consultation_id is None:
                raise MedicalReportStateError(
                    "medical report state is invalid"
                )
            consultation = self._session.get(
                MdtConsultation, report.mdt_consultation_id
            )
            if consultation is None:
                raise MedicalReportStateError(
                    "MDT consultation for medical report is missing"
                )
            content_available = (
                report.review_status == _REVIEW_STATUS_APPROVED
                and report.published_at is not None
                and self._mdt_content_available(consultation)
            )
            return MedicalReportListItem(
                id=report.id,
                report_no=report.report_no,
                report_type=ReportType.mdt_consultation,
                ai_consultation_id=None,
                mdt_consultation_id=report.mdt_consultation_id,
                title=report.title,
                review_status=review_status,
                content_available=content_available,
                created_at=report.created_at,
                updated_at=report.updated_at,
            )
        raise MedicalReportStateError("medical report state is invalid")

    def _to_detail(self, report: MedicalReport) -> MedicalReportDetail:
        item = self._to_list_item(report)
        content = None
        if item.content_available:
            content = self._parse_report_content(report.report_content)
        return MedicalReportDetail(
            **item.model_dump(),
            published_at=report.published_at,
            reviewer_comment=report.reviewer_comment,
            content=content,
        )

    def _parse_report_content(self, raw_content: Any) -> ReportContent:
        return parse_report_content(raw_content)

    def _has_paid_ai_order(self, report_id: int) -> bool:
        return bool(
            self._session.execute(
                text(
                    "SELECT 1 FROM payment_order "
                    "WHERE report_id = :report_id "
                    "AND status = :paid_status "
                    "AND price_source = :ai_price_source "
                    "LIMIT 1"
                ),
                {
                    "report_id": report_id,
                    "paid_status": _PAYMENT_STATUS_PAID,
                    "ai_price_source": _AI_PRICE_SOURCE,
                },
            ).first()
        )

    def _has_paid_mdt_fee(self, consultation_id: int) -> bool:
        return bool(
            self._session.execute(
                text(
                    "SELECT 1 FROM payment_order "
                    "WHERE mdt_consultation_id = :consultation_id "
                    "AND status = :paid_status "
                    "AND price_source = :mdt_price_source "
                    "LIMIT 1"
                ),
                {
                    "consultation_id": consultation_id,
                    "paid_status": _PAYMENT_STATUS_PAID,
                    "mdt_price_source": _MDT_PRICE_SOURCE,
                },
            ).first()
        )

    def _mdt_content_available(self, consultation: MdtConsultation) -> bool:
        if consultation.fee_type == 0:
            return True
        if consultation.fee_type != 1:
            raise MedicalReportStateError(
                "MDT consultation fee type is invalid"
            )
        return self._has_paid_mdt_fee(consultation.id)


def parse_report_content(raw_content: Any) -> ReportContent:
    """Parse the stored JSON report body into the public report schema."""

    value = raw_content
    if isinstance(value, (bytes, bytearray)):
        try:
            value = value.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise MedicalReportStateError(
                "medical report content is unreadable"
            ) from exc
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as exc:
            raise MedicalReportStateError(
                "medical report content is not valid JSON"
            ) from exc
    try:
        return ReportContent.model_validate(value)
    except (PydanticValidationError, TypeError, ValueError) as exc:
        raise MedicalReportStateError(
            "medical report content is invalid"
        ) from exc


def validate_report_context(
    context: RunContext,
    *,
    allow_incomplete: bool = False,
) -> None:
    """Require a completed, sufficiently informed consultation context.

    ``allow_incomplete`` is only passed for an explicit patient-requested early
    ending; the remaining gaps are preserved in the report content.
    """

    if allow_incomplete:
        return
    if not context.state.should_suggest_end:
        raise MedicalReportConflictError(
            "consultation is not ready for report generation"
        )
    if (
        context.state.information_gaps
        and context.state.risk_level != RiskLevel.emergency
    ):
        raise MedicalReportConflictError(
            "consultation still has unresolved information gaps"
        )


def _new_report_no() -> str:
    date_part = datetime.now(UTC).strftime("%Y%m%d")
    random_part = uuid4().hex[:12].upper()
    return f"RPT-AI-{date_part}-{random_part}"


def _report_title(consultation_title: str) -> str:
    title = f"{_REPORT_TITLE_PREFIX}{consultation_title.strip()}"
    return title[:_REPORT_TITLE_MAX_LENGTH]
