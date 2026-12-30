"""Prompt, message-history, and JSON request helpers for consultation agents."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.ai.context import RunContext
from app.ai.llm import LLMClient, LLMMessage, LLMRequest, LLMRole
from app.schemas.enums import MessageSenderType

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


@lru_cache(maxsize=None)
def read_prompt(filename: str) -> str:
    """Read a UTF-8 Markdown prompt from the consultation prompt directory."""

    return (PROMPTS_DIR / filename).read_text(encoding="utf-8")


def require_llm_client(client: LLMClient | None, agent_name: str) -> LLMClient:
    """Return the injected client or fail rather than silently skipping AI."""

    if client is None:
        raise RuntimeError(f"{agent_name} requires an LLMClient")
    return client


def serialize_agent_input(payload: BaseModel) -> dict[str, Any]:
    """Serialize an agent input for a prompt without Guide-only instructions.

    Intake and risk prompts should see the skill's data, not the separate
    Guide system prompt; the Guide receives that prompt in its own system
    message.
    """

    data = payload.model_dump(by_alias=True, mode="json")
    skill = data.get("skill")
    if isinstance(skill, dict):
        skill.pop("guidePrompt", None)
    return data


def public_message_history(context: RunContext) -> list[dict[str, Any]]:
    """Serialize only patient-visible messages for model context.

    Internal system/agent markers must never be exposed to the patient-facing
    reply or copied into public prompt history.
    """

    allowed = {
        MessageSenderType.patient,
        MessageSenderType.main_agent,
    }
    return [
        message.model_dump(by_alias=True, mode="json")
        for message in context.messages
        if message.sender_type in allowed
    ]


def serialize_patient_context(context: RunContext) -> dict[str, Any] | None:
    """Serialize read-only backend clinical background for model prompts."""

    if context.patient_context is None:
        return None
    return context.patient_context.model_dump(by_alias=True, mode="json")


def build_llm_request(
    system_prompt: str,
    output_model: type[BaseModel],
    payload: dict[str, Any],
) -> LLMRequest:
    """Build a synchronous provider-neutral JSON-output model request."""

    schema = json.dumps(
        output_model.model_json_schema(),
        ensure_ascii=False,
        indent=2,
    )
    system_content = (
        f"{system_prompt.strip()}\n\n"
        "只返回符合下面 JSON Schema 的 JSON 对象；"
        "不要输出 Markdown 代码块、解释、诊断或思维过程。\n"
        f"{schema}"
    )
    user_content = json.dumps(payload, ensure_ascii=False, default=str)
    return LLMRequest(
        messages=[
            LLMMessage(role=LLMRole.system, content=system_content),
            LLMMessage(role=LLMRole.user, content=user_content),
        ]
    )
