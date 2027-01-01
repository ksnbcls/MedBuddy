"""Stage 3C MDT report generation from a doctor-confirmed final opinion."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.mdt import (
    MdtConsultation,
    MdtConsultationDoctor,
    MdtFinalOpinion,
)
from app.models.report import MedicalReport
from app.schemas.enums import ReportReviewStatus, ReportType, RiskLevel
from app.schemas.mdt_collaboration import MdtModeratorSummary
from app.schemas.mdt_report import MdtReportGenerationRead
from app.schemas.report import ReportContent, ReportSection
from app.services.mdt_errors import (
    MdtConsultationConflictError,
    MdtConsultationForbiddenError,
    MdtConsultationNotFoundError,
    MdtConsultationStateError,
    MdtConsultationUnavailableError,
)

_MDT_REPORT_TITLE_PREFIX = "MDT 会诊报告 · "
_MDT_REPORT_TITLE_MAX_LENGTH = 200
_MDT_REPORT_DISCLAIMER = (
    "本报告由多学科会诊团队辅助形成，最终意见已由主治医生确认；"
    "报告正文仍须经指定医生审核发布，仅供临床参考，不能替代面诊。"
)


class MdtReportService:
    """Create one idempotent report_type=2 report from a confirmed opinion."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def generate_report(
        self,
        doctor_id: int,
        consultation_id: int,
    ) -> MdtReportGenerationRead:
        try:
            consultation = self._lock_consultation(consultation_id)
            self._require_initiator(consultation, doctor_id)
            final = self._session.scalars(
                select(MdtFinalOpinion)
                .where(
                    MdtFinalOpinion.consultation_id == consultation_id,
                    MdtFinalOpinion.status == 2,
                )
                .order_by(MdtFinalOpinion.version.desc())
                .with_for_update()
            ).first()
            if (
                final is None
                or final.confirmed_by is None
                or final.confirmed_at is None
                or final.review_content is None
                or final.confirmed_by != doctor_id
            ):
                raise MdtConsultationConflictError(
                    "MDT final opinion is not confirmed by the initiating doctor"
                )
            if (
                consultation.collaboration_status != 5
                or consultation.ai_step != 5
                or consultation.stage != 5
            ):
                raise MdtConsultationStateError(
                    "MDT consultation is not in confirmed state"
                )
            existing = self._session.scalars(
                select(MedicalReport).where(
                    MedicalReport.mdt_consultation_id == consultation_id
                )
            ).first()
            if existing is not None:
                return self._read_report(existing)
            content = self._build_report_content(
                MdtModeratorSummary.model_validate(final.review_content),
                consultation,
            )
            report = MedicalReport(
                report_no=f"RPT-MDT-{uuid4().hex[:20].upper()}",
                report_type=2,
                patient_id=consultation.patient_id,
                ai_consultation_id=None,
                mdt_consultation_id=consultation.id,
                reviewer_doctor_id=doctor_id,
                title=_report_title(consultation.topic),
                summary=content.summary,
                report_content=content.model_dump(
                    by_alias=True,
                    mode="json",
                ),
                review_status=0,
                version=1,
            )
            self._session.add(report)
            self._session.commit()
            self._session.refresh(report)
            return self._read_report(report)
        except MdtConsultationNotFoundError:
            self._session.rollback()
            raise
        except MdtConsultationForbiddenError:
            self._session.rollback()
            raise
        except MdtConsultationConflictError:
            self._session.rollback()
            raise
        except MdtConsultationStateError:
            self._session.rollback()
            raise
        except IntegrityError as exc:
            self._session.rollback()
            existing = self._find_report(consultation_id)
            if existing is not None:
                return self._read_report(existing)
            raise MdtConsultationConflictError(
                "MDT report could not be created"
            ) from exc
        except Exception as exc:
            self._session.rollback()
            raise MdtConsultationUnavailableError(
                "MDT report generation is unavailable"
            ) from exc

    def _lock_consultation(self, consultation_id: int) -> MdtConsultation:
        consultation = self._session.scalars(
            select(MdtConsultation)
            .where(MdtConsultation.id == consultation_id)
            .with_for_update()
        ).first()
        if consultation is None:
            raise MdtConsultationNotFoundError(
                "MDT consultation was not found"
            )
        return consultation

    def _require_initiator(
        self,
        consultation: MdtConsultation,
        doctor_id: int,
    ) -> None:
        participant = self._session.scalars(
            select(MdtConsultationDoctor).where(
                MdtConsultationDoctor.consultation_id == consultation.id,
                MdtConsultationDoctor.doctor_id == doctor_id,
            )
        ).first()
        if participant is None:
            raise MdtConsultationNotFoundError(
                "MDT consultation was not found"
            )
        if participant.role_type != 1 or participant.participation_status != 1:
            raise MdtConsultationForbiddenError(
                "Only the initiating doctor can generate the MDT report"
            )

    def _find_report(self, consultation_id: int) -> MedicalReport | None:
        return self._session.scalars(
            select(MedicalReport).where(
                MedicalReport.mdt_consultation_id == consultation_id
            )
        ).first()

    def _build_report_content(
        self,
        summary: MdtModeratorSummary,
        consultation: MdtConsultation,
    ) -> ReportContent:
        sections: list[ReportSection] = []

        def add_section(key: str, title: str, items: list[str]) -> None:
            cleaned = [item.strip() for item in items if item.strip()]
            if cleaned:
                sections.append(
                    ReportSection(key=key, title=title, items=cleaned)
                )

        background = [f"会诊主题：{consultation.topic}"]
        if consultation.reason:
            background.append(f"会诊原因：{consultation.reason}")
        if consultation.chief_complaint:
            background.append(f"主诉：{consultation.chief_complaint}")
        add_section("case", "会诊概况", background)
        add_section(
            "overall",
            "综合评估",
            [summary.overall_assessment],
        )
        add_section("consensus", "主要共识", summary.consensus)
        add_section("disagreements", "专业分歧", summary.disagreements)
        add_section("minority", "少数意见", summary.minority_opinions)
        add_section("risks", "关键风险", summary.key_risks)
        add_section("evidence", "主要证据", summary.evidence_summary)
        add_section("examinations", "建议检查", summary.suggested_examinations)
        add_section("treatment", "建议治疗", summary.suggested_treatment)
        add_section("unresolved", "未解决问题", summary.unresolved_issues)
        return ReportContent(
            summary=summary.final_opinion_draft,
            sections=sections,
            advice=[
                item
                for item in (
                    summary.suggested_examinations
                    + summary.suggested_treatment
                )
                if item.strip()
            ],
            conclusion=summary.final_opinion_draft,
            follow_up=[
                item
                for item in summary.unresolved_issues
                if item.strip()
            ],
            information_gaps=[
                item
                for item in summary.unresolved_issues
                if item.strip()
            ],
            risk_level=(
                RiskLevel.moderate if summary.key_risks else RiskLevel.low
            ),
            recommended_department=None,
            disclaimer=_MDT_REPORT_DISCLAIMER,
        )

    def _read_report(self, report: MedicalReport) -> MdtReportGenerationRead:
        status = {
            0: ReportReviewStatus.pending_review,
            1: ReportReviewStatus.approved,
            2: ReportReviewStatus.returned,
            3: ReportReviewStatus.reviewing,
        }.get(report.review_status)
        if status is None or report.mdt_consultation_id is None:
            raise MdtConsultationStateError("MDT report state is invalid")
        return MdtReportGenerationRead(
            id=report.id,
            report_no=report.report_no,
            report_type=ReportType.mdt_consultation,
            mdt_consultation_id=report.mdt_consultation_id,
            title=report.title,
            review_status=status,
            reviewer_doctor_id=report.reviewer_doctor_id,
            created_at=report.created_at,
            updated_at=report.updated_at,
        )


def _report_title(topic: str) -> str:
    title = f"{_MDT_REPORT_TITLE_PREFIX}{topic.strip()}"
    return title[:_MDT_REPORT_TITLE_MAX_LENGTH]


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)
