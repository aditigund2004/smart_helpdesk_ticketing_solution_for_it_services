import pytest

from app.config import Config


def _set_valid_config(monkeypatch):
    monkeypatch.setattr(Config, "SECRET_KEY", "s" * 48)
    monkeypatch.setattr(Config, "MYSQL_HOST", "localhost")
    monkeypatch.setattr(Config, "MYSQL_USER", "helpdesk_test")
    monkeypatch.setattr(Config, "MYSQL_DB", "helpdesk_test")
    monkeypatch.setattr(Config, "MAIL_SERVER", "")
    monkeypatch.setattr(Config, "MAIL_USERNAME", "")
    monkeypatch.setattr(Config, "MAIL_PASSWORD", "")
    monkeypatch.setattr(Config, "MAIL_USE_TLS", True)
    monkeypatch.setattr(Config, "MAIL_USE_SSL", False)


def test_validate_accepts_database_and_secret_configuration(monkeypatch):
    _set_valid_config(monkeypatch)

    Config.validate()


def test_validate_rejects_placeholder_secret(monkeypatch):
    _set_valid_config(monkeypatch)
    monkeypatch.setattr(
        Config, "SECRET_KEY", "replace-with-a-random-value-of-at-least-32-characters"
    )

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        Config.validate()


def test_validate_rejects_partial_email_configuration(monkeypatch):
    _set_valid_config(monkeypatch)
    monkeypatch.setattr(Config, "MAIL_SERVER", "smtp.example.test")

    with pytest.raises(RuntimeError, match="Email configuration is incomplete"):
        Config.validate()


def test_validate_rejects_conflicting_email_transport(monkeypatch):
    _set_valid_config(monkeypatch)
    monkeypatch.setattr(Config, "MAIL_USE_TLS", True)
    monkeypatch.setattr(Config, "MAIL_USE_SSL", True)

    with pytest.raises(RuntimeError, match="only one"):
        Config.validate()


def test_validate_rejects_unsafe_production_settings(monkeypatch):
    _set_valid_config(monkeypatch)
    monkeypatch.setattr(Config, "APP_ENV", "production")
    monkeypatch.setattr(Config, "MYSQL_USER", "helpdesk_test")
    monkeypatch.setattr(Config, "MYSQL_PASSWORD", "configured")
    monkeypatch.setattr(Config, "DEBUG", True)

    with pytest.raises(RuntimeError, match="Production requires"):
        Config.validate()


def test_validate_accepts_secure_production_settings(monkeypatch):
    _set_valid_config(monkeypatch)
    monkeypatch.setattr(Config, "APP_ENV", "production")
    monkeypatch.setattr(Config, "MYSQL_USER", "helpdesk_app")
    monkeypatch.setattr(Config, "MYSQL_PASSWORD", "configured")
    monkeypatch.setattr(Config, "DEBUG", False)
    monkeypatch.setattr(Config, "SESSION_COOKIE_SECURE", True)

    Config.validate()
