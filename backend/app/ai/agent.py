"""Common execution contract for all consultation agents."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar, Generic, TypeVar

from app.ai.context import RunContext
from app.ai.llm import LLMClient
from app.ai.protocol import AgentResult, AgentTask
from app.schemas.base import CamelModel

InputT = TypeVar("InputT", bound=CamelModel)
OutputT = TypeVar("OutputT", bound=CamelModel)


class BaseAgent(ABC, Generic[InputT, OutputT]):
    """Base class standardizing agent validation, execution, and results.

    Concrete agents implement :meth:`run` and must declare ``input_model`` and
    ``output_model``. Callers use :meth:`execute`, which verifies that the task
    belongs to the supplied run/consultation context and that both the input
    payload and returned result are instances of those declared models. The
    base class does not catch provider or task errors, so exceptions remain
    observable to the caller.
    """

    name: ClassVar[str] = ""
    input_model: ClassVar[type[CamelModel]]
    output_model: ClassVar[type[CamelModel]]

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("agent name must be a non-empty string")

        input_model = getattr(self, "input_model", None)
        if not isinstance(input_model, type) or not issubclass(
            input_model, CamelModel
        ):
            raise TypeError(
                "agent must declare input_model as a CamelModel subclass"
            )
        output_model = getattr(self, "output_model", None)
        if not isinstance(output_model, type) or not issubclass(
            output_model, CamelModel
        ):
            raise TypeError(
                "agent must declare output_model as a CamelModel subclass"
            )

        self._llm_client = llm_client

    @property
    def llm_client(self) -> LLMClient | None:
        """Optional injected model client; no global client is required."""

        return self._llm_client

    @abstractmethod
    def run(self, task: AgentTask[InputT], context: RunContext) -> OutputT:
        """Execute the agent-specific work for a validated task."""

        raise NotImplementedError

    def execute(
        self, task: AgentTask[InputT], context: RunContext
    ) -> AgentResult[OutputT]:
        """Validate a handoff, invoke ``run``, and wrap its typed result."""

        if task.target_agent != self.name:
            raise ValueError(
                f"task target_agent {task.target_agent!r} does not match "
                f"agent {self.name!r}"
            )
        if task.run_id != context.run_id:
            raise ValueError(
                "task run_id does not match the supplied RunContext"
            )
        if task.consultation_id != context.consultation_id:
            raise ValueError(
                "task consultation_id does not match the supplied RunContext"
            )
        if not isinstance(task.payload, self.input_model):
            raise TypeError(
                f"agent {self.name!r} input payload must be an instance of "
                f"{self.input_model.__name__} (a CamelModel subclass)"
            )

        output = self.run(task, context)
        if not isinstance(output, self.output_model):
            raise TypeError(
                f"agent {self.name!r} output must be an instance of "
                f"{self.output_model.__name__} (a CamelModel subclass)"
            )

        return AgentResult[OutputT](
            task_id=task.task_id,
            run_id=task.run_id,
            consultation_id=task.consultation_id,
            agent_name=self.name,
            payload=output,
        )
