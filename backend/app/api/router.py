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
