"""Agent that identifies red flags and assesses consultation risk."""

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
from app.ai.consultation.schemas import RiskAgentInput, RiskAgentOutput
from app.ai.context import RunContext
from app.ai.protocol import AgentTask


class RiskAgent(BaseAgent[RiskAgentInput, RiskAgentOutput]):
    """Assess risk from the updated state without making a diagnosis."""

    name = "risk_agent"
    input_model = RiskAgentInput
    output_model = RiskAgentOutput

    def run(
        self,
        task: AgentTask[RiskAgentInput],
        context: RunContext,
    ) -> RiskAgentOutput:
        client = require_llm_client(self.llm_client, self.name)
        request = build_llm_request(
            read_prompt("risk.md"),
            RiskAgentOutput,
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
        return RiskAgentOutput.model_validate_json(response.content)
