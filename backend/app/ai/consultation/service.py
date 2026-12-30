"""Fixed-order orchestration for the AI consultation business flow."""

from __future__ import annotations

from datetime import UTC, datetime

from app.ai.consultation.guide_agent import GuideAgent
from app.ai.consultation.intake_agent import IntakeAgent
from app.ai.consultation.risk_agent import RiskAgent
from app.ai.consultation.specialist_agent import SpecialistAgentPool
from app.ai.consultation.specialty_registry import SpecialtyRegistry
from app.ai.consultation.specialty_router import SpecialtyRouter
from app.ai.consultation.schemas import (
    ConsultationEndReason,
    ConsultationTurnResult,
    GuideAgentInput,
    GuideAgentOutput,
    IntakeAgentInput,
    IntakeAgentOutput,
    RiskAgentInput,
    RiskAgentOutput,
    RuntimeConsultationMessage,
    SkillTopic,
)
from app.ai.consultation.skill_registry import (
    SkillRegistry,
    missing_required_topics,
)
from app.ai.context import RunContext
from app.ai.llm import LLMClient
from app.ai.medical_safety import (
    UnsafeMedicalClaimError,  # re-exported for existing callers/tests
    assert_safe_patient_reply,
)
from app.ai.protocol import AgentTask
from app.schemas.ai_consultation import PatientMessageCreateRequest
from app.schemas.consultation_state import (
    ConsultationState,
    PatientReportedInfo,
)
from app.schemas.enums import (
    MessageContentType,
    MessageSenderType,
    RiskLevel,
)

_SERVICE_AGENT_NAME = "consultation_flow"
_RISK_ORDER = {
    RiskLevel.low: 0,
    RiskLevel.moderate: 1,
    RiskLevel.high: 2,
    RiskLevel.emergency: 3,
}

_HIGH_RISK_FALLBACK_ADVICE = (
    "您目前的情况存在需要尽快就医评估的风险信号，请尽快前往医院就诊，"
    "不要自行判断或延误。"
)
_EMERGENCY_FALLBACK_ADVICE = (
    "您目前的情况存在需要立即处理的紧急风险信号，请立即前往急诊或联系"
    "急救服务，不要等待普通问诊继续。"
)
_EMERGENCY_REPLY_PREFIX = "检测到需要立即处理的紧急风险信号。"
_FALLBACK_CLOSING = (
    "目前本次问诊所需的关键信息已收集完整。您可以结束本次问诊；"
    "如后续情况变化，请及时就医。"
)


def _append_message(
    context: RunContext,
    sender_type: MessageSenderType,
    content: str,
    agent_name: str | None = None,
    content_type: MessageContentType = MessageContentType.text,
) -> None:
    sequence_no = max(
        (message.sequence_no for message in context.messages),
        default=0,
    ) + 1
    context.messages.append(
        RuntimeConsultationMessage(
            consultation_id=context.consultation_id,
            sequence_no=sequence_no,
            sender_type=sender_type,
            agent_name=agent_name,
            content_type=content_type,
            content=content,
            created_at=datetime.now(UTC),
        )
    )


def _normalized(value: str | None) -> str:
    return (value or "").strip().casefold()


def _merge_notes(existing: str | None, incoming: str | None) -> str | None:
    if not incoming or not incoming.strip():
        return existing
    incoming = incoming.strip()
    if not existing or not existing.strip():
        return incoming
    if incoming in existing:
        return existing
    if existing in incoming:
        return incoming
    return f"{existing.rstrip()}\n{incoming}"


def _merge_new_facts(
    current: PatientReportedInfo,
    new_facts: PatientReportedInfo,
) -> None:
    """Merge only explicitly extracted facts, preserving earlier facts.

    Empty incoming fields never erase known information. Notes are additive so
    previously established evidence tags are preserved across turns.
    """

    if (
        current.chief_complaint is None
        and new_facts.chief_complaint
    ):
        current.chief_complaint = new_facts.chief_complaint

    existing_symptoms = {
        _normalized(symptom.name): symptom
        for symptom in current.symptoms
    }
    for incoming in new_facts.symptoms:
        key = _normalized(incoming.name)
        existing = existing_symptoms.get(key)
        if existing is None:
            copy = incoming.model_copy(deep=True)
            current.symptoms.append(copy)
            existing_symptoms[key] = copy
            continue
        if incoming.duration:
            existing.duration = incoming.duration
        if incoming.severity:
            existing.severity = incoming.severity
        existing.notes = _merge_notes(existing.notes, incoming.notes)

    existing_medications = {
        _normalized(medication.name): medication
        for medication in current.medications
    }
    for incoming in new_facts.medications:
        key = _normalized(incoming.name)
        existing = existing_medications.get(key)
        if existing is None:
            copy = incoming.model_copy(deep=True)
            current.medications.append(copy)
            existing_medications[key] = copy
            continue
        if incoming.dosage:
            existing.dosage = incoming.dosage
        if incoming.frequency:
            existing.frequency = incoming.frequency

    for allergy in new_facts.allergies:
        normalized = allergy.strip()
        if normalized and normalized not in current.allergies:
            current.allergies.append(normalized)

    for history in new_facts.medical_history:
        normalized = history.strip()
        if normalized and normalized not in current.medical_history:
            current.medical_history.append(normalized)


def _merge_risk_state(
    state: ConsultationState,
    result: RiskAgentOutput,
    previous_risk_advice: str | None,
) -> RiskAgentOutput:
    """Keep the highest observed risk and merge red flags monotonically.

    A lower subsequent risk result must not replace a previously established
    high/emergency advice. Only a valid advice at the already-effective risk
    level may refresh it.
    """

    previous_risk_level = state.risk_level
    previous_advice = (
        previous_risk_advice
        if previous_risk_advice and previous_risk_advice.strip()
        else None
    )

    if _RISK_ORDER[result.risk_level] > _RISK_ORDER[state.risk_level]:
        state.risk_level = result.risk_level

    existing_flag_keys = {
        (_normalized(flag.symptom), flag.level)
        for flag in state.red_flags
    }
    for flag in result.red_flags:
        key = (_normalized(flag.symptom), flag.level)
        if key not in existing_flag_keys:
            state.red_flags.append(flag.model_copy(deep=True))
            existing_flag_keys.add(key)

    if state.risk_level == RiskLevel.emergency:
        if (
            result.risk_level == RiskLevel.emergency
            and result.urgent_advice
        ):
            urgent_advice = result.urgent_advice
        elif previous_risk_level == RiskLevel.emergency and previous_advice:
            urgent_advice = previous_advice
        else:
            urgent_advice = _EMERGENCY_FALLBACK_ADVICE
    elif state.risk_level == RiskLevel.high:
        if result.risk_level == RiskLevel.high and result.urgent_advice:
            urgent_advice = result.urgent_advice
        elif previous_risk_level == RiskLevel.high and previous_advice:
            urgent_advice = previous_advice
        else:
            urgent_advice = _HIGH_RISK_FALLBACK_ADVICE
    else:
        urgent_advice = result.urgent_advice

    return RiskAgentOutput(
        risk_level=state.risk_level,
        red_flags=[flag.model_copy(deep=True) for flag in state.red_flags],
        urgent_advice=urgent_advice,
    )


def _fallback_question(topic: SkillTopic) -> str:
    return f"请补充一下关于「{topic.label}」的情况。"


def _emergency_reply(advice: str) -> str:
    if advice.startswith(_EMERGENCY_REPLY_PREFIX):
        return advice
    return f"{_EMERGENCY_REPLY_PREFIX}\n{advice}"


class ConsultationFlowService:
    """Run the fixed Intake -> Risk -> Guide consultation sequence per turn."""

    def __init__(
        self,
        llm_client: LLMClient,
        skill_registry: SkillRegistry | None = None,
        specialty_registry: SpecialtyRegistry | None = None,
    ) -> None:
        self._skill_registry = skill_registry or SkillRegistry()
        self._specialty_registry = (
            specialty_registry or SpecialtyRegistry()
        )
        self._router = SpecialtyRouter(
            self._skill_registry,
            self._specialty_registry,
        )
        self._intake_agent = IntakeAgent(llm_client)
        self._risk_agent = RiskAgent(llm_client)
        self._guide_agent = GuideAgent(llm_client)
        self._specialist_agents = SpecialistAgentPool(
            llm_client,
            self._specialty_registry,
        )

    def handle_patient_message(
        self,
        context: RunContext,
        patient_message: PatientMessageCreateRequest,
        *,
        skill_id: str | None = None,
    ) -> ConsultationTurnResult:
        """Process one patient turn and return a deterministic internal result.

        The original context is changed only after all agent calls and safety
        checks succeed. A model or validation failure therefore leaves the
        previous state and message history untouched. When ``skill_id`` is
        supplied, the persisted skill or specialty is used instead of routing
        again. This is how the first-turn specialty lock is preserved.
        """

        working = context.model_copy(deep=True)
        if not working.state.patient_reported.chief_complaint:
            working.state.patient_reported.chief_complaint = (
                patient_message.content
            )

        chief_complaint = (
            working.state.patient_reported.chief_complaint
            or patient_message.content
        )
        skill = (
            self._router.get(skill_id)
            if skill_id is not None
            else self._router.select(chief_complaint)
        )
        guide_agent = (
            self._specialist_agents.get(skill.id)
            or self._guide_agent
        )

        intake_task = AgentTask[IntakeAgentInput](
            run_id=working.run_id,
            consultation_id=working.consultation_id,
            source_agent=_SERVICE_AGENT_NAME,
            target_agent=IntakeAgent.name,
            intent="extract_patient_facts",
            payload=IntakeAgentInput(
                patient_message=patient_message.content,
                patient_content_type=patient_message.content_type,
                skill=skill,
            ),
        )
        intake_output: IntakeAgentOutput = self._intake_agent.execute(
            intake_task,
            working,
        ).payload
        _merge_new_facts(
            working.state.patient_reported,
            intake_output.new_facts,
        )
        missing_topics = missing_required_topics(skill, working.state)

        risk_task = AgentTask[RiskAgentInput](
            run_id=working.run_id,
            consultation_id=working.consultation_id,
            source_agent=_SERVICE_AGENT_NAME,
            target_agent=RiskAgent.name,
            intent="assess_risk",
            payload=RiskAgentInput(
                patient_message=patient_message.content,
                patient_content_type=patient_message.content_type,
                skill=skill,
            ),
        )
        risk_output: RiskAgentOutput = self._risk_agent.execute(
            risk_task,
            working,
        ).payload
        effective_risk = _merge_risk_state(
            working.state,
            risk_output,
            working.risk_advice,
        )
        if effective_risk.risk_level in {
            RiskLevel.high,
            RiskLevel.emergency,
        }:
            working.risk_advice = effective_risk.urgent_advice

        information_gaps = [topic.label for topic in missing_topics]
        if effective_risk.risk_level == RiskLevel.emergency:
            urgent_advice = (
                effective_risk.urgent_advice
                or _EMERGENCY_FALLBACK_ADVICE
            )
            reply = _emergency_reply(urgent_advice)
            assert_safe_patient_reply(reply)
            working.state.information_gaps = list(information_gaps)
            working.state.should_suggest_end = True
            _append_message(
                working,
                MessageSenderType.patient,
                patient_message.content,
                content_type=patient_message.content_type,
            )
            _append_message(
                working,
                MessageSenderType.main_agent,
                reply,
                _SERVICE_AGENT_NAME,
            )
            result = ConsultationTurnResult(
                run_id=working.run_id,
                consultation_id=working.consultation_id,
                skill_id=skill.id,
                reply=reply,
                state=working.state.model_copy(deep=True),
                next_topic_key=None,
                information_gaps=list(information_gaps),
                should_suggest_end=True,
                end_reason=ConsultationEndReason.emergency_risk,
            )
            context.state = working.state
            context.messages = working.messages
            context.risk_advice = working.risk_advice
            return result

        guide_task = AgentTask[GuideAgentInput](
            run_id=working.run_id,
            consultation_id=working.consultation_id,
            source_agent=_SERVICE_AGENT_NAME,
            target_agent=guide_agent.name,
            intent="guide_consultation",
            payload=GuideAgentInput(
                patient_message=patient_message.content,
                patient_content_type=patient_message.content_type,
                skill=skill,
                unclear_information=intake_output.unclear_information,
                risk_assessment=effective_risk,
                missing_required_topics=missing_topics,
                must_end=not missing_topics,
            ),
        )
        guide_output: GuideAgentOutput = guide_agent.execute(
            guide_task,
            working,
        ).payload

        if missing_topics:
            selected_topic = next(
                (
                    topic
                    for topic in missing_topics
                    if topic.key == guide_output.next_topic_key
                ),
                None,
            )
            if (
                guide_output.should_suggest_end
                or selected_topic is None
            ):
                selected_topic = missing_topics[0]
                reply = _fallback_question(selected_topic)
                used_fallback = True
            else:
                reply = guide_output.reply
                used_fallback = False
            next_topic_key = selected_topic.key
            should_suggest_end = False
            end_reason = None
            information_gaps = [topic.label for topic in missing_topics]
        else:
            if (
                guide_output.should_suggest_end
                and guide_output.next_topic_key is None
            ):
                reply = guide_output.reply
                used_fallback = False
            else:
                reply = _FALLBACK_CLOSING
                used_fallback = True
            next_topic_key = None
            should_suggest_end = True
            end_reason = ConsultationEndReason.sufficient_information
            information_gaps = []

        if effective_risk.risk_level == RiskLevel.high:
            urgent_advice = (
                effective_risk.urgent_advice
                or _HIGH_RISK_FALLBACK_ADVICE
            )
            reply = f"{urgent_advice}\n\n{reply}"

        assert_safe_patient_reply(reply)
        working.state.information_gaps = list(information_gaps)
        working.state.should_suggest_end = should_suggest_end
        _append_message(
            working,
            MessageSenderType.patient,
            patient_message.content,
            content_type=patient_message.content_type,
        )
        _append_message(
            working,
            MessageSenderType.main_agent,
            reply,
            (
                _SERVICE_AGENT_NAME
                if used_fallback
                else guide_agent.name
            ),
        )

        result = ConsultationTurnResult(
            run_id=working.run_id,
            consultation_id=working.consultation_id,
            skill_id=skill.id,
            reply=reply,
            state=working.state.model_copy(deep=True),
            next_topic_key=next_topic_key,
            information_gaps=list(information_gaps),
            should_suggest_end=should_suggest_end,
            end_reason=end_reason,
        )
        context.state = working.state
        context.messages = working.messages
        context.risk_advice = working.risk_advice
        return result
