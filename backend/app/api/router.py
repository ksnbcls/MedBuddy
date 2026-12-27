"""API router registry."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.ai_consultations import router as ai_consultations_router
from app.api.auth import router as auth_router
from app.api.health import router as health_router

api_router = APIRouter()
api_router.include_router(health_router, prefix="/health", tags=["health"])
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(
    ai_consultations_router,
    prefix="/ai-consultations",
    tags=["ai-consultations"],
)
