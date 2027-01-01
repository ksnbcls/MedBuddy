"""Stage 3A MDT independent specialist analysis orchestration."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.context import RunContext
from app.ai.llm import LLMClient
from app.ai.mdt.specialist_agent import MdtSpecialistAgent
from app.ai.protocol import AgentTask
from app.models.mdt import MdtConsultation, MdtStageSummary
from app.schemas.consultation_state import ConsultationState
from app.schemas.mdt_collaboration import (
    MdtAgentAnalysisStatus,
    MdtIndependentAgentAnalysis,
    MdtIndependentAnalysisContent,
    MdtIndependentAnalysisSnapshot,
    MdtIndependentAnalysisStatus,
    MdtPublicMessageContext,
    MdtSpecialistAnalysisOutput,
    MdtSpecialistInput,
    MdtTeamAgent,
    MdtTeamSnapshot,
)
from app.services.mdt_errors import (
    MdtConsultationConflictError,
    MdtConsultationNotFoundError,
    MdtConsultationStateError,
    MdtConsultationUnavailableError,
)
from app.services.mdt_message_service import MdtMessageService
from app.services.mdt_team_service import MdtTeamService
from app.services.patient_clinical_context_service import (
    PatientClinicalContextService,
)

_LOGGER = logging.getLogger(__name__)
_PUBLIC_MESSAGE_PAGE_SIZE = 100


class MdtCollaborationService:
    """Claim pending MDT work, build context and run independent analyses."""

    def __init__(self, session: Session, llm_client: LLMClient) -> None:
        self._session = session
        self._llm_client = llm_client
        self._team_service = MdtTeamService(session)
        self._message_service = MdtMessageService(session)

    def run_independent_analysis(
        self,
        consultation_id: int,
    ) -> MdtIndependentAnalysisContent | None:
        if not self._claim(consultation_id):
            return None
        try:
            return self._run_claimed(consultation_id)
        except Exception as exc:
            self._session.rollback()
            self._record_unexpected_failure(consultation_id, exc)
            return None

    def _claim(self, consultation_id: int) -> bool:
        try:
            result = self._session.execute(
                update(MdtConsultation)
                .where(
                    MdtConsultation.id == consultation_id,
                    MdtConsultation.status == 2,
                    MdtConsultation.collaboration_status == 1,
                )
                .values(
                    collaboration_status=2,
                    ai_step=1,
                )
            )
            if result.rowcount != 1:
                self._session.rollback()
                return False
            self._session.commit()
            return True
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise MdtConsultationUnavailableError(
                "MDT collaboration claim is unavailable"
            ) from exc

    def _run_claimed(
        self,
        consultation_id: int,
    ) -> MdtIndependentAnalysisContent:
        team = self._team_service.get_or_create_team(consultation_id)
        loaded = self._team_service.load_stage_content(consultation_id)
        if loaded is None:
            raise MdtConsultationStateError(
                "MDT 3A stage summary was not created"
            )
        row, content = loaded
        now = _now()
        content.analysis = _running_analysis(now)
        content.updated_at = now
        self._save_content(
            row_id=row.id,
            content=content,
            consultation_id=consultation_id,
            ai_step=1,
            commit=True,
        )

        if not team.agents:
            content.analysis.status = MdtIndependentAnalysisStatus.failed
            content.analysis.finished_at = now
            content.analysis.error_code = "no_specialist_team"
            content.analysis.error_summary = (
                "No fixed specialist agents could be resolved from the "
                "participating doctors' specialties."
            )
            content.analysis.retryable = False
            content.updated_at = now
            self._save_content(
                row_id=row.id,
                content=content,
                consultation_id=consultation_id,
                ai_step=1,
                commit=True,
            )
            return content

        consultation = self._session.get(MdtConsultation, consultation_id)
        if consultation is None:
            raise MdtConsultationNotFoundError(
                "MDT consultation was not found"
            )
        if consultation.status != 2:
            raise MdtConsultationConflictError(
                "MDT consultation is not completed"
            )

        patient_context = PatientClinicalContextService(
            self._session
        ).load(consultation.patient_id)
        public_messages = self._load_public_messages(
            consultation.patient_id,
            consultation_id,
        )
        self._save_content(
            row_id=row.id,
            content=content,
            consultation_id=consultation_id,
            ai_step=2,
            commit=True,
        )

        run_id = uuid4()
        for member in team.agents:
            now = _now()
            try:
                output, task_id = self._execute_specialist(
                    consultation=consultation,
                    member=member,
                    team=team,
                    patient_context=patient_context,
                    public_messages=public_messages,
                    run_id=run_id,
                    round=content.round,
                )
                entry = MdtIndependentAgentAnalysis(
                    agent_name=member.agent_name,
                    specialty_id=member.specialty_id,
                    status=MdtAgentAnalysisStatus.completed,
                    task_id=task_id,
                    output=output,
                    attempted_at=now,
                )
                self._persist_success(
                    row_id=row.id,
                    content=content,
                    entry=entry,
                    member=member,
                    consultation_id=consultation_id,
                )
            except Exception as exc:
                self._session.rollback()
                content = self._reload_content(consultation_id, row.id)
                failed_entry = MdtIndependentAgentAnalysis(
                    agent_name=member.agent_name,
                    specialty_id=member.specialty_id,
                    status=MdtAgentAnalysisStatus.failed,
                    error=_error_summary(exc),
                    attempted_at=now,
                )
                content.analysis.agents.append(failed_entry)
                content.updated_at = _now()
                self._save_content(
                    row_id=row.id,
                    content=content,
                    consultation_id=consultation_id,
                    ai_step=2,
                    commit=True,
                )

        failed_names = [
            item.agent_name
            for item in content.analysis.agents
            if item.status == MdtAgentAnalysisStatus.failed
        ]
        content.analysis.failed_agents = failed_names
        content.analysis.finished_at = _now()
        content.analysis.error_code = "agent_failures" if failed_names else None
        content.analysis.error_summary = (
            "One or more specialist agents failed; successful results were retained."
            if failed_names
            else None
        )
        content.analysis.retryable = bool(failed_names)
        content.analysis.waiting_for = "3B" if not failed_names else None
        content.analysis.status = (
            MdtIndependentAnalysisStatus.failed
            if failed_names
            else MdtIndependentAnalysisStatus.completed
        )
        content.updated_at = content.analysis.finished_at
        self._save_content(
            row_id=row.id,
            content=content,
            consultation_id=consultation_id,
            ai_step=2,
            commit=True,
        )
        return content

    def _execute_specialist(
        self,
        *,
        consultation: MdtConsultation,
        member: MdtTeamAgent,
        team: MdtTeamSnapshot,
        patient_context,
        public_messages: list[MdtPublicMessageContext],
        run_id,
        round: int,
    ) -> tuple[MdtSpecialistAnalysisOutput, str]:
        run_context = self._build_run_context(
            consultation=consultation,
            patient_context=patient_context,
            run_id=run_id,
        )
        payload = self._build_specialist_payload(
            consultation=consultation,
            member=member,
            team=team,
            patient_context=patient_context,
            public_messages=public_messages,
            round=round,
        )
        agent = MdtSpecialistAgent(
            self._llm_client,
            agent_name=member.agent_name,
            specialty_id=member.specialty_id,
            specialty_name=member.specialty_name,
            analysis_focus=member.analysis_focus,
        )
        task = AgentTask[MdtSpecialistInput](
            run_id=run_id,
            consultation_id=consultation.id,
            source_agent="mdt_collaboration",
            target_agent=member.agent_name,
            intent="independent_specialty_analysis",
            payload=payload,
        )
        result = agent.execute(task, run_context)
        if result.agent_name != member.agent_name:
            raise MdtConsultationStateError(
                "specialist result identity does not match team agent"
            )
        return result.payload, str(result.task_id)

    def _build_run_context(
        self,
        *,
        consultation: MdtConsultation,
        patient_context,
        run_id,
    ) -> RunContext:
        return RunContext(
            run_id=run_id,
            consultation_id=consultation.id,
            patient_id=consultation.patient_id,
            patient_context=patient_context.model_copy(deep=True),
            state=ConsultationState(),
            messages=[],
        )

    def _build_specialist_payload(
        self,
        *,
        consultation: MdtConsultation,
        member: MdtTeamAgent,
        team: MdtTeamSnapshot,
        patient_context,
        public_messages: list[MdtPublicMessageContext],
        round: int,
    ) -> MdtSpecialistInput:
        return MdtSpecialistInput(
            agent_name=member.agent_name,
            specialty_id=member.specialty_id,
            specialty_name=member.specialty_name,
            analysis_focus=member.analysis_focus,
            team_version=team.team_version,
            round=round,
            consultation_topic=consultation.topic,
            consultation_reason=consultation.reason,
            chief_complaint=consultation.chief_complaint,
            scheduled_at=consultation.scheduled_at,
            patient_context=patient_context.model_copy(deep=True),
            public_messages=[
                message.model_copy(deep=True) for message in public_messages
            ],
            team=team.model_copy(deep=True),
        )

    def _persist_success(
        self,
        *,
        row_id: int,
        content: MdtIndependentAnalysisContent,
        entry: MdtIndependentAgentAnalysis,
        member: MdtTeamAgent,
        consultation_id: int,
    ) -> None:
        message = self._message_service.append_internal_ai_message(
            consultation_id,
            sender_type=4,
            agent_name=member.agent_name,
            content=_message_content(member, entry.output),
            commit=False,
        )
        assert message is not None
        content.analysis.agents.append(entry)
        content.updated_at = _now()
        try:
            self._save_content(
                row_id=row_id,
                content=content,
                consultation_id=consultation_id,
                ai_step=2,
                commit=False,
            )
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise

    def _save_content(
        self,
        *,
        row_id: int,
        content: MdtIndependentAnalysisContent,
        consultation_id: int,
        ai_step: int,
        commit: bool,
    ) -> None:
        row = self._session.scalars(
            select(MdtStageSummary)
            .where(MdtStageSummary.id == row_id)
            .with_for_update()
        ).first()
        if row is None:
            raise MdtConsultationStateError(
                "MDT 3A stage summary was not found"
            )
        consultation = self._session.get(MdtConsultation, consultation_id)
        if consultation is None:
            raise MdtConsultationStateError(
                "MDT consultation was not found"
            )
        row.content = content.model_dump(by_alias=True, mode="json")
        consultation.ai_step = ai_step
        if commit:
            self._session.commit()

    def _reload_content(
        self,
        consultation_id: int,
        row_id: int,
    ) -> MdtIndependentAnalysisContent:
        loaded = self._team_service.load_stage_content(consultation_id)
        if loaded is None or loaded[0].id != row_id:
            raise MdtConsultationStateError(
                "MDT 3A stage summary could not be reloaded"
            )
        return loaded[1]

    def _load_public_messages(
        self,
        patient_id: int,
        consultation_id: int,
    ) -> list[MdtPublicMessageContext]:
        messages: list[MdtPublicMessageContext] = []
        page_number = 1
        while True:
            page = self._message_service.list_patient_messages(
                patient_id,
                consultation_id,
                page=page_number,
                page_size=_PUBLIC_MESSAGE_PAGE_SIZE,
            )
            messages.extend(
                MdtPublicMessageContext(
                    sequence_no=item.sequence_no,
                    sender_type=item.sender_type,
                    sender_name=item.sender_name,
                    content=item.content,
                    created_at=item.created_at,
                )
                for item in page.items
                if item.content
            )
            if len(page.items) < _PUBLIC_MESSAGE_PAGE_SIZE:
                break
            if page_number * _PUBLIC_MESSAGE_PAGE_SIZE >= page.total:
                break
            page_number += 1
        return messages

    def _record_unexpected_failure(
        self,
        consultation_id: int,
        exc: Exception,
    ) -> None:
        _LOGGER.exception(
            "MDT 3A independent analysis failed for consultation %s",
            consultation_id,
        )
        try:
            loaded = self._team_service.load_stage_content(consultation_id)
            if loaded is None:
                return
            row, content = loaded
            now = _now()
            content.analysis.status = MdtIndependentAnalysisStatus.failed
            content.analysis.finished_at = now
            content.analysis.error_code = "unexpected_error"
            content.analysis.error_summary = _error_summary(exc)
            content.analysis.retryable = False
            content.analysis.waiting_for = None
            content.updated_at = now
            self._save_content(
                row_id=row.id,
                content=content,
                consultation_id=consultation_id,
                ai_step=2,
                commit=True,
            )
        except Exception:
            self._session.rollback()
            _LOGGER.exception(
                "MDT 3A failure state could not be persisted for consultation %s",
                consultation_id,
            )


def _now():
    return datetime.now(UTC).replace(tzinfo=None)


def _running_analysis(now) -> MdtIndependentAnalysisSnapshot:
    return MdtIndependentAnalysisSnapshot(
        status=MdtIndependentAnalysisStatus.running,
        started_at=now,
    )


def _message_content(
    member: MdtTeamAgent,
    output: MdtSpecialistAnalysisOutput | None,
) -> str:
    if output is None:
        raise MdtConsultationStateError(
            "successful specialist result has no output"
        )
    evidence = "；".join(output.evidence) or "无"
    uncertainty = "；".join(output.uncertainty) or "无"
    risks = "；".join(output.risk_points) or "无"
    targets = "；".join(output.suggested_discussion_targets) or "无"
    questions = "；".join(output.questions_for_discussion) or "无"
    return (
        f"【MDT 专科独立分析】{member.specialty_name} / {member.agent_name}\n"
        f"初步意见：{output.initial_opinion}\n"
        f"依据：{evidence}\n"
        f"不确定性：{uncertainty}\n"
        f"风险点：{risks}\n"
        f"建议讨论对象：{targets}\n"
        f"待讨论问题：{questions}"
    )


def _error_summary(exc: Exception) -> str:
    message = str(exc).strip() or exc.__class__.__name__
    return f"{exc.__class__.__name__}: {message}"[:1000]
