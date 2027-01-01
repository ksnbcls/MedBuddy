"""Lightweight in-process background runner for MDT stages 3A and 3B.

This is intentionally process-local. It provides a new database Session and
catches all background failures; it is not a durable job queue and cannot
recover work after a process restart.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.ai.llm import LLMClient
from app.ai.openai_compatible import OpenAICompatibleLLMClient
from app.core.config import get_settings
from app.models.mdt import MdtConsultation
from app.services.mdt_collaboration_service import MdtCollaborationService
from app.services.mdt_debate_service import MdtDebateService
from app.services.mdt_team_service import MdtTeamService

_LOGGER = logging.getLogger(__name__)


def _build_llm_client() -> OpenAICompatibleLLMClient:
    settings = get_settings()
    api_key = (
        settings.llm_api_key.get_secret_value()
        if settings.llm_api_key is not None
        else None
    )
    return OpenAICompatibleLLMClient(
        api_key=api_key,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
    )


def run_mdt_collaboration_background(
    consultation_id: int,
    bind: Any,
    *,
    llm_client: LLMClient | None = None,
    session_factory: Callable[[], Session] | None = None,
) -> None:
    """Run one claimed MDT 3A task in a fresh Session.

    The caller passes the request engine/bind, not the request Session. A
    failure is logged and never propagates back to the already committed
    consultation completion.
    """

    if llm_client is None:
        llm_client = _build_llm_client()
    if session_factory is None:
        session_factory = lambda: Session(
            bind=bind,
            autoflush=False,
            expire_on_commit=False,
        )

    session = session_factory()
    try:
        MdtCollaborationService(
            session,
            llm_client,
        ).run_independent_analysis(consultation_id)
    except Exception:
        session.rollback()
        _LOGGER.exception(
            "MDT 3A background execution failed for consultation %s",
            consultation_id,
        )
    finally:
        session.close()


def run_mdt_rediscussion_background(
    consultation_id: int,
    bind: Any,
    *,
    llm_client: LLMClient | None = None,
    session_factory: Callable[[], Session] | None = None,
) -> None:
    """Run one claimed 3B re-discussion after a 3C doctor return.

    The 3C return transaction has already persisted a new stage-summary
    version and the revising state. This runner only starts/claims 3B.
    """

    if llm_client is None:
        llm_client = _build_llm_client()
    if session_factory is None:
        session_factory = lambda: Session(
            bind=bind,
            autoflush=False,
            expire_on_commit=False,
        )

    session = session_factory()
    try:
        MdtDebateService(session, llm_client).run_debate(consultation_id)
    except Exception:
        session.rollback()
        _LOGGER.exception(
            "MDT 3B rediscussion background execution failed for consultation %s",
            consultation_id,
        )
    finally:
        session.close()


def run_mdt_stage3_background(
    consultation_id: int,
    bind: Any,
    *,
    llm_client: LLMClient | None = None,
    session_factory: Callable[[], Session] | None = None,
) -> None:
    """Run 3A and, when it completed, continue into 3B in a fresh Session.

    The continuation is intentionally process-local. A process crash between
    3A completion and 3B claiming leaves the durable 3A result intact, but no
    restart recovery is promised.
    """

    if llm_client is None:
        llm_client = _build_llm_client()
    if session_factory is None:
        session_factory = lambda: Session(
            bind=bind,
            autoflush=False,
            expire_on_commit=False,
        )

    session = session_factory()
    try:
        content = MdtCollaborationService(
            session,
            llm_client,
        ).run_independent_analysis(consultation_id)
        should_start_debate = (
            content is not None
            and content.analysis.status.value == "completed"
            and content.analysis.waiting_for == "3B"
        )
        if not should_start_debate:
            # A lightweight restart/re-entry check: never rebuild 3A, but
            # continue a completed 3A into 3B if the caller re-enters here.
            loaded = MdtTeamService(session).load_stage_content(
                consultation_id
            )
            consultation = session.get(MdtConsultation, consultation_id)
            debate = loaded[1].debate if loaded is not None else None
            should_start_debate = (
                loaded is not None
                and consultation is not None
                and consultation.collaboration_status == 2
                and consultation.ai_step == 2
                and consultation.ai_round == 0
                and loaded[1].analysis.status.value == "completed"
                and loaded[1].analysis.failed_agents == []
                and loaded[1].analysis.error_code is None
                and loaded[1].analysis.waiting_for == "3B"
                and (debate is None or debate.status.value == "pending")
            )
        if should_start_debate:
            MdtDebateService(session, llm_client).prepare_pending(
                consultation_id
            )
            MdtDebateService(session, llm_client).run_debate(consultation_id)
    except Exception:
        session.rollback()
        _LOGGER.exception(
            "MDT 3A/3B background execution failed for consultation %s",
            consultation_id,
        )
    finally:
        session.close()
