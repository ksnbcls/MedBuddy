"""Health endpoint tests."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

import app.api.health as health_module
from app.core.config import get_settings
from app.main import app


def test_health_returns_only_status(client) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_db_uses_select_one(client) -> None:
    response = client.get("/api/health/db")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_db_failure_returns_safe_503(client, monkeypatch) -> None:
    def fail_connection() -> None:
        raise SQLAlchemyError("internal failure detail that must not be returned")

    monkeypatch.setattr(health_module, "check_database_connection", fail_connection)

    response = client.get("/api/health/db")

    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "unavailable"}
    assert "internal failure detail" not in response.text


def test_health_responses_do_not_expose_connection_credentials(client) -> None:
    settings = get_settings()
    password = settings.db_password.get_secret_value()

    for path in ("/api/health", "/api/health/db"):
        response = client.get(path)
        assert response.status_code == 200
        assert password not in response.text
        assert "DB_PASSWORD" not in response.text
        assert "mysql+pymysql://" not in response.text


def test_unexpected_errors_return_a_generic_500(monkeypatch) -> None:
    def raise_unexpected_error() -> None:
        raise RuntimeError("sensitive internal detail")

    monkeypatch.setattr(
        health_module,
        "check_database_connection",
        raise_unexpected_error,
    )

    with TestClient(app, raise_server_exceptions=False) as local_client:
        response = local_client.get("/api/health/db")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert "sensitive internal detail" not in response.text
