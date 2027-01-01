"""Doctor-facing AI report review, publication, and audit persistence."""

from __future__ import annotations

import json
from typing import Any, Mapping

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.schemas.doctor_report import (
    DoctorConsultationInfo,
    DoctorMdtConsultationInfo,
    DoctorPatientInfo,
    DoctorReportDetail,
    DoctorReportListItem,
    DoctorReportListResponse,
    DoctorReportReviewTask,
)
from app.schemas.enums import (
    ConsultationStatus,
    MdtCollaborationStatus,
    MdtConsultationStatus,
    MdtFeeType,
    ReportReviewStatus,
    ReportType,
)
from app.services.ai_attachment_service import AIAttachmentService
from app.services.ai_consultation_context import message_from_row, try_parse_risk_level
from app.services.doctor_report_errors import (
    DoctorReportConflictError,
    DoctorReportNotFoundError,
    DoctorReportStateError,
    DoctorReportUnavailableError,
)
from app.services.medical_report_errors import MedicalReportStateError
from app.services.medical_report_service import parse_report_content

_REPORT_TYPE_AI = 1
_REPORT_TYPE_MDT = 2
_REVIEW_STATUS_PENDING = 0
_REVIEW_STATUS_APPROVED = 1
_REVIEW_STATUS_RETURNED = 2
_REVIEW_STATUS_REVIEWING = 3
_TASK_STATUS_ACTIVE = (0, 1)
_TASK_STATUS_COMPLETED = 3
_AUDIT_MODULE = "DOCTOR_REVIEW"
_AUDIT_TARGET_TYPE = "MEDICAL_REPORT"
_REVIEW_STATUS_FROM_INT = {
    _REVIEW_STATUS_PENDING: ReportReviewStatus.pending_review,
    _REVIEW_STATUS_APPROVED: ReportReviewStatus.approved,
    _REVIEW_STATUS_RETURNED: ReportReviewStatus.returned,
    _REVIEW_STATUS_REVIEWING: ReportReviewStatus.reviewing,
}
_TASK_STATUS_FROM_INT = {
    0: "pending_accept",
    1: "accepted",
    2: "rejected",
    3: "completed",
    4: "cancelled",
}
_TASK_OUTCOME_FROM_INT = {
    1: "approved",
    2: "returned",
}
_CONSULTATION_STATUS_FROM_INT = {
    0: ConsultationStatus.ongoing,
    1: ConsultationStatus.completed,
    2: ConsultationStatus.cancelled,
}
_MDT_CONSULTATION_STATUS_FROM_INT = {
    0: MdtConsultationStatus.scheduled,
    1: MdtConsultationStatus.in_progress,
    2: MdtConsultationStatus.completed,
    3: MdtConsultationStatus.cancelled,
}
_MDT_COLLABORATION_STATUS_FROM_INT = {
    0: MdtCollaborationStatus.idle,
    1: MdtCollaborationStatus.pending,
    2: MdtCollaborationStatus.analyzing,
    3: MdtCollaborationStatus.awaiting_review,
    4: MdtCollaborationStatus.revising,
    5: MdtCollaborationStatus.confirmed,
}
_MDT_FEE_TYPE_FROM_INT = {
    0: MdtFeeType.free,
    1: MdtFeeType.paid,
}

_REPORT_SELECT = """
SELECT
  mr.id,
  mr.report_no,
  mr.report_type,
  mr.ai_consultation_id,
  mr.mdt_consultation_id,
  mr.patient_id,
  mr.title,
  mr.report_content,
  mr.review_status,
  mr.reviewer_doctor_id,
  mr.preferred_reviewer_doctor_id,
  mr.reviewer_comment,
  mr.published_at,
  mr.created_at,
  mr.updated_at
FROM medical_report AS mr
"""

_PENDING_ELIGIBLE = """
(
  mr.report_type = 1
  AND mr.review_status IN (0, 3)
  AND (
    EXISTS (
      SELECT 1
      FROM report_review_task AS assigned_task
      WHERE assigned_task.report_id = mr.id
        AND assigned_task.status IN (0, 1)
        AND assigned_task.doctor_id = :doctor_id
    )
    OR (
      NOT EXISTS (
        SELECT 1
        FROM report_review_task AS any_active_task
        WHERE any_active_task.report_id = mr.id
          AND any_active_task.status IN (0, 1)
      )
      AND (
        mr.reviewer_doctor_id = :doctor_id
        OR (
          mr.reviewer_doctor_id IS NULL
          AND (
            mr.preferred_reviewer_doctor_id IS NULL
            OR mr.preferred_reviewer_doctor_id = :doctor_id
          )
          AND EXISTS (
            SELECT 1
            FROM doctor_patient_relation AS relation
            WHERE relation.doctor_id = :doctor_id
              AND relation.patient_id = mr.patient_id
              AND relation.status = 'accepted'
          )
        )
      )
    )
  )
)
OR (
  mr.report_type = 2
  AND mr.review_status IN (0, 3)
  AND mr.reviewer_doctor_id = :doctor_id
  AND (
    EXISTS (
      SELECT 1
      FROM report_review_task AS mdt_assigned_task
      WHERE mdt_assigned_task.report_id = mr.id
        AND mdt_assigned_task.status IN (0, 1)
        AND mdt_assigned_task.doctor_id = :doctor_id
    )
    OR NOT EXISTS (
      SELECT 1
      FROM report_review_task AS mdt_active_task
      WHERE mdt_active_task.report_id = mr.id
        AND mdt_active_task.status IN (0, 1)
    )
  )
)
"""

_PENDING_ROW_SELECT = """
SELECT
  mr.id,
  mr.report_no,
  mr.report_type,
  mr.ai_consultation_id,
  mr.mdt_consultation_id,
  mr.patient_id,
  mr.title,
  mr.review_status,
  mr.reviewer_doctor_id,
  mr.preferred_reviewer_doctor_id,
  mr.created_at,
  mr.updated_at,
  p.real_name AS patient_name,
  task.id AS task_id,
  task.doctor_id AS task_doctor_id,
  task.status AS task_status,
  task.outcome AS task_outcome,
  task.reason AS task_reason,
  task.created_at AS task_created_at,
  task.accepted_at AS task_accepted_at,
  task.completed_at AS task_completed_at,
  task.closed_at AS task_closed_at
FROM medical_report AS mr
INNER JOIN patient AS p ON p.id = mr.patient_id
LEFT JOIN report_review_task AS task
  ON task.report_id = mr.id
 AND task.status IN (0, 1)
WHERE {eligible}
ORDER BY mr.created_at DESC, mr.id DESC
LIMIT :limit OFFSET :offset
"""

_ACTIVE_TASK_SELECT = """
SELECT
  id, doctor_id, status, outcome, reason,
  created_at, accepted_at, completed_at, closed_at
FROM report_review_task
WHERE report_id = :report_id
  AND status IN (0, 1)
"""

_LATEST_TASK_SELECT = """
SELECT
  id, doctor_id, status, outcome, reason,
  created_at, accepted_at, completed_at, closed_at
FROM report_review_task
WHERE report_id = :report_id
ORDER BY created_at DESC, id DESC
LIMIT 1
"""


class DoctorReportReviewService:
    """Review AI reports assigned to or otherwise visible to one doctor."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_pending(
        self,
        doctor_id: int,
        *,
        page: int,
        page_size: int,
    ) -> DoctorReportListResponse:
        parameters = {"doctor_id": doctor_id}
        total = int(
            self._session.execute(
                text(
                    "SELECT COUNT(*) FROM medical_report AS mr "
                    f"WHERE {_PENDING_ELIGIBLE}"
                ),
                parameters,
            ).scalar_one()
        )
        rows = self._session.execute(
            text(
                _PENDING_ROW_SELECT.format(eligible=_PENDING_ELIGIBLE)
            ),
            {
                **parameters,
                "limit": page_size,
                "offset": (page - 1) * page_size,
            },
        ).mappings().all()
        return DoctorReportListResponse(
            items=[self._pending_item(row) for row in rows],
            page=page,
            page_size=page_size,
            total=total,
        )

    def get_detail(
        self,
        doctor_id: int,
        report_id: int,
    ) -> DoctorReportDetail:
        report = self._report_row(report_id)
        if report is None or report["report_type"] not in {
            _REPORT_TYPE_AI,
            _REPORT_TYPE_MDT,
        }:
            raise DoctorReportNotFoundError("medical report was not found")
        if (
            report["report_type"] == _REPORT_TYPE_MDT
            and report["reviewer_doctor_id"] != doctor_id
        ):
            raise DoctorReportNotFoundError("medical report was not found")
        active_task = self._active_review_task(report_id)
        if not self._can_view(doctor_id, report, active_task):
            raise DoctorReportNotFoundError("medical report was not found")
        return self._detail_from_report(
            report,
            active_task=active_task,
        )

    def approve(
        self,
        doctor_id: int,
        operator_account_id: int,
        report_id: int,
        *,
        comment: str | None = None,
    ) -> DoctorReportDetail:
        return self._review(
            doctor_id=doctor_id,
            operator_account_id=operator_account_id,
            report_id=report_id,
            outcome=_REVIEW_STATUS_APPROVED,
            comment=comment,
            operation_type="APPROVE",
        )

    def return_report(
        self,
        doctor_id: int,
        operator_account_id: int,
        report_id: int,
        *,
        reason: str,
    ) -> DoctorReportDetail:
        normalized_reason = reason.strip()
        if not normalized_reason:
            raise DoctorReportStateError("return reason is required")
        return self._review(
            doctor_id=doctor_id,
            operator_account_id=operator_account_id,
            report_id=report_id,
            outcome=_REVIEW_STATUS_RETURNED,
            comment=normalized_reason,
            operation_type="RETURN",
        )

    def _review(
        self,
        *,
        doctor_id: int,
        operator_account_id: int,
        report_id: int,
        outcome: int,
        comment: str | None,
        operation_type: str,
    ) -> DoctorReportDetail:
        try:
            report = self._report_row(report_id, for_update=True)
            if report is None or report["report_type"] not in {
                _REPORT_TYPE_AI,
                _REPORT_TYPE_MDT,
            }:
                raise DoctorReportNotFoundError("medical report was not found")
            if (
                report["report_type"] == _REPORT_TYPE_MDT
                and report["reviewer_doctor_id"] != doctor_id
            ):
                raise DoctorReportNotFoundError("medical report was not found")

            active_task = self._active_review_task(
                report_id,
                for_update=True,
            )
            review_started_at: Any = None
            if active_task is not None:
                if int(active_task["doctor_id"]) != doctor_id:
                    raise DoctorReportNotFoundError(
                        "medical report was not found"
                    )
                if report["review_status"] not in {
                    _REVIEW_STATUS_PENDING,
                    _REVIEW_STATUS_REVIEWING,
                }:
                    raise DoctorReportConflictError(
                        "medical report has already been reviewed"
                    )
                review_started_at = active_task["accepted_at"]
            else:
                if report["review_status"] in {
                    _REVIEW_STATUS_APPROVED,
                    _REVIEW_STATUS_RETURNED,
                }:
                    if self._is_doctor_related(doctor_id, report):
                        raise DoctorReportConflictError(
                            "medical report has already been reviewed"
                        )
                    raise DoctorReportNotFoundError(
                        "medical report was not found"
                    )
                if report["review_status"] not in {
                    _REVIEW_STATUS_PENDING,
                    _REVIEW_STATUS_REVIEWING,
                }:
                    raise DoctorReportStateError(
                        "medical report is not ready for review"
                    )
                if not self._can_review_without_task(doctor_id, report):
                    raise DoctorReportNotFoundError(
                        "medical report was not found"
                    )

            published_expression = (
                "CURRENT_TIMESTAMP"
                if outcome == _REVIEW_STATUS_APPROVED
                else "NULL"
            )
            result = self._session.execute(
                text(
                    "UPDATE medical_report SET "
                    "review_status = :review_status, "
                    "reviewer_doctor_id = :doctor_id, "
                    "reviewer_comment = :reviewer_comment, "
                    "review_started_at = "
                    "COALESCE(:review_started_at, CURRENT_TIMESTAMP), "
                    "reviewed_at = CURRENT_TIMESTAMP, "
                    f"published_at = {published_expression} "
                    "WHERE id = :report_id "
                    "AND review_status IN (0, 3)"
                ),
                {
                    "review_status": outcome,
                    "doctor_id": doctor_id,
                    "reviewer_comment": comment,
                    "review_started_at": review_started_at,
                    "report_id": report_id,
                },
            )
            if result.rowcount != 1:
                raise DoctorReportConflictError(
                    "medical report has already been reviewed"
                )

            task_id = self._complete_review_task(
                report_id=report_id,
                doctor_id=doctor_id,
                outcome=outcome,
                active_task=active_task,
            )
            self._write_audit(
                operator_account_id=operator_account_id,
                doctor_id=doctor_id,
                report_id=report_id,
                report_no=report["report_no"],
                patient_id=report["patient_id"],
                review_status=outcome,
                task_id=task_id,
                comment=comment,
                operation_type=operation_type,
                report_type=int(report["report_type"]),
            )
            self._session.commit()
        except (
            DoctorReportNotFoundError,
            DoctorReportConflictError,
            DoctorReportStateError,
        ):
            self._session.rollback()
            raise
        except IntegrityError as exc:
            self._session.rollback()
            raise DoctorReportConflictError(
                "medical report review changed concurrently"
            ) from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise DoctorReportUnavailableError(
                "medical report review persistence is unavailable"
            ) from exc

        return self.get_detail(doctor_id, report_id)

    def _report_row(
        self,
        report_id: int,
        *,
        for_update: bool = False,
    ) -> Mapping[str, Any] | None:
        suffix = " FOR UPDATE" if for_update else ""
        return self._session.execute(
            text(
                _REPORT_SELECT
                + " WHERE mr.id = :report_id"
                + suffix
            ),
            {"report_id": report_id},
        ).mappings().first()

    def _active_review_task(
        self,
        report_id: int,
        *,
        for_update: bool = False,
    ) -> Mapping[str, Any] | None:
        suffix = " FOR UPDATE" if for_update else ""
        return self._session.execute(
            text(_ACTIVE_TASK_SELECT + suffix),
            {"report_id": report_id},
        ).mappings().first()

    def _latest_review_task(
        self,
        report_id: int,
    ) -> Mapping[str, Any] | None:
        return self._session.execute(
            text(_LATEST_TASK_SELECT),
            {"report_id": report_id},
        ).mappings().first()

    def _can_view(
        self,
        doctor_id: int,
        report: Mapping[str, Any],
        active_task: Mapping[str, Any] | None,
    ) -> bool:
        if report["report_type"] == _REPORT_TYPE_MDT:
            if report["reviewer_doctor_id"] != doctor_id:
                return False
            if active_task is not None:
                return int(active_task["doctor_id"]) == doctor_id
            return True
        if active_task is not None:
            return int(active_task["doctor_id"]) == doctor_id
        if report["reviewer_doctor_id"] == doctor_id:
            return True
        if report["review_status"] not in {
            _REVIEW_STATUS_PENDING,
            _REVIEW_STATUS_REVIEWING,
        }:
            return False
        if report["reviewer_doctor_id"] is not None:
            return False
        preferred = report["preferred_reviewer_doctor_id"]
        if preferred is not None and preferred != doctor_id:
            return False
        return self._has_accepted_relation(
            doctor_id,
            report["patient_id"],
        )

    def _can_review_without_task(
        self,
        doctor_id: int,
        report: Mapping[str, Any],
    ) -> bool:
        if report["report_type"] == _REPORT_TYPE_MDT:
            return report["reviewer_doctor_id"] == doctor_id
        if report["reviewer_doctor_id"] is not None:
            return report["reviewer_doctor_id"] == doctor_id
        preferred = report["preferred_reviewer_doctor_id"]
        if preferred is not None and preferred != doctor_id:
            return False
        return self._has_accepted_relation(
            doctor_id,
            report["patient_id"],
        )

    def _is_doctor_related(
        self,
        doctor_id: int,
        report: Mapping[str, Any],
    ) -> bool:
        if report["reviewer_doctor_id"] == doctor_id:
            return True
        if report["preferred_reviewer_doctor_id"] == doctor_id:
            return True
        if self._has_accepted_relation(doctor_id, report["patient_id"]):
            return True
        history = self._session.execute(
            text(
                "SELECT 1 FROM report_review_task "
                "WHERE report_id = :report_id "
                "AND doctor_id = :doctor_id "
                "AND status IN (1, 3) LIMIT 1"
            ),
            {
                "report_id": report["id"],
                "doctor_id": doctor_id,
            },
        ).first()
        return history is not None

    def _has_accepted_relation(
        self,
        doctor_id: int,
        patient_id: int,
    ) -> bool:
        return (
            self._session.execute(
                text(
                    "SELECT 1 FROM doctor_patient_relation "
                    "WHERE doctor_id = :doctor_id "
                    "AND patient_id = :patient_id "
                    "AND status = 'accepted' LIMIT 1"
                ),
                {
                    "doctor_id": doctor_id,
                    "patient_id": patient_id,
                },
            ).first()
            is not None
        )

    def _complete_review_task(
        self,
        *,
        report_id: int,
        doctor_id: int,
        outcome: int,
        active_task: Mapping[str, Any] | None,
    ) -> int:
        if active_task is not None:
            result = self._session.execute(
                text(
                    "UPDATE report_review_task SET "
                    "status = 3, outcome = :outcome, "
                    "accepted_at = COALESCE(accepted_at, CURRENT_TIMESTAMP), "
                    "completed_at = CURRENT_TIMESTAMP, "
                    "closed_at = CURRENT_TIMESTAMP "
                    "WHERE id = :task_id "
                    "AND doctor_id = :doctor_id "
                    "AND status IN (0, 1)"
                ),
                {
                    "task_id": active_task["id"],
                    "doctor_id": doctor_id,
                    "outcome": outcome,
                },
            )
            if result.rowcount != 1:
                raise DoctorReportConflictError(
                    "medical report review task changed concurrently"
                )
            return int(active_task["id"])

        result = self._session.execute(
            text(
                "INSERT INTO report_review_task "
                "(report_id, doctor_id, status, outcome, reason, "
                "accepted_at, completed_at, closed_at) "
                "VALUES (:report_id, :doctor_id, 3, :outcome, NULL, "
                "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            ),
            {
                "report_id": report_id,
                "doctor_id": doctor_id,
                "outcome": outcome,
            },
        )
        task_id = result.lastrowid
        if task_id is None:
            raise DoctorReportUnavailableError(
                "review task insert returned no id"
            )
        return int(task_id)

    def _write_audit(
        self,
        *,
        operator_account_id: int,
        doctor_id: int,
        report_id: int,
        report_no: str,
        patient_id: int,
        review_status: int,
        task_id: int,
        comment: str | None,
        operation_type: str,
        report_type: int,
    ) -> None:
        action_label = "审核通过" if review_status == 1 else "退回"
        report_label = (
            "AI 问诊报告" if report_type == _REPORT_TYPE_AI else "MDT 会诊报告"
        )
        detail = {
            "reportId": report_id,
            "reportNo": report_no,
            "reportType": report_type,
            "patientId": patient_id,
            "doctorId": doctor_id,
            "reviewStatus": review_status,
            "reviewTaskId": task_id,
        }
        if comment:
            detail["reviewComment"] = comment
        self._session.execute(
            text(
                "INSERT INTO audit_log "
                "(operator_account_id, operation_module, operation_type, "
                "target_type, target_id, operation_description, "
                "operation_result, detail) "
                "VALUES (:operator_account_id, :operation_module, "
                ":operation_type, :target_type, :target_id, "
                ":operation_description, 1, :detail)"
            ),
            {
                "operator_account_id": operator_account_id,
                "operation_module": _AUDIT_MODULE,
                "operation_type": operation_type,
                "target_type": _AUDIT_TARGET_TYPE,
                "target_id": report_id,
                "operation_description": (
                    f"医生{action_label} {report_label} {report_no}"
                ),
                "detail": json.dumps(detail, ensure_ascii=False),
            },
        )

    def _detail_from_report(
        self,
        report: Mapping[str, Any],
        *,
        active_task: Mapping[str, Any] | None,
    ) -> DoctorReportDetail:
        try:
            content = parse_report_content(report["report_content"])
        except MedicalReportStateError as exc:
            raise DoctorReportStateError(
                "medical report content is invalid"
            ) from exc

        patient = self._patient(report["patient_id"])
        latest_task = active_task or self._latest_review_task(report["id"])
        item = self._list_item(
            report,
            patient_name=patient.real_name,
            task=latest_task,
        )
        if report["report_type"] == _REPORT_TYPE_MDT:
            return DoctorReportDetail(
                **item.model_dump(),
                reviewer_comment=report["reviewer_comment"],
                published_at=report["published_at"],
                content=content,
                patient=patient,
                consultation=None,
                mdt_consultation=self._mdt_consultation(
                    report["mdt_consultation_id"],
                    expected_patient_id=report["patient_id"],
                ),
                messages=[],
            )
        consultation = self._consultation(
            report["ai_consultation_id"],
            expected_patient_id=report["patient_id"],
        )
        messages = self._messages(report["ai_consultation_id"])
        return DoctorReportDetail(
            **item.model_dump(),
            reviewer_comment=report["reviewer_comment"],
            published_at=report["published_at"],
            content=content,
            patient=patient,
            consultation=consultation,
            mdt_consultation=None,
            messages=messages,
        )

    def _patient(self, patient_id: int | None) -> DoctorPatientInfo:
        if patient_id is None:
            raise DoctorReportStateError("medical report has no patient")
        row = self._session.execute(
            text(
                "SELECT id, patient_no, real_name, gender, birth_date "
                "FROM patient WHERE id = :patient_id"
            ),
            {"patient_id": patient_id},
        ).mappings().first()
        if row is None:
            raise DoctorReportStateError("medical report patient is missing")
        return DoctorPatientInfo(
            id=row["id"],
            patient_no=row["patient_no"],
            real_name=row["real_name"],
            gender=row["gender"],
            birth_date=row["birth_date"],
        )

    def _consultation(
        self,
        consultation_id: int | None,
        *,
        expected_patient_id: int,
    ) -> DoctorConsultationInfo:
        if consultation_id is None:
            raise DoctorReportStateError(
                "AI report has no consultation source"
            )
        row = self._session.execute(
            text(
                "SELECT id, patient_id, consultation_no, title, "
                "chief_complaint, state_json, status, started_at, ended_at "
                "FROM ai_consultation WHERE id = :consultation_id"
            ),
            {"consultation_id": consultation_id},
        ).mappings().first()
        if row is None:
            raise DoctorReportStateError("AI consultation is missing")
        if row["patient_id"] != expected_patient_id:
            raise DoctorReportStateError(
                "AI consultation patient does not match the report"
            )
        status = _CONSULTATION_STATUS_FROM_INT.get(row["status"])
        if status is None:
            raise DoctorReportStateError("AI consultation status is invalid")
        return DoctorConsultationInfo(
            id=row["id"],
            consultation_no=row["consultation_no"],
            title=row["title"],
            chief_complaint=row["chief_complaint"],
            status=status,
            risk_level=try_parse_risk_level(row["state_json"]),
            started_at=row["started_at"],
            ended_at=row["ended_at"],
        )

    def _mdt_consultation(
        self,
        consultation_id: int | None,
        *,
        expected_patient_id: int,
    ) -> DoctorMdtConsultationInfo:
        if consultation_id is None:
            raise DoctorReportStateError(
                "MDT report has no consultation source"
            )
        row = self._session.execute(
            text(
                "SELECT id, patient_id, consultation_no, topic, reason, "
                "chief_complaint, status, stage, collaboration_status, "
                "ai_step, ai_round, fee_type, fee_amount, "
                "fee_confirmed_amount, started_at, ended_at "
                "FROM mdt_consultation WHERE id = :consultation_id"
            ),
            {"consultation_id": consultation_id},
        ).mappings().first()
        if row is None:
            raise DoctorReportStateError("MDT consultation is missing")
        if row["patient_id"] != expected_patient_id:
            raise DoctorReportStateError(
                "MDT consultation patient does not match the report"
            )
        status = _MDT_CONSULTATION_STATUS_FROM_INT.get(row["status"])
        collaboration = _MDT_COLLABORATION_STATUS_FROM_INT.get(
            row["collaboration_status"]
        )
        fee_type = _MDT_FEE_TYPE_FROM_INT.get(row["fee_type"])
        if status is None or collaboration is None or fee_type is None:
            raise DoctorReportStateError("MDT consultation state is invalid")
        return DoctorMdtConsultationInfo(
            id=row["id"],
            consultation_no=row["consultation_no"],
            topic=row["topic"],
            reason=row["reason"],
            chief_complaint=row["chief_complaint"],
            status=status,
            stage=row["stage"],
            collaboration_status=collaboration,
            ai_step=row["ai_step"],
            ai_round=row["ai_round"],
            fee_type=fee_type,
            fee_amount=row["fee_amount"],
            fee_confirmed_amount=row["fee_confirmed_amount"],
            started_at=row["started_at"],
            ended_at=row["ended_at"],
        )

    def _messages(self, consultation_id: int | None) -> list[Any]:
        if consultation_id is None:
            raise DoctorReportStateError(
                "AI report has no consultation source"
            )
        rows = self._session.execute(
            text(
                "SELECT id, consultation_id, sender_type, agent_name, "
                "content_type, content, sequence_no, created_at "
                "FROM ai_consultation_message "
                "WHERE consultation_id = :consultation_id "
                "AND sender_type IN (1, 2, 3) "
                "ORDER BY sequence_no ASC"
            ),
            {"consultation_id": consultation_id},
        ).mappings().all()
        try:
            attachments_by_message = AIAttachmentService.load_message_attachments(
                self._session,
                [row["id"] for row in rows],
            )
            return [
                message_from_row(
                    row,
                    attachments=attachments_by_message.get(row["id"], []),
                )
                for row in rows
            ]
        except Exception as exc:
            raise DoctorReportStateError(
                "AI consultation messages are invalid"
            ) from exc

    def _pending_item(
        self,
        row: Mapping[str, Any],
    ) -> DoctorReportListItem:
        task = None
        if row["task_id"] is not None:
            task = {
                "id": row["task_id"],
                "doctor_id": row["task_doctor_id"],
                "status": row["task_status"],
                "outcome": row["task_outcome"],
                "reason": row["task_reason"],
                "created_at": row["task_created_at"],
                "accepted_at": row["task_accepted_at"],
                "completed_at": row["task_completed_at"],
                "closed_at": row["task_closed_at"],
            }
        return self._list_item(
            row,
            patient_name=row["patient_name"],
            task=task,
        )

    def _list_item(
        self,
        row: Mapping[str, Any],
        *,
        patient_name: str,
        task: Mapping[str, Any] | None,
    ) -> DoctorReportListItem:
        review_status = _REVIEW_STATUS_FROM_INT.get(row["review_status"])
        if review_status is None:
            raise DoctorReportStateError(
                "medical report review status is invalid"
            )
        if row["report_type"] == _REPORT_TYPE_AI:
            report_type = ReportType.ai_consultation
            ai_consultation_id = row["ai_consultation_id"]
            mdt_consultation_id = None
        elif row["report_type"] == _REPORT_TYPE_MDT:
            report_type = ReportType.mdt_consultation
            ai_consultation_id = None
            mdt_consultation_id = row["mdt_consultation_id"]
        else:
            raise DoctorReportStateError("medical report type is invalid")
        return DoctorReportListItem(
            id=row["id"],
            report_no=row["report_no"],
            report_type=report_type,
            ai_consultation_id=ai_consultation_id,
            mdt_consultation_id=mdt_consultation_id,
            title=row["title"],
            patient_id=row["patient_id"],
            patient_name=patient_name,
            review_status=review_status,
            reviewer_doctor_id=row["reviewer_doctor_id"],
            preferred_reviewer_doctor_id=row[
                "preferred_reviewer_doctor_id"
            ],
            review_task=self._task_from_row(task) if task is not None else None,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _task_from_row(
        self,
        row: Mapping[str, Any],
    ) -> DoctorReportReviewTask:
        status = _TASK_STATUS_FROM_INT.get(row["status"])
        if status is None:
            raise DoctorReportStateError(
                "report review task status is invalid"
            )
        outcome = None
        if row["outcome"] is not None:
            outcome = _TASK_OUTCOME_FROM_INT.get(row["outcome"])
            if outcome is None:
                raise DoctorReportStateError(
                    "report review task outcome is invalid"
                )
        return DoctorReportReviewTask(
            id=row["id"],
            doctor_id=row["doctor_id"],
            status=status,
            outcome=outcome,
            reason=row["reason"],
            created_at=row["created_at"],
            accepted_at=row["accepted_at"],
            completed_at=row["completed_at"],
            closed_at=row["closed_at"],
        )
