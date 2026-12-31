"""Shared fixtures/support for Task 5 authentication, API, and persistence tests."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.consultation.schemas import (
    ConsultationEndReason,
    ConsultationTurnResult,
    RuntimeConsultationMessage,
)
from app.ai.context import RunContext
from app.ai.llm import LLMResponse
from app.core.security import hash_password
from app.models.account import Account
from app.models.patient import Patient
from app.schemas.consultation_state import ConsultationState
from app.schemas.enums import (
    ConfidenceLevel,
    MessageContentType,
    MessageSenderType,
    RiskLevel,
)

TEST_DATABASE_NAME = "medbuddy_test"
TEST_TOKEN_SECRET = "task5-test-token-secret-must-be-at-least-32-bytes"
TEST_PASSWORD = "Task5-test-password!"
_ROLE_NAMES = {
    "patient": "患者",
    "doctor": "医生",
    "admin": "管理员",
}


@dataclass(frozen=True)
class SeededAccount:
    account_id: int
    patient_id: int | None
    username: str
    role: str
    password: str = TEST_PASSWORD


def seed_account(
    session: Session,
    *,
    username: str,
    role_code: str,
    with_patient: bool = False,
    status: int = 1,
    phone: str | None = None,
) -> SeededAccount:
    """Create an active account, role assignment, and optional patient row."""

    role_id = _ensure_role(session, role_code)
    account = Account(
        account_no=f"A{uuid4().hex[:10].upper()}",
        username=username,
        phone=phone,
        email=None,
        password_hash=hash_password(TEST_PASSWORD),
        display_name=f"Task5 {username}",
        status=status,
    )
    session.add(account)
    session.flush()
    session.execute(
        text(
            "INSERT INTO account_role (account_id, role_id) "
            "VALUES (:account_id, :role_id)"
        ),
        {"account_id": account.id, "role_id": role_id},
    )
    patient_id: int | None = None
    if with_patient:
        patient = Patient(
            account_id=account.id,
            patient_no=f"P{uuid4().hex[:10].upper()}",
            real_name=f"Task5 {username}",
            gender="unknown",
            phone=phone,
        )
        session.add(patient)
        session.flush()
        patient_id = patient.id
    session.commit()
    return SeededAccount(
        account_id=account.id,
        patient_id=patient_id,
        username=username,
        role=role_code,
    )


def _ensure_role(session: Session, role_code: str) -> int:
    role_id = session.execute(
        text("SELECT id FROM role WHERE role_code = :role_code"),
        {"role_code": role_code},
    ).scalar_one_or_none()
    if role_id is not None:
        return int(role_id)
    session.execute(
        text(
            "INSERT INTO role "
            "(role_code, role_name, description, is_system, status, sort_order) "
            "VALUES (:role_code, :role_name, NULL, 1, 1, 0)"
        ),
        {
            "role_code": role_code,
            "role_name": _ROLE_NAMES.get(role_code, role_code),
        },
    )
    return int(
        session.execute(
            text("SELECT id FROM role WHERE role_code = :role_code"),
            {"role_code": role_code},
        ).scalar_one()
    )


class StubFlow:
    """Deterministic consultation flow used to control API persistence tests."""

    def __init__(
        self,
        *,
        reply: str = "请继续补充相关情况。",
        should_end: bool = False,
        selected_skill_id: str = "general",
        risk_level: RiskLevel | None = None,
        risk_advice: str | None = None,
        information_gaps: list[str] | None = None,
    ) -> None:
        self.reply = reply
        self.should_end = should_end
        self.selected_skill_id = selected_skill_id
        self.risk_level = risk_level
        self.risk_advice = risk_advice
        self.information_gaps = list(information_gaps or [])
        self.calls: list[tuple[str | None, str]] = []

    def handle_patient_message(
        self,
        context: RunContext,
        patient_message,
        *,
        skill_id: str | None = None,
    ) -> ConsultationTurnResult:
        self.calls.append((skill_id, patient_message.content))
        state = context.state.model_copy(deep=True)
        if not state.patient_reported.chief_complaint:
            state.patient_reported.chief_complaint = patient_message.content
        if self.risk_level is not None:
            state.risk_level = self.risk_level
        if self.risk_advice is not None:
            context.risk_advice = self.risk_advice
        state.should_suggest_end = self.should_end
        state.information_gaps = list(self.information_gaps)
        sequence_no = max(
            (message.sequence_no for message in context.messages),
            default=0,
        ) + 1
        context.messages.append(
            RuntimeConsultationMessage(
                consultation_id=context.consultation_id,
                sequence_no=sequence_no,
                sender_type=MessageSenderType.patient,
                agent_name=None,
                content_type=patient_message.content_type,
                content=patient_message.content,
                created_at=datetime.now(UTC),
            )
        )
        context.messages.append(
            RuntimeConsultationMessage(
                consultation_id=context.consultation_id,
                sequence_no=sequence_no + 1,
                sender_type=MessageSenderType.main_agent,
                agent_name="guide_agent",
                content_type=MessageContentType.text,
                content=self.reply,
                created_at=datetime.now(UTC),
            )
        )
        context.state = state
        end_reason = (
            ConsultationEndReason.sufficient_information
            if self.should_end
            else None
        )
        return ConsultationTurnResult(
            run_id=context.run_id,
            consultation_id=context.consultation_id,
            skill_id=skill_id or self.selected_skill_id,
            reply=self.reply,
            state=state,
            next_topic_key=None if self.should_end else "associated_symptoms",
            information_gaps=list(state.information_gaps),
            should_suggest_end=self.should_end,
            end_reason=end_reason,
        )


class BarrierFlow(StubFlow):
    """Stub flow that parks two requests at a barrier before persistence."""

    def __init__(self, barrier: Barrier, **kwargs) -> None:
        super().__init__(**kwargs)
        self._barrier = barrier

    def handle_patient_message(self, context, patient_message, *, skill_id=None):
        self._barrier.wait(timeout=15)
        return super().handle_patient_message(
            context,
            patient_message,
            skill_id=skill_id,
        )


def first_turn_llm_responses() -> list[LLMResponse]:
    """Scripted low-risk first turn for the real agent pipeline."""

    return [
        LLMResponse(
            content=json.dumps(
                {
                    "newFacts": {
                        "symptoms": [
                            {
                                "name": "胸闷",
                                "duration": "2周",
                                "notes": "【诱因】活动后",
                            }
                        ]
                    },
                    "unclearInformation": [],
                },
                ensure_ascii=False,
            )
        ),
        LLMResponse(
            content=json.dumps(
                {
                    "riskLevel": "low",
                    "redFlags": [],
                    "urgentAdvice": None,
                },
                ensure_ascii=False,
            )
        ),
        LLMResponse(
            content=json.dumps(
                {
                    "reply": "除了胸闷，您有没有胸痛、呼吸困难或头晕？",
                    "informationGaps": [],
                    "nextTopicKey": "associated_symptoms",
                    "shouldSuggestEnd": False,
                    "endReason": None,
                },
                ensure_ascii=False,
            )
        ),
    ]


def risk_state(level: RiskLevel = RiskLevel.high) -> ConsultationState:
    """Small state fixture with an explicit patient fact and AI inference."""

    return ConsultationState.model_validate(
        {
            "patientReported": {
                "chiefComplaint": "持续胸痛",
                "symptoms": [
                    {
                        "name": "胸痛",
                        "duration": "1小时",
                        "severity": "明显",
                        "notes": "【伴随症状】伴出汗",
                    }
                ],
            },
            "aiInferences": [
                {
                    "statement": "建议由医生进一步评估胸痛原因",
                    "basis": "患者自述持续胸痛",
                    "confidence": ConfidenceLevel.low.value,
                    "confirmedByPatient": False,
                }
            ],
            "informationGaps": ["相关检查结果"],
            "redFlags": [
                {
                    "symptom": "持续胸痛伴出汗",
                    "level": level.value,
                    "rationale": "需要尽快评估",
                }
            ],
            "riskLevel": level.value,
            "shouldSuggestEnd": False,
        }
    )
