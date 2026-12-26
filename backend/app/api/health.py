"""Read-only health endpoints."""

from __future__ import annotations

import logging
from typing import Literal

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import check_database_connection

logger = logging.getLogger(__name__)

router = APIRouter()


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class DatabaseHealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    database: Literal["ok"] = "ok"


@router.get("", response_model=HealthResponse, summary="Service health check")
def health_check() -> HealthResponse:
    """Return the application health status only."""

    return HealthResponse()


@router.get(
    "/db",
    response_model=DatabaseHealthResponse,
    summary="Database connectivity health check",
    responses={503: {"description": "Database is unavailable"}},
)
def database_health_check() -> DatabaseHealthResponse | JSONResponse:
    """Verify the existing MySQL connection with SELECT 1.

    Failure details (driver errors, hostnames, credentials) are never returned
    to the caller. They remain in server-side logs only.
    """

    try:
        check_database_connection()
    except SQLAlchemyError:
        logger.exception("Database connectivity check failed")
        return JSONResponse(
            status_code=503,
            content={"status": "error", "database": "unavailable"},
        )

    return DatabaseHealthResponse()
