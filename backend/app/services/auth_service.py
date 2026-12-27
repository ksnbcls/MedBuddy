"""Database-backed account authentication and patient identity resolution."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import case, or_, select, text
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.account import Account
from app.models.patient import Patient

ACTIVE_ACCOUNT_STATUS = 1
PATIENT_ROLE = "patient"
_PRIMARY_ROLE_ORDER = ("patient", "doctor", "admin")
# Unknown accounts still execute the same PBKDF2 work as a wrong password.
_DUMMY_PASSWORD_HASH = hash_password(
    "medbuddy-unknown-account-timing-dummy-password"
)


class AuthenticationError(Exception):
    """Credentials or a token subject are not valid for an active account."""


class AuthorizationError(Exception):
    """A valid account does not have the role required by an endpoint."""


@dataclass(frozen=True)
class AuthenticatedAccount:
    account_id: int
    display_name: str
    roles: tuple[str, ...]
    primary_role: str
    patient_id: int | None


class AuthService:
    """Authenticate accounts and resolve their currently active patient identity."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def login(self, identifier: str, password: str) -> AuthenticatedAccount:
        account = self._find_account(identifier)
        if account is None:
            verify_password(password, _DUMMY_PASSWORD_HASH)
            raise AuthenticationError("invalid account or password")
        if not verify_password(password, account.password_hash):
            raise AuthenticationError("invalid account or password")
        if account.status != ACTIVE_ACCOUNT_STATUS:
            raise AuthenticationError("account is not active")
        roles = self._roles(account.id)
        if not roles:
            raise AuthorizationError("account has no active role")
        patient_id = self._patient_id(account.id) if PATIENT_ROLE in roles else None
        if PATIENT_ROLE in roles and patient_id is None:
            raise AuthorizationError("patient profile is not available")
        return AuthenticatedAccount(
            account_id=account.id,
            display_name=account.display_name,
            roles=roles,
            primary_role=_primary_role(roles),
            patient_id=patient_id,
        )

    def resolve_account(self, account_id: int) -> AuthenticatedAccount:
        account = self._session.scalar(
            select(Account).where(Account.id == account_id)
        )
        if account is None or account.status != ACTIVE_ACCOUNT_STATUS:
            raise AuthenticationError("token subject is not an active account")
        roles = self._roles(account.id)
        if not roles:
            raise AuthorizationError("account has no active role")
        patient_id = self._patient_id(account.id) if PATIENT_ROLE in roles else None
        if PATIENT_ROLE in roles and patient_id is None:
            raise AuthorizationError("patient profile is not available")
        return AuthenticatedAccount(
            account_id=account.id,
            display_name=account.display_name,
            roles=roles,
            primary_role=_primary_role(roles),
            patient_id=patient_id,
        )

    def require_patient_id(self, principal: AuthenticatedAccount) -> int:
        if PATIENT_ROLE not in principal.roles or principal.patient_id is None:
            raise AuthorizationError("patient role is required")
        return principal.patient_id

    def _find_account(self, identifier: str) -> Account | None:
        normalized = identifier.strip()
        if not normalized:
            return None
        # Use one query and a deterministic priority order: username, phone,
        # then email. This avoids leaking account existence through a variable
        # number of database round trips.
        return self._session.scalar(
            select(Account)
            .where(
                or_(
                    Account.username == normalized,
                    Account.phone == normalized,
                    Account.email == normalized,
                )
            )
            .order_by(
                case(
                    (Account.username == normalized, 0),
                    (Account.phone == normalized, 1),
                    (Account.email == normalized, 2),
                    else_=3,
                )
            )
            .limit(1)
        )

    def _roles(self, account_id: int) -> tuple[str, ...]:
        rows = self._session.execute(
            text(
                "SELECT r.role_code "
                "FROM role AS r "
                "INNER JOIN account_role AS ar ON ar.role_id = r.id "
                "WHERE ar.account_id = :account_id AND r.status = 1 "
                "ORDER BY r.role_code"
            ),
            {"account_id": account_id},
        ).scalars()
        return tuple(rows)

    def _patient_id(self, account_id: int) -> int | None:
        return self._session.scalar(
            select(Patient.id).where(Patient.account_id == account_id)
        )


def _primary_role(roles: tuple[str, ...]) -> str:
    for role in _PRIMARY_ROLE_ORDER:
        if role in roles:
            return role
    return roles[0]
