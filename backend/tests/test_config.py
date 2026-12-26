"""Configuration tests: URL construction and secret handling."""

from __future__ import annotations

from sqlalchemy.engine import URL

from app.core.config import get_settings


def test_database_url_is_built_with_url_create() -> None:
    settings = get_settings()

    assert isinstance(settings.database_url, URL)
    assert settings.database_url.drivername == "mysql+pymysql"
    assert settings.database_url.database == "medbuddy"
    assert settings.database_url.query.get("charset") == "utf8mb4"


def test_database_url_does_not_render_password() -> None:
    settings = get_settings()
    password = settings.db_password.get_secret_value()

    assert password
    assert isinstance(password, str)
    assert password not in str(settings.database_url)
    assert password not in settings.database_url.render_as_string(hide_password=True)
