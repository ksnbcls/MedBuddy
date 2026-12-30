"""Patient clinical-context loading and consultation isolation tests."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from uuid import uuid4

from app.ai.consultation.report_generator import ReportGenerator
from app.ai.consultation.service import ConsultationFlowService
from app.ai.fake_llm import FakeLLM
from app.ai.llm import LLMResponse
from app.api.dependencies import (
    get_consultation_flow_service,
    get_report_generator,
)
from app.main import app
from app.models.patient import Patient, PatientCase, PatientHealthProfile
from app.services.patient_clinical_context_service import (
    PatientClinicalContextService,
)
from task5_support import (
    first_turn_llm_responses,
    seed_account,
)
from sqlalchemy import text

PROFILE_EMERGENCY_CONTACT = "紧急联系人-不应进入提示词"
PROFILE_EMERGENCY_PHONE = "13900008888"


def _set_flow(flow: ConsultationFlowService) -> None:
    app.dependency_overrides[get_consultation_flow_service] = lambda: flow


def _set_report_generator(generator: ReportGenerator) -> None:
    app.dependency_overrides[get_report_generator] = lambda: generator


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _token(token_service, account) -> str:
    token, _ = token_service.create_access_token(account.account_id)
    return token


def _set_demographics(
    session,
    patient_id: int,
    *,
    blood_type: str = "A",
) -> None:
    patient = session.get(Patient, patient_id)
    patient.birth_date = date(date.today().year - 30, 1, 1)
    patient.gender = "male"
    patient.blood_type = blood_type
    patient.height_cm = 175
    patient.weight_kg = 70
    patient.phone = "13700009999"
    patient.address = "不应进入提示词的地址"
    session.commit()


def _seed_clinical_context(
    session,
    patient_id: int,
    *,
    suffix: str,
    case_count: int = 1,
) -> None:
    session.add(
        PatientHealthProfile(
            patient_id=patient_id,
            allergies=[f"{suffix}过敏"],
            chronic_diseases=[f"{suffix}慢性病"],
            medical_history=[f"{suffix}既往史"],
            surgeries=[f"{suffix}手术史"],
            emergency_contact_name=PROFILE_EMERGENCY_CONTACT,
            emergency_contact_relation="家属",
            emergency_contact_phone=PROFILE_EMERGENCY_PHONE,
        )
    )
    start = date(2026, 1, 1)
    for index in range(case_count):
        case_date = start + timedelta(days=index)
        session.add(
            PatientCase(
                patient_id=patient_id,
                case_no=f"CTX-{suffix}-{index}",
                visit_date=datetime(case_date.year, case_date.month, case_date.day),
                visit_type="initial" if index == 0 else "follow_up",
                chief_complaint=f"{suffix}主诉{index}",
                symptoms=[f"{suffix}症状{index}"],
                diagnosis=f"{suffix}诊断{index}",
                treatment=f"{suffix}治疗{index}",
                medications=[
                    {
                        "name": f"{suffix}药物{index}",
                        "dosage": "5mg",
                        "frequency": "每日一次",
                    }
                ],
                follow_ups=[
                    {
                        "date": "2026-12-20",
                        "note": f"{suffix}随访{index}",
                    }
                ],
                status="follow_up",
                notes=f"{suffix}备注{index}",
            )
        )
    session.commit()


def test_clinical_context_loader_is_deidentified_and_limited(
    task5_session,
) -> None:
    account = seed_account(
        task5_session,
        username="ctx-loader",
        role_code="patient",
        with_patient=True,
    )
    assert account.patient_id is not None
    _set_demographics(task5_session, account.patient_id)
    _seed_clinical_context(
        task5_session,
        account.patient_id,
        suffix="Loader",
        case_count=6,
    )

    context = PatientClinicalContextService(task5_session).load(
        account.patient_id
    )

    assert context.demographics.age_years == 30
    assert context.demographics.gender == "男"
    assert context.demographics.blood_type == "A"
    assert context.demographics.height_cm == 175
    assert context.demographics.weight_kg == 70
    assert context.health_profile is not None
    assert context.health_profile.allergies == ["Loader过敏"]
    assert context.health_profile.chronic_diseases == ["Loader慢性病"]
    assert context.health_profile.medical_history == ["Loader既往史"]
    assert context.health_profile.surgeries == ["Loader手术史"]
    assert len(context.recent_cases) == 5
    assert [case.visit_date for case in context.recent_cases] == [
        date(2026, 1, 6),
        date(2026, 1, 5),
        date(2026, 1, 4),
        date(2026, 1, 3),
        date(2026, 1, 2),
    ]
    latest = context.recent_cases[0]
    assert latest.diagnosis == "Loader诊断5"
    assert latest.medications[0].name == "Loader药物5"
    assert latest.follow_ups[0].note == "Loader随访5"

    serialized = context.model_dump_json(by_alias=True)
    assert PROFILE_EMERGENCY_CONTACT not in serialized
    assert PROFILE_EMERGENCY_PHONE not in serialized
    assert "CTX-Loader-5" not in serialized
    assert "13700009999" not in serialized
    assert "不应进入提示词的地址" not in serialized
    assert "Loader" in serialized


def test_clinical_context_loader_handles_missing_profile_and_cases(
    task5_session,
) -> None:
    account = seed_account(
        task5_session,
        username="ctx-empty",
        role_code="patient",
        with_patient=True,
    )
    assert account.patient_id is not None

    context = PatientClinicalContextService(task5_session).load(
        account.patient_id
    )

    assert context.demographics.age_years is None
    assert context.demographics.gender == "未知"
    assert context.health_profile is None
    assert context.recent_cases == []


def test_send_prompt_uses_only_the_authenticated_patients_context(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    first = seed_account(
        task5_session,
        username="ctx-patient-a",
        role_code="patient",
        with_patient=True,
    )
    second = seed_account(
        task5_session,
        username="ctx-patient-b",
        role_code="patient",
        with_patient=True,
    )
    assert first.patient_id is not None
    assert second.patient_id is not None
    _set_demographics(task5_session, first.patient_id)
    _seed_clinical_context(
        task5_session,
        first.patient_id,
        suffix="PatientA",
    )
    _seed_clinical_context(
        task5_session,
        second.patient_id,
        suffix="PatientB",
    )
    fake = FakeLLM(first_turn_llm_responses())
    _set_flow(ConsultationFlowService(fake))
    headers = _auth(_token(task5_token_service, first))

    created = task5_client.post(
        "/api/ai-consultations",
        headers=headers,
        json={"title": "临床背景隔离测试"},
    )
    assert created.status_code == 201
    consultation_id = created.json()["id"]
    response = task5_client.post(
        f"/api/ai-consultations/{consultation_id}/messages",
        headers=headers,
        json={
            "content": "最近两周反复胸口闷，感觉憋气，活动后更明显。",
            "baseSequenceNo": 0,
            "clientMessageId": str(uuid4()),
        },
    )

    assert response.status_code == 200
    assert len(fake.requests) == 3
    for request in fake.requests:
        payload = json.loads(request.messages[1].content)
        patient_context = payload["patientContext"]
        assert patient_context["healthProfile"]["allergies"] == [
            "PatientA过敏"
        ]
        assert patient_context["recentCases"][0]["diagnosis"] == (
            "PatientA诊断0"
        )
        serialized = json.dumps(payload, ensure_ascii=False)
        assert "PatientB过敏" not in serialized
        assert "PatientB诊断0" not in serialized
        assert PROFILE_EMERGENCY_CONTACT not in serialized
        assert PROFILE_EMERGENCY_PHONE not in serialized


def test_generated_report_references_backend_clinical_background(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="ctx-report",
        role_code="patient",
        with_patient=True,
    )
    assert account.patient_id is not None
    _set_demographics(task5_session, account.patient_id)
    _seed_clinical_context(
        task5_session,
        account.patient_id,
        suffix="ClinicalBackground",
    )
    fake_flow = FakeLLM(first_turn_llm_responses())
    _set_flow(ConsultationFlowService(fake_flow))
    _set_report_generator(
        ReportGenerator(
            FakeLLM(
                [
                    LLMResponse(
                        content=json.dumps(
                            {
                                "aiInferences": [],
                                "generalAdvice": [
                                    "注意休息，如症状变化及时就医。"
                                ],
                                "followUp": [],
                                "recommendedDepartment": None,
                            },
                            ensure_ascii=False,
                        )
                    )
                ]
            )
        )
    )
    headers = _auth(_token(task5_token_service, account))

    created = task5_client.post(
        "/api/ai-consultations",
        headers=headers,
        json={"title": "报告临床背景测试"},
    )
    assert created.status_code == 201
    consultation_id = created.json()["id"]
    sent = task5_client.post(
        f"/api/ai-consultations/{consultation_id}/messages",
        headers=headers,
        json={
            "content": "最近两周反复胸口闷，感觉憋气，活动后更明显。",
            "baseSequenceNo": 0,
            "clientMessageId": str(uuid4()),
        },
    )
    assert sent.status_code == 200
    completed = task5_client.post(
        f"/api/ai-consultations/{consultation_id}/complete",
        headers=headers,
        json={"allowIncomplete": True},
    )

    assert completed.status_code == 200
    assert completed.json()["report"] is not None
    with task5_session_factory() as session:
        raw_content = session.execute(
            text(
                "SELECT report_content FROM medical_report "
                "WHERE ai_consultation_id = :consultation_id"
            ),
            {"consultation_id": consultation_id},
        ).scalar_one()
    content = (
        json.loads(raw_content)
        if isinstance(raw_content, (str, bytes, bytearray))
        else raw_content
    )
    sections = {section["key"]: section for section in content["sections"]}
    background = sections["patient_background"]
    background_text = "\n".join(background["items"])
    assert "ClinicalBackground过敏" in background_text
    assert "ClinicalBackground诊断0" in background_text
    assert "ClinicalBackground" not in "\n".join(
        section["items"][0]
        for section in content["sections"]
        if section["key"] in {"chief_complaint", "present_illness"}
    )
