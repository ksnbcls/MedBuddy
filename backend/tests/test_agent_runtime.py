"""Execution, handoff, and error-propagation tests for the agent runtime."""

from __future__ import annotations

from typing import TypeVar
from uuid import UUID, uuid4

import pytest
from pydantic import Field, ValidationError

from app.ai import (
    AgentResult,
    AgentTask,
    BaseAgent,
    FakeLLM,
    LLMError,
    LLMMessage,
    LLMRequest,
    LLMResponse,
    LLMRole,
    RunContext,
)
from app.schemas import CamelModel, ConsultationState

PayloadT = TypeVar("PayloadT", bound=CamelModel)


def _context() -> RunContext:
    return RunContext(consultation_id=101, patient_id=202)


def _task(
    target_agent: str,
    payload: PayloadT,
    context: RunContext,
    *,
    source_agent: str = "runtime",
    intent: str = "test",
    run_id: UUID | None = None,
    consultation_id: int | None = None,
) -> AgentTask[PayloadT]:
    return AgentTask[PayloadT](
        run_id=run_id if run_id is not None else context.run_id,
        consultation_id=(
            consultation_id
            if consultation_id is not None
            else context.consultation_id
        ),
        source_agent=source_agent,
        target_agent=target_agent,
        intent=intent,
        payload=payload,
    )


class EchoInput(CamelModel):
    text: str = Field(min_length=1)


class EchoOutput(CamelModel):
    reply: str


class ForwardInput(CamelModel):
    previous_reply: str


class ForwardOutput(CamelModel):
    final_reply: str


class LLMInput(CamelModel):
    prompt: str = Field(min_length=1)


class EchoAgent(BaseAgent[EchoInput, EchoOutput]):
    name = "echo_agent"
    input_model = EchoInput
    output_model = EchoOutput

    def __init__(self) -> None:
        super().__init__()
        self.received_tasks: list[AgentTask[EchoInput]] = []

    def run(
        self, task: AgentTask[EchoInput], context: RunContext
    ) -> EchoOutput:
        self.received_tasks.append(task)
        return EchoOutput(reply=task.payload.text)


class ForwardAgent(BaseAgent[ForwardInput, ForwardOutput]):
    name = "forward_agent"
    input_model = ForwardInput
    output_model = ForwardOutput

    def run(
        self, task: AgentTask[ForwardInput], context: RunContext
    ) -> ForwardOutput:
        return ForwardOutput(
            final_reply=f"forwarded:{task.payload.previous_reply}"
        )


class DummyLLMAgent(BaseAgent[LLMInput, EchoOutput]):
    name = "llm_agent"
    input_model = LLMInput
    output_model = EchoOutput

    def run(
        self, task: AgentTask[LLMInput], context: RunContext
    ) -> EchoOutput:
        client = self.llm_client
        if client is None:
            raise RuntimeError("LLM client was not injected")
        response = client.generate(
            LLMRequest(
                messages=[
                    LLMMessage(
                        role=LLMRole.user,
                        content=task.payload.prompt,
                    )
                ]
            )
        )
        return EchoOutput(reply=response.content)


class BadOutputAgent(BaseAgent[EchoInput, EchoOutput]):
    name = "bad_output_agent"
    input_model = EchoInput
    output_model = EchoOutput

    def run(
        self, task: AgentTask[EchoInput], context: RunContext
    ) -> EchoOutput:
        return {"reply": "not a Pydantic model"}  # type: ignore[return-value]


class WrongOutputAgent(BaseAgent[EchoInput, EchoOutput]):
    name = "wrong_output_agent"
    input_model = EchoInput
    output_model = EchoOutput

    def run(
        self, task: AgentTask[EchoInput], context: RunContext
    ) -> EchoOutput:
        return ForwardOutput(final_reply="wrong output type")  # type: ignore[return-value]


class UnnamedAgent(BaseAgent[EchoInput, EchoOutput]):
    input_model = EchoInput
    output_model = EchoOutput

    def run(
        self, task: AgentTask[EchoInput], context: RunContext
    ) -> EchoOutput:
        return EchoOutput(reply="unused")


def test_agent_executes_task_and_returns_linked_result() -> None:
    context = _context()
    agent = EchoAgent()
    task = _task("echo_agent", EchoInput(text="胸闷"), context)

    result = agent.execute(task, context)

    assert isinstance(result, AgentResult)
    assert result.task_id == task.task_id
    assert result.run_id == context.run_id
    assert result.consultation_id == context.consultation_id
    assert result.agent_name == "echo_agent"
    assert result.payload == EchoOutput(reply="胸闷")
    assert agent.received_tasks == [task]

    payload = result.model_dump(by_alias=True, mode="json")
    assert payload["taskId"] == str(task.task_id)
    assert payload["runId"] == str(context.run_id)
    assert payload["agentName"] == "echo_agent"


def test_agent_uses_injected_fake_llm() -> None:
    context = _context()
    fake = FakeLLM([LLMResponse(content="模型回复")])
    agent = DummyLLMAgent(fake)
    task = _task("llm_agent", LLMInput(prompt="我咳嗽"), context)

    result = agent.execute(task, context)

    assert result.payload == EchoOutput(reply="模型回复")
    assert result.agent_name == "llm_agent"
    assert len(fake.requests) == 1
    assert fake.requests[0].messages[0].content == "我咳嗽"


def test_agent_rejects_task_for_different_target() -> None:
    context = _context()
    agent = EchoAgent()
    task = _task("another_agent", EchoInput(text="胸闷"), context)

    with pytest.raises(ValueError, match="does not match"):
        agent.execute(task, context)

    assert agent.received_tasks == []


def test_agent_rejects_task_from_different_run_or_consultation() -> None:
    context = _context()
    agent = EchoAgent()
    wrong_run = _task(
        "echo_agent",
        EchoInput(text="胸闷"),
        context,
        run_id=uuid4(),
    )
    wrong_consultation = _task(
        "echo_agent",
        EchoInput(text="胸闷"),
        context,
        consultation_id=999,
    )

    with pytest.raises(ValueError, match="run_id"):
        agent.execute(wrong_run, context)
    with pytest.raises(ValueError, match="consultation_id"):
        agent.execute(wrong_consultation, context)

    assert agent.received_tasks == []


def test_agent_rejects_output_that_is_not_a_camel_model() -> None:
    context = _context()
    agent = BadOutputAgent()
    task = _task("bad_output_agent", EchoInput(text="胸闷"), context)

    with pytest.raises(TypeError, match="CamelModel"):
        agent.execute(task, context)


def test_agent_rejects_wrong_pydantic_input_subclass() -> None:
    context = _context()
    agent = EchoAgent()
    task = _task("echo_agent", ForwardInput(previous_reply="胸闷"), context)

    with pytest.raises(TypeError, match="EchoInput"):
        agent.execute(task, context)

    assert agent.received_tasks == []


def test_agent_rejects_wrong_pydantic_output_subclass() -> None:
    context = _context()
    agent = WrongOutputAgent()
    task = _task("wrong_output_agent", EchoInput(text="胸闷"), context)

    with pytest.raises(TypeError, match="EchoOutput"):
        agent.execute(task, context)


def test_agent_propagates_llm_error() -> None:
    context = _context()
    fake = FakeLLM([LLMError("simulated timeout")])
    agent = DummyLLMAgent(fake)
    task = _task("llm_agent", LLMInput(prompt="我咳嗽"), context)

    with pytest.raises(LLMError, match="simulated timeout"):
        agent.execute(task, context)

    assert len(fake.requests) == 1


def test_agent_task_accepts_existing_consultation_state_payload() -> None:
    state = ConsultationState()
    state.information_gaps.append("缺少体温")
    task = AgentTask[ConsultationState](
        run_id=uuid4(),
        consultation_id=101,
        source_agent="runtime",
        target_agent="state_agent",
        intent="assess",
        payload=state,
    )

    payload = task.model_dump(by_alias=True, mode="json")

    assert payload["taskId"] == str(task.task_id)
    assert payload["runId"] == str(task.run_id)
    assert payload["consultationId"] == 101
    assert payload["sourceAgent"] == "runtime"
    assert payload["targetAgent"] == "state_agent"
    assert payload["payload"]["informationGaps"] == ["缺少体温"]
    assert "task_id" not in payload


def test_agent_task_rejects_payload_with_invalid_shape() -> None:
    with pytest.raises(ValidationError):
        AgentTask[EchoInput](
            run_id=uuid4(),
            consultation_id=101,
            source_agent="runtime",
            target_agent="echo_agent",
            intent="echo",
            payload={"unexpected": "value"},  # type: ignore[arg-type]
        )


def test_complete_typed_handoff_chain() -> None:
    context = _context()
    echo_agent = EchoAgent()
    forward_agent = ForwardAgent()
    first_task = _task("echo_agent", EchoInput(text="胸闷"), context)

    first_result = echo_agent.execute(first_task, context)
    second_task = _task(
        "forward_agent",
        ForwardInput(previous_reply=first_result.payload.reply),
        context,
        source_agent=first_result.agent_name,
        intent="forward",
    )
    second_result = forward_agent.execute(second_task, context)

    assert first_result.payload == EchoOutput(reply="胸闷")
    assert second_result.payload == ForwardOutput(
        final_reply="forwarded:胸闷"
    )
    assert second_result.task_id == second_task.task_id
    assert second_task.task_id != first_task.task_id
    assert second_task.run_id == context.run_id
    assert second_result.consultation_id == context.consultation_id


def test_agent_name_must_be_non_empty() -> None:
    with pytest.raises(ValueError, match="agent name"):
        UnnamedAgent()
