"""API router registry."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.ai_consultations import router as ai_consultations_router
from app.api.attachment_upload_sessions import (
    router as attachment_upload_sessions_router,
)
from app.api.auth import router as auth_router
from app.api.doctor_medical_reports import (
    router as doctor_medical_reports_router,
)
from app.api.health import router as health_router
from app.api.medical_reports import router as medical_reports_router
from app.api.mdt_consultations import router as mdt_consultations_router
from app.api.mdt_final_opinions import router as mdt_final_opinions_router
from app.api.mdt_payments import router as mdt_payments_router

api_router = APIRouter()
api_router.include_router(health_router, prefix="/health", tags=["health"])
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(
    ai_consultations_router,
    prefix="/ai-consultations",
    tags=["ai-consultations"],
)
api_router.include_router(
    attachment_upload_sessions_router,
    prefix="/attachment-upload-sessions",
    tags=["attachment-upload-sessions"],
)
api_router.include_router(
    medical_reports_router,
    tags=["medical-reports"],
)
api_router.include_router(
    doctor_medical_reports_router,
    prefix="/doctor/medical-reports",
    tags=["doctor-medical-reports"],
)
api_router.include_router(
    mdt_consultations_router,
    tags=["mdt-consultations"],
)
api_router.include_router(
    mdt_final_opinions_router,
    tags=["mdt-final-opinions"],
)
api_router.include_router(
    mdt_payments_router,
    tags=["mdt-payments"],
)
