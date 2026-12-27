"""Account login endpoint issuing server-signed bearer tokens."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies import get_token_service
from app.core.security import TokenConfigurationError, TokenService
from app.db.session import get_db
from app.schemas.auth import LoginRequest, LoginResponse
from app.services.auth_service import (
    AuthService,
    AuthenticationError,
    AuthorizationError,
)

router = APIRouter()


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="Log in and obtain a bearer token",
    responses={
        401: {"description": "Invalid credentials"},
        403: {"description": "Account has no usable role"},
        503: {"description": "Authentication service is unavailable"},
    },
)
def login(
    payload: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
    token_service: Annotated[TokenService, Depends(get_token_service)],
) -> LoginResponse:
    """Authenticate an account and issue a signed short-lived token."""

    try:
        account = AuthService(db).login(payload.account, payload.password)
        token, expires_in = token_service.create_access_token(account.account_id)
    except AuthenticationError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid account or password",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    except AuthorizationError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account has no usable role",
        ) from None
    except TokenConfigurationError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is not configured",
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is unavailable",
        ) from None
    return LoginResponse(
        token=token,
        expires_in=expires_in,
        account_id=account.account_id,
        role=account.primary_role,
        name=account.display_name,
        patient_id=account.patient_id,
    )
