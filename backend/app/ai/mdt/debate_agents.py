"""MDT stage 3B discussion, revision, and Moderator agents."""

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
    MdtDebateTargetSelectionInput,
    MdtDebateTargetSelectionOutput,
    MdtDiscussionResponseInput,
    MdtDiscussionResponseOutput,
    MdtModeratorInput,
    MdtModeratorSummary,
    MdtOpinionRevisionInput,
    MdtOpinionRevisionOutput,
)

_PROMPT_DIR = Path(__file__).resolve().parent / "prompts"


def _read_prompt(filename: str) -> str:
    return (_PROMPT_DIR / filename).read_text(encoding="utf-8").strip()


class MdtDiscussionTargetAgent(
    BaseAgent[MdtDebateTargetSelectionInput, MdtDebateTargetSelectionOutput]
):
    """A fixed specialist deciding who to question in one debate round."""

    input_model = MdtDebateTargetSelectionInput
    output_model = MdtDebateTargetSelectionOutput

    def __init__(
        self,
        llm_client: LLMClient | None,
        *,
        agent_name: str,
        specialty_id: str,
        specialty_name: str,
    ) -> None:
        if not agent_name.strip():
            raise ValueError("agent_name must not be blank")
        if not specialty_id.strip():
            raise ValueError("specialty_id must not be blank")
        if not specialty_name.strip():
            raise ValueError("specialty_name must not be blank")
        self.name = agent_name.strip()
        self._specialty_id = specialty_id.strip()
        self._specialty_name = specialty_name.strip()
        super().__init__(llm_client)

    def run(
        self,
        task: AgentTask[MdtDebateTargetSelectionInput],
        context: RunContext,
    ) -> MdtDebateTargetSelectionOutput:
        client = require_llm_client(self.llm_client, self.name)
        system_prompt = (
            f"{_read_prompt('debate_target_selection.md')}\n\n"
            f"当前固定专科身份：\n"
            f"- agentName: {self.name}\n"
            f"- specialtyId: {self._specialty_id}\n"
            f"- specialtyName: {self._specialty_name}\n"
            "输出中的 agentName 必须等于本身份 agentName。"
        )
        request = build_llm_request(
            system_prompt,
            MdtDebateTargetSelectionOutput,
            {"input": serialize_agent_input(task.payload)},
        )
        response = client.generate(request)
        output = MdtDebateTargetSelectionOutput.model_validate_json(
            response.content
        )
        if output.agent_name != self.name:
            raise ValueError(
                "discussion target output agentName does not match the source agent"
            )
        return output


class MdtDiscussionResponseAgent(
    BaseAgent[MdtDiscussionResponseInput, MdtDiscussionResponseOutput]
):
    """The questioned fixed specialist answering one debate challenge."""

    input_model = MdtDiscussionResponseInput
    output_model = MdtDiscussionResponseOutput

    def __init__(
        self,
        llm_client: LLMClient | None,
        *,
        agent_name: str,
        specialty_id: str,
        specialty_name: str,
    ) -> None:
        if not agent_name.strip():
            raise ValueError("agent_name must not be blank")
        if not specialty_id.strip():
            raise ValueError("specialty_id must not be blank")
        if not specialty_name.strip():
            raise ValueError("specialty_name must not be blank")
        self.name = agent_name.strip()
        self._specialty_id = specialty_id.strip()
        self._specialty_name = specialty_name.strip()
        super().__init__(llm_client)

    def run(
        self,
        task: AgentTask[MdtDiscussionResponseInput],
        context: RunContext,
    ) -> MdtDiscussionResponseOutput:
        client = require_llm_client(self.llm_client, self.name)
        system_prompt = (
            f"{_read_prompt('debate_response.md')}\n\n"
            f"当前固定专科身份：\n"
            f"- agentName: {self.name}\n"
            f"- specialtyId: {self._specialty_id}\n"
            f"- specialtyName: {self._specialty_name}\n"
            "输出中的 agentName 必须等于本身份 agentName。"
        )
        request = build_llm_request(
            system_prompt,
            MdtDiscussionResponseOutput,
            {"input": serialize_agent_input(task.payload)},
        )
        response = client.generate(request)
        output = MdtDiscussionResponseOutput.model_validate_json(
            response.content
        )
        if output.agent_name != self.name:
            raise ValueError(
                "discussion response output agentName does not match the target agent"
            )
        return output


class MdtOpinionRevisionAgent(
    BaseAgent[MdtOpinionRevisionInput, MdtOpinionRevisionOutput]
):
    """A fixed specialist revising only its own opinion after the debate."""

    input_model = MdtOpinionRevisionInput
    output_model = MdtOpinionRevisionOutput

    def __init__(
        self,
        llm_client: LLMClient | None,
        *,
        agent_name: str,
        specialty_id: str,
        specialty_name: str,
    ) -> None:
        if not agent_name.strip():
            raise ValueError("agent_name must not be blank")
        if not specialty_id.strip():
            raise ValueError("specialty_id must not be blank")
        if not specialty_name.strip():
            raise ValueError("specialty_name must not be blank")
        self.name = agent_name.strip()
        self._specialty_id = specialty_id.strip()
        self._specialty_name = specialty_name.strip()
        super().__init__(llm_client)

    def run(
        self,
        task: AgentTask[MdtOpinionRevisionInput],
        context: RunContext,
    ) -> MdtOpinionRevisionOutput:
        client = require_llm_client(self.llm_client, self.name)
        system_prompt = (
            f"{_read_prompt('debate_revision.md')}\n\n"
            f"当前固定专科身份：\n"
            f"- agentName: {self.name}\n"
            f"- specialtyId: {self._specialty_id}\n"
            f"- specialtyName: {self._specialty_name}\n"
            "输出中的 agentName 必须等于本身份 agentName，"
            "originalOpinion 必须逐字等于输入中的 3A 初始意见。"
        )
        request = build_llm_request(
            system_prompt,
            MdtOpinionRevisionOutput,
            {"input": serialize_agent_input(task.payload)},
        )
        response = client.generate(request)
        output = MdtOpinionRevisionOutput.model_validate_json(
            response.content
        )
        if output.agent_name != self.name:
            raise ValueError(
                "revision output agentName does not match the fixed team agent"
            )
        if output.original_opinion != task.payload.original_opinion.initial_opinion:
            raise ValueError(
                "revision output originalOpinion does not preserve the 3A initial opinion"
            )
        return output


class MdtModeratorAgent(BaseAgent[MdtModeratorInput, MdtModeratorSummary]):
    """Independent Moderator; not a specialty team member and never votes."""

    name = "mdt_moderator_agent"
    input_model = MdtModeratorInput
    output_model = MdtModeratorSummary

    def run(
        self,
        task: AgentTask[MdtModeratorInput],
        context: RunContext,
    ) -> MdtModeratorSummary:
        client = require_llm_client(self.llm_client, self.name)
        system_prompt = (
            f"{_read_prompt('debate_moderator.md')}\n\n"
            f"当前身份：独立 Moderator（{self.name}），不属于固定专科团队。"
        )
        request = build_llm_request(
            system_prompt,
            MdtModeratorSummary,
            {"input": serialize_agent_input(task.payload)},
        )
        response = client.generate(request)
        return MdtModeratorSummary.model_validate_json(response.content)
