"""Patient-facing agent that composes the next question or closing reply."""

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
from app.ai.consultation.schemas import GuideAgentInput, GuideAgentOutput
from app.ai.context import RunContext
from app.ai.protocol import AgentTask


class GuideAgent(BaseAgent[GuideAgentInput, GuideAgentOutput]):
    """Ask about one service-approved missing topic or close the conversation."""

    name = "guide_agent"
    input_model = GuideAgentInput
    output_model = GuideAgentOutput

    def run(
        self,
        task: AgentTask[GuideAgentInput],
        context: RunContext,
    ) -> GuideAgentOutput:
        client = require_llm_client(self.llm_client, self.name)
        system_prompt = (
            f"{read_prompt('guide_base.md').strip()}\n\n"
            f"{task.payload.skill.guide_prompt.strip()}"
        )
        request = build_llm_request(
            system_prompt,
            GuideAgentOutput,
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
        return GuideAgentOutput.model_validate_json(response.content)
