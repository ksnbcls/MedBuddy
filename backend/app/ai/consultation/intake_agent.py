"""Agent that extracts patient-stated facts from the latest patient message."""

from __future__ import annotations

from app.ai.agent import BaseAgent
from app.ai.consultation.prompting import (
    build_llm_request,
    public_message_history,
    read_prompt,
    require_llm_client,
    serialize_agent_input,
    serialize_patient_context,
)
from app.ai.consultation.schemas import (
    IntakeAgentInput,
    IntakeAgentOutput,
)
from app.ai.context import RunContext
from app.ai.protocol import AgentTask


class IntakeAgent(BaseAgent[IntakeAgentInput, IntakeAgentOutput]):
    """Extract only explicitly stated facts; never diagnose or complete gaps."""

    name = "intake_agent"
    input_model = IntakeAgentInput
    output_model = IntakeAgentOutput

    def run(
        self,
        task: AgentTask[IntakeAgentInput],
        context: RunContext,
    ) -> IntakeAgentOutput:
        client = require_llm_client(self.llm_client, self.name)
        request = build_llm_request(
            read_prompt("intake.md"),
            IntakeAgentOutput,
            {
                "currentState": context.state.model_dump(
                    by_alias=True,
                    mode="json",
                ),
                "recentMessages": public_message_history(context),
                "patientContext": serialize_patient_context(context),
                "input": serialize_agent_input(task.payload),
            },
        )
        response = client.generate(request)
        return IntakeAgentOutput.model_validate_json(response.content)
