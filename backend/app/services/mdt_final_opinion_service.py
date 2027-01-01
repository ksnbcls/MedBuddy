"""Stage 3C final-opinion doctor review and re-discussion service."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.mdt import (
    MdtConsultation,
    MdtConsultationDoctor,
    MdtFinalOpinion,
    MdtStageSummary,
)
from app.schemas.enums import MdtCollaborationStatus
from app.schemas.mdt_collaboration import (
    MdtDebateSnapshot,
    MdtDebateStatus,
    MdtIndependentAnalysisContent,
    MdtModeratorSummary,
)
from app.schemas.mdt_final_opinion import (
    MdtFinalOpinionConfirmRequest,
    MdtFinalOpinionRead,
    MdtFinalOpinionReturnRead,
    MdtFinalOpinionReturnRequest,
    MdtFinalOpinionStatus,
    MdtFinalOpinionUpdateRequest,
)
from app.services.mdt_errors import (
    MdtConsultationConflictError,
    MdtConsultationForbiddenError,
    MdtConsultationNotFoundError,
    MdtConsultationStateError,
    MdtConsultationUnavailableError,
)
from app.services.mdt_team_service import MdtTeamService

_MAX_ROUNDS = 3
_MAX_INTERACTIONS_PER_AGENT_PER_ROUND = 2
_MAX_LLM_CALLS = 100

_FINAL_STATUS_FROM_INT = {
    0: MdtFinalOpinionStatus.draft,
    1: MdtFinalOpinionStatus.reviewed,
    2: MdtFinalOpinionStatus.confirmed,
}


class MdtFinalOpinionService:
    """Doctor review, explicit confirmation and return-to-discussion for 3C."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._team_service = MdtTeamService(session)

    def get_or_create_draft(
        self,
        doctor_id: int,
        consultation_id: int,
    ) -> MdtFinalOpinionRead:
        """Read the current-round draft, creating a status=0 row if needed."""

        try:
            consultation = self._lock_consultation(consultation_id)
            self._require_initiator(consultation, doctor_id)
            row, content = self._load_locked_stage(consultation_id)
            confirmed = self._session.scalars(
                select(MdtFinalOpinion)
                .where(
                    MdtFinalOpinion.consultation_id == consultation_id,
                    MdtFinalOpinion.status == 2,
                )
                .order_by(MdtFinalOpinion.version.desc())
            ).first()
            if confirmed is not None:
                self._session.commit()
                return self._read_final(confirmed)
            self._require_3c_ready(consultation, content)
            final = self._ensure_draft_locked(
                consultation=consultation,
                row=row,
                content=content,
            )
            self._session.commit()
            return self._read_final(final)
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
        except Exception as exc:
            self._session.rollback()
            raise MdtConsultationUnavailableError(
                "MDT final opinion draft is unavailable"
            ) from exc

    def save_review(
        self,
        doctor_id: int,
        consultation_id: int,
        request: MdtFinalOpinionUpdateRequest,
    ) -> MdtFinalOpinionRead:
        """Store a doctor's edited content as status=1, not confirmed."""

        try:
            consultation = self._lock_consultation(consultation_id)
            self._require_initiator(consultation, doctor_id)
            row, content = self._load_locked_stage(consultation_id)
            self._require_3c_ready(consultation, content)
            final = self._ensure_draft_locked(
                consultation=consultation,
                row=row,
                content=content,
            )
            if final.status == 2:
                raise MdtConsultationConflictError(
                    "confirmed MDT final opinion cannot be modified"
                )
            now = _now()
            if final.reviewed_by is None:
                final.reviewed_by = doctor_id
                final.reviewed_at = now
            final.review_content = request.review_content.model_dump(
                by_alias=True,
                mode="json",
            )
            final.status = 1
            self._session.commit()
            return self._read_final(final)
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
        except Exception as exc:
            self._session.rollback()
            raise MdtConsultationUnavailableError(
                "MDT final opinion review is unavailable"
            ) from exc

    def confirm(
        self,
        doctor_id: int,
        consultation_id: int,
        request: MdtFinalOpinionConfirmRequest | None = None,
    ) -> MdtFinalOpinionRead:
        """Explicitly confirm the current draft; immutable after status=2."""

        try:
            consultation = self._lock_consultation(consultation_id)
            self._require_initiator(consultation, doctor_id)
            row, content = self._load_locked_stage(consultation_id)
            self._require_3c_ready(consultation, content)
            final = self._ensure_draft_locked(
                consultation=consultation,
                row=row,
                content=content,
            )
            if final.status == 2:
                raise MdtConsultationConflictError(
                    "MDT final opinion has already been confirmed"
                )
            confirmed_other = self._session.scalars(
                select(MdtFinalOpinion)
                .where(
                    MdtFinalOpinion.consultation_id == consultation_id,
                    MdtFinalOpinion.status == 2,
                    MdtFinalOpinion.id != final.id,
                )
                .with_for_update()
            ).first()
            if confirmed_other is not None:
                raise MdtConsultationConflictError(
                    "MDT consultation already has a confirmed final opinion"
                )

            doctor_content = (
                request.review_content
                if request is not None and request.review_content is not None
                else None
            )
            if doctor_content is None:
                if final.review_content is not None:
                    doctor_content = MdtModeratorSummary.model_validate(
                        final.review_content
                    )
                else:
                    doctor_content = MdtModeratorSummary.model_validate(
                        final.content
                    )
            now = _now()
            final.review_content = doctor_content.model_dump(
                by_alias=True,
                mode="json",
            )
            final.reviewed_by = final.reviewed_by or doctor_id
            final.reviewed_at = final.reviewed_at or now
            final.confirmed_by = doctor_id
            final.confirmed_at = now
            final.status = 2
            consultation.collaboration_status = 5
            consultation.ai_step = 5
            consultation.stage = 5
            self._session.commit()
            return self._read_final(final)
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
        except Exception as exc:
            self._session.rollback()
            raise MdtConsultationUnavailableError(
                "MDT final opinion confirmation is unavailable"
            ) from exc

    def return_for_rediscussion(
        self,
        doctor_id: int,
        consultation_id: int,
        request: MdtFinalOpinionReturnRequest,
    ) -> MdtFinalOpinionReturnRead:
        """Preserve the old row/history and append a new 3B round."""

        reason = request.reason.strip()
        if not reason:
            raise MdtConsultationStateError("return reason is required")
        try:
            consultation = self._lock_consultation(consultation_id)
            self._require_initiator(consultation, doctor_id)
            row, content = self._load_locked_stage(consultation_id)
            self._require_3c_ready(consultation, content)
            confirmed = self._session.scalars(
                select(MdtFinalOpinion)
                .where(
                    MdtFinalOpinion.consultation_id == consultation_id,
                    MdtFinalOpinion.status == 2,
                )
                .with_for_update()
            ).first()
            if confirmed is not None:
                raise MdtConsultationConflictError(
                    "confirmed MDT final opinion cannot be returned"
                )
            final = self._ensure_draft_locked(
                consultation=consultation,
                row=row,
                content=content,
            )
            next_round = consultation.ai_round + 1
            max_version = int(
                self._session.scalar(
                    select(func.max(MdtStageSummary.version)).where(
                        MdtStageSummary.consultation_id == consultation_id
                    )
                )
                or row.version
            )
            now = _now()
            next_content = MdtIndependentAnalysisContent(
                schema_version=content.schema_version,
                kind=content.kind,
                stage=content.stage,
                round=next_round,
                team_version=content.team_version,
                created_at=now,
                updated_at=now,
                team=content.team.model_copy(deep=True),
                analysis=content.analysis.model_copy(deep=True),
                debate=MdtDebateSnapshot(
                    status=MdtDebateStatus.pending,
                    round=0,
                    max_rounds=_MAX_ROUNDS,
                    started_at=None,
                    finished_at=None,
                    team_version=content.team.team_version,
                    max_interactions_per_agent_per_round=(
                        _MAX_INTERACTIONS_PER_AGENT_PER_ROUND
                    ),
                    max_llm_calls=_MAX_LLM_CALLS,
                ),
                doctor_return_reason=reason,
                returned_by=doctor_id,
                returned_at=now,
                previous_moderator_summary=(
                    MdtModeratorSummary.model_validate(final.review_content)
                    if final.review_content is not None
                    else (
                        content.debate.moderator_summary.model_copy(
                            deep=True
                        )
                        if content.debate is not None
                        and content.debate.moderator_summary is not None
                        else None
                    )
                ),
            )
            new_row = MdtStageSummary(
                consultation_id=consultation_id,
                version=max_version + 1,
                status=0,
                content=next_content.model_dump(
                    by_alias=True,
                    mode="json",
                ),
            )
            self._session.add(new_row)
            consultation.collaboration_status = 4
            consultation.ai_round = next_round
            consultation.ai_step = 0
            consultation.stage = 4
            self._session.commit()
            return MdtFinalOpinionReturnRead(
                final_opinion=self._read_final(final),
                stage_version=new_row.version,
                discussion_round=next_round,
                collaboration_status=MdtCollaborationStatus.revising,
                ai_step=consultation.ai_step,
                stage=consultation.stage,
                return_reason=reason,
                returned_by=doctor_id,
                returned_at=now,
            )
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
        except Exception as exc:
            self._session.rollback()
            raise MdtConsultationUnavailableError(
                "MDT final opinion return is unavailable"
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
                "Only the initiating doctor can review the MDT final opinion"
            )

    def _load_locked_stage(
        self,
        consultation_id: int,
    ) -> tuple[MdtStageSummary, MdtIndependentAnalysisContent]:
        loaded = self._team_service.load_stage_content(consultation_id)
        if loaded is None:
            raise MdtConsultationStateError(
                "MDT 3C requires a 3A/3B stage summary"
            )
        loaded_row, _ = loaded
        row = self._session.scalars(
            select(MdtStageSummary)
            .where(MdtStageSummary.id == loaded_row.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).first()
        if row is None:
            raise MdtConsultationStateError(
                "MDT 3C stage summary was not found"
            )
        return row, MdtIndependentAnalysisContent.model_validate(
            row.content or {}
        )

    def _require_3c_ready(
        self,
        consultation: MdtConsultation,
        content: MdtIndependentAnalysisContent,
    ) -> None:
        if consultation.status != 2:
            raise MdtConsultationStateError(
                "MDT 3C requires a completed formal consultation"
            )
        if consultation.collaboration_status != 3:
            raise MdtConsultationStateError(
                "MDT 3C requires collaboration_status awaiting_review"
            )
        if consultation.ai_step != 4 or consultation.stage != 4:
            raise MdtConsultationStateError(
                "MDT 3C requires ai_step=4 and stage=4"
            )
        if content.analysis.status.value != "completed":
            raise MdtConsultationStateError(
                "MDT 3C requires completed 3A analysis"
            )
        if content.debate is None:
            raise MdtConsultationStateError(
                "MDT 3C requires a completed 3B debate"
            )
        if content.debate.status != MdtDebateStatus.completed:
            raise MdtConsultationStateError(
                "MDT 3C requires debate.status=completed"
            )
        if content.debate.failed_agents:
            raise MdtConsultationStateError(
                "MDT 3C requires a debate without failed agents"
            )
        if content.debate.moderator_summary is None:
            raise MdtConsultationStateError(
                "MDT 3C requires a Moderator summary"
            )

    def _ensure_draft_locked(
        self,
        *,
        consultation: MdtConsultation,
        row: MdtStageSummary,
        content: MdtIndependentAnalysisContent,
    ) -> MdtFinalOpinion:
        final = self._session.scalars(
            select(MdtFinalOpinion)
            .where(
                MdtFinalOpinion.consultation_id == consultation.id,
                MdtFinalOpinion.version == row.version,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        ).first()
        if final is not None:
            return final
        assert content.debate is not None
        assert content.debate.moderator_summary is not None
        final = MdtFinalOpinion(
            consultation_id=consultation.id,
            version=row.version,
            status=0,
            content=content.debate.moderator_summary.model_dump(
                by_alias=True,
                mode="json",
            ),
        )
        self._session.add(final)
        self._session.flush()
        self._session.refresh(final)
        return final

    def _read_final(self, final: MdtFinalOpinion) -> MdtFinalOpinionRead:
        status = _FINAL_STATUS_FROM_INT.get(final.status)
        if status is None:
            raise MdtConsultationStateError(
                "MDT final opinion status is invalid"
            )
        return MdtFinalOpinionRead(
            id=final.id,
            consultation_id=final.consultation_id,
            version=final.version,
            status=status,
            content=MdtModeratorSummary.model_validate(final.content),
            review_content=(
                MdtModeratorSummary.model_validate(final.review_content)
                if final.review_content is not None
                else None
            ),
            reviewed_by=final.reviewed_by,
            reviewed_at=final.reviewed_at,
            confirmed_by=final.confirmed_by,
            confirmed_at=final.confirmed_at,
            created_at=final.created_at,
        )


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)
