"""MDT specialist independent-analysis agent."""

from __future__ import annotations

from pathlib import Path

from app.ai.agent import BaseAgent
from app.ai.consultation.prompting import (
    build_llm_request,
    require_llm_client,
    serialize_agent_input,
)
from app.ai.context import RunContext
from app.ai.llm import LLMClient
from app.ai.protocol import AgentTask
from app.schemas.mdt_collaboration import (
    MdtSpecialistAnalysisOutput,
    MdtSpecialistInput,
)

_PROMPT_PATH = (
    Path(__file__).resolve().parent / "prompts" / "specialist_analysis.md"
)


def _read_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8").strip()


class MdtSpecialistAgent(
    BaseAgent[MdtSpecialistInput, MdtSpecialistAnalysisOutput]
):
    """One fixed specialty agent; it never sees other agents' opinions."""

    input_model = MdtSpecialistInput
    output_model = MdtSpecialistAnalysisOutput

    def __init__(
        self,
        llm_client: LLMClient | None,
        *,
        agent_name: str,
        specialty_id: str,
        specialty_name: str,
        analysis_focus: str,
    ) -> None:
        if not agent_name.strip():
            raise ValueError("agent_name must not be blank")
        if not specialty_id.strip():
            raise ValueError("specialty_id must not be blank")
        if not specialty_name.strip():
            raise ValueError("specialty_name must not be blank")
        if not analysis_focus.strip():
            raise ValueError("analysis_focus must not be blank")
        self.name = agent_name.strip()
        self._specialty_id = specialty_id.strip()
        self._specialty_name = specialty_name.strip()
        self._analysis_focus = analysis_focus.strip()
        super().__init__(llm_client)

    @property
    def specialty_id(self) -> str:
        return self._specialty_id

    def run(
        self,
        task: AgentTask[MdtSpecialistInput],
        context: RunContext,
    ) -> MdtSpecialistAnalysisOutput:
        client = require_llm_client(self.llm_client, self.name)
        system_prompt = (
            f"{_read_prompt()}\n\n"
            f"当前固定专科身份：\n"
            f"- agentName: {self.name}\n"
            f"- specialtyId: {self._specialty_id}\n"
            f"- specialtyName: {self._specialty_name}\n"
            f"- 专科分析重点: {self._analysis_focus}\n"
            "输出中的 agentName 必须等于本身份 agentName，"
            "specialty 必须等于本身份 specialtyId。"
        )
        request = build_llm_request(
            system_prompt,
            MdtSpecialistAnalysisOutput,
            {"input": serialize_agent_input(task.payload)},
        )
        response = client.generate(request)
        output = MdtSpecialistAnalysisOutput.model_validate_json(
            response.content
        )
        if output.agent_name != self.name:
            raise ValueError(
                "specialist output agentName does not match the fixed team agent"
            )
        if output.specialty != self._specialty_id:
            raise ValueError(
                "specialist output specialty does not match the fixed team agent"
            )
        return output
