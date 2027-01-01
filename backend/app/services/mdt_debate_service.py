"""Stage 3B MDT autonomous discussion, revision, and Moderator orchestration."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.context import RunContext
from app.ai.llm import LLMClient
from app.ai.mdt.debate_agents import (
    MdtDiscussionResponseAgent,
    MdtDiscussionTargetAgent,
    MdtModeratorAgent,
    MdtOpinionRevisionAgent,
)
from app.ai.protocol import AgentTask
from app.models.mdt import MdtConsultation, MdtStageSummary
from app.schemas.consultation_state import ConsultationState
from app.schemas.mdt_collaboration import (
    MdtAgentAnalysisStatus,
    MdtDebateCaseContext,
    MdtDebateFailure,
    MdtDebateInteraction,
    MdtDebateSnapshot,
    MdtDebateStatus,
    MdtDebateTarget,
    MdtDebateTargetSelectionInput,
    MdtDebateTargetSelectionOutput,
    MdtDiscussionResponseInput,
    MdtDiscussionResponseOutput,
    MdtIndependentAnalysisContent,
    MdtModeratorInput,
    MdtModeratorSummary,
    MdtOpinionRevisionInput,
    MdtOpinionRevisionOutput,
    MdtPublicMessageContext,
    MdtSpecialistAnalysisOutput,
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
_MAX_ROUNDS = 3
_MAX_INTERACTIONS_PER_AGENT_PER_ROUND = 2
_MAX_LLM_CALLS = 100
_PUBLIC_MESSAGE_PAGE_SIZE = 100
_MODERATOR_AGENT_NAME = "mdt_moderator_agent"
_ENGINE_AGENT_NAME = "mdt_debate_engine"


class _MdtDebateBudgetExceeded(Exception):
    """Raised when the explicit 3B model-call budget is exhausted."""


class MdtDebateService:
    """Claim and run one 3B debate on an already completed 3A result."""

    def __init__(self, session: Session, llm_client: LLMClient) -> None:
        self._session = session
        self._llm_client = llm_client
        self._team_service = MdtTeamService(session)
        self._message_service = MdtMessageService(session)

    def prepare_pending(self, consultation_id: int) -> MdtDebateSnapshot:
        """Persist a pending 3B snapshot without running the debate."""

        try:
            consultation = self._lock_consultation(consultation_id)
            row, content = self._load_locked_stage(consultation_id)
            self._validate_3a(consultation, content)
            if content.debate is not None:
                if content.debate.status == MdtDebateStatus.pending:
                    return content.debate
                raise MdtConsultationConflictError(
                    "MDT 3B debate has already been started"
                )
            now = _now()
            content.debate = MdtDebateSnapshot(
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
            )
            content.updated_at = now
            self._save(
                row_id=row.id,
                content=content,
                consultation=consultation,
                collaboration_status=2,
                ai_step=2,
                stage=2,
                commit=True,
            )
            return content.debate
        except Exception:
            self._session.rollback()
            raise

    def run_debate(
        self,
        consultation_id: int,
    ) -> MdtDebateSnapshot | None:
        """Atomically claim and execute 3B; preconditions raise clear errors."""

        row, content, consultation = self._claim(consultation_id)
        try:
            return self._run_claimed(row, content, consultation)
        except Exception as exc:
            self._session.rollback()
            self._record_unexpected_failure(consultation_id, exc)
            return None

    def _claim(
        self,
        consultation_id: int,
    ) -> tuple[MdtStageSummary, MdtIndependentAnalysisContent, MdtConsultation]:
        try:
            consultation = self._lock_consultation(consultation_id)
            row, content = self._load_locked_stage(consultation_id)
            self._validate_3a(consultation, content)
            debate = content.debate
            if debate is not None and debate.status != MdtDebateStatus.pending:
                raise MdtConsultationConflictError(
                    "MDT 3B debate is already running or finished"
                )
            now = _now()
            if debate is None:
                debate = MdtDebateSnapshot(
                    status=MdtDebateStatus.running,
                    round=0,
                    max_rounds=_MAX_ROUNDS,
                    started_at=now,
                    team_version=content.team.team_version,
                    max_interactions_per_agent_per_round=(
                        _MAX_INTERACTIONS_PER_AGENT_PER_ROUND
                    ),
                    max_llm_calls=_MAX_LLM_CALLS,
                )
            else:
                debate.status = MdtDebateStatus.running
                debate.round = 0
                debate.started_at = now
                debate.finished_at = None
                debate.interactions = []
                debate.agent_revisions = []
                debate.moderator_summary = None
                debate.failed_agents = []
                debate.error_code = None
                debate.error_summary = None
                debate.llm_calls = 0
                debate.max_rounds = _MAX_ROUNDS
                debate.max_interactions_per_agent_per_round = (
                    _MAX_INTERACTIONS_PER_AGENT_PER_ROUND
                )
                debate.max_llm_calls = _MAX_LLM_CALLS
                debate.termination_reason = None
            content.debate = debate
            content.updated_at = now
            self._save(
                row_id=row.id,
                content=content,
                consultation=consultation,
                collaboration_status=2,
                ai_step=2,
                stage=2,
                commit=True,
            )
            return row, content, consultation
        except MdtConsultationNotFoundError:
            self._session.rollback()
            raise
        except MdtConsultationStateError:
            self._session.rollback()
            raise
        except MdtConsultationConflictError:
            self._session.rollback()
            raise
        except Exception as exc:
            self._session.rollback()
            raise MdtConsultationUnavailableError(
                "MDT 3B debate claim is unavailable"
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

    def _load_locked_stage(
        self,
        consultation_id: int,
    ) -> tuple[MdtStageSummary, MdtIndependentAnalysisContent]:
        # The 3A read contract is intentionally reused instead of assuming
        # a table/JSON layout from the consultation main row.
        loaded = self._team_service.load_stage_content(consultation_id)
        if loaded is None:
            raise MdtConsultationStateError(
                "MDT 3B requires a 3A stage summary"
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
                "MDT 3A stage summary was not found"
            )
        return row, MdtIndependentAnalysisContent.model_validate(
            row.content or {}
        )

    def _validate_3a(
        self,
        consultation: MdtConsultation,
        content: MdtIndependentAnalysisContent,
    ) -> None:
        if consultation.status != 2:
            raise MdtConsultationStateError(
                "MDT 3B requires a completed formal MDT consultation"
            )
        initial_3a = (
            consultation.collaboration_status == 2
            and consultation.ai_step == 2
            and consultation.ai_round == 0
        )
        rediscussion = (
            consultation.collaboration_status == 4
            and consultation.ai_step in (0, 2)
            and consultation.ai_round > 0
        )
        if not initial_3a and not rediscussion:
            raise MdtConsultationStateError(
                "MDT 3B requires 3A analyzing state or 3C revising state"
            )
        if content.analysis.status.value != "completed":
            raise MdtConsultationStateError(
                "MDT 3B requires completed 3A independent analysis"
            )
        if content.analysis.failed_agents:
            raise MdtConsultationStateError(
                "MDT 3B requires a 3A analysis without failed agents"
            )
        if content.analysis.error_code:
            raise MdtConsultationStateError(
                "MDT 3B requires a 3A analysis without an error"
            )
        if content.analysis.waiting_for != "3B":
            raise MdtConsultationStateError(
                "MDT 3B requires 3A waitingFor=3B"
            )
        if not content.team.agents:
            raise MdtConsultationStateError(
                "MDT 3B requires a non-empty fixed specialist team"
            )
        completed = {
            entry.agent_name: entry
            for entry in content.analysis.agents
            if entry.status == MdtAgentAnalysisStatus.completed
            and entry.output is not None
        }
        for member in content.team.agents:
            entry = completed.get(member.agent_name)
            if entry is None or entry.output is None:
                raise MdtConsultationStateError(
                    "MDT 3B requires an initial opinion for every fixed team agent"
                )
            if entry.output.agent_name != member.agent_name:
                raise MdtConsultationStateError(
                    "MDT 3A output identity does not match the fixed team agent"
                )
            if entry.output.specialty != member.specialty_id:
                raise MdtConsultationStateError(
                    "MDT 3A output specialty does not match the fixed team agent"
                )

    def _run_claimed(
        self,
        row: MdtStageSummary,
        content: MdtIndependentAnalysisContent,
        consultation: MdtConsultation,
    ) -> MdtDebateSnapshot:
        assert content.debate is not None
        debate = content.debate
        team = content.team
        initial_by_agent = {
            entry.agent_name: entry.output
            for entry in content.analysis.agents
            if entry.status == MdtAgentAnalysisStatus.completed
            and entry.output is not None
        }
        initial_opinions = [
            initial_by_agent[member.agent_name] for member in team.agents
        ]
        initial_opinions_by_name = {
            member.agent_name: initial_by_agent[member.agent_name]
            for member in team.agents
        }
        run_id = uuid4()
        case_context = self._build_case_context(consultation, team, content)
        patient_context = case_context.patient_context
        termination_reason: str | None = None
        round_number = 0

        for round_number in range(1, _MAX_ROUNDS + 1):
            prior = [
                interaction.model_copy(deep=True)
                for interaction in debate.interactions
            ]
            proposals: list[tuple[MdtTeamAgent, MdtDebateTarget]] = []
            for member in team.agents:
                try:
                    target_output = self._select_targets(
                        member=member,
                        content=content,
                        case_context=case_context,
                        patient_context=patient_context,
                        round_number=round_number,
                        prior=prior,
                        run_id=run_id,
                        consultation=consultation,
                    )
                except _MdtDebateBudgetExceeded:
                    raise
                except Exception as exc:
                    self._record_failure(
                        content,
                        member.agent_name,
                        "target_selection",
                        exc,
                    )
                    continue
                team_names = {agent.agent_name for agent in team.agents}
                valid_targets: list[MdtDebateTarget] = []
                seen_targets: set[str] = set()
                for target in target_output.targets:
                    if target.target_agent not in team_names:
                        continue
                    if target.target_agent == member.agent_name:
                        continue
                    if target.target_agent in seen_targets:
                        continue
                    valid_targets.append(target)
                    seen_targets.add(target.target_agent)
                    if (
                        len(valid_targets)
                        >= _MAX_INTERACTIONS_PER_AGENT_PER_ROUND
                    ):
                        break
                proposals.extend((member, target) for target in valid_targets)

            for source_member, target in proposals:
                target_member = next(
                    agent
                    for agent in team.agents
                    if agent.agent_name == target.target_agent
                )
                try:
                    response = self._respond(
                        source=source_member,
                        target=target_member,
                        source_opinion=initial_opinions_by_name[
                            source_member.agent_name
                        ],
                        target_opinion=initial_opinions_by_name[
                            target_member.agent_name
                        ],
                        question=target.question,
                        rationale=target.rationale,
                        content=content,
                        case_context=case_context,
                        patient_context=patient_context,
                        round_number=round_number,
                        run_id=run_id,
                        consultation=consultation,
                    )
                except _MdtDebateBudgetExceeded:
                    raise
                except Exception as exc:
                    interaction = MdtDebateInteraction(
                        round=round_number,
                        source_agent=source_member.agent_name,
                        target_agent=target_member.agent_name,
                        question=target.question,
                        rationale=target.rationale,
                        response=None,
                        error=_error_summary(exc),
                    )
                    self._record_failure(
                        content,
                        target_member.agent_name,
                        "response",
                        exc,
                    )
                    debate.interactions.append(interaction)
                    debate.round = round_number
                    content.updated_at = _now()
                    self._save(
                        row_id=row.id,
                        content=content,
                        consultation=consultation,
                        collaboration_status=2,
                        ai_step=2,
                        stage=2,
                        messages=[
                            (
                                4,
                                source_member.agent_name,
                                _target_message(
                                    round_number,
                                    source_member.agent_name,
                                    target_member.agent_name,
                                    target.question,
                                    target.rationale,
                                ),
                            )
                        ],
                        commit=True,
                    )
                    continue

                interaction = MdtDebateInteraction(
                    round=round_number,
                    source_agent=source_member.agent_name,
                    target_agent=target_member.agent_name,
                    question=target.question,
                    rationale=target.rationale,
                    response=response,
                )
                debate.interactions.append(interaction)
                debate.round = round_number
                content.updated_at = _now()
                self._save(
                    row_id=row.id,
                    content=content,
                    consultation=consultation,
                    collaboration_status=2,
                    ai_step=2,
                    stage=2,
                    messages=[
                        (
                            4,
                            source_member.agent_name,
                            _target_message(
                                round_number,
                                source_member.agent_name,
                                target_member.agent_name,
                                target.question,
                                target.rationale,
                            ),
                        ),
                        (
                            4,
                            target_member.agent_name,
                            _response_message(
                                round_number,
                                source_member.agent_name,
                                target_member.agent_name,
                                response,
                            ),
                        ),
                    ],
                    commit=True,
                )

            debate.round = round_number
            content.updated_at = _now()
            self._save(
                row_id=row.id,
                content=content,
                consultation=consultation,
                collaboration_status=2,
                ai_step=2,
                stage=2,
                commit=True,
            )
            if debate.failed_agents:
                break
            if not proposals:
                termination_reason = "no_questions"
                break
            if round_number == _MAX_ROUNDS:
                termination_reason = "max_rounds"

        if not debate.failed_agents:
            for member in team.agents:
                interactions = [
                    interaction.model_copy(deep=True)
                    for interaction in debate.interactions
                    if member.agent_name in (
                        interaction.source_agent,
                        interaction.target_agent,
                    )
                ]
                other_opinions = [
                    opinion
                    for name, opinion in initial_opinions_by_name.items()
                    if name != member.agent_name
                ]
                try:
                    revision = self._revise(
                        member=member,
                        original_opinion=initial_opinions_by_name[
                            member.agent_name
                        ],
                        other_opinions=other_opinions,
                        interactions=interactions,
                        content=content,
                        case_context=case_context,
                        patient_context=patient_context,
                        run_id=run_id,
                        consultation=consultation,
                    )
                except _MdtDebateBudgetExceeded:
                    raise
                except Exception as exc:
                    self._record_failure(
                        content,
                        member.agent_name,
                        "revision",
                        exc,
                    )
                    continue
                debate.agent_revisions.append(revision)
                content.updated_at = _now()
                self._save(
                    row_id=row.id,
                    content=content,
                    consultation=consultation,
                    collaboration_status=2,
                    ai_step=2,
                    stage=2,
                    messages=[
                        (
                            4,
                            member.agent_name,
                            _revision_message(revision),
                        )
                    ],
                    commit=True,
                )

        if not debate.failed_agents:
            try:
                moderator_summary = self._moderate(
                    initial_opinions=initial_opinions,
                    revisions=debate.agent_revisions,
                    interactions=debate.interactions,
                    content=content,
                    case_context=case_context,
                    patient_context=patient_context,
                    run_id=run_id,
                    consultation=consultation,
                )
            except _MdtDebateBudgetExceeded:
                raise
            except Exception as exc:
                self._record_failure(
                    content,
                    _MODERATOR_AGENT_NAME,
                    "moderator",
                    exc,
                )
            else:
                debate.moderator_summary = moderator_summary
                debate.status = MdtDebateStatus.completed
                debate.finished_at = _now()
                debate.termination_reason = termination_reason or "completed"
                debate.error_code = None
                debate.error_summary = None
                content.updated_at = debate.finished_at
                self._save(
                    row_id=row.id,
                    content=content,
                    consultation=consultation,
                    collaboration_status=3,
                    ai_step=4,
                    stage=4,
                    messages=[
                        (
                            3,
                            _MODERATOR_AGENT_NAME,
                            _moderator_message(moderator_summary),
                        )
                    ],
                    commit=True,
                )
                return debate

        debate.status = MdtDebateStatus.failed
        debate.finished_at = _now()
        debate.moderator_summary = None
        debate.error_code = "agent_failures"
        debate.error_summary = (
            "One or more MDT 3B agents failed; successful discussion "
            "records were retained and no complete Moderator draft was produced."
        )
        debate.termination_reason = "agent_failure"
        content.updated_at = debate.finished_at
        self._save(
            row_id=row.id,
            content=content,
            consultation=consultation,
            collaboration_status=2,
            ai_step=2,
            stage=2,
            commit=True,
        )
        return debate

    def _select_targets(
        self,
        *,
        member: MdtTeamAgent,
        content: MdtIndependentAnalysisContent,
        case_context: MdtDebateCaseContext,
        patient_context,
        round_number: int,
        prior: list[MdtDebateInteraction],
        run_id,
        consultation: MdtConsultation,
    ) -> MdtDebateTargetSelectionOutput:
        self._consume_llm_call(content)
        initial_by_agent = self._initial_by_agent(content)
        payload = MdtDebateTargetSelectionInput(
            agent_name=member.agent_name,
            specialty_id=member.specialty_id,
            specialty_name=member.specialty_name,
            round=round_number,
            case_context=case_context.model_copy(deep=True),
            own_opinion=initial_by_agent[member.agent_name].model_copy(
                deep=True
            ),
            other_opinions=[
                opinion.model_copy(deep=True)
                for name, opinion in initial_by_agent.items()
                if name != member.agent_name
            ],
            prior_interactions=[
                interaction.model_copy(deep=True) for interaction in prior
            ],
        )
        agent = MdtDiscussionTargetAgent(
            self._llm_client,
            agent_name=member.agent_name,
            specialty_id=member.specialty_id,
            specialty_name=member.specialty_name,
        )
        task = AgentTask[MdtDebateTargetSelectionInput](
            run_id=run_id,
            consultation_id=consultation.id,
            source_agent="mdt_debate",
            target_agent=member.agent_name,
            intent="mdt_debate_target_selection",
            payload=payload,
        )
        result = agent.execute(
            task,
            self._build_run_context(
                consultation=consultation,
                patient_context=patient_context,
                run_id=run_id,
            ),
        )
        if result.agent_name != member.agent_name:
            raise MdtConsultationStateError(
                "target selection result identity does not match team agent"
            )
        return result.payload

    def _respond(
        self,
        *,
        source: MdtTeamAgent,
        target: MdtTeamAgent,
        source_opinion: MdtSpecialistAnalysisOutput,
        target_opinion: MdtSpecialistAnalysisOutput,
        question: str,
        rationale: str,
        content: MdtIndependentAnalysisContent,
        case_context: MdtDebateCaseContext,
        patient_context,
        round_number: int,
        run_id,
        consultation: MdtConsultation,
    ) -> MdtDiscussionResponseOutput:
        self._consume_llm_call(content)
        initial_by_agent = self._initial_by_agent(content)
        payload = MdtDiscussionResponseInput(
            agent_name=target.agent_name,
            specialty_id=target.specialty_id,
            specialty_name=target.specialty_name,
            round=round_number,
            case_context=case_context.model_copy(deep=True),
            own_opinion=target_opinion.model_copy(deep=True),
            other_opinions=[
                opinion.model_copy(deep=True)
                for name, opinion in initial_by_agent.items()
                if name != target.agent_name
            ],
            source_agent=source.agent_name,
            source_specialty=source.specialty_name,
            source_opinion=source_opinion.model_copy(deep=True),
            question=question,
            rationale=rationale,
            prior_interactions=[
                interaction.model_copy(deep=True)
                for interaction in content.debate.interactions
            ]
            if content.debate is not None
            else [],
        )
        agent = MdtDiscussionResponseAgent(
            self._llm_client,
            agent_name=target.agent_name,
            specialty_id=target.specialty_id,
            specialty_name=target.specialty_name,
        )
        task = AgentTask[MdtDiscussionResponseInput](
            run_id=run_id,
            consultation_id=consultation.id,
            source_agent="mdt_debate",
            target_agent=target.agent_name,
            intent="mdt_debate_response",
            payload=payload,
        )
        result = agent.execute(
            task,
            self._build_run_context(
                consultation=consultation,
                patient_context=patient_context,
                run_id=run_id,
            ),
        )
        if result.agent_name != target.agent_name:
            raise MdtConsultationStateError(
                "discussion response result identity does not match target agent"
            )
        return result.payload

    def _revise(
        self,
        *,
        member: MdtTeamAgent,
        original_opinion: MdtSpecialistAnalysisOutput,
        other_opinions: list[MdtSpecialistAnalysisOutput],
        interactions: list[MdtDebateInteraction],
        content: MdtIndependentAnalysisContent,
        case_context: MdtDebateCaseContext,
        patient_context,
        run_id,
        consultation: MdtConsultation,
    ) -> MdtOpinionRevisionOutput:
        self._consume_llm_call(content)
        payload = MdtOpinionRevisionInput(
            agent_name=member.agent_name,
            specialty_id=member.specialty_id,
            specialty_name=member.specialty_name,
            case_context=case_context.model_copy(deep=True),
            original_opinion=original_opinion.model_copy(deep=True),
            other_opinions=[
                opinion.model_copy(deep=True) for opinion in other_opinions
            ],
            interactions=[
                interaction.model_copy(deep=True)
                for interaction in interactions
            ],
        )
        agent = MdtOpinionRevisionAgent(
            self._llm_client,
            agent_name=member.agent_name,
            specialty_id=member.specialty_id,
            specialty_name=member.specialty_name,
        )
        task = AgentTask[MdtOpinionRevisionInput](
            run_id=run_id,
            consultation_id=consultation.id,
            source_agent="mdt_debate",
            target_agent=member.agent_name,
            intent="mdt_debate_revision",
            payload=payload,
        )
        result = agent.execute(
            task,
            self._build_run_context(
                consultation=consultation,
                patient_context=patient_context,
                run_id=run_id,
            ),
        )
        if result.agent_name != member.agent_name:
            raise MdtConsultationStateError(
                "revision result identity does not match team agent"
            )
        return result.payload

    def _moderate(
        self,
        *,
        initial_opinions: list[MdtSpecialistAnalysisOutput],
        revisions: list[MdtOpinionRevisionOutput],
        interactions: list[MdtDebateInteraction],
        content: MdtIndependentAnalysisContent,
        case_context: MdtDebateCaseContext,
        patient_context,
        run_id,
        consultation: MdtConsultation,
    ) -> MdtModeratorSummary:
        self._consume_llm_call(content)
        payload = MdtModeratorInput(
            case_context=case_context.model_copy(deep=True),
            initial_opinions=[
                opinion.model_copy(deep=True)
                for opinion in initial_opinions
            ],
            revisions=[revision.model_copy(deep=True) for revision in revisions],
            interactions=[
                interaction.model_copy(deep=True)
                for interaction in interactions
            ],
        )
        task = AgentTask[MdtModeratorInput](
            run_id=run_id,
            consultation_id=consultation.id,
            source_agent="mdt_debate",
            target_agent=_MODERATOR_AGENT_NAME,
            intent="mdt_debate_moderator",
            payload=payload,
        )
        result = MdtModeratorAgent(self._llm_client).execute(
            task,
            self._build_run_context(
                consultation=consultation,
                patient_context=patient_context,
                run_id=run_id,
            ),
        )
        if result.agent_name != _MODERATOR_AGENT_NAME:
            raise MdtConsultationStateError(
                "moderator result identity is invalid"
            )
        return result.payload

    def _consume_llm_call(
        self,
        content: MdtIndependentAnalysisContent,
    ) -> None:
        assert content.debate is not None
        if content.debate.llm_calls >= content.debate.max_llm_calls:
            raise _MdtDebateBudgetExceeded(
                "MDT 3B model-call budget was exhausted"
            )
        content.debate.llm_calls += 1

    def _build_case_context(
        self,
        consultation: MdtConsultation,
        team: MdtTeamSnapshot,
        content: MdtIndependentAnalysisContent,
    ) -> MdtDebateCaseContext:
        patient_context = PatientClinicalContextService(
            self._session
        ).load(consultation.patient_id)
        return MdtDebateCaseContext(
            consultation_topic=consultation.topic,
            consultation_reason=consultation.reason,
            chief_complaint=consultation.chief_complaint,
            scheduled_at=consultation.scheduled_at,
            patient_context=patient_context,
            public_messages=self._load_public_messages(
                consultation.patient_id,
                consultation.id,
            ),
            team=team.model_copy(deep=True),
            doctor_return_reason=content.doctor_return_reason,
            previous_moderator_summary=(
                content.previous_moderator_summary.model_copy(deep=True)
                if content.previous_moderator_summary is not None
                else None
            ),
        )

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

    def _initial_by_agent(
        self,
        content: MdtIndependentAnalysisContent,
    ) -> dict[str, MdtSpecialistAnalysisOutput]:
        return {
            entry.agent_name: entry.output
            for entry in content.analysis.agents
            if entry.status == MdtAgentAnalysisStatus.completed
            and entry.output is not None
        }

    def _record_failure(
        self,
        content: MdtIndependentAnalysisContent,
        agent_name: str,
        phase: str,
        exc: Exception,
    ) -> None:
        assert content.debate is not None
        content.debate.failed_agents.append(
            MdtDebateFailure(
                agent_name=agent_name,
                phase=phase,
                error=_error_summary(exc),
            )
        )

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

    def _save(
        self,
        *,
        row_id: int,
        content: MdtIndependentAnalysisContent,
        consultation: MdtConsultation,
        collaboration_status: int,
        ai_step: int,
        stage: int,
        messages: list[tuple[int, str, str]] | None = None,
        commit: bool,
    ) -> None:
        for sender_type, agent_name, message_content in messages or []:
            self._message_service.append_internal_ai_message(
                consultation.id,
                sender_type=sender_type,
                agent_name=agent_name,
                content=message_content,
                commit=False,
            )
            # Keep sequence allocation correct when one 3B transaction writes
            # both the source question and target response. The session uses
            # autoflush=False, so the next max(sequence_no) query must see the
            # just-added message.
            self._session.flush()
        row = self._session.scalars(
            select(MdtStageSummary)
            .where(MdtStageSummary.id == row_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).first()
        if row is None:
            raise MdtConsultationStateError(
                "MDT 3A/3B stage summary was not found"
            )
        row.content = content.model_dump(by_alias=True, mode="json")
        consultation.collaboration_status = collaboration_status
        consultation.ai_step = ai_step
        consultation.stage = stage
        if commit:
            self._session.commit()

    def _record_unexpected_failure(
        self,
        consultation_id: int,
        exc: Exception,
    ) -> None:
        _LOGGER.exception(
            "MDT 3B debate failed unexpectedly for consultation %s",
            consultation_id,
        )
        try:
            loaded = self._team_service.load_stage_content(consultation_id)
            if loaded is None:
                return
            loaded_row, _ = loaded
            row = self._session.scalars(
                select(MdtStageSummary)
                .where(MdtStageSummary.id == loaded_row.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).first()
            if row is None:
                return
            content = MdtIndependentAnalysisContent.model_validate(
                row.content or {}
            )
            if content.debate is None:
                content.debate = MdtDebateSnapshot(
                    status=MdtDebateStatus.failed,
                    round=0,
                    max_rounds=_MAX_ROUNDS,
                    team_version=content.team.team_version,
                    max_interactions_per_agent_per_round=(
                        _MAX_INTERACTIONS_PER_AGENT_PER_ROUND
                    ),
                    max_llm_calls=_MAX_LLM_CALLS,
                )
            debate = content.debate
            now = _now()
            if isinstance(exc, _MdtDebateBudgetExceeded):
                debate.error_code = "budget_exhausted"
                phase = "budget"
            else:
                debate.error_code = "unexpected_error"
                phase = "unexpected"
            debate.status = MdtDebateStatus.failed
            debate.finished_at = now
            debate.moderator_summary = None
            debate.error_summary = _error_summary(exc)
            debate.termination_reason = "failure"
            debate.failed_agents.append(
                MdtDebateFailure(
                    agent_name=_ENGINE_AGENT_NAME,
                    phase=phase,
                    error=_error_summary(exc),
                )
            )
            content.updated_at = now
            consultation = self._session.get(
                MdtConsultation, consultation_id
            )
            if consultation is None:
                return
            self._save(
                row_id=row.id,
                content=content,
                consultation=consultation,
                collaboration_status=2,
                ai_step=2,
                stage=2,
                commit=True,
            )
        except Exception:
            self._session.rollback()
            _LOGGER.exception(
                "MDT 3B failure state could not be persisted for consultation %s",
                consultation_id,
            )


def _now():
    return datetime.now(UTC).replace(tzinfo=None)


def _error_summary(exc: Exception) -> str:
    message = str(exc).strip() or exc.__class__.__name__
    return f"{exc.__class__.__name__}: {message}"[:1000]


def _target_message(
    round_number: int,
    source_agent: str,
    target_agent: str,
    question: str,
    rationale: str,
) -> str:
    return (
        f"【MDT 3B 质询】第 {round_number} 轮 / {source_agent} → {target_agent}\n"
        f"问题：{question}\n"
        f"质询依据：{rationale}"
    )


def _response_message(
    round_number: int,
    source_agent: str,
    target_agent: str,
    response: MdtDiscussionResponseOutput,
) -> str:
    return (
        f"【MDT 3B 回应】第 {round_number} 轮 / {target_agent} → {source_agent}\n"
        f"回应：{response.response}\n"
        f"依据：{'；'.join(response.evidence) or '无'}\n"
        f"是否接受质疑：{'是' if response.accepted_question else '否'}\n"
        f"是否需要修正：{'是' if response.needs_revision else '否'}"
    )


def _revision_message(revision: MdtOpinionRevisionOutput) -> str:
    return (
        f"【MDT 3B 观点修正】{revision.agent_name}\n"
        f"原始意见：{revision.original_opinion}\n"
        f"修正意见：{revision.revised_opinion}\n"
        f"变更：{'；'.join(revision.changes_made) or '无'}\n"
        f"原因：{revision.change_reason}"
    )


def _moderator_message(summary: MdtModeratorSummary) -> str:
    return (
        "【MDT 3B Moderator 汇总】\n"
        f"综合评估：{summary.overall_assessment}\n"
        f"主要共识：{'；'.join(summary.consensus) or '无'}\n"
        f"专业分歧：{'；'.join(summary.disagreements) or '无'}\n"
        f"少数意见：{'；'.join(summary.minority_opinions) or '无'}\n"
        f"关键风险：{'；'.join(summary.key_risks) or '无'}\n"
        f"最终意见草稿：{summary.final_opinion_draft}"
    )
